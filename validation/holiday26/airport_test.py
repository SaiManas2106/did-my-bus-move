"""Offline regression and tampering checks for the 47 Ronneby name holds."""
from collections import Counter
import json
from unittest import TestCase
from unittest.mock import patch

from . import airport as x


def sample(day, origin, departure, row, number=1):
    """Minimal equivalent markup. Never include a real session or response page."""
    end, codes, sign, emphasis = row
    fr = x.STATIONS[origin]
    to = x.STATIONS[x.K if origin == x.F else x.F]
    arr = f"<em>{end}</em>" if emphasis else end
    duration = int(end[-2:]) - int(departure[-2:])
    return f"""
    <span class="hidden" id="print-journeydate-{number}"><strong>{day}</strong>
    Restid: 00:0{duration} &nbsp; Byten: 0</span>
    <table id="advanced-details-{number}"><tr>
    <td><img src="stadsbuss.gif"/></td><td>1</td>
    <td><a href="javascript:queryStation('{fr}','{day} {departure}:00',0)">{fr.split('|')[0]}</a>
    -&gt; <a href="javascript:queryStation('{to}','{day} {end}:00',1)">{to.split('|')[0]}</a></td>
    <td><strong>{codes[0]}</strong><br/><strong>{codes[1]}</strong></td>
    <td>Avg:&nbsp;{departure} <br> Ank:&nbsp;{arr}</td>
    <td></td><td>mot: {sign}</td></tr></table>"""


