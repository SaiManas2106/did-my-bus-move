"""Evaluate the live comparison code on the original 2,011 scheduled minutes."""
import argparse
from collections import Counter
import json

from validation.independent.__main__ import require_identical
from .followup import locked
from .retest import decisions
from .predict import HERE, grids, select, predict, record


def evaluate(first, prior, batches):
    previous = {c["id"]: c["guarded"] for c in prior["cases"]}
    lines, all_items = [], []
    for group, batch in zip(first["groups"], batches, strict=True):
        items = list(zip(group["cases"], batch, strict=True))
        for q, r in items:
            if q["id"] != r["id"] or previous[q["id"]] != r["previous"]:
                raise ValueError("Different query or baseline")
            if r["answer"] != "held":
                if group["route"] == "562" or not r["originId"] or not r["destinationId"]:
                    raise ValueError("Answer without verified stops and operator")
                if r["method"] not in {"original", "station", "direct", "planner"}:
                    raise ValueError("Unexpected method")
            elif r["method"] not in {"withheld", "unavailable"}:
                raise ValueError("Unexplained hold")
        lines.append({"route": group["route"], "score": decisions(items, "answer")})
        all_items.extend(items)
    summary = decisions(all_items, "answer")
    methods = Counter(c["method"] for _, c in all_items)
    return {"format": "automatic/1", "passengerAlerts": False, "summary": summary,
            "methods": dict(methods), "lines": lines, "cases": [c for _, c in all_items]}


def packed(result):
    fields = list(result["cases"][0])[1:]
    table, codes = [], []
    for index, row in enumerate(result["cases"], 1):
        if row["id"] != f"D{index:04}" or set(row) != {"id", *fields}:
            raise ValueError("Incorrect display order")
        values = [row[k] for k in fields]
        if values not in table:
            table.append(values)
        codes.append(table.index(values))
    return {"fields": fields, "table": table, "codes": codes,
            "data": {k: v for k, v in result.items() if k != "cases"}}


def replay(check):
    first, prior = locked()
    inputs, _, _ = select(grids())
    batches = predict(inputs, runner=HERE / "automatic.mjs", include_stops=True)
    result = evaluate(first, prior, batches)
    print(result["summary"], result["methods"])
    for name, value in [("automatic.json", result), ("auto-display.json", packed(result))]:
        if check:
            require_identical(value, json.loads((HERE / name).read_bytes()), name+" changed")
        else:
            record(name, value)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    replay(cli.parse_args().check)
