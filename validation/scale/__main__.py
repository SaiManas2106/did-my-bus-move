"""Score immutable first predictions. Never pass an answer key to the checker."""
import argparse
from collections import Counter
import json
from pathlib import Path

from validation.independent.__main__ import require_identical
from .predict import BASELINE, HERE, FILES, LOCKS, compact, grids, minutes, predict, select, sha

FIRST = "99ca03b1cf3cfb863ff2c5e72927836a299911ce9319e0adb76f34daba716113"
DECISIONS = {"quiet", "warn", "missing", "held"}


def classify(retained, decision):
    if decision not in DECISIONS or retained is not None and type(retained) is not bool:
        raise ValueError("Invalid answer")
    if retained is None:
        return "uncertain"
    if decision == "warn":
        return "falseWarning" if retained else "detected"
    if decision == "quiet":
        return "confirmed" if retained else "falseConfirmation"
    return "held"


def totals(cases):
    n = Counter(c["outcome"] for c in cases)
    decided = n["confirmed"] + n["detected"] + n["falseWarning"] + n["falseConfirmation"]
    changed = sum(c["retained"] is False for c in cases)
    retained = sum(c["retained"] is True for c in cases)
    reasons = Counter(c["reason"] for c in cases if c["outcome"] == "held")
    if changed + retained + n["uncertain"] != len(cases) or changed + retained != decided + n["held"]:
        raise ValueError("Incomplete score")
    return {"questions": len(cases), "changed": changed, "retained": retained, "answered": decided,
            "detected": n["detected"], "confirmed": n["confirmed"], "held": n["held"],
            "uncertain": n["uncertain"], "falseWarnings": n["falseWarning"],
            "falseConfirmations": n["falseConfirmation"],
            "unverifiedDecisions": sum(c["outcome"] == "uncertain" and c["decision"] in {"warn", "quiet"}
                                       for c in cases),
            "coverage": round(100 * decided / len(cases), 2) if cases else None,
            "accuracy": round(100 * (n["confirmed"] + n["detected"]) / decided, 2) if decided else None,
            "holds": dict(sorted(reasons.items()))}


def targets(s):
    return {"sample": s["questions"] >= 1000, "coverage": 100 * s["answered"] >= 95 * s["questions"],
            "accuracy": s["answered"] > 0 and 100 * (s["detected"] + s["confirmed"]) >= 99 * s["answered"],
            "zeroFalseWarnings": not s["falseWarnings"], "zeroFalseConfirmations": not s["falseConfirmations"],
            "noUnverifiedDecisions": not s["unverifiedDecisions"]}


def evaluate(groups, answers):
    inputs, removed, empty = select(groups)
    output, all_cases, buckets = [], [], {"urban": [], "regional": [], "holiday": [], "control": []}
    seen = set()
    for g, questions, results in zip(groups, inputs, answers, strict=True):
        cases, lookup = [], {}
        uncertain = set(map(tuple, g.get("uncertain", [])))
        for item, answer in zip(questions, results, strict=True):
            i, j = item["indices"]
            minute = item["before"]
            key = (item["route"], item["from"], item["to"], minute)
            if key in seen:
                raise ValueError("Repeated question")
            seen.add(key)
            if (i, j) not in lookup:
                lookup[i, j] = minutes(g, "later", i, j)
            same = lookup[i, j].get(minute)
            retained = bool(same)
            if (i, j, minute) in uncertain:
                uncertain.remove((i, j, minute))
                retained = None
            decision = answer["decision"]
            cases.append({"id": f"S{len(seen):04}", "from": item["from"], "to": item["to"],
                          "time": minute, "page": item["page"], "direction": item["direction"],
                          "column": item["column"], "samePage": same[0] if same else None,
                          "retained": retained, "decision": decision, "reason": answer["reason"],
                          "outcome": classify(retained, decision)})
        if uncertain:
            raise ValueError("Unmatched uncertain labels")
        output.append({"area": g["area"], "route": g["route"], "dates": g["dates"],
                       "source": g["source"], "scores": totals(cases), "cases": cases})
        all_cases.extend(cases)
        buckets[g["section"]].extend(cases)
        buckets["control" if g["dates"][1] == "2027-01-02" else "holiday"].extend(cases)
    scores = totals(all_cases)
    return {"format": "scale/1", "baseline": BASELINE, "passengerAlerts": False,
            "sources": LOCKS, "archives": FILES, "first": FIRST, "excluded": removed, "empty": empty,
            "pairs": sum(len(g["pairs"]) for g in groups) - len(removed) - len(empty),
            "scores": scores, "targets": targets(scores),
            "subgroups": {name: totals(items) for name, items in buckets.items()}, "groups": output}


def display(result):
    # Store the field names once for the lazy browser chunk. Preserve every
    # row and column, including the ungraded predictions and reference pages.
    fields = list(result["groups"][0]["cases"][0])
    groups = []
    for group in result["groups"]:
        cases = group["cases"]
        if any(list(c) != fields for c in cases):
            raise ValueError("Inconsistent scale display columns")
        groups.append({**group, "cases": [list(c.values()) for c in cases]})
    return {"fields": fields, "data": {**result, "groups": groups}}


def replay(check, folder=None):
    if sha(HERE / "predictions.json") != FIRST:
        raise ValueError("Different first predictions")
    groups = grids()
    answers = json.loads((HERE / "predictions.json").read_bytes())
    if check:
        require_identical(predict(groups, folder=folder), answers, "Different first answers")
        require_identical(predict(groups, reverse=True), answers, "Order-sensitive predictions")
    result = evaluate(groups, answers)
    print(json.dumps(result["scores"], indent=2))
    if check:
        require_identical(result, json.loads((HERE / "result.json").read_bytes()), "First score changed")
        require_identical(display(result), json.loads((HERE / "display.json").read_bytes()), "Browser data changed")
    else:
        with (HERE / "result.json").open("x", encoding="utf-8", newline="\n") as out:
            out.write(compact(result) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    opts = cli.parse_args()
    replay(opts.check, opts.reports)
