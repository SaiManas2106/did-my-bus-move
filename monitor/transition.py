"""Audit the nine advertised journeys separately from monitor acceptance and rider advice."""
from contextlib import closing
from datetime import date
from functools import lru_cache
from io import BytesIO
import json
import sqlite3

from engine.gtfs import FeedInfo, read_feed
from .compare import AGENCY
from .lag import publication_lag
from .store import IntegrityError, ROUTES, Store, digest, encode


# Public stop IDs in the filtered Sverige 2 files. The browser independently
# checks the dates, lines and scheduled times against the rider cards.
PILOT = [
    {"date": f"2026-12-{day}", "route": route, "fromId": origin, "toId": destination,
     "from": first, "to": last, "departure": depart, "arrival": arrive}
    for days, route, origin, destination, first, last, depart, arrive in (
        (range(14, 19), "600", "740000069", "740020510", "Ronneby Resecentrum", "Karlskrona Kungsplan", "05:28", "05:59"),
        (range(19, 21), "150", "740000104", "740001537", "Kallinge torg", "Bergåsa station", "06:00", "06:43"),
        (range(19, 21), "1", "740032193", "740031870", "Lyckeby Slottsbacken", "Saltö", "05:16", "05:48"),
    )
    for day in days
]
DATES = {date.fromisoformat(r["date"]) for r in PILOT}


def seconds(clock):
    return int(clock[:2]) * 3600 + int(clock[3:]) * 60


def _result(row, journeys):
    if journeys is None:
        return {"outcome": "outside", "records": []}
    services = [j for j in journeys if j.agency == AGENCY and j.route == row["route"]]
    records = []
    for journey in services:
        # Keep child stops separate. A parent identifier alone does not establish a platform.
        starts = [i for i, c in enumerate(journey.stops) if (c.source_id or c.stop_id) == row["fromId"]]
        ends = [i for i, c in enumerate(journey.stops) if (c.source_id or c.stop_id) == row["toId"]]
        if not any(journey.stops[i].departure == seconds(row["departure"]) for i in starts):
            continue
        if not ends or starts[0] >= ends[-1]:
            continue
        a, b = journey.stops[starts[0]], journey.stops[ends[0]]
        arrival = b.arrival
        if len(starts) != 1 or len(ends) != 1:
            reason, arrival = "repeated", None
        elif a.name.casefold() != row["from"].casefold() or b.name.casefold() != row["to"].casefold():
            reason = "identity"
        elif not a.pickup or not b.dropoff:
            reason = "access"
        elif not a.exact or not b.exact or arrival is None:
            reason = "approximate"
        elif arrival != seconds(row["arrival"]):
            reason = "different"
        else:
            reason = "match"
        records.append({"trip": journey.trip_id, "arrival": arrival, "reason": reason})
    kinds = {r["reason"] for r in records}
    if not kinds:
        outcome = "missing" if services else "noService"
    elif len(kinds) > 1:
        outcome = "conflict"
    else:
        outcome = next(iter(kinds))
    return {"outcome": outcome, "records": sorted(records, key=lambda r: r["trip"])}


@lru_cache(maxsize=1)
def _audit(payload, version, start):
    # Reuse the normal service-calendar, permission, timepoint and sequence checks.
    # An already verified service day anchors parsing when the whole pilot is out of range.
    info = FeedInfo()
    trips = read_feed(BytesIO(payload), {date.fromisoformat(start)}, set(ROUTES), agency=AGENCY,
                      optional_dates=DATES, metadata=info)
    if info.version != version:
        raise IntegrityError("Pilot file version differs from the accepted edition")
    results = [_result(row, trips.get(date.fromisoformat(row["date"]))) for row in PILOT]
    # Keep optional evidence inside the dashboard's bounded manifest even on anomalous files.
    if any(len(r["records"]) > 32 or any(len(c["trip"]) > 128 for c in r["records"]) for r in results):
        raise ValueError("Too many candidate records")
    raw = encode({"sha256": digest(payload), "results": results})
    if len(raw) > 18000:
        raise ValueError("Oversized journey evidence")
    return raw


def capture(payload, version, start):
    # A bad optional date must not change the monitor's decision for its own window.
    try:
        return json.loads(_audit(payload, version, start))
    except (ValueError, TypeError, OSError):
        return None


def _counts(checks, row, index):
    day = row["date"]
    covered = [e for e in checks if e["version"] and e["start"] <= day <= e["end"] and day not in e["skipped"]]
    current = [e for e in covered if e["published"] and e["version"] >= e["published"]]
    measured = [e for e in current if e["evidence"]]
    matched = [e for e in measured if e["evidence"]["results"][index]["outcome"] == "match"]
    # All nine departures are in December, when Stockholm is one hour ahead of UTC.
    cutoff = f"{day}T{int(row['departure'][:2])-1:02d}{row['departure'][2:]}:00Z"
    return {"checks": len(checks), "covered": len(covered), "current": len(current),
            "measured": len(measured), "matched": len(matched),
            "beforeDeparture": sum(e["checked"] < cutoff for e in matched)}


def summarize(data, baseline):
    lag = publication_lag(data)
    checks = []
    for event, reading in zip(reversed(data["events"]), lag["observations"], strict=True):
        version = reading["acceptedVersion"]
        checks.append({
            "id": event["id"], "checked": event["checked"], "localDate": reading["localDate"],
            "status": event["status"], "published": event["published"], "version": version,
            "digest": event["digest"] if version else None, "start": event["start"], "end": event["end"],
            "skipped": event["skipped"], "evidence": event.get("pilotEvidence") if version else None,
        })
    rows = []
    for i, row in enumerate(PILOT):
        before = [e for e in checks if e["localDate"] < row["date"]]
        rows.append({**row, "before": _counts(before, row, i),
                     "onOrAfter": _counts(checks[len(before):], row, i)})
    return {"format": "pilot-week/1", "historyPruned": lag["historyPruned"],
            "baseline": baseline, "rows": rows, "observations": checks}


def snapshot(data, db):
    # Re-read the current baseline for pre-upgrade databases. Never infer that an
    # earlier check examined particular journeys just because its file was accepted.
    latest = next((e for e in data["events"] if not e["issue"] and e.get("digest")), None)
    baseline = None
    if latest:
        meta, payload = Store.baseline(db)
        if (not meta or meta["date"] != latest["version"] or meta["sha256"] != latest["digest"]
                or meta["scope"] != list(ROUTES)):
            raise IntegrityError("Pilot baseline is inconsistent with retained checks")
        evidence = capture(payload, meta["date"], latest["start"])
        if not evidence or ("pilotEvidence" in latest and latest["pilotEvidence"] != evidence):
            raise IntegrityError("Cannot verify accepted pilot evidence")
        baseline = {"id": latest["id"], "version": latest["version"],
                    "checked": latest["checked"], "digest": latest["digest"], "evidence": evidence}
    return summarize(data, baseline)


def read_transition(folder):
    path = (folder / "monitor.sqlite3").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1.5)) as db:
        db.execute("BEGIN")
        return snapshot(Store.snapshot(db), db)
