"""Additional timetable evidence for the 44 line 2/4 holds. Never issue advice."""
from collections import Counter
from datetime import date
import json
from unicodedata import normalize

from engine.gtfs import read_feed
from .predict import AGENCY, FILES, HERE, grids, select, sha

RETEST = "1736bfc325e342e776540706ac27625e0fbb8385292254e9e127241d12a8a373"
# Earlier date, target date, same-pattern comparison dates.
DATES = {
    "2": ("2026-12-17", "2026-12-31", "2026-12-19", "2027-01-02"),
    "4": ("2026-12-18", "2027-01-01", "2026-12-20", "2026-12-27", "2027-01-03"),
}
# All journeys, calls and journeys touching a named stop. Include other towns.
COUNTS = {"2": ((306, 6337, 107), (145, 3417, 59)), "4": ((116, 2589, 110), (33, 809, 33))}
STATIONS = {
    "Sturkövägen": ("740022583", "Sturkövägen vägskäl E22"),
    "Jämjö Parkvägen": ("740010723", "Jämjö Parkvägen"),
    "Amiralen": ("740031800", "Karlskrona Amiralen"),
    "Karlskrona centrum": ("740023372", "Karlskrona centrum"),
    "Rödeby centrum": ("740000521", "Rödeby centrum"),
    "Rödebyholm": ("740023537", "Rödebyholm"),
    "Uranvägen": ("740031859", "Uranvägen Torskors"),
    "Bergåsa station": ("740001537", "Bergåsa station"),
}
NATIONAL = dict(STATIONS.values())
LABELS = {text.casefold() for text in (*STATIONS, *NATIONAL.values())}


def inventory(trips, route, later):
    """Check all records before using absence anywhere on the line."""
    seen, relevant = set(), 0
    for t in trips:
        if (t.route != route or t.agency != AGENCY or not t.trip_id or t.trip_id in seen
                or len(t.stops) < 2 or t.headsign != t.stops[-1].name):
            raise ValueError("Invalid line or journey")
        seen.add(t.trip_id)
        for s in t.stops:
            if s.stop_id in NATIONAL:
                if s.name != NATIONAL[s.stop_id]:
                    raise ValueError("Changed station label")
            elif " ".join(normalize("NFC", s.name).split()).casefold() in LABELS:
                raise ValueError("Conflicting station ID")
        ids = {s.stop_id for s in t.stops}
        if not ids.intersection(NATIONAL):
            continue
        relevant += 1
        if not all(ids) or len(ids) != len(t.stops):
            raise ValueError("Ambiguous stop order")
        last = 0
        for i, s in enumerate(t.stops):
            if (not s.exact or s.arrival is None or s.departure is None
                    or s.arrival % 60 or s.departure % 60 or not last <= s.arrival <= s.departure
                    or s.pickup != (i < len(t.stops) - 1) or s.dropoff != (i > 0)):
                raise ValueError("Uncertain time or access")
            last = s.departure
    if (len(trips), sum(len(t.stops) for t in trips), relevant) != COUNTS[route][later]:
        raise ValueError("Incomplete timetable")
    # Keep duplicates and every call, including coordinates and permissions.
    return Counter((t.direction, t.headsign, t.stops) for t in trips)


def schedules(route):
    dates = [date.fromisoformat(s) for s in DATES[route]]
    editions = []
    for stamp in FILES:
        trips = read_feed(HERE / "fixtures" / f"blekinge-{stamp}.zip", set(dates),
                          routes={route}, agency=AGENCY)
        checks = [inventory(trips[d], route, i > 0) for i, d in enumerate(dates)]
        if any(c != checks[1] for c in checks[2:]):
            raise ValueError("Holiday service differs from comparison days")
        editions.append((checks, trips))
    if len(editions) != 2 or editions[0][0] != editions[1][0]:
        raise ValueError("Service differs between releases")
    return [editions[0][1][d] for d in dates[:2]]


def direct(trips, origin, destination, at):
    """Return a count of agreeing direct records or None for an ambiguous path."""
    paths = []
    for trip in trips:
        stops = trip.stops
        ids = [s.stop_id for s in stops]
        if origin not in ids:
            continue
        i = ids.index(origin)
        if stops[i].departure != at:
            continue
        if not stops[i].pickup or destination not in ids:
            # A short turn is not proof of a through ride or a missing bus.
            return None
        j = ids.index(destination)
        if j < i:
            # A simultaneous bus in the opposite direction cannot count.
            # A possible continuation at its terminus makes this ambiguous.
            if stops[j].departure >= stops[i].arrival or any(
                    t.stops[0].stop_id == ids[-1] and t.stops[0].departure == stops[-1].arrival
                    for t in trips):
                return None
            continue
        if j == i or not stops[j].dropoff or stops[j].arrival <= at:
            return None
        paths.append(stops[i:j + 1])
    return len(paths) if len(set(paths)) <= 1 else None


def compare(q, earlier, later):
    origin, destination = (STATIONS[q[k]][0] for k in ("from", "to"))
    h, m = map(int, q["time"].split(":"))
    at = (h * 60 + m) * 60
    old = direct(earlier, origin, destination, at)
    new = direct(later, origin, destination, at)
    if old is None:
        return "held", "An earlier service ends short of the destination."
    if not old:
        return "held", "Neither release confirms the original boarding minute."
    if new is None:
        return "held", "The later journey is ambiguous."
    if new:
        return "same", "Both releases show the same direct boarding minute."
    amiralen = STATIONS["Amiralen"][0]
    if amiralen in (origin, destination) and not any(s.stop_id == amiralen for t in later for s in t.stops):
        return "changed", "All 33 line 4 journeys bypass Amiralen on the target date."
    return "changed", "Both releases confirm the earlier trip but no later direct boarding at that minute."


def review():
    if sha(HERE / "retest.json") != RETEST:
        raise ValueError("Retest changed")
    holds = {c["id"] for c in json.loads((HERE / "retest.json").read_bytes())["cases"]
             if c["answer"] == "held"}
    rows = []
    # grids authenticates both ZIPs. select builds questions only from the old columns.
    for group in select(grids())[0]:
        route = group["route"]
        if route not in DATES:
            continue
        pending = [q for q in group["questions"] if q["id"] in holds]
        if tuple(group["dates"]) != DATES[route][:2] or len(pending) != {"2": 5, "4": 39}[route]:
            raise ValueError("Different line 2 or 4 selection")
        earlier, later = schedules(route)
        for q in pending:
            answer, reason = compare(q, earlier, later)
            rows.append({"id": q["id"], "answer": answer, "reason": reason})
    return rows
