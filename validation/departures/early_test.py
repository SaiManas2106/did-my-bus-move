"""Regressions for the line 2/4 timetable-only review."""
from collections import Counter
from dataclasses import replace
from datetime import date
import json
import unittest
from unittest.mock import patch

from . import early


def altered(trip, index, **changes):
    calls = list(trip.stops)
    calls[index] = replace(calls[index], **changes)
    return replace(trip, stops=tuple(calls))


class EarlierReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = early.review()
        cls.days = {route: early.schedules(route) for route in ("2", "4")}
        cls.questions = {q["id"]: (g["route"], q) for g in early.select(early.grids())[0][1:3]
                         for q in g["questions"]}

    def test_only_holds_and_no_wrong_answers(self):
        before = json.loads((early.HERE / "retest.json").read_bytes())
        pending = {c["id"] for c in before["cases"] if c["answer"] == "held"}
        reference = json.loads((early.HERE / "result.json").read_bytes())
        labels = {c["id"]: c["retained"] for g in reference["groups"] if g["route"] in ("2", "4")
                  for c in g["cases"] if c["id"] in pending}
        self.assertEqual(len(self.rows), 44)
        self.assertEqual({q["id"] for q in self.rows}, set(labels))
        self.assertEqual(Counter(q["answer"] for q in self.rows), {"changed": 35, "same": 1, "held": 8})
        for row in self.rows:
            if row["answer"] != "held":
                self.assertIs(labels[row["id"]], row["answer"] == "same")
        self.assertEqual([r["id"] for r in self.rows if r["answer"] == "same"], ["D1555"])
        self.assertEqual([r["id"] for r in self.rows if r["answer"] == "held"],
                         ["D0962", "D0966", "D0968", "D1426", "D1429", "D1438", "D1452", "D1456"])

    def test_reverse_order_is_identical(self):
        for row in self.rows:
            route, q = self.questions[row["id"]]
            first, second = self.days[route]
            self.assertEqual(early.compare(q, first[::-1], second[::-1]), (row["answer"], row["reason"]))

    def test_incomplete_or_contradictory_evidence_fails(self):
        old = self.days["4"][0]
        trip = next(t for t in old if t.trip_id == "100004000019000001")
        rest = [t for t in old if t is not trip]
        for changed in [[], [rest[0]], [replace(trip, agency="Other")], [replace(trip, route="2")],
                        [altered(trip, 6, stop_id="740011646")], [altered(trip, 6, name="Torskors")],
                        [altered(trip, 6, stop_id="1234")], [altered(trip, 6, pickup=False)],
                        [altered(trip, 16, dropoff=False)], [altered(trip, 7, exact=False)],
                        [altered(trip, 7, arrival=None)], [altered(trip, 8, departure=27001)]]:
            with self.assertRaises(ValueError):
                early.inventory(rest + changed, "4", False)

    def test_duplicate_paths_must_agree_at_intermediate_stops(self):
        old, new = self.days["4"]
        _, q = self.questions["D1484"]
        changed = [altered(t, 7, stop_id="1234") if t.trip_id == "100004000019000001" else t for t in old]
        self.assertEqual(early.compare(q, old, new)[0], "changed")
        self.assertEqual(early.compare(q, changed, new)[0], "held")
        self.assertEqual(early.compare(self.questions["D1452"][1], old, new)[0], "held")

    def test_reverse_trip_with_a_possible_continuation_is_not_proof(self):
        old, new = self.days["2"]
        _, q = self.questions["D1281"]
        reverse = next(t for t in new if t.trip_id == "100002000124000002")
        end = reverse.stops[-1]
        onward = replace(reverse, stops=(replace(end, departure=end.arrival), *reverse.stops))
        self.assertEqual(early.compare(q, old, new)[0], "changed")
        self.assertEqual(early.compare(q, old, [*new, onward])[0], "held")

    def test_same_size_disagreement_between_dates_or_editions_fails(self):
        real = early.read_feed
        for affected, error in [("2026-12-18", "releases"), ("2026-12-27", "comparison days")]:
            def edited(path, *args, **kwargs):
                data = real(path, *args, **kwargs)
                if "20261214" in path.name:
                    d = date.fromisoformat(affected)
                    t, *others = data[d]
                    data[d] = [replace(t, direction="changed"), *others]
                return data

            with patch.object(early, "read_feed", edited), self.assertRaisesRegex(ValueError, error):
                early.schedules("4")
