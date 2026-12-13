"""Regression checks for the independently recorded boarding questions."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from validation.fresh import __main__ as study


class FreshRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.raw = study.locked(study.HERE / "first.json", study.FIRST)
        cls.result = json.loads((study.HERE / "result.json").read_bytes())

    def test_locked_inputs_reject_edited_transcripts_and_predictions(self):
        with TemporaryDirectory() as work:
            for name, digest in (("printed", study.KEY), ("first", study.FIRST)):
                p = Path(work) / name
                original = (study.HERE / f"{name}.json").read_bytes().replace(b"\r\n", b"\n")
                p.write_bytes(original.replace(b"\n", b"\r\n"))
                self.assertEqual(study.locked(p, digest), json.loads(original))
                p.write_bytes(original.replace(b"173", b"172", 1))
                with self.assertRaisesRegex(ValueError, "frozen"):
                    study.locked(p, digest)

    def test_old_queries_are_complete_unique_and_exclude_answer_fields(self):
        for group, (_, days, edition, sample, prefix) in study.GROUPS.items():
            items = list(study.labels(self.key, edition))
            results = self.result[group]["cases"]
            self.assertEqual(len(items), 26 if prefix == "P" else 33)
            self.assertEqual(len(items), len({(c["route"], c["from"], c["to"], c["before"]) for c in items}))
            for i, (q, output, c) in enumerate(zip(items, self.raw[group], results, strict=True), 1):
                self.assertEqual((c["id"], c["sample"]), (f"{prefix}{i:02}", sample))
                self.assertEqual({name: c[name] for name in q}, q)
                self.assertEqual((output["decision"], output["reason"]), (c["decision"], c["reason"]))
                self.assertEqual(set(study.query(q, days)), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})
                self.assertNotIn(c["before"], ("07:46", "07:54", "23:11", "01:06", "03:06"))
                self.assertEqual(c["retained"], prefix == "Q")

    def test_predictor_does_not_read_change_labels_or_later_printed_times(self):
        earlier_only = deepcopy(self.key)
        for grid in earlier_only["grids"].values():
            grid.pop("regular")
        self.assertEqual(list(study.questions(earlier_only, "festival")),
                         list(study.questions(self.key, "festival")))

    def test_terminal_calls_are_not_boardings_and_queries_without_later_options_stay(self):
        reverse = self.key["grids"]["256"]["regular"]["outbound"]
        self.assertEqual(study.departures(reverse, 0), ["16:38", "17:39"])
        self.assertEqual(study.departures(reverse, 1), ["16:50"])
        change = self.result["freshChange"]
        self.assertEqual(sum(c["firstAfter"] is None for c in change["cases"]), 4)
        self.assertEqual(change["scores"]["all"]["firstTotal"], 48)
        self.assertEqual(change["scores"]["all"]["labelled"], 26)

    def test_published_policy_reproduces_every_frozen_prediction(self):
        with TemporaryDirectory() as work:
            replay, _ = study.predict(self.key, Path(work), policy="pre-north")
            self.assertEqual(replay, self.raw)

    def test_changed_prediction_stops_before_scoring(self):
        altered = deepcopy(self.raw)
        altered["freshChange"][0]["decision"] = "warn"
        with patch.object(study, "predict", return_value=(altered, {})), patch.object(study, "score") as score:
            with self.assertRaisesRegex(ValueError, "Prediction drift"):
                study.evaluate(None)
            score.assert_not_called()

    def test_route_denominators_and_unanswered_cases_are_preserved(self):
        for name, expected in (("freshChange", {"173": (12, 0, 14)}),
                               ("freshControl", {"173": (0, 12, 12), "255": (0, 4, 0), "256": (0, 5, 0)})):
            group = self.result[name]
            self.assertEqual(set(group["sources"]), set(expected))
            self.assertEqual(group["scores"], study.batch_scores(group["cases"]))
            for route, counts in expected.items():
                s = group["scores"][route]
                self.assertEqual((s["hit"], s["correctQuiet"], s["missing"]), counts)
                self.assertEqual(s["labelled"], sum(counts))
                self.assertEqual(s["falseWarning"] + s["miss"] + s["held"] + s["disputed"], 0)

    def test_post_scoring_notes_do_not_merge_stops_or_shift_a_minute(self):
        cases = {c["id"]: c for group in study.GROUPS for c in self.result[group]["cases"]}
        missing = {i for i, c in cases.items() if c["outcome"] == "missing"}
        self.assertEqual(missing, {i for i, c in cases.items() if "review" in c})
        self.assertEqual(Counter(cases[i]["reason"] for i in missing), {"unknown_stop": 25, "unavailable": 1})
        self.assertEqual(cases["P19"]["before"], "17:38")
        self.assertEqual(cases["P19"]["review"]["nearby"], [{"at": "17:37", "trip": "22587173010013"}])
        for i in missing - {"P19"}:
            self.assertEqual(cases[i]["review"], {"printed": "Bygatan Tving", "station": "Tving Bygatan",
                                                  "code": "740024914"})
            self.assertIsNone(cases[i]["mapping"])

    def test_tving_review_checks_both_dates_and_rejects_ambiguous_names(self):
        report = {"rows": [{"route": "173", **{side: {
            "stopIds": ["740024914", "740011676"], "calls": [["Tving Bygatan"], ["Tving"]]}
            for side in ("before", "after")}}]}
        case = self.result["freshChange"]["cases"][0]
        self.assertEqual(study.review(case, report), case["review"])
        for side in ("before", "after"):
            for name, code in (("Tving Bygatan", "740011676"), ("Other", "740024914")):
                bad = deepcopy(report)
                bad["rows"][0][side]["stopIds"].append(code)
                bad["rows"][0][side]["calls"].append([name])
                with self.assertRaisesRegex(ValueError, "stop identities"):
                    study.review(case, bad)
            bad = deepcopy(report)
            bad["rows"][0][side] = None
            with self.assertRaisesRegex(ValueError, "stop identities"):
                study.review(case, bad)
