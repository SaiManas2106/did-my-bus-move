"""Negative controls for the seven supplementary observations."""
import unittest

from .other import CITY, KUNGSPLAN, MORRUM, RONNEBY, STATION, city_trace, festival_trace


def trip(key, origin, destination, start, end, pickup=True):
    return {"id": key, "stopIds": [origin, destination], "calls": [
        ["City Gross" if origin == CITY else "Start", start, start, pickup, False, True],
        ["City Gross" if destination == CITY else "End", end, end, False, True, True],
    ]}


class OtherEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.a = ("2", trip("a", MORRUM, CITY, 25440, 26820))
        self.b = ("1", trip("b", CITY, STATION, 26820, 27420))
        self.night = ("600", trip("f", RONNEBY, KUNGSPLAN, 85800, 87600, False))
        self.raw = dict(trip_id="f", stop_id=RONNEBY, departure_time="23:50:00", pickup_type="1")

    def test_select_by_departure_only(self):
        self.assertEqual(city_trace([self.b, self.a], "07:04"), {
            "incoming": "a", "outgoing": "b", "departure": "07:04",
            "junction": "07:27", "arrival": "07:37"})

    def test_competing_records_and_other_lines(self):
        for trips in ([self.a], [self.b], [self.a, self.a, self.b],
                      [self.a, self.b, ("2", trip("c", CITY, "elsewhere", 26820, 27000))],
                      [self.a, ("2", self.b[1])]):
            with self.subTest(trips=trips), self.assertRaises(ValueError):
                city_trace(trips, "07:04")

    def test_wrong_time_access_or_order(self):
        for alternative in (trip("b", CITY, STATION, 26821, 27420),
                            trip("b", CITY, STATION, 26820, 27420, False),
                            trip("b", CITY, STATION, 26820, 26700)):
            with self.subTest(alternative=alternative), self.assertRaises(ValueError):
                city_trace([self.a, ("1", alternative)], "07:04")
        self.a[1]["calls"][-1][5] = False
        with self.assertRaises(ValueError):
            city_trace([self.a, self.b], "07:04")

    def test_restricted_pickup_and_next_day(self):
        self.assertEqual(festival_trace([self.night], "23:50", [self.raw]),
                         {"id": "S25", "departure": "23:50", "arrival": "00:20",
                          "trip": "f", "pickupType": 1})
        for rows in ([], [self.raw, self.raw], [dict(self.raw, pickup_type="0")],
                     [dict(self.raw, pickup_type="2")], [dict(self.raw, departure_time="23:51:00")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                festival_trace([self.night], "23:50", rows)

    def test_wrong_service_day_or_inconsistent_access(self):
        for night in (trip("f", RONNEBY, KUNGSPLAN, 85800, 1200, False),
                      trip("f", RONNEBY, KUNGSPLAN, 85800, 87600, True)):
            with self.subTest(night=night), self.assertRaises(ValueError):
                festival_trace([("600", night)], "23:50", [self.raw])
