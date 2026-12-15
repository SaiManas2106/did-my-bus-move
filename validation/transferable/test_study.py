"""Validate the blind inputs, synthetic failure modes and frozen transfer score."""
from collections import Counter
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from validation.departures.predict import grids, minutes, pair, prior_pairs
from .__main__ import HERE, frozen, printed, score, scores, summary
from .predict import check_order, original, run
from .selection import key, sample


def prediction(identifier="U0001", decision="held", previous="held"):
    return {"id": identifier, "previous": previous, "answer": decision, "method": "test", "reason": "sample"}


class Selection(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = grids()
        cls.inputs = original(cls.groups)

    def test_no_reused_pair_or_reverse_of_previous_pair(self):
        past = prior_pairs()
        past.update(key(g, i, j) for g in self.groups for i, j in g["pairs"])
        current, directed, unique = set(), set(), set()
        for g in self.inputs["groups"]:
            for q in g["questions"]:
                current.add(pair({"route": g["route"], **q}))
                signature = g["route"], q["from"], q["to"]
                directed.add(signature)
                unique.add((*signature, q["time"]))
        self.assertEqual(len(past), 203)
        self.assertFalse(past & current)
        self.assertEqual((len(current), len(directed), len(unique)), (62, 103, 1005))
        self.assertEqual(self.inputs["eligible"], 3868)
        self.assertEqual(sum(not q["seenBoarding"] for g in self.inputs["groups"]
                             for q in g["questions"]), 163)

    def test_sampling_includes_endpoints_and_obeys_cap(self):
        for n in range(120):
            minutes = list(range(n))
            chosen = sample(reversed(minutes))
            self.assertEqual(len(set(chosen)), min(12, n))
            self.assertEqual(chosen, sorted(chosen))
            if n <= 12:
                self.assertEqual(chosen, minutes)
            else:
                self.assertEqual((chosen[0], chosen[-1]), (0, n-1))
                gaps = [b-a for a, b in zip(chosen, chosen[1:])]
                self.assertLessEqual(max(gaps) - min(gaps), 1)

    def test_no_later_readings_or_sample_metadata_reach_predictor(self):
        groups = [{k: v for k, v in g.items() if k != "later"} for g in self.groups]
        inputs = original(groups)
        with patch("validation.transferable.predict.predict") as predictor:
            predictor.return_value = [[prediction(q["id"]) for q in g["questions"]] for g in inputs["groups"]]
            run(inputs)
        for g in predictor.call_args.args[0]:
            self.assertEqual(set(g), {"route", "dates", "questions"})
            for q in g["questions"]:
                self.assertEqual(set(q), {"id", "from", "to", "time"})

    def test_cannot_drop_reorder_or_add_a_label_to_predictions(self):
        inputs = {"groups": [{"route": "1", "questions": [{"id": "U0001"}, {"id": "U0002"}]}]}
        a, b = prediction(), prediction("U0002")
        for invalid in [[a], [b, a], [dict(a, retained=True), b], [a, a],
                        [a, dict(b, answer="unknown")], [a, dict(b, previous="")]]:
            with self.assertRaises(ValueError):
                check_order(inputs, [invalid])
        inputs["groups"][0]["route"] = "562"
        with self.assertRaisesRegex(ValueError, "Outside operator"):
            check_order(inputs, [[a, dict(b, answer="same")]])


class Scoring(TestCase):
    def setUp(self):
        self.grid = {"stops": ["A", "B", "C"], "route": "5", "dates": ["2026-12-18", "2027-01-01"],
                     "source": {}, "old": {"forward": [], "reverse": [
                         {"page": 2, "order": [1, 0, 2], "columns": ["05:00 05:05 05:10"]}]},
                     "later": {"forward": [{"page": 3, "columns": ["05:05 05:06 -", "- 05:06 05:10"]}],
                               "reverse": [{"page": 4, "columns": ["05:05 05:06 05:10"]}]}}

    def test_the_order_of_calls_matters_and_two_columns_never_join(self):
        earlier = printed(self.grid, "old")
        self.assertIn(("B", "C", "05:00"), earlier)
        self.assertNotIn(("A", "B", "05:05"), earlier)
        later = printed(self.grid, "later")
        self.assertIn(("C", "A", "05:05"), later)
        self.assertNotIn(("A", "C", "05:05"), later)

    def test_ambiguous_clocks_never_prove_absence(self):
        block = self.grid["later"]["forward"][0]
        block["columns"] = ["05:05 05:05 -"]
        self.assertIsNone(printed(self.grid, "later")[("A", "B", "05:05")])
        for invalid in ["05:99 06:00 -", "05:05 04:59 -", "05:05 05:06"]:
            block["columns"] = [invalid]
            with self.assertRaises(ValueError):
                printed(self.grid, "later")
        block["order"] = [1, 1, 2]
        with self.assertRaisesRegex(ValueError, "sequence"):
            printed(self.grid, "later")

    def test_both_errors_holds_and_unknowns_appear_in_scores(self):
        rows = [dict(prediction(decision=answer), retained=retained)
                for answer, retained in [("changed", True), ("same", False), ("held", True), ("changed", None)]]
        current = scores(rows)["answer"]
        self.assertEqual(current["coverage"], 50)
        self.assertEqual(current["accuracy"], 0)
        for field in ("held", "uncertain", "falseWarnings", "falseConfirmations", "unverifiedDecisions"):
            self.assertEqual(current[field], 1)
        self.assertEqual(scores(rows)["previous"]["answered"], 0)

    def test_paired_changes_account_for_withdrawals_and_reversals(self):
        rows = [{"id": f"U{i:04}", "from": a, "to": b, "time": t, "direction": "reverse",
                 "page": 2, "column": 1, "seenBoarding": False}
                for i, (a, b, t) in enumerate(printed(self.grid, "old"), 1)]
        group = {"route": "5", "dates": self.grid["dates"], "questions": rows}
        inputs = {"pairs": 3, "directions": 3, "eligible": 3, "sampled": 3, "groups": [group]}
        predictions = [[prediction("U0001", "changed"), prediction("U0002", "held", "changed"),
                        prediction("U0003", "changed", "same")]]
        result = score([self.grid], inputs, predictions, "digest")
        self.assertEqual([result[k] for k in ("added", "withdrawn", "reversed")], [1, 1, 1])
        self.assertEqual(result["scores"]["answer"]["detected"], 2)
        self.assertEqual(result["scores"]["previous"]["falseConfirmations"], 1)
        self.assertFalse(result["passengerAlerts"])
        self.assertNotIn("cases", summary(result)["groups"][0])
        changed = deepcopy(inputs)
        changed["groups"][0]["questions"][0]["page"] = 9
        with self.assertRaisesRegex(ValueError, "Earlier boarding"):
            score([self.grid], changed, predictions, "digest")


class FirstScore(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = grids()
        predictions, digest = frozen()
        cls.result = score(cls.groups, original(cls.groups), predictions, digest)

    def test_scored_files_and_both_first_runs_stay_fixed(self):
        for name, value in [("result", self.result), ("summary", summary(self.result))]:
            self.assertEqual(value, json.loads((HERE / f"{name}.json").read_bytes()))
        for field, counts in [("previous", (351, 288, 63, 654)), ("answer", (883, 785, 98, 122))]:
            s = self.result["scores"][field]
            self.assertEqual((s["answered"], s["detected"], s["confirmed"], s["held"]), counts)
            self.assertEqual(s["falseWarnings"] + s["falseConfirmations"] + s["unverifiedDecisions"], 0)
            self.assertFalse(self.result["targets"][field]["coverage"])
        self.assertEqual((self.result["added"], self.result["withdrawn"], self.result["reversed"]), (532, 0, 0))
        self.assertFalse(self.result["passengerAlerts"])

    def test_later_labels_agree_with_separate_pair_by_pair_reader(self):
        for grid, group in zip(self.groups, self.result["groups"], strict=True):
            references = {}
            for c in group["cases"]:
                pair_indices = tuple(grid["stops"].index(c[k]) for k in ("from", "to"))
                if pair_indices not in references:
                    references[pair_indices] = minutes(grid, "later", *pair_indices)
                found = references[pair_indices].get(c["time"])
                self.assertIs(c["retained"], found is not None, c["id"])
                self.assertEqual(c["samePage"], found[0] if found else None, c["id"])

    def test_all_unresolved_cases_remain_explicit_and_never_credited(self):
        seen = Counter()
        unique = set()
        new = set()
        for group in self.result["groups"]:
            for c in group["cases"]:
                key = group["route"], group["dates"][0], c["from"], c["time"]
                unique.add(key)
                if not c["seenBoarding"]:
                    new.add(key)
                if c["answer"] == "held":
                    seen[group["route"], c["reason"], c["retained"]] += 1
                else:
                    self.assertIs(c["retained"], c["answer"] == "same", c["id"])
        self.assertEqual((len(unique), len(new)), (511, 84))
        self.assertEqual(seen, {("562", "outsideAgency", True): 102, ("5", "split", False): 11,
                                ("5", "plannerConflict", True): 9})
        for name, expected in [("inside", (903, 883)), ("outside", (102, 0)),
                               ("newBoarding", (163, 162)), ("seenBoarding", (842, 721)),
                               ("holiday", (897, 877)), ("control", (108, 6))]:
            s = self.result["subgroups"][name]["answer"]
            self.assertEqual((s["questions"], s["answered"]), expected)
