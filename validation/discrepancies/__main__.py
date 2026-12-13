"""Audit disputed boarding minutes. All selections are exact. No timetable repair."""
import argparse
from datetime import date
import json
from pathlib import Path

from engine.gtfs import FeedInfo, read_feed
from validation.integrity import SNAPSHOTS, verify
from validation.north.__main__ import locked

HERE = Path(__file__).parent
FILES = SNAPSHOTS["discrepancies"]
NORTH = "8fe1238d0700f72e693df1110ee3c9d5359db533222f9ddd100f043acefab777"
FRESH = "6c68b5f96f9a93896b40fce0ea0bcf00575281ee5dfc7f9e15e4dbcf6f3e6b9e"
CITY = "4dfb9bfd462535c3018801615f4d5bfd400da0a3018811ebad0ddd177f84ad90"
JULY = {"20260716": "2026-07-31", "20260724": "2026-07-31", "20260730": "2026-07-31"}
REGULAR = {"20261112": "2026-11-20", "20261119": "2026-11-20",
           "20261125": "2026-12-04", "20261203": "2026-12-04"}
RODEBY, SPJUTSBYGD, KESTORP, STENGOL = "740000521", "740011462", "740010773", "740011485"
FRIDLEVSTAD, BYGATAN, KEMIVAGEN, ALNARYD = "740010377", "740024914", "740032059", "740010013"
CENTRUM, VARVET, AMIRALEN, URAN = "740023372", "740031821", "740031800", "740031859"
# Transcribed from the weekday operator columns. The printed boundary in
# these columns is a departure. The line 4 PDF sometimes labels an arrival.
# Start time, intermediate city call, regional boundary and destination times,
# regional accessible PDF page, city PDF page, city time, city call role.
COLUMNS = {
    "N13": ("08:00", "08:16", "08:25", "08:37", 14, 18, "08:25", "departure"),
    "N14": ("12:00", "12:17", "12:27", "12:39", 15, 22, "12:27", "departure"),
    "N15": ("15:00", "15:17", "15:27", "15:39", 15, 25, "15:27", "departure"),
    "N17": ("18:00", "18:16", "18:25", "18:37", 16, 31, "18:25", "departure"),
    "N18": ("22:25", "22:41", "22:50", "23:02", 16, 35, "22:50", "departure"),
    "Z18": ("16:37", "16:53", "17:03", "17:21", 9, 25, "17:03", "departure"),
    "P19": ("17:07", "17:23", "17:38", "17:45", 12, 30, "17:37", "arrival"),
    "P25": ("17:07", "17:23", "17:38", "17:53", 12, 30, "17:37", "arrival"),
}
# Timed checkpoints after Rödeby at Kestorp, Stengöl and Spjutsbygd.
STANDARD = {
    "N13": ("08:30", "08:34", "08:37"), "N14": ("12:32", "12:36", "12:39"),
    "N15": ("15:32", "15:36", "15:39"), "N17": ("18:30", "18:34", "18:37"),
    "N18": ("22:55", "22:59", "23:02"), "Z18": ("17:14", "17:18", "17:21"),
}


def require(test, message):
    if not test:
        raise ValueError(message)


def one(items, name):
    items = list(items)
    require(len(items) == 1, f"Expected one {name}, found {len(items)}")
    return items[0]


def clock(seconds):
    require(seconds is not None and seconds % 60 == 0, "Missing or sub-minute time")
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}"


def minutes(value):
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def edition(stamp, day):
    when, metadata, through = date.fromisoformat(day), FeedInfo(), {}
    require(when.weekday() == 4 and date.fromisoformat(stamp) < when, "Invalid source or calendar day")
    path = HERE / "fixtures" / f"blekinge-{stamp}.zip"
    trips = read_feed(path, {when}, agency="258", metadata=metadata, through=through)[when]
    require(metadata.version == date.fromisoformat(stamp).isoformat(), "Wrong feed version")
    require(not through.get(when), "Recheck explicit in-seat links")
    require(all(t.agency == "Blekingetrafiken" for t in trips), "Unexpected operator")
    return trips


