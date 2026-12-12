"""Accelerate 90+ days of monitoring through the production scheduler and storage."""
import argparse
from collections import Counter
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from monitor import run, source
from monitor.__main__ import Poller
from monitor.store import HISTORY, Store, digest, encode
from .archive import Edition, Transport

HERE = Path(__file__).parent
START = datetime.fromisoformat("2026-10-19T22:30:00Z")
FALL_BACK = datetime.fromisoformat("2026-10-25T01:00:00Z")
NORMAL = timedelta(hours=6)
RETRY = timedelta(minutes=30)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Replay:
    def __init__(self, directory):
        self.now = START
        self.directory = directory
        self.http = Transport()
        self.statuses = Counter()
        self.issues = Counter()
        self.metrics = Counter()
        self.timeline = []
        self.events = []
        self.base = None
        self.published = ""
        self.poller = self.watcher()

    def watcher(self):
        return Poller(Store(self.directory), 360, now=lambda: self.now)

    def restart(self):
        expected = self.poller.status()
        self.poller = self.watcher()
        require(self.poller.status() == expected, "Restart changed the history or deadline")
        self.metrics["restarts"] += 1

    def day(self):
        # Independent oracle for this particular autumn and winter.
        return (self.now + timedelta(hours=2 if self.now < FALL_BACK else 1)).date()

    def record(self, expected, raw=None):
        self.timeline.append({"now": run.iso(self.now), "status": self.poller.status(),
                              "report": json.loads(raw) if raw else None, "expected": expected})

    def check(self, edition, status, issue=None, **options):
        n = len(self.events)
        if n and n % 17 == 0:
            self.restart()
        require(self.poller.due <= self.now, "Unscheduled replay step")
        # A stale second watcher must see the first commit and skip its download.
        rival = self.watcher() if n % 13 == 0 else None
        self.http.serve(edition, **options)
        before = self.http.counts["publication"]
        wait = self.poller.step()
        require(1 <= wait <= 30, "Invalid scheduler sleep")
        if rival:
            rival.step()
            require(rival.due == self.poller.due, "Watchers did not agree on the deadline")
            self.metrics["duplicatePollsSuppressed"] += 1
        self.poller.step()
        require(self.http.counts["publication"] == before + 1, "Duplicate or missing request")
        data = self.poller.status()
        event = data["events"][0]
        require(not data.get("retrying"), "Successful commit did not clear retry state")
        actual = event["status"], event["issue"]
        require(actual == (status, issue), f"At {self.now}: expected {(status, issue)}, received {actual}")
        require(event["checked"] == run.iso(self.now), "Wrong completion timestamp")
        window = self.day(), self.day() + timedelta(days=6)
        require((event["start"], event["end"]) == tuple(d.isoformat() for d in window),
                "Service window shifted relative to Stockholm midnight")
        due = self.now + (RETRY if status == "failed" else NORMAL)
        require(self.poller.due == due and data["nextCheck"] == run.iso(due), "Wrong retry deadline")
        self.events.append(event)
        require(data["events"] == self.events[-HISTORY:][::-1], "Lost, duplicated or reordered events")
        store = self.poller.store
        if n >= HISTORY and self.events[n - HISTORY]["report"]:
            require(store.report(self.events[n - HISTORY]["id"]) is None, "Expired comparison leaked")
            self.metrics["removedReports"] += 1

        signal = self.http.signal if options.get("fault") != "noSignal" else None
        signal = signal if signal and self.published <= signal <= self.day().isoformat() else None
        self.published = signal or self.published
        require(event["published"] == signal and data["latestPublication"] == self.published,
                "Publication gap lost or stale version presented as new")
        if status in {"held", "failed"}:
            self.issues[issue] += 1
        if event["published"] is None:
            self.metrics["missingSignals"] += 1
        self.statuses[status] += 1
        old = self.base
        if status in {"baseline", "updated", "reissued"}:
            self.base = edition
        require(event["previous"] == (old.version if old else None), "Unexpected comparison baseline")
        with closing(store.connect()) as db:
            meta, payload = store.baseline(db)
            pending, _ = store.baseline(db, candidate=True)
        require(meta["date"] == self.base.version and meta["sha256"] == digest(self.base.archive()),
                "An unverified or superseded file replaced the reference")
        if issue == "coverage":
            require(pending and pending["sha256"] == digest(edition.archive()), "Lost held file")
        if status in {"updated", "reissued", "baseline", "unchanged"}:
            require(pending is None, "Accepted edition left an older candidate")
        raw = store.report(event["id"])
        should_compare = status in {"updated", "reissued"} or issue == "coverage"
        require(bool(raw) == event["report"] == should_compare, "Missing or unexpected comparison")
        # Pass each observation to the app's own manifest, report and saved-journey reader.
        expected = {"blocked": bool(issue or event["published"] != event["version"])}
        if raw:
            report = json.loads(raw)
            require(report["hashes"] == event["inputs"], "Report hash mismatch")
            require(report["hashes"][0] == self.last_hash, "Comparison skipped the accepted file")
            require(report["quality"]["versions"] == [old.version, edition.version], "Wrong editions")
            if issue == "coverage":
                require(len(event["diagnostics"]) == 7 and all(
                    d["route"] == "600" and d["old"] == 1 and d["new"] == 0
                    for d in event["diagnostics"]), "Missing-line diagnostic failed")
            else:
                require(report["hashes"][1] == digest(payload), "Replacement differs from comparison")
                counts = {"unchanged": 21}
                if old.minute != edition.minute:
                    kind = "earlier" if old.minute > edition.minute else "later"
                    counts = {"unchanged": 14, kind: 7}
                require(report["counts"] == counts, "Missed a change or introduced false changes")
                expected.update(old=old.minute, new=edition.minute)
            self.metrics["reports"] += 1
        self.last_hash = digest(payload)
        self.record(expected, raw)
        self.now = due

    def interrupt(self, edition, *, rollback):
        # Fail after a report has been computed. Neither recovery path may
        # publish half of this observation or lose the preceding comparison.
        store = self.poller.store
        previous = store.status()
        self.http.serve(edition)

        def stop_before_commit(db, event, raw, replacement):
            Store.save(db, event, raw, replacement)
            require(raw and replacement, "Interruption must exercise a real replacement")
            require(store.status() == previous, "A reader saw uncommitted results")
            raise InterruptedError("Interrupted before commit")

        if rollback:
            with patch.object(run, "utcnow", side_effect=[self.now, self.now - RETRY]):
                self.poller.step()
        else:
            with patch.object(store, "save", new=stop_before_commit):
                self.poller.step()
        require(store.status() == previous, "Interrupted transaction became visible")
        require(self.poller.status().get("retrying") and self.poller.due == self.now + RETRY,
                "Unrecorded failure should block advice and retry")
        self.record({"blocked": True})
        self.metrics["clockRollbacks" if rollback else "interruptedWrites"] += 1
        self.now += RETRY
        self.check(edition, "updated")

    def exercise(self):
        # Each cycle encounters the same known faults on different service days.
        for cycle in range(8):
            initial = Edition(self.day())
            self.check(initial, "updated" if cycle else "baseline")
            self.check(initial, "unchanged")
            corrected = Edition(initial.day, 28)
            for _ in range(2):
                self.check(corrected, "unchanged", alias=initial)
            self.restart()
            self.check(corrected, "reissued", alias=initial)
            self.check(initial, "held", "reversed", alias=corrected)
            self.check(corrected, "unchanged", alias=initial)
            missing = Edition(self.day(), missing=True)
            self.check(missing, "held", "coverage")
            self.restart()
            self.check(missing, "held", "coverage")
            self.check(Edition(missing.day), "updated")
            self.check(self.base, "unchanged", published=self.day().isoformat())
            self.check(self.base, "unchanged", fault="noSignal")
            self.check(Edition(self.day()), "failed", "source", fault="offline")
            self.restart()
            self.check(Edition(self.day()), "failed", "source", fault="truncated")
            self.check(Edition(self.day()), "held", "invalid", fault="invalid")
            self.check(Edition(self.day(), 26), "updated", fault="retry")
            for _ in range(3):
                self.check(self.base, "unchanged")
            self.interrupt(Edition(self.day()), rollback=bool(cycle % 2))
            # The machine sleeps through six intervals. Exactly one catch-up.
            self.now += timedelta(hours=36)
            self.restart()
            self.check(Edition(self.day(), 29), "updated")
            self.metrics["sleepRecoveries"] += 1
            for day in range(6):
                for _ in range(3):
                    self.check(self.base, "unchanged")
                self.check(Edition(self.day(), 30 + (day // 2) % 2), "updated")
            for _ in range(3):
                self.check(self.base, "unchanged")

        # A prolonged interruption must surface expired data. Preserve the
        # reference, then compare a fresh file against its still-valid service.
        self.now += timedelta(days=9)
        self.restart()
        self.check(self.base, "held", "outdated")
        self.check(Edition(self.day(), 25), "updated")
        self.restart()
        store = self.poller.store
        with closing(store.connect()) as db:
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite damage")
        for event in self.events[-HISTORY:]:
            require(bool(store.report(event["id"])) == event["report"], "Retained report mismatch")
        return {"format": "monitor-endurance/1", "simulation": True,
                "start": run.iso(START), "end": self.events[-1]["checked"],
                "checks": len(self.events), "retained": HISTORY, "pruned": len(self.events) - HISTORY,
                "statuses": dict(self.statuses), "issues": dict(self.issues),
                "transport": dict(self.http.counts), "recovery": dict(self.metrics)}


def abrupt_exit(directory):
    """Stop a child with uncommitted report, history and reference writes."""
    path = directory / "crash"
    store = Store(path)
    transport = Transport()
    transport.serve(Edition(START.date()))
    with patch.object(source, "_open", new=transport):
        initial = run.check(store, now=START)
    require(initial["status"] == "baseline", "Missing crash-test baseline")
    with closing(store.connect()) as db:
        reference = store.baseline(db), store.progress(db)
    child = """
import os, sys
from pathlib import Path
from unittest.mock import patch
from validation.endurance.__main__ import Edition, Transport, Store, START, NORMAL, run, source

def interrupt(db, event, raw, replacement):
    Store.save(db, event, raw, replacement)
    if event["status"] == "updated" and raw and replacement:
        os._exit(73)

store = Store(Path(sys.argv[1]))
http = Transport()
http.serve(Edition((START + NORMAL).date(), 26))
with patch.object(source, "_open", new=http), patch.object(store, "save", new=interrupt):
    run.check(store, now=START + NORMAL)
"""
    result = subprocess.run([sys.executable, "-c", child, str(path)], timeout=30)
    require(result.returncode == 73, "Child did not reach the simulated power loss")
    recovered = Store(path)
    require(recovered.status()["events"] == [initial], "Incomplete event survived restart")
    with closing(recovered.connect()) as db:
        require((recovered.baseline(db), recovered.progress(db)) == reference,
                "Reference or chronology changed after abrupt exit")
    transport.serve(Edition((START + NORMAL).date(), 26))
    with patch.object(source, "_open", new=transport):
        final = run.check(recovered, now=START + NORMAL)
    require(final["status"] == "updated" and final["inputs"][0] == digest(reference[0][1]),
            "After restart, update used the wrong reference")
    return "rolled back, compared once on retry"


def evaluate():
    with TemporaryDirectory() as work:
        root = Path(work)
        replay = Replay(root / "watcher")
        with (patch.object(source, "_open", new=replay.http),
              patch.object(source.time, "sleep", new=lambda _: None),
              patch.object(run, "utcnow", new=lambda: replay.now),
              redirect_stdout(StringIO()), redirect_stderr(StringIO())):
            result = replay.exercise()
        result["abruptProcessExit"] = abrupt_exit(root)
        file = root / "observations.json"
        file.write_bytes(encode(replay.timeline))
        audit = subprocess.run(["node", "--experimental-strip-types", str(HERE / "check.mjs"), str(file)],
                               stdout=subprocess.PIPE, check=True, timeout=60)
        result["app"] = json.loads(audit.stdout)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the run with the recorded result")
    args = parser.parse_args()
    result = evaluate()
    if args.check:
        require(result == json.loads((HERE / "result.json").read_bytes()),
                "Endurance replay changed. Inspect the failed invariant or run without --check for counts.")
        print(f"Simulated {result['checks']} checks, {result['recovery']['reports']} comparisons, "
              f"{result['recovery']['restarts']} restarts and one abrupt process exit.")
        print(f"App read {result['app']['observations']} observations. Retained {result['retained']} checks.")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
