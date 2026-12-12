"""Project complete engine rows onto an old stop pair, then score independently."""
from dataclasses import dataclass
import re

from engine.match import normal

AGENCY = "Blekingetrafiken"


def seconds(label):
    if not isinstance(label, str) or not re.fullmatch(r"[0-9]{2}:[0-5][0-9]", label):
        raise ValueError(f"Invalid service clock {label!r}")
    return int(label[:2]) * 3600 + int(label[3:]) * 60


def clock(value):
    if value is None:
        return None
    h, rest = divmod(value, 3600)
    m, s = divmod(rest, 60)
    return f"{h:02}:{m:02}" + (f":{s:02}" if s else "")


@dataclass(frozen=True)
class Segment:
    departure: int
    start: int
    end: int
    repeated: bool

    def ids(self, trip):
        ids = trip.get("stopIds") or []
        if len(ids) != len(trip["calls"]) or not ids[self.start] or not ids[self.end]:
            return None
        return ids[self.start], ids[self.end]


def segments(trip, origin, destination):
    if not trip or trip["agency"] != AGENCY:
        return
    calls = trip["calls"]
    starts = [i for i, call in enumerate(calls) if normal(call[0]) == origin]
    ends = [i for i, call in enumerate(calls) if normal(call[0]) == destination]
    repeated = len(starts) > 1 or len(ends) > 1
    for i in starts:
        _, _, depart, pickup, _, exact = calls[i]
        if not (pickup and exact and depart is not None):
            continue
        for j in ends:
            _, arrival, _, _, dropoff, timed = calls[j]
            if j > i and dropoff and timed and arrival is not None and arrival >= depart:
                yield Segment(depart, i, j, repeated)
                break


def predict(rows, route, origin, destination, before, threshold):
    """No new PDF time or retention label is available to this step."""
    minute, floor = seconds(before), seconds(threshold)
    a, b = normal(origin), normal(destination)
    if a == b or minute < floor:
        raise ValueError("Invalid old journey query")
    records = [r for r in rows if r["route"] == route]

    def calls(side):
        return [(r, s) for r in records for s in segments(r[side], a, b)]

    old, new = calls("before"), calls("after")
    anchors = [(r, s) for r, s in old if s.departure == minute]
    # Diagnostics use the entire dated timetable, even for an unpaired row.
    result = {
        "first": [clock(min((s.departure for _, s in group if s.departure >= floor), default=None))
                  for group in (old, new)],
        "sameMinute": sum(s.departure == minute for _, s in new),
        "anchors": len(anchors), "kind": None, "paired": None,
        "oldId": None, "newId": None, "engineReason": None,
    }

    def finish(decision, reason):
        return {**result, "decision": decision, "reason": reason}

    if not anchors:
        return finish("missing", "no_anchor")
    if len(anchors) != 1:
        return finish("held", "multiple")
    row, start = anchors[0]
    left, right = row["before"], row["after"]
    result.update(kind=row["kind"], oldId=left["id"], newId=right["id"] if right else None,
                  engineReason=row["reason"])
    if start.repeated:
        return finish("held", "repeated")
    if row["kind"] == "review":
        return finish("held", "review")
    if row["kind"] == "removed" and right is None:
        return finish("warn", "removed")
    targets = list(segments(right, a, b))
    if not targets:
        return finish("held", "no_segment")
    if len(targets) != 1 or targets[0].repeated:
        return finish("held", "repeated")
    target = targets[0]
    ids = start.ids(left)
    if not ids or ids != target.ids(right):
        return finish("held", "stop_id")
    result["paired"] = clock(target.departure)
    if target.departure == minute:
        return finish("quiet", "same")
    return finish("warn", "shift")


def outcome(retained, decision):
    if retained is None:
        return "disputed"
    if decision in ("held", "missing"):
        return decision
    if decision == "warn":
        return "falseWarning" if retained else "hit"
    if decision == "quiet":
        return "correctQuiet" if retained else "miss"
    raise ValueError("Unknown decision")


def summarize(cases):
    """Return counts and explicit denominators, never rounded performance claims."""
    labelled = [c for c in cases if c["retained"] is not None]
    counts = {key: sum(c["outcome"] == key for c in cases)
              for key in ("hit", "miss", "falseWarning", "correctQuiet", "held", "missing", "disputed")}
    for label, value in (("Changed", False), ("Retained", True)):
        subset = [c for c in labelled if c["retained"] is value]
        counts[label.lower()] = len(subset)
        for decision in ("held", "missing"):
            counts[decision + label] = sum(c["decision"] == decision for c in subset)
    counts["decided"] = sum(counts[k] for k in ("hit", "miss", "falseWarning", "correctQuiet"))
    counts["labelled"] = len(labelled)
    counts["firstMatches"] = sum(
        x is not None and x == y for c in labelled
        for x, y in zip(c["first"], (c["before"], c["firstAfter"]), strict=True)
    )
    counts["firstTotal"] = 2 * len(labelled)
    counts["disputedWarnings"] = sum(c["retained"] is None and c["decision"] == "warn" for c in cases)
    return counts
