"""Clock boundaries and local CLI checks on isolated, simulated observation history."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.tests.test_monitor_transition_assessment import BEFORE, EXACT, MIDNIGHT, event
from monitor.__main__ import main
from monitor.demo import archived
from monitor.review import review
from monitor.run import check
from monitor.store import Store
from monitor.transition import PILOT


def clock(stamp, *events, pruned=False, minutes=360, day=None):
    week = {"format": "pilot-week/1", "historyPruned": pruned, "rows": PILOT, "observations": events}
    return review(week, datetime.fromisoformat(stamp), minutes, day)


PREVIOUS = "2026-12-13T22:59:59Z"
FINISHED = "2026-12-20T23:00:00Z"


class PilotClock(unittest.TestCase):
    def test_clock_advances_even_if_the_watcher_never_runs_again(self):
        for stamp, window, state in [(PREVIOUS, "upcoming", "pending"), (MIDNIGHT, "open", "waiting"),
                                     (BEFORE, "open", "waiting"), (EXACT, "closed", "missed")]:
            row = clock(stamp, event(PREVIOUS))["rows"][0]
            self.assertEqual((row["window"], row["state"], row["verdict"]), (window, state, "pending"))
            self.assertEqual((row["beforeAttempts"], row["laterAttempts"]), (0, 0))
            self.assertIsNone(row["lastBefore"])
        empty = clock(FINISHED)
        self.assertIsNone(empty["estimatedNext"])
        self.assertEqual([r["state"] for r in empty["rows"]], ["missed"] * 9)
        self.assertEqual(clock(FINISHED, event(PREVIOUS))["rows"], empty["rows"])

    def test_provisional_match_cutoff_and_distinct_follow_up_evidence(self):
        self.assertEqual(clock(BEFORE, event(BEFORE))["rows"][0]["state"], "provisional")
        row = clock(EXACT, event(BEFORE), event(EXACT))["rows"][0]
        self.assertEqual((row["state"], row["beforeAttempts"], row["laterAttempts"]), ("timely", 1, 1))
        self.assertEqual((row["lastBefore"]["id"], row["lastLater"]["id"]), (BEFORE, EXACT))
        self.assertEqual(clock(EXACT, event(EXACT))["rows"][0]["state"], "late")
        for reason in ("different", "missing", "noService", "conflict", "identity", "access", "approximate"):
            mixed = clock(EXACT, event(BEFORE), event(EXACT, reason))["rows"][0]
            self.assertEqual(mixed["state"], "mixed", reason)
        behind = event(BEFORE, version="2026-12-13")
        self.assertEqual(clock(EXACT, event(MIDNIGHT), behind, event(EXACT))["rows"][0]["state"], "interrupted")
        self.assertEqual(clock(EXACT, behind)["rows"][0]["state"], "behind")
        failed = event(EXACT, version=None, status="failed")
        late_failure = clock(EXACT, failed)["rows"][0]
        self.assertEqual((late_failure["state"], late_failure["lastLater"]["result"]), ("missed", "failed"))

    def test_expired_history_cannot_certify_a_match_or_a_missed_window(self):
        partial = clock(FINISHED, event(MIDNIGHT), pruned=True)
        self.assertEqual(partial["rows"][0]["state"], "partialHistory")
        self.assertEqual(partial["rows"][1]["state"], "missed")
        complete = clock(FINISHED, event(PREVIOUS), event(BEFORE), pruned=True)
        self.assertEqual(complete["rows"][0]["state"], "timely")
        later = clock(FINISHED, event("2026-12-15T00:00:00Z"), pruned=True)
        self.assertEqual([r["state"] for r in later["rows"][:2]], ["partialHistory"] * 2)

    def test_projection_is_separate_from_observed_facts_and_respects_the_failed_retry(self):
        # A check at 23:28 followed by the default six-hour interval would
        # start at departure. A failed check instead projects a 30-minute retry.
        last = "2026-12-13T22:28:00Z"
        due = clock(MIDNIGHT, event(last))
        self.assertEqual(due["estimatedNext"], "2026-12-14T05:28:00+01:00")
        self.assertTrue(due["rows"][0]["intervalRisk"])
        self.assertEqual(due["rows"][0]["nextSlot"], "tooLate")
        shorter = clock(MIDNIGHT, event(last), minutes=180)
        self.assertFalse(shorter["rows"][0]["intervalRisk"])
        self.assertEqual(shorter["rows"][0]["nextSlot"], "inWindow")
        self.assertEqual(shorter["rows"][1]["nextSlot"], "beforeWindow")
        self.assertEqual(shorter["rows"][0]["state"], "waiting")
        failed = clock(MIDNIGHT, event(last, version=None, status="failed"))
        self.assertEqual(failed["estimatedNext"], "2026-12-13T23:58:00+01:00")
        self.assertEqual(failed["rows"][0]["nextSlot"], "overdue")

    def test_weekend_lines_have_separate_cutoffs_and_times_are_local(self):
        saturday = "2026-12-19T04:16:00Z"
        local = clock(saturday, event(saturday), day="2026-12-19")
        self.assertEqual(local["asOf"], "2026-12-19T05:16:00+01:00")
        self.assertEqual([(r["route"], r["window"], r["state"]) for r in local["rows"]],
                         [("1", "closed", "late"), ("150", "open", "provisional")])
        with self.assertRaisesRegex(ValueError, "behind"):
            clock(BEFORE, event(EXACT))
        with self.assertRaisesRegex(ValueError, "offset"):
            clock("2026-12-14T05:28:00")
        with self.assertRaisesRegex(ValueError, "pilot covers"):
            clock(FINISHED, day="2026-12-21")

    def test_cli_uses_one_read_only_snapshot_without_any_download_or_poll(self):
        with TemporaryDirectory() as work:
            folder, store = Path(work), Store(Path(work))
            check(store, fetch=archived("20261210"), advertised=lambda: "2026-12-10",
                  now=datetime.fromisoformat(BEFORE), capture_week=True)
            original = store.database.read_bytes()
            args = ["transition", "--review", "--directory", work]
            with (patch("monitor.__main__.utcnow", return_value=datetime.fromisoformat(EXACT)),
                  patch("monitor.source.fetch_latest") as fetch, patch("monitor.source.read_published") as signal):
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(main(args + ["--service-date", "2026-12-14"]), 0)
                data = json.loads(output.getvalue())
                self.assertEqual(data["format"], "pilot-review/1")
                self.assertEqual([r["state"] for r in data["rows"]], ["timely"])
                self.assertEqual(data["latestSource"]["state"], "aligned")
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(main(args + ["--text"]), 0)
                text = output.getvalue()
                self.assertIn("Matched before departure", text)
                self.assertIn("watcher status unknown", text)
                self.assertIn("2026-12-20 · Line 150", text)
                self.assertEqual(text.count(" · Line "), 9)
                fetch.assert_not_called()
                signal.assert_not_called()
            self.assertEqual(store.database.read_bytes(), original)
            absent = folder / "absent"
            with self.assertRaises(sqlite3.OperationalError):
                main(["transition", "--review", "--directory", str(absent)])
            for invalid in [["once", "--review"], ["transition", "--text"], ["watch", "--text"],
                            ["transition", "--review", "--service-date", "2026-12-21"],
                            ["transition", "--assessment", "--review"], ["lag", "--review"]]:
                with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                    main([*invalid, "--directory", str(absent)])
            self.assertFalse(absent.exists())
