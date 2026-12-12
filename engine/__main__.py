"""Compare two local GTFS bus schedules for explicit service dates. No uploads or alerts."""
import argparse
from datetime import date
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .report import compare_feeds


def write_report(result, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            f.write("\n")
        except Exception:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="Earlier static GTFS ZIP")
    parser.add_argument("new", type=Path, help="Later static GTFS ZIP")
    parser.add_argument("--pair", nargs=2, action="append", required=True, type=date.fromisoformat,
                        metavar=("OLD_DAY", "NEW_DAY"), help="YYYY-MM-DD service dates, same weekday. Repeatable")
    parser.add_argument("--agency", help="Agency name or identifier")
    parser.add_argument("--route", action="append", help="Public route name or number. Repeatable")
    parser.add_argument("--board", help="Focus on an exact stop name after matching whole trips")
    parser.add_argument("--output", type=Path, default=Path("reports/comparison.json"))
    args = parser.parse_args()
    if args.output.suffix.lower() != ".json" or args.output.resolve() in (args.old.resolve(), args.new.resolve()):
        parser.error("Choose a separate .json output file")
    try:
        result = compare_feeds(args.old, args.new, [tuple(p) for p in args.pair],
                               routes=set(args.route) if args.route else None,
                               agency=args.agency, board=args.board)
        write_report(result, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("Schedule candidates for review. No alerts were sent.")
    for kind, count in result["counts"].items():
        print(f"  {kind:16} {count:6}")
    print(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
