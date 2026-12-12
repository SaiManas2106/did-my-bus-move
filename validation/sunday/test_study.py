"""Audit what went into the Sunday score and verify both directions in the raw rows."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as study


class SundayTests(unittest.TestCase):
    def test_questions_were_distinct_and_on_sundays(self):
        for group, (stamps, days, sample, letter) in study.PAIRS.items():
            items = study.labels(group)
            self.assertEqual(len(items), 26 if group == "change" else 28)
            self.assertTrue(all(date.fromisoformat(d).weekday() == 6 for d in days))
            self.assertTrue(all(x["retained"] == (group == "control") for x in items))
            self.assertTrue(all(x["threshold"] <= x["before"] < "23:00" for x in items))
            self.assertEqual(len({study.boarding(c) for c in items}), len(items))

    def test_policies_receive_identical_unlabelled_requests(self):
        with TemporaryDirectory() as work, patch.object(study, "run", wraps=study.run) as run:
            result = study.evaluate(Path(work))
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                first, second = call.args[0]
                self.assertEqual(first["policy"], "pre-direction")
                self.assertEqual(second, {**first, "policy": "current"})
                for item in first["queries"]:
                    self.assertEqual(set(item), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})
            for name, size, trips, overlap in (("sundayChange", 26, 13, 16), ("sundayControl", 28, 14, 0)):
                section = result[name]
                self.assertEqual((section["journeys"], section["overlap"]), (trips, overlap))
                self.assertEqual(section["scores"]["all"]["labelled"], size)
                self.assertEqual(section["originalScores"]["all"]["labelled"], size)
            change = result["sundayChange"]["cases"]
            changed = [c["id"] for c in change if c["outcome"] != c["originalOutcome"]]
            self.assertEqual(changed, ["U14"])
            case = change[13]
            self.assertEqual((case["before"], case["originalReason"], case["outcome"]), ("06:41", "partial", "hit"))
            report = json.loads((Path(work) / "sunday.json").read_bytes())
            # Independently check the two source trips at 06:41. A printed
            # clock match by itself says nothing about the order of the stops.
            rows = {r["before"]["id"]: r["before"] for r in report["rows"] if r["before"]}
            for key, ahead, expected in (("towards", True, 25200), ("alreadyPassed", False, 22980)):
                t = rows[case["opposite"][key]]
                a = t["stopIds"].index("740024393")
                b = t["stopIds"].index("740001537")
                self.assertEqual(t["calls"][a][2], 24060)
                self.assertTrue(t["calls"][a][3] and t["calls"][a][5])
                self.assertEqual(b > a, ahead)
                self.assertEqual(t["calls"][b][1 if ahead else 2], expected)
                self.assertTrue(t["calls"][b][4 if ahead else 3] and t["calls"][b][5])
