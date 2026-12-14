"""Seven airport-bound calls. Corroborate the dated stop sequence without issuing advice."""
import argparse
import json
from math import cos, hypot, radians
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

from validation.holiday26 import airport as x
from validation.holiday26.assisted import require, paths, rows
from validation.independent.__main__ import require_identical

HERE = Path(__file__).parent
OLD, NEW = x.DATES
TIMETABLE = "b614bf94b9766c3b0f901b24da4f7321c4439dfb058e5df4d498171e5b20eb72"
ACCESS = "https://www.blekingetrafiken.se/reseinformation/tillganglighet/"
NOTICE = "https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/"
CODES = {"X126": "12", "X128": "13", "X130": "14", "X132": "15", "X135": "17", "X137": "19", "X139": "21"}
K, A, C, R = "9022010002007002", "9022010002014001", "9022010002014003", "9022010002288001"
PARENT = "9021010002014000"
# Platform, parent station, latitude and longitude in the regional stops file.
STOPS = {
    K: ("B", "9021010002007000", "56.2461", "15.28697"),
    A: ("A", PARENT, "56.25038", "15.28251"),
    C: ("C", PARENT, "56.25037", "15.28125"),
    R: ("A", "9021010002288000", "56.25431", "15.26792"),
}
AIRPORT = "Ronneby Airport|10002288"
LEGEND = "Tider angivna med kursiv stil är beräknade cirkatider. Dessa varierar ca 1-5 minuter vid hållplats."
# Observed direct bus hours per results page on 14 December. Exclude walks and bus + walk.
PAGES = {
    x.K: {"13:43": ["12", "13", "14", "15"], "15:43": ["14", "15", "17"], "19:43": ["19", "21"]},
    x.F: {"13:43": ["12", "13", "14"], "15:43": ["14", "15", "17"], "19:43": ["17", "19", "21"]},
}


def read_direct(page, origin):
    """Check station links, printed minutes and platform roles within one journey."""
    require(origin in PAGES, "Unexpected origin")
    require(x.plain(page).count(LEGEND) == 1, "Missing or changed approximation legend")
    found = []
    matches = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    require(len(matches) == len(set(n for n, _ in matches)), "Repeated planner journey")
    for number, table in matches:
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", table, re.S)
        if "Gång" in x.plain(table):
            continue
        require(len(cells) == 7 and "stadsbuss.gif" in cells[0] and x.plain(cells[1]) == "1"
                and not x.plain(cells[5]) and x.plain(cells[6]) == "mot: Ronneby Airport",
                "Changed line, branch, walk or service notice")
        header = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        duration = "03" if origin == x.K else "02"
        require(len(header) == 1 and x.plain(header[0]) == f"{NEW} Restid: 00:{duration} Byten: 0",
                "Changed date, duration or transfers")
        time = re.fullmatch(r"Avg: (\d\d):(?:44 \d\d:)?45 Ank: \d\d:47", x.plain(cells[4]))
        require(time is not None, "Unexpected minutes")
        hour = time[1]
        stations = [x.STATIONS[x.K], x.STATIONS[x.F], AIRPORT]
        clocks = [hour + t for t in (":44", ":45", ":47")]
        if origin == x.F:
            stations, clocks = stations[1:], clocks[1:]
        names = [s.split("|")[0] for s in stations]
        links = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", cells[2])
        require(links == [(s, f"{NEW} {t}:00", "1" if s == AIRPORT else "0")
                          for s, t in zip(stations, clocks, strict=True)]
                and x.plain(cells[2]) == " ".join(names[:-1]) + " -> " + names[-1]
                and x.plain(cells[3]) == ("B A" if origin == x.K else "C A")
                and x.plain(cells[4]) == "Avg: " + " ".join(clocks[:-1]) + " Ank: " + clocks[-1]
                and re.findall(r"<em>(.*?)</em>", cells[4], re.S) == [hour + ":45"],
                "Different stop, position, order, time or emphasis")
        found.append(hour)
    require(found and len(found) == len(set(found)), "No unique direct journeys")
    return found


