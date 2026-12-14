"""Private poll projections on disposable histories. No calls to the archive."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfoNotFoundError

from monitor.__main__ import main
from monitor.demo import archived
from monitor.lag import read_lag
from monitor.opportunities import read_opportunities, readable_opportunities
from monitor.run import check
from monitor.source import SourceError
from monitor.store import Store, IntegrityError
from monitor.verification import read_verification

FIRST = "2026-12-14"
SAT = "2026-12-19"
MIDNIGHT = "2026-12-13T23:00:00Z"
CUTOFF = "2026-12-14T04:28:00Z"


class OpportunityTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = Store(self.folder)

    def report(self, at, day=None, minutes=360):
        return read_opportunities(self.folder, datetime.fromisoformat(at), minutes, day)

    def observe(self, at, signal="2026-12-10", failed=False):
        def error(*_args, **_kw):
            raise SourceError()
        event = check(self.store, fetch=error if failed else archived("20261210"),
                      advertised=lambda: signal, now=datetime.fromisoformat(at), capture_week=True)
        self.assertEqual(event["status"] == "failed", failed)

    def test_first_slot_is_inside_the_window_even_if_the_next_poll_is_not(self):
        self.observe("2026-12-14T11:03:00Z", FIRST)
        at = "2026-12-14T12:15:00Z"
        report = self.report(at)
        self.assertEqual(report["format"], "pilot-opportunities/1")
        self.assertEqual(report["schedule"]["estimatedNext"], "2026-12-14T18:03:00+01:00")
        self.assertEqual(report["schedule"]["firstInWindow"], "2026-12-15T00:03:00+01:00")
        self.assertEqual(report["schedule"]["distinctStartsInWindows"], 6)
        self.assertEqual([r["state"] for r in report["rows"]], ["missed"] + ["pending"] * 8)
        self.assertEqual(report["rows"][0]["nominal"]["scenario"], "closed")
        self.assertIsNone(report["rows"][0]["nominal"]["estimatedStarts"])
        for row in report["rows"][1:]:
            self.assertEqual(row["nominal"]["estimatedStarts"], [row["date"] + "T00:03:00+01:00"])
            self.assertEqual(row["nominal"]["scenario"], "oneSlot")
            self.assertEqual((row["verifiedBefore"], row["verifiedLater"]), (0, 0))
        self.assertEqual(report["rows"][1]["nominal"]["firstMarginSeconds"], 5 * 3600 + 25 * 60)
        self.assertEqual(report["editionDaysBehind"], 4)
        self.assertEqual(report["latestAdvertisement"], read_lag(self.folder)["editions"][0])
        self.assertIn("cannot measure publication delay", readable_opportunities(report))

    def test_strict_cutoff_can_exclude_one_weekend_departure_but_include_the_other(self):
        at = "2026-12-18T22:16:00Z"  # 23:16 Stockholm, plus six hours
        self.observe(at, "2026-12-18")
        report = self.report(at, SAT)
        self.assertEqual([r["route"] for r in report["rows"]], ["1", "150"])
        early, late = [r["nominal"] for r in report["rows"]]
        self.assertEqual((early["scenario"], early["estimatedStarts"]), ("noSlot", []))
        self.assertEqual(early["firstAtOrAfter"], early["untilExclusive"])
        self.assertEqual(late["estimatedStarts"], ["2026-12-19T05:16:00+01:00"])
        self.assertEqual(late["firstMarginSeconds"], 44 * 60)
        self.assertEqual(report["schedule"]["firstInWindow"], late["estimatedStarts"][0])
        self.assertIn("No nominal start before departure", readable_opportunities(report))

    def test_midnight_start_counts_and_nondivisor_intervals_do_not_reset_daily(self):
        at = "2026-12-13T17:00:00Z"  # 18:00 in Stockholm
        self.observe(at)
        self.assertEqual(self.report(at, FIRST)["schedule"]["firstInWindow"], FIRST + "T00:00:00+01:00")
        for minutes in (60, 97, 180, 328, 359, 360, 361, 719, 1440):
            with self.subTest(minutes=minutes):
                # Oracle walks actual elapsed minutes across all dates. This
                # is independent of the report's per-window rounding formula.
                stamp = datetime.fromisoformat(at)
                step = timedelta(minutes=minutes)
                sequence = []
                while stamp < datetime.fromisoformat("2026-12-22T00:00:00Z"):
                    stamp += step
                    sequence.append(stamp)
                for row in self.report(at, minutes=minutes)["rows"]:
                    cutoff = datetime.fromisoformat(row["date"] + "T" + row["departure"] + ":00+01:00")
                    start = cutoff.replace(hour=0, minute=0)
                    nominal = row["nominal"]
                    self.assertEqual([datetime.fromisoformat(t) for t in nominal["estimatedStarts"]],
                                     [t for t in sequence if start <= t < cutoff])
                    self.assertEqual(datetime.fromisoformat(nominal["firstAtOrAfter"]),
                                     next(t for t in sequence if t >= cutoff))

    def test_unknown_overdue_and_simultaneous_due_do_not_extrapolate_missed_polls(self):
        empty = self.report(MIDNIGHT)
        self.assertEqual(empty["rows"][0]["nominal"]["scenario"], "unknown")
        self.assertIsNone(empty["schedule"]["firstInWindow"])
        self.assertIsNone(empty["schedule"]["distinctStartsInWindows"])
        self.assertIsNone(empty["editionDaysBehind"])
        self.observe("2026-12-13T17:00:00Z")
        due = self.report(MIDNIGHT, FIRST)
        self.assertEqual(due["schedule"]["firstInWindow"], due["asOf"])
        overdue = self.report("2026-12-13T23:00:01Z")
        self.assertIsNone(overdue["schedule"]["firstInWindow"])
        self.assertIsNone(overdue["schedule"]["distinctStartsInWindows"])
        for row in overdue["rows"]:
            self.assertEqual(row["nominal"]["scenario"], "overdue")
            self.assertIsNone(row["nominal"]["estimatedStarts"])
        self.assertEqual(self.report(CUTOFF)["rows"][0]["state"], "missed")

    def test_failed_attempt_uses_one_retry_then_regular_spacing_and_keeps_prior_gap(self):
        self.observe("2026-12-13T16:00:00Z", "2026-12-13")
        at = "2026-12-13T22:45:00Z"
        self.observe(at, None, failed=True)
        report = self.report(at, FIRST, minutes=180)
        self.assertTrue(report["schedule"]["retry"])
        self.assertEqual(report["latestSource"]["state"], "failed")
        self.assertEqual(report["latestAdvertisement"]["published"], "2026-12-13")
        self.assertEqual(report["editionDaysBehind"], 3)
        nominal = report["rows"][0]["nominal"]
        self.assertEqual(nominal["scenario"], "multipleSlots")
        self.assertEqual(nominal["estimatedStarts"], [FIRST + f"T0{h}:15:00+01:00" for h in (0, 3)])
        self.assertEqual(nominal["firstAtOrAfter"], FIRST + "T06:15:00+01:00")

    def test_actual_evidence_matches_independent_review_for_open_and_closed_windows(self):
        self.observe(MIDNIGHT)
        for at, expected in ((MIDNIGHT, "provisional"), (CUTOFF, "verified")):
            row = self.report(at, FIRST)["rows"][0]
            self.assertEqual((row["state"], row["verifiedBefore"]), (expected, 1))
            proof = read_verification(self.folder, datetime.fromisoformat(at))
            self.assertEqual(row["state"], proof["rows"][0]["state"])
        self.observe("2026-12-14T01:00:00Z", None, failed=True)
        interrupted = self.report(CUTOFF, FIRST)["rows"][0]
        self.assertEqual((interrupted["state"], interrupted["verifiedBefore"]), ("unavailable", 1))

    def test_windows_fallback_and_invalid_inputs(self):
        self.observe(MIDNIGHT)
        with patch("monitor.run.ZoneInfo", side_effect=ZoneInfoNotFoundError):
            self.assertEqual(self.report(MIDNIGHT)["asOf"], FIRST + "T00:00:00+01:00")
        for value in (59, 1441, True, 60.5):
            with self.assertRaises(ValueError):
                self.report(MIDNIGHT, minutes=value)
        with self.assertRaisesRegex(ValueError, "behind"):
            self.report("2026-12-13T22:59:59Z")
        with self.assertRaisesRegex(ValueError, "offset"):
            self.report("2026-12-14T00:00:00")
        with self.assertRaisesRegex(ValueError, "pilot covers"):
            self.report(MIDNIGHT, "2026-12-21")

    def test_completed_week_has_no_future_starts_and_no_fake_missed_checks_when_pruned(self):
        self.observe(MIDNIGHT)
        done = "2026-12-20T23:00:00Z"
        original = Store.snapshot
        with patch("monitor.store.Store.snapshot", side_effect=lambda db: {**original(db), "historyPruned": True}):
            result = self.report(done)
        self.assertEqual(result["rows"][0]["state"], "partialHistory")
        self.assertTrue(all(r["nominal"]["scenario"] == "closed" for r in result["rows"]))
        self.assertEqual(result["schedule"]["distinctStartsInWindows"], 0)
        self.assertIsNone(result["schedule"]["firstInWindow"])
        self.assertIn("Earlier history has expired", readable_opportunities(result))

    def test_edition_gap_preserved_when_second_reader_is_unavailable(self):
        self.observe(MIDNIGHT, "2026-12-11")
        with patch("monitor.verification.cross_check", return_value=None):
            report = self.report(CUTOFF)
        self.assertEqual(report["acceptedEdition"], "2026-12-10")
        self.assertEqual(report["editionDaysBehind"], 1)
        self.assertIn("1 calendar day in retained records", readable_opportunities(report))
        self.assertEqual(report["rows"][0]["state"], "unverifiedSource")

    def test_private_cli_one_snapshot_no_poll_no_mutation_and_no_synthetic_history(self):
        self.observe("2026-12-13T17:00:00Z")
        before = self.store.database.read_bytes()
        args = ["transition", "--opportunities", "--directory", str(self.folder), "--service-date", SAT]
        with (patch("monitor.verification.utcnow", return_value=datetime.fromisoformat(MIDNIGHT)),
              patch("monitor.source.fetch_latest") as source, patch("monitor.source.read_published") as signal,
              patch("monitor.store.Store.snapshot", wraps=Store.snapshot) as snapshot):
            with redirect_stdout(StringIO()) as buffer:
                self.assertEqual(main(args), 0)
            self.assertEqual(snapshot.call_count, 1)
            report = json.loads(buffer.getvalue())
            self.assertEqual(report["schedule"]["watcherStatus"], "unknown")
            self.assertEqual(len(report["rows"]), 2)
            with redirect_stdout(StringIO()) as buffer:
                self.assertEqual(main(args + ["--text"]), 0)
            self.assertEqual(buffer.getvalue().strip(), readable_opportunities(report))
            self.assertIn("Keep the computer awake", buffer.getvalue())
            self.assertEqual(snapshot.call_count, 2)
            signal.assert_not_called()
            source.assert_not_called()
        self.assertEqual(before, self.store.database.read_bytes())
        missing = self.folder / "empty"
        with self.assertRaises(sqlite3.OperationalError):
            read_opportunities(missing)
        for bad in [["watch"], ["once"], ["lag"], ["status"], ["transition", "--assessment"],
                    ["transition", "--review"], ["transition", "--service-date", "2026-12-13"]]:
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(bad + ["--opportunities", "--directory", str(missing)])
        self.assertFalse(missing.exists())

    def test_damaged_history_rejected_before_projection(self):
        self.observe(MIDNIGHT)
        with self.store.writer() as db:
            db.execute("UPDATE checks SET event='{}'")
        with self.assertRaises(IntegrityError):
            self.report(CUTOFF)
