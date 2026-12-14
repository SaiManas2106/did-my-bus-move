"""Audit only direct scheduled service on the two original unsupported date pairs."""
import argparse
import json
from zipfile import ZipFile

from validation.holiday26.assisted import paths, require, rows
from validation.holdout26.__main__ import labels
from validation.independent.__main__ import require_identical
from .prediction import AGENCY, FILES, HERE, KEY, locked, verify

CITIES = {
    "weekend": ("3", "100000000003000001-3", ["2027-01-02", "2027-01-03"]),
    "holiday": ("6", "100000000006000001-6", ["2026-12-19", "2027-01-01"]),
}
STOPS = {
    "Bastasjö": ("740031801", "56.225764", "15.661689"),
    "Spandelstorp": ("740031808", "56.212582", "15.655792"),
    "Lyckeby centrum": ("740000663", "56.198687", "15.654735"),
    "Amiralen": ("740031800", "56.197291", "15.644462"),
    "Gullberna": ("740072447", "56.193286", "15.631818"),
    "Verkö färjeterminalen": ("740022976", "56.164770", "15.630837"),
    "Verkö": ("740031840", "56.173033", "15.644565"),
    "Knösö": ("740031869", "56.189053", "15.664485"),
}


def identities(stops):
    for name, point in STOPS.items():
        official = "Karlskrona Amiralen" if name == "Amiralen" else name
        candidates = [s for s in stops if s["stop_name"] in {name, official} or s["stop_id"] == point[0]]
        require(len(candidates) == 1, f"Ambiguous or missing stop {name}")
        row = candidates[0]
        require((row["stop_id"], row["stop_lat"], row["stop_lon"]) == point
                and row["stop_name"] == official, f"Stop identity changed for {name}")


def printed(tab, period):
    result = {}
    for direction, blocks in tab[period].items():
        order = tab["stops"] if direction == "forward" else tab["stops"][::-1]
        for block in blocks:
            for column in block["columns"]:
                times = column.split()
                require(len(times) == len(order), "Incomplete printed column")
                for i, (start, end) in enumerate(zip(order, order[1:])):
                    if "05:00" <= times[i] < "23:00" and times[i+1] != "-":
                        k = (start, end, times[i])
                        require(k not in result, "Repeated printed boarding")
                        result[k] = times[i+1]
    return result


def direct(calls, start, end):
    # On a bus in the opposite direction the destination can be behind us.
    a = [c for c in calls if c["stop_id"] == STOPS[start][0]]
    b = [c for c in calls if c["stop_id"] == STOPS[end][0]]
    require(len(a) <= 1 and len(b) <= 1, "Repeated endpoint")
    if not a:
        return None
    dep = a[0]["departure_time"]
    if not "05:00:00" <= dep < "23:00:00" or a[0]["pickup_type"] == "1":
        return None
    require(b, "Unresolved partial journey")
    if int(b[0]["stop_sequence"]) < int(a[0]["stop_sequence"]):
        return None
    arrival = b[0]["arrival_time"]
    require(int(b[0]["stop_sequence"]) > int(a[0]["stop_sequence"]) and arrival > dep, "Invalid stop order")
    require(a[0]["pickup_type"] == b[0]["drop_off_type"] == "0", "Restricted boarding or arrival")
    require(dep.endswith(":00") and arrival.endswith(":00"), "Second-level difference")
    return dep[:5], arrival[:5]


def inspect(z, tab, group, day, period):
    line, main, _ = CITIES[group]
    agencies = [r["agency_id"] for r in rows(z, "agency") if r["agency_name"] == AGENCY]
    require(agencies == ["258"], "Unexpected operator")
    routes = [r["route_id"] for r in rows(z, "routes")
              if r["route_short_name"] == line and r["agency_id"] in agencies and r["route_type"] == "700"]
    require(main in routes and len(set(routes)) == len(routes) == (5 if line == "3" else 3), "Line scope changed")
    result = {}
    selected = list(zip(tab["stops"], tab["stops"][1:]))
    for route in routes:
        for trip, calls in paths(z, route, day):
            for start, end in selected + [(b, a) for a, b in selected]:
                observed = direct(calls, start, end)
                if observed:
                    departure, arrival = observed
                    k = (start, end, departure)
                    require(route == main and k not in result, "Unexpected route or duplicate")
                    result[k] = (arrival, trip)
    require({k: v[0] for k, v in result.items()} == printed(tab, period), "Grid and raw journeys differ")
    return result


def audit():
    key = locked(HERE / "printed.json", KEY)
    verify(HERE / "fixtures", FILES)
    result = {"format": "forward-original-dates/1", "keySha256": KEY, "archiveSha256": FILES,
              "automaticDecisions": 0, "groups": {}}
    index = 0
    for group, (line, route, dates) in CITIES.items():
        require(key["dates"][group] == dates, "Original dates changed")
        grids = key["groups"][group]
        readings = {}
        for stamp in FILES:
            with ZipFile(HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                identities(list(rows(z, "stops")))
                readings[stamp] = [inspect(z, grids[line], group, d, p)
                                   for d, p in zip(dates, ("old", "later"), strict=True)]
        cases = []
        for label in labels(grids):
            index += 1
            q = label["from"], label["to"], label["before"]
            records = {}
            for stamp, (old, later) in readings.items():
                require((q in later) == label["retained"], "Minute classification changed")
                records[stamp] = {"oldTrip": old[q][1], "sameMinuteTrip": later[q][1] if q in later else None}
            cases.append({"id": f"Y{index:03}", "from": q[0], "to": q[1], "time": q[2],
                          "sameMinute": label["retained"], "archives": records})
        same = sum(c["sameMinute"] for c in cases)
        result["groups"][group] = {"line": line, "routeId": route, "dates": dates, "retained": same,
                                    "changed": len(cases) - same, "laterSegments": len(later), "cases": cases}
    require(index == 444, "Incomplete original scope")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    measured = audit()
    if args.check:
        require_identical(measured, json.loads((HERE / "original_dates.json").read_bytes()),
                          "Original-date audit changed")
        print("444 original-date schedule checks in each of two archives. No boarding decisions issued.")
    else:
        print(json.dumps(measured, ensure_ascii=False, indent=2))
