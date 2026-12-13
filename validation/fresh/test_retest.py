"""Verify the Tving ordered calls separately from the boarding-time decisions."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from validation.fresh import __main__ as study, retest
from validation.north.test_retest import calls


class TvingRetest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = study.locked(study.HERE / "result.json", retest.RESULT)
        cls.next = json.loads((study.HERE / "retest.json").read_bytes())

    def test_calendar_and_ordered_calls_without_minutes(self):
        segment = ["740024914", "740011676", "740032070", "740032069", "740032068",
                   "740032067", "740032066", "740032065", "740010377"]
        school = [segment[0], "740032130", *segment[2:]]
        for stamp, day, expected in [("20260730", "20260731", (7, 8, 0)),
                                      ("20261119", "20261120", (5, 7, 1)),
                                      ("20261203", "20261204", (5, 7, 1))]:
            with ZipFile(study.HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                trips, stops = calls(z, day)
            for name, code in [("Tving Bygatan", "740024914"), ("Tving", "740011676"),
                               ("Fridlevstad", "740010377")]:
                self.assertEqual([(r["stop_id"], r["stop_name"]) for r in stops
                                  if r["stop_name"].casefold() == name.casefold() or r["stop_id"] == code],
                                 [(code, name)])
            self.assertFalse(any(r["stop_name"].casefold() == "bygatan tving" for r in stops))
            self.assertEqual(len(trips["173"]), sum(expected))
            for path, count in zip([segment, segment[::-1], school], expected, strict=True):
                matches = [t for t in trips["173"] if all(t.count(i) == 1 for i in path)
                           and t[t.index(path[0]):][:len(path)] == path]
                self.assertEqual(len(matches), count)

    def test_same_queries_without_expected_answers(self):
        with TemporaryDirectory() as work, patch.object(study, "run", wraps=study.run) as run:
            self.assertEqual(retest.evaluate(Path(work)), self.next)
            earlier, later = (call.args[0] for call in run.call_args_list)
            for left, right in zip(earlier, later, strict=True):
                self.assertEqual(left["policy"], "pre-north")
                self.assertEqual(right, {**left, "policy": "current"})
                for q in right["queries"]:
                    self.assertEqual(set(q), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})

    def test_all_questions_remain_and_only_named_cases_change(self):
        for group, n, hits, retained, renamed in [
            ("freshChange", 26, 24, 0, 13), ("freshControl", 33, 0, 33, 12),
        ]:
            old, new = self.first[group], self.next[group]
            self.assertEqual(new["scores"], study.batch_scores(new["cases"]))
            s = new["scores"]["all"]
            self.assertEqual((s["labelled"], s["hit"], s["correctQuiet"]), (n, hits, retained))
            self.assertEqual(s["miss"] + s["falseWarning"] + s["held"] + s["disputed"], 0)
            self.assertEqual(s["decided"] + s["missing"], n)
            updates = [(a, b) for a, b in zip(old["cases"], new["cases"], strict=True) if a != b]
            self.assertEqual(len(updates), renamed)
            for first, revised in updates:
                self.assertEqual(first["reason"], "unknown_stop")
                self.assertEqual(revised["route"], "173")
                self.assertEqual({revised["originId"], revised["destinationId"]}, {"740024914", "740010377"})
                self.assertEqual(revised["mapping"].split(" → "),
                                 [first[side].replace("Bygatan Tving", "Tving Bygatan") for side in ("from", "to")])
        for line in ("255", "256"):
            self.assertEqual(self.first["freshControl"]["scores"][line], self.next["freshControl"]["scores"][line])

    def test_one_journey_has_two_unanswered_minutes(self):
        missing = {c["id"]: c for group in study.GROUPS for c in self.next[group]["cases"] if "review" in c}
        self.assertEqual(set(missing), {"P19", "P25"})
        for case, printed, archived in [("P19", "17:38", "17:37"), ("P25", "17:45", "17:44")]:
            c = missing[case]
            self.assertEqual((c["reason"], c["decision"], c["before"]), ("unavailable", "missing", printed))
            self.assertIsNone(c["oldId"])
            self.assertEqual(c["anchors"], 0)
            self.assertEqual(c["review"], {"nearby": [{"trip": "22587173010013", "at": archived}]})

    def test_rejects_relabelled_questions_school_substitution_and_clock_repair(self):
        for index, field, value in [(0, "before", "05:54"), (0, "originId", "740011676"),
                                    (0, "mapping", "Tving → Fridlevstad"), (18, "outcome", "hit"),
                                    (24, "destinationId", "740032130"), (24, "retained", True)]:
            first = self.first["freshChange"]["cases"][index]
            revised = deepcopy(self.next["freshChange"]["cases"][index])
            revised[field] = value
            with self.assertRaises(ValueError):
                retest.verify_case(first, revised)