def ordered(trip, *ids):
    """Require the actual ordered calls. Never infer direction from a headsign."""
    path = [c.source_id or c.stop_id for c in trip.stops]
    if any(path.count(stop) != 1 for stop in ids):
        return None
    positions = [path.index(stop) for stop in ids]
    if positions != sorted(positions):
        return None
    return [trip.stops[i] for i in positions]


def evidence(call):
    require(call.exact, "Estimated time")
    return {"id": call.stop_id, "stop": call.name, "arrival": clock(call.arrival),
            "departure": clock(call.departure), "pickup": call.pickup, "dropoff": call.dropoff}


def city(trips, start, via, express):
    origin, point = (VARVET, AMIRALEN) if express else (CENTRUM, URAN)
    matches = []
    for t in trips:
        if t.route != "4" or t.stops[0].stop_id != origin or t.stops[-1].stop_id != RODEBY:
            continue
        if clock(t.stops[0].departure) == start:
            matches.append(t)
    trip = one(matches, "line 4 departure from the printed origin")
    calls = ordered(trip, origin, point, RODEBY)
    require(calls and clock(calls[1].departure) == via, "Line 4 direction or checkpoint changed")
    require(calls[0].pickup and not calls[-1].pickup and calls[-1].dropoff, "Check line 4 boarding access")
    return trip.trip_id, [evidence(c) for c in calls]


def candidates(trips, case):
    """A same-minute alternative can travel in a different direction."""
    result = []
    for t in trips:
        if t.route != case["route"]:
            continue
        calls = ordered(t, case["originId"], case["destinationId"])
        if not calls:
            continue
        origin, dest = calls
        require(origin.exact and dest.exact, "Uncertain time on the requested route")
        if not origin.pickup or not dest.dropoff:
            continue
        require(clock(origin.departure) != case["before"], "Exact printed departure now present")
        if clock(origin.departure) == case["review"]["nearby"][0]["at"]:
            result.append((t, origin, dest))
    return one(result, "direct eligible archive record")


def branch(trips, trip):
    # The Fur trip passes a junction with a similar name. Require separate
    # identities, a different path and the printed downstream checkpoints.
    options = [t for t in trips if t.route == "172" and t.stops[0].stop_id == RODEBY
               and t.stops[0].departure == trip.stops[0].departure and t.trip_id != trip.trip_id]
    other = one(options, "other 17:10 branch")
    calls = ordered(other, RODEBY, "740023361", "740011168", "740000771", "740024854")
    require(calls and not any(c.stop_id == SPJUTSBYGD for c in other.stops), "Check the Fur branch")
    require(calls[0].pickup and all(c.exact for c in calls) and
            [clock(c.departure) for c in calls[2:]] == ["17:26", "17:34", "17:44"], "Unexpected Fur timing")
    require(trip.stops[-1].stop_id == "740032033" and other.stops[-1].stop_id == "740024854",
            "Unexpected route terminus")
    alternative, at = city(trips, "16:38", "16:56", True)
    require(at[-1]["arrival"] == "17:10", "Check second city arrival")
    return {"otherTrip": other.trip_id, "otherTerminus": other.stops[-1].name,
            "otherCalls": [evidence(c) for c in calls], "otherIncomingTrip": alternative}


