"""Join frozen predictions to the later printed departures. No new passenger advice."""
import argparse
from collections import Counter
import json
import re

from validation.departures.predict import FILES, PINS, grids, sha
from validation.independent.__main__ import require_identical
from validation.scale.__main__ import classify, totals, targets
from .predict import HERE, INPUTS, check_order, original, record, run

DECISIONS = {"same": "quiet", "changed": "warn", "held": "held"}
SUBGROUPS = ("holiday", "control", "inside", "outside", "newBoarding", "seenBoarding")
PREDICTIONS = "a055bfaefd35b547bbda0d6ee5492fa74315e325bf4e2324c23ad874629b7d3a"


def printed(group, period):
    """Index all downstream stops on a single journey. Never join separate columns."""
    names = group["stops"]
    result = {}
    for direction in ("forward", "reverse"):
        default = list(range(len(names)))
        if direction == "reverse":
            default.reverse()
        number = 0
        for block in group[period][direction]:
            order = block.get("order", default)
            if sorted(order) != sorted(default):
                raise ValueError("Invalid printed stop sequence")
            for column in block["columns"]:
                number += 1
                entries = column.split()
                calls = [(names[i], t) for i, t in zip(order, entries, strict=True) if t != "-"]
                times = [t for _, t in calls]
                if times != sorted(times) or any(
                        not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", t) for t in times):
                    raise ValueError("Unreadable or out-of-order printed clocks")
                for pos, (origin, at) in enumerate(calls):
                    for destination, arrival in calls[pos + 1:]:
                        key = origin, destination, at
                        if arrival == at:
                            # Do not score a same-minute call as a missing direct trip.
                            result.setdefault(key, None)
                        elif not result.get(key):
                            result[key] = (block["page"], direction, number)
    return result


def scores(cases):
    out = {}
    for field in ("previous", "answer"):
        rows = []
        for c in cases:
            decision = DECISIONS[c[field]]
            rows.append({"retained": c["retained"], "decision": decision,
                         "outcome": classify(c["retained"], decision),
                         "reason": c["reason"] if field == "answer" else "previousHold"})
        out[field] = totals(rows)
    return out


def score(groups, inputs, predictions, digest):
    check_order(inputs, predictions)
    by_line, cases, buckets = [], [], {k: [] for k in SUBGROUPS}
    for g, questions, answers in zip(groups, inputs["groups"], predictions, strict=True):
        if g["route"] != questions["route"] or g["dates"] != questions["dates"]:
            raise ValueError("Line or comparison dates changed")
        before, later = printed(g, "old"), printed(g, "later")
        current = []
        for q, row in zip(questions["questions"], answers, strict=True):
            key = q["from"], q["to"], q["time"]
            if before.get(key) != (q["page"], q["direction"], q["column"]):
                raise ValueError("Earlier boarding cannot be reproduced")
            retained = key in later
            if retained and later[key] is None:
                retained = None
            item = {**q, **row, "retained": retained, "samePage": later[key][0] if retained else None}
            current.append(item)
            buckets["control" if g["dates"][1] == "2027-01-13" else "holiday"].append(item)
            buckets["outside" if g["route"] == "562" else "inside"].append(item)
            buckets["seenBoarding" if item["seenBoarding"] else "newBoarding"].append(item)
        by_line.append({"route": g["route"], "dates": g["dates"], "source": g["source"],
                        "scores": scores(current), "cases": current})
        cases.extend(current)
    if len(cases) != inputs["sampled"] or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Incomplete or duplicated case set")
    combined = scores(cases)
    return {"format": "transferable/1", "passengerAlerts": False, "inputs": INPUTS, "predictions": digest,
            "archives": FILES, "printed": PINS["reference.json"], "pairs": inputs["pairs"],
            "directions": inputs["directions"], "eligible": inputs["eligible"], "scores": combined,
            "targets": {name: targets(s) for name, s in combined.items()},
            "subgroups": {name: scores(rows) for name, rows in buckets.items()},
            "added": sum(c["previous"] == "held" != c["answer"] for c in cases),
            "withdrawn": sum(c["answer"] == "held" != c["previous"] for c in cases),
            "reversed": sum({c["previous"], c["answer"]} == {"same", "changed"} for c in cases),
            "methods": dict(Counter(c["method"] for c in cases if c["answer"] != "held")),
            "groups": by_line}


def summary(result):
    return {**result, "groups": [{k: v for k, v in g.items() if k != "cases"} for g in result["groups"]]}


def frozen():
    digest = (HERE / "predictions.sha256").read_text(encoding="ascii").strip()
    path = HERE / "predictions.json"
    if digest != PREDICTIONS or sha(path) != digest:
        raise ValueError("The frozen automatic predictions changed")
    return json.loads(path.read_bytes()), digest


def evaluate(check):
    predictions, digest = frozen()
    groups = grids()
    inputs = original(groups)
    if check:
        require_identical(run(inputs), predictions, "Different automatic predictions")
    result = score(groups, inputs, predictions, digest)
    for name, value in [("result.json", result), ("summary.json", summary(result))]:
        if check:
            require_identical(value, json.loads((HERE / name).read_bytes()), name + " changed")
        else:
            record(name, value)
    print(result["scores"])
    print(result["targets"]["answer"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--score", action="store_true", help="Save the first score from locked predictions")
    mode.add_argument("--check", action="store_true", help="Verify original prediction and score files offline")
    evaluate(cli.parse_args().check)
