"""Audit the new holiday study and keep the original and corrected agency scopes explicit."""
import argparse
from engine.__main__ import write_report
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata

from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import score
from validation.holdout26.__main__ import labels, HOLIDAY
from validation.independent.__main__ import targets, require_identical
from .prediction import AGENCY, BASELINE, DAYS, FILES, HERE, KEY, REGIONAL, locked, predict

FIRST = "7e4ca6616d9843657701a21ebdba20f846be168d9ae3c667418f22c06f64423d"
PRIOR = ("boarding/result", "extension/result", "extension/reconciled", "ronneby/result",
         "ronneby/direction", "sunday/result", "west/result", "north/result", "fresh/result",
         "independent/result", "holdout26/result", "holdout26/retest")


def pair(c):
    return c["route"], frozenset(unicodedata.normalize("NFC", " ".join(c[k].split()).casefold())
                                for k in ("from", "to"))


def check_new(cases):
    earlier = set()
    for path in PRIOR:
        data = json.loads((HERE.parent / (path + ".json")).read_bytes())
        for group in [data, *data.values()]:
            if isinstance(group, dict):
                earlier.update(pair(c) for c in group.get("cases", []))
    if len(earlier) < 30 or earlier.intersection(map(pair, cases)):
        raise ValueError("Earlier boarding pair or incomplete comparison list")
    unique = {(c["route"], c["from"], c["to"], c["before"]) for c in cases}
    if len(unique) != len(cases) or len(set(map(pair, cases))) != 9:
        raise ValueError("Duplicate or omitted stop pair")


def summary(cases):
    counts = batch_scores(cases)["all"]
    return {"scores": counts, "targets": targets(counts, len(cases), len(cases))}


def evaluate(output=None):
    key = locked(HERE / "printed.json", KEY)
    frozen = locked(HERE / "first.json", FIRST)
    with TemporaryDirectory() as work:
        answers, reports = predict(key, Path(work))
    require_identical(answers, frozen, "First holiday answers changed")
    result = {"format": "holiday26/1", "baseline": BASELINE, "keySha256": KEY, "firstSha256": FIRST,
              "archiveSha256": FILES, "notice": HOLIDAY, "groups": {}}
    combined, original = [], []
    for group, days in DAYS.items():
        if date.fromisoformat(days[0]).weekday() != date.fromisoformat(days[1]).weekday():
            raise ValueError("Weekday changed")
        grids = key["groups"][group]
        document, = [g["document"] for g in grids.values()]
        source = key["sources"][document]
        report = reports[group]
        agency = REGIONAL if group == "regional" else AGENCY
        items = []
        for i, (q, a) in enumerate(zip(labels(grids), answers[group], strict=True)):
            identifier = f"X{len(combined)+1:03}"
            c = score(q, a, report, "holiday" + group, identifier)
            if group == "regional":
                other = answers["otherAgency"][i]
                if (other["decision"] != "held" or other["reason"] != "coverage" or
                        any(other[k] is not None for k in ("earlier", "later", "oldId", "newId"))):
                    raise ValueError("Wrong agency returned a journey")
                original.append({**c, **other, "outcome": "held", "first": [None, None]})
            else:
                original.append(c)
            combined.append(c)
            items.append(c)
        result["groups"][group] = {
            "agency": agency, "dates": days, "source": source, "cases": items, **summary(items),
            "columns": len({c["column"] for c in items}),
        }
    check_new(combined)
    city = [c for c in combined if c["route"] == "1"]
    result["city"] = summary(city)
    result["originalScope"] = summary(original)
    result["allAgencies"] = summary(combined)
    result["columns"] = sum(g["columns"] for g in result["groups"].values())
    result["replayed"] = len(combined)
    if output is not None:
        require_identical(result, json.loads((HERE / "result.json").read_bytes()), "Holiday results changed")
        require_safe(result)
        output.mkdir(exist_ok=True, parents=True)
        for group, report in reports.items():
            write_report(report, output / ("holiday" + group + ".json"))
    return result


def require_safe(result):
    for group in [result["originalScope"], result["allAgencies"], *result["groups"].values()]:
        s = group["scores"]
        if s["falseWarning"] or s["miss"] or s["disputedWarnings"]:
            raise ValueError("Incorrect holiday decision")
    if result["replayed"] != 430 or result["columns"] != 144:
        raise ValueError("Incomplete new holiday evaluation")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    args = cli.parse_args()
    measured = evaluate(args.reports)
    if args.check:
        require_identical(measured, json.loads((HERE / "result.json").read_bytes()), "Holiday results changed")
        require_safe(measured)
        for group in ("city", "originalScope", "allAgencies"):
            s = measured[group]["scores"]
            print(group, s["decided"], "of", s["labelled"], "decided,", s["falseWarning"], "false warnings.")
    else:
        print(json.dumps(measured, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
