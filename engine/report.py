"""Join dated GTFS schedules into a reproducible, local review report."""
from collections import Counter
from dataclasses import replace
from datetime import date
from hashlib import file_digest
from pathlib import Path

from .gtfs import FeedError, FeedInfo, Journey, read_feed
from .match import Result, classify, match, normal, same_place
from .quality import coverage_gaps, review_day
from .through import report_links


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _side(j: Journey | None):
    if j is None:
        return None
    return {
        "id": j.trip_id, "agency": j.agency, "direction": j.direction, "headsign": j.headsign,
        "from": j.stops[0].name, "to": j.stops[-1].name,
        "time": j.stops[0].departure, "arrival": j.stops[-1].arrival,
        "stopIds": [s.source_id or s.stop_id for s in j.stops],
        "calls": [[s.name, s.arrival, s.departure, s.pickup, s.dropoff, s.exact] for s in j.stops],
    }


def _focus(row: Result, board: str) -> Result | None:
    """Select an exact boarding stop *after* pairing complete journeys."""
    slices = []
    for journey in (row.before, row.after):
        positions = [] if journey is None else [
            i for i, s in enumerate(journey.stops[:-1]) if normal(s.name) == normal(board)
        ]
        if len(positions) > 1:
            return replace(row, kind="review", reason="repeated_stop")
        slices.append(replace(journey, stops=journey.stops[positions[0]:]) if positions else None)
    if not any(slices):
        return None
    a, b = slices
    if (row.before and not a) or (row.after and not b):
        return replace(row, kind="review", reason="boarding_change")
    if any(not j.stops[0].pickup or not j.stops[0].exact or j.stops[0].departure is None for j in slices if j):
        return replace(row, kind="review", reason="boarding_change")
    if a and b:
        if not same_place(a.stops[0], b.stops[0]):
            return replace(row, kind="review", reason="boarding_change")
        same = len(a.stops) == len(b.stops) and all(same_place(u, v) for u, v in zip(a.stops, b.stops))
        return Result(classify(a, b, same), a, b, "same_stops" if same else "shared_stops")
    return replace(row, before=a, after=b)


def compare_feeds(old_path: str | Path, new_path: str | Path, pairs: list[tuple[date, date]],
                  *, routes: set[str] | None = None, agency: str | None = None,
                  board: str | None = None) -> dict:
    if not pairs or len(set(pairs)) != len(pairs):
        raise FeedError("Provide at least one pair, without duplicates")
    for start, end in pairs:
        if start > end or start.weekday() != end.weekday():
            raise FeedError("Compare the same weekday on equal or later service dates")
    if board is not None and not normal(board):
        raise FeedError("Provide a boarding stop name")
    paths = (Path(old_path), Path(new_path))
    hashes = [_digest(p) for p in paths]
    earlier = {p[0] for p in pairs}
    later = {p[1] for p in pairs}
    left, right = FeedInfo(), FeedInfo()
    old_links, new_links = {}, {}
    old = read_feed(paths[0], earlier, routes, agency=agency, optional_dates=later, metadata=left,
                    through=old_links if board is None else None)
    if hashes[0] == hashes[1] and later <= old.keys():
        new, right, new_links = old, left, old_links
    else:
        new = read_feed(paths[1], later, routes, agency=agency, optional_dates=earlier, metadata=right,
                        through=new_links if board is None else None)
    if hashes != [_digest(p) for p in paths]:
        raise FeedError("A feed changed during comparison. Run again with fixed copies")
    if routes:
        active = {j.route for day in earlier for j in old[day]} | {j.route for day in later for j in new[day]}
        missing = routes - active
        if missing:
            raise FeedError(f"No active trips on either side for {', '.join(sorted(missing))}")
    rows, cases, through = [], [], []
    for start, end in sorted(pairs):
        gaps = coverage_gaps(old, new, start, end)
        if not old[start] or not new[end]:
            # An empty day is only interpretable if overlapping snapshots
            # demonstrate a coverage gap on every active line. All its
            # records must go to review, never to additions or removals.
            active_lines = {(j.agency, j.route) for j in (old[start] or new[end])}
            if not active_lines or not active_lines.issubset(gaps):
                raise FeedError(f"No active selected service on {start if not old[start] else end}. "
                                "Check dates, agency and coverage or include other active routes")
        daily = []
        for pair in match(old[start], new[end]):
            trip = pair.before or pair.after
            if (trip.agency, trip.route) in gaps:
                pair = replace(pair, kind="review", reason="coverage_gap")
            # Narrow a matched trip to the boarding stop, but never trim the
            # evidence in a review case or discard a missing alternative.
            row = _focus(pair, board) if board and pair.kind != "review" else pair
            if row is None:
                continue
            daily.append({
                "oldDate": start.isoformat(), "newDate": end.isoformat(),
                "route": (row.before or row.after).route, "kind": row.kind, "reason": row.reason,
                "before": _side(row.before), "after": _side(row.after),
                "alternatives": list(row.alternatives),
            })
        retained, groups = review_day(daily, gaps, board, len(rows), len(cases))
        through.extend(report_links(retained, groups, len(rows), old_links.get(start, []), new_links.get(end, [])))
        rows.extend(retained)
        cases.extend(groups)
    if not rows:
        raise FeedError("No matching boarding stop. Use the exact stop name from the feed")
    return {
        "format": "did-my-bus-move/1", "source": "local", "hashes": hashes, "board": board,
        **({"through": through} if through else {}),
        "quality": {
            "versions": [left.version, right.version],
            "coverage": [left.coverage(), right.coverage()],
            "cases": cases,
        },
        "pairs": [[s.isoformat(), e.isoformat()] for s, e in sorted(pairs)],
        "counts": dict(sorted(Counter(r["kind"] for r in rows).items())), "rows": rows,
    }
