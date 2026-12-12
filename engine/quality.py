"""Group unresolved journey records into review cases for one service-date pair.

A case describes the evidence requiring a decision. It does not choose a
counterpart, collapse raw trips, or certify any departure for passenger use.
"""

from collections import Counter, defaultdict
from datetime import date

from .gtfs import Journey
from .match import normal


Line = tuple[str, str]  # exact agency and public line label
GapCounts = dict[Line, list[int | None]]


def coverage_gaps(
    old: dict[date, list[Journey]], new: dict[date, list[Journey]], start: date, end: date,
) -> GapCounts:
    """Compare each line on the *same* service day across the two sources.

    A route genuinely added or removed may exist in only one feed. If the
    other date is covered, require the line to exist in both sources there.
    A missing optional day has unknown coverage, distinct from zero trips.
    """
    def count(trips):
        return Counter((j.agency, j.route) for j in trips)

    before, after = count(old[start]), count(new[end])
    new_start = count(new[start]) if start in new else None
    old_end = count(old[end]) if end in old else None
    gaps = {}
    for line in before.keys() ^ after.keys():
        a, b = before[line], after[line]
        cross_start = new_start[line] if new_start is not None else None
        cross_end = old_end[line] if old_end is not None else None
        if (start == end or
                (not a and cross_start and cross_end != 0) or
                (not b and cross_end and cross_start != 0)):
            gaps[line] = [a, cross_start, cross_end, b]
    return gaps


def _line(row: dict) -> Line:
    return (row["before"] or row["after"])["agency"], row["route"]


def _departure(side: dict) -> tuple:
    return normal(side["from"]), normal(side["to"]), side["time"]


def _groups(rows: list[dict]) -> list[list[int]]:
    """Link review records by scoped trip IDs and duplicate departure keys.

    IDs are used only within their source. A coverage gap is one line-level
    case, even when it accounts for multiple directions and many departures.
    """
    owners = {}
    links = defaultdict(list)

    def connect(i, key):
        first = owners.setdefault((_line(rows[i]), key), i)
        if first != i:
            links[first].append(i)
            links[i].append(first)

    for i, row in enumerate(rows):
        if row["kind"] != "review":
            continue
        reason = row["reason"]
        if reason == "coverage_gap":
            connect(i, ("coverage",))
            continue
        if reason == "uncertain_match" and not row["alternatives"]:
            # The matcher withheld a whole line at its comparison-work limit.
            connect(i, ("dense",))
        for side, other in (("before", "after"), ("after", "before")):
            journey = row[side]
            if journey is None:
                continue
            connect(i, (side, journey["id"]))
            for alternative in row["alternatives"]:
                connect(i, (other, alternative))
            if reason == "duplicate":
                connect(i, ("duplicate", _departure(journey)))

    groups = []
    visited = set()
    for i, row in enumerate(rows):
        if row["kind"] != "review" or i in visited:
            continue
        members = [i]
        visited.add(i)
        for node in members:
            for neighbor in links[node]:
                if neighbor not in visited:
                    members.append(neighbor)
                    visited.add(neighbor)
        groups.append(sorted(members))
    return groups


def _conflict(members: list[dict]) -> dict | None:
    """Earliest difference among same-side duplicates, preferring before on ties."""
    first = None
    for side in ("before", "after"):
        buckets = defaultdict(list)
        for row in members:
            item = row[side]
            if item and row["reason"] == "duplicate":
                buckets[_departure(item)].append(item)
        for group in buckets.values():
            if len(group) < 2:
                continue
            longest = max(group, key=lambda item: len(item["calls"]))
            for item in group:
                if item is longest:
                    continue
                for index, call in enumerate(longest["calls"]):
                    if first and index >= first["index"]:
                        break
                    if (index >= len(item["calls"]) or item["calls"][index] != call or
                            item["stopIds"][index] != longest["stopIds"][index]):
                        first = {"side": side, "index": index}
                        break
    return first


def _case(members: list[dict], gaps: GapCounts) -> dict:
    row = members[0]
    agency, route = _line(row)
    reasons = {item["reason"] for item in members}
    conflict = counts = None
    if "coverage_gap" in reasons:
        kind = "coverage"
        counts = gaps[agency, route]
    elif "duplicate" in reasons:
        conflict = _conflict(members)
        kind = "conflict" if conflict else "duplicate"
    elif reasons == {"unreliable_time"}:
        kind = "timing"
    else:
        kind = "ambiguous"
    return {
        "kind": kind, "route": route, "agency": agency,
        "oldDate": row["oldDate"], "newDate": row["newDate"],
        "conflict": conflict, "counts": counts, "notice": None,
    }


def review_day(
    rows: list[dict], gaps: GapCounts, board: str | None, row_offset: int, case_offset: int,
) -> tuple[list[dict], list[dict]]:
    """Filter *after* grouping so an absent disputed stop never hides a candidate."""
    selected = normal(board) if board else None

    def visits(row):
        return any(normal(call[0]) == selected
                   for side in (row["before"], row["after"]) if side
                   for call in side["calls"][:-1])

    keep = {i for i, row in enumerate(rows) if row["kind"] != "review"}
    cases = []
    for indices in _groups(rows):
        if selected:
            hits = [i for i in indices if visits(rows[i])]
            if not hits:
                continue
            if rows[indices[0]]["reason"] == "coverage_gap":
                indices = hits  # Coverage counts still describe the entire line.
        keep.update(indices)
        case = _case([rows[i] for i in indices], gaps)
        cases.append({**case, "rows": indices})

    retained = [row for i, row in enumerate(rows) if i in keep]
    positions = {i: row_offset + pos for pos, i in enumerate(sorted(keep))}
    cases.sort(key=lambda case: case["rows"][0])
    for number, case in enumerate(cases, case_offset + 1):
        case["id"] = f"c{number}"
        case["rows"] = [positions[i] for i in case["rows"]]
    return retained, cases
