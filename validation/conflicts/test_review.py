"""Verify the frozen questions, raw GTFS calendars and negative controls."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from dataclasses import replace
from datetime import date
import io
import json
import unittest
from zipfile import ZipFile

from . import HERE, INDEPENDENT, ORIGINALS, SAMPLES, directory
from . import __main__ as review
from . import evidence as ev


def rows(z, name):
    with io.TextIOWrapper(z.open(name + ".txt"), encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE / "result.json").read_bytes())
        cls.regional = json.loads((HERE / "regional.json").read_bytes())
        cls.frozen = json.loads((INDEPENDENT / "retest.json").read_bytes())
        cls.cases = {c["id"]: c for c in cls.report["cases"]}
        cls.days = ev.load(directory("20261210") / "blekinge-20261210.zip", date(2026, 12, 10))
        cls.bus = next(t for t in cls.days[ev.START] if t.trip_id == ev.FIRST)

    def test_complete_replay_and_original_scope(self):
        self.assertEqual(self.report, review.review())
        self.assertEqual(set(self.cases), review.EXPECTED)
        self.assertEqual(len(self.report["editions"]), 7)
        self.assertEqual(set(ORIGINALS), set(SAMPLES))
        self.assertEqual(Counter(c["kind"] for c in self.cases.values()),
                         {"school": 1, "boundary": 6, "holiday": 1})
        for case, dates in review.unresolved(self.frozen):
            entry = self.cases[case["id"]]
            self.assertEqual([d["date"] for d in entry["dates"]], dates)
            self.assertEqual(entry["printed"], case["before"])
            self.assertEqual(entry["accessible"].split("#page=")[1], "1" if case["route"] == "682" else "8")
            for i, d in enumerate(entry["dates"]):
                self.assertEqual(d["exact"], case["before"] in d["departures"])
                self.assertEqual(d["conflict"], d["exact"] != d["inGrid"])
                self.assertEqual(d["inGrid"], i == 0 or case["retained"])
                self.assertEqual(d["grid"].split("#page=")[1], str(case["pages"][i]))
                self.assertEqual(set(d["tripIds"]), set(ORIGINALS))
        self.assertEqual(self.frozen["summary"]["scores"]["all"]["decided"], 266)
        missing = deepcopy(self.frozen)
        missing["independentHoliday"]["cases"] = []
        with self.assertRaises(ValueError):
            review.unresolved(missing)

    def test_direct_calendar_and_access_from_every_zip(self):
        # These editions encode service as explicit additions to zeroed weekly patterns.
        # Read the raw rows independently of the engine, including every negative day.
        for stamp in ORIGINALS:
            with ZipFile(directory(stamp) / f"blekinge-{stamp}.zip") as z:
                trips = {t["trip_id"]: t for t in rows(z, "trips")}
                routes = {r["route_id"]: r for r in rows(z, "routes")}
                services = {r["service_id"]: r for r in rows(z, "calendar")}
                exceptions = defaultdict(list)
                for d in rows(z, "calendar_dates"):
                    day = date.fromisoformat(d["date"])
                    if day in ev.DAYS:
                        exceptions[d["service_id"]].append((day.isoformat(), d["exception_type"]))
                calls = defaultdict(list)
                for c in rows(z, "stop_times"):
                    if c["trip_id"] in ev.PATHS:
                        calls[c["trip_id"]].append(c)
                for tid, data in self.report["journeys"].items():
                    service = trips[tid]["service_id"]
                    route = routes[trips[tid]["route_id"]]
                    self.assertEqual((route["agency_id"], route["route_short_name"]), ("258", data["pattern"]["route"]))
                    self.assertEqual({services[service][d] for d in (
                        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")}, {"0"})
                    self.assertEqual(sorted(exceptions[service]), [(d, "1") for d in data["active"]])
                    sequence = sorted(calls[tid], key=lambda c: int(c["stop_sequence"]))
                    self.assertEqual(len(sequence), data["pattern"]["totalCalls"])
                    for stop, call in data["pattern"]["calls"].items():
                        c = sequence[call["position"] - 1]
                        self.assertEqual(c["stop_id"], stop)
                        self.assertEqual(c["arrival_time"], c["departure_time"])
                        self.assertEqual(c["departure_time"], call["time"] + ":00")
                        if call["position"] < len(sequence):
                            self.assertEqual(c["pickup_type"], "0")
                        if call["position"] > 1:
                            self.assertEqual(c["drop_off_type"], "0")

    def test_two_distinct_columns_change_at_the_same_boundary(self):
        for left, right, before, after in [
            ("L019", "L020", "06:22", "06:20"), ("L026", "L027", "06:27", "06:25"),
            ("L033", "L034", "06:35", "06:33"),
        ]:
            for cid in (left, right):
                self.assertEqual(self.cases[cid]["transition"], {"last": "2026-12-11", "first": "2026-12-14",
                                                                 "before": before, "after": after})
                self.assertEqual([d["conflict"] for d in self.cases[cid]["dates"]], [cid == left, cid == right])
        holiday = self.cases["L201"]["dates"]
        self.assertEqual([d["exact"] for d in holiday], [False, False])
        self.assertEqual([d["conflict"] for d in holiday], [True, False])
        self.assertEqual(holiday[1]["departures"], ["09:02"])
        self.assertEqual(len({ids[0] for ids in holiday[1]["tripIds"].values()}), 2)

    def test_term_dates_and_counterexample_do_not_replace_the_printed_minute(self):
        case = self.cases["L045"]
        self.assertEqual(case["transition"], {"last": "2026-12-18", "first": "2026-12-21",
                                              "before": "07:28", "after": "07:32"})
        for day in case["dates"]:
            self.assertEqual(day["departures"], ["06:11", "07:28", "08:37", "09:20"])
            self.assertTrue(day["conflict"])
        self.assertEqual(self.report["journeys"][ev.LOCAL]["active"],
                         [f"2026-12-{n}" for n in (21, 22, 23, 28, 29, 30)] +
                         [f"2027-01-{n:02}" for n in (4, 5, 7, 8)])
        self.assertIn("2027-01-11", self.report["journeys"][ev.THROUGH]["active"])
        self.assertTrue(all("07:28" in d for d in self.report["school"]["studyDayDepartures"].values()))

    def test_nearby_wrong_way_and_restricted_calls_are_excluded(self):
        bus = self.bus
        find = lambda trips: ev.departures(trips, "630", ev.PUKAVIK, ev.KYLINGE)
        self.assertEqual(find([bus]), [("06:22", ev.FIRST)])
        self.assertEqual(ev.departures([bus], "630", ev.KYLINGE, ev.PUKAVIK), [])
        self.assertEqual(find([replace(bus, route="600")]), [])
        for key, patch in [(ev.PUKAVIK, {"pickup": False}), (ev.KYLINGE, {"dropoff": False})]:
            stops = tuple(replace(s, **patch) if s.stop_id == key else s for s in bus.stops)
            self.assertEqual(find([replace(bus, stops=stops)]), [])
        with self.assertRaises(ValueError):
            find([bus, replace(bus, trip_id="duplicate")])

    def test_refuse_estimates_ambiguities_and_rounded_minutes(self):
        bus = self.bus
        for patch in ({"exact": False}, {"departure": 22921, "arrival": 22921}, {"arrival": 22860},
                      {"name": "S Kylinge"}, {"stop_id": "unverified"}):
            stops = tuple(replace(s, **patch) if s.stop_id == ev.PUKAVIK else s for s in bus.stops)
            with self.assertRaises(ValueError):
                ev.trace(replace(bus, stops=stops))
        with self.assertRaises(ValueError):
            ev.trace(replace(bus, stops=bus.stops[::-1]))
        with self.assertRaises(ValueError):
            ev.trace(replace(bus, stops=bus.stops + bus.stops))

    def test_refuse_missing_or_overlapping_service_and_regional_drift(self):
        for trips in ([t for t in self.days[ev.START] if t.trip_id != ev.FIRST], [*self.days[ev.START], self.bus]):
            with self.assertRaises(ValueError):
                ev.calendar({**self.days, ev.START: trips})
        self.assertEqual(self.regional["morningSha256"], ev.morning_digest(self.days))
        for mutation in ("exact", "clock", "calendar"):
            reg = deepcopy(self.regional)
            if mutation == "exact":
                reg["approximate"] = False
            elif mutation == "clock":
                reg["journeys"][ev.LOCAL]["pattern"]["calls"][ev.KYRKHULT]["time"] = "07:28"
            else:
                reg["journeys"][ev.FIRST]["active"].pop()
            with self.assertRaises(ValueError):
                ev.check_regional(reg, self.report["journeys"])
