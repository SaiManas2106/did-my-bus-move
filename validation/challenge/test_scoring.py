import unittest

from .__main__ import score


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.addition = {
            "route": "23", "kind": "added", "before": None,
            "after": {"id": "Q52", "time": 29520, "arrival": 30360},
        }

    def test_duplicates_are_extra_warnings(self):
        metrics, _, extra = score([self.addition, self.addition])
        self.assertEqual(extra.total(), 1)
        self.assertEqual(metrics["correct warnings"], 1)
        self.assertEqual(metrics["incorrect warnings"], 1)

    def test_bad_time_or_invented_predecessor_cannot_receive_credit(self):
        for defect in [{"before": self.addition["after"]},
                       {"after": {**self.addition["after"], "arrival": 30361}}]:
            metrics, _, _ = score([{**self.addition, **defect}])
            self.assertEqual(metrics["incorrect warnings"], 1)
            self.assertEqual(metrics["correct warnings"], 0)
            self.assertEqual(metrics["missed changes"], 8)

    def test_reviewing_a_confirmed_change_counts_as_a_miss(self):
        candidate = {**self.addition, "kind": "review"}
        metrics, _, extra = score([candidate])
        self.assertEqual(metrics["missed changes"], 8)
        self.assertEqual(metrics["candidates withheld"], 1)
        self.assertEqual(metrics["correctly withheld"], 0)
        self.assertEqual(extra.total(), 1)

    def test_reviewing_an_ambiguous_candidate_does_not_count_as_a_change(self):
        candidate = {
            "route": "25", "kind": "review", "before": None,
            "after": {"id": "Q04", "time": 36300, "arrival": 37140},
        }
        metrics, _, extra = score([candidate])
        self.assertFalse(extra)
        self.assertEqual(metrics["correctly withheld"], 1)
        self.assertEqual(metrics["correct warnings"], 0)
