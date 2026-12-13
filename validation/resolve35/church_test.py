"""Checks on copies of the dated operator journey evidence."""
from copy import deepcopy
from dataclasses import replace
from datetime import date
import json
from tempfile import TemporaryDirectory
import unittest

from engine.gtfs import read_feed
from validation.holdout26.__main__ import labels, confirm_readings
from . import church as review


class Church(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = review.build()
        cls.cases = cls.report["cases"]
        cls.printed = json.loads((review.STUDY / "printed.json").read_bytes())
        cls.row = (review.HERE / "church_times.txt").read_text().splitlines()[1].split()
        day = date.fromisoformat(review.DATES[0])
        cls.trips = read_feed(review.STUDY / "fixtures" / "blekinge-20261125.zip", {day},
                              {"2"}, agency="Blekingetrafiken")[day]
        first = cls.cases["H306"]["old"]
        cls.legs = [next(t for t in cls.trips if t.trip_id == first[k]) for k in ("incoming", "outgoing")]

    def test_published_review_only_describes_times(self):
        self.assertEqual(self.report, json.loads((review.HERE / "church.json").read_bytes()))
        self.assertEqual(len(self.cases), 32)
        old = [c["old"] for c in self.cases.values()]
        later = [c["later"] for c in self.cases.values() if c["later"]]
        self.assertEqual({r["page"] for r in old}, set(range(25, 37)))
        self.assertEqual({r["page"] for r in later}, set(range(42, 46)))
        self.assertEqual((len(later), len({r["origin"] for r in later})), (31, 16))
        self.assertIsNone(self.cases["H337"]["later"])
        self.assertEqual(self.cases["H337"]["old"]["destination"], "23:04")
        self.assertEqual(self.cases["H306"]["later"]["origin"], "07:21")
        for r in old + later:
            self.assertTrue(r["agreement"])
            self.assertNotEqual(r["incoming"], r["outgoing"])
            self.assertEqual(set(r) - {"transcribedDestination"}, {"page", "date", "start", "origin",
                            "boundary", "destination", "agreement", "incoming", "outgoing"})

    def test_arrival_erratum_changes_no_original_question_or_label(self):
        changes = [k for k, v in self.cases.items() if "transcribedDestination" in v["old"]]
        self.assertEqual(changes, ["H331"])
        record = self.cases["H331"]["old"]
        self.assertEqual([record[k] for k in ("origin", "transcribedDestination", "destination")],
                         ["18:50", "19:03", "19:04"])
        corrected = deepcopy(self.printed)
        grid = corrected["groups"]["january"]["2"]["old"]["reverse"]
        original = "18:38 18:43 18:50 19:03"
        column = next(p["columns"] for p in grid if original in p["columns"])
        column[column.index(original)] = "18:38 18:43 18:50 19:04"
        expected = [q for g in self.printed["groups"].values() for q in labels(g)]
        self.assertEqual(len(expected), 388)
        self.assertEqual(expected, [q for g in corrected["groups"].values() for q in labels(g)])
        confirm_readings(corrected)

    def test_ambiguous_or_missing_connections(self):
        self.assertEqual(review.verify_pair(list(reversed(self.trips)), self.row),
                         tuple(t.trip_id for t in self.legs))
        for t in self.legs:
            with self.assertRaises(ValueError):
                review.verify_pair([x for x in self.trips if x is not t], self.row)
            with self.assertRaises(ValueError):
                review.verify_pair([*self.trips, replace(t, trip_id="other")], self.row)

    def test_same_minute_competing_origin(self):
        incoming = self.legs[0]
        call = incoming.stops[15]
        other = replace(incoming, trip_id="other", stops=(
            replace(call, arrival=call.arrival + 1, departure=call.departure + 1), incoming.stops[16]))
        with self.assertRaises(ValueError):
            review.verify_pair([*self.trips, other], self.row)

    def test_wrong_direction_access_or_timing(self):
        for leg, position, change in (
                (0, 15, {"pickup": False}), (1, 3, {"dropoff": False}),
                (0, 24, {"dropoff": False}), (1, 0, {"pickup": False}),
                (0, 11, {"name": "Sjukhuset"}), (1, 2, {"stop_id": "unrelated"}),
                (0, 15, {"exact": False}), (1, 3, {"arrival": None}),
                (1, 4, {"stop_id": "another church"}), (1, 1, {"arrival": 0, "departure": 0})):
            with self.subTest(leg=leg, position=position, change=change):
                t = self.legs[leg]
                calls = list(t.stops)
                calls[position] = replace(calls[position], **change)
                edited = replace(t, stops=tuple(calls))
                with self.assertRaises(ValueError):
                    review.verify_pair([edited if x is t else x for x in self.trips], self.row)

    def test_each_of_six_printed_times_matters(self):
        for index in range(1, 7):
            row = self.row.copy()
            row[index] = "03:59"
            with self.assertRaises(ValueError):
                review.verify_pair(self.trips, row)

    def test_wrong_pdf_is_rejected_before_extraction(self):
        with TemporaryDirectory() as tmp:
            directory = review.Path(tmp)
            (directory / "03Karlshamn-2-text.pdf").write_bytes(b"unverified")
            with self.assertRaisesRegex(ValueError, "reviewed file"):
                review.verify_pdfs(directory, self.printed["sources"]["03Karlshamn-2"], [])
