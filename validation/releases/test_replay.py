"""Regression checks for the December observations and checkpoint behavior."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from monitor.source import InvalidSource, _validate, _version
from monitor.store import Store
from .__main__ import FILES, SERVICE, observation, process, sources


class DecemberTests(unittest.TestCase):
    def test_original_metadata_conflicts_are_not_repaired(self):
        for day, inside in (("20261207", "2026-12-06"), ("20261208", "2026-12-07")):
            path = FILES / f"blekinge-{day}.zip"
            with ZipFile(path) as file:
                self.assertEqual(file.namelist(), ["feed_info.txt"])
                self.assertEqual(_version(file.read("feed_info.txt")), inside)
            with self.assertRaisesRegex(InvalidSource, "version does not match"):
                _validate(path, date.fromisoformat(day))

    def test_only_the_intermediate_minute_moves_among_the_three_checked_stops(self):
        first, second = [observation(FILES / f"blekinge-2026120{d}.zip") for d in (3, 4)]
        self.assertEqual(first["time"], "06:42")
        self.assertEqual(first["arrival"], "06:44")
        self.assertEqual(first["calls"], 42)
        self.assertEqual(second, {**first, "time": "06:41"})

    def test_two_invalid_editions_preserve_last_known_good_bytes_across_restarts(self):
        items = sources()
        self.assertNotIn("20261205", items)
        with TemporaryDirectory() as temp:
            root = Path(temp)
            saved = None
            for day, status in ((6, "baseline"), (7, "held"), (8, "held"), (9, "updated")):
                stamp = f"2026120{day}"
                event = process(root, stamp, items[stamp], SERVICE)
                self.assertEqual(event["status"], status)
                store = Store(root)
                with store.writer() as db:
                    checkpoint = store.baseline(db)
                if day == 6:
                    saved = checkpoint
                elif day in (7, 8):
                    self.assertEqual(checkpoint, saved)
                    self.assertEqual(event["issue"], "invalid")
                    self.assertIsNone(event["time"])
                else:
                    self.assertEqual(checkpoint[0]["sha256"], items[stamp]["sha256"])
                    self.assertEqual(event["time"], "06:41")

    def test_incomplete_earlier_window_cannot_be_accepted_as_new_service(self):
        items = sources()
        with TemporaryDirectory() as temp:
            for stamp in ("20261203", "20261204"):
                event = process(Path(temp), stamp, items[stamp], date(2026, 12, 11))
        self.assertEqual((event["status"], event["issue"], event["baseline"]), ("held", "coverage", "2026-12-03"))
        self.assertEqual(event["diagnostics"], [
            {"kind": "missing", "date": "2026-12-11", "route": "600", "old": 0, "new": 44},
        ])
