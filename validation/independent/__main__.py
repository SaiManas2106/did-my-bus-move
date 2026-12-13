"""Reproduce the four locked boarding comparisons without network access."""
import argparse
import subprocess
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY, seconds
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.integrity import SNAPSHOTS, verify
from validation.north.__main__ import locked

HERE = Path(__file__).parent
FILES = SNAPSHOTS["independent"]
BASELINE = "4e1fb8ff6601a55576c5e487259685e7dab86329"
KEY = "00e7a2e512712facb145e2f064199b2338596bb02c28e3ca85c52e78bc670dbb"

# Archive dates, journey dates, output file stem, printed blocks, selected stop indices.
GROUPS = {
    "independentChange": (["20261203", "20261210"], ["2026-12-11", "2026-12-18"], "independent",
                          "until13", "from14", {"630": (0, 1, 2, 3), "682": (0, 1, 2)}),
    "independentWeekend": (["20261203", "20261210"], ["2026-12-12", "2026-12-26"], "independentweekend",
                           "saturday", "sunday", {"1": (0, 1, 2)}),
    "independentHoliday": (["20261203", "20261210"], ["2026-12-18", "2026-12-25"], "independentholiday",
                           "from14", "sunday", {"500": (0, 1, 2), "630": (1, 3)}),
    "independentControl": (["20261119", "20261203"], ["2026-11-20", "2026-12-04"], "independentcontrol",
                           "friday", "friday", {"9": (0, 1, 2), "320": (0, 1, 2), "635": (0, 1, 2)}),
}


def columns(grid, pattern, direction, indices):
    """Expand one operator block. Retain the column number and original grid page."""
    positions = indices if direction == "forward" else tuple(len(grid["stops"]) - 1 - i for i in reversed(indices))
    number = 0
    for table in grid[pattern][direction]:
        for value in table["columns"]:
            calls = value.split()
            if len(calls) != len(grid["stops"]):
                raise ValueError("Incomplete operator column")
            timed = [seconds(t) for t in calls if t != "-"]
            if len(timed) < 2 or timed[-1] >= 86400 or any(a >= b for a, b in zip(timed, timed[1:])):
                raise ValueError("Invalid printed call order")
            yield number, table["page"], tuple(calls[i] for i in positions)
            number += 1


def options(grid, pattern, direction, indices, segment, step=1):
    """The loop sampling interval limits old questions only."""
    found = {}
    for number, page, calls in columns(grid, pattern, direction, indices):
        start, end = calls[segment:segment + 2]
        if number % step or "-" in (start, end) or not "05:00" <= start < "23:00":
            continue
        if start in found:
            raise ValueError("Duplicate printed boarding for the same pair")
        found[start] = page, number + 1
    return dict(sorted(found.items()))


def questions(key, group):
    """Read only the original printed schedule, including the Ronneby grid on line 1."""
    _, _, _, pattern, _, selection = GROUPS[group]
    for route, indices in selection.items():
        grid = key["grids"][route]
        selected = [grid["stops"][i] for i in indices]
        for direction in grid[pattern]:
            stops = selected if direction == "forward" else selected[::-1]
            for i, (start, end) in enumerate(zip(stops, stops[1:])):
                readings = options(grid, pattern, direction, indices, i, 12 if route == "9" else 1)
                for minute, (page, column) in readings.items():
                    question = {"route": route, "from": start, "to": end, "before": minute}
                    yield question, direction, i, page, column


def frozen_checker(batches):
    runner = HERE / "frozen/validation/boarding/run.mjs"
    return json.loads(subprocess.check_output(
        ["node", "--experimental-strip-types", str(runner)],
        input=json.dumps(batches).encode(), timeout=100))


def predict(key, directory, checker=frozen_checker):
    verify(HERE / "fixtures", FILES)
    batches, reports = [], {}
    for group, (stamps, days, sample, _, _, selection) in GROUPS.items():
        paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
        dates = tuple(date.fromisoformat(d) for d in days)
        queries = [query(q, days) for q, *_ in questions(key, group)]
        # Keep every agency record with the requested public line number,
        # even where several cities share it. No filtering by expected stops.
        report = compare_feeds(*paths, [dates], routes=set(selection), agency=AGENCY)
        if (report["hashes"] != [FILES[s] for s in stamps] or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]):
            raise ValueError("Study source or service dates changed")
        report["source"] = "archive"
        target = directory / (sample + ".json")
        write_report(report, target)
        batches.append({"file": str(target), "policy": "current", "queries": queries})
        reports[group] = report
    return dict(zip(GROUPS, checker(batches), strict=True)), reports


