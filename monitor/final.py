"""One private pilot-week report, from a single read-only monitor snapshot."""
from datetime import datetime

from .assessment import assess
from .lag import publication_lag
from .opportunities import project_opportunities, recheck_note
from .run import PILOT_END, next_due, stockholm_time
from .store import HISTORY
from .transition import PILOT, seconds
from .verification import verified_week

STATES = ("verified", "pending", "provisional", "missed", "late", "changed",
          "inconsistent", "pruned", "lag", "unverified")
LIMITS = [
    "Only closed windows with matching on-time evidence from both readers earn credit.",
    "Both readers use one timetable source. The records cannot establish that a bus ran.",
    "Estimated starts depend on an awake computer and a running watcher. They earn no credit.",
    "This report cannot measure passenger demand or false warnings. It never authorizes alerts.",
]


def _attempt(checks, proof, events, index):
    """Describe the last attempt on one side of boarding without exporting raw file or trip IDs."""
    if not checks and not proof:
        return None
    if not checks or not proof or checks[-1]["id"] != proof["id"]:
        raise ValueError("Disagreement on which observation was last")
    check = checks[-1]
    event = events[check["id"]]
    detail = {k: check[k] for k in ("at", "version", "published", "ageDays", "secondsToDeparture",
                                    "state", "result")}
    detail["verification"] = proof["state"]
    detail["issue"] = event["issue"]
    # Preserve the measured discrepancy. An absent service, uncertain time,
    # missing proof or stale publication cannot supply a changed arrival.
    if check["result"] == "different" and check["state"] == "aligned" and proof["state"] == "uncertain":
        records = event["pilotEvidence"]["results"][index]["records"]
        if (records and all(r["reason"] == "different" and type(r["arrival"]) is int
                            and r["arrival"] == records[0]["arrival"] >= 0 for r in records)):
            arrival = records[0]["arrival"]
            if arrival != seconds(PILOT[index]["arrival"]):
                detail["observedArrival"] = f"{arrival//3600:02}:{arrival//60%60:02}:{arrival%60:02}"
    return detail


def _outcome(primary, proof, before):
    state = proof["state"]
    if state == "partialHistory":
        return "pruned"
    if state in {"invalid", "mixed", "disagrees"} or primary["verdict"] == "mixed":
        return "inconsistent"
    if proof["window"] == "upcoming":
        return "pending"
    if state in {"verified", "provisional"}:
        # The primary reader permits a newer file, the cross-check requires
        # exact alignment. Both must identify the same last eligible attempt.
        if (primary["verdict"] != "timely" or not proof["beforeCount"] or not before
                or before["verification"] != "verified" or before["result"] != "match"
                or before["state"] != "aligned" or before["secondsToDeparture"] <= 0):
            return "inconsistent"
        return "verified" if proof["window"] == "closed" else "provisional"
    if proof["window"] == "closed" and proof["laterCount"] and not proof["beforeCount"]:
        return "late"
    if not before:
        return "missed" if proof["window"] == "closed" else "pending"
    if before["state"] == "behind":
        return "lag"
    if "observedArrival" in before:
        return "changed"
    return "unverified"


def retry_history(events, day, departure):
    """Derive the nominal retry from an actual failure, never an assumed attempt.

    All supported intervals retry after 30 minutes. Use the immediately
    following completion, including failures and manual checks. Neither its
    start time nor the reason for a gap can be recovered from this history.
    """
    start = datetime.fromisoformat(day + "T00:00:00+01:00")
    cutoff = datetime.fromisoformat(day + "T" + departure + ":00+01:00")
    rows = []
    for i, event in enumerate(events):
        if event["status"] != "failed":
            continue
        at = stockholm_time(datetime.fromisoformat(event["checked"]))
        if not start <= at < cutoff:
            continue
        due = stockholm_time(next_due(event, 60))
        following = events[i - 1] if i else None  # newest first
        after = stockholm_time(datetime.fromisoformat(following["checked"])) if following else None
        if after and after < at:
            raise ValueError("Invalid completion order")
        rows.append({"failedAt": at.isoformat(), "issue": event["issue"], "due": due.isoformat(),
                     "dueBeforeDeparture": due < cutoff,
                     "nextCompletion": after.isoformat() if after else None,
                     "nextStatus": following["status"] if following else None,
                     "nextBeforeDeparture": after < cutoff if after else None})
    return rows[::-1]


def _rows(data, week, verified, forecasts):
    assessment = assess(week)
    events = {e["id"]: e for e in data["events"]}
    by_key = {(r["date"], r["route"]): r for r in forecasts["rows"]}
    if len(PILOT) != 9 or len(by_key) != 9:
        raise ValueError("Expected the nine pilot departures")
    output = []
    for i, (target, primary, proof) in enumerate(zip(PILOT, assessment["rows"], verified["rows"], strict=True)):
        if any(target[k] != primary[k] or target[k] != proof[k] for k in ("date", "route", "departure", "arrival")):
            raise ValueError("Pilot row identity changed")
        forecast = by_key[target["date"], target["route"]]
        checks = primary["checks"]
        split = sum(c["secondsToDeparture"] > 0 for c in checks)
        before = _attempt(checks[:split], proof["lastBefore"], events, i)
        later = _attempt(checks[split:], proof["lastLater"], events, i)
        output.append({
            **{k: target[k] for k in ("date", "route", "from", "to", "departure", "arrival")},
            "window": proof["window"], "state": _outcome(primary, proof, before),
            "verdict": primary["verdict"], "verification": proof["state"],
            "archive": proof["archive"]["state"] if proof["archive"] else None,
            "attemptsBefore": split, "attemptsLater": len(checks)-split,
            "verifiedBefore": proof["beforeCount"], "verifiedLater": proof["laterCount"],
            "lastBefore": before, "lastLater": later, "nominal": forecast["nominal"],
            "retries": retry_history(data["events"], target["date"], target["departure"]),
        })
    return sorted(output, key=lambda row: (row["date"], row["departure"]))


