"""Guard the seven-candidate scope and the difference between timetable evidence and alerts."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from . import airport as a


def sample(origin, hour):
    full = origin == a.x.K
    stations = [("Kallinge torg|10002007", "44"), ("Fanjunkarevägen Kallinge|10002014", "45"),
                ("Ronneby Airport|10002288", "47")]
    result = []
    for station, minute in stations[0 if full else 1:]:
        last = minute == "47"
        query = f"queryStation('{station}','2026-12-26 {hour}:{minute}:00',{int(last)})"
        result.append((" -> " if last else " ") + f'<a onclick="{query}">{station.split("|")[0]}</a>')
    duration, bays, start = ("03", "B A", hour + ":44 ") if full else ("02", "C A", "")
    return (f'<span id="print-journeydate-2">2026-12-26 Restid: 00:{duration} Byten: 0</span>'
            '<table id="advanced-details-2"><tr><td><img src="stadsbuss.gif"></td><td>1</td>'
            f'<td>{"".join(result)}</td><td>{bays}</td>'
            f'<td>Avg: {start}<em>{hour}:45</em> Ank: {hour}:47</td>'
            '<td></td><td>mot: Ronneby Airport</td></tr></table>')


class AirportCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = a.x.evaluate()
        cls.grid = a.x.locked(a.x.HERE / "printed.json", a.x.KEY)["groups"]["ronneby"]["1"]
        cls.retest = a.x.locked(a.x.HERE / "timetable.json", a.TIMETABLE)

    def test_exact_scope_no_advice(self):
        with patch.object(a.x, "evaluate", return_value=self.study):
            output = a.evaluate()
        a.require_identical(output, json.loads((a.HERE / "airport.json").read_bytes()), "Discrepancy changed")
        self.assertIs(output["passengerAlertsEnabled"], False)
        self.assertEqual(set(output["cases"]), {"X126", "X128", "X130", "X132", "X135", "X137", "X139"})
        self.assertEqual(output["baySeparationStraightMetres"], 78)
        self.assertEqual({output["stops"][k]["parent"] for k in (a.A, a.C)}, {"9021010002014000"})
        for row in output["cases"].values():
            self.assertIs(row["passengerAlert"], False)
            self.assertEqual(row["state"], "held")
            self.assertFalse({"warning", "confirmed", "replacement", "recommendation"} & row.keys())
            self.assertEqual((row["boardingPlatform"], row["oldPlatform"], row["newPlatform"]), ("B", "A", "C"))
            self.assertEqual((row["regionalArrival"], row["printedArrival"]), (row["arrival"] + ":11", "-"))
            self.assertTrue(row["arrivalMarkedApproximate"])

    def test_fail_closed_on_different_evidence(self):
        for key, wrong in (("printedRetained", True), ("boarding", "12:45"), ("originId", a.x.F),
                           ("oldPlatform", "C"), ("arrivalMarkedApproximate", False), ("planner", False),
                           ("arrival", "12:46"), ("direction", "Kallinge F17"), ("state", "quiet")):
            study = deepcopy(self.study)
            study["review"]["X126"][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.reconcile(study, self.grid, self.retest)
        grid = deepcopy(self.grid)
        cols = grid["later"]["reverse"][0]["columns"]
        index = next(i for i, t in enumerate(cols) if t.endswith("12:44 -"))
        cols[index] = cols[index].replace("-", "12:45")
        with self.assertRaisesRegex(ValueError, "printed column"):
            a.reconcile(self.study, grid, self.retest)
        with self.assertRaisesRegex(ValueError, "scope"):
            a.reconcile(self.study, self.grid, {**self.retest, "passengerAlertsEnabled": True})
        with patch.dict(a.PAGES, {a.x.K: {"13:43": ["12", "13", "14", "15"]}}):
            with self.assertRaisesRegex(ValueError, "Missing direct leg"):
                a.reconcile(self.study, self.grid, self.retest)

    def test_direct_and_onward_pages_cover_every_case(self):
        for origin, searches in a.PAGES.items():
            self.assertEqual(len(searches), 3)
            for hours in searches.values():
                page = a.LEGEND + '<table id="advanced-details-5"><td>Gång</td></table>'
                for i, h in enumerate(hours):
                    page += sample(origin, h).replace("date-2", f"date-{i}").replace("details-2", f"details-{i}")
                self.assertEqual(a.read_direct(page, origin), hours)

    def test_never_accept_walk_wrong_branch_or_different_station(self):
        page = a.LEGEND + sample(a.x.K, "12")
        self.assertEqual(a.read_direct(page, a.x.K), ["12"])
        for old, new in (("10002014", "10002015"), ("12:45:00", "12:46:00"), ("2026-12-26", "2026-12-27"),
                         ("Byten: 0", "Byten: 1"), ("<em>12:45</em>", "12:45"), ("<td>1</td>", "<td>150</td>"),
                         ("B A", "B B"), ("<td></td>", "<td>Gång</td>"), ("<td></td>", "<td>Cancelled</td>"),
                         ("12:44", "12:43"), ("mot: Ronneby Airport", "mot: Kallinge F17"), ("1-5", "1-8")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                a.read_direct(page.replace(old, new), a.x.K)
        for bad in (page, a.LEGEND + sample(a.x.F, "12").replace("C A", "A A"), ""):
            with self.assertRaises(ValueError):
                a.read_direct(bad, a.x.F)
        with self.assertRaises(ValueError):
            a.read_direct(page + sample(a.x.K, "12"), a.x.K)

    def test_call_order_permissions_and_precision(self):
        calls = [{"stop_id": sid, "arrival_time": time, "departure_time": time, "stop_sequence": str(seq),
                  "timepoint": "0", "pickup_type": pickup, "drop_off_type": "0", "pickup_booking_rule_id": "",
                  "drop_off_booking_rule_id": ""}
                 for seq, (sid, time, pickup) in enumerate([(a.K, "12:44:00", "0"), (a.C, "12:45:11", "0"),
                                                             (a.R, "12:47:00", "1")], 22)]
        a.check_segment(calls, "12", a.NEW)
        for index, key, wrong in ((0, "pickup_type", "1"), (1, "drop_off_type", "1"), (1, "pickup_type", "3"),
                                  (1, "timepoint", "1"), (1, "stop_sequence", "24"), (1, "stop_id", a.A),
                                  (1, "arrival_time", "12:45:00"), (1, "drop_off_booking_rule_id", "x"),
                                  (0, "pickup_booking_rule_id", "x"), (2, "departure_time", "12:48:00")):
            altered = deepcopy(calls)
            altered[index][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.check_segment(altered, "12", a.NEW)
        with self.assertRaises(ValueError):
            a.check_segment(calls, "12", a.OLD)

    def test_do_not_carry_facilities_across_bays(self):
        title = "Fanjunkarevägen Kallinge"
        notice = ("Publicerat: 2026-12-09 reseplanerare för aktuella tider över jul och nyår "
                  "26 december - All trafik körs enligt söndagens tidtabell")
        access = "".join(f"<block>{title} (Läge {code}) <p>Läge: {code}</p> <p>Väderskydd: {v}</p> "
                         f"<p>Bänk: {v}</p> <p>Realtid läge: {v}</p></block>" for code, v in [("A", "Ja"), ("C", "Nej")])
        a.check_notices(access, notice)
        for changed in (access.replace("Bänk: Nej", "Bänk: Ja"), access + access, access.replace("Läge C", "Läge B")):
            with self.assertRaises(ValueError):
                a.check_notices(changed, notice)
        with self.assertRaises(ValueError):
            a.check_notices(access, notice.replace("söndagens", "lördagens"))
