"""Read the actual departure clock separately from the retained-history assessment."""
from datetime import datetime

from .assessment import assess
from .run import next_due, poll_interval, stockholm_time
from .transition import PILOT, seconds


def _state(window, row, incomplete):
    # A usable later reading cannot certify a missing pre-departure check.
    verdict = row["verdict"]
    if verdict == "mixed":
        return verdict
    if incomplete:
        return "partialHistory"
    if window == "upcoming":
        return "pending"
    if window == "open":
        if not row["checks"]:
            return "waiting"
        return "provisional" if verdict == "timely" else verdict
    if verdict != "late" and not any(c["secondsToDeparture"] > 0 for c in row["checks"]):
        return "missed"
    return verdict


def _slot(window, now, start, cutoff, due):
    if window == "closed":
        return "closed"
    if due is None:
        return "unknown"
    if due < now:
        return "overdue"
    if due < start:
        return "beforeWindow"
    return "inWindow" if due < cutoff else "tooLate"


def review(week, now, interval_minutes, service_date=None, *, pilot_windows=False):
    """Report cutoffs as of this read. No polling, simulated readings or saved state."""
    local = stockholm_time(now).replace(microsecond=0)
    events = week["observations"]
    if events and datetime.fromisoformat(events[-1]["checked"]) > local:
        raise ValueError("The clock is behind the latest retained check")
    if service_date is not None and not any(p["date"] == service_date for p in PILOT):
        raise ValueError("The pilot covers 14 to 20 December 2026")
    first = datetime.fromisoformat(events[0]["checked"]) if events else None
    # The database contains no watcher heartbeat. An estimate must stay
    # separate from both actual checks and the server's own nextCheck.
    due = stockholm_time(next_due(events[-1], interval_minutes, pilot_windows=pilot_windows,
                                 now=local)) if events else None
    assessment = assess(week)
    rows = []
    for row in assessment["rows"]:
        day, departure = row["date"], row["departure"]
        if service_date is not None and day != service_date:
            continue
        # All nine dates are in December in Stockholm, UTC+01.
        start = datetime.fromisoformat(day + "T00:00:00+01:00")
        cutoff = datetime.fromisoformat(day + "T" + departure + ":00+01:00")
        window = "upcoming" if local < start else "open" if local < cutoff else "closed"
        incomplete = week["historyPruned"] and (not first or first >= start)
        before = [c for c in row["checks"] if c["secondsToDeparture"] > 0]
        later = row["checks"][len(before):]
        rows.append({
            **{k: row[k] for k in ("date", "route", "departure", "arrival", "verdict")},
            "window": window, "state": _state(window, row, incomplete),
            "partialHistory": incomplete, "beforeAttempts": len(before), "laterAttempts": len(later),
            "lastBefore": before[-1] if before else None, "lastLater": later[-1] if later else None,
            "intervalRisk": poll_interval(interval_minutes, start, pilot_windows) * 60 >= seconds(departure),
            "nextSlot": _slot(window, local, start, cutoff, due),
        })
    rows.sort(key=lambda r: (r["date"], r["departure"]))
    return {"format": "pilot-review/1", "asOf": local.isoformat(), "lastCheck": assessment["lastCheck"],
            "latestSource": assessment["latestSource"], "historyPruned": week["historyPruned"],
            "intervalMinutes": poll_interval(interval_minutes, local, pilot_windows),
            "estimatedNext": due.isoformat() if due else None,
            "rows": rows}


def readable(result):
    reasons = {
        "match": "times match", "different": "arrival differs", "missing": "no matching pair at this minute",
        "noService": "no records for this line", "noSignal": "no publication date",
        "noCapture": "no stored journey evidence", "outsideWindow": "different monitoring window",
        "outside": "date outside the file", "skipped": "date skipped", "access": "restricted access",
        "conflict": "conflicting records", "identity": "different stop name", "repeated": "repeated stop",
        "approximate": "uncertain time", "behind": "file behind advertised date", "stale": "file too old",
        "held": "file withheld", "failed": "check failed",
    }

    def attempt(label, check):
        if not check:
            return f"{label} none"
        return f"{label} {check['at'][11:19]} {reasons[check['result']]}"

    remarks = {
        "pending": "Travel date ahead", "waiting": "Window open, no reading yet",
        "provisional": "Match so far, window still open", "missed": "No check before departure",
        "partialHistory": "Earlier history expired", "timely": "Matched before departure",
        "late": "First match at or after departure", "mixed": "Contradictory timetable evidence",
        "interrupted": "Last attempt before departure inconclusive",
    }
    lines = [f"Pilot timetable review · Stockholm · {result['asOf']}",
             "Retained schedule checks only. They cannot establish that a bus ran.",
             "Latest check · " + (result["lastCheck"] or "none")]
    if source := result["latestSource"]:
        state = {"aligned": "edition dates agree", "newer": "accepted edition newer than advertised",
                 **reasons}[source["state"]]
        lines.append(f"Accepted {source['version'] or 'none'} · advertised {source['published'] or 'none'}"
                     f" · {state}")
    if result["estimatedNext"]:
        lines.append(f"Next estimate at a {result['intervalMinutes']}-minute interval · {result['estimatedNext']}"
                     " · watcher status unknown")
    if any(r["window"] != "closed" and r["intervalRisk"] for r in result["rows"]):
        lines.append("This interval can skip the window between midnight and departure.")
    for row in result["rows"]:
        label = remarks.get(row["state"], "Review needed")
        lines.append(f"{row['date']} · Line {row['route']} · {row['departure']} → {row['arrival']} · {label}")
        lines.append("  " + attempt("Last before", row["lastBefore"]) + " · " +
                     attempt("Last at or after", row["lastLater"]))
        if row["nextSlot"] == "tooLate":
            lines.append("  The next estimate is at or after departure.")
        elif row["nextSlot"] == "overdue":
            lines.append("  The estimated check time has passed.")
    return "\n".join(lines)