def read_final(folder, now=None, interval_minutes=360, *, pilot_windows=False):
    """Use actual service dates, strict source alignment and two readers for timely credit."""
    data, week, verified = verified_week(folder, now, interval_minutes, pilot_windows=pilot_windows)
    lag = publication_lag(data)
    forecasts = project_opportunities(data, verified, lag, interval_minutes, pilot_windows=pilot_windows)
    rows = _rows(data, week, verified, forecasts)
    counts = {state: sum(r["state"] == state for r in rows) for state in STATES}
    closed = sum(r["window"] == "closed" for r in rows)
    ended = datetime.fromisoformat(verified["asOf"]) >= PILOT_END
    if ended != (closed == 9) or sum(counts.values()) != 9 or counts["verified"] > closed:
        raise ValueError("Inconsistent pilot cutoffs or accounting")
    complete = ended and counts["verified"] == 9
    return {
        "format": "pilot-final/1", "asOf": verified["asOf"], "finalCutoff": PILOT_END.isoformat(),
        "status": "complete" if complete else "incomplete" if ended else "provisional",
        "summary": {
            "total": len(rows), "closed": closed, "open": sum(r["window"] == "open" for r in rows),
            "upcoming": sum(r["window"] == "upcoming" for r in rows),
            "archiveMatches": sum(r["archive"] == "verified" for r in rows),
            "states": counts, "timelyVerified": counts["verified"],
            "maximumTimely": counts["verified"] + len(rows) - closed,
        },
        "readiness": {"allWindowsClosed": ended, "allTimelyVerified": complete,
                      "unresolved": [k for k in STATES if k != "verified" and counts[k]],
                      "passengerAlertsAuthorized": False},
        "history": {"retained": lag["checks"], "limit": HISTORY, "pruned": lag["historyPruned"],
                    "firstCheck": lag["firstCheck"], "lastCheck": lag["lastCheck"],
                    "longestGapSeconds": lag["longestGapSeconds"], "missingSignals": lag["missingSignals"],
                    "unusableChecks": lag["unusableChecks"]},
        "source": {k: forecasts[k] for k in ("latestSource", "acceptedEdition", "latestAdvertisement",
                                              "editionDaysBehind")},
        "schedule": forecasts["schedule"], "rows": rows, "limitations": list(LIMITS),
    }


def _detail(attempt):
    if not attempt:
        return "none"
    changed = " at " + attempt["observedArrival"] if "observedArrival" in attempt else ""
    reason = attempt["issue"] or attempt["result"]
    return (f"{attempt['at'][11:19]} {reason}{changed} / {attempt['verification']}"
            f" · file {attempt['version'] or 'unknown'} · advertised {attempt['published'] or 'unknown'}")


def readable_final(report):
    summary, history, source = report["summary"], report["history"], report["source"]
    edition = source["latestAdvertisement"]
    schedule = report["schedule"]
    lines = [
        f"Pilot week · {report['status']} · Stockholm · {report['asOf']}",
        f"Last departure · {report['finalCutoff']}",
        f"Closed windows {summary['closed']}/9 · verified before boarding {summary['timelyVerified']}/9"
        f" · upper bound {summary['maximumTimely']}/9 · stored timetable matches {summary['archiveMatches']}/9",
        " · ".join(f"{key} {count}" for key, count in summary["states"].items() if count),
        f"Retained checks {history['retained']}/{history['limit']} · last UTC {history['lastCheck'] or 'none'}"
        f" · earlier records pruned {'yes' if history['pruned'] else 'no'}",
        f"Last accepted {source['acceptedEdition'] or 'unknown'} · advertised "
        f"{edition['published'] if edition else 'unknown'} · latest check "
        f"{source['latestSource']['state'] if source['latestSource'] else 'unknown'}",
    ]
    if source["editionDaysBehind"]:
        lines.append(f"Edition gap in calendar days · {source['editionDaysBehind']}. Publication delay is unknown.")
    if summary["maximumTimely"] < summary["total"]:
        lines.append("At least one closed window lacked qualifying evidence. Later checks cannot fill it.")
    if not report["readiness"]["allWindowsClosed"]:
        lines.append(f"Estimated next check · {schedule['estimatedNext'] or 'unknown'}"
                     f" · first in a remaining window {schedule['firstInWindow'] or 'none projected'}"
                     f" · interval {schedule['intervalMinutes']} min · watcher status unknown")
        lines.extend(recheck_note(schedule))
    for row in report["rows"]:
        lines.append(f"{row['date']} · Line {row['route']} · {row['from']} → {row['to']}"
                     f" · {row['departure']}–{row['arrival']} · {row['window']} · {row['state']}")
        lines.append(f"  Last before · {_detail(row['lastBefore'])} · Last at or after · {_detail(row['lastLater'])}")
        for retry in row["retries"]:
            due = "before departure" if retry["dueBeforeDeparture"] else "at or after departure"
            following = (f"{retry['nextCompletion']} ({retry['nextStatus']})" if retry["nextCompletion"]
                         else "none recorded")
            lines.append(f"  Failed {retry['failedAt']} ({retry['issue']}) · retry due {retry['due']} ({due})"
                         f" · next recorded completion {following}")
    if any(row["retries"] for row in report["rows"]):
        lines.append("A retry time is an estimate. A gap between completions cannot establish its cause.")
    return "\n".join(lines + report["limitations"])
