"""Independent checks for the historical trace and its refusal conditions."""
from copy import deepcopy
import json
import unittest

from .__main__ import OBSERVATIONS, compare_regional, selected
from .regional import frozen
from .trace import trace


def trip(key, *points):
    return {"id": key, "time": points[0][1], "arrival": points[-1][1],
            "stopIds": [p[0] for p in points],
            "calls": [[name, time, time, True, True, True] for name, time in points]}


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.a = trip("a", ("start", 3600), ("via", 4200))
        self.b = trip("b", ("via", 4200), ("end", 4800), ("via", 5100))

    def observe(self, *trips):
        return trace(trips, "start", "end", 3600, "via")

    def test_loops_after_destination_are_visible_and_rows_order_independent(self):
        split = self.observe(self.b, self.a)
        self.assertEqual(split, self.observe(self.a, self.b))
        self.assertEqual(split["trips"], ["a", "b"])
        self.assertEqual(split["arrival"], "01:20")
        self.assertTrue(split["revisits"])

    def test_competing_legs_even_to_a_different_destination_block_the_trace(self):
        for other in (trip("branch", ("via", 4200), ("other", 4400)),
                      trip("other", ("another", 3300), ("via", 4200)),
                      trip("second", ("start", 3600), ("via", 4400))):
            with self.assertRaises(ValueError):
                self.observe(self.a, self.b, other)

    def test_missing_legs_return_to_origin_or_repeated_middle_prevent_a_trace(self):
        for other in (trip("1", ("via", 4201), ("end", 4800)),
                      trip("2", ("via", 4200), ("start", 4400), ("end", 4800)),
                      trip("3", ("via", 4200), ("via", 4300), ("end", 4800)),
                      trip("4", ("elsewhere", 4200), ("end", 4800))):
            with self.assertRaises(ValueError):
                self.observe(self.a, other)

    def test_no_access_or_approximate_calls_do_not_support_national_clock_comparisons(self):
        for side, index, col in [(0, 0, 3), (0, 0, 5), (0, 1, 5), (1, 0, 5), (1, 1, 4), (1, 1, 5)]:
            parts = deepcopy([self.a, self.b])
            parts[side]["calls"][index][col] = False
            with self.assertRaises(ValueError):
                self.observe(*parts)

    def test_one_record_requires_the_complete_order(self):
        single = trip("single", ("start", 3600), ("via", 4200), ("end", 4800))
        self.assertEqual(self.observe(single)["trips"], ["single"])
        for calls in [(("via", 3500), ("start", 3600), ("end", 4800)),
                      (("start", 3600), ("end", 4100), ("via", 4200))]:
            with self.assertRaises(ValueError):
                self.observe(trip("wrong", *calls))

    def test_all_held_cases_and_every_disagreement_are_accounted_for(self):
        review = json.loads(OBSERVATIONS.read_bytes())
        _, held, printed = selected()
        cases = review["cases"]
        self.assertEqual(cases.keys(), held.keys())
        self.assertEqual({k for k, c in cases.items() if c["stopTime"]["terminal"]}, {"S12", "S19"})
        self.assertEqual({k for k, c in cases.items() if c["stopTime"]["status"] == "listed"}, {"S07", "S08", "S09"})
        self.assertTrue(all(c["decision"] == "held" for c in cases.values()))
        entries = [(k, entry) for k, c in cases.items() for entry in c["entries"]]
        self.assertEqual(len(entries), 36)
        self.assertEqual({k for k, e in entries if e["arrival"] != e["printedArrival"]}, {"S12"})
        self.assertEqual({k for k, e in entries if e["intermediate"] != e["printedMiddle"]}, {"S21", "S22"})
        self.assertEqual(sum(e["minimumSeconds"] == 0 for k, e in entries), 11)
        self.assertEqual(sum(e["minimumSeconds"] == 180 for k, e in entries), 11)
        self.assertEqual(sum(e["minimumSeconds"] == 300 for k, e in entries), 11)
        for k, case in cases.items():
            self.assertEqual([[e["departure"], e["printedMiddle"], e["printedArrival"], e["page"]]
                              for e in case["entries"]], printed[k])

    def test_no_regional_substitution_when_trip_ids_or_clock_readings_change(self):
        review = json.loads(OBSERVATIONS.read_bytes())["cases"]
        for key, bad in [("trips", ["different"]), ("arrival", "01:42"), ("platform", None)]:
            region = frozen()
            region["cases"]["S07"][1][key] = bad
            with self.assertRaises(ValueError):
                compare_regional(review, region)