FIRST = "d8e14d7d29dd26deefa0e2329275d1f0a7a83b6897b608944f3fff28d1f40d99"


def labels(key, group):
    """Use every eligible later printed column, independent of the checker."""
    _, _, _, _, later, selection = GROUPS[group]
    for item, direction, i, page, column in questions(key, group):
        route, minute = item["route"], item["before"]
        grid = key["grids"][route]
        times = options(grid, later, direction, selection[route], i)
        first = next((t for t in times if t >= minute), None)
        target_page = times[first][0] if first else grid[later][direction][-1]["page"]
        yield {**item, "threshold": minute, "retained": minute in times, "firstAfter": first,
               "pages": [page, target_page], "column": f"{route}-{direction}-{column:03}"}


def targets(s, unique, replayed):
    return {
        "sample": unique >= 200,
        "coverage": s["labelled"] > 0 and 100 * s["decided"] >= 95 * s["labelled"],
        "accuracy": s["decided"] > 0 and 100 * (s["hit"] + s["correctQuiet"]) >= 99 * s["decided"],
        "falseWarnings": s["falseWarning"] == 0,
        "replay": replayed == s["labelled"] > 0,
    }


def require_identical(actual, expected, message):
    # JSON equality keeps booleans distinct from integer zero/one.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(message)


def evaluate(directory):
    key = locked(HERE / "printed.json", KEY)
    frozen = locked(HERE / "first.json", FIRST)
    answers, reports = predict(key, directory)
    require_identical(answers, frozen, "First-run prediction drift. Keep changes separate from this study.")
    return summarize(key, answers, reports)


def summarize(key, answers, reports):
    notices = {**key["notices"], "weekend": {**key["notices"]["holiday"], "date": "2026-12-26",
                                            "nightBuses": None}}
    study = {"format": "independent/1", "baseline": BASELINE, "fixtures": FILES, "notices": notices,
             "printedSha256": KEY, "firstSha256": FIRST}
    all_cases, dated, unrestricted = [], set(), set()
    for group, (stamps, days, sample, _, _, selection) in GROUPS.items():
        pairs = zip(labels(key, group), answers[group], strict=True)
        cases = [score(c, response, reports[group], sample, f"L{i:03}")
                 for i, (c, response) in enumerate(pairs, len(all_cases) + 1)]
        for c in cases:
            identity = c["route"], c["from"], c["to"], c["before"]
            unrestricted.add(identity)
            dated.add((*identity, *days))
        study[group] = {
            "dates": days, "snapshots": stamps,
            "sources": {r: [key["sources"][r]] * 2 for r in selection},
            "cases": cases, "scores": batch_scores(cases), "journeys": len({c["column"] for c in cases}),
        }
        all_cases.extend(cases)
    if len(dated) != len(all_cases):
        raise ValueError("Duplicate boarding question")
    scores = batch_scores(all_cases)
    replayed = sum(map(len, answers.values()))
    study["summary"] = {
        "unique": len(dated), "uniqueIgnoringDates": len(unrestricted), "replayed": replayed,
        "journeys": sum(study[g]["journeys"] for g in GROUPS),
        "scores": scores, "targets": targets(scores["all"], len(dated), replayed),
    }
    return study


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
        for group, (_, _, sample, *_) in GROUPS.items():
            s = result[group]["scores"]["all"]
            print(group, s["hit"], "changes found,", s["correctQuiet"], "retained,",
                  s["held"] + s["missing"], "unresolved out of", s["labelled"])
            if args.reports:
                name = sample + ".json"
                write_report(json.loads((Path(work) / name).read_bytes()), args.reports / name)
        print("Reproduction passed. Study targets:", result["summary"]["targets"])


if __name__ == "__main__":
    main()
