"""Reconcile Karlshamn line 1 with dated public journey plans, without stitching trips."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from validation.independent.__main__ import require_identical
from validation.integrity import verify
from .airport import PLANNER, Planner, SearchForm, plain
from .assisted import paths, require, rows
from .prediction import DAYS, FILES, HERE, KEY, locked

DATES = DAYS["karlshamn"]
RESULT = "0d40c899f0ef27e885701424fac9493d4fb47fd7cfc76d242135658e10b45a81"
REGIONAL = "a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341"
READINGS = "6c2cf42c4c5f6348765244c8184c450ad6c4bb7dfda419d2c9e2f68198704857"
STATIONS = (
    "Storgatan Asarum|10003014", "Ringvägen Karlshamn|10003015", "Häradsvägen Karlshamn|10003016",
    "Södra Tostarp|10003017", "Travbanan Asarum|10003018", "Rå Tostarpsvägen|10003019",
    "Gungvala|10003020", "Danstorp|10003021", "Pustebacken|10003022", "Marieborg Svängsta|10003023",
    "Stora vägen|10003032", "Recordvägen Svängsta|10003036", "Svängsta centrum|10003026",
)
NAMES = ("City Gross", "Karlshamns resecentrum", "Sjukhuset", "Östralycke",
         "Asarum Storgatan", "Stora vägen", "Svängsta centrum")
LABELS = ("start", "station", "hospital", "residential", "origin", "boundary", "destination")
# Complete paths include the return past Asarum after reaching Svängsta centrum.
IN = "032450 032449 040991 032587 032547 032558 040918 000073 032590 032451 032452 010755 " \
     "032453 032539 032540 032541 010818 032542 032543 032593 000583 032455 032456 011313 " \
     "032457 032458 010486 032459 032460 032461 032468"
OUT = "032468 032471 000197 032473 032474 032475 032463"
NATIONAL_IN = tuple("740" + s for s in IN.split())
NATIONAL_OUT = tuple("740" + s for s in OUT.split()) + NATIONAL_IN[-2::-1]
REGIONAL_IN = "3007001 3006001 3195002 3178002 3128001 3141001 3194001 93001002 3181002 3008002 " \
              "3009002 3010002 3011002 3119002 3120002 3121002 3122002 3123002 3124002 3184002 " \
              "3014002 3015002 3016002 3017002 3018002 3019002 3020002 3021002 3022002 3023002 3032001"
REGIONAL_OUT = "3032001 3036001 3026001 3038001 3039001 3040001 3025001 3023001 3022001 3021001 " \
               "3020001 3019001 3018001 3017001 3016001 3015001 3014001 3184001 3124001 3123001 " \
               "3122001 3121001 3120001 3119001 3011001 3010001 3009001 3008001 3181001 93001002 " \
               "3194002 3141002 3128002 3178001 3195001 3006002 3007002"


def minute(value):
    require(re.fullmatch(r"[0-2]\d:[0-5]\d", value), "Invalid clock")
    return int(value[:2]) * 60 + int(value[3:])


def clock(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def itinerary(table, heading):
    """Match one date, transfer count, bus, passenger-facing row and all stop links."""
    cells = re.findall(r"<td\b[^>]*>(.*?)</td>", table, re.S)
    require(len(cells) == 7 and "stadsbuss.gif" in cells[0] and plain(cells[1]) == "1"
            and plain(cells[3]) == "B A" and re.fullmatch(r"(?:\s|<br\s*/?>)*", cells[5]),
            "Changed mode, line, platforms, traffic information or headsign")
    header = re.fullmatch(r"(\d{4}-\d\d-\d\d) Restid: (\d\d:\d\d) Byten: 0", heading)
    require(header, "Transfer required or ambiguous planner date")
    day, duration = header.groups()
    visible = [s.split("|")[0] for s in STATIONS]
    require(plain(cells[2]) == " ".join(visible[:-1] + ["->", visible[-1]]), "Changed visible stop path")
    stamps = plain(cells[4]).split()
    require(len(stamps) == len(STATIONS)+2 and stamps[0] == "Avg:" and stamps[-2] == "Ank:",
            "Missing stops or additional boarding")
    times = stamps[1:-2] + [stamps[-1]]
    # Two neighbouring overnight options outside the study window carry notes.
    prefix = {("2026-12-20", "00:39"): "Ö ", ("2026-12-26", "02:39"): "S "}.get((day, times[0]), "")
    require(plain(cells[6]) == prefix + "mot: Svängsta", "Different headsign or service note")
    points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", cells[2])
    expected = [(s, f"{day} {t}:00", str(int(i == len(STATIONS)-1)))
                for i, (s, t) in enumerate(zip(STATIONS, times, strict=True))]
    require(points == expected and cells[2].count("queryStation(") == len(STATIONS),
            "Planner date, sequence or stop IDs disagree")
    minutes = list(map(minute, times))
    require(minutes == sorted(minutes) and minutes[-1] < 1440 and minutes[-1]-minutes[0] == minute(duration),
            "Inconsistent planner times")
    return day, times


def observe(page, day, at):
    """Read the exact query and bracket its first qualifying option, including missing :49s."""
    fields = SearchForm(page).fields
    for key, value in (("inpDate", day), ("inpTime", at), ("selDirection", "0"),
                       ("selPointFr", STATIONS[0]+"|0"), ("selPointTo", STATIONS[-1]+"|0"),
                       ("TrafficMask", "2"), ("chkWalkToOtherStop", "0")):
        require([v for k, v in fields if k == key] == [value], "Changed planner request " + key)
    tables = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    labels = re.findall(r'<span [^>]*id="print-journeydate-(\d+)"[^>]*>(.*?)</span>', page, re.S)
    require([i for i, _ in tables] == [i for i, _ in labels] == list("0123"), "Incomplete planner window")
    options = [itinerary(t, plain(h)) for (_, t), (_, h) in zip(tables, labels, strict=True)]
    starts = [(date, times[0]) for date, times in options]
    require(starts == sorted(set(starts)) and starts[0] < (day, at) <= starts[1]
            and starts[0][0] == starts[1][0] == day, "Departure not bracketed by dated results")
    return " ".join([day, at, starts[0][1], "0", *options[1][1]])


def searches(minutes, directory=None):
    if directory is None:
        planner = Planner()
        choice = planner.select("Asarum Storgatan", "Svängsta centrum", DATES[0], minutes[0])
        defaults = dict(choice.fields)
        require(defaults.get("selPointFr") == STATIONS[0]+"|0" and defaults.get("selPointTo") == STATIONS[-1]+"|0",
                "Different planner stop selection")
    for day in DATES:
        for at in minutes:
            if directory is None:
                page = planner.search(choice, day, at)
            else:
                file = directory / f"{day}-{at.replace(':', '')}.html"
                page = file.read_bytes().decode("cp1252")
            yield observe(page, day, at)


def pdf_projection(corridor, day):
    """Expand the four frozen calls to the seven calls rechecked on grid pages 8 and 9."""
    period = "old" if day == DATES[0] else "later"
    source, = corridor[period]["reverse"]
    first = 43 if period == "old" else 49
    result = {}
    for i, row in enumerate(source["columns"]):
        hospital, residential, origin, destination = row.split()
        m = minute(origin)
        stamps = [clock(m+offset) for offset in (-21, -11, -7, -2, 0, 10, 14)]
        require([hospital, residential, origin, destination] == stamps[2:5]+stamps[-1:], "Changed grid")
        # In the Sunday section two departures share p.49 with Saturday overnight service.
        page = first + (i if first == 43 else i+2)//4
        require(origin not in result, "Duplicate printed time")
        result[origin] = dict(zip(LABELS, stamps, strict=True), page=page, gridPage=source["page"], date=day)
    return result


def verify_pdfs(directory, source, projections):
    grid, text = [directory / ("03Karlshamn-1-" + k + ".pdf") for k in ("grid", "text")]
    require(hashlib.sha256(grid.read_bytes()).hexdigest() == source["sha256"]
            and hashlib.sha256(text.read_bytes()).hexdigest() == source["accessibleSha256"], "PDF changed")
    import pdfplumber
    from pypdf import PdfReader
    from .read import expand

    # Compare every selected column in the grid, using the boarding at Asarum for the cutoff.
    with pdfplumber.open(grid) as document:
        for i, day in enumerate(DATES):
            lines = document.pages[7+i].extract_text().splitlines()
            require(("Lördag", "Söndag")[i] in lines, "Wrong printed service")
            columns = []
            for name in NAMES:
                values, = [line[len(name):] for line in lines if line.startswith(name+" ")]
                columns.append(expand(values))
            found = [list(c) for c in zip(*columns, strict=True) if "05:00" <= c[4] < "23:00"]
            require(found == [[r[k] for k in LABELS] for r in projections[day].values()], "Grid calls differ")

    # Require one heading and all seven calls within one accessible journey on a single page.
    stamp = r"(\d\d:\d\d)"
    group = re.compile(" ".join([r"Klockan " + stamp + " från " + NAMES[0],
                                *["Avgår från " + s + " klockan " + stamp + r" \." for s in NAMES[1:6]],
                                "Ankommer till " + NAMES[-1] + " klockan " + stamp + r"\."]))
    found = {d: [] for d in DATES}
    day = None
    for page, chunk in enumerate(PdfReader(text).pages[42:], 43):
        for part in re.split(r"(Avgångar Lördag|Avgångar Söndag)", " ".join(chunk.extract_text().split())):
            if part.startswith("Avgångar "):
                day = DATES[int(part == "Avgångar Söndag")]
            elif day:
                found[day].extend((page, *g) for g in group.findall(part) if "05:00" <= g[4] < "23:00")
    for day in DATES:
        require(found[day] == [(r["page"], *(r[k] for k in LABELS)) for r in projections[day].values()],
                "Accessible journey grouping, calls or dates changed")


def service(z, day, regional=False):
    """Check all Karlshamn line 1 paths, including the late branch and returning platforms."""
    route = "9011010003100000" if regional else "100000000031000001-1"
    agency, name = ("100000000000000001", "Blekinge") if regional else ("258", "Blekingetrafiken")
    operator, = [r for r in rows(z, "agency") if r["agency_id"] == agency]
    line, = [r for r in rows(z, "routes") if r["route_id"] == route]
    require(operator["agency_name"] == name and operator["agency_timezone"] == "Europe/Stockholm" and
            [line[k] for k in ("agency_id", "route_short_name", "route_type")] == [agency, "1", "700"],
            "Unexpected operator or route")
    trips = dict(paths(z, route, day))
    metadata = {r["trip_id"]: r for r in rows(z, "trips") if r["trip_id"] in trips}
    require(Counter(map(len, trips.values())) == ({31: 25, 30: 23, 37: 3, 35: 1} if day == DATES[0]
                                                  else {31: 16, 30: 15, 37: 2}), "Unexpected trip counts")
    approach, loop = NATIONAL_IN, NATIONAL_OUT
    if regional:
        approach, loop = (tuple("90220100" + k.zfill(8) for k in group.split())
                          for group in (REGIONAL_IN, REGIONAL_OUT))
    stops = {r["stop_id"]: r for r in rows(z, "stops")}
    for sid, stop, platform, parent in [(approach[20], NAMES[4], "B", "9021010003014000"),
                                        (approach[-1], NAMES[5], "A", "9021010003032000"),
                                        (loop[1], "Recordvägen", "B", "9021010003036000"),
                                        (loop[2], NAMES[6], "A", "9021010003026000"),
                                        (loop[16], NAMES[4], "A", "9021010003014000")]:
        s = stops[sid]
        require(s["stop_name"] == stop, "Different physical stop")
        if regional:
            require(s["parent_station"] == parent and s["platform_code"] == platform and
                    stops[parent]["stop_name"] == stop and stops[parent]["location_type"] == "1"
                    and s["location_type"] == "0", "Different regional platform")
    if "transfers.txt" in z.namelist():
        require(all(r["from_trip_id"] not in trips and r["to_trip_id"] not in trips and
                    r["from_stop_id"] != approach[-1] and r["to_stop_id"] != approach[-1]
                    for r in rows(z, "transfers")), "Explicit transfer requires review")
    for trip, calls in trips.items():
        n = len(calls)
        expected = {31: approach, 35: approach+loop[1:5], 30: loop[:30], 37: loop}[n]
        require(tuple(c["stop_id"] for c in calls) == expected, "Unexpected loop, order or branch")
        info = metadata[trip]
        require(not info.get("block_id"), "Block assignment requires review")
        if regional:
            require(info["direction_id"] == ("0" if n in (31, 35) else "1") and
                    all(c["timepoint"] == "0" and not c.get("pickup_booking_rule_id") and
                        not c.get("drop_off_booking_rule_id") for c in calls), "Changed precision or direction")
        else:
            require(info["trip_headsign"] == stops[expected[-1]]["stop_name"], "National headsign changed")
        last = ""
        for j, c in enumerate(calls):
            stamp = c["departure_time"]
            require(stamp == c["arrival_time"] and stamp >= last and re.fullmatch(r"[0-2]\d:[0-5]\d:[0-5]\d", stamp)
                    and (regional or stamp.endswith(":00")) and int(c["stop_sequence"]) == j+1,
                    "Unexpected time or call order")
            require((c["pickup_type"], c["drop_off_type"]) == (str(int(j == n-1)), str(int(j == 0))),
                    "Changed passenger access")
            last = stamp
    return trips


def reconcile(trips, printed, regional=False):
    """Identify both halves, including repeated Asarum on the return. Never create a GTFS link."""
    arrivals = [(k, t) for k, t in trips.items() if len(t) == 31 and
                "05:00" <= t[20]["departure_time"][:5] < "23:00"]
    require(sorted(t[20]["departure_time"][:5] for _, t in arrivals) == sorted(printed),
            "Boarding missing, duplicated or additional")
    result = {}
    for incoming, approach in arrivals:
        original = approach[20]["departure_time"][:5]
        row = printed[original]
        at = approach[-1]["arrival_time"]
        choices = [(k, t) for k, t in trips.items() if t[0]["stop_id"] == approach[-1]["stop_id"]
                   and t[0]["departure_time"][:5] == at[:5]]
        require(len(choices) == 1, "Missing or ambiguous same-minute onward departure")
        outgoing, loop = choices[0]
        require(outgoing != incoming and loop[0]["departure_time"] == at and
                len(loop) == (37 if row["date"] == DATES[1] and original == "22:19" else 30),
                "Different records, time or terminal")
        observed = [approach[i]["departure_time"] for i in [0, 7, 11, 17, 20, 30]] + [loop[2]["arrival_time"]]
        require(observed == [row[k]+":00" for k in LABELS], "Journey times differ from both timetables")
        returned = clock(minute(original)+27)
        require(loop[16]["departure_time"] == returned+":00", "Different Asarum return")
        if regional:
            require(approach[20]["stop_headsign"] == "Svängsta" and
                    loop[0]["stop_headsign"] == "Centrum via Korpadalen", "Different regional headsigns")
        result[original] = {**row, "incoming": incoming, "outgoing": outgoing, "returnAt": returned}
    return result


def match_planner(readings, timetable):
    """Check all 46 queries, preserving each prior option and every omitted minute."""
    requests = sorted(timetable[DATES[0]])
    answers = {}
    for (day, at), line in zip(((d, m) for d in DATES for m in requests), readings, strict=True):
        query_day, query_at, previous, changes, *times = line.split()
        require((day, at) == (query_day, query_at) and changes == "0", "Wrong query order or transfer count")
        available = sorted(timetable[day])
        prior = max((t for t in available if t < at), default="02:39")
        chosen = min(t for t in available if t >= at)
        require(previous == prior and times and times[0] == chosen, "Different neighbouring departure")
        offsets = (0, 0, 1, 1, 2, 3, 4, 6, 6, 7, 10, 12, 14)
        require(times == [clock(minute(chosen)+n) for n in offsets], "Changed planner call")
        row = timetable[day][chosen]
        require([row[k] for k in ("origin", "boundary", "destination")] == [chosen, times[10], times[12]],
                "Planner, print and archives disagree")
        answers[day, at] = {**row, "previous": previous, "transfers": int(changes)}
    return answers


def cases(records, answers):
    result = {}
    selected = [c for c in records if c["reason"] == "split"]
    require([c["id"] for c in selected] == [f"X{i}" for i in range(259, 282)], "Different split case list")
    for item in selected:
        at = item["before"]
        old, later = [answers[d, at] for d in DATES]
        retained = at == later["origin"]
        require(item["route"] == "1" and item["from"] == NAMES[4] and item["to"] == NAMES[6]
                and item["originId"] == NATIONAL_IN[20] and item["destinationId"] == NATIONAL_OUT[2]
                and item["decision"] == item["outcome"] == "held"
                and item["split"] == dict(side="before", stop=NAMES[5], at=old["boundary"],
                                           incoming=old["incoming"], outgoing=old["outgoing"]),
                "Changed original split evidence")
        require(item["retained"] is retained and item["firstAfter"] == later["origin"]
                and item["pages"] == [old["gridPage"], later["gridPage"]], "Changed timetable label")
        result[item["id"]] = dict(retained=retained, old=old, later=later)
    require({c["old"]["origin"] for c in result.values() if not c["retained"]} ==
            {f"{h:02d}:49" for h in range(9, 16)}, "Unexpected omissions")
    return result


def evaluate(*, regional=None, pdf_dir=None, planner_dir=None, live=False):
    key = locked(HERE / "printed.json", KEY)
    study = locked(HERE / "result.json", RESULT)["groups"]["karlshamn"]
    source = key["sources"]["03Karlshamn-1"]
    grid = key["groups"]["karlshamn"]["1"]
    require(study["dates"] == DATES and study["agency"] == "Blekingetrafiken", "Wrong date or agency")
    projections = {d: pdf_projection(grid, d) for d in DATES}
    if pdf_dir:
        verify_pdfs(pdf_dir, source, projections)

    verify(HERE / "fixtures", FILES)
    files = [(HERE / "fixtures" / f"blekinge-{stamp}.zip", False) for stamp in FILES]
    if regional:
        require(hashlib.sha256(regional.read_bytes()).hexdigest() == REGIONAL, "Different regional ZIP")
        files.append((regional, True))
    timetable = None
    for path, is_regional in files:
        with ZipFile(path) as z:
            current = {day: reconcile(service(z, day, is_regional), projections[day], is_regional) for day in DATES}
        require(timetable is None or timetable == current, "Trip IDs or dated calls differ across releases")
        timetable = current

    data = (HERE / "split_observations.txt").read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(data).hexdigest() == READINGS, "Planner observations changed")
    observations = data.decode("ascii").splitlines()
    if planner_dir or live:
        fresh = list(searches(sorted(timetable[DATES[0]]), planner_dir))
        require(fresh == observations, "Dated journey planner results changed")
    answers = match_planner(observations, timetable)
    return {
        "format": "karlshamn-split/1", "checkedOn": "2026-12-14",
        "source": source["accessible"], "grid": source["url"], "planner": PLANNER,
        "cases": cases(study["cases"], answers),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--regional", type=Path)
    cli.add_argument("--pdf-dir", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--planner-dir", type=Path)
    mode.add_argument("--live", action="store_true", help="Repeat the 46 public dated planner queries")
    args = vars(cli.parse_args())
    check = args.pop("check")
    report = evaluate(**args)
    if check:
        require_identical(report, json.loads((HERE / "split.json").read_bytes()), "Line 1 evidence changed")
        print("Verified 23 Karlshamn case pairs. Zero transfers shown, 16 retained, seven omitted.")
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