def observe(trips, case, stamp, day):
    code = case["id"]
    start, via, _, _, *_ = COLUMNS[code]
    incoming, city_calls = city(trips, start, via, case["route"] == "173")
    trip, origin, dest = candidates(trips, case)
    require(trip.stops[0].stop_id == RODEBY and trip.stops[0].pickup, "Unexpected regional origin")
    if case["route"] == "172":
        calls = ordered(trip, RODEBY, KESTORP, STENGOL, SPJUTSBYGD)
        require(calls and tuple(clock(c.departure) for c in calls[1:]) == STANDARD[code],
                "Downstream 172 checkpoints changed")
        require(calls[-1].dropoff and clock(calls[-1].arrival) == STANDARD[code][-1], "Check Spjutsbygd")
    else:
        calls = ordered(trip, RODEBY, KEMIVAGEN, FRIDLEVSTAD, BYGATAN, ALNARYD)
        require(calls and trip.stops[-1].stop_id == ALNARYD, "Check 173 direction")
        require([clock(c.departure) for c in calls] == ["17:37", "17:38", "17:44", "17:52", "17:57"],
                "Unexpected 173 column")
    departure = clock(trip.stops[0].departure)
    require(minutes(departure) >= minutes(city_calls[-1]["arrival"]), "City trip arrives later")
    extra = branch(trips, trip) if code == "Z18" else {"otherTrip": None, "otherTerminus": None}
    return {"edition": date.fromisoformat(stamp).isoformat(), "date": day, "trip": trip.trip_id,
            "incomingTrip": incoming, "incomingArrival": city_calls[-1]["arrival"],
            "regionalDeparture": departure, "regionalTerminus": trip.stops[-1].name,
            "archived": clock(origin.departure), "archivedDestination": clock(dest.arrival),
            "cityCalls": city_calls, "regionalCalls": [evidence(c) for c in calls], **extra}

def audit_case(case, source, city_source, archive):
    code = case["id"]
    _, _, boundary, destination, altpage, citypage, city_minute, city_role = COLUMNS[code]
    kind = "branch" if code == "Z18" else "column" if code.startswith("P") else "boundary"
    samples = REGULAR if kind == "branch" else JULY
    primary = "20261119" if kind == "branch" else "20260730"
    observations = {stamp: observe(archive[stamp], case, stamp, day) for stamp, day in samples.items()}
    row = observations[primary]
    require(case["review"]["nearby"] == [{"trip": row["trip"], "at": row["archived"]}],
            "Observed trip differs from the original review")
    for item in observations.values():
        for key in ("incomingArrival", "regionalDeparture", "regionalTerminus", "archived",
                    "archivedDestination", "otherTerminus", "regionalCalls", "cityCalls"):
            require(item[key] == row[key], f"{code} changed across editions at {key}")
    require(row["incomingArrival"] == city_minute, "Revisit the city document")
    require(case["before"] == ("17:45" if code == "P25" else boundary), "Check the printed boarding")
    delta = minutes(row["archived"]) - minutes(case["before"])
    require(delta == {"boundary": 1, "column": -1, "branch": 7}[kind], "Re-evaluate the discrepancy")
    pair = {"P19": "P25", "P25": "P19"}.get(code)
    return {**{k: case[k] for k in ("id", "route", "from", "to", "originId", "destinationId")},
            "kind": kind, "printed": case["before"], "deltaMinutes": delta, "pairedCase": pair,
            "printedBoundary": boundary, "printedDestination": destination,
            "gridUrl": source["url"] + f"#page={case['pages'][0]}",
            "accessibleUrl": source["accessible"] + f"#page={altpage}",
            "cityUrl": city_source["url"] + f"#page={citypage}", "cityMinute": city_minute,
            "cityRole": city_role, "decision": case["decision"], **row,
            "editions": list(observations.values())}