def check_notices(access, notice):
    # Check only the relevant headings and per-bay fields. D and other stops are out of scope.
    bays = {}
    for block in re.findall(r"<block\b[^>]*>(.*?)</block>", access, re.S):
        text = x.plain(block)
        match = re.match(r"Fanjunkarevägen Kallinge \(Läge ([AC])\) ", text)
        if match:
            code = match[1]
            require(code not in bays, "Duplicate bay")
            fields = [x.plain(p).split(": ", 1) for p in re.findall(r"<p>(.*?)</p>", block, re.S)]
            row = dict(fields)
            expected = "Ja" if code == "A" else "Nej"
            require(len(fields) == len(row) and row.get("Läge") == code and
                    all(row.get(k) == expected for k in ("Väderskydd", "Bänk", "Realtid läge")),
                    "Platform facilities changed")
            bays[code] = row
    require(set(bays) == {"A", "C"}, "Missing bay")
    text = x.plain(notice)
    require("Publicerat: 2026-12-09" in text and "26 december - All trafik körs enligt söndagens tidtabell" in text
            and "reseplanerare för aktuella tider över jul och nyår" in text, "Holiday guidance changed")


def check_online():
    def fetch(url):
        with urlopen(url, timeout=30) as reply:
            require(reply.url == url, "Unexpected redirect")
            return reply.read().decode("utf8")

    check_notices(fetch(ACCESS), fetch(NOTICE))
    planner = x.Planner()
    for origin, searches in PAGES.items():
        name = x.STATIONS[origin].split("|")[0].removesuffix(" Kallinge")
        choice = planner.select(name, "Ronneby Airport", NEW)
        defaults = dict(choice.fields)
        require(defaults.get("selPointFr") == x.STATIONS[origin] + "|0" and
                defaults.get("selPointTo") == AIRPORT + "|0", "Different planner selection")
        for minute, expected in searches.items():
            require(read_direct(planner.search(choice, NEW, minute), origin) == expected,
                    f"Planner changed for {origin} at {minute}")


def check_segment(calls, hour, day):
    require(day in x.DATES, "Unexpected date")
    stop_ids = [K, A] if day == OLD else [K, C, R]
    clocks = [hour + t for t in ([":44:00", ":46:00"] if day == OLD else [":44:00", ":45:11", ":47:00"])]
    require([c["stop_id"] for c in calls] == stop_ids, "Changed regional positions")
    for seq, (call, clock) in enumerate(zip(calls, clocks, strict=True), 22):
        require(call["arrival_time"] == call["departure_time"] == clock and call["timepoint"] == "0"
                and call["stop_sequence"] == str(seq), "Regional order, time or precision changed")
        require(call["pickup_type"] == ("1" if call["stop_id"] in (A, R) else "0")
                and call["drop_off_type"] == "0" and call["pickup_booking_rule_id"] == ""
                and call["drop_off_booking_rule_id"] == "", "Regional access changed")


def check_regional(archive, review):
    # x.evaluate authenticates the complete source and checks operator, full days and trip identities.
    with ZipFile(archive) as z:
        catalogue = {s["stop_id"]: s for s in rows(z, "stops")}
        for sid, (code, parent, lat, lon) in STOPS.items():
            s = catalogue[sid]
            require((s["platform_code"], s["parent_station"], s["stop_lat"], s["stop_lon"]) ==
                    (code, parent, lat, lon) and s["location_type"] == "0"
                    and catalogue[parent]["location_type"] == "1" and s["stop_name"] == catalogue[parent]["stop_name"],
                    "Changed regional stop group or coordinates")
        for day, key in [(OLD, "oldTripIds"), (NEW, "laterTripIds")]:
            active = dict(paths(z, x.a.REGIONS["ronneby"][1], day))
            for uid, hour in CODES.items():
                trip = review[uid][key]["20261210"]
                check_segment(active[trip][21:], hour, day)


