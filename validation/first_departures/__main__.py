"""Compare six pairs of PDF listings to dated GTFS calls and matcher decisions."""

import argparse
from datetime import date
import json
from pathlib import Path

from engine.gtfs import read_feed
from engine.match import normal
from engine.report import compare_feeds

HERE = Path(__file__).parent
AGENCY = "Blekingetrafiken"


def clock(seconds):
    # Keep GTFS service-day hours and expose nonzero seconds without rounding.
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}" + (f":{s:02d}" if s else "")


def first(trips, route, origin, destination):
    """Select the earliest exact boarding toward a later, permitted drop-off."""
    candidates = []
    for trip in trips:
        if trip.route != route:
            continue
        for index, start in enumerate(trip.stops[:-1]):
            if not (start.pickup and start.exact and start.departure is not None
                    and normal(start.name) == normal(origin)):
                continue
            for end in trip.stops[index + 1:]:
                if (end.dropoff and end.exact and end.arrival is not None
                        and normal(end.name) == normal(destination)):
                    candidates.append((start.departure, end.arrival, trip.trip_id))
                    break
    if not candidates:
        return []
    earliest = min(c[0] for c in candidates)
    return sorted(c for c in candidates if c[0] == earliest)


def check_times(found, expected):
    clocks = sorted({(clock(dep), clock(arr)) for dep, arr, _ in found})
    return {
        "pdf": list(expected), "times": [list(pair) for pair in clocks], "records": len(found),
        "agrees": clocks == [tuple(expected)],
    }


def decision(rows, left, right):
    """Use a trip ID only to locate a record within its own snapshot."""
    if not left or not right:
        return "missing"
    if len(left) != 1 or len(right) != 1:
        return "ambiguous"
    a = [r for r in rows if r["before"] and r["before"]["id"] == left[0][2]]
    b = [r for r in rows if r["after"] and r["after"]["id"] == right[0][2]]
    if len(a) != 1 or len(b) != 1:
        raise ValueError("Expected one engine record per identified trip")
    if a[0] is b[0]:
        return f"paired/{a[0]['kind']}" if a[0]["kind"] != "review" else "review"
    return f"separate/{a[0]['kind']}/{b[0]['kind']}"


def evaluate(directory):
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    days = tuple(date.fromisoformat(d) for d in expected["dates"])
    paths = [directory / f"blekinge-{s}.zip" for s in expected["snapshots"]]
    routes = set(expected["sources"])
    # The first-departure check uses the dated calls directly. No pairings or
    # expected clock times participate in the selection.
    old, new = [read_feed(p, {d}, routes, agency=AGENCY)[d] for p, d in zip(paths, days, strict=True)]
    report = compare_feeds(*paths, [days], routes=routes, agency=AGENCY)
    cases = []
    for route, origin, destination, dep1, arr1, dep2, arr2 in expected["cases"]:
        left = first(old, route, origin, destination)
        right = first(new, route, origin, destination)
        cases.append({
            "route": route, "from": origin, "to": destination,
            "before": check_times(left, (dep1, arr1)), "after": check_times(right, (dep2, arr2)),
            "decision": decision(report["rows"], left, right),
        })
    return {"dates": expected["dates"], "snapshots": expected["snapshots"], "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE / "fixtures")
    parser.add_argument("--check", action="store_true", help="Compare against recorded results including misses")
    args = parser.parse_args()
    result = evaluate(args.root)
    matches = 0
    for case in result["cases"]:
        labels = []
        for side in ("before", "after"):
            entry = case[side]
            matches += entry["agrees"]
            label = ", ".join("–".join(pair) for pair in entry["times"]) or "missing"
            labels.append(label if entry["agrees"] else label + " (PDF " + "–".join(entry["pdf"]) + ")")
        print(f"{case['route']:>2} {case['from']} → {case['to']}  {' / '.join(labels)}  {case['decision']}")
    print(f"{matches}/{2 * len(result['cases'])} dated first services agree with PDF departure and arrival")
    if args.check:
        baseline = json.loads((HERE / "observed.json").read_text(encoding="utf-8"))
        if result != baseline:
            raise SystemExit("First-departure results changed. Investigate before updating observed.json.")


if __name__ == "__main__":
    main()
