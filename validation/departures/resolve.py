"""Reconcile 16 source conflicts without changing prior outcomes or authorizing advice."""
import argparse
from collections import Counter
import json
from pathlib import Path

from validation.holiday26.assisted import require
from validation.holiday26.regional import minutes, PLANNER
from validation.independent.__main__ import require_identical
from .followup import locked
from .predict import HERE, sha, record
from .reference_late import digest
from .resolve_sources import BT, SK, collect, live, regional, SEARCH, ENDPOINTS, OPERATOR, check_operator

PRIOR = "7f330f810f51a4342b6d793b39d2bbc10d31a5428cbfaac2412aa47543374b6f"
WINDOWS = "ef183a84400137f85c5d74b1b294789ad545c0a3ddb62da705d7ffc07cb26795"
REGION = "a5aac5eb4fe8093342b91a85170f6919c1428d2dc1ebff5ef5ed204f81fa9161"
FOUR = ["D1426", "D1429", "D1438", "D1452", "D1456"]
FIVE = ["D1921", "D1829", "D1721", "D1629"]
SKANE = ["D1950", "D1967", "D1984", "D2002"]


def read(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def original():
    require(sha(HERE / "followup.json") == PRIOR, "Prior holds changed")
    old, _ = locked()
    holds = {c["id"] for c in read("followup")["cases"] if c["answer"] == "held"}
    queries = {c["id"]: (g["route"], c["time"]) for g in old["groups"] for c in g["cases"]
               if c["id"] in holds}
    require(len(queries) == len(holds) == 16, "Wrong hold set")
    return queries


def unique(items):
    values = list(items)
    require(len(values) == 1, "Missing or competing evidence")
    return values[0]


def boarding(window, day, at):
    return unique(j for j in window["direct"] if j["day"] == day and j["calls"][0][1] == at)


def straddled(window, at):
    earlier, later = [], []
    for journey in window["direct"]:
        if journey["day"] != window["date"]:
            continue
        clock = journey["calls"][0][1]
        require(clock != at, "New direct journey at the disputed minute")
        (earlier if clock < at else later).append(clock)
    require(earlier and later, "Missing surrounding timetable records")
    return [max(earlier), min(later)]


def reconcile(windows, feeds):
    queries = original()
    cases = {}
    expected = [(i, date, minute) for i, (_, _, _, times) in enumerate(SEARCH) for date, minute in times]
    require([(r["search"], r["date"], r["minute"]) for r in windows] == expected, "Search inventory differs")
    for w in windows:
        previous = None
        for row in w["direct"]:
            calls = row["calls"]
            key = row["day"], calls[0][1]
            require((previous is None or key > previous) and calls[0][2] is False and
                    (calls[0][0], calls[-1][0]) == ENDPOINTS[w["search"]], "Wrong order, estimate or stop")
            previous = key

    def add(key, route, finding, archived, planner, **extra):
        require(key not in cases and queries[key][0] == route, "Duplicate or mismatched question")
        cases[key] = dict(id=key, route=route, answer="held", finding=finding, printed=queries[key][1],
                          archived=archived, planner=planner, **extra)

    for i, key in enumerate(["D0962", "D0966", "D0968"]):
        at = queries[key][1]
        row = boarding(windows[int(i > 0)], "2026-12-17", at)
        calls = row["calls"]
        path = feeds["2"][i]
        old, arrival = path["calls"]
        require(row["bays"] == "B A" and "mot: Snabbuss Jämjö" in row["sign"] and
                row["sign"].startswith("s ") == (i == 1) and not calls[-1][2], "Unexpected express")
        require(old[3:] == ["0", "0", "0"] and arrival[3:] == ["0", "1", "0"] and
                minutes(at) - minutes(old[2]) == minutes(calls[-1][1]) - minutes(arrival[2]) == 1,
                "Unverified minute offset or access")
        surrounding = straddled(windows[2 + int(i > 0)], at)
        add(key, "2", "expressMinute", old[2], at, nextWindow=surrounding, trip=path["trip"])

    for i, key in enumerate(FOUR):
        at = queries[key][1]
        direct = boarding(windows[7+i], "2026-12-18", at)
        beyond = boarding(windows[4+int(i >= 3)], "2026-12-18", at)
        require(direct["sign"] == beyond["sign"] and direct["sign"].startswith("f mot: ") and
                direct["bays"] == beyond["bays"] == "B B" and direct["calls"] == beyond["calls"][:9]
                and direct["calls"][-1][2] is True, "Missing direct continuation or changed estimate")
        boundary = direct["calls"][6][1]
        paths = [r for r in feeds["4"] if r["calls"][0][2] == at]
        short = unique(r for r in paths if len(r["calls"]) == 2)
        onward = [r for r in feeds["172"] if r["calls"][0][2] == boundary]
        next_trip = unique(r for r in onward if len(r["calls"]) == 3)
        terminal, departure = short["calls"][-1], next_trip["calls"][0]
        require(terminal[:2] == departure[:2] and terminal[3:] == ["0", "1", "0"] and
                departure[3:] == ["0", "0", "1"] and next_trip["calls"][-1][2] == beyond["calls"][-1][1],
                "Missing common platform or access")
        clash = len(paths) == len(onward) == 2
        require((clash and at == "16:53" and terminal[2] == "17:03" and boundary == "17:10") or
                (len(paths) == len(onward) == 1 and terminal[2] == boundary), "Unverified branch")
        add(key, "4", "competing172" if clash else "direct172", at, at,
            nextWindow=straddled(windows[12+i], at), transferPoint=boundary, originalEnd=terminal[2],
            plannerArrival=direct["calls"][-1][1], archivedArrival=next_trip["calls"][1][2],
            trips=[short["trip"], next_trip["trip"]])

    for i, key in enumerate(FIVE):
        at = queries[key][1]
        gap, control = windows[17+2*i:19+2*i]
        special = boarding(control, "2026-12-25", at)
        earlier, later = gap["direct"][0], gap["direct"][1]
        require(special["sign"] == "S mot: Nättraby" and earlier["day"] == "2027-01-01"
                and earlier["calls"][0][1] < at and later["day"] == "2027-01-02" and
                len(gap["direct"]) == 4, "Different evening search or holiday footnote")
        add(key, "5", "holidayS", None, None, christmas=at, previous=earlier["calls"][0][1],
            nextMorning=later["calls"][0][1])

    routes = []
    for day, source in zip(["2026-12-16", "2027-01-13"], windows[25:], strict=True):
        trip = unique(feeds["562/" + day])
        row = boarding(source, day, "17:25")
        selected = [s for s in row["calls"] if not s[2]]
        require(row["bays"] == "H A" and row["sign"] == "mot: Olofström via Lönsboda"
                and [s[0] for s in selected] == ["7065130", "12073015", "12073047", "12073039", "10006073"]
                and [s[1] for s in selected] == [s[2] for s in trip["calls"]], "Wrong external branch")
        require(all(s[3:5] == ["1", "3"] and t[3] == "1" and t[5] == "3"
                    for s, t in zip(trip["calls"], trip["calls"][1:])), "Access or precision changed")
        require(OPERATOR["from"] <= day <= OPERATOR["until"] and
                [s[1] for s in selected] == OPERATOR["minutes"][:5] and
                [s[1] for s in trip["calls"]] == OPERATOR["rows"][:5], "Outside timetable disagrees")
        routes.append((trip, selected))
    require(routes[0] == routes[1], "Different regional schedules")
    trip, selected = routes[0]
    for key, call in zip(SKANE, selected[:-1], strict=True):
        require(minutes(call[1]) - minutes(queries[key][1]) == 1, "Missing outside minute offset")
        add(key, "562", "outside562", call[1], call[1], trip=trip["trip"])

    require(cases.keys() == queries.keys(), "Incomplete questions")
    require(digest(windows) == WINDOWS and digest(feeds) == REGION, "Readings changed")
    return dict(format="dispute-review/1", checked="2026-12-15", passengerAlerts=False, reviewed=len(cases),
                held=len(cases), sources=dict(previous=PRIOR, planner=PLANNER, observations=WINDOWS,
                             blekinge=BT, skane=SK, regional=REGION, externalTimetable=OPERATOR), searches=len(windows),
                findings=dict(Counter(r["finding"] for r in cases.values())),
                cases=[cases[key] for key in sorted(cases)])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--online", action="store_true")
    cli.add_argument("--regional", nargs=2, type=Path, metavar=("BLEKINGE_ZIP", "SKANE_ZIP"))
    cli.add_argument("--operator-pdf", type=Path)
    args = cli.parse_args()
    saved = read("resolve_sources")
    windows, feeds = saved["windows"], saved["regional"]
    result = reconcile(windows, feeds)
    if args.check:
        require_identical(result, read("resolve"), "Conflict review changed")
    else:
        record("resolve.json", result)
    if args.operator_pdf:
        check_operator(args.operator_pdf)
    if args.online:
        require_identical(collect(live()), windows, "Planner results changed")
    if args.regional:
        require_identical(regional(*args.regional), feeds, "Regional observations changed")
    print("16 conflicts checked in 27 dated searches. All advice remains withheld.")


if __name__ == "__main__":
    main()
