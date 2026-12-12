"""Tests for distributed archive identities and the independent PDF comparison."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from engine.gtfs import Journey, StopCall
from validation.first_departures.__main__ import first, check_times, decision
from validation.integrity import SNAPSHOTS, ROOT, verify


class ArchiveTests(unittest.TestCase):
    def test_published_digests_are_present_in_the_source_records(self):
        for suite, expected in SNAPSHOTS.items():
            reference = "SOURCES.md" if suite == "archive" else "README.md"
            text = (ROOT / suite / reference).read_text(encoding="utf-8")
            for stamp, digest in expected.items():
                with self.subTest(stamp=stamp):
                    self.assertTrue(any(f"blekinge-{stamp}.zip" in line and digest in line
                                        for line in text.splitlines()))
            verify(ROOT / suite / "fixtures", expected)

    def test_missing_and_modified_files_are_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "blekinge-20261210.zip")
            expected = {"20261210": sha256(b"abc").hexdigest()}
            with self.assertRaisesRegex(ValueError, "missing"):
                verify(path.parent, expected)
            path.write_bytes(b"abc")
            verify(path.parent, expected)
            path.write_bytes(b"abd")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                verify(path.parent, expected)


class TimetableTests(unittest.TestCase):
    def trip(self, key, dep, arr, pickup=True, exact=True):
        calls = (StopCall("x", "One", dep, dep, None, None, pickup=pickup, exact=exact),
                 StopCall("y", "Two", arr, arr, None, None))
        return Journey(trip_id=key, agency="A", route="1", direction="0", headsign="Two", stops=calls)

    def test_disagreeing_first_arrivals_cannot_match_by_selecting_only_one(self):
        trips = [self.trip("a", 90000, 90600), self.trip("b", 90000, 90720),
                 self.trip("c", 90100, 90800)]
        found = first(trips, "1", "One", "Two")
        self.assertEqual(len(found), 2)
        self.assertFalse(check_times(found, ("25:00", "25:10"))["agrees"])
        self.assertEqual(decision([], found, found), "ambiguous")
        self.assertTrue(check_times(found[:1], ("25:00", "25:10"))["agrees"])

    def test_unavailable_times_and_wrong_endpoints_stay_unmatched(self):
        trips = [self.trip("a", 120, 180, pickup=False), self.trip("b", 150, 210, exact=False),
                 self.trip("c", 160, 220)]
        self.assertEqual(first(trips, "1", "ONE", "Two"), [(160, 220, "c")])
        self.assertFalse(first(trips, "1", "Two", "One"))
        self.assertFalse(first(trips, "1", "One town", "Two"))
        self.assertFalse(first(trips, "2", "One", "Two"))
