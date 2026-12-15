"""One check, with an atomic transition from the old reference to the next."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import source
from .compare import IncompleteWindow, inspect_snapshot, compare
from .store import DAYS, ROUTES, MAX_REPORT, Store, IntegrityError, digest, encode

MAX_AGE = 7
REVALIDATE = timedelta(hours=24)
# Stockholm is on CET for all nine December pilot journeys. The upper
# boundary is exclusive because a check at departure is already too late.
PILOT_START = datetime.fromisoformat("2026-12-14T00:00:00+01:00")
PILOT_END = datetime.fromisoformat("2026-12-20T06:00:00+01:00")
PILOT_INTERVAL = 180
FAILURE_RETRY = timedelta(minutes=30)
MINIMUM_REGULAR = timedelta(minutes=60)
RECOVERY_MARGIN = timedelta(minutes=15)


def utcnow():
    return datetime.now(UTC)


def iso(moment):
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def poll_interval(interval, now, pilot_windows):
    if pilot_windows and PILOT_START <= now < PILOT_END:
        return min(interval, PILOT_INTERVAL)
    return interval


def after_check(checked, interval, pilot_windows):
    """Next start after a completed, non-failed poll. Never accelerate outside the pilot."""
    checked = checked.astimezone(UTC)
    normal = checked + timedelta(minutes=interval)
    if pilot_windows and interval > PILOT_INTERVAL and normal > PILOT_START:
        capped = max(PILOT_START.astimezone(UTC), checked + timedelta(minutes=PILOT_INTERVAL))
        if capped < PILOT_END:
            return capped
    return normal


@dataclass(frozen=True)
class PollPlan:
    due: datetime
    regular: datetime
    publication_cutoff: datetime | None = None


def poll_plan(event, interval, *, pilot_windows=False, now=None):
    """Choose one next poll. No part of a plan counts as an observation."""
    checked = datetime.fromisoformat(event["checked"])
    if checked.tzinfo is None:
        raise ValueError("Check timestamps must include an offset")
    if event["status"] == "failed":
        retry = checked + min(timedelta(minutes=interval), FAILURE_RETRY)
        return PollPlan(retry, retry)
    # A computer waking after the last cutoff must drop a missed three-hour
    # slot. Resume the normal schedule from the last real completion.
    active = pilot_windows and (now is None or now < PILOT_END)
    regular = after_check(checked, interval, active)
    normal = PollPlan(regular, regular)
    # A usable ZIP can still have no matching publication signal. In the
    # pilot only, move the next check forward if the normal start would
    # leave no time for a subsequent failure retry. A hold stays a hold.
    if (not active or not PILOT_START <= checked < PILOT_END
            or event["status"] not in {"baseline", "updated", "reissued", "unchanged"}
            or not _day(event.get("version")) or event.get("version") == event.get("published")):
        return normal
    # The bounded pilot runs entirely on Stockholm winter time.
    local_day = checked.astimezone(PILOT_START.tzinfo).date().isoformat()
    if event.get("start") != local_day:
        return normal
    # Use the same journey inventory as the evidence reader. Import here to
    # avoid the transition -> lag -> run module cycle at startup.
    from .transition import PILOT
    departures = sorted(row["departure"] for row in PILOT if row["date"] == local_day)
    for departure in departures:
        cutoff = datetime.fromisoformat(f"{local_day}T{departure}:00+01:00")
        if regular + FAILURE_RETRY < cutoff or (now is not None and now >= cutoff):
            continue
        # Leave room for a retry and some processing time when possible.
        # Even with persistent disagreement, no second accelerated poll can
        # fit this cutoff after one completion in the final 45 minutes.
        candidate = max(checked + MINIMUM_REGULAR, cutoff - FAILURE_RETRY - RECOVERY_MARGIN)
        if candidate < min(regular, cutoff):
            return PollPlan(candidate.astimezone(UTC), regular, cutoff)
    return normal


def next_due(event, interval, *, pilot_windows=False, now=None):
    return poll_plan(event, interval, pilot_windows=pilot_windows, now=now).due


def stockholm_time(moment):
    if moment.tzinfo is None:
        raise ValueError("Check timestamps must include an offset")
    try:
        return moment.astimezone(ZoneInfo("Europe/Stockholm"))
    except ZoneInfoNotFoundError:
        # Windows Python often has no IANA database. Use the modern EU rule
        # only for this project's dates. Transitions are at 01:00 UTC.
        current = moment.astimezone(UTC)

        def transition(month):
            last = datetime(current.year, month, monthrange(current.year, month)[1], 1, tzinfo=UTC)
            return last - timedelta(days=(last.weekday() + 1) % 7)

        hours = 2 if transition(3) <= current < transition(10) else 1
        return current.astimezone(timezone(timedelta(hours=hours)))


def stockholm_day(moment):
    return stockholm_time(moment).date()


class Hold(Exception):
    """No checkpoint advancement for a questionable input."""


class ClockRollback(OSError):
    """Do not append out-of-order observations to the public history."""


def _day(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _identity(version, fingerprint):
    return (_day(version) and isinstance(fingerprint, str)
            and bool(re.fullmatch("[a-f0-9]{64}", fingerprint)))


def _valid_checkpoint(meta):
    return (isinstance(meta, dict) and meta.get("scope") == list(ROUTES)
            and _identity(meta.get("date"), meta.get("sha256")))


def _published(progress, signal, today):
    # A missing/regressing version signal cannot cancel a previously seen gap.
    # Never present the previous reading as a fresh response.
    if _day(signal) and progress["published"] <= signal <= today.isoformat():
        progress["published"] = signal
        return signal
    return None


def _observe(progress, version, fingerprint):
    # Remember only hashes for the newest edition. Older dates are blocked by
    # date alone. Include a held candidate so a stale cache cannot erase it.
    if version > progress["archive"]:
        progress.update(archive=version, hashes=[])
    if version == progress["archive"]:
        if fingerprint in progress["hashes"]:
            progress["hashes"].remove(fingerprint)
        progress["hashes"].append(fingerprint)


def _restore_progress(history, old, cached, today):
    """First check after an upgrade. Retained events may predate the checkpoints."""
    progress = {"published": "", "archive": "", "hashes": [], "probe": None}
    for event in reversed(history):
        _published(progress, event.get("published"), today)
        if (event.get("status") in {"baseline", "updated", "reissued", "unchanged"}
                and _identity(event.get("version"), event.get("digest"))):
            _observe(progress, event["version"], event["digest"])
    for meta in (old, cached):
        if meta:
            _observe(progress, meta["date"], meta["sha256"])
    return progress


def _request_metadata(progress, previous, when):
    # Validators are cheap but can be reused incorrectly after a correction.
    # Limit forced requests even through restart, failed downloads and holds.
    if previous and (previous.get("etag") or previous.get("modified")):
        probe = progress["probe"]
        if not probe or when - datetime.fromisoformat(probe) >= REVALIDATE:
            progress["probe"] = iso(when)
            return {**previous, "refresh": True}
    return previous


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
    if incoming.get("modifiedFloor"):
        metadata["modifiedFloor"] = incoming["modifiedFloor"]
    return {**metadata, "scope": list(ROUTES)}


def _resolve_download(incoming, cached, cached_zip, scratch):
    """Rehydrate a pending file only when the response confirms its identity."""
    if (not isinstance(incoming, dict) or not _identity(incoming.get("date"), incoming.get("sha256"))
            or "path" not in incoming
            or (incoming["path"] is not None and not isinstance(incoming["path"], Path))):
        raise Hold("invalid")
    downloaded = incoming["path"] is not None
    if not cached or downloaded and incoming["sha256"] != cached["sha256"]:
        return incoming, downloaded
    if incoming["sha256"] != cached["sha256"] or incoming["date"] != cached["date"]:
        raise Hold("integrity")
    if downloaded:
        if incoming["path"].read_bytes() != cached_zip:
            raise Hold("integrity")
    else:
        incoming = {**incoming, "path": scratch / "pending.zip"}
        incoming["path"].write_bytes(cached_zip)
    return incoming, downloaded


def _evaluate(event, old, baseline, incoming, today, start, scratch, rebaseline, progress):
    version, fingerprint = incoming["date"], incoming["sha256"]
    released = date.fromisoformat(version)
    event.update(version=version, digest=fingerprint)
    if released > today:
        raise Hold("future")
    superseded = version == progress["archive"] and fingerprint in progress["hashes"][:-1]
    if superseded or version < progress["archive"] or old and version < old["date"]:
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
        try:
            inspected = inspect_snapshot(new_path, start, DAYS, set(ROUTES), expected_version=version)
        except IncompleteWindow as exc:
            # A verified but incomplete file still establishes chronology. Recheck
            # it as the window rolls, without inventing a comparison or a baseline.
            raise Hold("comparison") from exc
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


def check(store: Store, *, fetch=None, advertised=None, now=None, start=None, rebaseline=False,
          scheduled_interval=None, capture_week=False, pilot_windows=False):
    """Check all three lines for seven Stockholm service days. Never send alerts.

    The optional dependencies allow an isolated deterministic replay. Production
    records the completion time and uses the service day at the start of polling.
    A scheduled check returns None if another process already covered this slot.
    Explicit once and rebaseline commands remain immediate.
    """
    when = now or utcnow()
    today = stockholm_day(when)
    start = start or today
    event = {"status": "failed", "version": None, "published": None, "previous": None,
             "digest": None, "start": start.isoformat(), "end": (start + timedelta(days=DAYS-1)).isoformat(),
             "issue": None, "report": False, "inputs": None, "skipped": [], "diagnostics": []}
    raw = replacement = progress = None
    with store.writer() as db:
        history = store.history(db)
        # A second watcher can be waiting on the same writer lock. Recheck
        # the due time inside the transaction, before either network request.
        if scheduled_interval is not None and history and when < next_due(
                history[0], scheduled_interval, pilot_windows=pilot_windows, now=when):
            return None
        if history and iso(when) < history[0].get("checked", ""):
            raise ClockRollback("Clock behind the last recorded check")
        try:
            old, baseline = store.baseline(db)
            if old is not None:
                if not _valid_checkpoint(old):
                    raise Hold("integrity")
                event["previous"] = old["date"]
            # A rejected download may validate again on the next service day.
            # Keep its conditional request headers independent of the reference.
            try:
                cached, cached_zip = store.baseline(db, candidate=True)
                if cached is not None and not _valid_checkpoint(cached):
                    raise IntegrityError("Stored candidate is outside the monitored scope")
            except IntegrityError:
                db.execute("DELETE FROM candidate")
                cached, cached_zip = None, None
            progress = store.progress(db)
            if progress is None:
                progress = _restore_progress(history, old, cached, today)
            event["published"] = _published(progress, (advertised or source.read_published)(), today)
            with TemporaryDirectory(dir=store.directory) as tmp:
                scratch = Path(tmp)
                previous = _request_metadata(progress, cached or old, when)
                incoming = (fetch or source.fetch_latest)(scratch, today, previous=previous, routes=set(ROUTES))
                incoming, downloaded = _resolve_download(incoming, cached, cached_zip, scratch)
                try:
                    raw, replacement = _evaluate(event, old, baseline, incoming, today, start, scratch,
                                                 rebaseline, progress)
                except Hold as exc:
                    if str(exc) not in {"outdated", "comparison"} or incoming["path"] is None:
                        raise
                    event.update(status="held", issue=str(exc))
                if event["status"] == "held":
                    store.checkpoint(db, (_metadata(incoming), incoming["path"].read_bytes()), candidate=True)
                _observe(progress, event["version"], event["digest"])
                if downloaded:
                    progress["probe"] = iso(when)
        except source.ReversedSource as exc:
            event.update(status="held", issue="reversed", version=exc.version)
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
        if capture_week and not event["issue"]:
            from .transition import capture, DATES
            if start <= max(DATES) and start + timedelta(days=DAYS-1) >= min(DATES):
                payload = replacement[1] if replacement else baseline
                evidence = capture(payload, event["version"], event["start"])
                if evidence:
                    event["pilotEvidence"] = evidence
                    from .verification import cross_check
                    proof = cross_check(payload, event["version"], evidence)
                    if proof:
                        event["pilotVerification"] = proof
        event["checked"] = iso(now or utcnow())
        if event["checked"] < iso(when):
            raise ClockRollback("Clock moved backwards during the check")
        if progress is not None:
            store.save_progress(db, progress)
        store.save(db, event, raw, replacement)
    return event
