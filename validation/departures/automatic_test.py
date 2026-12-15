"""Independently reconcile the signed comparisons and the evidence shown on screen."""
import json
import unittest

from .automatic import HERE, evaluate, locked, packed
from .inventory import ROUTES


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        self.first, self.prior = locked()
        self.result = json.loads((HERE / "automatic.json").read_bytes())
        self.rows = self.result["cases"]
        self.batches = []
        start = 0
        for g in self.first["groups"]:
            self.batches.append(self.rows[start:start+len(g["cases"])])
            start += len(g["cases"])

    def test_exact_denominators_and_preserved_scores(self):
        self.assertEqual(self.result, evaluate(self.first, self.prior, self.batches))
        self.assertEqual(set(json.loads((HERE / "inventory.json").read_bytes())), set(ROUTES))
        self.assertEqual(self.first["scores"]["answer"]["falseWarnings"], 1)
        self.assertEqual(self.prior["guarded"]["answered"], 723)
        expected = dict(questions=2011, answered=1930, detected=1602, confirmed=328,
                        falseWarnings=0, falseConfirmations=0, held=81)
        for key, count in expected.items():
            self.assertEqual(self.result["summary"][key], count)
        self.assertFalse(self.result["passengerAlerts"])
        self.assertEqual(sum(bool(r["originId"] and r["destinationId"]) for r in self.rows), 1942)
        self.assertTrue(all(r["method"] == "unavailable" or r["originId"] != r["destinationId"]
                            for r in self.rows))
        self.assertEqual(sum(r["previous"] != "held" for r in self.rows), 723)
        self.assertTrue(all(r["previous"] in ("held", r["answer"]) for r in self.rows))

    def test_every_external_and_disputed_record_stays_held(self):
        follow = json.loads((HERE / "followup.json").read_bytes())
        held = {r["id"] for r in follow["cases"] if r["external"] or r["answer"] == "held"}
        self.assertEqual(held, {r["id"] for r in self.rows if r["answer"] == "held"})

    def test_download_is_lossless(self):
        view = packed(self.result)
        self.assertEqual(view, json.loads((HERE / "auto-display.json").read_bytes()))
        self.assertEqual(self.rows, [
            dict(id=f"D{i:04}", **dict(zip(view["fields"], view["table"][code], strict=True)))
            for i, code in enumerate(view["codes"], 1)])
        self.rows.reverse()
        with self.assertRaises(ValueError):
            packed(self.result)

    def test_wrong_decision_is_an_error_not_an_improvement(self):
        for key in ["same", "changed"]:
            r = next(c for c in self.rows if c["answer"] == key)
            r["answer"] = "changed" if key == "same" else "same"
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                evaluate(self.first, self.prior, self.batches)
            r["answer"] = key

    def test_omit_reorder_relabel_or_invent_external_coverage(self):
        row = self.rows[-1]
        row.update(answer="same", method="station", originId="a", destinationId="b")
        with self.assertRaisesRegex(ValueError, "operator"):
            evaluate(self.first, self.prior, self.batches)
        self.batches[0].reverse()
        with self.assertRaisesRegex(ValueError, "baseline"):
            evaluate(self.first, self.prior, self.batches)
