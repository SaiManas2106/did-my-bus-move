"""An outside service or post-score reading cannot alter the historical scores."""
import json
import unittest

from .followup import DISPUTED, HERE, join, locked


class Synthesis(unittest.TestCase):
    def setUp(self):
        self.first, self.retest = locked()
        self.routes = {c["id"]: g["route"] for g in self.first["groups"] for c in g["cases"]}
        self.expected = json.loads((HERE / "followup.json").read_bytes())
        self.batches = {"early": [], "evening": [], "external": []}
        for c in self.expected["cases"]:
            key = "external" if c["external"] else "evening" if self.routes[c["id"]] == "5" else "early"
            self.batches[key].append(dict(c))

    def result(self):
        return join(self.first, self.retest, self.batches)

    def test_exact_reconciliation_in_any_order(self):
        for rows in self.batches.values():
            rows.reverse()
        review = self.result()
        self.assertEqual(self.expected, review)
        self.assertEqual(review["added"] + review["outsideSupported"] + review["unresolved"], 156)
        self.assertEqual(review["supported"], 1855 + review["added"])
        self.assertEqual(review["questions"], 2011)
        self.assertFalse(review["passengerAlerts"])
        self.assertEqual(self.first["scores"]["answer"]["falseWarnings"], 1)
        self.assertEqual(self.retest["guarded"]["answered"], 723)

    def test_no_operator_substitution(self):
        self.batches["evening"].append(self.batches["external"].pop())
        with self.assertRaisesRegex(ValueError, "scope"):
            self.result()

    def test_adjacent_external_record_cannot_restore_an_exact_minute(self):
        mismatches = [c for c in self.batches["external"] if c["answer"] == "held"]
        self.assertEqual(len(mismatches), 4)
        mismatches[0]["answer"] = "same"
        with self.assertRaisesRegex(ValueError, "external minute"):
            self.result()

    def test_an_omission_cannot_be_filled_with_a_duplicate(self):
        self.batches["early"].pop()
        with self.assertRaisesRegex(ValueError, "Missing review"):
            self.result()
        self.batches["early"].append(self.batches["early"][0])
        with self.assertRaisesRegex(ValueError, "Unexpected review"):
            self.result()

    def test_dispute_cannot_be_cleared_even_if_the_printed_minute_matches(self):
        c = next(c for c in self.batches["evening"] if c["id"] in DISPUTED)
        c["answer"] = "same"
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.result()

    def test_reject_incorrect_or_unexplained_answers(self):
        c = next(c for c in self.batches["evening"] if c["answer"] == "changed")
        c["answer"] = "same"
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            self.result()
        c["reason"] = "  "
        with self.assertRaisesRegex(ValueError, "Missing evidence"):
            self.result()

    def test_reject_previous_answers_and_changed_reference(self):
        self.batches["early"][0]["id"] = "D0001"
        with self.assertRaisesRegex(ValueError, "Unexpected review"):
            self.result()
        self.retest["cases"].reverse()
        with self.assertRaisesRegex(ValueError, "inventories"):
            self.result()
