"""Audit what was known, the dated reports and both error denominators."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as study


class NewCorridors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.first = study.locked(study.HERE / "first.json", study.FIRST)
        with TemporaryDirectory() as work:
            folder = Path(work)
            cls.result = study.evaluate(folder)
            cls.reports = {g: json.loads((folder / f"holdout{g}.json").read_bytes()) for g in study.GROUPS}
        cls.cases = {c["id"]: c for g in study.GROUPS for c in cls.result[study.name(g)]["cases"]}

    def test_two_readings_and_raw_predictions(self):
        study.require_identical(self.result, json.loads((study.HERE / "result.json").read_bytes()),
                                "The published scores or evidence changed")
        self.assertEqual(self.result["summary"]["replayed"], 388)
        self.assertEqual(self.result["summary"]["targets"], {
            "sample": True, "coverage": False, "accuracy": True, "falseWarnings": True, "replay": True,
        })
        changed = deepcopy(self.key)
        calls = changed["groups"]["january"]["2"]["old"]["reverse"]
        for table in calls:
            table["columns"] = [c.replace("18:05 18:11", "18:08 18:11") for c in table["columns"]]
        with self.assertRaisesRegex(ValueError, "readings disagree"):
            study.confirm_readings(changed)
        diff = {**self.first, "holdoutEve": self.first["holdoutEve"][:-1]}
        with patch.object(study, "predict", return_value=(diff, {})), patch.object(study, "score") as score:
            with self.assertRaisesRegex(ValueError, "prediction drift"):
                study.evaluate(None)
            score.assert_not_called()
        with self.assertRaises(ValueError):
            study.require_identical({"flag": True}, {"flag": 1}, "different types")

    def test_no_later_labels_in_queries(self):
        for group, days in study.GROUPS.items():
            grids = self.key["groups"][group]
            reduced = {r: {"stops": g["stops"], "old": g["old"]} for r, g in grids.items()}
            originals = list(study.questions(reduced))
            self.assertEqual(originals, list(study.questions(grids)))
            for q, *_ in originals:
                self.assertEqual(set(q), {"route", "from", "to", "before"})
                self.assertEqual(set(study.query(q, days)), {
                    "agency", "route", "from", "to", "at", "oldDate", "newDate",
                })

    def test_unique_and_new_even_without_direction_or_dates(self):
        self.assertEqual(list(self.cases), [f"H{i:03}" for i in range(1, 389)])
        self.assertEqual(len({(c["route"], c["from"], c["to"], c["before"]) for c in self.cases.values()}), 388)

        def pair(c):
            return c["route"], frozenset([c["from"].casefold(), c["to"].casefold()])

        previous = set()
        for path in ("boarding/result", "extension/result", "extension/reconciled", "ronneby/result",
                     "ronneby/direction", "sunday/result", "west/result", "north/result", "fresh/result",
                     "independent/result"):
            data = json.loads((study.HERE.parent / (path + ".json")).read_bytes())
            for group in [data, *data.values()]:
                if isinstance(group, dict):
                    previous.update(pair(c) for c in group.get("cases", []))
        self.assertGreater(len(previous), 30)
        self.assertFalse(previous & {pair(c) for c in self.cases.values()})
        self.assertFalse({"433", "434", "681"} & {r for r, _ in previous})

    def test_counts_dates_and_all_towns(self):
        self.assertEqual(self.result["summary"]["journeys"], 205)
        expected = {
            "weekday": ({"2": 65}, 34, ["2026-12-07", "2026-12-14"]),
            "eve": ({"1": 17, "3": 20}, 27, ["2026-12-17", "2026-12-24"]),
            "january": ({"2": 235}, 105, ["2026-12-16", "2027-01-06"]),
            "control": ({"2": 14, "433": 12, "434": 9, "681": 16}, 39, ["2026-12-02", "2026-12-09"]),
        }
        for g, (lines, count, dates) in expected.items():
            result = self.result[study.name(g)]
            self.assertEqual(Counter(c["route"] for c in result["cases"]), lines)
            self.assertEqual(result["journeys"], count)
            self.assertEqual(len(self.first[study.name(g)]), sum(lines.values()))
            self.assertEqual({row["route"] for row in self.reports[g]["rows"]}, set(lines))
            self.assertEqual(self.reports[g]["pairs"], [dates])
            self.assertEqual(self.reports[g]["quality"]["versions"], ["2026-11-25", "2026-12-09"])
        starts = {r["before"]["calls"][0][0] for r in self.reports["weekday"]["rows"] if r["before"]}
        self.assertTrue({"Karlskrona centrum", "Sölvesborg Resecentrum", "Ronneby Resecentrum",
                         "Karlshamn Resecentrum"} <= starts)

    def test_calendar_window_and_original_column(self):
        notices = self.result["notices"]
        self.assertFalse(notices["eve"]["nightBuses"])
        self.assertEqual(notices["eve"]["pattern"], "saturday")
        self.assertEqual(notices["january"]["pattern"], "sunday")
        self.assertTrue(all("05:00" <= c["before"] < "23:00" for c in self.cases.values()))
        self.assertEqual(sum(c["firstAfter"] is None for c in self.cases.values()), 12)
        self.assertEqual(self.cases["H337"]["before"], "22:50")
        self.assertIsNone(self.cases["H337"]["firstAfter"])
        self.assertEqual(self.cases["H266"]["first"], ["18:05", "18:09"])
        self.assertEqual(self.cases["H001"]["before"], "05:23")
        self.assertFalse(self.cases["H001"]["retained"])
        self.assertEqual(self.cases["H001"]["reason"], "unknown_stop")

    def test_invalid_times_and_duplicate_calls(self):
        for cols in (["07:00"], ["07:90 08:02"], ["08:00 08:00"], ["- 09:00"], ["23:45 24:10"],
                     ["07:00 07:10", "07:00 07:11"]):
            grid = {"stops": ["A", "B"], "old": {"forward": [{"columns": cols, "page": 1}]}}
            with self.subTest(cols=cols), self.assertRaises(ValueError):
                list(study.questions({"2": grid}))

    def test_open_questions_count_towards_denominators(self):
        s = self.result["summary"]["scores"]["all"]
        self.assertEqual((s["labelled"], s["changed"], s["retained"]), (388, 274, 114))
        self.assertEqual((s["decided"], s["hit"], s["correctQuiet"]), (299, 224, 75))
        self.assertEqual((s["miss"], s["falseWarning"]), (0, 0))
        self.assertEqual((s["held"], s["missing"], s["heldChanged"], s["missingChanged"]), (39, 50, 39, 11))
        self.assertEqual((s["firstMatches"], s["firstTotal"]), (605, 764))
        self.assertEqual(Counter(c["reason"] for c in self.cases.values() if c["outcome"] in ("held", "missing")),
                         {"unknown_stop": 47, "unavailable": 3, "partial": 33, "no_nearby": 6})

    def test_single_false_warning_or_missing_class_fails_release(self):
        study.check_release(self.result)
        for override in ({"retained": 0}, {"retained": 388}, {"falseWarning": 1}):
            s = {**self.result["summary"]["scores"]["all"], **override}
            with self.subTest(override=override), self.assertRaises(ValueError):
                study.check_release({"summary": {"scores": {"all": s}}})
