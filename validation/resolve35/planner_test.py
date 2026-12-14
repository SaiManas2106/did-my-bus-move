"""Protect dated line 2 evidence without fetching external data."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from . import planner as p


def page():
    """Synthetic direct legs with linked, year-specific calls."""
    fields = dict(inpPointFr="Hanöhus Hällevik", inpPointTo="Mjällby centrum",
                  selPointFr="Hanöhus Hällevik|10004015|0", selPointTo="Mjällby centrum|10004030|0",
                  inpDate="2026-12-07", inpTime="21:06")
    body = [f'<input name="{k}" value="{v}"/>' for k, v in fields.items()]
    for i in range(4):
        times = [f"{20+i}:{7+j:02d}" for j in range(len(p.HANOHUS))]
        links = []
        for j, code in enumerate(p.HANOHUS):
            final = j == len(times)-1
            label = p.NAMES.get(code, "Other")
            if final:
                links.append("->")
            links.append(f"""<a href="javascript:queryStation('{label}|{code}',"""
                         f"""'2026-12-07 {times[j]}:00',{int(final)})">{label}</a>""")
        cells = ["stadsbuss.gif", "2", " ".join(links), "A A",
                 "Avg: "+" ".join(times[:-1])+" Ank: "+times[-1], "", "mot: Sölvesborg via Mjällby"]
        body.append(f'<span id="print-journeydate-{i}">2026-12-07 Restid: 00:10 Byten: 0</span>')
        body.append(f'<table id="advanced-details-{i}">'+
                    "".join("<td>"+cell+"</td>" for cell in cells)+"</table>")
    return "".join(body)


class PlannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((p.HERE / "planner.json").read_bytes())
        cls.queries = cls.data["queries"]
        cls.cases = cls.data["cases"]

    def test_pinned_observations_and_links_are_reproduced_offline(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            p.check()
        self.assertEqual(len(self.queries), 20)
        self.assertEqual(sum(map(len, self.queries.values())), 80)
        self.assertEqual(set(self.cases), {"H031", "H032", "H045"} | {f"H{i}" for i in range(306, 338)})
        for case in self.cases.values():
            self.assertEqual(set(case), {"old", "later"})
            for result in case.values():
                if result["state"] != "direct":
                    self.assertIsNone(result["option"])
                    continue
                actual = self.queries[result["query"]][result["option"]]
                self.assertEqual(actual["changes"], 0)
                for k in ("date", "departure", "arrival"):
                    self.assertEqual(result[k], actual[k])

    def test_32_weekdays_16_unique_holiday_journeys_and_rollover(self):
        rows = [self.cases[f"H{i}"] for i in range(306, 338)]
        for side, expected, total, unique in [("old", p.WEEKDAY, 32, 32), ("later", p.HOLIDAY, 31, 16)]:
            direct = [r[side] for r in rows if r[side]["state"] == "direct"]
            self.assertEqual(len(direct), total)
            self.assertEqual({r["date"] for r in direct}, {expected})
            self.assertEqual(len({r["departure"] for r in direct}), unique)
        self.assertEqual(self.cases["H331"]["old"]["arrival"], "19:04")
        last = self.cases["H337"]["later"]
        self.assertEqual(last["state"], "noPrintedTarget")
        self.assertIsNone(last["departure"])
        self.assertEqual(self.queries[last["query"]][1]["date"], "2027-01-07")

    def test_monday_conflict_is_specific_to_stops_time_and_date(self):
        for side, date in zip(("old", "later"), p.monday.MONDAYS, strict=True):
            result = self.cases["H031"][side]
            self.assertEqual(self.queries[result["query"]][result["option"]],
                             dict(date=date, departure="21:07", arrival="21:18",
                                  via="21:14", changes=0, platforms="AA"))
            for case in ("H032", "H045"):
                self.assertEqual(self.cases[case][side]["state"], "notReturned")
        tuesday = self.queries["hanohus-2026-12-15-2106"]
        self.assertEqual([(r["departure"], r["changes"]) for r in tuesday if r["date"] == p.CONTROL],
                         [("18:41", 0), ("21:29", 1)])

    def test_missing_search_repeated_result_conflict_and_false_transfer(self):
        for mutation in [
            lambda q: q.pop("hanohus-2026-12-15-2106"),
            lambda q: q["hanohus-2026-12-07-2117"][0].update(arrival="21:19"),
            lambda q: q["hanohus-2026-12-14-2106"][2].update(changes=0),
            lambda q: q["asarum-2026-12-16-0647"][0].update(changes=True),
            lambda q: q["asarum-2026-12-16-0647"][0].update(platforms="AA"),
            lambda q: q["asarum-2027-01-06-2250"][1].update(date="2027-01-06"),
        ]:
            queries = deepcopy(self.queries)
            mutation(queries)
            with self.assertRaises(ValueError):
                p.validate(queries)
        for changes in (dict(via="06:27"), dict(arrival="06:34")):
            queries = deepcopy(self.queries)
            queries["asarum-2026-12-16-0647"][0].update(changes)
            with self.assertRaisesRegex(ValueError, "Arrival"):
                p.assemble(queries)

    def test_private_parser_rejects_mismatched_year_header_leg_and_link(self):
        original = page()
        args = ("hanohus", "2026-12-07", "21:06")
        self.assertEqual(p.parse(original, *args)[1]["departure"], "21:07")
        for before, after in [
            ("2026-12-07", "2026-12-14"), ("21:06", "21:17"),
            ("2026-12-07 Restid", "2025-12-07 Restid"), ("2026-12-07 20:07", "2026-12-08 20:07"),
            ("Byten: 0", "Byten: 1"), ("00:10 Byten", "00:11 Byten"),
            ("advanced-details-1", "advanced-details-0"), ("<td>2</td>", "<td>1</td>"),
            ("10004015|0", "10004015|1"), ("10004028", "10004029"),
            ("A A", "B A"), ("20:07:00", "20:07:10"), ("Ank: 20:17", "Ank: 20:18"),
            ("<td></td>", "<td>Inställd</td>"), ("20:17:00',1", "20:17:00',0"),
        ]:
            with self.subTest(before=before):
                self.assertIn(before, original)
                with self.assertRaises(ValueError):
                    p.parse(original.replace(before, after, 1), *args)
