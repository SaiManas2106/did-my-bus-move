"""Run one release check or a local polling loop and read-only dashboard."""
import argparse
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import sys
import threading
import time

from .lag import read_lag, TRANSITION
from .run import ClockRollback, check, iso, next_due, poll_interval, utcnow
from .server import server, ROOT
from .store import IntegrityError, Store
from .transition import PILOT, read_transition
from .assessment import assess
from .review import readable, review

DEFAULT_INTERVAL = 360


def log_event(event):
    print(event["checked"], event["status"], "archive", event["version"] or "unknown",
          "advertised", event["published"] or "unknown", event["issue"] or "", flush=True)


class Poller:
    def __init__(self, store, interval, *, now=utcnow, pilot_windows=False):
        self.store, self.normal, self.now = store, interval, now
        self.pilot_windows = pilot_windows
        history = store.status()["events"]
        self.retrying = False
        # Publish one immutable scheduling choice to the dashboard thread.
        # A first poll or an uncommitted retry has a fixed due time.
        self._schedule = (history[0], None) if history else (None, now())

    def _due(self, now):
        event, fixed = self._schedule
        if fixed is not None:
            return fixed
        return next_due(event, self.normal, pilot_windows=self.pilot_windows, now=now)

    @property
    def due(self):
        return self._due(self.now())

    @property
    def interval(self):
        return poll_interval(self.normal, self.now(), self.pilot_windows)

    def status(self, *, include_week=False):
        retrying = self.retrying
        now = self.now()
        interval = poll_interval(self.normal, now, self.pilot_windows)
        data = self.store.status(interval=interval, due=iso(self._due(now)), include_week=include_week)
        if retrying or self.retrying:
            data["retrying"] = True
        return data

    def step(self):
        """One due check at most, including after sleep or restart."""
        now = self.now()
        if now >= self._due(now):
            try:
                options = {"pilot_windows": True} if self.pilot_windows else {}
                event = check(self.store, scheduled_interval=self.normal, capture_week=True, **options)
                if event is None:
                    event = self.store.status()["events"][0]
                else:
                    log_event(event)
                self._schedule = (event, None)
                self.retrying = False
            except ClockRollback:
                print("Clock moved backwards. Retrying in 30 minutes.", file=sys.stderr, flush=True)
                self.retrying = True
                self._schedule = (None, self.now() + timedelta(minutes=30))
            except (OSError, sqlite3.Error, IntegrityError):
                # If the checkpoint itself is unavailable there is nowhere
                # safe to commit an event. Keep the old checkpoint intact.
                print("Checkpoint unavailable or busy. Retrying in 30 minutes.", file=sys.stderr, flush=True)
                self.retrying = True
                self._schedule = (None, self.now() + timedelta(minutes=30))
        now = self.now()
        return min(30, max(1, (self._due(now) - now).total_seconds()))


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=["once", "status", "watch", "serve", "rebaseline", "lag", "transition"])
    cli.add_argument("--service-date", help="Stockholm date for lag or a transition review, YYYY-MM-DD")
    views = cli.add_mutually_exclusive_group()
    views.add_argument("--assessment", action="store_true", help="Show transition evidence by service date and departure")
    views.add_argument("--review", action="store_true", help="Compare retained checks with current Stockholm cutoffs")
    views.add_argument("--opportunities", action="store_true",
                       help="Estimate remaining local checks before each departure, without polling")
    views.add_argument("--final", action="store_true",
                       help="Summarize all nine pilot journeys as of now, even while the week is in progress")
    cli.add_argument("--text", action="store_true", help="Print a review, opportunities or final report in plain text")
    cli.add_argument("--directory", type=Path, default=ROOT / "reports" / "monitor")
    cli.add_argument("--port", type=int, default=5187)
    cli.add_argument("--interval-minutes", type=int, default=DEFAULT_INTERVAL)
    cli.add_argument("--pilot-windows", action="store_true",
                     help="Cap polling at 180 minutes from 14 Dec 00:00 to 20 Dec 06:00 Stockholm, 2026")
    opts = cli.parse_args(args)
    if opts.pilot_windows and opts.command != "watch" and not (opts.review or opts.opportunities or opts.final):
        cli.error("--pilot-windows requires watch or a transition review, opportunities or final report.")
    if opts.assessment and opts.command != "transition":
        cli.error("--assessment applies only to the transition report.")
    if opts.review and opts.command != "transition":
        cli.error("--review applies only to the transition report.")
    if opts.opportunities and opts.command != "transition":
        cli.error("--opportunities applies only to the transition report.")
    if opts.final and (opts.command != "transition" or opts.service_date is not None):
        cli.error("--final requires transition and covers all nine departures. Omit --service-date.")
    if opts.text and not (opts.review or opts.opportunities or opts.final):
        cli.error("--text requires transition --review, --opportunities or --final.")
    if not 60 <= opts.interval_minutes <= 1440:
        cli.error("Use a check interval of 60 to 1440 minutes.")
    if not 1 <= opts.port <= 65535:
        cli.error("Choose a valid local port.")
    folder = opts.directory.resolve()
    if any(folder.is_relative_to(ROOT / reserved) for reserved in ("dist", "public")):
        cli.error("Keep the monitor database outside public and dist.")
    if opts.command == "lag":
        target = opts.service_date if opts.service_date is not None else TRANSITION
        print(json.dumps(read_lag(folder, target), ensure_ascii=False, indent=2))
        return 0
    if opts.final:
        from .final import read_final, readable_final
        report = read_final(folder, interval_minutes=opts.interval_minutes, pilot_windows=opts.pilot_windows)
        print(readable_final(report) if opts.text else json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if opts.review or opts.opportunities:
        if opts.service_date is not None and not any(p["date"] == opts.service_date for p in PILOT):
            cli.error("Use a pilot service date from 2026-12-14 to 2026-12-20.")
    if opts.opportunities:
        from .opportunities import read_opportunities, readable_opportunities
        report = read_opportunities(folder, interval_minutes=opts.interval_minutes, service_date=opts.service_date,
                                    pilot_windows=opts.pilot_windows)
        print(readable_opportunities(report) if opts.text else json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if opts.review:
        report = review(read_transition(folder), utcnow(), opts.interval_minutes, opts.service_date,
                        pilot_windows=opts.pilot_windows)
        print(readable(report) if opts.text else json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if opts.service_date is not None:
        cli.error("--service-date applies only to lag or transition --review or --opportunities.")
    if opts.command == "transition":
        report = read_transition(folder)
        print(json.dumps(assess(report) if opts.assessment else report, ensure_ascii=False, indent=2))
        return 0
    store = Store(folder)
    if opts.command in {"once", "rebaseline"}:
        event = check(store, rebaseline=opts.command == "rebaseline", capture_week=True)
        log_event(event)
        return {"failed": 1, "held": 2}.get(event["status"], 0)
    if opts.command == "status":
        print(json.dumps(store.status(), ensure_ascii=False, indent=2))
        return 0
    poller = (Poller(store, opts.interval_minutes, pilot_windows=opts.pilot_windows)
              if opts.command == "watch" else None)
    with server(opts.port, store, poller.status if poller else store.status) as httpd:
        print(f"http://127.0.0.1:{opts.port}/?view=monitor&mode=local&lang=en", flush=True)
        if not poller:
            httpd.serve_forever()
        else:
            print("Next check", iso(poller.due), "· Ctrl+C stops monitoring.", flush=True)
            worker = threading.Thread(target=httpd.serve_forever, daemon=True)
            worker.start()
            try:
                while True:
                    time.sleep(poller.step())
            finally:
                httpd.shutdown()
                worker.join()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Monitor stopped.")
    except (OSError, sqlite3.Error, ValueError) as error:
        print("Monitor unavailable.", error, file=sys.stderr)
        sys.exit(1)
