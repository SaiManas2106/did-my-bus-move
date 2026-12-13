"""Trace three printed Monday columns to actual service calendars, offline.

The small public checks only use the committed evidence and extracts.
Pass original ZIP paths to scan every line, operator and service date.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from validation.holdout26.rebuild import ORIGINALS
from validation.integrity import SNAPSHOTS

HERE = Path(__file__).parent
STUDY = HERE.parent / "holdout26"
SEPTEMBER = {
    "20260904": ("ae629019adcca3bb24376e41bfffd4d881ab68882990597ad6d1b4f29e7d6738", "000317"),
    "20260907": ("b34dfbeec27433cb46f96674a55c69e4d8a18f7aa4d9f4136b76ee9a0b27b3ab", "000135"),
}
REGIONAL = "a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341"
PIN = "cf51a20e4ef47b89da8bd8906db09dcd20f07ffd691aba436cad373dfc14d932"
MONDAYS = ["2026-12-07", "2026-12-14"]
HANOHUS, MJALLBY = "740032616", "740000588"
STADIUM, STATION, HANNETORP = "740032639", "740000079", "740032627"
NAMES = {HANOHUS: "Hanöhus", MJALLBY: "Mjällby centrum", STADIUM: "Strandvallen",
         HANNETORP: "Hannetorp", STATION: "Sölvesborg station"}
CASES = {"H031": (HANOHUS, "21:07"), "H032": (HANOHUS, "21:17"), "H045": (MJALLBY, "17:43")}
WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()


def require(value, message):
    if not value:
        raise ValueError(message)


def evidence():
    data = (HERE / "monday.json").read_bytes()
    require(hashlib.sha256(data).hexdigest() == PIN, "September evidence changed")
    return json.loads(data)


def rows(z, name):
    with io.TextIOWrapper(z.open(name + ".txt"), encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def service_days(base, exceptions):
    require(all(base[k] == "0" for k in WEEK), "A recurring weekday is enabled")
    require((base["start_date"], base["end_date"]) == ("20260901", "20270831"),
            "Unexpected calendar interval")
    require(sorted((r["date"], r["exception_type"]) for r in exceptions) ==
            [("20260903", "1"), ("20260907", "1")], "Service dates changed")
    return sorted(date.fromisoformat(r["date"]).isoformat() for r in exceptions)


def boarding(calls, item):
    ordered = sorted(calls, key=lambda row: int(row[4]))
    require([int(r[4]) for r in ordered] == list(range(1, 25)), "Incomplete trip")
    ids = [r[3] for r in ordered]
    require(len(set(ids)) == 24, "Repeated stop")
    reverse = item["originId"] == MJALLBY
    checkpoints = [STADIUM, HANOHUS, HANNETORP, MJALLBY, STATION]
    if reverse:
        checkpoints.reverse()
    require([s for s in ids if s in checkpoints] == checkpoints, "Wrong stop order")
    require((NAMES[ids[0]], NAMES[ids[-1]]) == (item["start"], item["end"]), "Wrong terminus")
    times = [r[2] for r in ordered]
    require(times == sorted(times) and all(r[1] == r[2] for r in ordered), "Broken time sequence")
    a, b = [ids.index(item[k]) for k in ("originId", "destinationId")]
    require(0 < a < b < 23 and ordered[a][5] == ordered[b][6] == "0", "Unavailable segment")
    require([times[0], times[a], times[b], times[-1]] ==
            [item[k] + ":00" for k in ("leaves", "boards", "arrives", "ends")], "Wrong trip times")
    if not reverse:
        expected = {"21:07": "21:14:00", "21:17": "21:24:00"}
        require(times[ids.index(HANNETORP)] == expected[item["boards"]], "Wrong Hannetorp time")


def scan(z, ids, expected):
    # All lines, including other agencies and services on different days.
    # Refuse a missing or untimed departure rather than count it as absent.
    wanted = {k: {t for s, t in CASES.values() if s == v} for k, v in ids.items()}
    hits, calls, counts = Counter(), defaultdict(list), Counter()
    with io.TextIOWrapper(z.open("stop_times.txt"), encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        columns = next(reader)
        require(columns[:5] == ["trip_id", "arrival_time", "departure_time", "stop_id",
                                "stop_sequence"], "Column change")
        if expected:
            require(columns[5:7] == ["pickup_type", "drop_off_type"], "Access column change")
        for r in reader:
            if r[0] in expected:
                calls[r[0]].append(r)
            if r[3] in wanted:
                counts[r[3]] += 1
                require(len(r[2]) == 8, "Missing departure at a reviewed stop")
                if r[2][:5] in wanted[r[3]]:
                    hits[r[0], ids[r[3]], r[2][:5]] += 1
    require(all(counts[k] > 0 for k in ids), "A platform has no calls")
    require(hits == Counter((trip, c["originId"], c["boards"]) for trip, c in expected.items()),
            "Unexpected matching call at a reviewed stop")
    return calls, sum(counts.values())


def inspect(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    national = {**ORIGINALS, **{k: v[0] for k, v in SEPTEMBER.items()}}
    lookup = {**{v: k for k, v in national.items()}, **{v: k for k, v in SNAPSHOTS["holdout26"].items()},
              REGIONAL: "20261209"}
    require(digest in lookup, "Unreviewed source digest")
    stamp = lookup[digest]
    with ZipFile(path) as z:
        info, = rows(z, "feed_info")
        require(info["feed_version"] == date.fromisoformat(stamp).isoformat(), "Wrong edition")
        stops = {r["stop_id"]: r for r in rows(z, "stops")}
        ids = {HANOHUS: HANOHUS, MJALLBY: MJALLBY}
        if digest == REGIONAL:
            ids = {f"90220100040{code}00{platform}": station
                   for code, station in [("15", HANOHUS), ("30", MJALLBY)] for platform in (1, 2)}
            require({k for k, v in stops.items() if v["location_type"] == "0" and
                     v["stop_name"] in ("Hanöhus", "Mjällby centrum")} == set(ids), "Platform change")
        require(all(stops[k]["stop_name"] == NAMES[v] for k, v in ids.items()), "Wrong station name")
        if stamp not in SEPTEMBER:
            return scan(z, ids, {})[1]

        data = evidence()
        expected = {r["tripId"]: r for r in data["cases"].values()}
        require(all(stops[k]["stop_name"] == v for k, v in NAMES.items()), "September stop change")
        service = SEPTEMBER[stamp][1]
        agency, = [r for r in rows(z, "agency") if r["agency_id"] == "258"]
        route, = [r for r in rows(z, "routes") if r["route_id"] == data["routeId"]]
        require(agency["agency_name"] == "Blekingetrafiken" and route["agency_id"] == "258"
                and route["route_short_name"] == "2", "Wrong operator or line")
        trips = [r for r in rows(z, "trips") if r["trip_id"] in expected]
        require(sorted(t["trip_id"] for t in trips) == sorted(expected) and
                all(t["service_id"] == service and t["route_id"] == data["routeId"] for t in trips),
                "Incorrect service assignment")
        base, = [r for r in rows(z, "calendar") if r["service_id"] == service]
        extra = [r for r in rows(z, "calendar_dates") if r["service_id"] == service]
        require(service_days(base, extra) == data["dates"], "Unverified operating days")
        calls, count = scan(z, ids, expected)
        for trip, c in expected.items():
            boarding(calls[trip], c)
        return count


def verify_pdfs(directory):
    """Optional check against the two original operator publications."""
    from pypdf import PdfReader

    raw = (STUDY / "printed.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
            "63327feeed009e8151667d3bfafd11c0c39cd65291db88549934609835e1d0ff", "Printed source changed")
    source = json.loads(raw)["sources"]["04Solvesborg-2"]
    pages = {}
    for kind, field in (("text", "accessibleSha256"), ("grid", "sha256")):
        path = directory / f"04Solvesborg-2-{kind}.pdf"
        require(hashlib.sha256(path.read_bytes()).hexdigest() == source[field], "Operator PDF changed")
        pages[kind] = PdfReader(path).pages
    for name, item in evidence()["cases"].items():
        reverse = name == "H045"
        page, index, col = {"H031": (6, 2, 11), "H032": (7, 2, 12), "H045": (17, 5, 8)}[name]
        t = " ".join(pages["text"][page-1].extract_text().split())
        a, b = item["boards"], item["arrives"]
        if reverse:
            excerpt = (f"Klockan 17:30 från Sölvesborgs resecentrum Avgår från Mjällby centrum klockan {a} . "
                       f"Ankommer till Hanöhus klockan {b}.")
        else:
            via = {"H031": "21:14", "H032": "21:24"}[name]
            excerpt = (f"Klockan {a} från Hanöhus Avgår från Hannetorp Sölvesborg klockan {via} . "
                       f"Avgår från Mjällby centrum klockan {b} . "
                       f"Ankommer till Sölvesborgs resecentrum klockan {item['ends']}.")
        require(t.count(excerpt) == 1, "Accessible trip changed")
        grid = pages["grid"][index-1].extract_text(extraction_mode="layout")
        lines = [" ".join(line.split()) for line in grid.splitlines()]
        require(("M,To" if reverse else "Mån,Tor") in grid, "Weekday heading changed")
        for field, stamp in (("originId", a), ("destinationId", b)):
            prefix = NAMES[item[field]] + " "
            # Page 5 has separate morning and afternoon tables.
            row = [s[len(prefix):].split() for s in lines if s.startswith(prefix)][-1]
            require(row[col] == stamp.replace(":", "."), "Printed column changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--pdf-dir", type=Path)
    args = parser.parse_args()
    evidence()
    if args.pdf_dir:
        verify_pdfs(args.pdf_dir)
        print("Three complete printed journeys verified against both PDF editions.")
    for path in args.files or sorted((STUDY / "fixtures").glob("*.zip")):
        print(path.name, inspect(path), "calls at both stops verified", flush=True)


if __name__ == "__main__":
    main()
