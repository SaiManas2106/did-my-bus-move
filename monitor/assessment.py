"""What the monitor could establish on each travel date, using retained observations only."""
from datetime import date, datetime

from .run import MAX_AGE, stockholm_time


def _local(checked):
    return stockholm_time(datetime.fromisoformat(checked)).isoformat(timespec="seconds")


def _source(event):
    day, edition, signal = event["localDate"], event["version"], event["published"]
    age = (date.fromisoformat(day) - date.fromisoformat(edition)).days if edition else None
    if not edition:
        state = event["status"]
    elif not signal:
        state = "noSignal"
    elif edition < signal:
        state = "behind"
    elif not 0 <= age <= MAX_AGE:
        state = "stale"
    else:
        state = "aligned" if edition == signal else "newer"
    return {"version": edition, "published": signal, "ageDays": age, "state": state}


def _reading(event, row, index, cutoff):
    day = row["date"]
    checked = datetime.fromisoformat(event["checked"])
    source = _source(event)
    outcome = None
    # Attribute a cross-midnight poll to neither day's exact pre-departure
    # evidence. Its source readings may precede the day on which it completed.
    if source["state"] not in {"aligned", "newer"}:
        reason = source["state"]
    elif event["start"] != day or event["end"] < day:
        reason = "outsideWindow"
    elif day in event["skipped"]:
        reason = "skipped"
    elif not event["evidence"]:
        reason = "noCapture"
    else:
        reason = event["evidence"]["results"][index]["outcome"]
        if reason != "outside":
            outcome = reason
    return {"id": event["id"], "at": _local(event["checked"]), **source,
            "result": reason, "eligible": outcome is not None,
            "secondsToDeparture": int((cutoff - checked).total_seconds())}


def _verdict(checks, later_date):
    if not checks:
        return "gap" if later_date else "pending"
    results = {c["result"] for c in checks if c["eligible"]}
    if not results:
        return checks[-1]["result"]
    if len(results) > 1 or "conflict" in results:
        return "mixed"
    if "match" not in results:
        return next(iter(results))
    before = [c for c in checks if c["secondsToDeparture"] > 0]
    if not any(c["result"] == "match" for c in before):
        return "late"
    # A newer unverified reading before departure must not silently inherit
    # an older match, even if a later file matches after the cutoff.
    return "timely" if before[-1]["result"] == "match" else "interrupted"


def assess(week):
    """Produce a separate view so pilot-week/1 and its historical totals remain unchanged."""
    if week["format"] != "pilot-week/1":
        raise ValueError("Expected the pilot week report")
    events = week["observations"]
    rows = []
    for index, row in enumerate(week["rows"]):
        day = row["date"]
        # The pilot has only December departures, all in CET.
        cutoff = datetime.fromisoformat(day + "T" + row["departure"] + ":00+01:00")
        today = [_reading(e, row, index, cutoff) for e in events if e["localDate"] == day]
        later_date = bool(events and events[-1]["localDate"] > day)
        matches = [c for c in today if c["result"] == "match"]
        # The two observations bounding departure can be on adjacent days.
        # They measure gaps only. Neither can supply a missing service-day check.
        previous = following = None
        for event in events:
            if datetime.fromisoformat(event["checked"]) < cutoff:
                previous = event["checked"]
            else:
                following = event["checked"]
                break
        gap = None
        if previous and following:
            gap = int((datetime.fromisoformat(following) - datetime.fromisoformat(previous)).total_seconds())
        rows.append({
            **{k: row[k] for k in ("date", "route", "departure", "arrival")},
            "verdict": _verdict(today, later_date), "checks": today,
            "beforeMatches": sum(c["secondsToDeparture"] > 0 for c in matches),
            "laterMatches": sum(c["secondsToDeparture"] <= 0 for c in matches),
            "firstMatch": matches[0]["at"] if matches else None,
            "lastMatch": matches[-1]["at"] if matches else None,
            "lastBefore": _local(previous) if previous else None,
            "firstLater": _local(following) if following else None,
            "gapSeconds": gap,
        })
    return {"format": "pilot-assessment/1", "historyPruned": week["historyPruned"],
            "latestSource": _source(events[-1]) if events else None,
            "lastCheck": _local(events[-1]["checked"]) if events else None, "rows": rows}
