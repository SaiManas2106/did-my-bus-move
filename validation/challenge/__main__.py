"""Replay the fictional schedules against a separate set of expected results."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from .fixtures import AFTER, BEFORE, make_feeds

KEY = Path(__file__).with_name("expected.json")


def _expected_side(trip_id, time):
    if trip_id is None and time is None:
        return None
    hh, mm = map(int, time.split(":"))
    departure = hh * 3600 + mm * 60
    return trip_id, departure, departure + 14 * 60


def _actual_side(side):
    if side is None:
        return None
    return side["id"], side["time"], side["arrival"]


def score(rows):
    """Compare unordered records while keeping duplicate reports observable."""
    expected = Counter(
        (route, kind, _expected_side(old, first), _expected_side(new, second))
        for route, kind, old, new, first, second in json.loads(KEY.read_text(encoding="utf-8"))
    )
    actual = Counter(
        (row["route"], row["kind"], _actual_side(row["before"]), _actual_side(row["after"]))
        for row in rows
    )
    correct = actual & expected

    def changes(records):
        return sum(n for (_, kind, _, _), n in records.items() if kind not in {"unchanged", "review"})

    def count(records, status):
        return sum(n for (_, kind, _, _), n in records.items() if kind == status)

    metrics = {
        "confirmed changes": changes(expected),
        "correct warnings": changes(correct),
        "incorrect warnings": changes(actual - expected),
        "missed changes": changes(expected - actual),
        "unchanged controls matched": count(correct, "unchanged"),
        "candidates withheld": count(actual, "review"),
        "correctly withheld": count(correct, "review"),
        "expected records": expected.total(),
        "exact records matched": correct.total(),
    }
    return metrics, expected - actual, actual - expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the synthetic comparison as JSON after a passing run")
    args = parser.parse_args()
    if args.output and (args.output.suffix.lower() != ".json" or args.output.resolve() == KEY.resolve()):
        parser.error("Choose a JSON file other than the expected outcomes")
    from engine.report import compare_feeds

    with TemporaryDirectory() as tmp:
        before, after = make_feeds(Path(tmp))
        result = compare_feeds(before, after, [(BEFORE, AFTER)])
    metrics, missing, unexpected = score(result["rows"])
    print(f"Synthetic GTFS challenge | {BEFORE} to {AFTER}")
    for label, value in metrics.items():
        print(f"  {label:<28} {value:>3}")
    for label, rows in [("Missing", missing), ("Unexpected", unexpected)]:
        for row in rows.elements():
            print(f"{label} {row}", file=sys.stderr)
    if missing or unexpected:
        return 1
    if args.output:
        result["source"] = "synthetic"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
