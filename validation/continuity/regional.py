"""Cross-check December departures in the public Blekingetrafiken regional archive.

This compares record structure. Even an exact platform and clock coincidence
does not show that passengers can stay aboard. The July slot is unavailable.
"""
import argparse
from collections import Counter
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from engine.gtfs import FeedInfo, read_feed
from .transfers import records


HERE = Path(__file__).parent
REFERENCE = HERE / "regional.json"
FROZEN = "f1402653aa3988b28762a9ac1631b200b27e4c4120e8ba35798b71b8d34fef82"
VERSION = "2026-12-09"
TRAVEL = date(2026, 12, 11)
DIGEST = "a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341"
URL = ("https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/"
       "mdb-3245-202612100118.zip")
ORIGIN = "9021010093001000"
ROUTES = {"1": "9011010003100000", "2": "9011010003200000"}
VIA = {"1": "9021010003032000", "2": "9021010003064000"}
DESTINATION = {"1": "9021010003026000", "2": "9021010003050000"}
NAMES = {
    ORIGIN: "Karlshamn Resecentrum",
    VIA["1"]: "Stora vägen", VIA["2"]: "Mörrums kyrka",
    DESTINATION["1"]: "Svängsta centrum", DESTINATION["2"]: "Mörrum Stationsvägen",
}
LINES = {f"S{i:02}": "1" for i in (7, 8, 9, 11, 12)} | {f"S{i}": "2" for i in range(19, 25)}


def only(items, label):
    values = list(items)
    if len(values) != 1:
        raise ValueError(f"Expected one {label}, found {len(values)}")
    return values[0]


def clock(seconds):
    if seconds is None:
        raise ValueError("Missing regional clock")
    hours, other = divmod(seconds, 3600)
    minutes, seconds = divmod(other, 60)
    return f"{hours:02}:{minutes:02}" + (f":{seconds:02}" if seconds else "")


def trace(trips, line, departure):
    """The input time selects a boarding. Never select by the expected arrival."""
    line_trips = [t for t in trips if t.route == line and t.agency == "Blekinge"]
    first, i = only(((t, i) for t in line_trips for i, stop in enumerate(t.stops[:-1])
                     if stop.stop_id == ORIGIN and stop.pickup and stop.departure is not None
                     and clock(stop.departure) == departure), f"boarding on {line} at {departure}")
    start = first.stops[i]
    via, destination = VIA[line], DESTINATION[line]
    path = first.stops[i:]
    trips_used = [first.trip_id]
    platform = None
    if not any(s.stop_id == destination for s in path):
        terminal = path[-1]
        platform = terminal.source_id
        if not platform or terminal.stop_id != via or terminal.arrival is None:
            raise ValueError("No matching regional terminal platform")
        # A same-stop transfer is insufficient. Preserve only a single
        # counterpart on the same platform at the exact same second.
        onward = only((t for t in line_trips if t.trip_id != first.trip_id
                       and t.stops[0].stop_id == via and t.stops[0].source_id == platform
                       and t.stops[0].departure == terminal.arrival), "possible continuation")
        trips_used.append(onward.trip_id)
        departure_call = onward.stops[0]
        if departure_call.name != NAMES[via]:
            raise ValueError("Conflicting regional boundary name")
        path += onward.stops[1:]
    j = only((j for j, s in enumerate(path) if s.stop_id == destination), "destination")
    end = path[j]
    # The line 2 loop visits Mörrums kyrka again after Stationsvägen.
    # Only the segment between boarding and alighting can witness this ride.
    boundary = only((s for s in path[1:j] if s.stop_id == via), "intermediate stop")
    if not platform:
        departure_call = boundary
    if (not end.dropoff or any(s.stop_id == ORIGIN for s in path[1:j])
            or any(s.name != NAMES[s.stop_id] for s in (start, boundary, end))
            or boundary.arrival is None or departure_call.departure is None or end.arrival is None
            or not start.departure <= boundary.arrival <= departure_call.departure <= end.arrival):
        raise ValueError("Unusable regional path")
    return {
        "trips": trips_used, "platform": platform,
        "departure": clock(start.departure), "boundary": clock(boundary.arrival),
        "arrival": clock(end.arrival), "departureExact": start.exact,
        "boundaryArrivalExact": boundary.exact, "boundaryDepartureExact": departure_call.exact,
        "arrivalExact": end.exact,
        "boundaryRevisited": any(s.stop_id == via for s in path[j + 1:]),
    }


def inspect(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected regional archive digest")
    info = FeedInfo()
    trips = read_feed(path, {TRAVEL}, set(ROUTES), agency="Blekinge", metadata=info)[TRAVEL]
    with ZipFile(path) as source:
        feed = only(records(source, "feed_info.txt", ("feed_id",)), "regional feed")
        if info.version != VERSION or feed["feed_id"] != "SE-bt":
            raise ValueError("Unexpected regional feed or version")
        # Different towns use the same public route labels.
        route_ids = {t["trip_id"]: t["route_id"]
                     for t in records(source, "trips.txt", ("route_id", "trip_id"))}
        trips = [t for t in trips if route_ids[t.trip_id] == ROUTES[t.route]]
        counts = Counter(r["transfer_type"] or "0"
                         for r in records(source, "transfers.txt", ("transfer_type",)))
    printed = json.loads((HERE / "printed.json").read_bytes())
    if set(printed) != LINES.keys():
        raise ValueError("Expected the eleven reviewed cases")
    cases = {}
    for key, rows in printed.items():
        cases[key] = [None]
        for departure, boundary, arrival, _ in rows[1:]:
            item = trace(trips, LINES[key], departure)
            if (item["boundary"], item["arrival"]) != (boundary, arrival):
                raise ValueError(f"Regional clocks disagree with print in {key} at {departure}")
            cases[key].append(item)
    return {
        "source": {
            "url": URL, "sha256": DIGEST, "feedVersion": VERSION,
            "serviceDate": TRAVEL.isoformat(), "transferCounts": dict(counts),
            "origin": ORIGIN, "routes": ROUTES, "via": VIA, "destination": DESTINATION,
            "names": NAMES,
        },
        "cases": cases,
    }


def frozen(path=REFERENCE):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FROZEN:
        raise ValueError("Changed regional evidence")
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.resolve() == REFERENCE.resolve():
        parser.error("Use a separate output file to preserve frozen evidence.")
    try:
        result = inspect(args.directory / "region-20261209.zip")
        if args.check:
            if result != frozen():
                raise ValueError("Regional timetable observations have changed")
            print("Verified regional observations for 11 December. July regional edition unavailable.")
        if args.output:
            args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8", newline="\n")
        elif not args.check:
            print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, BadZipFile, csv.Error) as error:
        parser.exit(1, f"Regional audit failed: {error}\n")


if __name__ == "__main__":
    main()
