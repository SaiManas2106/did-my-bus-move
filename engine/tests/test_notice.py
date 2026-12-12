"""Checks for announcement evidence, independent of the schedule matcher."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from validation.archive.notice import notice_cases
from validation.archive.replay import at, evaluate

URL = "https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/"
CASE = ["1", "Kallinge F17", "2026-12-07", "2026-12-14", "07:36", "07:43"]


def record(stop="Kallinge F17", **fields):
    calls = [
        [stop, 27360, 27360, True, False, True],
        ["Hjorthöjden", 28080, 28080, False, True, True],
    ]
    side = {"agency": "Blekingetrafiken", "calls": calls}
    return {
        "route": "1", "oldDate": CASE[2], "newDate": CASE[3], "kind": "unchanged",
        "before": side, "after": deepcopy(side), **fields,
    }


def evidence(rows, case=CASE):
    results = [(case, "unconfirmed", [])]
    return notice_cases(results, rows, URL, at)[0]


class NoticeTests(TestCase):
    def test_links_the_original_row_index_and_preserves_input(self):
        rows = [record("Ronneby Flygplats"), record(route="2"), record(oldDate="2026-11-30"),
                record(newDate="2026-12-21"), record(), record()]
        for side in ("before", "after"):
            rows[4][side]["agency"] = "Another operator"
        original = deepcopy(rows)
        self.assertEqual(evidence(rows), {
            "id": "n1", "kind": "notice", "agency": "Blekingetrafiken",
            "route": "1", "oldDate": CASE[2], "newDate": CASE[3],
            "rows": [5], "conflict": None, "counts": None,
            "notice": {"stop": "Kallinge F17", "previous": "07:36", "time": "07:43", "url": URL},
        })
        self.assertEqual(original, rows)

    def test_never_substitutes_an_airport_or_nearby_time(self):
        other = record("Ronneby Flygplats")
        other["after"]["calls"][0][2] = 27780
        nearby = record()
        for side in ("before", "after"):
            nearby[side]["calls"][0][2] -= 60
        self.assertEqual(evidence([other, nearby])["rows"], [])

    def test_ambiguous_or_unusable_evidence_stays_unlinked(self):
        for rows in ([record(), record()], [record(kind="review")], [record(after=None)],
                     [record(before=None)], [record(before=None), record(after=None)]):
            self.assertEqual(evidence(rows)["rows"], [])
        for field in (3, 5):  # no regular pickup or inexact time
            row = record()
            row["after"]["calls"][0][field] = False
            self.assertEqual(evidence([row])["rows"], [])
        self.assertEqual(evidence([record()], [*CASE[:4], None, CASE[-1]])["rows"], [])

    def test_explicit_alias_still_uses_published_stop_and_requires_destination(self):
        case = ["154", "Hasslö Horn", *CASE[2:]]
        row = record("Hasslö Horn kyrka", route="154")
        self.assertEqual(evidence([row], case)["rows"], [])
        for side in ("before", "after"):
            row[side]["calls"][1][0] = "Karlskrona centrum"
        found = evidence([row], case)
        self.assertEqual(found["rows"], [0])
        self.assertEqual(found["notice"]["stop"], "Hasslö Horn")

    def test_only_unconfirmed_results_receive_case_ids(self):
        statuses = ("matched", "unconfirmed", "withheld", "unconfirmed")
        results = [(CASE, status, []) for status in statuses]
        self.assertEqual([c["id"] for c in notice_cases(results, [], URL, at)], ["n1", "n2"])

    @patch("validation.archive.replay.compare_feeds")
    def test_replay_preserves_scores_and_existing_quality_entries(self, compare):
        base = {"rows": [record("Ronneby Flygplats")], "counts": {"unchanged": 1}}
        compare.return_value = deepcopy(base)
        plain, expected = evaluate(Path("."), "december")
        self.assertEqual(plain, base)
        compare.return_value = {**base, "quality": {"cases": [{"id": "c1"}]}}
        enriched, results = evaluate(Path("."), "december")
        self.assertEqual(results, expected)
        self.assertEqual(enriched["counts"], base["counts"])
        existing, *new = enriched["quality"]["cases"]
        self.assertEqual(existing, {"id": "c1"})
        self.assertEqual(len(new), len(expected))
        self.assertEqual(new[-1]["notice"]["stop"], "Kallinge F17")
        self.assertEqual(new[-1]["notice"]["url"], URL)
        self.assertEqual(new[-1]["rows"], [])
