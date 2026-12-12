"""One check, with an atomic transition from the old reference to the next."""
from calendar import monthrange
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import source
from .compare import inspect_snapshot, compare
from .store import DAYS, ROUTES, MAX_REPORT, Store, IntegrityError, digest, encode

MAX_AGE = 7


def utcnow():
    return datetime.now(UTC)


def iso(moment):
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def stockholm_day(moment):
    if moment.tzinfo is None:
        raise ValueError("Check timestamps must include an offset")
    try:
        return moment.astimezone(ZoneInfo("Europe/Stockholm")).date()
    except ZoneInfoNotFoundError:
        # Windows Python often has no IANA database. Use the modern EU rule
        # only for this project's dates. Transitions are at 01:00 UTC.
        current = moment.astimezone(UTC)

        def transition(month):
            last = datetime(current.year, month, monthrange(current.year, month)[1], 1, tzinfo=UTC)
            return last - timedelta(days=(last.weekday() + 1) % 7)

        hours = 2 if transition(3) <= current < transition(10) else 1
        return (current + timedelta(hours=hours)).date()


class Hold(Exception):
    """No checkpoint advancement for a questionable input."""


def _validate_report(report, old, new, previous, version):
    if (report["hashes"] != [digest(old), digest(new)] or
            report["quality"]["versions"] != [previous, version]):
        raise Hold("integrity")
    raw = encode(report)
    if (len(raw) > MAX_REPORT or len(report["rows"]) > 20_000 or
            any(side and len(side["calls"]) > 500 for row in report["rows"]
                for side in (row["before"], row["after"]))):
        raise Hold("comparison")
    return raw


def _metadata(incoming):
    metadata = {k: incoming.get(k) for k in ("date", "url", "sha256", "etag", "modified")}
    return {**metadata, "scope": list(ROUTES)}


def _evaluate(event, old, baseline, incoming, today, start, scratch, rebaseline):
    if (not isinstance(incoming, dict) or not isinstance(incoming.get("date"), str)
            or not isinstance(incoming.get("sha256"), str) or "path" not in incoming
            or (incoming["path"] is not None and not isinstance(incoming["path"], Path))):
        raise Hold("invalid")
    version, fingerprint = incoming["date"], incoming["sha256"]
    released = date.fromisoformat(version)
    if released.isoformat() != version or not re.fullmatch("[a-f0-9]{64}", fingerprint):
        raise Hold("invalid")
    event.update(version=version, digest=fingerprint)
    if released > today:
        raise Hold("future")
    if old and version < old["date"]:
        raise Hold("reversed")
    if (today - released).days > MAX_AGE:
        raise Hold("outdated")
    new_path = incoming["path"]
    same = old and old["sha256"] == fingerprint
    if same and old["date"] != version:
        raise Hold("integrity")
    if new_path is None:
        if not same:
            raise Hold("integrity")
        new_path = scratch / "retained.zip"
        new_path.write_bytes(baseline)
    payload = new_path.read_bytes()
    if same and payload != baseline:
        raise Hold("integrity")
    metadata = _metadata(incoming)
    raw = None
    if not old or same or rebaseline:
        inspected = inspect_snapshot(new_path, start, DAYS, set(ROUTES))
        if inspected["version"] != version:
            raise Hold("invalid")
        event["skipped"] = [s for s, counts in inspected["daily"].items() if not any(counts.values())]
        if old and rebaseline and not same:
            event.update(resetFrom=old["date"], previous=None)
        event["status"] = "unchanged" if same else "baseline"
    else:
        old_path = scratch / "accepted.zip"
        old_path.write_bytes(baseline)
        try:
            result = compare(old_path, new_path, start, DAYS, set(ROUTES))
        except ValueError as exc:
            raise Hold("comparison") from exc
        raw = _validate_report(result["report"], baseline, payload, old["date"], version)
        event.update(report=True, inputs=result["report"]["hashes"],
                     skipped=result["skipped"], diagnostics=result["diagnostics"])
        if result["diagnostics"]:
            event.update(status="held", issue="coverage")
            return raw, None
        event["status"] = "reissued" if version == old["date"] else "updated"
    return raw, (metadata, payload) if metadata != old else None


def check(store: Store, *, fetch=None, advertised=None, now=None, start=None, rebaseline=False):
    """Check all three lines for seven Stockholm service days. Never send alerts.

    The optional dependencies allow an isolated deterministic replay. Production
    records the completion time and uses the service day at the start of polling.
    """
    when = now or utcnow()
    today = stockholm_day(when)
    start = start or today
    event = {"status": "failed", "version": None, "published": None, "previous": None,
             "digest": None, "start": start.isoformat(), "end": (start + timedelta(days=DAYS-1)).isoformat(),
             "issue": None, "report": False, "inputs": None, "skipped": [], "diagnostics": []}
    raw = replacement = None
    with store.writer() as db:
        try:
            old, baseline = store.baseline(db)
            if old:
                if old["scope"] != list(ROUTES):
                    raise Hold("integrity")
                event["previous"] = old["date"]
            event["published"] = (advertised or source.read_published)()
            # A rejected download may validate again on the next service day.
            # Keep its conditional request headers independent of the reference.
            try:
                cached, cached_zip = store.baseline(db, candidate=True)
            except IntegrityError:
                db.execute("DELETE FROM candidate")
                cached = None
            with TemporaryDirectory(dir=store.directory) as tmp:
                scratch = Path(tmp)
                incoming = (fetch or source.fetch_latest)(scratch, today, previous=cached or old, routes=set(ROUTES))
                if cached and isinstance(incoming, dict) and incoming.get("path") is None:
                    if (incoming.get("sha256"), incoming.get("date")) != (cached["sha256"], cached["date"]):
                        raise Hold("integrity")
                    incoming = {**incoming, "path": scratch / "pending.zip"}
                    incoming["path"].write_bytes(cached_zip)
                try:
                    raw, replacement = _evaluate(event, old, baseline, incoming, today, start, scratch, rebaseline)
                except Hold as exc:
                    if str(exc) in {"outdated", "comparison"} and incoming["path"] is not None:
                        store.checkpoint(db, (_metadata(incoming), incoming["path"].read_bytes()), candidate=True)
                    raise
                if event["issue"] == "coverage":
                    store.checkpoint(db, (_metadata(incoming), incoming["path"].read_bytes()), candidate=True)
        except source.InvalidSource:
            event.update(status="held", issue="invalid")
        except source.SourceError:
            event.update(status="failed", issue="source")
        except IntegrityError:
            event.update(status="failed", issue="integrity")
        except Hold as exc:
            event.update(status="held", issue=str(exc))
        except ValueError:
            event.update(status="held", issue="invalid")
        except OSError:
            event.update(status="failed", issue="storage")
        if event["status"] == "failed":
            raw = replacement = None
            event.update(report=False, inputs=None, skipped=[], diagnostics=[])
        event["checked"] = iso(now or utcnow())
        seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM checks").fetchone()[0]
        event["id"] = digest(encode([seq, event, digest(raw) if raw else None]))[:24]
        store.save(db, event, raw, replacement)
    return event