def reconcile(study, grid, retest):
    disputed = [r for r in retest["cases"] if r["corridor"] == "ronneby" and r["status"] == "disputed"]
    require(retest["passengerAlertsEnabled"] is False and len(disputed) == 7
            and {r["id"] for r in disputed} == set(CODES) == set(study["cases"]), "Changed review scope")
    require(set(PAGES) == {x.K, x.F}, "Both origins required")
    for pages in PAGES.values():
        require({hour for page in pages.values() for hour in page} == set(CODES.values()), "Missing direct leg")
    result = {}
    for hold in disputed:
        uid = hold["id"]
        h = CODES[uid]
        before, after = h + ":46", h + ":45"
        departure = h + ":44"
        r = study["review"][uid]
        require(hold["evidence"] == "airportConflict" and hold["originId"] == r["originId"] == x.K
                and hold["destinationId"] == r["destinationId"] == x.F
                and hold["oldTrip"] == r["oldTripIds"]["20261203"] and hold["match"] == r["laterTripIds"]["20261210"],
                "Changed journey identity")
        require(r["state"] == "held" and r["printedRetained"] is False and r["planner"] is True
                and r["boarding"] == r["laterBoarding"] == departure and r["oldArrival"] == before
                and r["arrival"] == after and r["arrivalMarkedApproximate"] is True and r["direction"] == "Ronneby Airport"
                and r["oldBoardingPlatform"] == r["boardingPlatform"] == "B" and r["oldPlatform"] == "A"
                and r["newPlatform"] == "C" and r["oldRegionalPlatforms"] == "BA" and r["regionalPlatforms"] == "BC",
                "Planner, printed key or position conflict changed")
        for period, page, printed in [("old", 7, before), ("later", 8, "-")]:
            cols = [(block["page"], col.split()[-1]) for block in grid[period]["reverse"]
                    for col in block["columns"] if col.split()[-2] == departure]
            require(cols == [(page, printed)], "Different printed column")
        result[uid] = {"boarding": departure, "boardingPlatform": "B", "oldPlatform": "A", "newPlatform": "C",
                       "oldArrival": before, "arrival": after, "airportArrival": h + ":47",
                       "regionalArrival": after + ":11", "regionalTrip": hold["match"],
                       "printedArrival": "-", "arrivalMarkedApproximate": True,
                       "state": "held", "passengerAlert": False}
    return result


def evaluate(regional=None):
    study = x.evaluate(regional)
    if regional:
        check_regional(regional, study["review"])
    grid = x.locked(x.HERE / "printed.json", x.KEY)["groups"]["ronneby"]["1"]
    retest = x.locked(x.HERE / "timetable.json", TIMETABLE)
    lat, lon = map(float, STOPS[A][2:])
    lat2, lon2 = map(float, STOPS[C][2:])
    metres = round(111195 * hypot(lat - lat2, (lon - lon2) * cos(radians((lat + lat2) / 2))))
    return {"format": "airport-calls/1", "checked": "2026-12-14", "oldDate": OLD, "newDate": NEW,
            "passengerAlertsEnabled": False, "scope": "dated planner evidence only",
            "source": x.PLANNER, "directory": ACCESS, "notice": NOTICE,
            "searches": PAGES, "regionalSha256": study["regionalSha256"],
            "stops": {sid: {"platform": code, "parent": parent, "lat": la, "lon": lo}
                      for sid, (code, parent, la, lo) in STOPS.items()},
            "destinationParent": PARENT, "baySeparationStraightMetres": metres,
            "pickupAtKallinge": 0, "dropOffAtBothBays": 0, "pickupAtA": 1, "pickupAtC": 0,
            "timepoint": 0, "cases": reconcile(study, grid, retest)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--regional", type=Path, help="Local 9 December Blekinge ZIP")
    cli.add_argument("--pdf-dir", type=Path, help="Local 02Ronneby-1 timetable pair")
    cli.add_argument("--online", action="store_true", help="Repeat the six onward searches and check two notices")
    args = cli.parse_args()
    if args.pdf_dir:
        x.verify_pdfs(args.pdf_dir)
    if args.online:
        check_online()
    output = evaluate(args.regional)
    if args.check:
        require_identical(output, json.loads((HERE / "airport.json").read_bytes()), "Airport calls changed")
        print("Verified 7 airport calls. Each has a dated stop and a different arrival bay. Alerts disabled.")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
