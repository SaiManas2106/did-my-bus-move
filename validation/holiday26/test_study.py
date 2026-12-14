"""Cross-check the published scores directly against the complete line slices."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from . import __main__ as study
from .prediction import batches
from validation.holdout26.test_archives import direct, seconds


def trips(path, day, agency, route):
    key = day.replace("-", "")
    weekday = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[date.fromisoformat(day).weekday()]
    with ZipFile(path) as source:
        def rows(table):
            with io.TextIOWrapper(source.open(table + ".txt"), encoding="utf-8-sig") as file:
                yield from csv.DictReader(file)

        services = {r["service_id"] for r in rows("calendar")
                    if r["start_date"] <= key <= r["end_date"] and r[weekday] == "1"}
        for row in rows("calendar_dates"):
            if row["date"] == key:
                if row["exception_type"] == "1":
                    services.add(row["service_id"])
                else:
                    services.discard(row["service_id"])
        operators = {r["agency_id"] for r in rows("agency") if r["agency_name"] == agency}
        lines = {r["route_id"] for r in rows("routes")
                 if r["route_short_name"] == route and r["agency_id"] in operators}
        ids = {r["trip_id"] for r in rows("trips") if r["route_id"] in lines and r["service_id"] in services}
        calls = defaultdict(list)
        for r in rows("stop_times"):
            if r["trip_id"] in ids:
                calls[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"], seconds(r["arrival_time"]),
                    seconds(r["departure_time"]), r["pickup_type"] == "0", r["drop_off_type"] == "0"))
        for items in calls.values():
            items.sort()
        return lines, calls


class HolidayStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.evaluate()
        cls.entries = [c for group in cls.data["groups"].values() for c in group["cases"]]

    def test_original_engine_and_all_original_predictions(self):
        from .original import run
        key = study.locked(study.HERE / "printed.json", study.KEY)
        frozen = study.locked(study.HERE / "first.json", study.FIRST)
        with TemporaryDirectory() as work:
            jobs, _ = batches(key, Path(work))
            original = dict(zip(jobs, run(list(jobs.values())), strict=True))
        study.require_identical(original, frozen, "Unreproducible first run")

    def test_exact_reproduction_and_targets(self):
        study.require_identical(self.data, json.loads((study.HERE / "result.json").read_bytes()), "Results changed")
        study.require_safe(self.data)
        self.assertEqual(self.data["columns"], 144)
        self.assertEqual([c["id"] for c in self.entries], [f"X{i:03}" for i in range(1,431)])
        for k, expected in (("city", (281,211,70,141,179)), ("originalScope", (430,211,70,141,183)),
                            ("allAgencies", (430,211,70,141,183))):
            s = self.data[k]["scores"]
            self.assertEqual(tuple(s[t] for t in ("labelled", "decided", "hit", "correctQuiet", "retained")), expected)
            self.assertEqual(self.data[k]["targets"], dict(sample=True, coverage=False, accuracy=True,
                                                           falseWarnings=True, replay=True))
            self.assertEqual((s["miss"], s["falseWarning"]), (0,0))
        self.assertEqual(Counter(c["reason"] for c in self.entries),
                         Counter(unknown_stop=196, split=23, retained=141, absent=70))

    def test_blind_inputs_and_operator_isolation(self):
        key = study.locked(study.HERE / "printed.json", study.KEY)
        with TemporaryDirectory() as work:
            inputs, reports = batches(key, Path(work))
        for group, batch in inputs.items():
            for q in batch["queries"]:
                self.assertEqual(set(q), {"agency","from","to","route","oldDate","newDate","at"})
                self.assertEqual(q["agency"], study.REGIONAL if group=="regional" else study.AGENCY)
        self.assertEqual(inputs["otherAgency"]["queries"],
                         [{**q, "agency": study.AGENCY} for q in inputs["regional"]["queries"]])
        self.assertTrue(all(c["decision"] == "held" and c["reason"] == "coverage"
                            for c in study.locked(study.HERE / "first.json", study.FIRST)["otherAgency"]))
        for group, report in reports.items():
            self.assertEqual(report["pairs"], [study.DAYS[group]])

    def test_raw_service_records_support_every_answer(self):
        decisions = 0
        for group, data in self.data["groups"].items():
            route = data["cases"][0]["route"]
            files = [study.HERE / "fixtures" / f"blekinge-{s}.zip" for s in study.FILES]
            archives = [trips(file, day, data["agency"], route) for file,day in zip(files,data["dates"],strict=True)]
            self.assertEqual([len(lines) for lines,_ in archives], [1,1] if group=="regional" else [5,5])
            if group=="regional":
                for file, day in zip(files,data["dates"],strict=True):
                    self.assertFalse(trips(file,day,study.AGENCY,route)[0])
            for c in data["cases"]:
                if c["decision"] not in ("warn", "quiet"):
                    continue
                prev,after = [direct(records,c["originId"],c["destinationId"]) for _,records in archives]
                at = seconds(c["before"] + ":00")
                self.assertEqual(prev[at],[c["oldId"]])
                self.assertEqual(bool(after[at]),c["retained"])
                self.assertEqual(after[at], [c["newId"]] if c["decision"] == "quiet" else [])
                self.assertFalse(any(t!=at and t//60==at//60 for t in after))
                decisions += 1
        self.assertEqual(decisions,211)

    def test_reject_earlier_pairs_and_duplicates(self):
        mutated = [*self.entries]
        with self.assertRaises(ValueError):
            study.check_new([*mutated, mutated[0]])
        mutated[0] = {**mutated[0], "from":"Almvägen", "to":"Kallinge torg"}
        with self.assertRaisesRegex(ValueError, "Earlier"):
            study.check_new(mutated)

    def test_bad_decisions_fail_even_in_a_subgroup(self):
        for field in ("falseWarning","miss","disputedWarnings"):
            changed = deepcopy(self.data)
            changed["groups"]["regional"]["scores"][field] = 1
            with self.assertRaises(ValueError):
                study.require_safe(changed)
