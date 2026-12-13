"""Exercise December abstention and the September journey evidence separately."""
import io
import json
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from . import monday as m


class Monday(unittest.TestCase):
    def test_published_records_are_distinct_from_the_december_decisions(self):
        doc = m.evidence()
        self.assertEqual(doc["source"].split("/")[-1], "sweden-20260907.zip")
        self.assertEqual((doc["sha256"], doc["serviceId"]), m.SEPTEMBER["20260907"])
        self.assertEqual(doc["dates"], ["2026-09-03", "2026-09-07"])
        self.assertEqual(doc["routeId"], "1258043200001")
        self.assertEqual(set(doc["cases"]), set(m.CASES))
        grid = json.loads((m.STUDY / "printed.json").read_bytes())["groups"]["weekday"]["2"]
        for filename in ("result.json", "retest.json"):
            group = json.loads((m.STUDY / filename).read_bytes())["holdoutWeekday"]
            self.assertEqual(group["dates"], m.MONDAYS)
            self.assertTrue(set(m.MONDAYS).isdisjoint(doc["dates"]))
            cases = {c["id"]: c for c in group["cases"]}
            for name, item in doc["cases"].items():
                c = cases[name]
                self.assertEqual((c["from"], c["to"], c["before"]), (
                    m.NAMES[item["originId"]], m.NAMES[item["destinationId"]], item["boards"]))
                self.assertEqual((c["decision"], c["anchors"], c["oldId"], c["newId"]),
                                 ("missing", 0, None, None))
                for side in ("old", "later"):
                    _, direction, index = c["column"].split("-")
                    columns = [col for g in grid[side][direction] for col in g["columns"]]
                    self.assertEqual(columns[int(index)-1].replace("-", "").split(),
                                     [item["boards"], item["arrives"]])

    def test_pinned_extracts_have_no_matching_departure(self):
        for stamp in ("20261125", "20261209"):
            self.assertEqual(m.inspect(m.STUDY / "fixtures" / f"blekinge-{stamp}.zip"), 219)
        with TemporaryDirectory() as work:
            bad = m.Path(work) / "sweden-20260907.zip"
            bad.write_bytes(b"Unreviewed source")
            with self.assertRaisesRegex(ValueError, "digest"):
                m.inspect(bad)

    def test_reject_recurring_mondays_and_other_exceptions(self):
        base = dict.fromkeys(m.WEEK, "0")
        base.update(start_date="20260901", end_date="20270831")
        dates = [{"date": d, "exception_type": "1"} for d in ("20260907", "20260903")]
        self.assertEqual(m.service_days(base, dates), m.evidence()["dates"])
        for calendar, extra in [
            ({**base, "monday": "1"}, dates), (base, dates[:1]), (base, dates + dates),
            (base, dates + [{"date": "20261207", "exception_type": "1"}]),
            (base, [dates[0], {**dates[1], "exception_type": "2"}]),
        ]:
            with self.assertRaises(ValueError):
                m.service_days(calendar, extra)

    def test_unknown_line_and_subminute_conflict_cannot_hide_a_boarding(self):
        def scan(dep):
            stream = io.BytesIO()
            with ZipFile(stream, "w") as archive:
                archive.writestr("stop_times.txt",
                    "trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type\n"
                    f"other,21:06:59,{dep},{m.HANOHUS},1,0,1\n")
            with ZipFile(stream) as archive:
                return m.scan(archive, {m.HANOHUS: m.HANOHUS}, {})
        self.assertEqual(scan("21:08:00")[1], 1)
        for dep in ("21:07:00", "21:07:59", ""):
            with self.assertRaises(ValueError):
                scan(dep)

    def test_incomplete_closed_repeated_or_mistimed_evidence_is_rejected(self):
        item = m.evidence()["cases"]["H031"]
        points = {0: m.STADIUM, 3: m.HANOHUS, 10: m.HANNETORP, 13: m.MJALLBY, 23: m.STATION}
        times = ["21:05"] * 3 + ["21:07"] * 7 + ["21:14"] * 3 + ["21:18"] * 10 + ["21:30"]
        def make():
            return [["simulated", t+":00", t+":00", points.get(i, str(i)), str(i+1), "0", "0"]
                    for i, t in enumerate(times)]
        m.boarding(make()[::-1], item)
        for i, column, value in [(3, 5, "1"), (13, 6, "1"), (13, 3, m.HANOHUS),
                                 (3, 2, "21:07:01"), (13, 4, "1"), (23, 3, "other")]:
            altered = make()
            altered[i][column] = value
            with self.assertRaises(ValueError):
                m.boarding(altered, item)
        with self.assertRaises(ValueError):
            m.boarding(make()[:-1], item)
