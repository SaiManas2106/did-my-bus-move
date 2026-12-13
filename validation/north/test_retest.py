"""Recheck the stop evidence and both score denominators independently."""
from collections import defaultdict
from copy import deepcopy
import csv
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from validation.north import __main__ as study, retest


def calls(source, day):
    """Read agency, calendar and stop IDs directly. Do not select journeys using a time."""
    def rows(name):
        with source.open(name + ".txt") as raw:
            return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")))

    agency, = rows("agency")
    if (agency["agency_id"], agency["agency_name"]) != ("258", "Blekingetrafiken"):
        raise ValueError("Unexpected operator")
    routes = {r["route_id"]: r["route_short_name"] for r in rows("routes")
              if r["agency_id"] == "258" and r["route_type"] == "700"}
    if date.fromisoformat(day).weekday() != 4:
        raise ValueError("Expected a Friday")
    active = {r["service_id"] for r in rows("calendar")
              if r["start_date"] <= day <= r["end_date"] and r["friday"] == "1"}
    for r in rows("calendar_dates"):
        if r["date"] == day:
            (active.add if r["exception_type"] == "1" else active.discard)(r["service_id"])
    stops = defaultdict(list)
    for r in rows("stop_times"):
        stops[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
    journeys = defaultdict(list)
    for trip in rows("trips"):
        if trip["service_id"] in active:
            journeys[routes[trip["route_id"]]].append([stop for _, stop in sorted(stops[trip["trip_id"]])])
    return journeys, rows("stops")


class StationRetest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = study.locked(study.HERE / "result.json", retest.RESULT)
        cls.next = json.loads((study.HERE / "retest.json").read_bytes())

    def test_witnesses_in_archives_independent_of_reader(self):
        south = "000932 051719 051720 051769 000572 051725 051726 051727 051728 051729 031545 000597 031907 " \
                "031906 001062 031901 031900 031899 031898 031897 010723"
        branch = "000771 032048 032047 032045 032044 032043 011168 032039 032038 032037 032036 032035 " \
                 "032034 023361 032033 011462"
        for stamp, day, inbound, outbound in [("20260730", "20260731", 5, 8),
                                               ("20261119", "20261120", 5, 5),
                                               ("20261203", "20261204", 5, 5)]:
            with ZipFile(study.HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                trips, stops = calls(z, day)
            for name, code, lat, lon in [
                ("Brömsebro E22", "740000597", "56.298539" if stamp == "20260730" else "56.298540",
                 "16.001010" if stamp == "20260730" else "16.001013"),
                ("Holmsjö station", "740000771", "56.421736", "15.542441"),
                ("Spjutsbygd", "740011462", "56.311550", "15.594017"),
            ]:
                self.assertEqual([(r["stop_id"], r["stop_name"], r["stop_lat"], r["stop_lon"]) for r in stops
                                  if r["stop_name"].casefold() == name.casefold() or r["stop_id"] == code],
                                 [(code, name, lat, lon)])
            self.assertFalse(any(r["stop_name"].casefold() in {"brömsebro", "holmsjö"} for r in stops))
            for line, ids, expected in [("120", south.split(), 1), ("172", branch.split(), inbound),
                                        ("172", branch.split()[::-1], outbound)]:
                path = ["740" + i for i in ids]
                found = [trip for trip in trips[line] if all(trip.count(stop) == 1 for stop in path)
                         and trip[trip.index(path[0]):][:len(path)] == path]
                self.assertEqual(len(found), expected, (day, ids[0]))

    def test_replay_never_sends_expected_outcomes_and_keeps_all_inputs_fixed(self):
        with TemporaryDirectory() as work, patch.object(study, "run", wraps=study.run) as run:
            self.assertEqual(retest.evaluate(Path(work)), self.next)
            earlier, later = (call.args[0] for call in run.call_args_list)
            for left, right in zip(earlier, later, strict=True):
                self.assertEqual(left["policy"], "pre-north")
                self.assertEqual(right, {**left, "policy": "current"})
                for q in right["queries"]:
                    self.assertEqual(set(q), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})

    def test_retest_preserves_every_original_question_and_unrelated_decision(self):
        for group, n, hits, retained, unresolved in [
            ("northChange", 23, 10, 8, ["N13", "N14", "N15", "N17", "N18"]),
            ("northControl", 24, 0, 23, ["Z18"]),
        ]:
            revised = self.next[group]
            old = self.first[group]["cases"]
            s = revised["scores"]["all"]
            self.assertEqual((s["labelled"], s["hit"], s["correctQuiet"]), (n, hits, retained))
            self.assertEqual(s["miss"] + s["falseWarning"] + s["held"] + s["disputed"], 0)
            self.assertEqual(s["decided"] + s["missing"], n)
            self.assertEqual([r["id"] for r in revised["cases"] if r["outcome"] == "missing"], unresolved)
            updates = [(a, b) for a, b in zip(old, revised["cases"], strict=True) if a != b]
            self.assertEqual(len(updates), 12)
            self.assertEqual(sum(b["route"] == "120" for a, b in updates), 2)
            for a, b in updates:
                self.assertEqual(a["reason"], "unknown_stop")
                self.assertIn(b["outcome"], {"correctQuiet", "hit"})
                self.assertIn(a["review"]["code"], (b["originId"], b["destinationId"]))
                self.assertIn(a["review"]["station"], b["mapping"].split(" → "))
                self.assertNotIn("review", b)

    def test_rejects_relabelled_inputs_wrong_station_and_repaired_conflict(self):
        for index, field, value in [(0, "before", "05:14"), (0, "destinationId", "740000771"),
                                    (2, "destinationId", "740023361"), (2, "mapping", "Spjutsbygd → Holmsjö station"),
                                    (2, "mapping", "Holmsjö skola → Spjutsbygd"), (12, "outcome", "hit")]:
            modified = deepcopy(self.next)
            modified["northChange"]["cases"][index][field] = value
            with self.assertRaises(ValueError):
                retest.compare(self.first, modified)
        modified = deepcopy(self.next)
        modified["northControl"]["cases"].pop()
        with self.assertRaises(ValueError):
            retest.compare(self.first, modified)
