"""Follow-up only. Explain both line 3 directions at the nine unanswered minutes."""
import argparse
import json
import re
from zipfile import ZipFile

from validation.holiday26.airport import PLANNER, Planner, plain
from validation.holiday26.assisted import paths, require, rows
from validation.independent.__main__ import require_identical
from .prediction import FILES, HERE, KEY, SATURDAYS, locked, verify

ROUTE = "100000000003000001-3"
RESULT = "a08659a73f3962cee0e38e59f2b7adf8db86ddccfcaab2bad6baaf855cb4735b"
OLD, NEW = SATURDAYS
S, B, L, K = "740031808", "740031801", "740000663", "740023372"
TO_CITY = ("740031801 740031802 740031803 740031805 740031806 740031807 740031808 "
           "740031809 740031810 740031811 740031812 740031813 740000663 740031799 "
           "740031800 740031865 740072447 740031868 740031863 740031829 740031796 "
           "740001537 740031888 740031887 740037242 740000230 740020510 740023372").split()
TO_B = list(reversed(TO_CITY[:-2] + [K]))  # Kungsplan appears only towards the city.
HOLD = "10:51 11:21 11:51 12:21 12:51 13:21 13:51 14:21 14:51".split()
BRACKETS = "10:49 11:50 12:50 13:50 14:50 15:50".split()

# Normalized ETIS observation pages on 14 December. Three searches per direction/date.
SEARCHES = {
    "out": (OLD, B, ["11:21", "13:21", "14:51"], [HOLD[:4], HOLD[4:8], ["14:21", "14:51", "15:21", "15:51"]]),
    "back": (OLD, L, ["11:21", "13:21", "14:51"], [HOLD[:4], HOLD[4:8], ["14:21", "14:51", "15:22", "15:52"]]),
    "new": (NEW, B, ["10:51", "13:21", "14:51"], [BRACKETS[:4], BRACKETS[2:], BRACKETS[4:] + ["16:50", "17:50"]]),
}
SELECT = "Spandelstorp Lyckeby|10001049"
STATIONS = {
    B: [SELECT, "Spandelstorpskolan Lyckeby|10001048", "Silvervägen|10001047", "Södra Hässlegården|10001046",
        "Hässlegårdens förskola|10001044", "Norra Hässlegården|10001043", "Bastasjö|10001042"],
    L: [SELECT, "Harry Martinsons v Lyckeby|10001050", "Gunnar Torhamns väg Lyckeby|10001051",
        "Afvelsgärdevägen Lyckeby|10001052", "Carlandravägen Lyckeby|10001053", "AWA vägen|10001054",
        "Lyckeby centrum|10001032"],
}
OFFSETS = {B: [0, 1, 2, 3, 4, 5, 6], L: [0, 0, 1, 2, 3, 4, 5]}
ARCHIVE = {B: [0, 0, 1, 2, 3, 4, 6], L: [0, 0, 1, 1, 2, 3, 5]}


def plus(clock, offset):
    hour, minute = divmod(int(clock[:2]) * 60 + int(clock[3:]) + offset, 60)
    return f"{hour:02}:{minute:02}"


def validate_page(page, day, destination, departures):
    matches = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    require(len(matches) == len(departures) == len(set(n for n, _ in matches)), "Journey count changed")
    for (number, table), start in zip(matches, departures, strict=True):
        header = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        times = [plus(start, n) for n in OFFSETS[destination]]
        require(len(header) == 1 and plain(header[0]) ==
                f"{day} Restid: 00:0{OFFSETS[destination][-1]} Byten: 0", "Date, duration or transfer changed")
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", table, re.S)
        require(len(cells) == 7 and "stadsbuss.gif" in cells[0] and plain(cells[1]) == "3"
                and not plain(cells[5]), "Unexpected route or notice")
        stations = STATIONS[destination]
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", cells[2])
        require(points == [(name, f"{day} {t}:00", "1" if i == 6 else "0")
                           for i, (name, t) in enumerate(zip(stations, times, strict=True))], "Changed station link")
        labels = [v.split("|")[0] for v in stations]
        require(plain(cells[2]) == " ".join(labels[:-1]) + " -> " + labels[-1]
                and plain(cells[4]) == "Avg: " + " ".join(times[:-1]) + " Ank: " + times[-1],
                "Different visible stop or time")
        require(plain(cells[3]) == ("B A" if destination == B else "A A")
                and plain(cells[6]) == ("mot: Bastasjö" if destination == B else "mot: Centrum"),
                "Platform or direction changed")


def lookup():
    planner = Planner()
    for day, stop, queries, pages in SEARCHES.values():
        end = STATIONS[stop][-1]
        choice = planner.select("Spandelstorp", end.split("|")[0], day, queries[0])
        defaults = dict(choice.fields)
        require(defaults.get("selPointFr") == SELECT + "|0" and defaults.get("selPointTo") == end + "|0",
                "Changed planner selections")
        for t, expected in zip(queries, pages, strict=True):
            validate_page(planner.search(choice, day, t), day, stop, expected)


