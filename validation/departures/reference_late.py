"""Dated cross-check of the 22:25 on line 5. This can only flag a conflict."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path

from .reference import require
from .reference_direct import details, minutes

HERE = Path(__file__).parent
KEY = "765f43023e8ed3d66993fe86c92e75b3ecb606a141b52899475fb18c18de1886"
DATES = ("2026-12-17", "2026-12-18", "2026-12-20", "2026-12-25", "2026-12-26",
         "2026-12-27", "2026-12-31", "2027-01-01", "2027-01-03", "2027-01-06")
DISPUTED = ("2026-12-20", "2026-12-26", "2026-12-27", "2027-01-01", "2027-01-03", "2027-01-06")
CENTER = "Karlskrona centrum Parkgatan|10001601"
ENDS = ("NKT Arena Karlskrona Rosenholm|10001933", "Nättraby hörnet|10001403")
TIMED = (0, 5, 14, 19, 22, 25)


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inspect(day, endpoint, rows):
    """Only detailed direct line 5 journeys between the chosen stops are comparable."""
    journeys = []
    observed = None
    tomorrow = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    for header, points, cells, estimates in rows:
        require(points and len(cells) == 7 and cells[1] == "5" and cells[3] == "A A"
                and not cells[5] and "mot: " in cells[6], "Different journey or notice")
        require(points[0][0] == CENTER and points[-1][0] == endpoint, "Different station")
        times = [stamp[11:16] for _, stamp, _ in points]
        labels = [point[0].split("|")[0] for point in points]
        actual = points[0][1][:10]
        duration = minutes(times[-1]) - minutes(times[0])
        require(actual in (day, tomorrow) and times == sorted(times) and duration > 0
                and header == f"{actual} Restid: 00:{duration:02d} Byten: 0", "Unexpected service day or transfer")
        require(cells[2] == " ".join(labels[:-1] + ["->", labels[-1]]) and
                cells[4] == "Avg: " + " ".join(times[:-1] + ["Ank:", times[-1]]), "Displayed calls changed")
        for i, (_, stamp, kind) in enumerate(points):
            require(stamp == f"{actual} {times[i]}:00" and kind == str(int(i == len(times) - 1)), "Changed stop link")
        journeys.append([actual, times[0], times[-1], cells[6], digest([points, estimates])])
        if actual == day and times[0] == "22:25":
            require(observed is None and len(points) == (15 if endpoint == ENDS[0] else 26), "Unexpected branch")
            observed = [[key, times[i], i not in TIMED] for i, (key, _, _) in enumerate(points)]
            require([t for _, t, estimated in observed if estimated] == estimates, "Estimate markers disagree")
    return {"date": day, "destination": endpoint, "journeys": journeys}, observed


def collect(fetch):
    evidence = {"checked": "2026-12-15", "route": "5", "query": "22:24", "windows": []}
    paths = []
    for end in ENDS:
        for day in DATES:
            window, path = inspect(day, end, fetch(day, end))
            evidence["windows"].append(window)
            require(bool(path) == (day not in DISPUTED), "The observed 22:25 pattern changed")
            if path:
                paths.append(path)
    longest = max(paths, key=len)
    require(len(longest) == 26 and all(p == longest[:len(p)] for p in paths), "Different 22:25 stop paths")
    return {**evidence, "path": longest}


def verify(evidence, reference):
    path = evidence["path"]
    require(len(path) == 26 and len(set(k for k, _, _ in path)) == 26, "Missing or duplicate stop")
    sequence = [t for _, t, estimated in path if not estimated]
    require(sequence == "22:25 22:32 22:41 22:48 22:50 22:54".split(), "Different timetable path")
    printed, = [r for r in reference if r["route"] == "5"]
    require(printed["dates"] == ["2026-12-18", "2027-01-01"], "Wrong printed dates")
    for period in ("old", "later"):
        block, = [b for b in printed[period]["reverse"] if b["page"] == 5]
        require(block["order"] == [7, 6, 5, 4, 1, 2, 3, 0]
                and block["columns"].count("- " + " ".join(sequence) + " -") == 1, "Reference changed")
    expected = [(day, end) for end in ENDS for day in DATES]
    require([(r["date"], r["destination"]) for r in evidence["windows"]] == expected, "Missing planner window")
    for w in evidence["windows"]:
        day, journeys = w["date"], w["journeys"]
        starts = [(d, t) for d, t, *_ in journeys]
        require(len(starts) == 4 and starts == sorted(set(starts)), "Incomplete or repeated results")
        if day in DISPUTED:
            tomorrow = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
            require(starts[0] == (day, "21:44") and all(d == tomorrow for d, _ in starts[1:]),
                    "Disputed search window changed")
        else:
            require(starts[1] == (day, "22:25") and journeys[1][2] == ("22:41" if w["destination"] == ENDS[0] else "22:54"),
                    "Control trip missing")
            require(journeys[1][3] == ("S " if day == "2026-12-25" else "") + "mot: Nättraby",
                    "Christmas footnote changed")
    require(digest(evidence) == KEY, "Different planner evidence")


def online():
    from validation.holiday26.regional import RegionalPlanner

    planner = RegionalPlanner()
    choices = {}

    def fetch(day, endpoint):
        if endpoint not in choices:
            to = "NKT Arena Karlskrona" if endpoint == ENDS[0] else "Nättraby hörnet"
            choice = planner.select("Karlskrona centrum", to, "2027-01-01")
            fields = dict(choice.fields)
            require(fields.get("selPointFr") == CENTER + "|0" and fields.get("selPointTo") == endpoint + "|0" and
                    fields.get("trafficmask") == "2", "Wrong stations or mode")
            choices[endpoint] = choice
        return details(planner.search(choices[endpoint], day, "22:24"))

    return collect(fetch)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--online", action="store_true", help="Repeat the 20 public operator searches")
    cli.add_argument("--check", action="store_true", help="Validate the saved reference and print a summary")
    args = cli.parse_args()
    saved = json.loads((HERE / "reference_late.json").read_bytes())
    verify(saved, json.loads((HERE / "reference.json").read_bytes()))
    if args.online:
        require(online() == saved, "Review the updated planner results")
    if args.check:
        print("20 line 5 search windows checked. Six dates disputed. No boarding advice.")
    else:
        print(json.dumps(saved, ensure_ascii=False, indent=2))
