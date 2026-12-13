import json
import unittest

from . import __main__ as study
from . import retest


def entries(result):
    return {c["id"]: c for group in study.GROUPS for c in result[group]["cases"]}


class Retest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = entries(study.locked(study.HERE / "result.json", retest.RESULT))
        cls.report = json.loads((study.HERE / "retest.json").read_bytes())
        cls.revised = entries(cls.report)

    def test_strictly_same_questions_and_no_changes_to_prior_decisions(self):
        self.assertEqual(list(self.first), list(self.revised))
        self.assertEqual(len(self.first), 274)
        for key in self.first:
            retest.verify_case(self.first[key], self.revised[key])
        self.assertEqual(self.report["summary"]["additionalDecisions"],
                         {"unknown_stop": 63, "repeated": 22, "no_nearby": 14})
        self.assertEqual(self.report["summary"]["firstDecided"], 167)
        self.assertEqual(self.report["summary"]["scores"], study.batch_scores(list(self.revised.values())))
        self.assertTrue(all(self.report["summary"]["targets"].values()))

    def test_all_eight_unresolved_cases_are_accounted_for(self):
        unresolved = {k: c["reason"] for k, c in self.revised.items() if c["decision"] in ("held", "missing")}
        self.assertEqual(unresolved, {"L045": "unavailable", **{k: "publication" for k in
                          ("L019", "L020", "L026", "L027", "L033", "L034", "L201")}})

    def rejects(self, key, message, **mutation):
        with self.assertRaisesRegex(ValueError, message):
            retest.verify_case(self.first[key], {**self.revised[key], **mutation})

    def test_changing_a_label_or_sampling_rule_fails(self):
        for field in retest.SCOPE:
            self.rejects("L001", "Question changed", **{field: None})
        self.rejects("L001", "Question changed", retained=1)
        self.rejects("L045", "Unrelated answer", anchors=1)

    def test_wrong_decisions_are_blocked_even_if_aggregate_accuracy_would_pass(self):
        self.rejects("L020", "False warning", decision="warn")
        self.rejects("L207", "False warning", decision="warn")
        self.rejects("L154", "Missed change", decision="quiet")

    def test_missing_evidence_and_unverified_suggestions_fail(self):
        self.rejects("L001", "Stop evidence", destinationId=None)
        self.rejects("L207", "Loop evidence", loop=None)
        self.rejects("L154", "Invalid holiday", later="14:47")
        self.rejects("L154", "Invalid holiday", distant={"departures": []})
        self.rejects("L020", "Unexplained hold", publication={})
