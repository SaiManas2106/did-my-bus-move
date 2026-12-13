"""Check evidence for each change of decision, including the unresolved cases."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import __main__ as study
from . import retest


class Retest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = study.locked(study.HERE / "result.json", retest.ORIGINAL)
        with TemporaryDirectory() as work:
            cls.result = retest.evaluate(Path(work))
        cls.initial, cls.updated = [
            {c["id"]: c for group in map(study.name, study.GROUPS) for c in report[group]["cases"]}
            for report in (cls.original, cls.result)]

    def test_exact_replay_and_zero_false_warnings(self):
        study.require_identical(self.result, json.loads((study.HERE / "retest.json").read_bytes()),
                                "Check the full retest including scores and attached evidence")
        self.assertEqual(list(self.initial), list(self.updated))
        self.assertEqual(len(self.updated), 388)
        s = self.result["summary"]
        self.assertEqual(s["targets"], dict(sample=True, coverage=False, accuracy=True,
                                             falseWarnings=True, replay=True))
        self.assertEqual(s["firstDecided"], 299)
        self.assertEqual(s["additionalDecisions"], dict(unknown_stop=47, no_nearby=6, partial=1, unavailable=0))
        totals = s["scores"]["all"]
        self.assertEqual((totals["decided"], totals["hit"], totals["correctQuiet"]), (353, 242, 111))
        self.assertEqual((totals["changed"], totals["retained"]), (274, 114))
        self.assertEqual((totals["falseWarning"], totals["miss"]), (0, 0))
        self.assertEqual((totals["heldChanged"], totals["missingRetained"]), (32, 3))
        self.assertEqual((totals["firstMatches"], totals["firstTotal"]), (695, 764))

    def test_first_decisions_unchanged_and_gains_disjoint(self):
        counts = Counter()
        for name, old in self.initial.items():
            current = self.updated[name]
            if old["decision"] in ("quiet", "warn"):
                self.assertEqual(current, old)
            else:
                counts[old["reason"], current["decision"]] += 1
        self.assertEqual(counts, {("unknown_stop", "warn"): 11, ("unknown_stop", "quiet"): 36,
                                  ("partial", "warn"): 1, ("partial", "held"): 32,
                                  ("no_nearby", "warn"): 6, ("unavailable", "missing"): 3})

    def test_mapped_and_distant_overlap(self):
        mapped = {k for k, v in self.updated.items() if v["mapping"]}
        distant = {k for k, v in self.updated.items() if v.get("distant")}
        self.assertEqual(len(mapped), 47)
        self.assertEqual(len(distant), 10)
        self.assertEqual(mapped & distant, {"H091", "H092", "H096", "H097"})
        for key in distant:
            c = self.updated[key]
            self.assertEqual(c["reason"], "distant")
            self.assertFalse(c["retained"])
            self.assertEqual(c["distant"]["service"], "saturdayNoNight")
            self.assertIsNone(c["earlier"])
            self.assertIsNone(c["later"])

    def test_unavailable_records_never_supply_an_original_trip(self):
        for key, times in (("H031", [70860]), ("H032", [70860]), ("H045", [58800, 62400, 66000, 69600])):
            c = self.updated[key]
            self.assertEqual((c["decision"], c["reason"], c["anchors"]), ("missing", "unavailable", 0))
            for side in ("before", "after"):
                self.assertEqual([r["at"] for r in c["monday"][side]], times)
            self.assertIsNone(c["oldId"])
            self.assertIsNone(c["newId"])

    def test_meeting_times_do_not_imply_permission_to_stay_aboard(self):
        cases = [self.updated[f"H{i}"] for i in range(306, 338)]
        self.assertEqual({c["decision"] for c in cases}, {"held"})
        self.assertEqual(len({c["throughReview"]["incoming"] for c in cases}), 32)
        self.assertEqual(len({c["throughReview"]["outgoing"] for c in cases}), 32)
        times = [c["throughReview"] for c in cases]
        self.assertEqual(sum(r["arrival"] == r["revisitedAt"] for r in times), 7)
        self.assertTrue(all(r["at"] < r["arrival"] <= r["revisitedAt"] < r["returnsAt"] for r in times))
        self.assertFalse(any(c.get("through") for c in cases))

    def test_reject_corrupt_evidence_or_promotion(self):
        for key, edit in (("H001", {"mapping": None}), ("H001", {"decision": "quiet"}),
                          ("H355", {"decision": "warn"}), ("H091", {"earlier": "18:00"}),
                          ("H066", {"distant": {}}), ("H031", {"decision": "quiet"}),
                          ("H306", {"decision": "warn"}), ("H306", {"throughReview": None}),
                          ("H226", {"competingDirection": None}), ("H001", {"before": "05:15"}),
                          ("H103", {"oldId": "changed"}), ("H045", {"retained": False})):
            with self.subTest(case=key, change=edit), self.assertRaises(ValueError):
                retest.verify_case(self.initial[key], {**self.updated[key], **edit})
