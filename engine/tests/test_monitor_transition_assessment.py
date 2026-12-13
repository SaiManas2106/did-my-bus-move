"""Synthetic day boundaries plus the real public schedule and read-only CLI."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfoNotFoundError

from monitor.__main__ import main
from monitor.assessment import assess
from monitor.demo import archived
from monitor.run import check, stockholm_day
from monitor.store import Store
from monitor.transition import PILOT, read_transition


def event(stamp, outcome="match", **extra):
    day = stockholm_day(datetime.fromisoformat(stamp)).isoformat()
    result = {"outcome": outcome}
    return {"id": stamp, "checked": stamp, "localDate": day, "start": day,
            "end": "2026-12-27", "skipped": [], "status": "unchanged",
            "version": day, "published": day, "evidence": {"results": [result] * len(PILOT)}, **extra}


def evaluate(*events):
    return assess({"format": "pilot-week/1", "historyPruned": False, "rows": PILOT, "observations": events})


MIDNIGHT = "2026-12-13T23:00:00Z"
BEFORE = "2026-12-14T04:27:59Z"
EXACT = "2026-12-14T04:28:00Z"


class PilotAssessment(unittest.TestCase):
    def test_strict_cutoff_offsets_and_both_windows(self):
        for result in [evaluate(event(MIDNIGHT), event(BEFORE), event(EXACT)),
                       self.without_zoneinfo()]:
            first = result["rows"][0]
            self.assertEqual((first["verdict"], first["beforeMatches"], first["laterMatches"]), ("timely", 2, 1))
            self.assertEqual([e["secondsToDeparture"] for e in first["checks"]], [19680, 1, 0])
            self.assertEqual(first["firstMatch"], "2026-12-14T00:00:00+01:00")
            self.assertEqual(first["lastBefore"], "2026-12-14T05:27:59+01:00")
            self.assertEqual(first["firstLater"], first["lastMatch"])
            self.assertEqual(first["gapSeconds"], 1)
        self.assertEqual(evaluate(event(EXACT))["rows"][0]["verdict"], "late")

    @staticmethod
    def without_zoneinfo():
        with patch("monitor.run.ZoneInfo", side_effect=ZoneInfoNotFoundError("test")):
            return evaluate(event(MIDNIGHT), event(BEFORE), event(EXACT))

    def test_distinguishes_pending_no_day_late_and_no_service(self):
        before = event("2026-12-13T22:59:59Z")
        after = event("2026-12-14T23:00:00Z")
        self.assertIsNone(evaluate()["lastCheck"])
        self.assertEqual(evaluate(before)["rows"][0]["verdict"], "pending")
        gap = evaluate(before, after)["rows"][0]
        self.assertEqual((gap["verdict"], gap["gapSeconds"], gap["checks"]), ("gap", 86401, []))
        self.assertIsNone(gap["firstMatch"])
        self.assertEqual(evaluate(before, event(EXACT), after)["rows"][0]["verdict"], "late")
        for reason in ("noService", "missing", "different", "access", "identity", "approximate", "repeated"):
            self.assertEqual(evaluate(event(BEFORE, reason))["rows"][0]["verdict"], reason)

    def test_later_unverified_check_is_visible_and_mixed_records_never_score_timely(self):
        for changes, reason in [
            (dict(version="2026-12-13"), "behind"),
            (dict(version="2026-12-06", published="2026-12-06"), "stale"),
            (dict(version=None, status="held"), "held"),
            (dict(version=None, status="failed"), "failed"),
            (dict(published=None), "noSignal"),
            (dict(start="2026-12-13"), "outsideWindow"),
            (dict(skipped=["2026-12-14"]), "skipped"),
            (dict(evidence=None), "noCapture"),
            (dict(outcome="outside"), "outside"),
        ]:
            with self.subTest(reason=reason):
                excluded = event(BEFORE, **changes)
                row = evaluate(excluded)["rows"][0]
                self.assertFalse(row["checks"][0]["eligible"])
                self.assertEqual((row["verdict"], row["beforeMatches"]), (reason, 0))
                row = evaluate(event(MIDNIGHT), excluded, event(EXACT))["rows"][0]
                self.assertEqual((row["verdict"], row["beforeMatches"], row["laterMatches"]), ("interrupted", 1, 1))
        for reason in ("noService", "different", "conflict", "missing"):
            mixed = evaluate(event(BEFORE), event(EXACT, reason))["rows"][0]
            self.assertEqual(mixed["verdict"], "mixed")

    def test_publication_age_and_day_are_distinct_from_the_time_a_match_was_observed(self):
        older = evaluate(event(MIDNIGHT, version="2026-12-13"))
        self.assertEqual(older["latestSource"], {"version": "2026-12-13", "published": "2026-12-14",
                                                 "ageDays": 1, "state": "behind"})
        self.assertEqual(older["rows"][0]["checks"][0]["result"], "behind")
        self.assertEqual(evaluate(event(BEFORE, published="2026-12-13"))["latestSource"]["state"], "newer")
        self.assertEqual(evaluate(event(BEFORE, published=None))["latestSource"]["state"], "noSignal")

    def test_independent_weekend_and_line_cutoffs(self):
        saturday = event("2026-12-19T04:15:59Z")
        sunday = event("2026-12-20T04:16:00Z")
        weekend = evaluate(saturday, sunday)["rows"][5:]
        self.assertEqual([row["verdict"] for row in weekend], ["timely", "timely", "timely", "late"])
        self.assertEqual([row["beforeMatches"] for row in weekend], [1, 1, 1, 0])
        self.assertTrue(all(len(row["checks"]) == 1 for row in weekend))

    def test_weeklong_archive_replay_keeps_the_gap_and_holds_the_ageing_file(self):
        # Local December times. Leave Wednesday unobserved, then age the
        # unchanged 10 December file through the seven-day acceptance limit.
        times = {
            14: ["05:27:59", "05:28:00"], 15: ["05:28:00"], 16: [],
            17: ["05:27:59"], 18: ["05:27:59"],
            19: ["05:16:00", "06:00:00"], 20: ["05:15:59", "06:00:00"],
        }
        with TemporaryDirectory() as work:
            folder = Path(work)
            store = Store(folder)
            events = []
            for day, slots in times.items():
                for clock in slots:
                    now = datetime.fromisoformat(f"2026-12-{day}T{clock}+01:00")
                    events.append(check(store, fetch=archived("20261210"), advertised=lambda: "2026-12-10",
                                        now=now, capture_week=True))
                if day == 16:
                    self.assertEqual(assess(read_transition(folder))["rows"][2]["verdict"], "pending")
                if day == 17:
                    accepted = read_transition(folder)["baseline"]
                    store = Store(folder)  # Restart at the last accepted edition.
            self.assertEqual([e["status"] for e in events], ["baseline"] + ["unchanged"] * 3 + ["held"] * 5)
            self.assertTrue(all(e["issue"] == "outdated" and "pilotEvidence" not in e for e in events[4:]))
            self.assertEqual(list(reversed(store.status()["events"])), events)
            week = read_transition(folder)
            self.assertEqual(week["baseline"], accepted)
            self.assertEqual(accepted["id"], events[3]["id"])
            self.assertEqual([r["outcome"] for r in accepted["evidence"]["results"]], ["match"] * 9)
            final = assess(week)
            self.assertEqual(final, store.status(include_week=True)["pilotAssessment"])
            self.assertEqual(final["latestSource"]["state"], "held")
            self.assertEqual(final["lastCheck"], "2026-12-20T06:00:00+01:00")
            rows = final["rows"]
            self.assertEqual([r["verdict"] for r in rows], ["timely", "late", "gap", "timely"] + ["held"] * 5)
            self.assertEqual([r["beforeMatches"] for r in rows], [1, 0, 0, 1] + [0] * 5)
            self.assertEqual([r["laterMatches"] for r in rows], [1, 1] + [0] * 7)
            self.assertEqual(rows[0]["gapSeconds"], 1)
            self.assertEqual(rows[2]["gapSeconds"], 2 * 86400 - 1)
            self.assertEqual(rows[2]["checks"], [])
            self.assertEqual(rows[3]["checks"][0]["ageDays"], 7)
            self.assertTrue(all(not c["eligible"] for r in rows[4:] for c in r["checks"]))
            self.assertEqual([r["checks"][0]["secondsToDeparture"] for r in rows[5:]], [2640, 2641, 0, 1])

    def test_cli_and_dashboard_agree_and_never_query_or_modify_the_source(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            store = Store(folder)
            check(store, fetch=archived("20261210"), advertised=lambda: "2026-12-10",
                  now=datetime.fromisoformat(BEFORE), capture_week=True)
            original = store.database.read_bytes()
            with (redirect_stdout(StringIO()) as output, patch("monitor.source.fetch_latest") as fetch,
                  patch("monitor.source.read_published") as signal):
                self.assertEqual(main(["transition", "--assessment", "--directory", work]), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["format"], "pilot-assessment/1")
            self.assertEqual(report["rows"][0]["verdict"], "timely")
            data = store.status(include_week=True)
            self.assertEqual(report, data["pilotAssessment"])
            self.assertEqual(data["pilotWeek"], read_transition(folder))
            self.assertEqual(store.database.read_bytes(), original)
            fetch.assert_not_called()
            signal.assert_not_called()
            with self.assertRaises(sqlite3.OperationalError):
                main(["transition", "--assessment", "--directory", str(folder / "absent")])
            self.assertFalse((folder / "absent").exists())
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                main(["once", "--assessment", "--directory", str(folder / "absent")])
            self.assertFalse((folder / "absent").exists())
