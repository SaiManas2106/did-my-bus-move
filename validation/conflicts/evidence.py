"""Reconstruct calendar and call evidence. Never pass it to the boarding checker."""
from datetime import date, timedelta
from hashlib import sha256

from engine.gtfs import FeedInfo, read_feed
from validation.archive.extract import digest

from . import REGIONAL_SHA, REGIONAL_URL

START = date(2026, 12, 7)
DAYS = {START + timedelta(days=n) for n in range(36)}
CONTROL = date(2026, 11, 27)
HOLIDAYS = {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-01-06"}
CITY, PUKAVIK, KYLINGE, JAMSHOG, NORRA = "740032450", "740032600", "740010864", "740000488", "740032879"
RYD, KYRKHULT, BISKOPS = "740000134", "740000548", "740010101"
# National stop ID → national name, regional stop area, regional name.
# A separate platform identifier is retained for each regional observation.
STOPS = {
    CITY: ("City Gross", "9021010003007000", "City Gross"),
    PUKAVIK: ("Pukaviks rondell", "9021010003191000", "Pukaviks rondell"),
    KYLINGE: ("Kylinge väg 121", "9021010004100000", "Kylinge"),
    JAMSHOG: ("Jämshög Bygatan", "9021010006011000", "Jämshög"),
    NORRA: ("Norra Vilboken", "9021010006125000", "Norra Vilboken"),
    RYD: ("Ryd terminal", "9021010063371000", "Ryd terminal"),
    KYRKHULT: ("Kyrkhult", "9021010096051000", "Kyrkhult"),
    BISKOPS: ("Biskopsmåla", "9021010096061000", "Biskopsmåla"),
}
FIRST, SECOND = "100630000002000001", "100630000102000001"
THROUGH, LOCAL = "100682000003000001", "100682000005000001"
PATHS = {
    FIRST: ("630", [CITY, PUKAVIK, KYLINGE, JAMSHOG, NORRA]),
    SECOND: ("630", [CITY, PUKAVIK, KYLINGE, JAMSHOG, NORRA]),
    THROUGH: ("682", [RYD, KYRKHULT, BISKOPS]),
    LOCAL: ("682", [KYRKHULT, BISKOPS]),
}
PAIRS = [
    ("630", PUKAVIK, KYLINGE), ("630", KYLINGE, JAMSHOG), ("630", JAMSHOG, NORRA),
    ("630", PUKAVIK, JAMSHOG), ("682", KYRKHULT, BISKOPS),
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clock(value):
    require(value is not None and value % 60 == 0, "Missing or sub-minute checkpoint")
    return f"{value // 3600:02}:{value // 60 % 60:02}"


def load(path, version, regional=False):
    days = DAYS | ({CONTROL} if version < CONTROL else set())
    metadata, through = FeedInfo(), {}
    schedule = read_feed(path, days, routes={"630", "682"}, agency="Blekinge" if regional else "258",
                         metadata=metadata, through=through)
    require(metadata.version == version.isoformat() and set(schedule) == days, "Inconsistent date coverage")
    require(not any(through.values()), "Reassess explicit through links")
    for trips in schedule.values():
        require(len(trips) == len({t.trip_id for t in trips}), "Repeated trip ID")
        require(all(t.agency == ("Blekinge" if regional else "Blekingetrafiken") for t in trips), "Wrong agency")
    return schedule


def checkpoint(trip, key, regional=False):
    name, area, label = STOPS[key]
    wanted_id, wanted_name = (area, label) if regional else (key, name)
    indices = [i for i, c in enumerate(trip.stops) if c.stop_id == wanted_id or c.name == wanted_name]
    if not indices:
        return None
    require(len(indices) == 1, f"Ambiguous {wanted_name}")
    pos = indices[0]
    stop = trip.stops[pos]
    require(stop.stop_id == wanted_id and stop.name == wanted_name, f"Identity conflict at {wanted_name}")
    require(stop.exact != regional, f"Unexpected timepoint flag at {wanted_name}")
    require(stop.arrival == stop.departure, f"Separate arrival and departure at {wanted_name}")
    return pos, stop


def departures(trips, route, origin, destination, regional=False):
    """Scan all journeys on the line. The four reference trip IDs never select the options."""
    found = []
    for trip in trips:
        if trip.route != route:
            continue
        start = checkpoint(trip, origin, regional)
        end = checkpoint(trip, destination, regional)
        if not start or not end or start[0] >= end[0]:
            continue
        if not start[1].pickup or not end[1].dropoff:
            continue
        time = clock(start[1].departure)
        if "05:00" <= time < "10:00":
            require(end[1].arrival is not None and end[1].arrival > start[1].departure, "Check call order")
            found.append((time, trip.trip_id))
    require(len(found) == len({t for t, _ in found}), "Duplicate boarding at the same minute")
    return sorted(found)


def morning_digest(schedule, regional=False):
    """Compare every morning, including empty days and trips outside the four named columns."""
    digest = sha256()
    for day in sorted(DAYS):
        for route, origin, destination in PAIRS:
            times = [t for t, _ in departures(schedule[day], route, origin, destination, regional)]
            row = "|".join([day.isoformat(), route, origin, destination, *times])
            digest.update((row + "\n").encode())
    return digest.hexdigest()


def trace(trip, regional=False):
    route, stops = PATHS[trip.trip_id]
    require(route == trip.route, "Unexpected route for morning column")
    calls = {}
    previous = -1
    for i, key in enumerate(stops):
        found = checkpoint(trip, key, regional)
        require(found is not None, f"Missing checkpoint {key}")
        pos, stop = found
        require(pos > previous and (i or pos == 0), "Incorrect direction or origin")
        require((i == len(stops) - 1 or stop.pickup) and (not i or stop.dropoff), "Restricted call")
        calls[key] = {"position": pos + 1, "time": clock(stop.departure)}
        if regional:
            require(stop.source_id, "Regional platform missing")
            calls[key]["platform"] = stop.source_id
        previous = pos
    return {"route": route, "totalCalls": len(trip.stops), "calls": calls}


def calendar(schedule, regional=False):
    """Verify every active instance of each referenced trip during the common window."""
    result = {}
    for day in sorted(DAYS):
        for trip in schedule[day]:
            if trip.trip_id not in PATHS:
                continue
            row = trace(trip, regional)
            saved = result.setdefault(trip.trip_id, {"pattern": row, "active": []})
            require(row == saved["pattern"], "Pattern changed under one trip ID")
            saved["active"].append(day.isoformat())
    require(set(result) == set(PATHS), "Missing reference journey")
    ordinary = {d.isoformat() for d in DAYS if d.weekday() < 5} - HOLIDAYS
    for first, second in [(FIRST, SECOND), (THROUGH, LOCAL)]:
        left, right = result[first]["active"], result[second]["active"]
        require(len(left) + len(right) == len(ordinary) and set(left + right) == ordinary,
                "Unexpected overlap or gap in weekday service")
    return result


def regional_observations(path):
    require(digest(path) == REGIONAL_SHA, "Unexpected Blekinge regional ZIP")
    version = date(2026, 12, 9)
    schedule = load(path, version, regional=True)
    return {"date": version.isoformat(), "url": REGIONAL_URL, "sha256": REGIONAL_SHA,
            "approximate": True, "sharedPublisher": True, "journeys": calendar(schedule, regional=True),
            "morningSha256": morning_digest(schedule, regional=True)}


def check_regional(regional, national):
    require(regional["sha256"] == REGIONAL_SHA and regional["approximate"] is True
            and regional["sharedPublisher"] is True, "Regional provenance changed")
    require(set(regional["journeys"]) == set(national), "Missing regional evidence")
    for tid, data in regional["journeys"].items():
        calls = {key: {"position": c["position"], "time": c["time"]}
                 for key, c in data["pattern"]["calls"].items()}
        observed = {**data, "pattern": {**data["pattern"], "calls": calls}}
        require(observed == national[tid], f"Regional and national calendars or checkpoints differ for {tid}")
