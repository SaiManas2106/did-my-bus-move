"""A dated cross-check never raises unattended coverage or authorizes advice."""
import copy
import unittest
from unittest.mock import patch

from . import resolve as check
from .resolve_sources import OPERATOR, journey


class Disputes(unittest.TestCase):
    def setUp(self):
        observations = check.read("resolve_sources")
        self.windows = observations["windows"]
        self.regional = observations["regional"]

    def review(self):
        return check.reconcile(self.windows, self.regional)

    def test_exactly_the_16_prior_holds_and_no_advice(self):
        report = self.review()
        self.assertEqual(report, check.read("resolve"))
        self.assertEqual(report["searches"], 27)
        self.assertEqual(sum(len(w["direct"]) for w in self.windows), 103)
        self.assertFalse(report["passengerAlerts"])
        self.assertEqual(report["held"], 16)
        self.assertEqual(report["findings"], dict(expressMinute=3, direct172=4, competing172=1,
                                                  holidayS=4, outside562=4))
        self.assertEqual({q["id"] for q in report["cases"] if q["answer"] == "held"},
                         {c["id"] for c in check.read("followup")["cases"] if c["answer"] == "held"})

    def test_dropped_or_duplicated_windows(self):
        self.windows.pop()
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.review()
        self.windows.append(self.windows[-1])
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.review()

    def test_express_is_a_different_clock_even_with_the_same_destination(self):
        self.regional["2"][0]["calls"][0][2] = "15:22"
        with self.assertRaisesRegex(ValueError, "offset"):
            self.review()

    def test_later_boarding_at_the_original_minute_changes_the_comparison(self):
        self.windows[2]["direct"][1]["calls"][0][1] = "15:22"
        with self.assertRaisesRegex(ValueError, "New direct journey"):
            self.review()

    def test_through_records_require_same_platform_and_common_path(self):
        self.regional["172"][0]["calls"][0][0] = "other"
        with self.assertRaisesRegex(ValueError, "platform"):
            self.review()
        self.windows[4]["direct"][1]["calls"][7][0] = "different"
        with self.assertRaisesRegex(ValueError, "continuation"):
            self.review()

    def test_duplicate_branch_never_promoted_by_one_through_record(self):
        self.regional["4"].pop(4)
        with self.assertRaisesRegex(ValueError, "branch"):
            self.review()

    def test_christmas_day_requires_the_footnote(self):
        self.windows[18]["direct"][1]["sign"] = "mot: Nättraby"
        with self.assertRaisesRegex(ValueError, "holiday footnote"):
            self.review()

    def test_january_departure_would_invalidate_the_hold_review(self):
        self.windows[17]["direct"][1]["day"] = "2027-01-01"
        self.windows[17]["direct"][1]["calls"][0][1] = "22:25"
        with self.assertRaisesRegex(ValueError, "holiday footnote"):
            self.review()

    def test_external_access_cannot_be_relabelled_as_normal(self):
        self.regional["562/2026-12-16"][0]["calls"][1][4] = "0"
        with self.assertRaisesRegex(ValueError, "precision changed"):
            self.review()

    def test_external_timetable_verifies_the_second_date_and_minutes(self):
        with patch.dict(OPERATOR, {"until": "2026-12-31"}):
            with self.assertRaisesRegex(ValueError, "Outside timetable"):
                self.review()
        with patch.dict(OPERATOR, {"minutes": ["17:24", *OPERATOR["minutes"][1:]]}):
            with self.assertRaisesRegex(ValueError, "Outside timetable"):
                self.review()

    def test_changed_unselected_calls_are_detected(self):
        self.windows[0]["direct"][0]["calls"][1][1] = "12:00"
        with self.assertRaisesRegex(ValueError, "Readings changed"):
            self.review()

    def test_parser_validates_clock_transfer_and_footnote_before_capture(self):
        day = "2026-12-18"
        sample = dict(fields=dict(selPointFr="A|10001101|0", selPointTo="B|10001307|0",
                                  TrafficMask="2", selDirection="0", inpDate=day, inpTime="08:12"),
                      line="4", date=day, query="08:12",
                      notes=["f f - Fortsätter efter Rödeby centrum som linje 172."], rows=[
                          dict(header=day + " Restid: 00:12 Byten: 0", icon=["stadsbuss.gif"],
                               cells=["", "4", "A -> B", "B B", "Avg: 08:13 Ank: 08:25", "", "f mot: Test"],
                               points=[("A|10001101", day + " 08:13:00", "0"),
                                       ("B|10001307", day + " 08:25:00", "1")],
                               raw_time="08:13<br/><em>08:25</em>")])
        parse = lambda data: journey(data, 2, "4", day, "08:12")
        self.assertEqual(parse(sample)["direct"][0]["calls"][-1], ["10001307", "08:25", True])
        for change in (dict(header=day + " Restid: 00:12 Byten: 1"), dict(raw_time="08:14<br/>08:25"),
                       dict(icon=["regionbuss.gif"]), dict(raw_time="<em>08:13</em><br/>08:25")):
            edited = copy.deepcopy(sample)
            edited["rows"][0].update(change)
            with self.assertRaises(ValueError):
                parse(edited)
        sample["notes"] = []
        with self.assertRaisesRegex(ValueError, "Footnote"):
            parse(sample)
