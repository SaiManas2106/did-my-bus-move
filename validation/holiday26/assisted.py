"""Post-score archive label diagnostic. Never changes the frozen boarding checker."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from validation.holdout26.__main__ import labels
from validation.independent.__main__ import require_identical
from .prediction import AGENCY, DAYS, FILES, HERE, KEY, REGIONAL, batches, locked
from .original import run

FIRST = "7e4ca6616d9843657701a21ebdba20f846be168d9ae3c667418f22c06f64423d"
ROUTES = {"ronneby": ("258", AGENCY, "1", "100000000021000001-1"),
          "regional": ("276", REGIONAL, "561", "121120000293907096-561")}
# Printed stop, archive label, exact national stop ID and coordinates.
STOPS = {
    "ronneby": [
        ("Fanjunkarevägen", "Ronneby Fanjunkarevägen", "740032204", "56.250518", "15.283106"),
        ("Kallinge torg", "Kallinge torg", "740000104", "56.246025", "15.286922"),
    ],
    "regional": [
        ("Jämshög", "Jämshög Bygatan", "740000488", "56.240668", "14.530842"),
        ("Näsum Genvägen", "Näsum Genvägen", "740023393", "56.175759", "14.501931"),
        ("Axeltorp", "Bromölla Axeltorp", "740014612", "56.144671", "14.521487"),
        ("Bromölla station", "Bromölla station", "740000141", "56.067342", "14.479502"),
    ],
}
TRIPS = {"ronneby": (51, 32), "regional": (54, 16)}
AIRPORT = {"12:44", "13:44", "14:44", "15:44", "17:44", "19:44", "21:44", "22:53"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(z, file):
    with io.TextIOWrapper(z.open(file + ".txt"), encoding="utf-8-sig", newline="") as src:
        yield from csv.DictReader(src, strict=True)


def paths(z, route, day):
    # The four pinned sources use explicit exceptions, no recurring weekdays.
    records = [r for r in rows(z, "trips") if r["route_id"] == route]
    trips = {r["trip_id"]: r["service_id"] for r in records}
    require(len(records) == len(trips), "Duplicate trip")
    services = set(trips.values())
    weekdays = "monday tuesday wednesday thursday friday saturday sunday".split()
    calendar = [r for r in rows(z, "calendar") if r["service_id"] in services]
    require(len(calendar) == len(services) and {r["service_id"] for r in calendar} == services and
            all(r[k] == "0" for r in calendar for k in weekdays), "Unexpected weekly service")
    active = set()
    for r in rows(z, "calendar_dates"):
        service = r["service_id"]
        if service in services and r["date"] == day.replace("-", ""):
            require(service not in active and r["exception_type"] == "1", "Unexpected service exception")
            active.add(service)
    calls = {t: [] for t, service in trips.items() if service in active}
    for r in rows(z, "stop_times"):
        if r["trip_id"] in calls:
            calls[r["trip_id"]].append(r)
    for trip, sequence in calls.items():
        sequence.sort(key=lambda c: int(c["stop_sequence"]))
        require(sequence and len({int(c["stop_sequence"]) for c in sequence}) == len(sequence), "Invalid order")
        yield trip, sequence


def path_check(group, ids, holiday):
    # Match the entire directed interval, including short turns at Näsum.
    if group == "ronneby":
        forward = ids.index("740032204") < ids.index("740000104")
        direct = ids if forward else ids[::-1]
        i = direct.index("740032204")
        require(i <= 2 and direct[i:i+3] == ["740032204", "740000104", "740024285"] and
                direct[:i] in ([], ["740026045"], ["740010306", "740032205"]),
                "Unexpected Fanjunkarevägen branch")
    elif group == "regional":
        forward = ids.index("740023393") < ids.index("740000141")
        common = "000488 032828 032827 032826 014606 014628 014607 023393 024868 014610 014611 014612 "
        branch = "014614 014627 014616 014617 "
        if holiday:
            branch += "010178 073536 " if forward else "073536 010178 "
        expected = ["740" + s for s in (common + branch + "014604 004345 000141").split()]
        direct = ids if forward else ids[::-1]
        if "740000488" not in direct:
            require(not holiday and direct[0] == "740023393", "Invalid short turn")
            expected = expected[7:]
        else:
            i = direct.index("740000488")
            require(i > 0 and direct[i-1] == "740032777", "Missing Rosenhill")
        require(direct[direct.index(expected[0]):direct.index(expected[-1])+1] == expected, "Wrong stop sequence")
    else:
        raise ValueError("Unreviewed corridor")
    require(all(ids.count(s[2]) <= 1 for s in STOPS[group]), "Repeated stop")


def national(z, group, index):
    agency_id, agency, line, route = ROUTES[group]
    require([a["agency_name"] for a in rows(z, "agency") if a["agency_id"] == agency_id] == [agency],
            "Wrong agency")
    require([r["route_short_name"] for r in rows(z, "routes") if r["agency_id"] == agency_id
             and r["route_id"] == route] == [line], "Wrong line")
    stops = list(rows(z, "stops"))
    for label, name, sid, lat, lon in STOPS[group]:
        matches = [r for r in stops if r["stop_id"] == sid or r["stop_name"] in (name, label)]
        require([(r["stop_id"], r["stop_name"], r["stop_lat"], r["stop_lon"]) for r in matches] ==
                [(sid, name, lat, lon)], "Ambiguous stop")
    selected = {s[2] for s in STOPS[group]}
    options = defaultdict(list)
    trips = list(paths(z, route, DAYS[group][index]))
    require(len(trips) == TRIPS[group][index], "Incomplete route")
    for trip_id, trip in trips:
        path_check(group, [a["stop_id"] for a in trip], index == 1)
        calls = [c for c in trip if c["stop_id"] in selected]
        for c in calls:
            require(c["arrival_time"] == c["departure_time"] and c["departure_time"].endswith(":00") and
                    c.get("timepoint", "1") == "1",
                    "Unverified minute")
        for a, b in zip(calls, calls[1:]):
            require((a["pickup_type"], b["drop_off_type"]) == ("0", "0"), "Unverified access")
            require(a["departure_time"] < b["arrival_time"], "Invalid time order")
            options[a["stop_id"], b["stop_id"], a["departure_time"][:5]].append((b["arrival_time"][:5], trip_id))
    return dict(options)


def printed(grid, group, period):
    mapping = {s[0]: s[2] for s in STOPS[group]}
    calls = {}
    for direction, blocks in grid[period].items():
        names = grid["stops"] if direction == "forward" else grid["stops"][::-1]
        for block in blocks:
            for column in block["columns"]:
                times = column.split()
                for a, b, t, u in zip(names, names[1:], times, times[1:]):
                    if a in mapping and b in mapping and "05:00" <= t < "23:00" and u != "-":
                        k = mapping[a], mapping[b], t
                        require(k not in calls, "Duplicate printed time")
                        calls[k] = u
    return calls


def verify_calls(grid, group):
    evidence = []
    for period, name in enumerate(("old", "later")):
        expected = printed(grid, group, name)
        versions = []
        for stamp in FILES:
            with ZipFile(HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                options = national(z, group, period)
            require(all([arrival for arrival, _ in options.get(k, [])] == [v] for k, v in expected.items()),
                    "Printed call lacks a unique dated archive witness")
            extras = {k for k in options if "05:00" <= k[2] < "23:00"} - set(expected)
            permitted = set()
            if group == "ronneby" and period:
                permitted = {("740000104", "740032204", t) for t in AIRPORT}
            if group == "regional" and not period:
                permitted = {("740023393", "740014612", "07:32"), ("740014612", "740000141", "07:38"),
                             ("740000141", "740014612", "15:00"), ("740014612", "740023393", "15:13"),
                             ("740023393", "740000488", "15:19")}
            require(extras == permitted, "Inspect additional timetable disagreements")
            versions.append(options)
        evidence.append(versions[period])
    return evidence


REGIONS = {
    "ronneby": ("a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341",
                "9011010002100000", ("9021010002014000", "9021010002007000")),
    "regional": ("7741d11c4dc468d674ceaf70354689678d8190b5ec1b0c84a5b0963433104915",
                 "9011012056100000", ("9021012010019000", "9021012072009000", "9021012072025000",
                                      "9021012072002000")),
}


def platforms(group, payload):
    """Optional offline verification against the full regional releases. No network calls."""
    checksum, route, parents = REGIONS[group]
    require(hashlib.sha256(payload).hexdigest() == checksum, "Different regional ZIP")
    with ZipFile(io.BytesIO(payload)) as z:
        stops = {r["stop_id"]: r for r in rows(z, "stops")}
        for parent, (label, name, _, lat, lon) in zip(parents, STOPS[group], strict=True):
            station = stops[parent]
            require(station["stop_name"] in (label, name) and
                    abs(float(station["stop_lat"]) - float(lat)) < .0005 and
                    abs(float(station["stop_lon"]) - float(lon)) < .0005, "Different parent station")
        for period, service_day in enumerate(DAYS[group]):
            counts = Counter()
            airport = set()
            regional = Counter()
            for _, trip in paths(z, route, service_day):
                calls = [r for r in trip if stops[r["stop_id"]]["parent_station"] in parents]
                codes = "".join(stops[c["stop_id"]]["platform_code"] for c in calls)
                points = [parents.index(stops[c["stop_id"]]["parent_station"]) for c in calls]
                counts[codes] += 1
                if group == "ronneby":
                    require(points == {"ADA": [0, 0, 1], "DA": [0, 1], "BA": [1, 0],
                                       "BB": [1, 0], "BC": [1, 0]}.get(codes), "Different platform sequence")
                    require(all(c["timepoint"] == "0" for c in calls), "Changed precision")
                    require(all(c["pickup_type"] == "0" for c in calls[:-1]) and
                            calls[-1]["drop_off_type"] == "0", "Changed permissions")
                    if codes == "ADA":
                        require(calls[0]["departure_time"] == calls[1]["departure_time"], "Split boarding minute")
                        calls, points = calls[1:], points[1:]
                    if codes == "BC":
                        airport.add(calls[0]["departure_time"][:5])
                else:
                    require(points == {"BBBA": [0, 1, 2, 3], "AAAA": [3, 2, 1, 0],
                                       "BBA": [1, 2, 3], "AAA": [3, 2, 1]}.get(codes), "Different platforms")
                    require(all(c["timepoint"] == "1" for c in calls) and
                            all(a["pickup_type"] == "3" and b["drop_off_type"] == "3"
                                for a, b in zip(calls, calls[1:])), "Regional access changed")
                for i, j, a, b in zip(points, points[1:], calls, calls[1:]):
                    regional[(STOPS[group][i][2], STOPS[group][j][2], a["departure_time"][:5],
                              b["arrival_time"][:5])] += 1
            expected_counts = {
                "ronneby": ({"ADA": 25, "BA": 24, "BB": 2},
                            {"ADA": 8, "DA": 8, "BA": 5, "BB": 3, "BC": 8}),
                "regional": ({"BBBA": 26, "AAAA": 26, "BBA": 1, "AAA": 1},
                             {"BBBA": 8, "AAAA": 8}),
            }
            require(dict(counts) == expected_counts[group][period], "Incomplete regional timetable")
            require(airport == (AIRPORT if group == "ronneby" and period else set()), "Unexpected airport branch")
            stamp = list(FILES)[period]
            with ZipFile(HERE / "fixtures" / f"blekinge-{stamp}.zip") as archive:
                local = national(archive, group, period)
            require(regional == Counter((*k, t) for k, entries in local.items() for t, _ in entries),
                    "Regional minutes disagree with national source")


def classify(group, c, answer, evidence):
    start, end = answer["originId"], answer["destinationId"]
    k = start, end, c["before"]
    earlier, later = evidence
    require(len(earlier.get(k, [])) == 1 and earlier[k][0][1] == answer["oldId"], "Wrong original trip")
    raw = answer["decision"]
    require(raw in {"warn", "quiet", "held"}, "Unexpected diagnostic answer")
    if raw == "quiet":
        require(len(later.get(k, [])) == 1 and later[k][0][1] == answer["newId"], "Wrong retained trip")
    if raw == "warn":
        require(k not in later, "Original time still available")
    if (raw == "quiet" and not c["retained"]) or (raw == "warn" and c["retained"]):
        airport = group == "ronneby" and start == "740000104" and c["before"] in AIRPORT
        return "conflict", "airport" if airport else "disagreement"
    if raw not in ("warn", "quiet"):
        return "held", answer["reason"]
    # Optional regional cross-checks revealed estimate-only timing on line 1
    # and access code 3 on 561. Do not treat either as ordinary exact advice.
    return "held", "estimate" if group == "ronneby" else "conditional"


def evaluate():
    key = locked(HERE / "printed.json", KEY)
    first = locked(HERE / "first.json", FIRST)
    result = {"format": "holiday-stop-selection/1", "groups": {}, "cases": {}}
    with TemporaryDirectory() as work:
        requests, _ = batches(key, Path(work))
        cases, evidence, jobs = {}, {}, []
        offset = 0
        for group in DAYS:
            grids = key["groups"][group]
            if group in STOPS:
                inp = requests[group]
                evidence[group] = verify_calls(next(iter(grids.values())), group)
                by_name = {s[0]: s for s in STOPS[group]}
                ids = list(by_name)
                selected, entries = [], []
                for i, (q, item, original) in enumerate(zip(inp["queries"], labels(grids), first[group], strict=True)):
                    if original["reason"] != "unknown_stop":
                        continue
                    a, b = q["from"], q["to"]
                    require(abs(ids.index(a) - ids.index(b)) == 1 and q["agency"] == ROUTES[group][1] and
                            q["route"] == ROUTES[group][2], "Invalid scope")
                    selected.append({**q, "from": by_name[a][1], "to": by_name[b][1]})
                    entries.append((f"X{offset+i+1:03}", item, by_name[a], by_name[b]))
                cases[group] = entries
                jobs.append({**inp, "queries": selected})
            offset += len(first[group])
        for (group, entries), answers in zip(cases.items(), run(jobs), strict=True):
            counts, issues = Counter(), Counter()
            for (uid, c, a, b), answer in zip(entries, answers, strict=True):
                require(answer["originId"] == a[2] and answer["destinationId"] == b[2], "Incorrect selection")
                state, issue = classify(group, c, answer, evidence[group])
                counts[answer["decision"]] += 1
                issues[issue] += 1
                result["cases"][uid] = {
                    "from": a[1], "to": b[1], "originId": a[2], "destinationId": b[2],
                    "raw": answer["decision"], "reason": answer["reason"], "state": state, "issue": issue,
                    "oldId": answer["oldId"], "newId": answer["newId"],
                }
            result["groups"][group] = {"questions": len(entries), "raw": dict(counts), "issues": dict(issues)}
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--ronneby", type=Path)
    cli.add_argument("--regional", type=Path)
    args = cli.parse_args()
    evidence = evaluate()
    if args.check:
        require_identical(evidence, json.loads((HERE / "assisted.json").read_bytes()),
                          "Archive selection diagnostic changed")
        print("Verified 196 archive selections. No new passenger advice.")
    else:
        print(json.dumps(evidence, ensure_ascii=False, indent=2))
    for group in STOPS:
        archive = getattr(args, group)
        if archive:
            platforms(group, archive.read_bytes())
            print(group, "regional platform verification passed")
