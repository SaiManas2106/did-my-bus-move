"""Audit new dated boarding questions and preserve the original date refusals."""
import argparse
import json
from pathlib import Path

from engine.__main__ import write_report
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import score
from validation.holdout26.__main__ import HOLIDAY, labels
from validation.holiday26.__main__ import pair
from validation.independent.__main__ import require_identical, targets
from .prediction import AGENCY, BASELINE, FILES, HERE, KEY, dates, locked, predict

FIRST = "ef8074692f765c48fe8065f324bd23121274a56f62c99381a670be50253271b7"
PRIOR = (
    "accuracy/observed", "boarding/result", "extension/result", "extension/reconciled",
    "ronneby/result", "ronneby/direction", "sunday/result", "west/result", "north/result",
    "north/retest", "fresh/result", "fresh/retest", "independent/result", "independent/retest",
    "holdout26/result", "holdout26/retest", "holiday26/result", "conflicts/result", "discrepancies/result",
)


def pairs(value):
    # Previous studies have differently nested cases, including diagnostic tables.
    if isinstance(value, dict):
        if all(isinstance(value.get(k), str) for k in ("route", "from", "to")):
            yield pair(value)
        for obj in value.values():
            yield from pairs(obj)
    elif isinstance(value, list):
        for obj in value:
            yield from pairs(obj)


def check_new(cases):
    prior = set()
    for path in PRIOR:
        prior.update(pairs(json.loads((HERE.parent / (path + ".json")).read_bytes())))
    current = set(map(pair, cases))
    if len(prior) != 72 or prior & current or {line for line, _ in prior} & {"153", "171"}:
        raise ValueError("Earlier line or stop pair, or incomplete history")
    unique = {(c["route"], c["from"], c["to"], c["before"]) for c in cases}
    if len(current) != 18 or len(unique) != len(cases) or len(cases) != 467:
        raise ValueError("Repeated or incomplete original question set")


def summary(cases, replayed):
    counts = batch_scores(cases)["all"]
    return {"scores": counts, "targets": targets(counts, len(cases), replayed)}


def evaluate(output=None):
    key = locked(HERE / "printed.json", KEY)
    frozen = locked(HERE / "first.json", FIRST)
    answers, reports = predict(key)
    require_identical(answers, frozen, "First predictions changed")
    reverse, _ = predict(key, reverse=True)
    require_identical(reverse, frozen, "Row order changed the answers")
    result = {"format": "forward/1", "baseline": BASELINE, "keySha256": KEY, "firstSha256": FIRST,
              "archiveSha256": FILES, "notice": HOLIDAY, "groups": {}}
    combined, original = [], []
    for group, grids in key["groups"].items():
        items = []
        for label, answer in zip(labels(grids), answers[group], strict=True):
            c = score(label, answer, reports[group], "forward" + group, f"Y{len(combined)+1:03}")
            combined.append(c)
            items.append(c)
            if group == "control":
                original.append(c)
            else:
                # The original engine rejected the date pair before any boarding decision.
                original.append({**label, "decision": "held", "outcome": "held", "first": [None, None]})
        result["groups"][group] = {
            "agency": AGENCY, "dates": dates(key, group),
            "sources": {r: key["sources"][tab["document"]] for r, tab in grids.items()},
            "cases": items, "columns": len({c["column"] for c in items}), **summary(items, len(items)),
        }
    check_new(combined)
    controls = len(result["groups"]["control"]["cases"])
    result["originalScope"] = {"dates": key["dates"], "unsupported": len(original) - controls,
                               **summary(original, controls)}
    result["summary"] = summary(combined, len(combined))
    result["byLine"] = {r: s for r, s in batch_scores(combined).items() if r != "all"}
    result["columns"] = sum(g["columns"] for g in result["groups"].values())
    result["replayed"] = len(combined)
    if output is not None:
        require_identical(result, json.loads((HERE / "result.json").read_bytes()), "New year results changed")
        require_safe(result)
        output.mkdir(exist_ok=True, parents=True)
        for group, report in reports.items():
            write_report(report, output / ("forward" + group + ".json"))
    return result


def require_safe(result):
    sections = [result["originalScope"], result["summary"], *result["groups"].values()]
    for scores in [*(s["scores"] for s in sections), *result["byLine"].values()]:
        if any(scores[k] for k in ("falseWarning", "miss", "disputedWarnings")):
            raise ValueError("Incorrect decision in new year test")
    if result["replayed"] != 467 or result["columns"] != 116 or result["originalScope"]["unsupported"] != 444:
        raise ValueError("Incomplete new year study")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    args = cli.parse_args()
    result = evaluate(args.reports)
    if args.check:
        require_identical(result, json.loads((HERE / "result.json").read_bytes()), "New year results changed")
        require_safe(result)
        for name in ("originalScope", "summary"):
            s = result[name]["scores"]
            print(name, s["decided"], "of", s["labelled"], "decided,", s["falseWarning"], "false warnings.")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
