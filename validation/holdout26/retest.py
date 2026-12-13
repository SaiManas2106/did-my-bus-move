"""Audit the new-stop-pair retest without modifying the first study."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from validation.ronneby.replay import run
from validation.independent.retest import SCOPE
from . import __main__ as study

ORIGINAL = "014c2737851f745dbc7784395f1af7240c87ecf241df9dbecaa9be4013559b87"
REASONS = ("unknown_stop", "partial", "no_nearby", "unavailable")


def verify_case(first, revised):
    name = first["id"]
    study.require_identical([first[k] for k in SCOPE], [revised[k] for k in SCOPE],
                            f"Question changed for {name}")
    decision = revised["decision"]
    prior = first["reason"]
    if decision == "warn" and revised["retained"] is not False:
        raise ValueError(f"False warning for {name}")
    if decision == "quiet" and revised["retained"] is not True:
        raise ValueError(f"Missed change for {name}")
    if prior not in REASONS:
        study.require_identical(first, revised, f"Previously decided answer changed for {name}")
        return
    if prior == "unknown_stop":
        if not all(revised.get(k) for k in ("mapping", "originId", "destinationId")):
            raise ValueError(f"Missing identity evidence for {name}")
    else:
        study.require_identical(first["first"], revised["first"], f"Archive minutes changed for {name}")
    if prior == "unavailable":
        if not revised.get("monday") or decision != "missing" or revised["oldId"] or revised["anchors"]:
            raise ValueError(f"Unsupported original departure for {name}")
        return
    if prior == "partial":
        if first["anchors"] == 0:
            if not revised.get("throughReview") or decision != "held" or revised.get("through"):
                raise ValueError(f"Unverified continuation for {name}")
            return
        if not revised.get("competingDirection") or decision != "warn":
            raise ValueError(f"Missing direction evidence for {name}")
    if decision not in ("warn", "quiet") or revised["anchors"] != 1 or not revised["oldId"]:
        raise ValueError(f"Missing original trip for {name}")
    if prior == "no_nearby" or revised["reason"] == "distant":
        proof = revised.get("distant") or {}
        if (decision != "warn" or proof.get("service") != "saturdayNoNight" or not proof.get("departures")
                or revised["earlier"] is not None or revised["later"] is not None):
            raise ValueError(f"Invalid holiday evidence for {name}")


def evaluate(directory):
    key = study.locked(study.HERE / "printed.json", study.KEY)
    original = study.locked(study.HERE / "result.json", ORIGINAL)
    # Generate the four comparisons once using the frozen checker, then
    # hand the identical complete files and original questions to production.
    study.require_identical(study.evaluate(directory), original, "Frozen first result changed")
    reports, batches = {}, []
    for group, days in study.GROUPS.items():
        path = directory / (study.name(group).lower() + ".json")
        reports[group] = json.loads(path.read_bytes())
        items = study.questions(key["groups"][group])
        batches.append({"file": str(path), "policy": "current",
                        "queries": [study.query(q, days) for q, *_ in items]})
    answers = dict(zip(map(study.name, study.GROUPS), run(batches), strict=True))
    result = study.summarize(key, answers, reports)
    result.update(format="holdout26-retest/1", resultSha256=ORIGINAL)
    gains = dict.fromkeys(REASONS, 0)
    for group in map(study.name, study.GROUPS):
        for first, revised in zip(original[group]["cases"], result[group]["cases"], strict=True):
            verify_case(first, revised)
            if first["reason"] in gains and revised["decision"] in ("quiet", "warn"):
                gains[first["reason"]] += 1
    summary = result["summary"]
    summary["firstDecided"] = original["summary"]["scores"]["all"]["decided"]
    summary["additionalDecisions"] = gains
    study.check_release(result)
    if summary["scores"]["all"]["decided"] != summary["firstDecided"] + sum(gains.values()):
        raise ValueError("Retest counts disagree")
    return result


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
        study.require_identical(result, json.loads((study.HERE / "retest.json").read_bytes()),
                                "Retest evidence or scores changed")
        if args.reports:
            for group in study.GROUPS:
                filename = study.name(group).lower() + ".json"
                write_report(json.loads((Path(work) / filename).read_bytes()), args.reports / filename)
        summary = result["summary"]
        s = summary["scores"]["all"]
        print("New stop pairs. First run:", summary["firstDecided"], "decisions. Retest:",
              s["decided"], "of", s["labelled"], "decided,", s["falseWarning"], "false warnings.")
        print("Retest gains:", summary["additionalDecisions"], "Targets:", summary["targets"])


if __name__ == "__main__":
    main()
