"""Compare already-committed predictions to the later timetable only after prediction."""
import argparse
import json

from validation.independent.__main__ import require_identical
from validation.scale.__main__ import classify, totals, targets
from .predict import HERE, PINS, FILES, grids, minutes, select, predict, sha, record

FROZEN = "8259d48e7873c1cd1100f8978f997bdb02b2daecd69f8f9f5d4b098929ab9880"
METHODS = {"answer": "reason", "trial": "why"}
DECISIONS = {"same": "quiet", "changed": "warn", "held": "held"}


def stats(items):
    scores = {}
    for key, reason in METHODS.items():
        decisions = []
        for c in items:
            decision = DECISIONS[c[key]]
            outcome = classify(c["retained"], decision)
            decisions.append({"decision": decision, "outcome": outcome, "reason": c[reason],
                              "retained": c["retained"]})
        scores[key] = totals(decisions)
    return scores


def score(groups, answers):
    inputs, removed, empty = select(groups)
    output, cases, buckets = [], [], {"control": [], "holiday": []}
    for group, questions, results in zip(groups, inputs, answers, strict=True):
        current, lookup = [], {}
        ambiguous = set(map(tuple, group.get("uncertain", [])))
        for item, result in zip(questions["questions"], results, strict=True):
            if item["id"] != result["id"]:
                raise ValueError("Prediction order changed")
            if result["translated"] is None:
                if result["trial"] != result["answer"] or result["reason"] != result["why"]:
                    raise ValueError("Trial changed a question without a translation")
            elif result["reason"] != "unknown_stop" or result["answer"] != "held":
                raise ValueError("Trial bypassed an existing decision")
            a, b = item["indices"]
            if (a, b) not in lookup:
                lookup[a, b] = minutes(group, "later", a, b)
            same = lookup[a, b].get(item["time"])
            key = a, b, item["time"]
            retained = None if key in ambiguous else bool(same)
            ambiguous.discard(key)
            current.append({**item, **result, "samePage": same[0] if same else None, "retained": retained})
        if ambiguous:
            raise ValueError("Unmatched ambiguity in reference")
        bucket = "control" if group["dates"][1] == "2027-01-13" else "holiday"
        output.append({"route": group["route"], "dates": group["dates"], "source": group["source"],
                       "area": group["area"], "scores": stats(current), "cases": current})
        cases.extend(current)
        buckets[bucket].extend(current)
    scores = stats(cases)
    return {"format": "departures/1", "passengerAlerts": False, "archives": FILES,
            "sources": PINS, "predictions": FROZEN, "excluded": removed, "empty": empty,
            "pairs": sum(len(g["pairs"]) for g in groups) - len(removed) - len(empty),
            "scores": scores, "targets": {m: targets(v) for m, v in scores.items()},
            "groups": output, "subgroups": {name: stats(bucket) for name, bucket in buckets.items()}}


def display(result):
    fields = list(next(c for g in result["groups"] for c in g["cases"]))
    groups = []
    for group in result["groups"]:
        cases = group["cases"]
        if any(list(c) != fields for c in cases):
            raise ValueError("Inconsistent display columns")
        groups.append({**group, "cases": [list(c.values()) for c in cases]})
    return {"fields": fields, "data": {**result, "groups": groups}}


def evaluate(check=True):
    groups = grids()
    if sha(HERE / "predictions.json") != FROZEN:
        raise ValueError("Predictions changed")
    answers = json.loads((HERE / "predictions.json").read_bytes())
    if check:
        require_identical(predict(select(groups)[0]), answers, "Different predictions")
    result = score(groups, answers)
    print(result["scores"])
    for name, data in [("result.json", result), ("display.json", display(result))]:
        if check:
            require_identical(data, json.loads((HERE / name).read_bytes()), name + " changed")
        else:
            record(name, data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    evaluate(cli.parse_args().check)
