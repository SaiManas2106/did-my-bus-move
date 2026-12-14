"""Directional controls on forward-study holds. No planner requests during tests."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from . import spandel as s


class SpandelReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = s.locked(s.HERE / "printed.json", s.KEY)["groups"]["weekend"]["3"]
        data = json.loads((s.HERE / "result.json").read_bytes())
        cls.held = [c for c in data["groups"]["weekend"]["cases"] if c["outcome"] == "held"]
        with ZipFile(s.HERE / "fixtures" / "blekinge-20261203.zip") as z:
            cls.old, cls.later = [s.national(z, d) for d in s.SATURDAYS]

    def test_exact_reproduction_and_no_upgrades(self):
        with patch.object(s, "Planner", side_effect=AssertionError):
            data = s.evaluate()
        s.require_identical(data, json.loads((s.HERE / "spandel.json").read_bytes()), "Changed review")
        self.assertEqual(len(data["cases"]), 9)
        self.assertEqual(list(data["holiday"]), s.BRACKETS)
        for r in data["cases"].values():
            self.assertIs(r["passengerAlert"], False)
            self.assertEqual(r["firstDecision"], "held")
            toward, other = r["direct"], r["opposite"]
            self.assertEqual(toward["board"], other["board"])
            self.assertEqual((toward["calls"], other["calls"]), (27, 28))
            self.assertEqual((toward["platforms"], other["platforms"]), ("BA", "AA"))
            self.assertLess(other["from"], toward["board"])
            self.assertLess(r["preceding"], toward["board"])
            self.assertGreater(r["following"], toward["board"])
            for side in [toward, other]:
                self.assertEqual(side["segment"][::6], side["planner"][::6])
                self.assertNotEqual(side["segment"][1:-1], side["planner"][1:-1])

    def test_missing_direction_wrong_anchors_or_reappearing_trip_rejected(self):
        for change in ("opposite", "anchor", "return", "timing", "case"):
            with self.subTest(change=change):
                old, later, held = deepcopy((self.old, self.later, self.held))
                if change == "opposite":
                    old[s.L].pop("10:51")
                elif change == "anchor":
                    held[0]["oldId"] = old[s.L]["10:51"]["trip"]
                elif change == "return":
                    later[s.B]["10:51"] = old[s.B]["10:51"]
                elif change == "timing":
                    old[s.B]["10:51"]["segment"][2] = "10:53"
                else:
                    held.pop()
                with self.assertRaises(ValueError):
                    s.review(old, later, held, self.grid)

    def test_reverse_access_or_different_path_block_the_audit(self):
        real_paths = s.paths
        for change in ("access", "stop", "sequence"):
            def edited(z, route, day):
                for trip, calls in real_paths(z, route, day):
                    if trip == "100003000123000001":
                        if change == "access":
                            calls[0]["drop_off_type"] = "0"
                        elif change == "stop":
                            calls[4]["stop_id"] = s.L
                        else:
                            calls.reverse()
                    yield trip, calls
            with self.subTest(change=change), patch.object(s, "paths", edited), self.assertRaises(ValueError):
                with ZipFile(s.HERE / "fixtures" / "blekinge-20261203.zip") as z:
                    s.national(z, s.OLD)

    def test_public_page_parser_checks_each_direction_date_and_station_link(self):
        for destination in (s.B, s.L):
            start = "11:21"
            times = [s.plus(start, n) for n in s.OFFSETS[destination]]
            names = s.STATIONS[destination]
            links = " ".join(
                f"""<a onclick="queryStation('{name}','{s.OLD} {time}:00',{int(i==6)})">{name.split('|')[0]}</a>"""
                for i, (name, time) in enumerate(zip(names, times)))
            lhs, rhs = links.rsplit("</a> ", 1)
            cells = ["stadsbuss.gif", "3", lhs + "</a> -> " + rhs, "B A" if destination == s.B else "A A",
                     "Avg: " + " ".join(times[:-1]) + " Ank: " + times[-1], "",
                     "mot: Bastasjö" if destination == s.B else "mot: Centrum"]
            page = (f'<span id="print-journeydate-2">{s.OLD} Restid: 00:0{s.OFFSETS[destination][-1]} Byten: 0</span>'
                    '<table id="advanced-details-2">' + "".join(f"<td>{c}</td>" for c in cells) + "</table>")
            s.validate_page(page, s.OLD, destination, [start])
            for bad in [page + page, page.replace("Byten: 0", "Byten: 1"), page.replace("mot:", "via:"),
                        page.replace(s.OLD, s.NEW), page.replace("10001049", "10001048"),
                        page.replace("<td>3</td>", "<td>1</td>"), page.replace(cells[3], "A C"),
                        page.replace(start, "11:22", 1)]:
                with self.assertRaises(ValueError):
                    s.validate_page(bad, s.OLD, destination, [start])
