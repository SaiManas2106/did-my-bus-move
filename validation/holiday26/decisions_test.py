"""An itinerary review can explain the schedule, never rewrite the first test."""
from copy import deepcopy
from unittest import TestCase

from .decisions import combine, read


class DatedEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = [read(name) for name in ("result", "airport", "split")]

    def test_exact_case_partition_and_no_alerts(self):
        actual = combine(*self.sources)
        self.assertEqual(actual, read("decisions"))
        self.assertEqual((actual["same"], actual["changed"]), (45, 25))
        self.assertEqual(actual["originalDisagreements"], ["X126", "X128", "X130", "X132", "X135", "X137", "X139"])
        self.assertEqual(len({r["id"] for r in actual["cases"]}), 70)
        for r in actual["cases"]:
            self.assertIs(r["passengerAlert"], False)
            self.assertIn(r["original"], ["held", "missing"])
            self.assertEqual(r["group"] == "airport", r["same"] != r["printedSame"])
        self.assertEqual([r["id"] for r in actual["cases"] if r["time"] > "22:59"], ["X024"])
        self.assertEqual(sum(r["platformNote"] for r in actual["cases"]), 6)
        self.assertEqual(sum(bool(r["priorOption"]) for r in actual["cases"]), 7)

    def test_conflicting_planner_claims_cannot_relabel_the_key(self):
        for field, altered in (("sameMinute", False), ("oldPlatform", "C"), ("planner", False),
                               ("printedRetained", True), ("arrivalMarkedApproximate", False),
                               ("destinationId", "740000104"), ("laterBoarding", "12:45"),
                               ("state", "quiet"), ("direction", "Kallinge")):
            with self.subTest(field=field):
                study, airport, split = deepcopy(self.sources)
                airport["review"]["X126"][field] = altered
                with self.assertRaises(ValueError):
                    combine(study, airport, split)

    def test_require_the_original_split_and_both_direct_journeys(self):
        for side, field, altered in (("old", "date", "2026-12-26"), ("old", "incoming", "other"),
                                     ("old", "outgoing", "other"), ("old", "boundary", "10:00"),
                                     ("later", "returnAt", "10:30"), ("later", "transfers", False),
                                     ("old", "transfers", 1), ("later", "previous", "09:49"),
                                     ("later", "origin", "10:20")):
            with self.subTest(side=side, field=field):
                study, airport, split = deepcopy(self.sources)
                split["cases"]["X262"][side][field] = altered
                with self.assertRaises(ValueError):
                    combine(study, airport, split)

    def test_no_lost_cases_or_automatic_promotions(self):
        for field, value in (("agency", "Other"), ("dates", ["2026-12-11", "2026-12-26"])):
            study, airport, split = deepcopy(self.sources)
            study["groups"]["ronneby"][field] = value
            with self.assertRaises(ValueError):
                combine(study, airport, split)
        study, airport, split = deepcopy(self.sources)
        study["groups"]["ronneby"]["cases"][0]["decision"] = "warn"
        with self.assertRaises(ValueError):
            combine(study, airport, split)
