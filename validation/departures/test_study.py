"""Adversarial checks on counting, original errors, ambiguous and missing journeys."""
import json
import unittest

from .predict import HERE, grids, select, minutes
from .__main__ import score, stats
from .retest import decisions


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = grids()

    def test_no_reused_pairs_or_missing_controls(self):
        inputs, old, empty = select(self.groups)
        self.assertEqual(len(old), 0)
        self.assertEqual(len(empty), 10)
        self.assertEqual([len(g["questions"]) for g in inputs], [887, 491, 197, 361, 0, 2, 0, 4, 69])
        self.assertEqual([c["id"] for g in inputs for c in g["questions"]],
                         [f"D{i:04}" for i in range(1, 2012)])

    def test_real_call_order_even_when_published_in_the_return_grid(self):
        g = self.groups[3]
        self.assertIn("22:48", minutes(g, "old", 1, 3))
        self.assertEqual(len(minutes(g, "old", 1, 3)), 48)
        self.assertNotIn("22:48", minutes(g, "old", 3, 1))

    def test_reject_bad_orders_and_clocks(self):
        for order, time in [([1, 1], "13:45 14:02"), ([0, 1], "14:02 13:45"),
                            ([0, 1], "13:01 13:01"), ([0, 1], "13:72 14:02")]:
            g = {"stops": ["a", "b"], "old": {"forward": [], "reverse": [
                {"page": 1, "order": order, "columns": [time]}]}}
            with self.assertRaises(ValueError):
                minutes(g, "old", 0, 1)

    def test_preserve_original_error_on_both_runs(self):
        answers = json.loads((HERE / "predictions.json").read_bytes())
        result = score(self.groups, answers)
        for key in ("answer", "trial"):
            self.assertEqual(result["scores"][key]["falseWarnings"], 1)
            self.assertFalse(result["targets"][key]["zeroFalseWarnings"])
            errors = [c["id"] for g in result["groups"] for c in g["cases"]
                      if c[key] == "changed" and c["retained"]]
            self.assertEqual(errors, ["D1921"])

    def test_conflicts_and_research_cannot_change_guarded_answers(self):
        data = json.loads((HERE / "retest.json").read_bytes())
        self.assertFalse(data["passengerAlerts"])
        self.assertEqual(len(data["cases"]), 2011)
        disputed = [c for c in data["cases"] if c["method"] == "dispute"]
        self.assertEqual([c["id"] for c in disputed], ["D1629", "D1721", "D1829", "D1921"])
        for case in disputed:
            self.assertEqual((case["guarded"], case["answer"]), ("held", "held"))
        self.assertEqual(sum(r["method"] == "direction" for r in data["cases"]), 153)
        self.assertEqual(sum(data["methods"].values()), data["review"]["answered"])
        for key in ("guarded", "review"):
            result = data[key]
            self.assertEqual(sum(result["holds"].values()), result["held"])
            self.assertEqual(result["falseWarnings"] + result["falseConfirmations"], 0)
            self.assertEqual(result["answered"] + result["held"], 2011)
        self.assertFalse(data["targets"]["coverage"])

    def test_trial_cannot_override_a_decision_or_reorder_inputs(self):
        answers = json.loads((HERE / "predictions.json").read_bytes())
        q = next(c for c in answers[0] if c["answer"] != "held")
        q["translated"] = ["Not", "Allowed"]
        with self.assertRaisesRegex(ValueError, "bypassed"):
            score(self.groups, answers)
        answers[0].reverse()
        with self.assertRaisesRegex(ValueError, "order changed"):
            score(self.groups, answers)

    def test_unknown_outcome_is_not_a_success(self):
        item = {"retained": None, "answer": "changed", "trial": "held", "reason": "absent", "why": "conflict"}
        self.assertEqual(stats([item])["answer"]["unverifiedDecisions"], 1)
        self.assertEqual(stats([item])["trial"]["answered"], 0)
        for label, wrong in [(False, "same"), (True, "changed"), (None, "changed")]:
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                decisions([({"id": "sample", "retained": label}, {"answer": wrong, "reason": "invalid"})], "answer")
