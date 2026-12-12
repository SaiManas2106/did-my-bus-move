"""Ordinary connections never repair an unconfirmed in-seat ride."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest

from engine.__main__ import write_report
from engine.tests import test_through
from . import connections as c, city_sources, regional
from .other import CITY, MORRUM, STATION
from .test_other import trip


class LinkedJourneyTests(unittest.TestCase):
    def test_three_record_overnight_ride_from_gtfs_to_the_boarding_checker(self):
        source = test_through.ThroughTests()
        self.addCleanup(source.doCleanups)
        source.setUp()
        source.files["trips"] += "r,all,c,,0\n"
        source.files["stop_times"] += ("c,07:36:00,07:36:00,t,1,0,1,1\n"
                                       "c,07:50:00,07:50:00,z,2,1,0,1\n")
        source.files["stop_times"] = source.files["stop_times"].replace("07:", "25:")
        day = test_through.MON.isoformat()
        query = {"agency": "Blekingetrafiken", "route": "5", "from": "Start",
                 "to": "Terminus", "at": 90000, "oldDate": day, "newDate": day}
        inputs = []
        explicit = "b,c,4,,,,,\n"
        for i, tail in enumerate([explicit, "b,c,5,,,,,\n", "", explicit + ",,3,t,t,,,\n"]):
            report = source.compare(test_through.LINK + tail)
            path = source.root / f"report{i}.json"
            write_report(report, path)
            inputs.append({"file": str(path), "queries": [query], "policy": "current"})
        runner = Path(__file__).parents[1] / "boarding" / "run.mjs"
        data = subprocess.run(["node", "--experimental-strip-types", str(runner)],
                              input=json.dumps(inputs).encode(), stdout=subprocess.PIPE,
                              check=True, timeout=30)
        rows = [group[0] for group in json.loads(data.stdout)]
        self.assertEqual([r["decision"] for r in rows], ["quiet", "held", "held", "held"])
        self.assertEqual([(edge["incoming"], edge["outgoing"]) for edge in rows[0]["through"]],
                         [("a", "b"), ("b", "c")] * 2)
        self.assertTrue(all("through" not in r for r in rows[1:]))


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.incoming = ("2", trip("a", MORRUM, CITY, 25440, 26820))
        self.on_time = ("1", trip("b", CITY, STATION, 26820, 27420))
        self.later = ("1", trip("c", CITY, STATION, 27120, 27720))

    def search(self, *others, minimum=300):
        return c.connect([self.incoming, self.on_time, *others], "a", "b", "2", "1",
                         MORRUM, STATION, "07:04", "07:27", minimum)

    def test_select_by_earliest_eligible_pickup_without_using_expected_arrival(self):
        faster = ("1", trip("d", CITY, STATION, 27240, 27600))
        for order in [(self.later, faster), (faster, self.later)]:
            result = self.search(*order)
            self.assertEqual((result["outgoing"], result["waitSeconds"], result["next"], result["arrival"]),
                             ("c", 300, "07:32", "07:42"))
            self.assertNotEqual(result["sameSecond"], result["outgoing"])

    def test_no_instant_or_too_short_change_and_unsupported_lines(self):
        for choices in ([], [("2", self.later[1])], [self.later, ("1", dict(self.later[1], id="d"))],
                        [("1", trip("d", CITY, STATION, 27119, 27720))],
                        [("1", trip("d", CITY, STATION, 34021, 35000))]):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                self.search(*choices)
        for minimum in (0, None, False, -1):
            with self.assertRaises(ValueError):
                self.search(self.later, minimum=minimum)
        self.assertEqual(self.search(("1", trip("d", CITY, STATION, 34020, 35000)))["waitSeconds"], 7200)

    def test_all_four_calls_need_regular_access_and_reliable_times(self):
        for leg, stop, field in [
                (0, 0, 3), (0, 1, 4), (1, 0, 3), (1, 1, 4),
                (0, 0, 5), (0, 1, 5), (1, 0, 5), (1, 1, 5)]:
            source = (self.incoming, self.later)[leg][1]["calls"][stop]
            with self.subTest(leg=leg, stop=stop, field=field), self.assertRaises(ValueError):
                source[field] = False
                try:
                    self.search(self.later)
                finally:
                    source[field] = True

    def test_revisit_after_the_destination_is_harmless_before_it_is_ambiguous(self):
        for i in [1, 2]:
            option = deepcopy(self.later)
            option[1]["calls"].insert(i, ["City Gross", 27420, 27420, True, True, True])
            option[1]["stopIds"].insert(i, CITY)
            if i == 1:
                with self.assertRaises(ValueError):
                    self.search(option)
            else:
                self.assertEqual(self.search(option)["outgoing"], "c")

    def test_regional_confirmation_needs_the_same_platform_and_call_permissions(self):
        item = self.search(self.later)
        def stop(ident, seconds, platform=None):
            return SimpleNamespace(stop_id=ident, source_id=platform, arrival=seconds, departure=seconds,
                                   exact=False, pickup=True, dropoff=True)
        a = stop(regional.DESTINATION["2"], 25440)
        b = stop(city_sources.STATION, 26820, city_sources.PLATFORM)
        d = stop(city_sources.STATION, 27120, city_sources.PLATFORM)
        e = stop(regional.ORIGIN, 27720)
        trips = {"a": SimpleNamespace(route="2", stops=[a, b]), "c": SimpleNamespace(route="1", stops=[d, e])}
        c.check_regional_pair(trips, item)
        for node, attr, value in [(d, "source_id", "another platform"), (b, "dropoff", False),
                                  (e, "arrival", 27721), (a, "pickup", False)]:
            old = getattr(node, attr)
            with self.assertRaises(ValueError):
                setattr(node, attr, value)
                c.check_regional_pair(trips, item)
            setattr(node, attr, old)

    def test_frozen_corpus_keeps_ordinary_alternatives_separate(self):
        data = json.loads(c.REFERENCE.read_bytes())
        self.assertEqual(len(data["cases"]), 17)
        self.assertNotIn("S25", data["cases"])
        rows = [r for group in data["cases"].values() for r in group]
        self.assertEqual(len(rows), 28)
        self.assertEqual([r["departure"] for r in data["cases"]["S07"]], ["06:52", "07:23", "07:53"])
        self.assertEqual(sum(r["waitSeconds"] == r["minimumSeconds"] for r in rows), 1)
        self.assertTrue(all(r["incoming"] != r["outgoing"] != r["sameSecond"] and
                            r["minimumSeconds"] <= r["waitSeconds"] <= 7200 for r in rows))
