"""Regional audit regression tests run without the private source ZIP."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from engine.gtfs import Journey, StopCall
from .regional import DESTINATION, HERE, NAMES, ORIGIN, REFERENCE, VIA, frozen, inspect, trace


def stop(key, minute, platform=None, **options):
    clock = 3600 * 7 + minute * 60
    return StopCall(key, NAMES[key], clock, clock, source_id=platform, **options)


def trip(key, *calls):
    return Journey(key, "2", "", "", calls, "Blekinge")


class RegionalTraceTests(unittest.TestCase):
    def setUp(self):
        self.origin = stop(ORIGIN, 26, "bus", exact=False)
        self.church = stop(VIA["2"], 59, "east", exact=False)
        self.end = stop(DESTINATION["2"], 64, "platform")
        self.arriving = trip("to", self.origin, self.church)
        self.departing = trip("from", self.church, self.end, stop(VIA["2"], 65, "west"))

    def test_return_loop_after_destination_preserves_first_boundary_and_estimates(self):
        result = trace([self.departing, self.arriving], "2", "07:26")
        self.assertEqual(result["trips"], ["to", "from"])
        self.assertEqual(result["platform"], "east")
        self.assertEqual(result["arrival"], "08:04")
        self.assertEqual(result["boundary"], "07:59")
        self.assertTrue(result["boundaryRevisited"])
        self.assertFalse(result["departureExact"])
        self.assertFalse(result["boundaryDepartureExact"])
        self.assertTrue(result["arrivalExact"])

    def test_direct_trip_records_seconds_without_claiming_a_platform_handoff(self):
        church = replace(self.church, arrival=self.church.arrival - 1)
        result = trace([trip("direct", self.origin, church, self.end)], "2", "07:26")
        self.assertIsNone(result["platform"])
        self.assertEqual(result["trips"], ["direct"])
        self.assertEqual(result["boundary"], "07:58:59")
        self.assertFalse(result["boundaryRevisited"])

    def test_platform_second_operator_and_route_must_match(self):
        for other in (trip("x", replace(self.church, source_id="west"), self.end),
                      trip("x", replace(self.church, departure=self.church.departure + 1), self.end),
                      replace(self.departing, agency="Other"),
                      replace(self.departing, route="1")):
            with self.subTest(other=other), self.assertRaises(ValueError):
                trace([self.arriving, other], "2", "07:26")

    def test_no_guessing_from_parent_station_or_conflicting_names(self):
        no_platform = replace(self.church, source_id=None)
        with self.assertRaises(ValueError):
            trace([trip("a", self.origin, no_platform), trip("b", no_platform, self.end)], "2", "07:26")
        clash = replace(self.church, name="Unrelated")
        with self.assertRaises(ValueError):
            trace([self.arriving, trip("b", clash, self.end)], "2", "07:26")

    def test_competing_departures_and_continuations_are_not_resolved_by_arrival(self):
        for other in (replace(self.arriving, trip_id="other"),
                      trip("other", self.church, stop(DESTINATION["2"], 68))):
            with self.subTest(other=other), self.assertRaises(ValueError):
                trace([self.arriving, self.departing, other], "2", "07:26")

    def test_passenger_access_and_stop_order_are_required(self):
        options = [
            (trip("a", replace(self.origin, pickup=False), self.church), self.departing),
            (self.arriving, trip("b", self.church, replace(self.end, dropoff=False))),
            (self.arriving, trip("b", self.church, self.church, self.end)),
            (self.arriving, trip("b", self.church, self.origin, self.end)),
            (trip("a", self.origin, self.end, self.church),),
            (trip("a", self.origin, self.church, self.end, self.end),),
        ]
        for journeys in options:
            with self.subTest(journeys=journeys), self.assertRaises(ValueError):
                trace(journeys, "2", "07:26")


class RegionalEvidenceTests(unittest.TestCase):
    def test_all_printed_rows_accounted_for_and_no_timepoint_is_promoted(self):
        recorded = frozen()
        self.assertEqual(recorded["source"]["transferCounts"], {"1": 189})
        printed = json.loads((HERE / "printed.json").read_bytes())
        self.assertEqual(set(printed), set(recorded["cases"]))
        entries = []
        for key, rows in printed.items():
            observations = recorded["cases"][key]
            self.assertIsNone(observations[0])
            for row, item in zip(rows[1:], observations[1:], strict=True):
                entries.append(item)
                self.assertEqual([item["departure"], item["boundary"], item["arrival"]], row[:3])
                self.assertEqual(len(item["trips"]), 2 if item["platform"] else 1)
                for flag in ("departureExact", "boundaryArrivalExact", "boundaryDepartureExact", "arrivalExact"):
                    self.assertIs(item[flag], False)
        self.assertEqual(Counter(item["platform"] for item in entries),
                         {"9022010003032001": 11, "9022010003064002": 11, None: 3})
        self.assertEqual(sum(item["boundaryRevisited"] for item in entries), 11)

    def test_changed_evidence_or_wrong_source_is_rejected(self):
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "copy.json"
            copy.write_bytes(REFERENCE.read_bytes().replace(b'"departureExact": false', b'"departureExact": true', 1))
            with self.assertRaisesRegex(ValueError, "Changed regional"):
                frozen(copy)
            with self.assertRaisesRegex(ValueError, "archive digest"):
                inspect(copy)