class AirportReview(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(x, "build_opener", side_effect=AssertionError("Unexpected network")):
            cls.output = x.evaluate()
        cls.rows = cls.output["review"]
        cls.cases = cls.output["cases"]
        cls.records = x.observed()

    def test_exact_review_and_hold_scope(self):
        x.require_identical(self.output, json.loads((x.HERE / "airport.json").read_bytes()),
                            "Dated Ronneby evidence changed")
        self.assertEqual(len(self.rows), 47)
        self.assertEqual(set(self.rows), {f"X{i:03}" for i in [*range(1, 25), *range(118, 141)]})
        self.assertEqual(Counter((r["sameMinute"], r["archiveNameResult"]) for r in self.rows.values()),
                         {(True, "quiet"): 29, (False, "warn"): 18})
        for r in (*self.rows.values(), *self.cases.values()):
            self.assertEqual(r["state"], "held")
            self.assertIs(r["planner"], True)
            self.assertFalse({"decision", "warning", "replacement", "confirmed", "through"} & r.keys())

    def test_every_same_minute_platform_outcome(self):
        same = {u: r for u, r in self.rows.items() if r["sameMinute"]}
        self.assertEqual({u for u, r in same.items() if not r["printedRetained"]}, set(self.cases))
        self.assertEqual({u for u, r in same.items() if r["oldPlatform"] != r["newPlatform"]},
                         set(self.cases) | {"X138"})
        self.assertEqual((same["X138"]["direction"], same["X138"]["newPlatform"]), ("Kallinge F17", "B"))
        dual = {u for u, r in same.items() if r["oldRegionalPlatforms"] == "ADA" and r["regionalPlatforms"] == "DA"}
        self.assertEqual(dual, {"X011", "X013", "X015", "X017", "X019", "X021"})
        self.assertEqual(sum(r["regionalPlatforms"] == r["oldRegionalPlatforms"] for r in same.values()), 15)
        self.assertTrue(all(same[u]["boardingPlatform"] == same[u]["oldBoardingPlatform"] == "D" for u in dual))

    def test_airport_direction_arrival_and_distinct_trip_versions(self):
        self.assertEqual(set(self.cases), {"X126", "X128", "X130", "X132", "X135", "X137", "X139"})
        for uid, c in self.cases.items():
            r = self.rows[uid]
            self.assertEqual((r["originId"], r["destinationId"]), (x.K, x.F))
            self.assertEqual((r["oldRegionalPlatforms"], r["regionalPlatforms"]), ("BA", "BC"))
            self.assertTrue(r["arrivalMarkedApproximate"])
            self.assertEqual((c["oldBranch"], c["newBranch"]), ("Fanjunkarevägen", "Ronneby Airport"))
            self.assertEqual(c["oldArrival"], c["boarding"][:3] + "46")
            self.assertEqual(c["arrival"], c["boarding"][:3] + "45")
        self.assertEqual(self.rows["X130"]["laterTripIds"],
                         {"20261203": "100021000162000001", "20261210": "100021000162000002"})

    def test_all_79_dated_entries_and_first_later_boundaries(self):
        self.assertEqual([len(self.records[d, s]) for d in x.DATES for s in (x.F, x.K)], [24, 23, 16, 16])
        for r in self.rows.values():
            pool = self.records[x.DATES[1], r["originId"]]
            self.assertEqual(r["laterBoarding"], min(t for t in pool if t >= r["boarding"]))
            self.assertEqual(r["arrival"], pool[r["laterBoarding"]][0])
        self.assertEqual(self.rows["X024"]["laterBoarding"], "23:22")
        self.assertEqual(self.rows["X140"]["laterBoarding"], "22:53")
        self.assertNotIn("X140", self.cases)
        self.assertEqual({r["boarding"] for r in self.cases.values()} | {"22:53"}, x.a.AIRPORT)

    def test_every_planner_row_and_independent_digest(self):
        for (day, origin), items in self.records.items():
            for t, obs in items.items():
                with self.subTest(day=day, origin=origin, minute=t):
                    self.assertEqual(x.details(sample(day, origin, t, obs), day, origin), {t: obs})
        with patch.object(x, "OBSERVED", x.OBSERVED[:-1]):
            with self.assertRaisesRegex(ValueError, "observations changed"):
                x.observed()

    def test_reject_lookalikes_wrong_dates_transfers_and_mixed_itineraries(self):
        day = x.DATES[1]
        html = sample(day, x.K, "12:44", self.records[day, x.K]["12:44"])
        for old, new in (("10002014", "10002007"), ("12:44:00", "12:45:00"),
                         ("Byten: 0", "Byten: 1"), ("<td>1</td>", "<td>150</td>"),
                         ("Fanjunkarevägen", "Other"), ("<strong>C</strong>", ""),
                         ("advanced-details-1", "advanced-details-2"), ("<td></td>", "<td>Cancelled</td>"),
                         ("stadsbuss.gif", "regionbuss.gif"), ("2026-12-26", "2026-12-27")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                x.details(html.replace(old, new), day, x.K)
        with self.assertRaises(ValueError):
            x.details(html, day, x.F)
        with self.assertRaises(ValueError):
            x.details(html + html, day, x.K)

    def test_public_search_is_exact_and_paced_by_result_pages(self):
        form = x.SearchForm('<form id="frmMain"><input name="inpTime" value="00:00"/>'
                            '<input name="trafficmask" type="checkbox" checked value="1"/>'
                            '<input name="trafficmask" type="checkbox" checked value="2"/></form>'
                            '<form id="mobile"><input name="other" value="ignored"/></form>')
        self.assertEqual(form.params({"inpTime": "12:43"}), [("inpTime", "12:43"), ("trafficmask", "2")])
        with patch.object(x, "Planner") as helper:
            def select(fr, to, day):
                origin = x.K if fr == "Kallinge torg" else x.F
                dest = x.F if origin == x.K else x.K
                self.assertEqual(to, x.STATIONS[dest].split("|")[0].removesuffix(" Kallinge"))
                choice = x.SearchForm("")
                choice.fields = [("selPointFr", x.STATIONS[origin] + "|0"), ("selPointTo", x.STATIONS[dest] + "|0")]
                choice.origin = origin
                return choice

            def search(choice, day, minute):
                items = self.records[day, choice.origin]
                pos = next(i for i, t in enumerate(sorted(items)) if t > minute)
                return "".join(sample(day, choice.origin, t, items[t], j)
                               for j, t in enumerate(sorted(items)[pos-1:pos+3]))

            helper.return_value.select.side_effect = select
            helper.return_value.search.side_effect = search
            self.assertEqual(x.lookup(self.records), self.records)
            self.assertEqual(helper.return_value.search.call_count, 20)
            helper.return_value.search.side_effect = lambda *args: ""
            with self.assertRaisesRegex(ValueError, "No planner results"):
                x.lookup(self.records)

    def test_regional_access_order_and_precision(self):
        ids = ["9022010002006002", "9022010002007002", "9022010002014003", "9022010002288001"]
        parents = x.a.REGIONS["ronneby"][2]
        stops = {i: {"parent_station": p, "platform_code": code, "stop_name": "Ronneby Airport"}
                 for i, p, code in zip(ids, ("", parents[1], parents[0], ""), "BBCA")}
        trip = [{"stop_id": i, "departure_time": "12:44:00", "arrival_time": "12:45:11",
                 "pickup_type": "0", "drop_off_type": "0", "timepoint": "0", "pickup_booking_rule_id": "",
                 "drop_off_booking_rule_id": "", "stop_headsign": "Ronneby Airport"} for i in ids]
        trip[-1]["arrival_time"] = "12:47:00"
        x.regional_call(stops, trip, "BC", "12:44", "12:45")
        for idx, key, value in ((1, "pickup_type", "1"), (1, "pickup_booking_rule_id", "x"),
                                (2, "drop_off_type", "3"), (2, "drop_off_booking_rule_id", "x"),
                                (2, "arrival_time", "12:45:00"), (1, "departure_time", "12:44:11"),
                                (1, "timepoint", "1"), (1, "stop_headsign", "Kallinge F17"),
                                (3, "arrival_time", "12:48:00"), (0, "stop_id", ids[-1])):
            copy = trip.copy()
            copy[idx] = {**trip[idx], key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                x.regional_call(stops, copy, "BC", "12:44", "12:45")
        with self.assertRaises(ValueError):
            x.regional_call(stops, trip[::-1], "BC", "12:44", "12:45")
        with self.assertRaisesRegex(ValueError, "Different regional ZIP"):
            x.archive_platforms({}, {}, x.HERE / "first.json")
