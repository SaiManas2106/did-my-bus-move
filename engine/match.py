"""Conservative one-to-one pairing. Trip IDs have meaning within one file only."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from math import cos, hypot, radians
from statistics import median
import unicodedata

from .gtfs import Journey, StopCall

MAX_SHIFT = 30 * 60
MAX_METRES = 250
MARGIN = 3 * 60


def normal(label: str) -> str:
    return " ".join(unicodedata.normalize("NFC", label).casefold().split())


def same_place(a: StopCall, b: StopCall) -> bool:
    if normal(a.name) != normal(b.name):
        return False
    if None in (a.lat, a.lon, b.lat, b.lon):
        # A name alone can refer to multiple towns.
        return a.stop_id == b.stop_id
    north = a.lat - b.lat
    east = (a.lon - b.lon) * cos(radians((a.lat + b.lat) / 2))
    return 111_200 * hypot(north, east) <= MAX_METRES


@dataclass(frozen=True)
class Result:
    kind: str
    before: Journey | None
    after: Journey | None
    reason: str
    alternatives: tuple[str, ...] = ()


def comparable(call: StopCall) -> tuple:
    return call.arrival, call.departure, call.pickup, call.dropoff, call.exact


def classify(a: Journey, b: Journey, same_pattern: bool) -> str:
    if not same_pattern:
        return "stop_pattern"
    if any((u.pickup, u.dropoff) != (v.pickup, v.dropoff) for u, v in zip(a.stops, b.stops)):
        return "stop_pattern"
    delta = b.stops[0].departure - a.stops[0].departure
    if delta:
        return "later" if delta > 0 else "earlier"
    if any(comparable(u) != comparable(v) for u, v in zip(a.stops, b.stops)):
        return "changed"
    return "unchanged"


def _candidate(a: Journey, b: Journey, left: tuple, right: tuple) -> tuple[int, bool] | None:
    """Compare ordered places, direction and timing at *shared* calls."""
    if a.direction and b.direction and a.direction != b.direction:
        return None
    exact = left == right
    if exact:
        pairs = list(zip(a.stops, b.stops))
    else:
        if left[0] != right[0] and left[-1] != right[-1]:
            return None
        matcher = SequenceMatcher(None, left, right, autojunk=False)
        if matcher.ratio() < 0.75:
            return None
        pairs = [(a.stops[i+k], b.stops[j+k])
                 for i, j, count in matcher.get_matching_blocks() for k in range(count)]
    if len(pairs) < 2 or not all(same_place(u, v) for u, v in pairs):
        return None
    diffs = []
    for u, v in pairs:
        offsets = [abs(y - x) for x, y in ((u.departure, v.departure), (u.arrival, v.arrival))
                   if x is not None and y is not None]
        if offsets:
            diffs.append(max(offsets))
    if len(diffs) < 2 or max(diffs) > MAX_SHIFT:
        return None
    # Prefer the same stop pattern, but do not assume a differing path is a new journey.
    score = round((median(diffs) + max(diffs)) / 2) + (0 if exact else MARGIN)
    return score, exact


def _best(options: list[tuple[int, int]]) -> int | None:
    ranked = sorted(options)
    cost, index = ranked[0]
    if len(ranked) > 1 and ranked[1][0] - cost < max(MARGIN, cost // 2):
        return None
    return index


def _usable(j: Journey) -> bool:
    return (len(j.stops) >= 2 and j.stops[0].departure is not None
            and j.stops[-1].arrival is not None and j.stops[0].exact and j.stops[-1].exact
            and j.stops[0].pickup and j.stops[-1].dropoff)


def _pair_route(old: list[Journey], new: list[Journey]) -> list[Result]:
    names = {id(j): tuple(normal(s.name) for s in j.stops) for j in old + new}
    def key(j):
        labels = names[id(j)]
        # Line-level coverage and review cases retain the exact source
        # operator and line labels. Keep their identity consistent here.
        return j.agency, j.route, labels[0], labels[-1], j.stops[0].departure

    def duplicates(group):
        counts = Counter(map(key, group))
        return {i for i, j in enumerate(group) if counts[key(j)] > 1}

    old_dupes, new_dupes = duplicates(old), duplicates(new)
    old_free, new_free = set(range(len(old))), set(range(len(new)))
    edges = {}
    uncertain = set()
    by_time = sorted((j.stops[0].departure, k) for k, j in enumerate(new))
    window = MAX_SHIFT * 2
    work = 0
    for i, a in enumerate(old):
        time = a.stops[0].departure
        start = bisect_left(by_time, (time - window, -1))
        end = bisect_right(by_time, (time + window, len(new)))
        work += end - start
        # Withhold the entire line rather than truncating a dense candidate
        # graph, which could turn an ambiguous pairing into a unique one.
        if work > 250_000:
            return ([Result("review", j, None, "uncertain_match") for j in old] +
                    [Result("review", None, j, "uncertain_match") for j in new])
        for _, k in by_time[start:end]:
            if i in old_dupes and k in new_dupes:
                continue
            b = new[k]
            left, right = names[id(a)], names[id(b)]
            gap = abs(time - b.stops[0].departure)
            if gap > MAX_SHIFT and left == right:
                continue
            if not _usable(a) or not _usable(b):
                if left[0] == right[0] or left[-1] == right[-1]:
                    uncertain.add((i, k))
                continue
            if a.agency == b.agency and a.route == b.route:
                candidate = _candidate(a, b, left, right)
                if candidate is not None:
                    edges[i, k] = candidate
                    continue
            # One field disagreeing (operator, direction, location or route variant)
            # should not turn a plausible match into two confident warnings.
            if ((left[0] == right[0] and left[-1] == right[-1]) or
                (gap <= MAX_SHIFT and (left[0] == right[0] or left[-1] == right[-1]
                                        or len(set(left).intersection(right)) >= 2))):
                uncertain.add((i, k))

    results = []
    # Remove only mutually preferred pairs, then reconsider the remaining graph.
    # This preserves nearby *additional* trips alongside a retained departure.
    while True:
        forwards, backwards = defaultdict(list), defaultdict(list)
        for (i, k), (score, _) in edges.items():
            if i in old_free and k in new_free:
                forwards[i].append((score, k))
                backwards[k].append((score, i))
        preferred = {k: _best(opts) for k, opts in backwards.items()}
        selected = [(i, k) for i, opts in forwards.items()
                    if (k := _best(opts)) is not None and preferred[k] == i
                    and i not in old_dupes and k not in new_dupes]
        if not selected:
            break
        for i, k in selected:
            old_free.remove(i)
            new_free.remove(k)
            a, b = old[i], new[k]
            same = edges[i, k][1]
            results.append(Result(classify(a, b, same), a, b, "same_stops" if same else "shared_stops"))

    unresolved = defaultdict(set)
    # Look for a large retime only among still-unpaired journeys. Restrict
    # the number of examples in the report on very frequent routes.
    for side, pending, trips, other_free, others in (
        (True, old_free, old, new_free, new), (False, new_free, new, old_free, old)
    ):
        by_pattern = defaultdict(list)
        for k in sorted(other_free):
            by_pattern[names[id(others[k])]].append(others[k].trip_id)
        samples = {pattern: sorted(ids)[:5] for pattern, ids in by_pattern.items()}
        for i in pending:
            unresolved[side, i].update(samples.get(names[id(trips[i])], []))
    for i, k in uncertain | edges.keys():
        if i in old_free and k in new_free:
            unresolved[True, i].add(new[k].trip_id)
            unresolved[False, k].add(old[i].trip_id)
    for is_old, pending, journeys in ((True, old_free, old), (False, new_free, new)):
        for idx in sorted(pending):
            j = journeys[idx]
            alternatives = tuple(sorted(unresolved[is_old, idx])[:5])
            kind, reason = ("removed" if is_old else "added"), "unpaired"
            if idx in (old_dupes if is_old else new_dupes):
                kind, reason = "review", "duplicate"
            elif not _usable(j):
                kind, reason = "review", "unreliable_time"
            elif alternatives:
                kind, reason = "review", "uncertain_match"
            results.append(Result(kind, j if is_old else None, None if is_old else j, reason, alternatives))
    return results


def match(old: list[Journey], new: list[Journey]) -> list[Result]:
    grouped = defaultdict(lambda: ([], []))
    for side, journeys in enumerate((old, new)):
        for j in journeys:
            grouped[normal(j.route)][side].append(j)
    results = []
    for route in sorted(grouped):
        results.extend(_pair_route(*grouped[route]))

    def order(row):
        j = row.before or row.after
        return (normal(j.route), normal(j.agency), j.stops[0].departure or 0,
                j.stops[0].name, j.trip_id, row.kind)

    return sorted(results, key=order)
