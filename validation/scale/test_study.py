import copy
import json
import unittest
from unittest.mock import patch

from validation.remaining import editions
from . import __main__ as study
from .branch import verified
from . import daytime, hasto, late
from .predict import HERE, grids, minutes, select, sha
from .regional import check


class LargerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = grids()
        cls.first = json.loads((HERE / "predictions.json").read_bytes())
        cls.result = json.loads((HERE / "result.json").read_bytes())

    def test_prior_pairs_and_unavailable_questions_never_disappear(self):
        items, removed, empty = select(self.groups)
        self.assertEqual(removed, [["4", "Rödeby centrum", "Uranvägen", 49]])
        self.assertEqual(len(empty), 17)
        self.assertEqual([sum(map(len, items[:7])), sum(map(len, items[7:]))], [1673, 751])
        self.assertEqual(sum(a["reason"] == "outsideAgency" for batch in self.first for a in batch), 45)
        self.assertEqual(sum(a["reason"] == "emptyDay" for batch in self.first for a in batch), 24)

    def test_selection_is_blind_to_second_date_and_footnote(self):
        cleaned = [{k: v for k, v in g.items() if k not in ("later", "uncertain")} for g in self.groups]
        self.assertEqual(select(cleaned), select(self.groups))

    def test_bad_pair_or_column_is_rejected(self):
        wrong = copy.deepcopy(self.groups[0])
        wrong["pairs"].append(list(wrong["pairs"][0]))
        with self.assertRaises(ValueError):
            select([wrong])
        wrong["old"]["forward"][0]["columns"][0] = "07:00 06:00"
        with self.assertRaises(ValueError):
            minutes(wrong, "old", 0, 1)

    def test_direction_gaps_and_duplicate_minutes(self):
        block = {"page": 2, "columns": ["05:00 - 05:12", "05:00 - 05:15", "23:00 - 23:12"]}
        g = {"stops": ["A", "B", "C"], "old": {"forward": [], "reverse": [block]}}
        self.assertEqual(minutes(g, "old", 0, 2), {})
        self.assertEqual(minutes(g, "old", 2, 1), {})
        self.assertEqual(minutes(g, "old", 2, 0), {"05:00": (2, "reverse", 1)})

    def test_raw_first_score_and_guarded_unknowns(self):
        self.assertEqual(sha(HERE / "predictions.json"), study.FIRST)
        self.assertEqual(sha(HERE / "result.json"), "e9a20b6767ee12e5cd11d9f4a443a507afc24f55b0592ee7a6bb620ca5a50911")
        actual = study.evaluate(self.groups, self.first)
        self.assertEqual(actual, self.result)
        s = actual["scores"]
        self.assertEqual([s[k] for k in ("answered", "confirmed", "detected", "held", "uncertain",
                                          "unverifiedDecisions", "falseWarnings", "falseConfirmations")],
                         [978, 382, 596, 1441, 5, 5, 0, 0])
        self.assertFalse(actual["targets"]["coverage"])
        self.assertFalse(actual["targets"]["noUnverifiedDecisions"])
        self.assertFalse(actual["passengerAlerts"])
        self.assertEqual(actual["pairs"], 68)

    def test_bad_decisions_and_unverified_warnings_never_earn_credit(self):
        rows = [{"retained": r, "decision": d, "reason": "test", "outcome": study.classify(r, d)}
                for r, d in ((True, "warn"), (False, "quiet"), (None, "warn"), (False, "held"))]
        counts = study.totals(rows)
        self.assertEqual(counts["accuracy"], 0)
        self.assertEqual(counts["coverage"], 50)
        self.assertEqual(counts["falseConfirmations"], 1)
        self.assertEqual(counts["falseWarnings"], 1)
        self.assertEqual(counts["unverifiedDecisions"], 1)
        with self.assertRaises(ValueError):
            study.classify(0, "warn")
        with self.assertRaises(ValueError):
            study.classify(False, "other")
        self.assertIsNone(study.totals(rows[-1:])["accuracy"])

    def test_five_disputed_labels_cannot_be_dropped_or_relabelled(self):
        key = copy.deepcopy(self.groups[12])
        key["uncertain"].pop()
        with self.assertRaises(ValueError):
            check([*self.groups[7:12], key, self.groups[13]])
        self.assertEqual(verified(), json.loads((HERE / "branch.json").read_bytes()))

    def test_a_missing_old_answer_fails_replay(self):
        with self.assertRaises(ValueError):
            study.evaluate(self.groups, [self.first[0][1:], *self.first[1:]])

    def test_planner_options_are_positive_evidence_only(self):
        record = json.loads((HERE / "daytime.json").read_bytes())
        daytime.check(record, record["searches"])
        self.assertEqual(len(record["searches"]), 12)
        self.assertEqual(record["journeys"], 47)
        self.assertEqual(set(record["caseIds"]), {c["id"] for c in self.result["groups"][4]["cases"]})
        self.assertFalse(record["passengerAlerts"])
        self.assertEqual(hasto.report()["holds"], 93)
        self.assertEqual(late.report()["originalCasesRemainUncertain"], late.CASES)
        with self.assertRaises(ValueError):
            hasto.check_page("", hasto.SEARCHES[0], hasto.DAYS[0])
        with self.assertRaises(ValueError):
            late.check_search("", late.LATER, 0)

    def test_date_window_and_repeat_visits_cannot_be_substituted(self):
        record = json.loads((HERE / "daytime.json").read_bytes())
        for mutation in ("duplicate", "missing", "laterVisit", "wrongDirection", "changedStation"):
            altered = copy.deepcopy(record["searches"])
            outgoing = next(s for s in altered if s["origin"] == daytime.C)
            trips = outgoing["journeys"]
            if mutation == "duplicate":
                trips.append(trips[0])
            elif mutation == "missing":
                trips.pop()
            elif mutation == "laterVisit":
                calls = trips[0][1]
                calls[1] = daytime.timings(daytime.OUT, calls[0])[9][1]
            elif mutation == "wrongDirection":
                trips[0][0] = "Centrum Långö"
            else:
                outgoing["origin"] = daytime.S
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                daytime.check(record, altered)

    def test_trip_id_direction_or_duplicate_change_requires_review(self):
        key = ("stop", "destination", "12:44")
        for options in ({}, {key: [("12:45", "other")]}, {key: [("12:45", "correct")] * 2}):
            with self.assertRaises(ValueError):
                editions.check(options, key, "12:45", "correct")
        with patch.object(editions, "national", return_value={}):
            with self.assertRaises(ValueError):
                editions.audit()
