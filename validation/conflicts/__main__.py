"""Reproduce the separate evidence review without changing the retest or the checker."""
import argparse
from datetime import date
import json
from pathlib import Path

from validation.integrity import verify
from validation.north.__main__ import locked
from . import HERE, INDEPENDENT, ORIGINALS, SAMPLES, directory
from .evidence import (CONTROL, DAYS, FIRST, SECOND, THROUGH, LOCAL, STOPS, KYRKHULT, BISKOPS, PAIRS,
                       calendar, check_regional, departures, load, morning_digest, regional_observations, require)

RETEST = "6b504460ed53b84ee16ff63e3cf655c2e11db4c4af9e531f83adf96b0cab8b3a"
PRINTED = "00e7a2e512712facb145e2f064199b2338596bb02c28e3ca85c52e78bc670dbb"
REGIONAL = "136e3855aefacc3d02c3cc072970e84331e84b8fc46ca84b281c5f53b4f0a6a0"
SCHOOL = {
    "url": ("https://olofstrom.se/download/18.2d42f23319b3549eecc18d52/1769080355126/"
            "L%C3%A4s%C3%A5rstider%20f%C3%B6r%202026_2027.pdf#page=1"),
    "termEnd": "2026-12-18", "termStart": "2027-01-11", "studyDay": CONTROL.isoformat(),
}
EXPECTED = {"L019", "L020", "L026", "L027", "L033", "L034", "L045", "L201"}


def unresolved(retest):
    rows = []
    for group in retest.values():
        if not isinstance(group, dict) or "cases" not in group:
            continue
        for case in group["cases"]:
            if case["decision"] in {"held", "missing"}:
                rows.append((case, group["dates"]))
    require(len(rows) == len(EXPECTED) and {c["id"] for c, _ in rows} == EXPECTED,
            "Open questions differ from the eight frozen cases")
    return rows


def transition(journeys, route, origin):
    # On 682 the Ryd trip returns in January. Limit the first comparison
    # to the term preceding the first observed local start.
    before, after = (FIRST, SECOND) if route == "630" else (THROUGH, LOCAL)
    left, right = journeys[before], journeys[after]
    first = min(right["active"])
    last = max(day for day in left["active"] if day < first)
    return {"last": last, "first": first, "before": left["pattern"]["calls"][origin]["time"],
            "after": right["pattern"]["calls"][origin]["time"]}


def observations(case, dates, source, schedules, journeys):
    route, printed = case["route"], case["before"]
    origin, destination = case["originId"], case["destinationId"]
    require((route, origin, destination) in PAIRS, "Unverified pair")
    require([STOPS[origin][2], STOPS[destination][2]] == [case["from"], case["to"]],
            "Archive IDs do not match the printed pair")
    data = []
    for i, day in enumerate(dates):
        readings = {}
        for stamp, schedule in schedules.items():
            trips = schedule[date.fromisoformat(day)]
            readings[stamp] = departures(trips, route, origin, destination)
        minutes = {tuple(t for t, _ in calls) for calls in readings.values()}
        require(len(minutes) == 1, f"Editions disagree on the direct morning minutes for {case['id']}")
        times = list(minutes.pop())
        listed = printed in times
        require(listed == (case["anchors" if i == 0 else "sameMinute"] == 1), "Retest count mismatch")
        # A Christmas absence on both sources is not a second disagreement.
        in_grid = i == 0 or case["retained"]
        row = {"date": day, "departures": times, "exact": listed, "conflict": in_grid != listed,
               "grid": source["url"] + f"#page={case['pages'][i]}", "inGrid": in_grid}
        # A clock can persist after a trip ID changes between publications.
        row["tripIds"] = {s: [tid for _, tid in entries] for s, entries in readings.items()}
        data.append(row)
    require(any(d["conflict"] for d in data), "No discrepancy to report")
    return {"id": case["id"], "route": route, "from": case["from"], "to": case["to"], "printed": printed,
            "kind": "school" if route == "682" else "holiday" if not case["retained"] else "boundary",
            "grid": data[0]["grid"], "accessible": source["accessible"] + ("#page=8" if route == "630" else "#page=1"),
            "dates": data, "transition": transition(journeys, route, origin)}


def review(regional_path=None):
    retest = locked(INDEPENDENT / "retest.json", RETEST)
    printed = locked(INDEPENDENT / "printed.json", PRINTED)
    require(retest["printedSha256"] == PRINTED, "Printed source drift")
    regional = locked(HERE / "regional.json", REGIONAL)
    if regional_path:
        require(regional_observations(regional_path) == regional, "Regional observations differ")
    require(set(SAMPLES) == set(ORIGINALS), "Wrong edition inventory")
    schedules, editions, control = {}, [], {}
    journeys = None
    for stamp, sha in ORIGINALS.items():
        root = directory(stamp)
        verify(root, {stamp: SAMPLES[stamp]})
        day = date.fromisoformat(stamp)
        schedule = load(root / f"blekinge-{stamp}.zip", day)
        current = calendar(schedule)
        require(morning_digest(schedule) == regional["morningSha256"],
                f"Regional and national morning schedules differ for {stamp}")
        require(journeys is None or current == journeys, "Morning columns or activation dates differ")
        journeys = current
        schedules[stamp] = schedule
        if CONTROL in schedule:
            control[stamp] = [t for t, _ in departures(schedule[CONTROL], "682", KYRKHULT, BISKOPS)]
        url = f"https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/{day:%Y/%m}/sweden-{stamp}.zip"
        editions.append({"date": day.isoformat(), "url": url, "sha256": sha, "sampleSha256": SAMPLES[stamp]})
    check_regional(regional, journeys)
    require(set(control) == {"20261111", "20261125"} and all("07:28" in t and "07:32" not in t
            for t in control.values()), "Reassess the study-day control")
    cases = [observations(c, dates, printed["sources"][c["route"]], schedules, journeys)
             for c, dates in unresolved(retest)]
    return {
        "format": "conflicts/1", "retestSha256": RETEST, "printedSha256": PRINTED,
        "editions": editions, "regional": {k: v for k, v in regional.items() if k != "journeys"},
        "regionalSha256": REGIONAL, "school": {**SCHOOL, "studyDayDepartures": control},
        "changeUrl": retest["notices"]["weekday"]["url"], "holidayUrl": retest["notices"]["holiday"]["url"],
        "window": [min(DAYS).isoformat(), max(DAYS).isoformat()], "morning": ["05:00", "09:59"],
        "journeys": journeys, "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--output", type=Path)
    parser.add_argument("--regional", type=Path, help="Re-extract the original regional ZIP for comparison")
    args = parser.parse_args()
    report = review(args.regional)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if text != (HERE / "result.json").read_text(encoding="utf-8"):
            raise SystemExit("Conflict review differs. Inspect all source changes before updating evidence.")
    else:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print("Eight open questions checked across seven national editions and one regional observation set.")


if __name__ == "__main__":
    main()
