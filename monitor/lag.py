"""What the local monitor observed, bounded by the retained checks.

A publication date has no time of day. A failed transfer cannot establish that
a file was unavailable. Never extrapolate between polls or beyond the last one.
"""
from contextlib import closing
from datetime import date, datetime
import sqlite3

from .run import _identity, iso, stockholm_day
from .store import Store

TRANSITION = "2026-12-14"
ACCEPTED = {"baseline", "updated", "reissued", "unchanged"}


def _day(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected an ISO service or edition date")
    return value


def _elapsed(a, b):
    return int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())


def _edition(published, timeline):
    # These are observational cohorts. Multiple advertised dates can be
    # waiting on the same acceptance. Never sum their durations.
    first = next((i for i, row in enumerate(timeline) if row["published"] == published), None)
    signal = last = accepted = version = None
    behind = 0
    if first is not None:
        signal = timeline[first]["checked"]
        for row in timeline[first:]:
            available = row["acceptedVersion"]
            if available is None:
                continue
            if available >= published:
                accepted, version = row["checked"], available
                break
            behind += 1
            last = row["checked"]
    if version:
        outcome = "accepted" if version == published else "superseded"
    else:
        outcome = "pending" if behind else "unknown"
    return {
        "published": published, "firstSignal": signal, "lastBehind": last,
        "acceptedAt": accepted, "acceptedVersion": version, "outcome": outcome,
        "behindChecks": behind, "spanSeconds": _elapsed(signal, last) if last else None,
        "waitSeconds": _elapsed(signal, accepted) if last and outcome == "accepted" else None,
    }


def publication_lag(data, service_date=TRANSITION):
    """Derive a deterministic, read-only report from one local snapshot."""
    if data["mode"] != "local" or data.get("simulation"):
        raise ValueError("Archive demonstrations are ineligible for local measurements")
    _day(service_date)
    timeline = []
    signals = set()
    gap = missing = unusable = 0
    previous_signal = previous_version = ""
    for event in reversed(data["events"]):
        checked = event.get("checked")
        if not isinstance(checked, str):
            raise ValueError("Missing check timestamp")
        stamp = datetime.fromisoformat(checked)
        if stamp.tzinfo is None or iso(stamp) != checked:
            raise ValueError("Expected a UTC check timestamp")
        day = stockholm_day(stamp).isoformat()
        if timeline:
            previous = timeline[-1]["checked"]
            if checked < previous:
                raise ValueError("Checks are out of sequence")
            gap = max(gap, _elapsed(previous, checked))
        signal = event.get("published")
        if signal is not None:
            if not previous_signal <= _day(signal) <= day:
                raise ValueError("Inconsistent publication reading")
            signals.add(signal)
            previous_signal = signal
        else:
            missing += 1
        version = None
        if (event["status"] in ACCEPTED and event.get("issue") is None
                and _identity(event.get("version"), event.get("digest"))):
            version = _day(event["version"])
            if not previous_version <= version <= day:
                raise ValueError("Inconsistent accepted edition")
            previous_version = version
        else:
            unusable += 1
        covers = bool(version and event.get("start") and event.get("end")
                      and _day(event["start"]) <= service_date <= _day(event["end"])
                      and service_date not in event.get("skipped", []))
        timeline.append({
            "checked": checked, "localDate": day, "status": event["status"],
            "issue": event.get("issue"), "published": signal, "acceptedVersion": version,
            "coversDate": covers, "currentForDate": bool(covers and signal and version >= signal),
        })
    # The progress checkpoint survives pruning. It cannot supply timestamps.
    latest = data.get("latestPublication")
    if latest is not None:
        if latest < previous_signal or timeline and latest > timeline[-1]["localDate"]:
            raise ValueError("Inconsistent publication checkpoint")
        signals.add(_day(latest))
    before = [r["checked"] for r in timeline if r["localDate"] < service_date]
    after = [r["checked"] for r in timeline if r["localDate"] >= service_date]
    current = [r["checked"] for r in timeline if r["currentForDate"]]
    return {
        "format": "publication-lag/1", "checks": len(timeline),
        "firstCheck": timeline[0]["checked"] if timeline else None,
        "lastCheck": timeline[-1]["checked"] if timeline else None,
        "longestGapSeconds": gap, "missingSignals": missing, "unusableChecks": unusable,
        "historyPruned": data.get("historyPruned", False),
        "editions": [_edition(v, timeline) for v in sorted(signals, reverse=True)],
        "transition": {
            "date": service_date, "checksBefore": len(before), "checksOnOrAfter": len(after),
            "lastBefore": before[-1] if before else None,
            "firstOnOrAfter": after[0] if after else None,
            "coveringChecks": sum(r["coversDate"] for r in timeline),
            "currentChecks": len(current), "firstCurrent": current[0] if current else None,
        },
        "observations": timeline,
    }


def read_lag(folder, service_date=TRANSITION):
    """No Store initialization, schema changes, downloads or clock reads."""
    path = (folder / "monitor.sqlite3").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1.5)) as db:
        db.execute("BEGIN")
        return publication_lag(Store.snapshot(db), service_date)