def verify_combined(cases):
    require([c["id"] for c in cases] == list(COLUMNS), "Missing, duplicate or reordered cases")
    for case in cases:
        primary = one((r for r in case["editions"] if r["edition"] == case["edition"]), "primary edition")
        require(all(case.get(k) == v for k, v in primary.items()), "Primary observation differs from its summary")
        require(case["decision"] == "missing" and case["printed"] != case["archived"],
                "Unverified conclusion")
        require(case["pairedCase"] == {"P19": "P25", "P25": "P19"}.get(case["id"]), "Wrong paired case")
    for stamp, day in {**JULY, **REGULAR}.items():
        edition_date = date.fromisoformat(stamp).isoformat()
        subset = [c for c in cases if (c["id"] == "Z18") == (stamp in REGULAR)]
        legs = {}
        for case in subset:
            dates = REGULAR if case["id"] == "Z18" else JULY
            require([r["edition"] for r in case["editions"]] == [date.fromisoformat(d).isoformat() for d in dates],
                    "Missing, duplicate or reordered edition")
            row = one((r for r in case["editions"] if r["edition"] == edition_date), "observation")
            require(row["date"] == day, "Wrong service date")
            require(row["incomingArrival"] == row["cityCalls"][-1]["arrival"] and
                    row["regionalDeparture"] == row["regionalCalls"][0]["departure"], "Wrong boundary")
            require(not row["cityCalls"][-1]["pickup"] and row["regionalCalls"][0]["pickup"],
                    "Unverified boarding at Rödeby")
            boarding = one((r for r in row["regionalCalls"] if r["id"] == case["originId"]), "origin")
            destination = one((r for r in row["regionalCalls"] if r["id"] == case["destinationId"]), "destination")
            require(boarding["pickup"] and destination["dropoff"] and boarding["departure"] == row["archived"]
                    and destination["arrival"] == row["archivedDestination"], "Wrong dated boarding")
            legs[case["id"]] = row
        if stamp in JULY:
            for field in ("trip", "incomingTrip", "cityCalls", "regionalCalls"):
                require(legs["P19"][field] == legs["P25"][field], "Changed shared column")
            require(legs["P19"]["archivedDestination"] == legs["P25"]["archived"], "Check Fridlevstad")
            del legs["P25"]
        trip_ids = [r[k] for r in legs.values() for k in ("trip", "incomingTrip", "otherTrip", "otherIncomingTrip")
                    if r.get(k)]
        require(len(trip_ids) == len(set(trip_ids)), "Unexpected duplicate record ID in an edition")


def control(trips):
    # N16 is outside the eight gaps. The same arrangement need not produce
    # a mismatch between the printed departure and the regional record.
    incoming, calls = city(trips, "16:00", "16:17", False)
    trip = one((t for t in trips if t.route == "172" and t.stops[0].stop_id == RODEBY
                and clock(t.stops[0].departure) == "16:28"), "N16 control")
    pair = ordered(trip, RODEBY, SPJUTSBYGD)
    require(pair and all(c.exact for c in pair) and pair[0].pickup and pair[1].dropoff
            and clock(pair[1].arrival) == "16:39" and calls[-1]["arrival"] == "16:27",
            "Control changed")
    return {"incomingTrip": incoming, "incomingArrival": calls[-1]["arrival"],
            "trip": trip.trip_id, "regionalDeparture": clock(pair[0].departure)}


def evaluate():
    verify(HERE / "fixtures", FILES)
    require(set(FILES) == JULY.keys() | REGULAR.keys(), "Unexpected fixture inventory")
    root = HERE.parent
    north = locked(root / "north/retest.json", NORTH)
    fresh = locked(root / "fresh/retest.json", FRESH)
    city_docs = locked(root / "accuracy/key.json", CITY)["sources"]["4"]
    archive = {stamp: edition(stamp, day) for stamp, day in {**JULY, **REGULAR}.items()}
    cases = []
    for group in (north["northChange"], north["northControl"], fresh["freshChange"], fresh["freshControl"]):
        for case in group["cases"]:
            if case["outcome"] != "missing":
                continue
            require(case["id"] in COLUMNS and case["decision"] == "missing" and case["reason"] == "unavailable"
                    and case["oldId"] is None and not case["anchors"], "Changed original decision")
            doc = group["sources"][case["route"]][0]
            cases.append(audit_case(case, doc, city_docs[int(case["id"] == "Z18")], archive))
    verify_combined(cases)
    found = one((c for c in north["northChange"]["cases"] if c["id"] == "N16"), "N16")
    require(found["before"] == "16:28" and found["outcome"] == "hit", "Control baseline changed")
    controls = [control(archive[stamp]) for stamp in JULY]
    require(all(c == controls[0] for c in controls), "Control differs across editions")
    return {"format": "discrepancies/1", "fixtures": FILES, "cases": cases,
            "control": {"id": found["id"], "printed": found["before"], **controls[0]}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = evaluate()
    if args.check:
        require(result == json.loads((HERE / "result.json").read_bytes()), "Discrepancy review changed")
        print("Eight questions, seven archive editions, 25 dated observations and one exact control verified.")
        print("The eight archived decisions remain unavailable.")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
