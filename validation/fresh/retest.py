"""Recheck the 59 frozen questions with the line 173 stop sequence."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __main__ as study

RESULT = "1968f6acb17ea154b5b67885abbe5a56521aebff80ff831a0b1562b98feff826"
ENDPOINTS = {"Bygatan Tving": ("740024914", "Tving Bygatan"), "Fridlevstad": ("740010377", "Fridlevstad")}


def verify_case(first, revised):
    if first["reason"] != "unknown_stop":
        if first != revised:
            raise ValueError(f"Unrelated answer changed for {first['id']}")
        return
    fields = ("id", "sample", "route", "from", "to", "before", "threshold", "retained", "firstAfter", "pages")
    if any(first[field] != revised[field] for field in fields):
        raise ValueError(f"Original question changed for {first['id']}")
    a, b = ENDPOINTS[first["from"]], ENDPOINTS[first["to"]]
    if (first["route"] != "173" or revised["originId"] != a[0] or revised["destinationId"] != b[0]
            or revised["mapping"] != a[1] + " → " + b[1]):
        raise ValueError(f"Unexpected stop identity for {first['id']}")


def evaluate(directory):
    key = study.locked(study.HERE / "printed.json", study.KEY)
    original = study.locked(study.HERE / "result.json", RESULT)
    if study.evaluate(directory) != original:
        raise ValueError("Replayed baseline differs from the frozen study")
    answers, reports = study.predict(key, directory, policy="current")
    result = {"format": "fresh-retest/1", "baseline": study.BASELINE, "fixtures": study.FILES,
              "printedSha256": study.KEY, "firstSha256": study.FIRST, "resultSha256": RESULT}
    for group, (_, _, edition, sample, prefix) in study.GROUPS.items():
        old = original[group]
        cases = []
        rows = zip(study.labels(key, edition), answers[group], old["cases"], strict=True)
        for i, (label, response, first) in enumerate(rows, 1):
            revised = study.score(label, response, reports[group], sample, f"{prefix}{i:02}")
            if detail := study.review(revised, reports[group]):
                revised["review"] = detail
            verify_case(first, revised)
            cases.append(revised)
        result[group] = {**old, "cases": cases, "scores": study.batch_scores(cases)}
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
    if result != json.loads((study.HERE / "retest.json").read_bytes()):
        raise ValueError("Line 173 retest differs from the recorded results")
    for group in study.GROUPS:
        s = result[group]["scores"]["all"]
        print(group, "retest", s["hit"], "changes found,", s["correctQuiet"], "retained,",
              s["held"] + s["missing"], "unresolved out of", s["labelled"])


if __name__ == "__main__":
    main()
