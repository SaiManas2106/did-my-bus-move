"""Reproduce the live safeguard and the separate retrospective station review."""
import argparse
from collections import Counter
import json

from validation.independent.__main__ import require_identical
from validation.scale.__main__ import totals, classify, targets
from .__main__ import DECISIONS
from .branch import check
from .predict import HERE, FILES, AGENCY, grids, select, predict, sha, record, read_feed, date

RESULT = "338c880a47e24ce57dc12eca0f6707ee1d321e244cf7482efe08b6edb8c76f51"


def verify_dates(groups):
    # The earlier and later reports use different archives. Also check each
    # service date in the other archive, with full journey multiplicities.
    for g in groups:
        if g["route"] == "562" or not g["questions"]:
            continue
        days = {date.fromisoformat(d) for d in g["dates"]}
        snapshots = []
        for stamp in FILES:
            path = HERE / "fixtures" / f"blekinge-{stamp}.zip"
            trips = read_feed(path, days, routes={g["route"]}, agency=AGENCY)
            snapshots.append({day: Counter(tuple(
                (s.stop_id, s.name, s.pickup, s.dropoff, s.arrival, s.departure, s.exact)
                for s in t.stops) for t in trips[day]) for day in days})
        if snapshots[0] != snapshots[1] or not all(snapshots[0].values()):
            raise ValueError(f"Different or empty line {g['route']} timetable")


def decisions(items, field):
    scored = []
    for c, result in items:
        answer = DECISIONS[result[field]]
        outcome = classify(c["retained"], answer)
        if answer != "held" and outcome not in ("confirmed", "detected"):
            raise ValueError(f"Unsafe {field} answer for {c['id']}")
        scored.append({"outcome": outcome, "decision": answer,
                       "reason": result["initialReason"] if field == "guarded" else result["reason"],
                       "retained": c["retained"]})
    return totals(scored)


def evaluate(first, predictions):
    items, lines = [], []
    for g, group in zip(first["groups"], predictions, strict=True):
        pairs = list(zip(g["cases"], group, strict=True))
        for c, result in pairs:
            if result["id"] != c["id"]:
                raise ValueError("Result identity changed")
            if result["guarded"] != c["answer"] and result["guarded"] != "held":
                raise ValueError("A safeguard must never create an answer")
            if result["guarded"] != "held" and result["answer"] != result["guarded"]:
                raise ValueError("Review overrode a guarded answer")
        lines.append({"route": g["route"], "guarded": decisions(pairs, "guarded"),
                      "review": decisions(pairs, "answer")})
        items.extend(pairs)
    guarded, reviewed = decisions(items, "guarded"), decisions(items, "answer")
    methods = Counter(v["method"] for _, v in items if v["answer"] != "held")
    return {"format": "departures-retest/1", "passengerAlerts": False, "original": RESULT,
            "guarded": guarded, "review": reviewed, "targets": targets(reviewed), "lines": lines,
            "methods": dict(methods), "cases": [v for _, v in items]}


def display(result):
    """Keep the downloadable evidence exact while avoiding 2,011 repeated sets of keys."""
    fields = list(result["cases"][0])
    rows = []
    for case in result["cases"]:
        if case.keys() != set(fields):
            raise ValueError("Inconsistent retest fields")
        rows.append([case[k] for k in fields])
    return {"fields": fields, "data": {**result, "cases": rows}}


def replay(verify=True):
    check()
    inputs, _, _ = select(grids())
    verify_dates(inputs)
    predictions = predict(inputs, review=True)
    if sha(HERE / "result.json") != RESULT:
        raise ValueError("Original result changed")
    result = evaluate(json.loads((HERE / "result.json").read_bytes()), predictions)
    print(result["guarded"], result["review"], result["methods"])
    if verify:
        require_identical(result, json.loads((HERE / "retest.json").read_bytes()), "Retest changed")
        require_identical(display(result), json.loads((HERE / "review-display.json").read_bytes()),
                          "Retest display changed")
    else:
        record("retest.json", result)
        record("review-display.json", display(result))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    replay(cli.parse_args().check)
