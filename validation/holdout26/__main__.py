"""Replay the eight new corridors with the released boarding rule."""
import argparse
from datetime import date
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.independent.__main__ import options, require_identical, targets
from validation.integrity import SNAPSHOTS, verify
from validation.north.__main__ import locked

HERE = Path(__file__).parent
FILES = SNAPSHOTS["holdout26"]
STAMPS = ["20261125", "20261209"]
BASELINE = "8f15278669187a456d537008a85fcf93e88685cc"
KEY = "63327feeed009e8151667d3bfafd11c0c39cd65291db88549934609835e1d0ff"
SECOND = "8cddb69c89c1e673df38dd5b7c8e41edfacfab73aea8ee565dfd05c30aee8da7"
GROUPS = {
    "weekday": ["2026-12-07", "2026-12-14"],
    "eve": ["2026-12-17", "2026-12-24"],
    "january": ["2026-12-16", "2027-01-06"],
    "control": ["2026-12-02", "2026-12-09"],
}


def name(group):
    return "holdout" + group.capitalize()


def questions(grids):
    """No later calls, later dates or predicted outcomes are needed to select the questions."""
    for route, grid in grids.items():
        indices = tuple(range(len(grid["stops"])))
        for direction in grid["old"]:
            stops = grid["stops"] if direction == "forward" else grid["stops"][::-1]
            for i, (start, end) in enumerate(zip(stops, stops[1:])):
                times = options(grid, "old", direction, indices, i)
                for minute, (page, column) in times.items():
                    yield {"route": route, "from": start, "to": end, "before": minute}, direction, i, page, column


def frozen_checker(batches):
    runner = HERE / "frozen/validation/boarding/run.mjs"
    return json.loads(subprocess.check_output(
        ["node", "--experimental-strip-types", str(runner)],
        input=json.dumps(batches).encode(), timeout=100))


def predict(key, directory, checker=frozen_checker):
    verify(HERE / "fixtures", FILES)
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in STAMPS]
    batches, reports = [], {}
    for group, days in GROUPS.items():
        grids = key["groups"][group]
        queries = [query(q, days) for q, *_ in questions(grids)]
        # Keep every matching public line number, including the other towns.
        dates = tuple(date.fromisoformat(d) for d in days)
        report = compare_feeds(*paths, [dates], routes=set(grids), agency=AGENCY)
        if (report["hashes"] != [FILES[s] for s in STAMPS] or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in STAMPS]):
            raise ValueError("Study source or service dates changed")
        report["source"] = "archive"
        target = directory / (name(group).lower() + ".json")
        write_report(report, target)
        batches.append({"file": str(target), "policy": "current", "queries": queries})
        reports[group] = report
    return dict(zip(map(name, GROUPS), checker(batches), strict=True)), reports


FIRST = "ecd383b390ca7a86eb35a55db7733e2df33ec214644af1309f3159797e6ca199"
HOLIDAY = "https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/"
NOTICES = {
    "weekday": {"url": "https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/",
                "published": "2026-11-19", "date": "2026-12-14"},
    "eve": {"url": HOLIDAY, "updated": "2026-12-09", "date": "2026-12-24", "pattern": "saturday",
            "nightBuses": False, "window": ["05:00", "22:59"]},
    "january": {"url": HOLIDAY, "updated": "2026-12-09", "date": "2027-01-06", "pattern": "sunday",
                "nightBuses": None, "window": ["05:00", "22:59"]},
}


def labels(grids):
    for item, direction, i, page, column in questions(grids):
        route, minute = item["route"], item["before"]
        grid = grids[route]
        times = options(grid, "later", direction, tuple(range(len(grid["stops"]))), i)
        first = next((t for t in times if t >= minute), None)
        target_page = times[first][0] if first else grid["later"][direction][-1]["page"]
        yield {**item, "threshold": minute, "retained": minute in times, "firstAfter": first,
               "pages": [page, target_page], "column": f"{route}-{direction}-{column:03}"}


def confirm_readings(key):
    rows = sorted([group, c["route"], c["from"], c["to"], c["before"], c["retained"], c["firstAfter"]]
                  for group in GROUPS for c in labels(key["groups"][group]))
    if hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest() != SECOND:
        raise ValueError("The two timetable readings disagree")


def evaluate(directory):
    key = locked(HERE / "printed.json", KEY)
    confirm_readings(key)
    frozen = locked(HERE / "first.json", FIRST)
    answers, reports = predict(key, directory)
    require_identical(answers, frozen, "First-run prediction drift. Keep changes separate from this study.")
    return summarize(key, answers, reports)


def summarize(key, answers, reports):
    study = {"format": "holdout26/1", "baseline": BASELINE, "fixtures": FILES, "notices": NOTICES,
             "printedSha256": KEY, "secondSha256": SECOND, "firstSha256": FIRST}
    all_cases, dated, unrestricted = [], set(), set()
    for group, days in GROUPS.items():
        grids = key["groups"][group]
        pairs = zip(labels(grids), answers[name(group)], strict=True)
        cases = [score(c, response, reports[group], name(group).lower(), f"H{i:03}")
                 for i, (c, response) in enumerate(pairs, len(all_cases) + 1)]
        for c in cases:
            identity = c["route"], c["from"], c["to"], c["before"]
            unrestricted.add(identity)
            dated.add((*identity, *days))
        study[name(group)] = {
            "dates": days, "snapshots": STAMPS,
            "sources": {r: [key["sources"][grid["document"]]] * 2 for r, grid in grids.items()},
            "cases": cases, "scores": batch_scores(cases), "journeys": len({c["column"] for c in cases}),
        }
        all_cases.extend(cases)
    if len(dated) != len(all_cases) or len(unrestricted) != len(dated):
        raise ValueError("Duplicate boarding question")
    scores = batch_scores(all_cases)
    replayed = sum(map(len, answers.values()))
    study["summary"] = {
        "unique": len(dated), "uniqueIgnoringDates": len(unrestricted), "replayed": replayed,
        "journeys": sum(study[name(g)]["journeys"] for g in GROUPS),
        "scores": scores, "targets": targets(scores["all"], len(dated), replayed),
    }
    return study


def check_release(result):
    counts = result["summary"]["scores"]["all"]
    if counts["falseWarning"] or not 0 < counts["retained"] < counts["labelled"]:
        raise ValueError("Need both classes and zero false warnings")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory() as work:
        result = evaluate(Path(work))
        if not args.check:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return
        require_identical(result, json.loads((HERE / "result.json").read_bytes()),
                          "Frozen boarding study results changed")
        check_release(result)
        for group in GROUPS:
            s = result[name(group)]["scores"]["all"]
            print(group, s["hit"], "changes found,", s["correctQuiet"], "retained,",
                  s["held"] + s["missing"], "unresolved out of", s["labelled"])
            if args.reports:
                filename = name(group).lower() + ".json"
                write_report(json.loads((Path(work) / filename).read_bytes()), args.reports / filename)
        print("Reproduction passed. Study targets:", result["summary"]["targets"])


if __name__ == "__main__":
    main()
