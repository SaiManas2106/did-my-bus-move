"""Recheck seven direct boarding minutes where a timetable note mentions another line."""
import argparse
import json
from pathlib import Path
import re

from .reference import require

DAY = "2026-12-18"
STOPS = {
    "4": [
        "Uranvägen Torskors|10001101", "Bubbetorp Rödeby|10001300", "Rödeby Ek|10001302",
        "Mörtövägen Rödeby|10001313", "Stationsvägen Rödeby|10001312", "Trastvägen Rödeby|10001311",
        "Rödeby centrum|10001304", "Rödebyskolan|10001306", "Rödebyholm Rödeby|10001307",
    ],
    "5": ["Bergåsa station|10001036", "Motellet Karlskrona|10001022", "Nättraby hörnet|10001403"],
}
# Planner query minute, printed arrival, planner calls, direction sign.
FUR = "f mot: Rödeby Spjutsbygd/Fur"
HASSLO = "g mot: Snabbuss Nättraby Hasslö"
WINDOWS = {
    "4": [
        ("08:12", "08:26", "08:13 08:15 08:18 08:18 08:19 08:20 08:23 08:25 08:25", FUR),
        ("09:12", "09:26", "09:13 09:15 09:18 09:18 09:19 09:20 09:23 09:25 09:25", FUR),
        ("12:12", "12:26", "12:13 12:15 12:18 12:18 12:19 12:20 12:23 12:25 12:25", FUR),
        ("16:52", "17:13", "16:53 16:56 17:01 17:02 17:03 17:04 17:10 17:12 17:12",
         "f mot: Rödeby Spjutsbygd/Flymen"),
        ("18:12", "18:26", "18:13 18:15 18:18 18:18 18:19 18:20 18:23 18:24 18:24", FUR),
    ],
    "5": [
        ("15:45", "15:56", "15:46 15:49 15:56", HASSLO),
        ("17:27", "17:38", "17:28 17:31 17:38", HASSLO),
    ],
}
SEARCHES = {"4": ("Uranvägen", "Rödebyholm"), "5": ("Bergåsa station", "Nättraby hörnet")}


def check_reference(records):
    for line, windows in WINDOWS.items():
        rec, = [g for g in records if g["route"] == line]
        require(rec["dates"][0] == DAY and rec["area"] == "Karlskrona", "Different service")
        start, end = [rec["stops"].index(s) for s in SEARCHES[line]]
        require(sorted((start, end)) in rec["pairs"], "Different selected pair")
        expected = set()
        for block in rec["old"]["reverse"]:
            order = block.get("order", list(reversed(range(len(rec["stops"])))))
            a, b = order.index(start), order.index(end)
            require(a < b, "Reversed evidence")
            for column in block["columns"]:
                times = column.split()
                expected.add((times[a], times[b]))
        for _, printed, sequence, _ in windows:
            times = sequence.split()
            require(len(times) == len(STOPS[line]) and times == sorted(times), "Wrong path")
            require((times[0], printed) in expected, "Missing printed journey")


def details(page):
    from validation.holiday26.regional import plain

    for number, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        if len(cells) != 7 or "stadsbuss.gif" not in cells[0]:
            continue
        header, = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        yield plain(header), points, [plain(c) for c in cells], re.findall(r"<em>(.*?)</em>", cells[4])


def minutes(clock):
    h, m = map(int, clock.split(":"))
    return 60 * h + m


def check_window(line, window, rows):
    _, _, sequence, sign = window
    times = sequence.split()
    stamp = f"{DAY} {times[0]}:00"
    matched = [(h, p, c, e) for h, p, c, e in rows if p and p[0][1] == stamp and c[1] == line]
    require(len(matched) == 1, "Missing or duplicate direct journey")
    header, points, cells, estimates = matched[0]
    duration = minutes(times[-1]) - minutes(times[0])
    require(header == f"{DAY} Restid: 00:{duration:02d} Byten: 0", "Date, duration or changes differ")
    for i, (stop, time) in enumerate(zip(STOPS[line], times, strict=True)):
        require(tuple(points[i]) == (stop, f"{DAY} {time}:00", str(int(i == len(times) - 1))), "Different stop or time")
    names = [s.split("|")[0] for s in STOPS[line]]
    bays = "B B" if line == "4" else "B A"
    require(len(points) == len(times) and cells[2] == " ".join(names[:-1] + ["->", names[-1]]) and
            cells[3] == bays and cells[4] == "Avg: " + " ".join(times[:-1] + ["Ank:", times[-1]]) and
            not cells[5] and cells[6] == sign, "Displayed service changed")
    expected = times[1:6] + [times[7]] if line == "4" else [times[1]]
    require(estimates == expected, "Changed estimates")


def online():
    from validation.holiday26.regional import RegionalPlanner

    planner = RegionalPlanner()
    for line, windows in WINDOWS.items():
        choice = planner.select(*SEARCHES[line], DAY)
        fields = dict(choice.fields)
        require(fields.get("selPointFr") == STOPS[line][0] + "|0" and
                fields.get("selPointTo") == STOPS[line][-1] + "|0" and
                fields.get("trafficmask") == "2", "Different endpoints or mode")
        for window in windows:
            check_window(line, window, details(planner.search(choice, DAY, window[0])))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--online", action="store_true", help="Repeat the public operator searches")
    args = cli.parse_args()
    check_reference(json.loads(Path(__file__).with_name("reference.json").read_bytes()))
    print("All seven dated planner observations point to the selected printed boarding minutes.")
    if args.online:
        online()
        print("Verified the seven direct boarding minutes in the public planner.")
