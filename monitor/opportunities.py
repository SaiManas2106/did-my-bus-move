"""Private, read-only view of the remaining opportunities to check pilot journeys."""

from datetime import UTC, date, datetime, timedelta

from .lag import publication_lag
from .run import stockholm_time
from .transition import PILOT
from .verification import verified_snapshot


def _nominal(row, due, step):
    # The pilot has only December departures, all in CET. Step in UTC so a
    # check retained before Stockholm's clock change cannot shift this series.
    start = datetime.fromisoformat(row["date"] + "T00:00:00+01:00")
    cutoff = datetime.fromisoformat(row["date"] + "T" + row["departure"] + ":00+01:00")
    slot = row["nextSlot"]
    starts = following = margin = None
    if slot in {"closed", "overdue", "unknown"}:
        # Never assume that a late watcher has resumed. An unknown first
        # start makes the rest of the sequence unknown as well.
        scenario = slot
    else:
        candidate = datetime.fromisoformat(due).astimezone(UTC)
        if candidate < start:
            whole, partial = divmod(start - candidate, step)
            candidate += step * (whole + bool(partial))
        starts = []
        while candidate < cutoff:
            if not starts:
                margin = int((cutoff - candidate).total_seconds())
            starts.append(stockholm_time(candidate).isoformat())
            candidate += step
        following = stockholm_time(candidate).isoformat()
        scenario = "noSlot" if not starts else "oneSlot" if len(starts) == 1 else "multipleSlots"
    return {"from": start.isoformat(), "untilExclusive": cutoff.isoformat(), "scenario": scenario,
            "estimatedStarts": starts, "firstAtOrAfter": following, "firstMarginSeconds": margin}


def read_opportunities(folder, now=None, interval_minutes=360, service_date=None):
    """Project possible starts separately from audited checks in the same read transaction."""
    if service_date is not None and not any(p["date"] == service_date for p in PILOT):
        raise ValueError("The pilot covers 14 to 20 December 2026")
    data, verified = verified_snapshot(folder, now, interval_minutes)
    lag = publication_lag(data)
    last = data["events"][0] if data["events"] else None
    # Acceptance and a fresh independent cross-check are distinct. A missing
    # second reading must not hide an accepted edition from the lag summary.
    accepted = next((e["acceptedVersion"] for e in reversed(lag["observations"])
                     if e["acceptedVersion"]), None)
    # A missing signal or failed attempt cannot close a previously observed gap.
    edition = lag["editions"][0] if lag["editions"] else None
    behind = None
    if edition and accepted:
        gap = date.fromisoformat(edition["published"]) - date.fromisoformat(accepted)
        behind = max(0, gap.days)
    step = timedelta(minutes=interval_minutes)
    rows = []
    for row in sorted(verified["rows"], key=lambda r: (r["date"], r["departure"])):
        if service_date is not None and row["date"] != service_date:
            continue
        rows.append({
            **{k: row[k] for k in ("date", "route", "departure", "window", "state")},
            "verifiedBefore": row["beforeCount"], "verifiedLater": row["laterCount"],
            "nominal": _nominal(row, verified["estimatedNext"], step),
        })
    # One poll can check both weekend journeys. Count each instant once.
    possible = sorted({t for r in rows for t in r["nominal"]["estimatedStarts"] or []})
    unknown = any(r["nominal"]["scenario"] in {"unknown", "overdue"} for r in rows)
    return {
        "format": "pilot-opportunities/1", "asOf": verified["asOf"],
        "historyPruned": verified["historyPruned"], "lastCheck": verified["lastCheck"],
        "latestSource": verified["latestSource"],
        "acceptedEdition": accepted,
        "latestAdvertisement": edition, "editionDaysBehind": behind,
        "schedule": {"intervalMinutes": interval_minutes, "estimatedNext": verified["estimatedNext"],
                     "retry": bool(last and last["status"] == "failed"),
                     "watcherStatus": "unknown", "firstInWindow": possible[0] if possible else None,
                     "distinctStartsInWindows": None if unknown else len(possible),
                     "assumptions": "Awake, running, no further failures and zero check duration. Estimates only."},
        "rows": rows,
    }


def readable_opportunities(result):
    schedule = result["schedule"]
    edition = result["latestAdvertisement"]
    source = result["latestSource"]
    states = {"closed": "Window closed", "unknown": "No check history",
              "overdue": "Estimate overdue, inspect the watcher", "noSlot": "No nominal start before departure",
              "oneSlot": "One possible start", "multipleSlots": "Multiple possible starts"}
    lines = [
        f"Pilot check opportunities · Stockholm · {result['asOf']}",
        f"Last recorded check · {result['lastCheck'] or 'none'} · {source['state'] if source else 'unknown'}",
        f"Last accepted edition · {result['acceptedEdition'] or 'unknown'}",
        f"Last advertised edition · {edition['published'] if edition else 'unknown'}",
    ]
    if result["editionDaysBehind"]:
        unit = "day" if result["editionDaysBehind"] == 1 else "days"
        lines.append(f"Archive behind by {result['editionDaysBehind']} calendar {unit} in retained records."
                     " Edition dates cannot measure publication delay.")
    if result["historyPruned"]:
        lines.append("Earlier history has expired. Some windows may lack evidence.")
    retry = "retry" if schedule["retry"] else "check"
    lines.extend([
        f"Estimated next {retry} · {schedule['estimatedNext'] or 'unknown'}"
        f" · regular interval {schedule['intervalMinutes']} min · watcher status unknown",
        f"First estimated start in the selected windows · {schedule['firstInWindow'] or 'none projected'}",
        "Keep the computer awake and the watcher running. Sleep, retries and processing time can shift all starts.",
        "A check must start on the travel date and finish strictly before departure. Estimates earn no credit.",
    ])
    for row in result["rows"]:
        nominal = row["nominal"]
        starts = nominal["estimatedStarts"]
        details = states[nominal["scenario"]]
        if starts:
            details += " · " + ", ".join(t[11:19] for t in starts)
        elif starts == []:
            details += " · next " + nominal["firstAtOrAfter"]
        lines.append(f"{row['date']} · Line {row['route']} · {row['departure']} · {row['state']} · {details}")
    lines.append("Published timetables cannot establish that a bus ran. This report sends no alerts.")
    return "\n".join(lines)
