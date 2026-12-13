"""Re-score the same seven lines after inspecting the first results."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from validation.ronneby.replay import run
from . import __main__ as study

RESULT = "1677d32ad9e4802f1094ceed01ace8286cf46ba00f19b57deb6b0a22a99ebc44"
SCOPE = ("id", "sample", "route", "from", "to", "before", "threshold", "retained", "firstAfter",
         "pages", "column")
REASONS = ("unknown_stop", "repeated", "no_nearby")


def verify_case(first, revised):
    name = first["id"]
    study.require_identical([first[k] for k in SCOPE], [revised[k] for k in SCOPE], f"Question changed for {name}")
    # The archive lookup can become possible once the stop IDs are known.
    if first["reason"] != "unknown_stop":
        study.require_identical(first["first"], revised["first"], f"Archive minutes changed for {name}")
    if revised["decision"] == "warn" and revised["retained"] is not False:
        raise ValueError(f"False warning for {name}")
    if revised["decision"] == "quiet" and revised["retained"] is not True:
        raise ValueError(f"Missed change for {name}")
    if first["reason"] not in REASONS:
        study.require_identical(first, revised, f"Unrelated answer changed for {name}")
        return
    if first["reason"] == "unknown_stop" and not all(revised.get(k) for k in ("mapping", "originId", "destinationId")):
        raise ValueError(f"Stop evidence missing for {name}")
    if first["reason"] == "repeated" and not (revised.get("loop") and revised["decision"] == "quiet"):
        raise ValueError(f"Loop evidence missing for {name}")
    if first["reason"] == "no_nearby" or revised["reason"] == "distant":
        if (revised["decision"] != "warn" or not revised.get("distant", {}).get("departures")
                or revised["earlier"] is not None or revised["later"] is not None):
            raise ValueError(f"Invalid holiday evidence for {name}")
    if revised["decision"] not in ("warn", "quiet"):
        if revised["decision"] != "held" or not revised.get("publication", {}).get("missingOn"):
            raise ValueError(f"Unexplained hold for {name}")


def evaluate(directory):
    key = study.locked(study.HERE / "printed.json", study.KEY)
    original = study.locked(study.HERE / "result.json", RESULT)
    study.require_identical(study.evaluate(directory), original, "Frozen first result changed")
    answers, reports = study.predict(key, directory, checker=run)
    result = study.summarize(key, answers, reports)
    result.update(format="independent-retest/1", resultSha256=RESULT)
    gains = {key: 0 for key in REASONS}
    for group in study.GROUPS:
        old, revised = original[group], result[group]
        for first, current in zip(old["cases"], revised["cases"], strict=True):
            verify_case(first, current)
            if first["reason"] in gains and current["decision"] in ("quiet", "warn"):
                gains[first["reason"]] += 1
    summary = result["summary"]
    summary["firstDecided"] = original["summary"]["scores"]["all"]["decided"]
    summary["additionalDecisions"] = gains
    if (not all(summary["targets"].values())
            or summary["scores"]["all"]["decided"] != summary["firstDecided"] + sum(gains.values())):
        raise ValueError("Seven-line retest missed a target or changed an earlier decision")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    with TemporaryDirectory() as work:
        result = evaluate(Path(work))
    if not args.check:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    study.require_identical(result, json.loads((study.HERE / "retest.json").read_bytes()),
                            "Seven-line retest differs from the recorded results")
    scores = result["summary"]["scores"]["all"]
    print("Seven-line retest:", scores["decided"], "of", scores["labelled"], "decided,",
          scores["falseWarning"], "false warnings. Gains:", result["summary"]["additionalDecisions"])


if __name__ == "__main__":
    main()
