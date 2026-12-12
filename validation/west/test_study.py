"""Audit the sealed first test, held evidence and isolated retest."""
import csv
from io import TextIOWrapper
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from . import __main__ as study


class TwoRouteTests(unittest.TestCase):
    def test_blind_inputs_and_denominators(self):
        with TemporaryDirectory() as work, patch.object(study, "run", wraps=study.run) as run:
            report = study.evaluate(Path(work))
        self.assertEqual(len(run.call_args_list), 2)
        for job, (group, total, changes, initial, repeated) in zip(run.call_args_list, (
                ("change", 35, 28, (6, 3, 2, 24), (20, 7, 5, 3)),
                ("control", 30, 0, (0, 11, 0, 19), (0, 30, 0, 0))), strict=True):
            left, right = job.args[0]
            self.assertEqual(left["policy"], "pre-west")
            self.assertEqual(right, {**left, "policy": "current"})
            for item in left["queries"]:
                self.assertEqual(set(item), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})
            key = study.locked(group)
            self.assertEqual(len(key), total)
            self.assertEqual(len({(q["route"], q["from"], q["to"], q["before"]) for q in key}), total)
            self.assertEqual(len({(q["route"], q["from"], q["to"]) for q in key}), 8)
            self.assertTrue(all(c["threshold"] <= c["before"] < "23:00" for c in key))
            data = report["west" + group.title()]
            for section, expected in ((data, initial), (data["recheck"], repeated)):
                s = section["scores"]["all"]
                self.assertEqual((s["labelled"], s["changed"], s["retained"]), (total, changes, total-changes))
                self.assertEqual((s["hit"], s["correctQuiet"], s["held"], s["missing"]), expected)
                self.assertEqual((s["falseWarning"], s["miss"], s["disputed"]), (0, 0, 0))
                self.assertEqual(s["firstTotal"], 2*total - sum(c["firstAfter"] is None for c in key))
                self.assertEqual([q["id"] for q in section["cases"]], [q["id"] for q in data["cases"]])
                for c, source in zip(section["cases"], key, strict=True):
                    self.assertEqual({k: c[k] for k in source}, source)
            self.assertEqual(len(data["sources"]), 2)
            if group == "control":
                for a, b in data["sources"].values():
                    self.assertEqual(a, b)

    def test_station_areas_keep_the_same_ids_and_locations(self):
        # The matching rule needs ordered witnesses as well. This separate
        # validation reads coordinates unavailable in browser reports.
        positions = {"740000073": (56.176512, 14.868018), "740000079": (56.049941, 14.582737),
                     "740000385": (56.523998, 14.975528), "740032600": (56.167189, 14.680833)}
        for stamp in study.FILES:
            with ZipFile(study.HERE / "fixtures" / f"blekinge-{stamp}.zip") as data:
                with TextIOWrapper(data.open("stops.txt"), encoding="utf-8-sig") as file:
                    stops = {row["stop_id"]: row for row in csv.DictReader(file)}
            for code, (lat, lon) in positions.items():
                self.assertAlmostEqual(float(stops[code]["stop_lat"]), lat, delta=.00001)
                self.assertAlmostEqual(float(stops[code]["stop_lon"]), lon, delta=.00001)

    def test_conflict_is_a_single_column_and_all_three_questions_stay_unavailable(self):
        result = json.loads((study.HERE / "result.json").read_bytes())
        conflict = study.source_conflict()
        self.assertEqual(conflict, result["conflict"])
        self.assertEqual([c["edition"] for c in conflict["records"]], ["20260714", "20260715", "20260716"])
        for c in conflict["records"]:
            self.assertEqual(c["trip"], "22583350000003")
            self.assertEqual(c["times"], ["06:32", "06:59", "07:12", "07:22"])
        self.assertEqual(conflict["printed"], ["06:42", "07:09", "07:22", "07:32"])
        cases = result["westChange"]["recheck"]["cases"]
        self.assertEqual([c["id"] for c in cases if c["reason"] == "unavailable"], conflict["affected"])
        for c in cases:
            if c["id"] in conflict["affected"]:
                self.assertEqual(c["before"], conflict["printed"][conflict["stops"].index(c["originId"])])
                self.assertIsNone(c["oldId"])
                self.assertEqual(c["decision"], "missing")
        self.assertEqual([c["id"] for c in cases if c["reason"] == "partial"], ["W05", "W17"])
        self.assertEqual([c["id"] for c in cases if c["reason"] == "no_nearby"], ["W07", "W19", "W32"])

    def test_reject_edited_sources_labels_and_predictions(self):
        with TemporaryDirectory() as folder:
            for name in study.KEYS:
                (Path(folder) / (name+".json")).write_bytes(b"[]")
                with self.assertRaisesRegex(ValueError, "frozen"):
                    study.locked(name, Path(folder))
