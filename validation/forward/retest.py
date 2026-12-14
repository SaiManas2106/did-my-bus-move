"""Evaluate strictly bounded stop names without changing the new-year first result."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from .__main__ import (FIRST, HERE, KEY, batch_scores, labels, locked, require_identical,
                       require_safe, score, summary)
from .prediction import inputs, predict

RESULT = "a08659a73f3962cee0e38e59f2b7adf8db86ddccfcaab2bad6baaf855cb4735b"


def batches(key, directory):
    base, reports = predict(key)
    require_identical(base, locked(HERE / "first.json", FIRST), "First predictions changed")
    queries = inputs(key)
    jobs = []
    for group, report in reports.items():
        path = directory / (group + ".json")
        write_report(report, path)
        jobs.append({"file": str(path), "hash": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "queries": queries[group]})
    return jobs, reports


def retest():
    key = locked(HERE / "printed.json", KEY)
    orig = locked(HERE / "result.json", RESULT)
    with TemporaryDirectory() as work:
        jobs, reports = batches(key, Path(work))
        answers = json.loads(subprocess.check_output(
            ["node", "--experimental-strip-types", str(HERE / "run.mjs")],
            input=json.dumps(jobs).encode(), timeout=100))
    frozen = locked(HERE / "first.json", FIRST)
    result = deepcopy(orig)
    result["format"] = "forward-stop-retest/1"
    result["resultSha256"] = RESULT
    combined, mapped = [], []
    for (name, group), runs in zip(result["groups"].items(), answers, strict=True):
        grids = key["groups"][name]
        entries = []
        for label, run, first, case in zip(labels(grids), runs, frozen[name], group["cases"], strict=True):
            require_identical(run["before"], first, "A first prediction changed")
            if run["aliases"] is None:
                require_identical(run["answer"], first, "Unrelated decision changed")
                entries.append(case)
                continue
            if (case["decision"], case["reason"]) != ("missing", "unknown_stop"):
                raise ValueError("An existing decision or hold was changed")
            answer = run["answer"]
            change = run["aliases"]
            mapped.append(case["id"])
            # Compute the diagnostic on verified archive names, then preserve the printed query.
            query = {**label, "from": change["mappedFrom"], "to": change["mappedTo"]}
            updated = score(query, answer, reports[name], case["sample"], case["id"])
            entries.append({**updated, **label, **change})
        group.update(cases=entries, **summary(entries, len(entries)))
        combined.extend(entries)
    result["summary"] = summary(combined, len(combined))
    result["byLine"] = {r: s for r, s in batch_scores(combined).items() if r != "all"}
    result["mapped"] = len(mapped)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reports", type=Path, help="write temporary reports for the archive tests")
    args = parser.parse_args()
    if args.reports:
        batches(locked(HERE / "printed.json", KEY), args.reports)
        return
    result = retest()
    if args.check:
        require_identical(result, json.loads((HERE / "retest.json").read_bytes()), "Retest differs")
        require_safe(result)
        print("Stop retest", result["mapped"], "mapped,", result["summary"]["scores"]["decided"], "of 467 decided.")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
