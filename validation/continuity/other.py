"""Check the other seven holds without treating a change of line as a connection."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from validation.accuracy.scoring import AGENCY, clock, seconds
from validation.extension.__main__ import checked_report, FOLLOWUP
from .regional import only
from .trace import unique_index
from .transfers import records

FROZEN = "360d16bc31b58d009f2f205d10c9471e2cda95c4e2a67b67661813755851fa4b"
MORRUM, CITY, STATION = "740011108", "740032450", "740000073"
RONNEBY, KUNGSPLAN = "740000069", "740020510"


def calls_at(trips, line, stop, at):
    for route, t in trips:
        if route != line:
            continue
        for i, key in enumerate(t["stopIds"][:-1]):
            if key == stop and t["calls"][i][2] == at:
                if unique_index(t, stop) != i or not t["calls"][i][5]:
                    raise ValueError("Ambiguous stop or clock")
                yield t, i


def city_trace(trips, departure):
    first, i = only(calls_at(trips, "2", MORRUM, seconds(departure)), "line 2 call")
    boundary = first["calls"][-1]
    if (not first["calls"][i][3] or STATION in first["stopIds"][i:] or
            unique_index(first, CITY) != len(first["calls"]) - 1 or not boundary[4] or
            not boundary[5] or boundary[1] is None or boundary[1] <= seconds(departure)):
        raise ValueError("Unexpected line 2 terminal or access")
    # Screen both public lines for competing departures before reading the destination.
    second, route = only(((t, r) for r, t in trips if t["stopIds"][0] == CITY
                          and t["calls"][0][2] == boundary[1]), "same-second departure")
    j = unique_index(second, STATION)
    start, end = second["calls"][0], second["calls"][j]
    if (route != "1" or first["id"] == second["id"] or unique_index(second, CITY) != 0
            or start[0] != boundary[0] or start[0] != "City Gross" or not start[3] or not start[5]
            or not end[4] or not end[5] or end[1] is None or end[1] <= boundary[1]):
        raise ValueError("Unexpected onward record")
    return {"departure": departure, "junction": clock(boundary[1]), "arrival": clock(end[1]),
            "incoming": first["id"], "outgoing": second["id"]}


def festival_trace(trips, departure, rows):
    t, i = only(calls_at(trips, "600", RONNEBY, seconds(departure)), "festival call")
    j = unique_index(t, KUNGSPLAN)
    end = t["calls"][j]
    raw = only((r for r in rows if r["trip_id"] == t["id"] and r["stop_id"] == RONNEBY),
               "original pickup rule")
    if (raw["pickup_type"] != "1" or raw["departure_time"] != departure + ":00" or
            t["calls"][i][3] or j <= i or not end[4] or not end[5] or
            end[1] is None or not 86400 <= end[1] < 172800):
        raise ValueError("Festival rule or service date changed")
    return {"id": "S25", "departure": departure, "arrival": clock(end[1] - 86400),
            "trip": t["id"], "pickupType": int(raw["pickup_type"])}


def check(labels):
    raw = Path(__file__).with_name("other.json").read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != FROZEN:
        raise ValueError("Supplementary evidence changed")
    review = json.loads(raw)
    cases = {c["id"]: c for c in json.loads(FOLLOWUP.read_bytes())["cases"]
             if c["decision"] == "held" and c["reason"] != "split"}
    if set(cases) != set(review["city"]) | {"S25"} or len(cases) != 7:
        raise ValueError("Expected the seven other holds")
    for key, case in cases.items():
        label = labels["cases"][int(key[1:]) - 1]
        if any(case[k] != v for k, v in label.items()):
            raise ValueError("Published label changed")
    for suite in ("extension", "continuity"):
        report = checked_report(suite, labels["dates"], {"1", "2"})
        trips = [(r["route"], r["after"]) for r in report["rows"]
                 if r["after"] and r["after"]["agency"] == AGENCY]
        for key, expected in review["city"].items():
            if city_trace(trips, cases[key]["firstAfter"]) != expected:
                raise ValueError(f"{suite} differs at City Gross for {key}")
    report = checked_report("extension", labels["dates"], {"600"})
    trips = [(r["route"], r["before"]) for r in report["rows"]
             if r["before"] and r["before"]["agency"] == AGENCY]
    with ZipFile(FOLLOWUP.parent / "fixtures/blekinge-20260715.zip") as source:
        rows = records(source, "stop_times.txt", ("trip_id", "stop_id", "departure_time", "pickup_type"))
        if festival_trace(trips, cases["S25"]["before"], rows) != review["festival"]:
            raise ValueError("Inspect festival boarding access")
