"""Offline checks for the national transfer evidence and extraction rules."""
from datetime import date
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from .transfers import FIELDS, REFERENCE, STAMPS, STOPS, frozen, inspect


HEADER = ",".join(FIELDS)
FEED = "feed_version\n2026-07-15\n"
A, B, C = STOPS


class TransferEvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sweden-20260715.zip"

    def read(self, *rows, feed=FEED, header=HEADER):
        with ZipFile(self.path, "w") as archive:
            archive.writestr("feed_info.txt", feed)
            archive.writestr("transfers.txt", "\n".join([header, *rows]))
        return inspect(self.path, "20260715")

    def test_frozen_sources_and_seconds_match_each_original_rule(self):
        data = frozen()
        self.assertEqual(list(data), list(STAMPS))
        self.assertEqual(len({entry["sha256"] for entry in data.values()}), 4)
        for stamp, total in zip(STAMPS, [161187, 157231, 136603, 134092], strict=True):
            entry = data[stamp]
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(entry["feedVersion"], date.fromisoformat(stamp).isoformat())
            self.assertEqual(entry["counts"], {"2": total})
            expected = {"740032468": 0 if stamp.startswith("202607") else 300,
                        "740017979": 0, "740011106": 180}
            self.assertEqual(entry["minima"], expected)
            self.assertCountEqual(entry["rows"], [
                dict(from_stop_id=stop, to_stop_id=stop, transfer_type="2",
                     min_transfer_time=str(seconds), from_trip_id="", to_trip_id="")
                for stop, seconds in expected.items()
            ])

    def test_edited_seconds_cannot_pass_digest_verification(self):
        raw = REFERENCE.read_bytes().replace(b"\r\n", b"\n")
        copy = self.path.with_suffix(".json")
        copy.write_bytes(raw.replace(b"\n", b"\r\n"))
        self.assertEqual(frozen(copy), frozen())
        copy.write_bytes(raw.replace(b'"180"', b'"181"', 1))
        with self.assertRaisesRegex(ValueError, "Changed national"):
            frozen(copy)

    def test_generic_zero_differs_from_missing_and_trip_specific(self):
        result = self.read(f"{A},{A},2,0,,", f"{B},{B},2,060,001,007", f"{A},{C},2,300,,",
                           "elsewhere,destination,1,,,", "x,y,,,,", header="\ufeff" + HEADER)
        self.assertEqual(result["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(result["counts"], {"2": 3, "1": 1, "0": 1})
        self.assertEqual(result["minima"], {A: 0, B: None, C: None})
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(list(result["rows"][1].values()), [B, B, "2", "060", "001", "007"])

    def test_identical_duplicates_conflicts_and_specific_exceptions_withhold_minimum(self):
        base = f"{A},{A},2,0,,"
        for other in (base, f"{A},{A},2,300,,", f"{A},{A},2,90,,009",
                      f"{A},{A},3,,,", f"{A},{A},4,,003,004", f"{A},{A},5,,003,004"):
            with self.subTest(other=other):
                result = self.read(base, other, f"{B},{B},2,90,,")
                self.assertEqual(result["minima"], {A: None, B: 90, C: None})
                self.assertEqual(len(result["rows"]), 3)

    def test_feed_and_schema_must_be_unambiguous(self):
        for feed in ("", "version\n2026-07-15\n", FEED + "2026-07-15\n", "feed_version\n2026-07-16\n"):
            with self.subTest(feed=feed), self.assertRaises(ValueError):
                self.read(f"{A},{A},2,0,,", feed=feed)
        for header in (HEADER.replace("to_trip_id", "from_trip_id"),
                       HEADER + ",from_route_id", HEADER.replace(",from_trip_id", "")):
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "columns"):
                self.read(header=header)
        with ZipFile(self.path, "w") as archive:
            archive.writestr("feed_info.txt", FEED)
        with self.assertRaisesRegex(ValueError, "transfers.txt"):
            inspect(self.path, "20260715")

    def test_malformed_rows_also_fail_outside_the_three_stops(self):
        for bad in ("a,b,2,0,", "a,b,2,0,,,oops", "a,b,2,,,", "a,b,2,-1,,", "a,b,2,1.5,,",
                    "a,b,2,０,,", "a,b,2, 0,,", "a,b,2,00000000001,,", "a,b,6,,,",
                    "a,,2,120,,", "a,b,4,,005,", "a,b,5,,006,006", "a,b,2,0,0\0a,"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(f"{A},{A},2,0,,", bad)
        with self.assertRaises(ValueError):
            self.read()
