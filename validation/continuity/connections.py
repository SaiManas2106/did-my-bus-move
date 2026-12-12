"""Identify later, ordinary connections separately from permission to stay aboard.

This historical audit never emits type 4 links or modifies a boarding decision.
It checks the two national editions offline. --history and --region additionally
verify the unsliced transfer rules and the four regional calls per connection.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from engine.gtfs import read_feed
from validation.accuracy.scoring import AGENCY, clock, seconds
from validation.extension.__main__ import checked_report, FOLLOWUP
from validation.integrity import SNAPSHOTS
from . import city_sources, other, regional, transfers
from .trace import unique_index

HERE = Path(__file__).parent
REFERENCE = HERE / "connections.json"
MAX_SECONDS = 7200
# Region station IDs and observed raw platform, confirmed in audit_region.
STOPS = {
    other.CITY: (city_sources.STATION, city_sources.PLATFORM),
    "740032468": (regional.VIA["1"], "9022010003032001"),
    "740011106": (regional.VIA["2"], "9022010003064002"),
}


def eligible(trip, stop, destination, arrival, minimum):
    """A later pickup and a single, subsequent drop-off in the same record."""
    ids = trip["stopIds"]
    if stop not in ids or ids.count(destination) != 1:
        return None
    i, j = ids.index(stop), ids.index(destination)
    if i >= j or stop in ids[i+1:j]:
        return None
    start, end = trip["calls"][i], trip["calls"][j]
    dep, arr = start[2], end[1]
    if (not start[3] or not end[4] or not start[5] or not end[5] or dep is None or arr is None
            or not arrival < dep < arr or not minimum <= dep - arrival <= MAX_SECONDS):
        return None
    return dep, arr, trip["id"]


def connect(trips, start_id, same_second_id, line, onward, origin, destination, departure, junction, minimum):
    if type(minimum) is not int or minimum <= 0:
        raise ValueError("Expected a positive generic minimum")
    incoming = regional.only((t for route, t in trips if route == line and t["id"] == start_id),
                             "eligible first leg")
    i = unique_index(incoming, origin)
    first, end = incoming["calls"][i], incoming["calls"][-1]
    stop, at = incoming["stopIds"][-1], end[1]
    if (unique_index(incoming, stop) <= i or destination in incoming["stopIds"][i:] or
            not first[3] or not end[4] or not first[5] or not end[5] or first[2] != seconds(departure)
            or at != seconds(junction) or at <= first[2] or stop not in STOPS):
        raise ValueError("Unverified boarding or transfer stop")
    paired = regional.only((t for route, t in trips if route == onward and t["id"] == same_second_id),
                           "same-second record")
    if (paired["stopIds"][0] != stop or paired["calls"][0][2] != at or
            paired["calls"][0][0] != end[0] or not paired["calls"][0][5]):
        raise ValueError("Original zero-minute split differs")
    options = []
    for route, trip in trips:
        if route != onward or trip["id"] in (start_id, same_second_id):
            continue
        option = eligible(trip, stop, destination, at, minimum)
        if option:
            pos = trip["stopIds"].index(stop)
            if trip["calls"][pos][0] != end[0]:
                raise ValueError("Conflicting transfer stop name")
            options.append(option)
    if not options:
        raise ValueError("No later qualifying departure in the two-hour window")
    dep, arr, ident = min(options)
    if sum(t[0] == dep for t in options) != 1:
        raise ValueError("Multiple eligible departures at the same second")
    return {"fromLine": line, "toLine": onward, "departure": departure, "junction": junction,
            "at": end[0], "stopId": stop, "minimumSeconds": minimum, "waitSeconds": dep-at,
            "next": clock(dep), "arrival": clock(arr), "incoming": start_id,
            "sameSecond": same_second_id, "outgoing": ident, "platform": STOPS[stop][1]}


def dated_trips(report):
    if (report.get("through") or report["board"] is not None or not report["quality"]
            or report["pairs"] != [["2026-07-17", "2026-12-11"]]):
        raise ValueError("Expected the complete historical comparison without linked trips")
    blocked = {i for case in report["quality"]["cases"] if case["kind"] != "ambiguous"
               for i in case["rows"]}
    ids = set()
    for i, row in enumerate(report["rows"]):
        t = row["after"]
        if not t or t["agency"] != AGENCY or row["route"] not in ("1", "2"):
            continue
        if t["id"] in ids or row["reason"] == "coverage_gap":
            raise ValueError("Duplicate record or missing coverage")
        ids.add(t["id"])
        if i in blocked or (row["kind"] == "review" and
                            (row["reason"] != "uncertain_match" or not row["alternatives"])):
            continue
        yield row["route"], t


def replay(suite, review, city, cases):
    report = checked_report(suite, review["dates"], {"1", "2"})
    trips = list(dated_trips(report))
    stamp = list(SNAPSHOTS[suite])[1]
    rules = transfers.frozen()[stamp]
    if rules["feedVersion"] != report["quality"]["versions"][1]:
        raise ValueError("Wrong service edition")
    result = {}
    for key, case in cases.items():
        if key in city:
            e = city[key]
            result[key] = [connect(trips, e["incoming"], e["outgoing"], "2", "1",
                                   other.MORRUM, other.STATION, e["departure"], e["junction"], 300)]
        elif key in review["cases"]:
            line = case["route"]
            result[key] = [
                connect(trips, *e["trips"], line, line, case["originId"], case["destinationId"],
                        e["departure"], e["intermediate"], rules["minima"][e["middleId"]])
                for e in review["cases"][key]["entries"]
                if e["side"] == "after" and len(e["trips"]) == 2
            ]
    return result


def evaluate(review):
    city = json.loads((HERE / "other.json").read_bytes())["city"]
    cases = {c["id"]: c for c in json.loads(FOLLOWUP.read_bytes())["cases"] if c["decision"] == "held"}
    if cases.keys() != set(city) | set(review["cases"]) | {"S25"}:
        raise ValueError("Expected all held cases")
    first = replay("extension", review, city, cases)
    if first != replay("continuity", review, city, cases):
        raise ValueError("Connection evidence differs on adjacent editions")
    waits = Counter(c["waitSeconds"] for group in first.values() for c in group)
    if len(first) != 17 or sum(waits.values()) != 28:
        raise ValueError("Incomplete set of dated transfers")
    return {"format": "ordinary-connections/1", "date": review["dates"][1],
            "scope": "Historical scheduled alternatives only. No in-seat permission or guarantee.",
            "national": {k: review["national"][k]["sha256"] for k in ("20261209", "20261210")},
            "regional": {"url": regional.URL, "sha256": regional.DIGEST, "approximate": True},
            "maxWaitSeconds": MAX_SECONDS, "cases": first}

def check_regional_pair(trips, c):
    incoming = trips[c["incoming"]]
    outgoing = trips[c["outgoing"]]
    city = c["stopId"] == other.CITY
    origin = regional.DESTINATION["2"] if city else regional.ORIGIN
    destination = regional.ORIGIN if city else regional.DESTINATION[c["toLine"]]
    station, platform = STOPS[c["stopId"]]
    start = regional.only((s for s in incoming.stops if s.stop_id == origin), "regional pickup")
    drop = incoming.stops[-1]
    end = regional.only((s for s in outgoing.stops if s.stop_id == destination), "regional destination")
    before = outgoing.stops[:outgoing.stops.index(end)]
    onward = regional.only((s for s in before if s.stop_id == station), "onward platform")
    if (drop.stop_id != station or not drop.source_id or drop.source_id != onward.source_id
            or drop.source_id != platform or platform != c["platform"] or
            incoming.route != c["fromLine"] or outgoing.route != c["toLine"]
            or not (start.pickup and drop.dropoff and onward.pickup and end.dropoff)
            or any(s.exact for s in (start, drop, onward, end))
            or (start.departure, drop.arrival, onward.departure, end.arrival)
            != tuple(seconds(c[k]) for k in ("departure", "junction", "next", "arrival"))):
        raise ValueError("Check regional legs, platform, permissions and clocks")


def audit_region(data, path):
    city_sources.verify_digest(path, regional.DIGEST)
    day = regional.TRAVEL
    with ZipFile(path) as source:
        routes = {r["trip_id"]: r["route_id"]
                  for r in transfers.records(source, "trips.txt", ("trip_id", "route_id"))}
        points = {p for pair in STOPS.values() for p in pair}
        for row in transfers.records(source, "transfers.txt", transfers.FIELDS, exact=True):
            if row["from_stop_id"] in points or row["to_stop_id"] in points:
                raise ValueError("Inspect regional transfer rules at these stops")
    trips = {t.trip_id: t for t in read_feed(path, {day}, {"1", "2"}, agency="Blekinge")[day]
             if routes[t.trip_id] == regional.ROUTES[t.route]}
    for rows in data["cases"].values():
        for c in rows:
            check_regional_pair(trips, c)


def check(review):
    data = evaluate(review)
    if data != json.loads(REFERENCE.read_bytes()):
        raise ValueError("Connection evidence changed. Keep the original and inspect the differences.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--region", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = evaluate(json.loads((HERE / "review.json").read_bytes()))
    city_sources.verify(args.history, args.region)
    rules = transfers.frozen()
    for stamp in data["national"]:
        if transfers.inspect(args.history / f"sweden-{stamp}.zip", stamp) != rules[stamp]:
            raise ValueError("Changed national transfer rules")
    audit_region(data, args.region)
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    elif data != json.loads(REFERENCE.read_bytes()):
        raise ValueError("Original files differ from recorded results")
    print("Verified 28 ordinary connections across two national files and one regional file.")


if __name__ == "__main__":
    main()
