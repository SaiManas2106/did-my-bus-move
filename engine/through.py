"""Conservative, date-specific evidence for explicit GTFS in-seat transfers."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from itertools import product
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .gtfs import Journey

MAX_GAP = 30 * 60


@dataclass(frozen=True, order=True, slots=True)
class Link:
    incoming: str
    outgoing: str
    stop_id: str


def _outgoing_platform(trip: Journey, point: str) -> bool:
    """A type 4 link starts at the first call, never at the return visit."""
    stops = trip.stops
    ids = [s.source_id or s.stop_id for s in stops]
    if ids.count(point) == 1:
        return True
    # Allow one fully timed circuit before the service continues. The
    # pickup-only initial platform cannot be mistaken for the later visit.
    last = ids.index(point, 1)
    if (last < 2 or last == len(ids) - 1 or len(set(ids)) != len(ids) - 1
            or not stops[0].pickup or stops[0].dropoff or stops[0].name != stops[last].name):
        return False
    previous = -1
    for call in stops[:last + 1]:
        if (not call.exact or call.arrival is None or call.departure is None
                or call.arrival < previous or call.departure < call.arrival):
            return False
        previous = call.departure
    return stops[last].arrival > stops[0].departure


def _boundary(row: dict[str, str], a: Journey, b: Journey, routes: dict[str, str],
              non_platforms: set[str]) -> str | None:
    route = routes[a.trip_id]
    if (a.trip_id == b.trip_id or not a.agency or a.agency != b.agency or
            a.route != b.route or route != routes[b.trip_id]):
        return None
    end, start = a.stops[-1], b.stops[0]
    point = end.source_id or end.stop_id
    if (point in non_platforms or point != (start.source_id or start.stop_id) or end.name != start.name
            or not end.exact or not start.exact or end.arrival is None or start.departure is None):
        return None
    if sum((s.source_id or s.stop_id) == point for s in a.stops) != 1 or not _outgoing_platform(b, point):
        return None
    for side in ("from", "to"):
        if (row.get(side + "_route_id", "") not in ("", route) or
                row.get(side + "_stop_id", "") not in ("", point)):
            return None
    gap = start.departure - end.arrival
    minimum = row.get("min_transfer_time") or "0"
    if (not minimum.isascii() or not minimum.isdecimal() or len(minimum) > 10 or
            not int(minimum) <= gap <= MAX_GAP):
        return None
    arrives = start.arrival if start.arrival is not None else start.departure
    leaves = end.departure if end.departure is not None else end.arrival
    if leaves > arrives:
        return None
    return point


def _scope(trip: str, route: str) -> str:
    return "trip:" + trip if trip else "route:" + route if route else ""


def _cycles(edges: dict[str, str]) -> set[str]:
    """Visit each node once, without recursion even on a long sequence."""
    visited, cyclic = set(), set()
    for first in edges:
        path = {}
        node = first
        while node in edges and node not in visited:
            path[node] = len(path)
            visited.add(node)
            node = edges[node]
        if node in path:
            cyclic.update(list(path)[path[node]:])
    return cyclic


def resolve(rows: Iterable[dict[str, str]], journeys: dict[date, list[Journey]],
            routes: dict[str, str], active: dict[str, set[date]],
            non_platforms: set[str]) -> dict[date, list[Link]]:
    """Check all rules before accepting any link. Invalid peers still compete."""
    trips = {j.trip_id: j for daily in journeys.values() for j in daily}
    days = set(journeys)
    successors = defaultdict(dict)
    arrivals = defaultdict(Counter)
    boundaries = {}
    vetoes = set()
    for row in rows:
        kind = row.get("transfer_type", "")
        a, b = row.get("from_trip_id", ""), row.get("to_trip_id", "")
        if kind in ("4", "5"):
            if a not in trips and b not in trips:
                continue
            # A missing reference cannot justify uniqueness. An explicitly
            # inactive service, on the other hand, is irrelevant on that day.
            possible = False
            for day in active.get(a, days) & active.get(b, days):
                if a in trips:
                    edges = successors[day]
                    edges[a] = b if a not in edges else ""
                if b in trips:
                    arrivals[day][b] += 1
                # Once a branch or merge is present on every shared date,
                # there is no need to retain another candidate for the pair.
                if a in trips and b in trips and successors[day][a] and arrivals[day][b] == 1:
                    possible = True
            if kind == "4" and possible:
                point = _boundary(row, trips[a], trips[b], routes, non_platforms)
                if point:
                    boundaries[a, b] = point
            continue

        # A conflicting explicit trip pair or a prohibition applicable to
        # this platform (including its parent station) vetoes evidence.
        if kind in ("", "0", "1", "2") and not (a and b):
            continue
        if (a and a not in trips) or (b and b not in trips):
            continue
        vetoes.add((_scope(a, row.get("from_route_id", "")), _scope(b, row.get("to_route_id", "")),
                    row.get("from_stop_id", ""), row.get("to_stop_id", "")))
        if len(vetoes) > 250_000:
            return {}  # Never decide on a truncated rule set.

    result = {}
    for day, edges in successors.items():
        cyclic = _cycles(edges)
        links = []
        for a, b in edges.items():
            point = boundaries.get((a, b))
            if not point or a in cyclic or arrivals[day][b] != 1:
                continue
            if vetoes:
                route = _scope("", routes[a])
                stops = {"", point, trips[a].stops[-1].stop_id}
                scopes = product(("", route, _scope(a, "")), ("", route, _scope(b, "")), stops, stops)
                if any(key in vetoes for key in scopes):
                    continue
            links.append(Link(a, b, point))
        if links:
            result[day] = sorted(links)
    return result


def report_links(rows: list[dict], cases: list[dict], offset: int,
                 before: list[Link], after: list[Link]) -> list[dict]:
    """Restrict the dated source links to usable records in a full report."""
    if not (before or after):
        return []
    blocked = {index for case in cases if case["kind"] != "ambiguous" for index in case["rows"]}
    usable = [row for i, row in enumerate(rows, offset) if i not in blocked and
              (row["kind"] != "review" or (row["reason"] == "uncertain_match" and row["alternatives"]))]
    records = []
    for side, links in (("before", before), ("after", after)):
        members = {row[side]["id"]: row for row in usable if row[side]}
        for link in links:
            if link.incoming not in members or link.outgoing not in members:
                continue
            row = members[link.incoming]
            records.append({
                "side": side, "oldDate": row["oldDate"], "newDate": row["newDate"],
                "agency": row[side]["agency"], "route": row["route"],
                "incoming": link.incoming, "outgoing": link.outgoing, "stopId": link.stop_id,
            })
    return records
