"""Adversarial checks on the dated line 8 diagnostic."""
from copy import deepcopy
from dataclasses import replace
import json
import unittest

from engine.gtfs import Journey, StopCall
from .eight import AGENCY, OUTPUT, audit, boardings, grids, inspect, pattern


class DatedEight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads(OUTPUT.read_bytes())
        cls.older = cls.saved["november"]
        cls.current = cls.saved["december"]
        cls.grid, = [g for g in grids() if g["route"] == "8"]

    def test_complete_replay_and_limits(self):
        actual = audit(self.older)
        self.assertEqual(self.saved, actual)
        self.assertFalse(actual["passengerAlerts"])
        self.assertEqual(0, actual["scoreChanges"])
        self.assertEqual(["neitherLineInSlice"] * 2, list(actual["excludedSlices"].values()))
        self.assertEqual([24, 23, 23, 23], [g["questions"] for g in actual["pairs"]])
        self.assertEqual([24, 23, 0, 0], [g["originalListedNovember"] for g in actual["pairs"]])
        self.assertEqual([0] * 4, [g["originalListedDecember"] for g in actual["pairs"]])
        self.assertEqual([14] * 4, [g["laterListed"] for g in actual["pairs"]])
        self.assertEqual(37, sum(g["laterUnlisted"] for g in actual["pairs"]))

    def test_neither_nearby_days_nor_line_seven_can_repair_the_gap(self):
        for edit in ("night", "day", "line", "date", "holiday", "stop"):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                data, g = deepcopy(self.current), deepcopy(self.grid)
                if edit == "night":
                    data["paths"]["19"] = [p for p in data["paths"]["19"] if p["line"] != "8"]
                if edit == "day":
                    data["daytimeStarts"]["19"]["8"] = 47
                if edit == "line":
                    next(p for p in data["paths"]["19"] if p["line"] == "7")["line"] = "8"
                if edit == "date":
                    g["dates"][0] = "2027-01-02"
                if edit == "holiday":
                    data["paths"]["26"][0]["starts"].pop()
                if edit == "stop":
                    g["stops"][2] = "Skogsvägen Karlskrona"
                inspect(self.older, data, g)

    def test_repeated_cemetery_calls_are_directional(self):
        day = self.current["paths"]["26"]
        centre, cemetery, hospital = "740023372", "740031831", "740024365"
        self.assertEqual({f"{h:02}:08" for h in range(8, 22)}, boardings(day, centre, cemetery))
        self.assertEqual({f"{h:02}:15" for h in range(8, 22)}, boardings(day, cemetery, hospital))
        self.assertNotIn("08:17", boardings(day, cemetery, hospital))
        self.assertFalse(boardings(self.older["paths"]["19"], cemetery, hospital))
        with self.assertRaises(ValueError):
            boardings(day + day, centre, cemetery)

    def test_earlier_projection_tampering_fails(self):
        changed = deepcopy(self.older)
        changed["paths"]["19"][0]["calls"][1][0] = "other"
        with self.assertRaisesRegex(ValueError, "Earlier path evidence"):
            audit(changed)

    def test_missing_time_restrictions_and_confusable_station_names_are_rejected(self):
        a = StopCall("740031849", "Hästö", 27000, 27000, dropoff=False)
        b = StopCall("740024365", "Sjukhuset huvudentrén", 27300, 27300, pickup=False)
        trip = Journey("sample", "8", "", b.name, (a, b), AGENCY)
        self.assertEqual(5, pattern(trip)[1][1][2])
        for updates in ({"arrival": None}, {"departure": None}, {"exact": False}, {"dropoff": False},
                        {"stop_id": "other"}, {"name": "Sjukhuset huvudentré"},
                        {"arrival": 27301, "departure": 27301}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                pattern(replace(trip, stops=(a, replace(b, **updates))))
