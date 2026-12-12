"""Synthetic negative controls for the optional original-file audit."""
from dataclasses import replace
from pathlib import Path
import unittest

from engine.gtfs import Journey, StopCall
from . import city_sources as city, regional


class CitySourcesTests(unittest.TestCase):
    def setUp(self):
        def call(station, minute, platform=None):
            second = 7 * 3600 + minute * 60
            return StopCall(station, "Example", second, second, exact=False, source_id=platform)

        self.start = call(regional.DESTINATION["2"], 4)
        self.at = call(city.STATION, 27, city.PLATFORM)
        self.end = call(regional.ORIGIN, 37)
        self.first = Journey("a", "2", "", "", (self.start, self.at), "Blekinge")
        self.second = Journey("b", "1", "", "", (self.at, self.end), "Blekinge")

    def test_only_one_unscoped_300_second_rule_is_accepted(self):
        rule = dict(from_stop_id=city.CITY, to_stop_id=city.CITY, transfer_type="2",
                    min_transfer_time="300", from_trip_id="", to_trip_id="")
        city.check_minimum([rule])
        for rows in ([], [rule, rule], [dict(rule, min_transfer_time="0")],
                     [dict(rule, transfer_type="1")], [dict(rule, from_trip_id="a")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                city.check_minimum(rows)

    def test_unique_records_are_recovered_without_using_expected_ids_or_arrival(self):
        self.assertEqual(city.observe([self.second, self.first], "07:04"), {
            "departure": "07:04", "junction": "07:27", "arrival": "07:37",
            "incoming": "a", "outgoing": "b",
        })
        for trip in (self.first, self.second):
            with self.subTest(trip=trip), self.assertRaises(ValueError):
                city.observe([self.first, self.second, replace(trip, trip_id="c")], "07:04")

    def test_reject_different_line_platform_time_access_or_timepoint(self):
        for trip in (
            replace(self.second, route="2"), replace(self.second, agency="Other"),
            replace(self.second, stops=(replace(self.at, source_id="other"), self.end)),
            replace(self.second, stops=(replace(self.at, departure=self.at.departure + 1), self.end)),
            replace(self.second, stops=(replace(self.at, pickup=False), self.end)),
            replace(self.second, stops=(self.at, replace(self.end, dropoff=False))),
            replace(self.second, stops=(self.at, replace(self.end, exact=True))),
        ):
            with self.subTest(trip=trip), self.assertRaises(ValueError):
                city.observe([self.first, trip], "07:04")
        for calls in ((replace(self.start, pickup=False), self.at),
                      (self.start, replace(self.at, dropoff=False)), (self.start, self.end, self.at)):
            with self.subTest(calls=calls), self.assertRaises(ValueError):
                city.observe([replace(self.first, stops=calls), self.second], "07:04")

    def test_wrong_archive_is_rejected_before_parsing(self):
        with self.assertRaisesRegex(ValueError, "digest"):
            city.verify_digest(Path(__file__), regional.DIGEST)
