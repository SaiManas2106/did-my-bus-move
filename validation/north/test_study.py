"""Regression checks for the held-out study without changing its decisions."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from validation.north import __main__ as study


class NorthernStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.result = json.loads((study.HERE / "result.json").read_bytes())

    def test_selection_and_freeze(self):
        raw = study.locked(study.HERE / "first.json", study.FIRST)
        for group, (_, days, edition, _, prefix) in study.GROUPS.items():
            items = study.labels(self.key, edition)
            results = self.result[group]["cases"]
            self.assertEqual(len(items), 23 + edition)
            self.assertEqual(len(items), len({(c["route"], c["from"], c["to"], c["before"]) for c in items}))
            for i, (q, output, c) in enumerate(zip(items, raw[group], results, strict=True), 1):
                self.assertEqual(c["id"], f"{prefix}{i:02}")
                self.assertEqual({name: c[name] for name in q}, q)
                self.assertEqual(output["decision"], c["decision"])
                self.assertEqual(output["reason"], c["reason"])
                self.assertEqual(set(study.query(q, days)), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})
                self.assertNotIn(c["before"], ("05:53", "06:03", "23:02", "15:23", "17:21"))
        with TemporaryDirectory() as work:
            for name, digest in (("printed", study.KEY), ("first", study.FIRST)):
                p = Path(work) / name
                p.write_bytes(b"[]")
                with self.assertRaisesRegex(ValueError, "frozen"):
                    study.locked(p, digest)

    def test_terminal_or_skipped_stop_never_counts_as_boarding(self):
        regular = self.key["grids"]["172"]["outbound"][1]
        self.assertIn("17:03", study.departures(regular, 0))
        self.assertNotIn("17:10", study.departures(regular, 0))
        self.assertNotIn("17:21", study.departures(regular, 1))
        for bad in ["06:05 06:00 06:30", "06:05 06:30"]:
            with self.assertRaises(ValueError):
                study.departures({"trips": [bad]}, 0)

    def test_all_questions_count_and_reviews_do_not_create_decisions(self):
        for group, totals in (("northChange", (15, 3, 8, 3, 17)), ("northControl", (0, 0, 24, 11, 13))):
            data = self.result[group]
            s = data["scores"]["all"]
            self.assertEqual(tuple(s[k] for k in ("changed", "hit", "retained", "correctQuiet", "missing")), totals)
            self.assertEqual(s["miss"] + s["falseWarning"] + s["held"], 0)
            self.assertEqual(s["labelled"], s["decided"] + s["missing"])
            self.assertEqual(data["scores"]["120"]["missing"], 2)
            review = {c["id"]: c["review"] for c in data["cases"] if "review" in c}
            self.assertEqual(set(review), {c["id"] for c in data["cases"] if c["outcome"] == "missing"})
            self.assertEqual(Counter(d["station"] for d in review.values() if "station" in d),
                             {"Brömsebro E22": 2, "Holmsjö station": 10})
            self.assertEqual([d["nearby"][0]["at"] for d in review.values() if "nearby" in d],
                             ["08:26", "12:28", "15:28", "18:26", "22:51"] if group == "northChange" else ["17:10"])
