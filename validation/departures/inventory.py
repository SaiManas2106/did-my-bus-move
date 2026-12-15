"""Rebuild the approved line reports from authenticated schedules, without scored answers."""
from pathlib import Path
import argparse
import json
import subprocess

from validation.independent.__main__ import require_identical
from .predict import HERE, FILES, DATES, verify, archive, write_report, record
from .retest import verify_dates

ROUTES = {"1": 0, "2": 0, "4": 1, "5": 1, "175": 2, "362": 2}


def build(dest):
    verify(HERE / "fixtures", FILES)
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in FILES]
    # Require both editions to agree for each entire service date.
    verify_dates([{"route": line, "dates": DATES[t], "questions": True}
                  for line, t in ROUTES.items()])
    output = []
    for line, t in ROUTES.items():
        report, problem = archive(paths, line, DATES[t])
        if problem or report["board"] or report.get("through"):
            raise ValueError(f"Unverified service on {line}")
        target = dest / f"newyear{line}.json"
        write_report(report, target)
        output.append(str(target))
    return json.loads(subprocess.check_output(
        ["node", "--experimental-strip-types", str(HERE / "inventory.mjs"), *output], timeout=60))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reports", type=Path, required=True)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    inventory = build(args.reports)
    if args.check:
        require_identical(inventory, json.loads((HERE / "inventory.json").read_bytes()),
                          "Line inventory changed")
    else:
        record("inventory.json", inventory)
    print(f"Verified {len(inventory)} complete line reports across both releases and service days.")
