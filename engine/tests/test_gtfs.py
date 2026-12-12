"""Synthetic feed tests. These fixtures are intentionally unrelated to the pilot routes."""

import tempfile
import unittest
from dataclasses import FrozenInstanceError
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from engine.gtfs import FeedError, read_feed


MON, TUE, WED = (date(2026, 12, day) for day in (14, 15, 16))


class FeedTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "tiny.zip"
        self.files = {
            "agency": "agency_id,agency_name\n7,Testregion\n",
            "routes": "route_id,agency_id,route_short_name,route_type\nb,7,007,3\nr,7,007,2\n",
            "calendar": (
                "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                "base,1,1,0,0,0,0,0,20261214,20261216\n"
                "extra,0,0,0,0,0,0,0,20261214,20261216\n"
            ),
            "calendar_dates": "service_id,date,exception_type\nbase,20261215,2\nextra,20261216,1\n",
            "trips": (
                "route_id,service_id,trip_id,trip_headsign,direction_id\n"
                "b,base,original,Öster,0\nb,extra,additional,Väster,1\nr,base,train,Öster,0\n"
            ),
            "stops": (
                "stop_id,stop_name,parent_station,stop_lat,stop_lon,location_type\n"
                "a,Platform A,station,55.01,13.01,0\n"
                'station,"Norra, torg",,55,13,1\n'
                "mid,Middle,,,,\nz,Last,,,,\n"
            ),
            "stop_times": (
                "trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type,timepoint\n"
                "original,25:10:08,25:10:08,z,9,1,0,1\n"
                "original,23:57:30,23:58:00,a,0,0,1,1\n"
                "original,,,mid,5,2,3,0\n"
                "additional,5:09:00,5:09:05,z,1,,,\n"
                "additional,5:30:00,5:30:00,a,2,,,0\n"
            ),
        }

    def write_feed(self):
        with ZipFile(self.path, "w") as archive:
            for name, content in self.files.items():
                archive.writestr(name + ".txt", content.encode("utf-8-sig"))

    def read(self, days=None, **options):
        self.write_feed()
        return read_feed(self.path, {MON} if days is None else days, **options)

    def test_calendar_removal_addition_and_empty_service(self):
        result = self.read({MON, TUE, WED})
        self.assertEqual(list(result), [MON, TUE, WED])
        self.assertEqual([j.trip_id for j in result[MON]], ["original"])
        self.assertEqual(result[TUE], [])
        self.assertEqual([j.trip_id for j in result[WED]], ["additional"])

    def test_parent_station_order_flags_and_overnight_seconds(self):
        trip, = self.read()[MON]
        self.assertEqual((trip.route, trip.direction, trip.headsign, trip.agency), ("007", "0", "Öster", "Testregion"))
        first, mid, last = trip.stops
        self.assertEqual((first.stop_id, first.name, first.lat, first.lon), ("station", "Norra, torg", 55, 13))
        self.assertEqual((first.arrival, first.departure), (86250, 86280))
        self.assertTrue(first.pickup)
        self.assertFalse(first.dropoff)
        self.assertEqual((mid.arrival, mid.departure, mid.exact), (None, None, False))
        self.assertFalse(mid.pickup or mid.dropoff)
        self.assertEqual(last.arrival, 90608)
        self.assertFalse(last.pickup)
        self.assertTrue(last.dropoff)
        with self.assertRaises(FrozenInstanceError):
            last.name = "Renamed"

    def test_dates_only_no_direction_and_estimated_time(self):
        del self.files["calendar"]
        self.files["calendar_dates"] = "service_id,date,exception_type\nbase,20261214,1\nextra,20261216,1\n"
        self.files["trips"] = "route_id,service_id,trip_id\nb,base,original\nb,extra,additional\n"
        self.files["routes"] = "route_id,route_long_name,route_type\nb,Airport,702\n"
        trip, = self.read({WED}, routes={"Airport"})[WED]
        self.assertEqual((trip.agency, trip.route, trip.direction, trip.headsign), ("Testregion", "Airport", "", ""))
        self.assertEqual(trip.stops[0].departure, 18545)
        self.assertTrue(trip.stops[0].exact)
        self.assertFalse(trip.stops[-1].exact)

    def test_filter_by_label_and_operator_preserves_leading_zeroes(self):
        for agency in ("7", "testregion"):
            self.assertEqual(len(self.read(routes={"007"}, agency=agency)[MON]), 1)
        self.assertEqual(self.read(routes={"7"})[MON], [])
        self.assertEqual(self.read(agency="another")[MON], [])

    def test_explicit_feed_span_precedes_calendar_span(self):
        self.files["feed_info"] = "feed_start_date,feed_end_date\n20261215,20261218\n"
        with self.assertRaisesRegex(FeedError, "outside feed coverage"):
            self.read()
        friday = date(2026, 12, 18)
        self.assertEqual(self.read({friday})[friday], [])

    def test_optional_dates_distinguish_out_of_span_from_no_service(self):
        sunday = date(2026, 12, 13)
        outside = date(2026, 12, 17)
        result = self.read({MON}, optional_dates={sunday, MON, TUE, WED, outside})
        self.assertEqual(list(result), [MON, TUE, WED])
        self.assertEqual(result[TUE], [])
        self.assertEqual(result[WED][0].trip_id, "additional")
        with self.assertRaisesRegex(FeedError, "outside feed coverage"):
            self.read({sunday}, optional_dates={sunday, MON})
        self.files["feed_info"] = "feed_start_date,feed_end_date\n20261215,20261216\n"
        self.assertEqual(self.read({TUE}, optional_dates={MON}), {TUE: []})

    def test_missing_coverage_and_invalid_exceptions(self):
        with self.assertRaisesRegex(FeedError, "service date"):
            self.read(set())
        with self.assertRaisesRegex(FeedError, "outside feed coverage"):
            self.read({date(2026, 12, 13)})
        for bad in ("extra,20261216,2", "base,20261231,5", "base,20260231,1"):
            with self.subTest(bad=bad), self.assertRaises(FeedError):
                self.files["calendar_dates"] = "service_id,date,exception_type\nextra,20261216,1\n" + bad
                self.read({WED})
        del self.files["calendar"], self.files["calendar_dates"]
        with self.assertRaisesRegex(FeedError, "No service dates"):
            self.read()

    def test_frequency_based_trips_fail_only_if_selected_and_active(self):
        self.files["frequencies"] = "trip_id,start_time,end_time,headway_secs\nadditional,5:00:00,6:00:00,600\n"
        self.assertEqual(len(self.read()[MON]), 1)
        with self.assertRaisesRegex(FeedError, "frequency-based"):
            self.read({WED})

    def test_corrupt_inputs_do_not_create_partial_schedules(self):
        for table, original, broken in (
            ("stops", "55.01", "NaN"),
            ("stops", ",station,", ",ghost,"),
            ("trips", "b,base", "b,missing"),
            ("trips", "b,base", "missing,base"),
            ("trips", "original,Öster,0", "original,Öster,9"),
            ("calendar", "base,1", "base,9"),
            ("stop_times", ",mid,5", ",mid,0"),
            ("stop_times", "original,,,mid", "missing,,,mid"),
            ("stop_times", ",z,9", ",missing,9"),
            ("stop_times", "25:10:08", "01:10:08"),
            ("stop_times", "23:58:00", "23:60:00"),
            ("stop_times", "original,23:57:30,23:58:00", "original,,"),
            ("stop_times", "stop_sequence", "other"),
            ("stop_times", "pickup_type", "trip_id"),
            ("stop_times", "original,,,mid", "original,,mid"),
        ):
            old = self.files[table]
            self.files[table] = old.replace(original, broken)
            with self.subTest(table=table, broken=broken), self.assertRaises(FeedError):
                self.read()
            self.files[table] = old

    def test_bad_zip_and_missing_member(self):
        self.path.write_bytes(b"Not a ZIP")
        with self.assertRaisesRegex(FeedError, "Cannot read GTFS ZIP"):
            read_feed(self.path, {MON})
        del self.files["stop_times"]
        with self.assertRaisesRegex(FeedError, "Missing stop_times.txt"):
            self.read()
