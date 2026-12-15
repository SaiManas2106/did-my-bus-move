"""One-way audit of the 43 outstanding line 5 questions. No passenger advice."""
from collections import Counter
from datetime import date
import json

from engine.gtfs import read_feed
from .predict import AGENCY, FILES, HERE, grids, select, sha

DAYS = (date(2026, 12, 18), date(2027, 1, 1))
RETEST = "1736bfc325e342e776540706ac27625e0fbb8385292254e9e127241d12a8a373"
DISPUTES = {"D1629", "D1721", "D1829", "D1921"}
STOPS = {
    "Skillingenäs": "740032106", "Roslundavägen": "740032099",
    "Nättraby hörnet": "740000564", "Bergåsa station": "740001537",
    "NKT Arena Karlskrona": "740032192", "Karlskrona centrum": "740023372",
    "Varvet": "740031821",
}
ABSENT = "No boarding at this minute in either later timetable."
CONFLICT = "Conflicting sources for the 22:25 journey."


def inventory(trips, day):
    """Include every active trip, even the Karlshamn service with this number."""
    total, calls, stops = {DAYS[0]: (130, 2894, 47), DAYS[1]: (32, 731, 33)}[day]
    if len(trips) != total or len({t.trip_id for t in trips}) != total or sum(
            len(t.stops) for t in trips) != calls:
        raise ValueError("Incomplete or duplicated line 5 inventory")
    names = {}
    for trip in trips:
        if (trip.route != "5" or trip.agency != AGENCY or not trip.trip_id or len(trip.stops) < 2
                or trip.headsign != trip.stops[-1].name):
            raise ValueError("Unexpected line 5 service")
        clock = 0
        for i, s in enumerate(trip.stops):
            if (not s.exact or s.arrival is None or s.departure is None
                    or s.arrival % 60 or s.departure % 60 or not clock <= s.arrival <= s.departure
                    or s.pickup != (i < len(trip.stops)-1) or s.dropoff != (i > 0)):
                raise ValueError("Uncertain time or access on line 5")
            if (not s.stop_id or not s.name or names.setdefault(s.name, s.stop_id) != s.stop_id
                    or STOPS.get(s.name, s.stop_id) != s.stop_id
                    or (s.stop_id in STOPS.values() and s.name not in STOPS)):
                raise ValueError("Ambiguous line 5 station")
            clock = s.departure
    expected = set(STOPS) if day == DAYS[0] else STOPS.keys() - {"Varvet", "Skillingenäs"}
    if (len(names) != stops or len(set(names.values())) != stops or names.keys() & STOPS.keys() != expected):
        raise ValueError("Unexpected line 5 stop coverage")
    return Counter((t.direction, t.headsign, t.stops) for t in trips)


def seconds(clock):
    h, m = map(int, clock.split(":"))
    return (h * 60 + m) * 60


def original_arrival(grid, q):
    """Read only the earlier column, including the printed nonstandard stop order."""
    number = q["column"]
    for block in grid["old"][q["direction"]]:
        if number > len(block["columns"]):
            number -= len(block["columns"])
            continue
        order = list(range(len(grid["stops"])))
        if q["direction"] == "reverse":
            order.reverse()
        order = block.get("order", order)
        i, j = (order.index(k) for k in q["indices"])
        clocks = block["columns"][number-1].split()
        if (number < 1 or block["page"] != q["page"] or i >= j or clocks[i] != q["time"]
                or [grid["stops"][k] for k in q["indices"]] != [q["from"], q["to"]]):
            break
        return seconds(clocks[j])
    raise ValueError("Missing or different original column")


def supported(q, arrival, before, after):
    """Only prove absence if no later call even touches the boarding minute."""
    if q["id"] in DISPUTES or q["from"] not in STOPS or q["to"] not in STOPS:
        return False
    a, b = STOPS[q["from"]], STOPS[q["to"]]
    at = seconds(q["time"])
    # Never infer a change on the disputed late service, even with a
    # differently labelled or renumbered question.
    if not seconds("05:00") <= at < seconds("22:25") or at >= arrival:
        return False
    if any(s.stop_id == a and s.arrival <= at <= s.departure for trip in after for s in trip.stops):
        return False
    starts = {(t.stops[0].stop_id, t.stops[0].departure) for t in before}
    paths = []
    for t in before:
        ids = [s.stop_id for s in t.stops]
        for i, s in enumerate(t.stops):
            if s.stop_id != a or s.departure != at:
                continue
            if not s.pickup or ids.count(a) != 1:
                return False
            if b not in ids:
                # One competing 07:03 bus terminates in the centre. It does
                # not serve Varvet and has no simultaneous line 5 onward leg.
                last = t.stops[-1]
                if (b != STOPS["Varvet"] or last.stop_id != STOPS["Karlskrona centrum"]
                        or (last.stop_id, last.arrival) in starts):
                    return False
                continue
            j = ids.index(b)
            if (j <= i or ids.count(b) != 1 or not t.stops[j].dropoff
                    or t.stops[j].arrival != arrival):
                return False
            # At NKT one trip starts and another passes through. Only the
            # right to alight at the origin may differ between the records.
            paths.append((s.arrival, s.departure, t.stops[i+1:j+1]))
    return 1 <= len(paths) <= 2 and len(set(paths)) == 1


def review():
    groups = grids()  # Authenticate both extracts and the printed records first.
    grid = groups[3]
    if grid["route"] != "5" or tuple(map(date.fromisoformat, grid["dates"])) != DAYS:
        raise ValueError("Unexpected line 5 dates")
    if sha(HERE / "retest.json") != RETEST:
        raise ValueError("The previous review changed")
    prior = json.loads((HERE / "retest.json").read_bytes())["cases"]
    held = {c["id"] for c in prior if c["answer"] == "held"}
    queries = [q for q in select(groups)[0][3]["questions"] if q["id"] in held]
    if len(queries) != 43 or not DISPUTES <= {q["id"] for q in queries}:
        raise ValueError("Unexpected line 5 questions")

    editions = [read_feed(HERE / "fixtures" / f"blekinge-{stamp}.zip", set(DAYS),
                          routes={"5"}, agency=AGENCY) for stamp in FILES]
    first, second = editions
    for day in DAYS:
        if inventory(first[day], day) != inventory(second[day], day):
            raise ValueError("Different line 5 timetables")
    results = []
    for q in queries:
        arrival = original_arrival(grid, q)
        ok = all(supported(q, arrival, trips[DAYS[0]], trips[DAYS[1]]) for trips in editions)
        reason = CONFLICT if q["id"] in DISPUTES else ABSENT if ok else "Insufficient line 5 evidence."
        results.append({"id": q["id"], "answer": "changed" if ok else "held", "reason": reason})
    return results
