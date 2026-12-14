"""Compare locked pre-score predictions with independently read timetable calls."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import score
from validation.forward.__main__ import PRIOR, pairs, pair
from validation.independent.__main__ import options, require_identical, targets
from .predict import AGENCY, DATES, HERE, REPORT, grids, predict, questions, sha

FIRST = "79e3674de98a4ba373d7fae36dff10d1c00a535a80d326a96f419eec2da5cacb"


def labels(route, grid):
    for item, direction, indices, page, number in questions(route, grid):
        times = options(grid, "later", direction, indices, 0)
        minute = item["before"]
        next_time = next((t for t in times if t >= minute), None)
        target_page = times[next_time][0] if next_time else grid["later"][direction][-1]["page"]
        yield {**item, "retained": minute in times, "threshold": minute, "firstAfter": next_time,
               "pages": [page, target_page], "column": f"{route}-{direction}-{number:03}"}


def check_selection(items):
    previous = set()
    for path in (*PRIOR, "forward/result"):
        previous.update(pairs(json.loads((HERE.parent / (path + ".json")).read_bytes())))
    current = set(map(pair, items))
    unique = {(i["route"], i["from"], i["to"], i["before"]) for i in items}
    if previous & current or len(current) != 6 or len(unique) != len(items) or len(items) != 294:
        raise ValueError("Repeated pair, duplicate boarding or incomplete test")


def evaluate(folder=None):
    key = json.loads((HERE / "reference.json").read_bytes())
    if sha(HERE / "predictions.json") != FIRST:
        raise ValueError("Unrecognised predictions")
    saved = json.loads((HERE / "predictions.json").read_bytes())
    answers, reports = predict(key)
    require_identical(answers, saved, "First predictions changed")
    reverse, _ = predict(key, reverse=True)
    require_identical(answers, reverse, "Predictions changed with row order")
    result = {"format": "unseen/1", "baseline": "4f386b02e4773e9c51f8daa287ddcdc39e4a8714",
              "key": sha(HERE / "reference.json"), "predictions": FIRST, "passengerAlert": False,
              "empty": ["682"], "lines": {}}
    primary, extra = [], []
    pins = json.loads((HERE.parent / "readiness/public.sha256.json").read_bytes())
    for route, grid in grids(key):
        if route == "682":
            continue
        name = REPORT[route]
        cases = []
        destination = extra if route == "630" else primary
        for label, answer in zip(labels(route, grid), answers[route], strict=True):
            ident = f'U{len(primary)+len(extra)+1:03}'
            case = score(label, answer, reports[route], name, ident)
            cases.append(case)
            destination.append(case)
        with TemporaryDirectory() as work:
            target = Path(work) / (name + ".json")
            write_report(reports[route], target)
            digest = sha(target)
            if pins[f"comparisons/{name}.json"] != digest:
                raise ValueError("Comparison bytes have changed")
            if folder and route == "630":
                folder.mkdir(parents=True, exist_ok=True)
                write_report(reports[route], folder / target.name)
        result["lines"][route] = {
            "agency": AGENCY, "dates": DATES[route], "name": name, "sha256": digest,
            "source": key["sources"][grid["document"]], "cases": cases,
            "scores": batch_scores(cases)["all"],
        }
    check_selection(primary + extra)
    result["primary"] = batch_scores(primary)["all"]
    result["targets"] = {**targets(result["primary"], len(primary), len(primary)), "sample": len(primary) >= 150}
    result["supplement"] = batch_scores(extra)["all"]
    return result


def require_safe(result):
    for line in result["lines"].values():
        scores = line["scores"]
        if scores["miss"] or scores["falseWarning"] or scores["disputedWarnings"]:
            raise ValueError("Incorrect advice in new-pair test")
    if result["primary"]["labelled"] != 280 or result["supplement"]["labelled"] != 14:
        raise ValueError("Selection changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    opts = cli.parse_args()
    study = evaluate(opts.reports)
    if opts.check:
        require_identical(study, json.loads((HERE / "result.json").read_bytes()), "First score changed")
        require_safe(study)
        print("Unseen pairs, 280 original questions and 14 separate controls reproduced.")
    else:
        print(json.dumps(study, indent=2, ensure_ascii=False))
