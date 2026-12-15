"""Prevent mixing an external operator with the earlier measured results."""
import unittest
from .review import join, read


class Coverage(unittest.TestCase):
    def setUp(self):
        self.data = read()

    def test_denominators(self):
        result = join(**self.data)
        self.assertEqual((result["questions"], result["automatedAnswers"]), (2424, 2215))
        self.assertEqual((result["supported"], result["added"], result["held"]), (2373, 158, 51))
        self.assertFalse(result["passengerAlerts"])
        self.assertEqual(result["unresolved"], 9)
        self.assertEqual(result["external"], {"same": 5, "changed": 37, "held": 3})
        self.assertEqual(result, join(**{**self.data, "recovery": {
            **self.data["recovery"], "cases": self.data["recovery"]["cases"][::-1]}}))

    def test_unknown_dropped_duplicate_and_rescored(self):
        rows = self.data["recovery"]["cases"]
        for invalid in [rows[:-1], [rows[0], *rows[:-1]], [*rows[1:], {"id": "S0001", "answer": "held"}]]:
            with self.assertRaises(ValueError):
                join(**{**self.data, "recovery": {**self.data["recovery"], "cases": invalid}})

    def test_wrong_operator(self):
        next(c for c in self.data["residual"]["cases"] if c["route"] == "240")["scope"] = "original"
        with self.assertRaisesRegex(ValueError, "operator"):
            join(**self.data)

    def test_wrong_answer_or_unknown_reference(self):
        for row in [self.data["recovery"]["cases"][0],
                    next(c for c in self.data["residual"]["cases"] if c["reason"] == "footnote")]:
            old = row["answer"]
            row["answer"] = "changed" if old != "changed" else "same"
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                join(**self.data)
            row["answer"] = old

    def test_never_authorizes_advice(self):
        self.data["residual"]["passengerAlerts"] = True
        with self.assertRaises(ValueError):
            join(**self.data)
