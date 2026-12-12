"""Check real school and holiday service records without downloading new data."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
AGENCY = "Blekingetrafiken"
# Service dates, never dates inferred from the edition or the computer clock.
HOLIDAYS = {
    # Trips per route, ordered by public route number (1, 150, 600).
    "2026-12-23": (408, 34, 44),
    "2026-12-24": (254, 25, 0),
    "2026-12-25": (192, 37, 0),
    "2026-12-26": (174, 21, 0),
    "2026-12-31": (268, 25, 0),
    "2027-01-01": (174, 21, 0),
    "2027-01-06": (174, 21, 0),
}


def sample(suite, stamps, pairs, lines):
    directory = HERE.parent / suite / "fixtures"
    hashes = {s: SNAPSHOTS[suite][s] for s in stamps}
    verify(directory, hashes)
    report = compare_feeds(*(directory / f"blekinge-{s}.zip" for s in stamps),
                           [tuple(map(date.fromisoformat, pair)) for pair in pairs],
                           routes=set(lines), agency=AGENCY)
    if (report["hashes"] != list(hashes.values()) or report["pairs"] != pairs or
            report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]):
        raise ValueError(f"{suite} dates or editions changed")
    report["source"] = "archive"
    return report


def records(report, day, side):
    date_key = "oldDate" if side == "before" else "newDate"
    return [(r["route"], r[side]) for r in report["rows"] if r[side] and r[date_key] == day]


def direct(rows, route, start, end, departure):
    """Only exact, ordered, accessible calls can support the printed boarding."""
    results = []
    for line, trip in rows:
        ids = trip["stopIds"]
        if (line != route or trip["agency"] != AGENCY or ids.count(start) != 1 or ids.count(end) != 1):
            continue
        i, j = ids.index(start), ids.index(end)
        a, b = trip["calls"][i], trip["calls"][j]
        if (i < j and a[2] == departure and a[3] and a[5] and b[4] and b[5]
                and b[1] is not None and b[1] >= departure):
            results.append((trip["id"], b[1]))
    return results


def check_reports(school, holiday):
    for side, service_day in (("before", "2026-11-20"), ("after", "2026-11-27")):
        school_trips = direct(records(school, service_day, side), "250", "740000368", "740000069", 26640)
        if len(school_trips) != 1 or school_trips[0][0] != "100250000003000001":
            raise ValueError(f"Check the line 250 school-only record on {service_day}")
        for day, expected in HOLIDAYS.items():
            rows = records(holiday, day, side)
            counts = Counter(route for route, _ in rows)
            if tuple(counts[r] for r in ("1", "150", "600")) != expected:
                raise ValueError(f"Check {side} service counts on {day}")
            early = direct(rows, "600", "740000069", "740020510", 19680)
            extra = direct(rows, "1", "740032193", "740031870", 18960)
            weekday = day == "2026-12-23"
            if ([arrival for _, arrival in early] != ([21540] if weekday else []) or
                    [arrival for _, arrival in extra] != ([] if weekday else [20880])):
                raise ValueError(f"Check early line 600 and line 1 departures on {day}")
            late = direct(rows, "150", "740000104", "740023372", 90300)
            expected_count = {"2026-12-24": 1, "2026-12-25": 4, "2026-12-31": 1}.get(day, 0)
            if len(set(late)) != expected_count or [t for _, t in late] != [93120] * expected_count:
                raise ValueError(f"Check the 25:05 line 150 records on {day}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Also run the app's date-aware boarding checks")
    parser.add_argument("--reports", type=Path)
    args = parser.parse_args()
    school = sample("ronneby", ["20261119", "20261125"], [["2026-11-20", "2026-11-27"]], ["250"])
    holiday = sample("releases", ["20261203", "20261210"], [[d, d] for d in HOLIDAYS], ["1", "150", "600"])
    check_reports(school, holiday)
    with TemporaryDirectory() as work:
        paths = []
        for name, report in (("school", school), ("holiday", holiday)):
            path = Path(work) / f"{name}.json"
            write_report(report, path)
            paths.append(path)
        if args.check:
            subprocess.run(["node", "--experimental-strip-types", str(HERE / "check.mjs"), *map(str, paths)],
                           check=True, timeout=60)
        if args.reports:
            for path in paths:
                write_report(json.loads(path.read_bytes()), args.reports / path.name)
    print("Verified the November school-day check and seven holiday-window dates in both December editions.")


if __name__ == "__main__":
    main()
