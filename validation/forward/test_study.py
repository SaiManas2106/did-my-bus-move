"""Cross-check every decision against both dated GTFS editions."""
from collections import Counter
from copy import deepcopy
import csv
import io
import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from validation.holiday26.test_study import trips
from validation.holdout26.test_archives import direct, seconds
from . import __main__ as study
from . import prediction
from .retest import retest


def entries(result):
    return [c for g in result["groups"].values() for c in g["cases"]]


class ForwardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = study.evaluate()
        cls.later = retest()
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.files = [study.HERE / "fixtures" / f"blekinge-{s}.zip" for s in study.FILES]

    def test_locked_first_and_retest(self):
        for d, name, decided, hit, quiet in [(self.first, "result", 285, 201, 84),
                                               (self.later, "retest", 458, 331, 127)]:
            study.require_identical(d, json.loads((study.HERE / f"{name}.json").read_bytes()), name)
            study.require_safe(d)
            s = d["summary"]["scores"]
            self.assertEqual((s["labelled"], s["decided"], s["hit"], s["correctQuiet"]), (467, decided, hit, quiet))
            self.assertEqual((s["changed"], s["retained"], s["falseWarning"], s["miss"]), (340, 127, 0, 0))
            self.assertEqual(d["summary"]["targets"]["coverage"], name == "retest")
            self.assertEqual([c["id"] for c in entries(d)], [f"Y{i:03}" for i in range(1, 468)])

    def test_original_scope_is_not_rewritten(self):
        original = self.first["originalScope"]
        self.assertEqual(original, self.later["originalScope"])
        self.assertEqual(original["unsupported"], 444)
        self.assertEqual(original["dates"], self.key["dates"])
        self.assertEqual(original["scores"]["decided"], 19)
        self.assertEqual(original["scores"]["labelled"], 467)
        self.assertFalse(original["targets"]["replay"])
        self.assertEqual(prediction.preflight(self.key, self.files), {"weekend": 232, "holiday": 212})
        for group in ("weekend", "holiday"):
            self.assertEqual(self.first["groups"][group]["dates"], ["2026-12-19", "2026-12-26"])
            self.assertNotEqual(original["dates"][group], self.first["groups"][group]["dates"])

    def test_no_later_readings_in_queries(self):
        no_later = deepcopy(self.key)
        for group in no_later["groups"].values():
            for grid in group.values():
                del grid["later"]
        before = prediction.inputs(no_later)
        self.assertEqual(before, prediction.inputs(self.key))
        for queries in before.values():
            for q in queries:
                self.assertEqual(set(q), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})

    def test_reject_earlier_or_duplicate_questions(self):
        cases = entries(self.first)
        with self.assertRaisesRegex(ValueError, "Earlier"):
            study.check_new([{**cases[0], "from": "Karlskrona centrum", "to": "Bastasjö"}, *cases[1:]])
        with self.assertRaisesRegex(ValueError, "Repeated"):
            study.check_new([cases[1], *cases[1:]])

    def test_both_editions_must_cover_all_selected_dates(self):
        def remove(path, required, **kwargs):
            result = original(path, required, **kwargs)
            if path == self.files[1]:
                result[min(required)] = []
            return result
        original = prediction.read_feed
        with patch.object(prediction, "read_feed", side_effect=remove), self.assertRaisesRegex(ValueError, "lacks"):
            prediction.preflight(self.key, self.files)

    def test_only_the_two_verified_identities_are_affected(self):
        changed = Counter()
        for a, b in zip(entries(self.first), entries(self.later), strict=True):
            if a == b:
                continue
            self.assertEqual((a["decision"], a["reason"]), ("missing", "unknown_stop"))
            self.assertIn(b["decision"], ("warn", "quiet"))
            for k in ("id", "from", "to", "route", "before", "pages", "column", "retained", "firstAfter"):
                self.assertEqual(a[k], b[k])
            changed[b["route"]] += 1
        self.assertEqual(changed, Counter({"3": 116, "6": 53, "153": 4}))
        self.assertEqual(self.later["mapped"], 173)
        self.assertEqual([c["id"] for c in entries(self.later) if c["reason"] == "partial"],
                         [f"Y{i}" for i in range(209, 218)])

    def test_six_stop_ids_names_and_coordinates(self):
        expected = {
            "740031800": ("Karlskrona Amiralen", "56.197291", "15.644462"),
            "740072447": ("Gullberna", "56.193286", "15.631818"),
            "740000663": ("Lyckeby centrum", "56.198687", "15.654735"),
            "740032134": ("Gillabro", "56.256430", "15.512524"),
            "740032136": ("Björkeryd", "56.264512", "15.508282"),
            "740032132": ("Bränteknuva vsk", "56.243859", "15.558846"),
        }
        names = {r[0] for r in expected.values()} | {"Amiralen", "Gillabro Karlskrona"}
        for path in self.files:
            with ZipFile(path) as archive, io.TextIOWrapper(archive.open("stops.txt"), encoding="utf-8-sig") as src:
                rows = [(r["stop_id"], (r["stop_name"], r["stop_lat"], r["stop_lon"]))
                        for r in csv.DictReader(src) if r["stop_id"] in expected or r["stop_name"] in names]
            self.assertCountEqual(rows, expected.items())

    def test_all_issued_decisions_match_raw_active_services(self):
        for g in self.later["groups"].values():
            for line in g["sources"]:
                by_date = {}
                for day in g["dates"]:
                    for path in self.files:
                        routes, records = trips(path, day, g["agency"], line)
                        self.assertEqual(len(routes), {"3": 5, "6": 3, "153": 1, "171": 1}[line])
                        self.assertTrue(records)
                        by_date[path, day] = records
                for c in g["cases"]:
                    if c["route"] != line or c["decision"] not in ("warn", "quiet"):
                        continue
                    at = seconds(c["before"] + ":00")
                    for path in self.files:
                        old, later = [direct(by_date[path, day], c["originId"], c["destinationId"])
                                      for day in g["dates"]]
                        self.assertEqual(len(old[at]), 1, c["id"])
                        self.assertEqual(bool(later[at]), c["retained"], c["id"])
                        self.assertFalse(any(t != at and t // 60 == at // 60 for t in later))
                        if path == self.files[0]:
                            self.assertEqual(old[at], [c["oldId"]])
                        else:
                            self.assertEqual(later[at], [c["newId"]] if c["decision"] == "quiet" else [])

    def test_bad_decisions_fail_even_in_a_subgroup(self):
        for key in ("falseWarning", "miss", "disputedWarnings"):
            bad = deepcopy(self.later)
            bad["byLine"]["153"][key] = 1
            with self.assertRaisesRegex(ValueError, "Incorrect"):
                study.require_safe(bad)
