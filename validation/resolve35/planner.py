"""Offline review of line 2 public planner responses, separate from the scored study."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re

from . import church, monday

HERE = Path(__file__).parent
SOURCE = "https://www.blekingetrafiken.se/reseinformation/sok-resa/"
PLANNER = "https://www.etiscloud.net/blekingeRP/querypage_adv.aspx"
PIN = "d91ef15cdce6a56fe54f7c5fc588d613c02e969abaf1874394c1c5d9aff02241"
WEEKDAY, HOLIDAY = church.DATES
CONTROL = "2026-12-15"
# Public planner IDs. The keys are search directions, never GTFS trip IDs.
ASARUM = ("10003013 10003055 10003056 10003057 10003058 10003059 10003060 "
          "10003062 10003063 10003064 10003065 10003049 10003050").split()
HANOHUS = ("10004015 10004014 10004013 10004012 10004011 10004026 10004027 "
           "10004028 10004029 10004146 10004030").split()
PATHS = {"asarum": ASARUM, "hanohus": HANOHUS, "mjallby": HANOHUS[::-1]}
NAMES = {"10003013": "Asarum kyrka", "10003050": "Mörrum Stationsvägen",
         "10003064": "Mörrums kyrka", "10004015": "Hanöhus Hällevik",
         "10004030": "Mjällby centrum", "10004028": "Hannetorp Sölvesborg"}
# A second line 2 itinerary appears next to the Hanöhus search. It has a
# change at Listershuvud and cannot count as a direct journey.
TRANSFER = ["10004015 10004016 10004042 10004043 10004044 10004134 10004046 "
            "10004134 10004044 10004043 10004021", "10004021 10004032 10004031 10004029 10004146 10004030"]
VIA = {"asarum": "10003064", "hanohus": "10004028", "mjallby": "10004028"}
DIRECT = {"asarum": "BA", "hanohus": "AA", "mjallby": "BB"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def searches():
    for day in monday.MONDAYS:
        yield "hanohus", day, "21:06"
        yield "hanohus", day, "21:17"
        yield "mjallby", day, "17:42"
    yield "hanohus", CONTROL, "21:06"
    for minute in ("06:47", "08:47", "10:47", "12:47", "14:47", "16:47", "18:49", "20:49"):
        yield "asarum", WEEKDAY, minute
    for minute in ("08:20", "12:20", "16:20", "20:20", "22:50"):
        yield "asarum", HOLIDAY, minute


def key(name, day, at):
    return f"{name}-{day}-{at.replace(':', '')}"


def text(s):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", s)).split())


def minutes(s):
    require(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", s), "Invalid time")
    return int(s[:2])*60 + int(s[3:])


def leg(cells, day, path):
    icon, line, links, platforms, clocks, notices, direction = cells
    require("stadsbuss.gif" in icon and text(line) == "2" and text(notices) in ("", "I tid I tid"),
            "Unexpected line, vehicle or service notice")
    points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", links)
    require(len(points) == len(path) == links.count("queryStation("), "Missing station link")
    names, times = [], []
    for i, (station, stamp, side) in enumerate(points):
        label, code = station.split("|")
        require(code == path[i] and label == NAMES.get(code, label) and side == str(int(i == len(path)-1)),
                "Wrong stop, sequence or endpoint")
        minute = stamp[11:16]
        require(stamp == f"{day} {minute}:00", "Wrong journey date or seconds")
        minutes(minute)
        names.append(label)
        times.append(minute)
    require(text(links) == " ".join(names[:-1]+["->", names[-1]]), "Station label differs from link")
    require(times == sorted(times) and text(clocks) == "Avg: "+" ".join(times[:-1])+" Ank: "+times[-1],
            "Timetable and links disagree")
    return times, "".join(text(platforms).split()), text(direction)


def parse(page, name, day, at):
    """Check all four results, including controls and any next-day spillover."""
    path = PATHS[name]
    fields = re.findall(r'<input [^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)
    expected = {"inpDate": day, "inpTime": at}
    for side, code in (("Fr", path[0]), ("To", path[-1])):
        expected["inpPoint"+side] = NAMES[code]
        expected["selPoint"+side] = f"{NAMES[code]}|{code}|0"
    for field, value in expected.items():
        require([v for k, v in fields if k == field] == [value], "Wrong search field "+field)
    tables = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    headers = re.findall(r'<span [^>]*id="print-journeydate-(\d+)"[^>]*>(.*?)</span>', page, re.S)
    require([n for n, _ in tables] == [n for n, _ in headers] == list("0123"), "Missing or duplicate result")
    options = []
    for (_, body), (_, heading) in zip(tables, headers, strict=True):
        match = re.fullmatch(r"(\d{4}-\d\d-\d\d) Restid: (\d\d:\d\d) Byten: ([01])", text(heading))
        require(match, "Unknown journey header")
        actual, duration, count = match.groups()
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", body, re.S)
        require(len(cells) == 7*(1+int(count)), "Change count and legs disagree")
        if count == "0":
            times, platforms, direction = leg(cells, actual, path)
            require(platforms == DIRECT[name], "Different physical platform")
            if name == "asarum":
                require(direction == "mot: Mörrum", "Wrong direction")
            if name == "hanohus":
                require(direction.endswith("mot: Sölvesborg via Mjällby"), "Wrong direction")
            departure, via, arrival = times[0], times[path.index(VIA[name])], times[-1]
        else:
            require(name == "hanohus", "Unexpected transfer")
            first, a, _ = leg(cells[:7], actual, TRANSFER[0].split())
            second, b, _ = leg(cells[7:], actual, TRANSFER[1].split())
            require(first[-1] < second[0] and a+b == "BBAA", "Invalid change")
            departure, via, arrival, platforms = first[0], None, second[-1], a+b
        require(minutes(arrival)-minutes(departure) == minutes(duration), "Duration differs")
        options.append(dict(date=actual, departure=departure, via=via, arrival=arrival,
                            changes=int(count), platforms=platforms))
    return options


def extract(folder):
    return {key(*q): parse((folder / (key(*q)+".html")).read_bytes().decode("cp1252"), *q)
            for q in searches()}


def validate(queries):
    require(set(queries) == {key(*q) for q in searches()}, "Incomplete schedule queries")
    seen = {}
    for name, day, at in searches():
        options = queries[key(name, day, at)]
        require(len(options) == 4, "Expected four options")
        previous = None
        for row in options:
            actual, start, via, end = [row[k] for k in ("date", "departure", "via", "arrival")]
            require(0 <= (date.fromisoformat(actual)-date.fromisoformat(day)).days <= 1, "Date outside search")
            require(previous is None or previous < (actual, start), "Duplicate or reversed options")
            previous = (actual, start)
            require(type(row["changes"]) is int and row["changes"] in (0, 1), "Invalid changes")
            if row["changes"]:
                require(name == "hanohus" and row["platforms"] == "BBAA" and via is None
                        and (start, end) == ("21:29", "21:57"), "Unexpected transfer")
            else:
                require(row["platforms"] == DIRECT[name] and minutes(start) < minutes(via) < minutes(end),
                        "Invalid direct journey")
            require(seen.setdefault((name, actual, start), row) == row, "Conflicting repeated results")
        require((options[0]["date"], options[0]["departure"]) < (day, at) <=
                (options[1]["date"], options[1]["departure"]), "Results do not bracket query")
    return seen


def item(queries, query, day, departure, arrival, via, state):
    hits = [(i, o) for i, o in enumerate(queries[query]) if o["date"] == day and o["departure"] == departure]
    if state == "direct":
        require(len(hits) == 1, "Missing printed departure")
        index, option = hits[0]
        require((option["arrival"], option["via"], option["changes"]) == (arrival, via, 0),
                "Arrival, intermediate stop or change count differs")
    else:
        require(not hits, "Unexpected departure")
        index = None
    return dict(date=day, state=state, departure=departure, arrival=arrival, query=query, option=index)


def assemble(queries):
    seen = validate(queries)
    cases = {}
    for case, record in monday.evidence()["cases"].items():
        name = "mjallby" if case == "H045" else "hanohus"
        cases[case] = {}
        for side, day in zip(("old", "later"), monday.MONDAYS, strict=True):
            at = {"H031": "21:06", "H032": "21:17", "H045": "17:42"}[case]
            start = record["boards"]
            state = "direct" if case == "H031" else "notReturned"
            if state == "notReturned":
                require((name, day, start) not in seen, "Monday result changed")
            cases[case][side] = item(queries, key(name, day, at), day, start, record["arrives"], "21:14", state)
    require(("hanohus", CONTROL, "21:07") not in seen, "Tuesday control changed")
    for day in monday.MONDAYS:
        require(queries[key("hanohus", day, "21:17")][0] == seen["hanohus", day, "21:07"],
                "Monday repeat search differs")

    published = church.build()
    require(published == json.loads((HERE / "church.json").read_bytes()), "Printed review changed")
    for case, records in published["cases"].items():
        cases[case] = {}
        for side, row in records.items():
            if row is None:
                require(case == "H337" and side == "later", "Unexpected missing target")
                query = key("asarum", HOLIDAY, "22:50")
                following = queries[query][1]
                require(following["date"] == (date.fromisoformat(HOLIDAY)+timedelta(days=1)).isoformat()
                        and following["departure"] == "06:17", "Wrong holiday rollover")
                cases[case][side] = item(queries, query, HOLIDAY, None, None, None, "noPrintedTarget")
                continue
            day, start = row["date"], row["origin"]
            query = next((k for k, options in queries.items() if k.startswith("asarum-"+day)
                          and any(o["date"] == day and o["departure"] == start for o in options)), None)
            require(query, "Missing search for printed journey")
            cases[case][side] = item(queries, query, day, start, row["destination"], row["boundary"], "direct")
    return dict(format="line-2-planner/1", source=SOURCE, planner=PLANNER, observedOn="2026-12-14",
                line="2", paths=PATHS, queries=queries, cases=cases)


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False)+"\n").encode()


def check(folder=None):
    raw = (HERE / "planner.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "Published evidence changed")
    queries = extract(folder) if folder else json.loads(raw)["queries"]
    require(encode(assemble(queries)) == raw, "Planner results or case links differ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--responses", type=Path, help="Re-extract from private result pages offline")
    args = parser.parse_args()
    check(args.responses)
    print("Line 2: 35 cases checked. 32 weekday, 16 holiday and 2 Monday dated direct journeys. No rider advice.")


if __name__ == "__main__":
    main()
