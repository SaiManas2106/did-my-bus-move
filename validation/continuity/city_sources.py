"""Verify the six City Gross coincidences offline. No ride is inferred."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from engine.gtfs import read_feed
from . import regional, transfers


CITY = "740032450"
STATION = "9021010003007000"
PLATFORM = "9022010003007001"
DEPARTURES = ("07:04", "09:04", "12:04", "15:04", "17:03", "20:04")


def verify_digest(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unexpected digest for {path.name}")


def check_minimum(rows):
    rule = regional.only((r for r in rows if r["from_stop_id"] == r["to_stop_id"] == CITY),
                         "City Gross transfer rule")
    if (rule["transfer_type"], rule["min_transfer_time"], rule["from_trip_id"], rule["to_trip_id"]) != (
            "2", "300", "", ""):
        raise ValueError("Expected a generic 300-second transfer minimum")


def observe(trips, departure):
    first, i = regional.only(
        ((t, i) for t in trips if t.route == "2" and t.agency == "Blekinge"
         for i, stop in enumerate(t.stops[:-1]) if stop.stop_id == regional.DESTINATION["2"]
         and stop.departure is not None and regional.clock(stop.departure) == departure), "line 2 boarding")
    start, terminal = first.stops[i], first.stops[-1]
    if (terminal.stop_id != STATION or terminal.source_id != PLATFORM or terminal.arrival is None
            or any(s.stop_id == regional.ORIGIN for s in first.stops[i + 1:])):
        raise ValueError("Unexpected line 2 terminal or direct trip")
    second = regional.only(
        (t for t in trips if t.route == "1" and t.agency == "Blekinge" and t.stops[0].stop_id == STATION
         and t.stops[0].source_id == PLATFORM and t.stops[0].departure == terminal.arrival),
        "line 1 record at City Gross")
    onward = second.stops[0]
    end = regional.only((s for s in second.stops[1:] if s.stop_id == regional.ORIGIN), "Karlshamn call")
    if (not (start.pickup and terminal.dropoff and onward.pickup and end.dropoff)
            or any(s.exact for s in (start, terminal, onward, end))
            or end.arrival is None or not start.departure < terminal.arrival < end.arrival):
        raise ValueError("City Gross access, timing or timepoint flags differ")
    return {"departure": departure, "junction": regional.clock(terminal.arrival),
            "arrival": regional.clock(end.arrival), "incoming": first.trip_id, "outgoing": second.trip_id}


def verify(history, region):
    hashes = transfers.frozen()
    for stamp in ("20261209", "20261210"):
        path = history / f"sweden-{stamp}.zip"
        verify_digest(path, hashes[stamp]["sha256"])
        with ZipFile(path) as source:
            check_minimum(transfers.records(source, "transfers.txt", transfers.FIELDS, exact=True))

    verify_digest(region, regional.DIGEST)
    date = regional.TRAVEL
    trips = read_feed(region, {date}, {"1", "2"}, agency="Blekinge")[date]
    with ZipFile(region) as source:
        routes = {r["trip_id"]: r["route_id"]
                  for r in transfers.records(source, "trips.txt", ("trip_id", "route_id"))}
        local = [t for t in trips if routes[t.trip_id] == regional.ROUTES[t.route]]
        actual = {f"S{i}": observe(local, at) for i, at in enumerate(DEPARTURES, 13)}
        ids = {x[field] for x in actual.values() for field in ("incoming", "outgoing")}
        stops = {STATION, PLATFORM, "9022010003007002"}
        for row in transfers.records(source, "transfers.txt", transfers.FIELDS, exact=True):
            if (row["from_stop_id"] in stops or row["to_stop_id"] in stops or
                    row["from_trip_id"] in ids or row["to_trip_id"] in ids):
                raise ValueError("Unexpected transfer rule at City Gross or for the selected trips")
    expected = json.loads(Path(__file__).with_name("other.json").read_bytes())
    if not isinstance(expected, dict) or expected.get("city") != actual:
        raise ValueError("City Gross observations differ from the recorded cases")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", required=True, type=Path)
    parser.add_argument("--region", required=True, type=Path)
    args = parser.parse_args()
    try:
        verify(args.history, args.region)
    except (OSError, ValueError, BadZipFile, csv.Error) as error:
        parser.exit(1, f"City Gross audit failed: {error}\n")
    print("Verified S13 to S18 against two national editions and one regional edition. No ride inferred.")


if __name__ == "__main__":
    main()
