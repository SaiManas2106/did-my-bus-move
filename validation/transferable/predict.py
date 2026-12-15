"""Reproduce the selection, pass only earlier questions, save both predictions before scoring."""
import json

from validation.departures.predict import grids, predict, sha
from validation.independent.__main__ import require_identical
from .selection import HERE, record, selection

INPUTS = "ae005374122c27d427ed246cfb1e7fc2320a461a9f50db39da60b71424a92132"
RUNNER = HERE.parent / "departures" / "automatic.mjs"
ANSWERS = {"held", "same", "changed"}


def original(groups):
    source = HERE / "inputs.json"
    if sha(source) != INPUTS:
        raise ValueError("The frozen selection changed")
    saved = json.loads(source.read_bytes())
    require_identical(selection(groups), saved, "Different earlier questions")
    return saved


def check_order(inputs, predictions):
    for group, answers in zip(inputs["groups"], predictions, strict=True):
        for item, row in zip(group["questions"], answers, strict=True):
            if row.keys() != {"id", "previous", "answer", "method", "reason"} or row["id"] != item["id"]:
                raise ValueError("Unexpected fields or question order")
            if (row["answer"] not in ANSWERS or row["previous"] not in ANSWERS
                    or any(not isinstance(row[k], str) or not row[k].strip() for k in ("method", "reason"))):
                raise ValueError("Incomplete automatic result")
            if group["route"] == "562" and (row["previous"] != "held" or row["answer"] != "held"):
                raise ValueError("Outside operator supplied a decision")


def run(inputs):
    # Discard printed positions, overlap flags and the exclusion log before
    # calling the archive reader. Only these keys may reach the Node runner.
    batches = [{"route": g["route"], "dates": g["dates"], "questions": [
        {k: q[k] for k in ("id", "from", "to", "time")} for q in g["questions"]]}
        for g in inputs["groups"]]
    answers = predict(batches, runner=RUNNER)
    check_order(inputs, answers)
    return answers


if __name__ == "__main__":
    inputs = original(grids())
    record("predictions.json", run(inputs))
    digest = sha(HERE / "predictions.json")
    with (HERE / "predictions.sha256").open("x", encoding="ascii", newline="\n") as out:
        out.write(digest + "\n")
    print("Saved unscored predictions for", inputs["sampled"], "questions. SHA-256", digest)
