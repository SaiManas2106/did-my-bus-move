"""Audit the recorded boarding evidence without loading GTFS or rerunning the engine."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from validation.boarding import __main__ as evaluation


# Denominators from the published sampling plans, independent of engine outcomes.
# Each tuple counts changed, retained, disputed and printed first departures.
EXPECTED = {
    "transition": (64, 8, 2, 144),
    "control": (0, 36, 0, 72),
    "holdout": (12, 23, 0, 70),
    "verification": (16, 0, 0, 31),
}


class FrozenEvidenceTests(unittest.TestCase):
    def test_operator_keys_accept_crlf_but_reject_edited_labels(self):
        for name in ("holdout", "confirm"):
            with self.subTest(key=name):
                key = evaluation.new_labels(name)
                raw = (evaluation.HERE / f"{name}.json").read_bytes().replace(b"\r\n", b"\n")
                with patch.object(Path, "read_bytes", return_value=raw.replace(b"\n", b"\r\n")):
                    self.assertEqual(evaluation.new_labels(name), key)
                edited = raw.replace(b'"retained": false', b'"retained": true', 1)
                self.assertNotEqual(json.loads(edited), key)
                with patch.object(Path, "read_bytes", return_value=edited):
                    with self.assertRaises(ValueError):
                        evaluation.new_labels(name)

    def test_independent_route_samples_and_unique_boardings(self):
        self.assertEqual(evaluation.PHASES, tuple(EXPECTED))
        self.assertEqual(evaluation.new_labels(), evaluation.new_labels("holdout"))
        for name, sizes in (("holdout", {"7": 12, "8": 12, "123": 11}), ("confirm", {"122": 6, "154": 10})):
            cases = evaluation.new_labels(name)["cases"]
            self.assertEqual(Counter(c["route"] for c in cases), sizes)
            self.assertEqual(len({(c["route"], c["from"], c["to"], c["before"]) for c in cases}), len(cases))
        cases = evaluation.new_labels("confirm")["cases"]
        self.assertTrue(all(c["retained"] is False for c in cases))
        self.assertEqual([c["route"] for c in cases if c["firstAfter"] is None], ["122"])

    def test_no_later_listing_excludes_one_clock_only(self):
        case = {"route": "122", "before": "21:45", "firstAfter": None, "first": ["21:45", None],
                "retained": False, "decision": "held", "outcome": "held"}
        scores = evaluation.batch_scores([case])
        for summary in (scores["all"], scores["122"]):
            for key in ("labelled", "changed", "held", "heldChanged", "firstMatches", "firstTotal"):
                self.assertEqual(summary[key], 1, key)
            self.assertEqual(summary["decided"], 0)

    def test_result_comparison_preserves_types_and_individual_diagnostics(self):
        reference = {"holdout": {"scores": {"hit": 1}, "cases": [
            {"retained": False, "decision": "warn", "earlier": "06:30"},
        ]}}
        with patch.object(evaluation, "OBSERVED") as path:
            path.read_text.return_value = json.dumps(reference, sort_keys=True, indent=2)
            evaluation.verify_result(reference)
            for field, value in (("retained", 0), ("earlier", None), ("decision", "held")):
                with self.subTest(field=field):
                    edited = json.loads(path.read_text.return_value)
                    edited["holdout"]["cases"][0][field] = value
                    with self.assertRaisesRegex(ValueError, "Boarding results changed"):
                        evaluation.verify_result(edited)


class RecordedResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(evaluation.OBSERVED.read_text(encoding="utf-8"))

    def test_every_case_preserves_the_printed_key_and_service_dates(self):
        key = evaluation.read_key()
        holdout, confirm = (evaluation.new_labels(name) for name in ("holdout", "confirm"))
        self.assertEqual(self.data["keySha256"], evaluation.KEY_SHA256)
        self.assertEqual(self.data["holdoutSha256"], evaluation.HOLDOUT)
        self.assertEqual(self.data["confirmSha256"], evaluation.CONFIRM)
        self.assertEqual(self.data["sources"], {**key["sources"], **holdout["sources"], **confirm["sources"]})
        labels = {"transition": key["cases"], "control": list(evaluation.inputs(key, "control")),
                  "holdout": holdout["cases"], "verification": confirm["cases"]}
        for phase, entries in labels.items():
            with self.subTest(phase=phase):
                group = self.data[phase]
                start = int(phase == "control")
                self.assertEqual(group["dates"], key["dates"][start:start+2])
                stamps = key["snapshots"][start:start+2] if phase in ("transition", "control") else [
                    "20260730", "20260813"]
                self.assertEqual(group["snapshots"], stamps)
                self.assertEqual(len(group["cases"]), len(entries))
                for n, (case, expected) in enumerate(zip(group["cases"], entries, strict=True), 1):
                    self.assertEqual(case["id"], f"{phase[0].upper()}{n:02}")
                    self.assertEqual({k: case[k] for k in expected}, expected)
                    self.assertIs(case["retained"], expected["retained"])

    def test_phase_and_line_counts_include_abstentions_and_exclude_disputes(self):
        for phase, totals in EXPECTED.items():
            group = self.data[phase]
            cases = group["cases"]
            self.assertEqual(group["scores"], evaluation.batch_scores(cases))
            for table, field in (("scores", "outcome"), ("originalScores", "original")):
                scores = group[table]
                self.assertEqual(set(scores), {"all"} | {c["route"] for c in cases})
                metrics = ("changed", "retained", "disputed", "firstTotal")
                self.assertEqual(tuple(scores["all"][k] for k in metrics), totals, phase)
                for route, counts in scores.items():
                    with self.subTest(phase=phase, table=table, route=route):
                        subset = [c for c in cases if route == "all" or c["route"] == route]
                        self.check_counts(counts, subset, field)

    def test_decisions_require_direct_boarding_evidence(self):
        for phase in EXPECTED:
            for case in self.data[phase]["cases"]:
                with self.subTest(case=case["id"]):
                    decision = case["decision"]
                    self.assertIn(decision, ("held", "missing", "warn", "quiet"))
                    if case["split"] is not None:
                        self.assertEqual((decision, case["reason"]), ("held", "split"))
                    if decision in ("warn", "quiet"):
                        self.assertEqual(case["anchors"], 1)
                        self.assertTrue(case["oldId"])
                        self.assertTrue(case["originId"] and case["destinationId"])
                        self.assertNotEqual(case["originId"], case["destinationId"])
                    if decision == "warn":
                        self.assertEqual(case["sameMinute"], 0)
                        self.assertTrue(case["earlier"] or case["later"])
                    if decision == "quiet":
                        self.assertEqual(case["sameMinute"], 1)
                        self.assertTrue(case["newId"])

    def check_counts(self, counts, cases, field):
        raw = Counter(c[field] for c in cases)
        for k in ("hit", "miss", "falseWarning", "correctQuiet", "held", "missing", "disputed"):
            self.assertEqual(counts[k], raw[k], k)
        labelled = [c for c in cases if c["retained"] is not None]
        self.assertEqual(counts["labelled"], len(labelled))
        self.assertEqual(counts["decided"] + counts["held"] + counts["missing"], len(labelled))
        for truth, group, decided in ((False, "Changed", ("hit", "miss")),
                                      (True, "Retained", ("correctQuiet", "falseWarning"))):
            subset = [c for c in labelled if c["retained"] is truth]
            self.assertEqual(counts[group.lower()], len(subset))
            for kind in ("held", "missing"):
                self.assertEqual(counts[kind + group], sum(c[field] == kind for c in subset))
            self.assertEqual(len(subset), sum(raw[k] for k in decided)
                             + counts["held" + group] + counts["missing" + group])
        # A qualified mapping may change the new diagnostic. The original
        # comparison always used the literal printed names.
        def first(c):
            return c.get("literalFirst", c["first"]) if field == "original" else c["first"]

        clocks = [(first(c)[i], c[k]) for c in labelled
                  for i, k in enumerate(("before", "firstAfter")) if c[k] is not None]
        self.assertEqual(counts["firstTotal"], len(clocks))
        self.assertEqual(counts["firstMatches"], sum(a == b for a, b in clocks))
        if field == "outcome":
            self.assertEqual(counts["disputedWarnings"],
                             sum(c["retained"] is None and c["decision"] == "warn" for c in cases))
            for case in cases:
                self.assertEqual(case["outcome"], evaluation.outcome(case["retained"], case["decision"]))

    def test_prior_evidence_survives_the_retest(self):
        # Pin the published first run so a later revision cannot silently replace it.
        raw = (evaluation.HERE / "initial.json").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(sha256(raw).hexdigest(), "0ed0e43a4adfc6e48b36c79c55a2838bf3ee3080999a04382cf58f6ce80a0dec")
        initial = json.loads(raw)
        original = json.loads(evaluation.BASELINE.read_text(encoding="utf-8"))
        self.assertNotIn("verification", initial)
        for phase in ("transition", "control", "holdout"):
            group = self.data[phase]
            self.assertEqual(group["originalScores"], initial[phase]["originalScores"])
            for old, new in zip(initial[phase]["cases"], group["cases"], strict=True):
                for field in ("id", "sample", "original"):
                    self.assertEqual(old[field], new[field], old["id"])
                self.assertEqual(old["first"], new.get("literalFirst", new["first"]), old["id"])
                if new["mapping"]:
                    self.assertIn("literalFirst", new)
            if phase in original:
                self.assertEqual(group["originalScores"], original[phase]["scores"])
                for old, new in zip(original[phase]["cases"], group["cases"], strict=True):
                    self.assertEqual(old["outcome"], new["original"], old["id"])


if __name__ == "__main__":
    unittest.main()
