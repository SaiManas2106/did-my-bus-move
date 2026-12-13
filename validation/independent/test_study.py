"""Audit the sample, prediction boundary, evidence and decision denominators."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as study


class IndependentStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.first = study.locked(study.HERE / "first.json", study.FIRST)
        with TemporaryDirectory() as work:
            folder = Path(work)
            cls.result = study.evaluate(folder)
            cls.reports = {g: json.loads((folder / f"{fields[2]}.json").read_bytes())
                           for g, fields in study.GROUPS.items()}
        cls.cases = [c for g in study.GROUPS for c in cls.result[g]["cases"]]

    def test_exact_published_replay(self):
        study.require_identical(self.result, json.loads((study.HERE / "result.json").read_bytes()),
                                "The published scores or evidence changed")
        self.assertEqual(self.result["summary"]["replayed"], 274)
        self.assertEqual(self.result["summary"]["targets"], {
            "sample": True, "coverage": False, "accuracy": True, "falseWarnings": True, "replay": True,
        })

    def test_prediction_drift_aborts_before_scoring(self):
        changed = {**self.first, "independentWeekend": self.first["independentWeekend"][:-1]}
        with patch.object(study, "predict", return_value=(changed, {})), patch.object(study, "score") as score:
            with self.assertRaisesRegex(ValueError, "prediction drift"):
                study.evaluate(None)
            score.assert_not_called()
        with self.assertRaises(ValueError):
            study.require_identical({"flag": True}, {"flag": 1}, "different types")

    def test_original_questions_never_require_later_labels(self):
        for group, (_, days, _, old, _, routes) in study.GROUPS.items():
            grids = self.key["grids"]
            reduced = {"grids": {r: {"stops": grids[r]["stops"], old: grids[r][old]} for r in routes}}
            originals = list(study.questions(reduced, group))
            self.assertEqual(originals, list(study.questions(self.key, group)))
            for q, *_ in originals:
                self.assertEqual(set(q), {"route", "from", "to", "before"})
                self.assertEqual(set(study.query(q, days)), {
                    "agency", "route", "from", "to", "at", "oldDate", "newDate",
                })

    def test_no_duplicates_even_without_dates(self):
        self.assertEqual([c["id"] for c in self.cases], [f"L{i:03}" for i in range(1, 275)])
        self.assertEqual(len({(c["route"], c["from"], c["to"], c["before"]) for c in self.cases}), 274)
        self.assertEqual(self.result["summary"]["uniqueIgnoringDates"], 274)
        self.assertEqual(self.result["summary"]["journeys"], 141)
        expected = {
            "independentChange": ({"630": 39, "682": 20}, 26),
            "independentWeekend": ({"1": 94}, 47),
            "independentHoliday": ({"500": 40, "630": 13}, 33),
            "independentControl": ({"9": 22, "320": 35, "635": 11}, 35),
        }
        for g, (lines, count) in expected.items():
            self.assertEqual(Counter(c["route"] for c in self.result[g]["cases"]), lines)
            self.assertEqual(self.result[g]["journeys"], count)
            self.assertEqual(len(self.first[g]), sum(lines.values()))
            self.assertEqual({row["route"] for row in self.reports[g]["rows"]}, set(lines))

    def test_daytime_calendar_and_amendment(self):
        for g, dates in (("independentWeekend", ["2026-12-12", "2026-12-26"]),
                         ("independentHoliday", ["2026-12-18", "2026-12-25"])):
            self.assertEqual(self.reports[g]["pairs"], [dates])
            self.assertEqual(study.GROUPS[g][4], "sunday")
        notices = self.result["notices"]
        self.assertTrue(notices["holiday"]["nightBuses"])
        self.assertIsNone(notices["weekend"]["nightBuses"])
        weekend = self.result["independentWeekend"]["cases"]
        self.assertEqual({tuple(c["pages"]) for c in weekend}, {(3, 4), (7, 8)})
        self.assertTrue(all("05:00" <= c["before"] < "23:00" for c in self.cases))
        late, = [c for c in weekend if c["before"] == "22:54"]
        self.assertIsNone(late["firstAfter"])
        self.assertEqual(late["later"], "23:26")
        self.assertEqual(late["outcome"], "hit")

    def test_same_line_number_multiple_cities(self):
        starts = {r["before"]["calls"][0][0] for r in self.reports["independentWeekend"]["rows"] if r["before"]}
        self.assertTrue({"Karlskrona centrum", "Sölvesborg Resecentrum", "Ronneby Resecentrum"} <= starts)
        stops = {c[k] for c in self.result["independentWeekend"]["cases"] for k in ("from", "to")}
        self.assertEqual(stops, {"Ronneby resecentrum", "Almvägen", "Kallinge torg"})

    def test_loop_uses_every_twelfth_old_column_and_all_later(self):
        pairs = Counter(c["column"] for c in self.cases if c["route"] == "9")
        self.assertEqual(pairs, {f"9-forward-{i:03}": 2 for i in range(1, 129, 12)})
        full = study.options(self.key["grids"]["9"], "friday", "forward", (0, 1, 2), 0)
        self.assertEqual((len(full), min(full), max(full)), (128, "06:20", "16:55"))
        self.assertEqual({c["reason"] for c in self.cases if c["route"] == "9"}, {"repeated"})

    def test_invalid_and_duplicate_printed_columns(self):
        for calls in (["07:00"], ["07:90 08:02"], ["08:00 08:00"], ["- 09:00"], ["23:45 24:10"],
                      ["07:00 07:10", "07:00 07:11"]):
            grid = {"stops": ["A", "B"], "friday": {"forward": [{"columns": calls, "page": 1}]}}
            with self.subTest(calls=calls), self.assertRaises(ValueError):
                study.options(grid, "friday", "forward", (0, 1), 0)

    def test_school_and_partial_journeys(self):
        printed = [c for c in self.cases if c["route"] == "682"]
        self.assertFalse({"07:10", "07:28"} & {c["before"] for c in printed})
        kyrkhult, = [c for c in printed if c["before"] == "07:32"]
        self.assertEqual((kyrkhult["id"], kyrkhult["reason"]), ("L045", "unavailable"))
        for side in ("before", "after"):
            trips = [r[side] for r in self.reports["independentChange"]["rows"] if r["route"] == "682" and r[side]]
            times = {call[2] for t in trips for call in t["calls"] if call[0] == "Kyrkhult"}
            self.assertNotIn(study.seconds("07:32"), times)
            self.assertIn(study.seconds("07:28"), times)
        part, = [c for c in self.cases if c["route"] == "320" and c["before"] == "07:27"]
        self.assertEqual((part["from"], part["to"]), ("Åryds kyrka", "Hällaryd skola"))
        self.assertEqual(sum(c["column"] == part["column"] for c in self.cases), 1)

    def test_unresolved_names_in_both_archives(self):
        for group, route, printed, candidates in (
            ("independentChange", "630", {"Kylinge", "Jämshög"},
             {"S Kylinge": "740032687", "Kylinge väg 121": "740010864", "Jämshög Bygatan": "740000488"}),
            ("independentHoliday", "630", {"Jämshög"}, {"Jämshög Bygatan": "740000488"}),
            ("independentControl", "320", {"Åryds kyrka"}, {"Åryd kyrka": "740011894"}),
        ):
            for side in ("before", "after"):
                trips = [r[side] for r in self.reports[group]["rows"] if r["route"] == route and r[side]]
                seen = {(call[0], code) for trip in trips
                        for call, code in zip(trip["calls"], trip["stopIds"], strict=True)}
                self.assertFalse(printed & {name for name, _ in seen})
                self.assertEqual({p for p in seen if p[0] in candidates}, set(candidates.items()))
            for c in self.result[group]["cases"]:
                if c["route"] == route and printed & {c["from"], c["to"]}:
                    self.assertEqual(c["reason"], "unknown_stop")

    def test_denominators_include_unresolved_changes(self):
        s = self.result["summary"]["scores"]["all"]
        self.assertEqual((s["labelled"], s["changed"], s["retained"]), (274, 90, 184))
        self.assertEqual((s["decided"], s["hit"], s["correctQuiet"]), (167, 60, 107))
        self.assertEqual((s["miss"], s["falseWarning"]), (0, 0))
        self.assertEqual((s["held"], s["missing"], s["heldChanged"], s["missingChanged"]), (36, 71, 14, 16))
        self.assertEqual((s["firstMatches"], s["firstTotal"]), (404, 545))
        self.assertEqual(Counter(c["reason"] for c in self.cases if c["outcome"] in ("held", "missing")),
                         {"unknown_stop": 70, "unavailable": 1, "repeated": 22, "no_nearby": 14})

    def test_targets_use_exact_integer_thresholds(self):
        exact = {"labelled": 2000, "decided": 1900, "hit": 1000, "correctQuiet": 881, "falseWarning": 0}
        self.assertTrue(all(study.targets(exact, 2000, 2000).values()))
        self.assertFalse(study.targets(exact, 199, 2000)["sample"])
        self.assertFalse(study.targets(exact, 2000, 1999)["replay"])
        for name, override in (("coverage", {"decided": 1899}), ("accuracy", {"correctQuiet": 880}),
                               ("falseWarnings", {"falseWarning": 1}), ("accuracy", {"decided": 0})):
            self.assertFalse(study.targets({**exact, **override}, 2000, 2000)[name])


if __name__ == "__main__":
    unittest.main()
