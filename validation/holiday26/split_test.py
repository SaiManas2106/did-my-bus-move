"""Independent national record and public planner checks for Line 1 at Stora vägen."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from . import split as s


def response():
    """Synthetic result page for the omitted 09:49 boarding, with four ordered options."""
    day = "2026-12-26"
    fields = {"inpDate": day, "inpTime": "09:49", "selDirection": "0", "selPointFr": s.STATIONS[0]+"|0",
              "selPointTo": s.STATIONS[-1]+"|0", "TrafficMask": "2", "chkWalkToOtherStop": "0"}
    body = '<form id="frmMain">' + "".join(f'<input name="{k}" value="{v}">' for k, v in fields.items()) + "</form>"
    for i, hour in enumerate((9, 10, 11, 12)):
        times = [f"{hour:02d}:{m}" for m in "19 19 20 20 21 22 23 25 25 26 29 31 33".split()]
        points = []
        for j, (name, t) in enumerate(zip(s.STATIONS, times, strict=True)):
            points.append(f"""<a href="javascript:queryStation('{name}','{day} {t}:00',{int(j == 12)})">"""
                          + name.split("|")[0] + "</a>")
        points[-1] = "-&gt; " + points[-1]
        cells = ['<img src="stadsbuss.gif">', "1", "<br>".join(points), "B<br>A",
                 "Avg: " + "<br>".join(times[:-1]) + "<br>Ank: " + times[-1], "", "mot: Svängsta"]
        body += f'<span id="print-journeydate-{i}">{day} Restid: 00:14 Byten: 0</span>'
        body += f'<table id="advanced-details-{i}"><tr>' + "".join(f"<td>{v}</td>" for v in cells) + "</tr></table>"
    return body


class SplitTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = s.evaluate()
        cls.lines = (s.HERE/"split_observations.txt").read_text(encoding="ascii").splitlines()
        cls.originals = s.locked(s.HERE/"result.json", s.RESULT)["groups"]["karlshamn"]["cases"]
        cls.answers = {}
        cls.timetable = {day: {} for day in s.DATES}
        for c in cls.report["cases"].values():
            for which in ("old", "later"):
                answer = c[which]
                day = answer["date"]
                cls.answers[day, c["old"]["origin"]] = answer
                cls.timetable[day][answer["origin"]] = answer

    def test_exact_frozen_observations_and_first_test_preserved(self):
        self.assertEqual(self.report, json.loads((s.HERE/"split.json").read_bytes()))
        self.assertEqual(len(self.lines), 46)
        cases = self.report["cases"]
        self.assertEqual(list(cases), [c["id"] for c in self.originals if c["outcome"] == "held"])
        self.assertEqual([k for k, c in cases.items() if not c["retained"]],
                         ["X262", "X264", "X266", "X268", "X270", "X272", "X274"])
        self.assertEqual(len({(v["date"], v["incoming"]) for v in self.answers.values()}), 39)
        self.assertEqual(len({(v["date"], v["outgoing"]) for v in self.answers.values()}), 39)
        for c in cases.values():
            self.assertEqual(set(c), {"retained", "old", "later"})
            self.assertEqual(s.minute(c["later"]["origin"])-s.minute(c["old"]["origin"]),
                             0 if c["retained"] else 30)
            for record in [c["old"], c["later"]]:
                self.assertEqual(record["transfers"], 0)
                self.assertEqual(record["gridPage"], 8 if record["date"] == s.DATES[0] else 9)
                self.assertNotEqual(record["incoming"], record["outgoing"])
                self.assertEqual([s.minute(record[k])-s.minute(record["origin"])
                                  for k in ("boundary", "destination", "returnAt")], [10, 14, 27])

    def test_reject_renamed_pair_different_source_or_unheld_answer(self):
        for key, value in [("originId", "740000197"), ("from", "Asarum kyrka"),
                           ("firstAfter", "09:49"), ("decision", "warn"), ("retained", True)]:
            records = deepcopy(self.originals)
            next(c for c in records if c["id"] == "X262")[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                s.cases(records, self.answers)
        with self.assertRaises(ValueError):
            s.cases(self.originals[:-1], self.answers)

    def test_absence_requires_the_correct_neighbours_and_entire_window(self):
        line = self.lines[26]
        self.assertEqual(s.observe(response(), "2026-12-26", "09:49"), line)
        self.assertEqual(line.split()[:5], ["2026-12-26", "09:49", "09:19", "0", "10:19"])
        self.assertEqual(s.match_planner(self.lines, self.timetable), self.answers)
        for i, altered in enumerate([self.lines[:-1], self.lines + [line], self.lines[::-1],
                                     *[self.lines[:26]+[line.replace(a, b)]+self.lines[27:]
                                       for a, b in [(" 0 ", " 1 "), ("09:19", "08:19"), ("10:19", "09:49"),
                                                    ("10:29", "10:28"), ("10:31", "10:30"), ("10:33", "10:34")]]]):
            with self.subTest(i=i), self.assertRaises(ValueError):
                s.match_planner(altered, self.timetable)

    def test_reject_wrong_request_or_selection(self):
        body = response()
        for a, b in [('value="09:49"', 'value="09:48"'), ('value="2026-12-26"', 'value="2026-12-19"'),
                     ('selDirection" value="0"', 'selDirection" value="1"'), ("10003014|0", "10003014|1"),
                     ("10003026|0", "10003026|2"), ('TrafficMask" value="2"', 'TrafficMask" value="1"'),
                     ('chkWalkToOtherStop" value="0"', 'chkWalkToOtherStop" value="1"'),
                     ("advanced-details-2", "advanced-details-1"), ("print-journeydate-2", "print-journeydate-0")]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                s.observe(body.replace(a, b), "2026-12-26", "09:49")
        with self.assertRaises(ValueError):
            s.observe(body.replace("09:49", "10:49"), "2026-12-26", "10:49")

    def test_reject_transfer_split_itinerary_changed_calls_or_notice(self):
        body = response()
        for a, b in [("Byten: 0", "Byten: 1"), ("00:14", "00:15"), ("stadsbuss.gif", "other.gif"),
                     ("<td>1</td>", "<td>2</td>"), ("<td>B<br>A", "<td>A<br>A"),
                     ("10003032", "10003023"), ("Stora vägen", "Marieborg"), ("mot: Svängsta", "mot: Centrum"),
                     ("10:29:00", "10:29:01"), ("10:31:00", "10:30:00"), ("10:33:00',1", "10:33:00',0"),
                     ("<td></td>", "<td>Inställd</td>"), ("<td></td>", '<td><img alt="Inställd"></td>'),
                     ("</tr>", "</tr><tr><td>2</td></tr>")]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                s.observe(body.replace(a, b), "2026-12-26", "09:49")

    def test_cannot_infer_permission_from_clock_or_return_leg(self):
        day = s.DATES[0]
        with ZipFile(s.HERE/"fixtures/blekinge-20261210.zip") as z:
            trips = s.service(z, day)
        old = self.report["cases"]["X259"]["old"]
        incoming, outgoing = old["incoming"], old["outgoing"]
        for k, index, field, altered in [(outgoing, 0, "departure_time", "07:29:01"),
                                         (outgoing, 2, "arrival_time", "07:34:00"),
                                         (outgoing, 16, "departure_time", "07:19:00"),
                                         (incoming, 20, "departure_time", "07:46:00")]:
            changed = deepcopy(trips)
            changed[k][index][field] = altered
            with self.subTest(k=k, index=index), self.assertRaises(ValueError):
                s.reconcile(changed, self.timetable[day])
        for k in (incoming, outgoing):
            with self.assertRaises(ValueError):
                s.reconcile({**trips, "other": trips[k]}, self.timetable[day])
            with self.assertRaises(ValueError):
                s.reconcile({name: row for name, row in trips.items() if name != k}, self.timetable[day])

    def test_real_calls_reject_access_changes_time_shifts_and_added_links(self):
        with ZipFile(s.HERE/"fixtures/blekinge-20261210.zip") as z:
            files = {k: z.read(k) for k in z.namelist()}
        for key, before, after in [
            ("stop_times.txt", "740000583,21,0,0", "740000583,21,1,0"),
            ("stop_times.txt", "740000197,3,0,0", "740000197,3,0,1"),
            ("stop_times.txt", "740032471,2,", "740000197,2,"),
            ("stop_times.txt", "07:29:00,07:29:00,740032468", "07:29:00,07:29:01,740032468"),
            ("stops.txt", "Asarum Storgatan", "Asarum kyrka"),
            ("routes.txt", "100000000031000001-1,258", "100000000031000001-1,276"),
            ("transfers.txt", "", "from_trip_id,to_trip_id,from_stop_id,to_stop_id,transfer_type\n"
             "100031000130000001,100031000075000001,740032468,740032468,4\n"),
        ]:
            modified = files.get(key, b"").replace(before.encode(), after.encode())
            self.assertNotEqual(files.get(key), modified)
            raw = BytesIO()
            with ZipFile(raw, "w") as edited:
                for name, data in {**files, key: modified}.items():
                    edited.writestr(name, data)
            with self.subTest(source=key, field=before), ZipFile(raw) as z, self.assertRaises(ValueError):
                s.service(z, s.DATES[0])

    def test_optional_rereads_reject_other_sources_before_extracting(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            file = folder/"03Karlshamn-1-grid.pdf"
            file.write_bytes(b"wrong file")
            with self.assertRaisesRegex(ValueError, "PDF changed"):
                s.evaluate(pdf_dir=folder)
            with self.assertRaisesRegex(ValueError, "Different regional ZIP"):
                s.evaluate(regional=file)
        with patch.object(s, "READINGS", "0"*64), self.assertRaisesRegex(ValueError, "observations changed"):
            s.evaluate()

    def test_optional_live_read_is_pinned_to_the_selected_stop_ids(self):
        with patch.object(s, "Planner") as client:
            mock = client.return_value
            mock.select.return_value.fields = [("selPointFr", s.STATIONS[0]+"|1"),
                                                ("selPointTo", s.STATIONS[-1]+"|0")]
            with self.assertRaisesRegex(ValueError, "Different planner stop"):
                next(s.searches(["09:49"]))
            mock.search.assert_not_called()
            mock.select.return_value.fields[0] = ("selPointFr", s.STATIONS[0]+"|0")
            mock.search.return_value = response().replace("2026-12-26", "2026-12-19")
            self.assertIn("2026-12-19 09:49 09:19 0 10:19 ", next(s.searches(["09:49"])))
