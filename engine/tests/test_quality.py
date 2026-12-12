"""Operator review must retain evidence, including records that disagree."""

from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from engine.gtfs import FeedError, Journey, StopCall
from engine.report import compare_feeds
from validation.challenge.fixtures import BEFORE, AFTER, make_feeds


FIXTURES = Path(__file__).resolve().parents[2] / "validation" / "archive" / "fixtures"
EARLY = FIXTURES / "blekinge-20261203.zip"
LATE = FIXTURES / "blekinge-20261210.zip"
MONDAYS = (date(2026, 12, 7), date(2026, 12, 14))
SATURDAYS = (date(2026, 12, 12), date(2026, 12, 19))


def assert_partition(test, report):
    cases = report["quality"]["cases"]
    test.assertEqual([case["id"] for case in cases], [f"c{i+1}" for i in range(len(cases))])
    indices = sorted(i for case in cases for i in case["rows"])
    test.assertEqual(indices, [i for i, row in enumerate(report["rows"]) if row["kind"] == "review"])
    for case in cases:
        test.assertIsNone(case["notice"])
        for index in case["rows"]:
            row = report["rows"][index]
            for field in ("route", "oldDate", "newDate"):
                test.assertEqual(case[field], row[field])
            for side in (row["before"], row["after"]):
                if side:
                    test.assertEqual(side["agency"], case["agency"])
                    test.assertEqual(len(side["calls"]), len(side["stopIds"]))


class RealEvidenceTests(unittest.TestCase):
    def test_conflicting_line_150_call_survives_boarding_filter(self):
        # Rosenholm occurs on only one of the three competing services.
        report = compare_feeds(EARLY, LATE, [SATURDAYS], routes={"150"}, board="Rosenholm")
        self.assertEqual(report["counts"], {"review": 4})
        assert_partition(self, report)
        case, = report["quality"]["cases"]
        self.assertEqual(case["kind"], "conflict")
        self.assertEqual(case["conflict"], {"side": "after", "index": 28})
        self.assertIsNone(case["counts"])
        later = [row["after"] for row in report["rows"] if row["after"]]
        self.assertEqual(len(later), 3)
        self.assertEqual({side["from"] for side in later}, {"Kallinge torg"})
        self.assertEqual({(side["calls"][28][0], side["stopIds"][28]) for side in later},
                         {("Rosenholm", "740032108"), ("Silleboda", "740032087")})
        predecessor, = [row for row in report["rows"] if row["before"]]
        self.assertEqual(set(predecessor["alternatives"]), {side["id"] for side in later})

    def test_line_600_alone_is_one_gap_even_on_an_empty_day(self):
        report = compare_feeds(EARLY, LATE, [MONDAYS], routes={"600"})
        self.assertEqual(report["counts"], {"review": 44})
        assert_partition(self, report)
        case, = report["quality"]["cases"]
        self.assertEqual(case["kind"], "coverage")
        self.assertEqual(case["counts"], [0, 44, 44, 44])
        self.assertIsNone(case["conflict"])
        self.assertEqual(report["quality"]["versions"], ["2026-12-03", "2026-12-10"])
        self.assertEqual(report["quality"]["coverage"], [[None, None], [None, None]])
        narrowed = compare_feeds(EARLY, LATE, [MONDAYS], routes={"600"}, board="Ronneby Resecentrum")
        self.assertLess(len(narrowed["rows"]), 44)
        assert_partition(self, narrowed)
        self.assertEqual(narrowed["quality"]["cases"][0]["counts"], case["counts"])

    def test_pair_offsets_include_only_review_rows_even_across_routes(self):
        report = compare_feeds(EARLY, LATE, [SATURDAYS, MONDAYS], routes={"150", "600", "5"})
        assert_partition(self, report)
        self.assertEqual([(case["route"], case["kind"], len(case["rows"]))
                          for case in report["quality"]["cases"]],
                         [("5", "duplicate", 4), ("600", "coverage", 44), ("150", "conflict", 4)])


def trip(name, shift=0):
    calls = tuple(StopCall(stop, stop, seconds + shift, seconds + shift)
                  for stop, seconds in (("A", 21600), ("B", 22200), ("C", 22800)))
    return Journey(name, "X", "0", "C", calls, "Agency")


class SyntheticEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.left, self.right = make_feeds(Path(temp.name))

    def compare(self, old, new, board=None):
        with patch("engine.report.read_feed", side_effect=[old, new]):
            report = compare_feeds(self.left, self.right, [(BEFORE, AFTER)], board=board)
        assert_partition(self, report)
        return report

    def test_versions_preserve_non_date_labels_and_only_declared_bounds(self):
        with ZipFile(self.left, "a") as source:
            source.writestr("feed_info.txt", "feed_version,feed_start_date,feed_end_date\nrelease-7,20261201,20261218\n")
        report = compare_feeds(self.left, self.right, [(BEFORE, AFTER)])
        self.assertEqual(report["quality"]["versions"], ["release-7", None])
        self.assertEqual(report["quality"]["coverage"], [["2026-12-01", "2026-12-18"], [None, None]])
        with self.assertRaisesRegex(FeedError, "outside feed coverage"):
            compare_feeds(self.left, self.right, [(AFTER, AFTER)])

    def test_missing_optional_day_is_unknown_and_unexplained_empty_service_fails(self):
        a = trip("a")
        report = self.compare({BEFORE: []}, {BEFORE: [a], AFTER: [a]})
        self.assertEqual(report["quality"]["cases"][0]["counts"], [0, 1, None, 1])
        reverse = self.compare({BEFORE: [a], AFTER: [a]}, {AFTER: []})
        self.assertEqual(reverse["quality"]["cases"][0]["counts"], [1, None, 1, 0])
        for old, new in (([], []), ([], [a]), ([a], [])):
            with self.subTest(old=old, new=new), self.assertRaisesRegex(FeedError, "No active"):
                self.compare({BEFORE: old}, {AFTER: new})

    def test_unreliable_time_is_not_a_match(self):
        a = trip("a")
        b = replace(a, stops=(replace(a.stops[0], exact=False), *a.stops[1:]))
        out = self.compare({BEFORE: [b]}, {AFTER: [b]})
        case, = out["quality"]["cases"]
        self.assertEqual((case["kind"], case["rows"]), ("timing", [0, 1]))

    def test_tied_short_turn_missing_board_is_kept_for_review(self):
        a = trip("a")
        b = replace(a, trip_id="b", stops=a.stops[::2])
        # Exact pattern shifted 3 minutes ties with the short-turn penalty.
        out = self.compare({BEFORE: [a]}, {AFTER: [b, trip("c", 180)]}, "B")
        self.assertEqual(out["counts"], {"review": 3})
        case, = out["quality"]["cases"]
        self.assertEqual(case["kind"], "ambiguous")
        self.assertEqual({row["after"]["id"] for row in out["rows"] if row["after"]}, {"b", "c"})

    def test_duplicate_ids_times_access_and_lengths_are_compared_on_the_same_side(self):
        a = trip("a")
        x, y, z = a.stops
        for calls, index in (
            ((replace(x, source_id="platform-2"), y, z), 0),
            ((x, replace(y, departure=y.departure + 60), z), 1),
            ((x, replace(y, pickup=False), z), 1),
            ((x, y, replace(z, exact=False)), 2),
            ((x, y, z, z), 3),
        ):
            with self.subTest(index=index):
                b = replace(a, trip_id="b", stops=calls)
                out = self.compare({BEFORE: [a, b]}, {AFTER: [b, a]})
                case, = out["quality"]["cases"]
                self.assertEqual(case["conflict"], {"side": "before", "index": index})
                self.assertEqual(case["kind"], "conflict")

    def test_unrelated_duplicates_do_not_merge_on_shared_route_or_reused_ids(self):
        a = trip("a")
        b = replace(a, trip_id="b")
        c = replace(trip("c"), agency="Other")
        d = replace(c, trip_id="d")
        out = self.compare({BEFORE: [a, b, c, d]}, {AFTER: [c, d, b, a]})
        self.assertEqual([(case["agency"], case["kind"]) for case in out["quality"]["cases"]],
                         [("Agency", "duplicate"), ("Other", "duplicate")])

    def test_operator_label_disagreement_never_creates_a_cross_operator_case(self):
        a = trip("a")
        # Approximate name matching must not override exact coverage counts.
        feeds = [{BEFORE: [a]}, {BEFORE: [replace(a, agency="agency")]}]
        with patch("engine.report.read_feed", side_effect=feeds):
            out = compare_feeds(self.left, self.right, [(BEFORE, BEFORE)])
        assert_partition(self, out)
        self.assertEqual(out["counts"], {"review": 2})
        self.assertEqual({c["agency"] for c in out["quality"]["cases"]}, {"Agency", "agency"})
