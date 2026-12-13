"""Small independent GTFS archives exercise transfer safety and both filters."""

from contextlib import redirect_stdout
from datetime import date
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from engine.gtfs import FeedError
from engine.report import compare_feeds
from validation.archive.extract import extract
from validation.archive.freeze import freeze


MON = date(2026, 12, 14)
NEXT = date(2026, 12, 21)
STAMP = "20261210"
COLUMNS = ("from_trip_id,to_trip_id,transfer_type,from_stop_id,to_stop_id,"
           "from_route_id,to_route_id,min_transfer_time\n")
LINK = "a,b,4,x,x,r,r,\n"
IN = "a,07:00:00,07:00:00,s,1,0,1,1\na,07:12:00,07:12:00,x,2,1,0,1\n"
OUT = "b,07:14:00,07:14:00,x,1,0,1,1\nb,07:35:00,07:35:00,t,2,1,0,1\n"


def evidence(side, start=MON, end=MON, incoming="a", outgoing="b", stop="x"):
    return {"side": side, "oldDate": start.isoformat(), "newDate": end.isoformat(),
            "agency": "Blekingetrafiken", "route": "5", "incoming": incoming,
            "outgoing": outgoing, "stopId": stop}


class ThroughTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / f"sweden-{STAMP}.zip"
        self.other = self.root / "other.zip"
        self.files = {
            "feed_info": "feed_version\n2026-12-10\n",
            "agency": "agency_id,agency_name\n258,Blekingetrafiken\n259,Other\n",
            "routes": ("route_id,agency_id,route_short_name,route_type\n"
                       "r,258,5,700\nsame,258,5,700\nother,258,8,3\nforeign,259,5,3\n"),
            "trips": ("route_id,service_id,trip_id,block_id,direction_id\n"
                      "r,all,a,shared,0\nr,all,b,shared,1\n"),
            "stops": ("stop_id,stop_name,location_type,parent_station\n"
                      "s,Start,0,\nx,Middle,0,\ny,Middle,0,\nt,End,0,\nz,Terminus,0,\n"),
            "stop_times": ("trip_id,arrival_time,departure_time,stop_id,stop_sequence,"
                           "pickup_type,drop_off_type,timepoint\n" + IN + OUT),
            "calendar": ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
                         "start_date,end_date\nall,1,0,0,0,0,0,0,20261214,20261221\n"
                         "one,0,0,0,0,0,0,0,20261214,20261221\n"),
            "calendar_dates": "service_id,date,exception_type\none,20261214,1\nall,20261215,2\n",
        }

    def write(self, rules, path=None, *, header=COLUMNS):
        path = path or self.source
        with ZipFile(path, "w") as data:
            for name, body in self.files.items():
                data.writestr(name + ".txt", body)
            if rules is not None:
                data.writestr("transfers.txt", (header + rules).encode("utf-8-sig"))
        return path

    def compare(self, rules=LINK, *, header=COLUMNS, **options):
        path = self.write(rules, header=header)
        return compare_feeds(path, path, [(MON, MON)], **options)

    def test_explicit_pair_is_side_specific_and_never_joins_rows(self):
        old = self.write(LINK)
        new = self.write(None, self.other)
        before = compare_feeds(old, new, [(MON, MON)])
        self.assertEqual(before["through"], [evidence("before")])
        self.assertEqual(compare_feeds(new, old, [(MON, MON)])["through"], [evidence("after")])
        plain = compare_feeds(new, new, [(MON, MON)])
        self.assertNotIn("through", plain)
        for key in ("rows", "quality", "counts", "pairs"):
            self.assertEqual(before[key], plain[key])
        self.assertNotIn("through", self.compare(board="Start"))

    def test_trip_ids_alone_suffice_and_an_exact_clock_or_shared_block_does_not(self):
        self.files["stop_times"] = self.files["stop_times"].replace("07:14:00", "07:12:00")
        self.assertNotIn("through", self.compare(None))
        data = self.compare("a,b,4\n", header="from_trip_id,to_trip_id,transfer_type\n")
        self.assertEqual(data["through"], [evidence("before"), evidence("after")])
        for kind in ("", "0", "1", "2", "3", "5", "6"):
            with self.subTest(kind=kind):
                self.assertNotIn("through", self.compare(LINK.replace(",4,", f",{kind},")))

    def test_ordinary_transfers_need_no_trip_columns(self):
        ordinary = self.compare("x,x,2,90\n", header="from_stop_id,to_stop_id,transfer_type,min_transfer_time\n")
        self.assertNotIn("through", ordinary)
        self.assertEqual(ordinary["rows"], self.compare(None)["rows"])

    def test_eligibility_uses_calendar_exceptions_and_each_actual_date(self):
        self.files["trips"] = self.files["trips"].replace("r,all,b", "r,one,b")
        path = self.write(LINK)
        result = compare_feeds(path, path, [(NEXT, NEXT), (MON, NEXT), (MON, MON)])
        self.assertEqual(result["through"], [
            evidence("before"), evidence("after"), evidence("before", MON, NEXT),
        ])

    def test_competing_legs_count_only_when_active_and_survive_line_selection(self):
        self.files["trips"] += "other,one,c,,0\n"
        self.files["stop_times"] += OUT.replace("b,", "c,").replace(",t,", ",z,")
        path = self.write(LINK + "a,c,4,x,x,r,other,\n")
        result = compare_feeds(path, path, [(MON, MON), (NEXT, NEXT)], routes={"5"})
        self.assertEqual(result["through"], [
            evidence("before", NEXT, NEXT), evidence("after", NEXT, NEXT),
        ])

    def test_no_link_on_malformed_references_or_cross_route_even_with_shared_labels(self):
        for bad in ("a,a,4,,,,,\n", "a,unknown,4,,,,,\n", ",b,4,,,,,\n",
                    "a,b,4,s,x,,,\n", "a,b,4,x,t,,,\n", "a,b,4,,,same,r,\n",
                    "a,b,4,,,r,same,\n", "a,b,4,,,,,121\n", "a,b,4,,,,,-1\n"):
            with self.subTest(rule=bad):
                self.assertNotIn("through", self.compare(bad))
        original = self.files["trips"]
        for route in ("same", "other", "foreign"):
            with self.subTest(route=route):
                self.files["trips"] = original.replace("r,all,b", route + ",all,b")
                self.assertNotIn("through", self.compare("a,b,4,,,,,\n"))

    def test_duplicate_prohibition_and_competing_links_never_create_unique_evidence(self):
        for negative in (LINK, "a,b,5,,,,,\n", "a,b,3,x,x,,,\n", ",,3,x,x,,,\n",
                         "a,,3,x,x,,r,\n", "a,b,1,x,x,,,\n", "a,b,9,x,x,,,\n",
                         "a,unknown,4,,,,,\n", "unknown,b,4,,,,,\n", "b,a,4,,,,,\n"):
            for rules in (LINK + negative, negative + LINK):
                with self.subTest(rules=rules):
                    self.assertNotIn("through", self.compare(rules))
        other = ",,3,y,y,,,\n,,3,x,x,other,r,\n"
        self.assertEqual(len(self.compare(other + LINK)["through"]), 2)

    def test_same_parent_is_not_same_platform_and_station_wide_bans_apply(self):
        self.files["stops"] = self.files["stops"].replace("Middle,0,", "Middle,0,p") + "p,Station,1,\n"
        self.assertEqual(len(self.compare()["through"]), 2)
        self.assertNotIn("through", self.compare(LINK + ",,3,p,p,,,\n"))
        self.files["stop_times"] = self.files["stop_times"].replace(",x,1,", ",y,1,")
        self.assertNotIn("through", self.compare("a,b,4,,,,,\n"))

    def test_station_id_cannot_be_a_boundary_even_when_both_calls_agree(self):
        self.files["stops"] = self.files["stops"].replace("x,Middle,0,", "x,Middle,1,")
        self.assertNotIn("through", self.compare())

    def test_inexact_or_repeated_boundary_and_invalid_layovers(self):
        original = self.files["stop_times"]
        for old, new in ((",x,2,1,0,1", ",x,2,1,0,0"), (",x,1,0,1,1", ",x,1,0,1,0"),
                         (",s,1,", ",x,1,"), (",t,2,", ",x,2,"),
                         ("07:14:00", "07:11:59"), ("07:12:00,07:12:00", "07:12:00,07:15:00"),
                         ("07:14:00,07:14:00", "07:11:00,07:14:00")):
            with self.subTest(change=new):
                self.files["stop_times"] = original.replace(old, new)
                self.assertNotIn("through", self.compare())
        self.files["stop_times"] = original.replace("07:35:00", "08:00:00").replace("07:14:00", "07:42:00")
        self.assertEqual(len(self.compare()["through"]), 2)
        self.files["stop_times"] = self.files["stop_times"].replace("07:42:00", "07:42:01")
        self.assertNotIn("through", self.compare())

    def test_explicit_circuit_names_the_initial_platform_and_only_once_returns(self):
        outbound = ("b,07:14:00,07:14:00,x,1,0,1,1\n"
                    "b,07:18:00,07:18:00,t,2,0,0,1\n"
                    "b,07:20:00,07:20:00,x,3,0,0,1\n"
                    "b,07:32:00,07:32:00,s,4,0,0,1\n"
                    "b,07:40:00,07:40:00,z,5,1,0,1\n")
        original = self.files["stop_times"].replace(OUT, outbound)
        self.files["stop_times"] = original
        self.assertEqual(self.compare()["through"], [evidence("before"), evidence("after")])
        for rule in (None, LINK.replace(",4,", ",5,"), LINK + LINK, LINK + "a,b,3,x,x,,,\n"):
            with self.subTest(rule=rule):
                self.assertNotIn("through", self.compare(rule))
        for old, new in ((",x,1,0,1,1", ",x,1,0,0,1"), (",t,2,0,0,1", ",t,2,0,0,0"),
                         (",x,3,0,0,1", ",x,3,0,0,0"), (",s,4,", ",x,4,"), (",s,4,", ",t,4,"),
                         (",x,1,0,1,1", ",x,1,1,1,1")):
            with self.subTest(change=new):
                self.files["stop_times"] = original.replace(old, new)
                self.assertNotIn("through", self.compare())
        self.files["stop_times"] = original.split("b,07:32:00")[0]
        self.assertNotIn("through", self.compare())

    def test_terminal_dwell_must_not_overlap_even_with_a_positive_gap(self):
        self.files["stop_times"] = self.files["stop_times"].replace(
            "07:12:00,07:12:00", "07:12:00,07:13:30").replace(
            "07:14:00,07:14:00", "07:13:00,07:14:00")
        self.assertNotIn("through", self.compare())
        self.files["stop_times"] = self.files["stop_times"].replace("07:13:30", "07:13:00")
        self.assertEqual(len(self.compare()["through"]), 2)

    def test_overnight_and_one_link_at_a_time(self):
        self.files["trips"] += "r,all,c,,0\n"
        self.files["stop_times"] += "c,07:36:00,07:36:00,t,1,0,1,1\nc,07:50:00,07:50:00,z,2,1,0,1\n"
        self.files["stop_times"] = self.files["stop_times"].replace("07:", "25:")
        links = self.compare(LINK + "b,c,4,,,,,\n")["through"]
        self.assertEqual(links, [link for side in ("before", "after") for link in (
            evidence(side), evidence(side, incoming="b", outgoing="c", stop="t"))])

    def test_duplicate_review_withholds_even_a_named_pair(self):
        self.files["trips"] += "r,all,c,,0\n"
        self.files["stop_times"] += OUT.replace("b,", "c,")
        report = self.compare()
        self.assertIn("review", report["counts"])
        self.assertNotIn("through", report)

    def test_bad_transfer_csv_is_not_silently_truncated(self):
        with self.assertRaisesRegex(FeedError, "transfers.txt"):
            self.compare(LINK + "a,b,5\n")

    def slices(self, rules):
        with redirect_stdout(io.StringIO()):
            extract(self.write(rules), self.root / "agency")
            freeze(STAMP, self.root / "agency", self.root / "line", labels={"5"})
        return [self.root / folder / f"blekinge-{STAMP}.zip" for folder in ("agency", "line")]

    def test_both_slice_stages_preserve_links_vetoes_and_old_digests(self):
        plain = [path.read_bytes() for path in self.slices(None)]
        self.assertEqual([path.read_bytes() for path in self.slices("a,b,5,,,,,\n")], plain)
        for rules, eligible in ((LINK, True), (LINK + "a,b,5,,,,,\n", False),
                                (",,3,x,x,,,\n" + LINK, False)):
            for path in self.slices(rules):
                with self.subTest(path=path, rules=rules), ZipFile(path) as data:
                    self.assertIn("transfers.txt", data.namelist())
                    result = compare_feeds(path, path, [(MON, MON)])
                    self.assertEqual("through" in result, eligible)

    def test_filtering_a_competing_route_or_agency_does_not_resolve_a_branch(self):
        original = self.files["trips"]
        self.files["stop_times"] += OUT.replace("b,", "c,").replace(",t,", ",z,")
        for route in ("other", "foreign"):
            with self.subTest(route=route):
                self.files["trips"] = original + f"{route},all,c,,1\n"
                for path in self.slices(LINK + f"a,c,4,x,x,r,{route},\n"):
                    self.assertNotIn("through", compare_feeds(path, path, [(MON, MON)]))

    def test_station_bans_are_preserved_by_both_filters(self):
        self.files["stops"] = self.files["stops"].replace("Middle,0,", "Middle,0,p") + "p,Station,1,\n"
        for path in self.slices(LINK + ",,3,p,p,,,\n"):
            self.assertNotIn("through", compare_feeds(path, path, [(MON, MON)]))

    def test_three_records_require_two_explicit_links_on_each_service_date(self):
        self.files["trips"] += "r,one,d,,0\n"
        self.files["stop_times"] += (
            "d,07:36:00,07:36:00,t,1,0,1,1\nd,07:50:00,07:50:00,z,2,1,0,1\n")
        tail = "b,d,4,t,t,r,r,\n"
        for path in self.slices(tail + LINK):
            report = compare_feeds(path, path, [(MON, NEXT)])
            self.assertEqual(report["through"], [
                evidence("before", MON, NEXT), evidence("before", MON, NEXT, "b", "d", "t"),
                evidence("after", MON, NEXT)])
        for forbidden in ("b,d,5,t,t,r,r,\n", ",,3,t,t,,,\n"):
            result = self.compare(LINK + tail + forbidden)
            self.assertEqual(result["through"], [evidence("before"), evidence("after")])

    def test_filter_does_not_drop_unrelated_links_with_a_conflicting_branch(self):
        self.files["trips"] += "foreign,all,c,,0\nr,all,d,,0\n"
        self.files["stop_times"] += OUT.replace("b,", "c,") + (
            "d,07:36:00,07:36:00,t,1,0,1,1\nd,07:50:00,07:50:00,z,2,1,0,1\n")
        for path in self.slices(LINK + "a,c,4,x,x,r,foreign,\nb,d,4,t,t,r,r,\n"):
            expected = [evidence(side, incoming="b", outgoing="d", stop="t") for side in ("before", "after")]
            self.assertEqual(compare_feeds(path, path, [(MON, MON)])["through"], expected)