def national(source, day):
    # Include all routes with the same number. Other lines sharing a stop are outside this question.
    require([a["agency_name"] for a in rows(source, "agency") if a["agency_id"] == "258"] ==
            ["Blekingetrafiken"], "Unexpected operator")
    rr = [r for r in rows(source, "routes") if r["route_short_name"] == "3"]
    require(len(rr) == len({r["route_id"] for r in rr}) == 5 and
            all(r["agency_id"] == "258" and r["route_type"] == "700" for r in rr), "Unexpected route set")
    names = {r["stop_id"]: r["stop_name"] for r in rows(source, "stops")}
    require([names[x] for x in (S, B, L, K)] ==
            ["Spandelstorp", "Bastasjö", "Lyckeby centrum", "Karlskrona centrum"], "Stop mismatch")
    signs = {r["trip_id"]: r["trip_headsign"] for r in rows(source, "trips")}
    directions = {B: {}, L: {}}
    other = 0
    for route in rr:
        for trip, sequence in paths(source, route["route_id"], day):
            ids = [r["stop_id"] for r in sequence]
            if route["route_id"] != ROUTE:
                require(S not in ids and B not in ids, "Unreviewed branch")
                other += 1
                continue
            target = B if ids == TO_B else L
            require(ids == (TO_B if target == B else TO_CITY) and signs[trip] == names[ids[-1]],
                    "Unexpected path or terminal")
            times = [r["departure_time"][:5] for r in sequence]
            require(times == sorted(times), "Out of order")
            for i, r in enumerate(sequence):
                require(r["arrival_time"] == r["departure_time"] == times[i] + ":00" and
                        r["pickup_type"] == str(int(i == len(ids)-1)) and r["drop_off_type"] == str(int(i == 0)),
                        "Time or stop access changed")
            start = ids.index(S)
            minute = times[start]
            require(minute not in directions[target], "Repeated directed minute")
            directions[target][minute] = {"trip": trip, "terminal": signs[trip], "calls": len(ids),
                                          "from": times[0], "board": minute, "finish": times[-1],
                                          "segment": times[start:start+7]}
    require(other == 8 and [len(directions[k]) for k in (B, L)] == ([33, 32] if day == OLD else [18, 17]),
            "Unexpected service counts")
    return directions


def trace(day, direction, minute, national_row):
    starts = set(t for d, stop, _, pages in SEARCHES.values() if (d, stop) == (day, direction)
                 for page in pages for t in page)
    require(minute in starts and national_row["board"] == minute, "Unverified minute")
    plan = [plus(minute, n) for n in OFFSETS[direction]]
    require(national_row["segment"] == [plus(minute, n) for n in ARCHIVE[direction]]
            and national_row["segment"][-1] == plan[-1], "Different archive segment")
    if direction == L:
        require(national_row["from"] == plus(minute, -6), "Reverse did not start six minutes earlier")
    return {**national_row, "planner": plan, "platforms": "BA" if direction == B else "AA"}


def review(old, later, held, grid):
    require([c["id"] for c in held] == [f"Y{i}" for i in range(209, 218)], "Original holds changed")
    for schedule, name in [(old, "old"), (later, "later")]:
        for code, row, offset in [(B, "reverse", 3), (L, "forward", 1)]:
            columns = [c.split() for section in grid[name][row] for c in section["columns"]]
            expected = [(c[offset], c[offset+1]) for c in columns]
            actual = sorted((t, v["segment"][-1]) for t, v in schedule[code].items() if "05:00" <= t < "23:00")
            require(actual == expected, "Changed timetable endpoint")
    records, used = {}, set()
    for q, minute in zip(held, HOLD, strict=True):
        require((q["route"], q["originId"], q["destinationId"], q["before"], q["decision"], q["reason"]) ==
                ("3", S, B, minute, "held", "partial") and q["retained"] is False, "Unexpected question")
        require(minute in old[B] and minute in old[L] and minute not in later[B] and minute not in later[L],
                "Different directional evidence")
        direct = trace(OLD, B, minute, old[B][minute])
        other = trace(OLD, L, minute, old[L][minute])
        require(direct["trip"] == q["oldId"] and direct["trip"] != other["trip"], "Different original anchors")
        earlier = max(t for t in later[B] if t < minute)
        after = min(t for t in later[B] if t > minute)
        require(after == q["firstAfter"], "Next departure changed")
        used.update((earlier, after))
        records[q["id"]] = {"direct": direct, "opposite": other, "preceding": earlier, "following": after,
                            "firstDecision": "held", "passengerAlert": False}
    require(sorted(used) == BRACKETS, "Different holiday options")
    return {"cases": records, "holiday": {m: trace(NEW, B, m, later[B][m]) for m in BRACKETS}}


def evaluate():
    verify(HERE / "fixtures", FILES)
    grid = locked(HERE / "printed.json", KEY)["groups"]["weekend"]["3"]
    result = locked(HERE / "result.json", RESULT)
    held = [c for c in result["groups"]["weekend"]["cases"] if c["outcome"] == "held"]
    editions = []
    for edition in FILES:
        with ZipFile(HERE / "fixtures" / f"blekinge-{edition}.zip") as z:
            old, later = [national(z, day) for day in SATURDAYS]
            editions.append(review(old, later, held, grid))
    # Three evening trips outside these observations change IDs across editions.
    # Check every path and daytime endpoint above, then compare the 24 selected
    # trips including full IDs in both editions.
    require_identical(editions[0], editions[1], "National editions differ for the reviewed journeys")
    return {"format": "forward-spandel/1", "checked": "2026-12-14", "oldDate": OLD, "date": NEW,
            "source": PLANNER, "nationalSha256": FILES, **editions[0]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--planner", action="store_true", help="Repeat the nine dated searches online")
    cli.add_argument("--check", action="store_true", help="Check offline evidence against the saved review")
    args = cli.parse_args()
    output = evaluate()
    if args.planner:
        lookup()
    if args.check:
        require_identical(output, json.loads((HERE / "spandel.json").read_bytes()), "Review changed")
        print("Verified both directions for nine line 3 holds and six holiday options. No new alerts.")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
