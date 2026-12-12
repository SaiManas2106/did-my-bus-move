"""Same-service-day monitoring, with no downloads or writes to project data."""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from monitor.compare import compare, inspect_snapshot


ROOT = Path(__file__).resolve().parents[2] / "validation" / "archive" / "fixtures"
OLD = ROOT / "blekinge-20261203.zip"
NEW = ROOT / "blekinge-20261210.zip"
LINES = {"1", "150", "600"}
MONDAY = date(2026, 12, 14)


class ArchiveComparisonTests(unittest.TestCase):
    def test_revision_compares_the_same_seven_service_dates(self):
        result = compare(OLD, NEW, MONDAY, 7, LINES)
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["diagnostics"], [])
        report = result["report"]
        self.assertEqual(report["quality"]["versions"], ["2026-12-03", "2026-12-10"])
        self.assertEqual(report["pairs"], [[f"2026-12-{day}"] * 2 for day in range(14, 21)])
        self.assertEqual(len(report["rows"]), 2943)
        self.assertEqual(report["counts"]["changed"], 105)
        # Both files agree on the origin time. The Kungsplan call moves one minute.
        row, = [r for r in report["rows"] if r["oldDate"] == "2026-12-14" and r["route"] == "150"
                and r["before"] and r["before"]["id"] == "102150000001000001"]
        self.assertEqual(row["kind"], "changed")
        for side, minute in (("before", 42), ("after", 41)):
            self.assertEqual(row[side]["time"], 5 * 3600 + 45 * 60)
            call, = [c for c in row[side]["calls"] if c[0] == "Karlskrona Kungsplan"]
            self.assertEqual(call[2], 6 * 3600 + minute * 60)
            self.assertEqual(call[3:], [True, True, True])

    def test_missing_line_cannot_be_a_baseline_or_220_new_departures(self):
        start = date(2026, 12, 7)
        with self.assertRaisesRegex(ValueError, "600"):
            inspect_snapshot(OLD, start, 7, LINES)
        result = compare(OLD, NEW, start, 7, LINES)
        report = result["report"]
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["diagnostics"], [
            {"date": (start + timedelta(days=i)).isoformat(), "route": "600",
             "kind": "missing", "old": 0, "new": 44} for i in range(5)
        ])
        self.assertEqual(len(report["rows"]), 2931)
        disputed = [r for r in report["rows"] if r["route"] == "600"]
        self.assertEqual(len(disputed), 220)
        self.assertEqual({(r["kind"], r["reason"]) for r in disputed}, {("review", "coverage_gap")})
        self.assertEqual([c["counts"] for c in report["quality"]["cases"]], [[0, 44, 0, 44]] * 5)


class SyntheticComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.old = Path(temp.name, "old.zip")
        self.new = Path(temp.name, "new.zip")

    def snapshot(self, path, counts, *, version="2026-12-10", agency="Blekingetrafiken",
                 timezone="Europe/Stockholm"):
        """An exception-only calendar. Zero explicitly means no trips on a covered day."""
        calendar = ["service_id,date,exception_type"]
        trips = ["route_id,service_id,trip_id"]
        calls = ["trip_id,stop_id,stop_sequence,arrival_time,departure_time"]
        for i, count in enumerate(counts):
            calendar.append(f"s{i},{MONDAY + timedelta(days=i):%Y%m%d},1")
            for n in range(count):
                trips.append(f"r,s{i},t{i}-{n}")
                calls.append(f"t{i}-{n},a,1,{5+n:02}:00:00,{5+n:02}:00:00")
                calls.append(f"t{i}-{n},b,2,{5+n:02}:20:00,{5+n:02}:20:00")
        with ZipFile(path, "w") as archive:
            if version is not None:
                archive.writestr("feed_info.txt", f"feed_id,feed_version\nSE,{version}")
            archive.writestr("agency.txt", f"agency_id,agency_name,agency_timezone\n258,{agency},{timezone}")
            archive.writestr("routes.txt", "route_id,agency_id,route_short_name,route_type\nr,258,1,700")
            archive.writestr("stops.txt", "stop_id,stop_name\na,One\nb,Two")
            archive.writestr("calendar_dates.txt", "\n".join(calendar))
            archive.writestr("trips.txt", "\n".join(trips))
            archive.writestr("stop_times.txt", "\n".join(calls))

    def test_daily_counts_include_empty_days_and_skip_only_bilateral_absences(self):
        self.snapshot(self.old, [1, 0, 0, 1])
        self.snapshot(self.new, [1, 0, 1, 0])
        self.assertEqual(inspect_snapshot(self.old, MONDAY, 4, {"1"}), {
            "version": "2026-12-10", "daily": {
                "2026-12-14": {"1": 1}, "2026-12-15": {"1": 0},
                "2026-12-16": {"1": 0}, "2026-12-17": {"1": 1},
            },
        })
        result = compare(self.old, self.new, MONDAY, 4, {"1"})
        self.assertEqual(result["skipped"], ["2026-12-15"])
        self.assertEqual(result["report"]["counts"], {"unchanged": 1, "review": 2})
        self.assertEqual([d["kind"] for d in result["diagnostics"]], ["missing", "missing"])
        self.assertEqual(result["report"]["quality"]["versions"], ["2026-12-10"] * 2)
        self.assertEqual(len(set(result["report"]["hashes"])), 2)

    def test_half_and_double_thresholds_do_not_hide_underlying_journeys(self):
        self.snapshot(self.old, [4, 2, 4, 3])
        self.snapshot(self.new, [2, 4, 3, 4])
        result = compare(self.old, self.new, MONDAY, 4, {"1"})
        self.assertEqual(result["diagnostics"], [
            {"kind": "drop", "date": "2026-12-14", "route": "1", "old": 4, "new": 2},
            {"kind": "surge", "date": "2026-12-15", "route": "1", "old": 2, "new": 4},
        ])
        self.assertEqual(result["report"]["counts"], {"unchanged": 10, "removed": 3, "added": 3})

    def test_entire_line_disappearing_is_reported_but_unrelated_feeds_are_rejected(self):
        self.snapshot(self.old, [2])
        self.snapshot(self.new, [0])
        result = compare(self.old, self.new, MONDAY, 1, {"1"})
        self.assertEqual(result["report"]["counts"], {"review": 2})
        self.assertEqual(result["diagnostics"][0]["kind"], "missing")
        for metadata in ({"agency": "Other"}, {"timezone": "Europe/London"}):
            self.snapshot(self.new, [0], **metadata)
            with self.assertRaisesRegex(ValueError, "agency"):
                compare(self.old, self.new, MONDAY, 1, {"1"})

    def test_missing_or_invalid_metadata_and_rollback_are_refused(self):
        self.snapshot(self.old, [1])
        for version in (None, "", "20261210", "2026-02-29", "next", "2026-12-10T09:00"):
            self.snapshot(self.new, [1], version=version)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "feed_version"):
                inspect_snapshot(self.new, MONDAY, 1, {"1"})
        self.snapshot(self.new, [1], version="2026-12-09")
        with self.assertRaisesRegex(ValueError, "older"):
            compare(self.old, self.new, MONDAY, 1, {"1"})

    def test_bad_windows_routes_and_partial_calendar_coverage_are_refused(self):
        self.snapshot(self.old, [1])
        for start, days, routes in (
            (MONDAY, 0, {"1"}), (MONDAY, True, {"1"}), (date.max, 2, {"1"}),
            (MONDAY, 1, set()), (MONDAY, 1, {"1", ""}), (MONDAY, 1, {"01"}),
            (MONDAY, 2, {"1"}), (MONDAY, 1, {"1", "2"}),
        ):
            with self.subTest(days=days, routes=routes), self.assertRaises(ValueError):
                inspect_snapshot(self.old, start, days, routes)
        with self.assertRaises(ValueError):
            inspect_snapshot(self.new, MONDAY, 1, {"1"})
        self.snapshot(self.new, [0])
        with self.assertRaisesRegex(ValueError, "No active"):
            compare(self.new, self.new, MONDAY, 1, {"1"})

    def test_report_and_inspection_must_refer_to_the_same_source_bytes(self):
        self.snapshot(self.old, [1])
        self.snapshot(self.new, [1])
        with patch("monitor.compare.compare_feeds", return_value={"hashes": ["0" * 64] * 2}):
            with self.assertRaisesRegex(ValueError, "changed"):
                compare(self.old, self.new, MONDAY, 1, {"1"})
