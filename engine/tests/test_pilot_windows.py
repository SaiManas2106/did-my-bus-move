"""Exercise the pilot cadence with isolated storage, synthetic clocks and local fixtures."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monitor.__main__ import main, Poller
from monitor.demo import archived
from monitor.opportunities import read_opportunities
from monitor.run import ClockRollback, PILOT_END, PILOT_START, check, iso, next_due
from monitor.source import SourceError
from monitor.store import HISTORY, Store
from monitor.verification import read_verification

MIN = timedelta(minutes=1)
HOUR = 60 * MIN


class PilotWindows(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.store = Store(self.folder)
        self.time = PILOT_START

    def watcher(self, interval=360, enabled=True):
        return Poller(self.store, interval, now=lambda: self.time, pilot_windows=enabled)

    def save(self, at, status="unchanged"):
        event = {"status": status, "checked": iso(at), "version": None, "published": None, "issue": None}
        with self.store.writer() as db:
            Store.save(db, event)
        return event

    def test_exact_boundaries_normal_interval_and_no_extra_end_poll(self):
        self.time = PILOT_START - MIN
        self.save(PILOT_START - 5 * HOUR)
        watcher = self.watcher()
        self.assertEqual((watcher.interval, watcher.due), (360, PILOT_START))
        self.time = PILOT_START
        self.assertEqual((watcher.interval, watcher.due), (180, PILOT_START))
        self.assertEqual(self.watcher(enabled=False).due, PILOT_START + HOUR)
        self.time = PILOT_END - 3 * HOUR
        self.save(self.time)
        watcher = self.watcher()
        # A check at 06:00 is already too late. Keep the six-hour deadline.
        self.assertEqual(watcher.due, PILOT_END + 3 * HOUR)
        with patch("monitor.__main__.check") as fetch:
            self.time = PILOT_END
            watcher.step()
            fetch.assert_not_called()
        self.assertEqual(watcher.status()["intervalMinutes"], 360)
        self.assertEqual(watcher.status()["nextCheck"], iso(PILOT_END + 3 * HOUR))

    def test_custom_cadence_can_be_shorter_and_resumes_after_the_pilot(self):
        self.save(self.time)
        for minutes in (60, 120, 179, 180, 181, 360, 720, 1440):
            watcher = self.watcher(minutes)
            self.assertEqual(watcher.due, self.time + min(180, minutes) * MIN)
            self.assertEqual(watcher.interval, min(180, minutes))
        self.time = PILOT_END - HOUR
        self.save(self.time)
        self.assertEqual(self.watcher(720).due, self.time + 12 * HOUR)
        self.time = PILOT_END
        self.assertEqual(self.watcher(720).interval, 720)
        self.assertEqual(self.watcher(120).interval, 120)

    def test_sleep_past_pilot_cancels_only_the_temporary_slot(self):
        self.time = PILOT_END - 4 * HOUR
        self.save(self.time)
        watcher = self.watcher()
        self.assertEqual(watcher.due, PILOT_END - HOUR)
        self.time = PILOT_END + MIN
        self.assertEqual(watcher.due, PILOT_END + 2 * HOUR)
        self.assertEqual(self.watcher().due, watcher.due)
        with patch("monitor.__main__.check") as fetch:
            watcher.step()
            fetch.assert_not_called()

    def test_only_one_actual_check_after_sleep_restart_and_stale_watcher(self):
        self.assertEqual(self.watcher().due, self.time)
        self.time += HOUR
        initial = check(self.store, fetch=archived("20261210"), now=self.time, capture_week=True,
                        advertised=lambda: "2026-12-10")
        watcher = self.watcher()
        stale = self.watcher()
        self.time += 11 * HOUR
        calls = []

        def observe(store, **kwargs):
            def signal():
                calls.append(self.time)
                return "2026-12-10"
            return check(store, fetch=archived("20261210"), now=self.time, advertised=signal, **kwargs)

        with patch("monitor.__main__.check", side_effect=observe), redirect_stdout(StringIO()):
            watcher.step()
            stale.step()
            self.watcher().step()
            self.assertEqual(calls, [self.time])
            self.assertEqual(watcher.due, stale.due)
            self.assertEqual(self.watcher().due, self.time + 3 * HOUR)
            self.time += 3 * HOUR
            watcher.step()
            watcher.step()
            self.assertEqual(calls, [self.time - 3 * HOUR, self.time])
        events = self.store.status()["events"]
        self.assertEqual(len(events), 3)
        self.assertEqual(events[-1], initial)
        self.assertTrue(all("pilotVerification" in e for e in events))
        self.assertEqual(len({e["checked"] for e in events}), 3)

    def test_recorded_and_uncommitted_retries_cross_the_last_boundary(self):
        self.time = PILOT_END - 10 * MIN
        self.save(self.time, "failed")
        watcher = self.watcher()
        self.assertEqual(watcher.due, PILOT_END + 20 * MIN)
        self.time = PILOT_END
        self.assertEqual(watcher.due, self.watcher().due)
        self.assertEqual(watcher.interval, 360)
        for failure in (ClockRollback(), sqlite3.OperationalError()):
            self.time = watcher.due
            with patch("monitor.__main__.check", side_effect=failure), redirect_stderr(StringIO()):
                watcher.step()
            self.assertEqual(watcher.due, self.time + 30 * MIN)
            self.assertTrue(watcher.status()["retrying"])
            self.assertEqual(len(self.store.status()["events"]), 1)

    def test_failed_fetch_retries_once_and_reanchors_at_recovery(self):
        watcher = self.watcher()
        calls = []

        def observe(store, **kwargs):
            def unavailable(*_args, **_kw):
                raise SourceError()
            calls.append(self.time)
            source = unavailable if len(calls) == 1 else archived("20261210")
            return check(store, fetch=source, now=self.time, advertised=lambda: "2026-12-10", **kwargs)

        with patch("monitor.__main__.check", side_effect=observe), redirect_stdout(StringIO()):
            watcher.step()
            self.assertEqual(watcher.due, PILOT_START + 30 * MIN)
            self.assertEqual(self.watcher().due, watcher.due)
            self.time += 29 * MIN
            watcher.step()
            self.assertEqual(len(calls), 1)
            self.time += MIN
            watcher.step()
        self.assertEqual(len(calls), 2)
        self.assertEqual(watcher.due, self.time + 3 * HOUR)
        self.assertEqual(self.watcher(enabled=False).due, self.time + 6 * HOUR)
        self.assertEqual([e["status"] for e in watcher.status()["events"]], ["baseline", "failed"])

    def test_first_start_is_never_accelerated_before_midnight(self):
        for offset in (120, 179, 180, 181, 359, 360, 361, 450):
            previous = PILOT_START - offset * MIN
            event = {"status": "unchanged", "checked": iso(previous)}
            expected = (previous + 6 * HOUR if offset >= 360 else max(previous + 3 * HOUR, PILOT_START))
            self.assertEqual(next_due(event, 360, pilot_windows=True), expected)
        with self.assertRaisesRegex(ValueError, "offset"):
            next_due({"status": "unchanged", "checked": "2026-12-14T00:00:00"}, 360, pilot_windows=True)

    def test_watcher_cli_opts_in_only_for_this_process_and_does_not_create_a_second_watcher(self):
        # Stop at the server factory. Neither a real listener nor a polling
        # thread should be needed to verify that the switch reaches Poller.
        original = self.store.database.read_bytes()
        for extra, expected in (([], False), (["--pilot-windows"], True)):
            with (patch("monitor.__main__.Poller", wraps=Poller) as factory,
                  patch("monitor.__main__.server", side_effect=OSError("test boundary")),
                  patch("monitor.__main__.check") as fetch, self.assertRaisesRegex(OSError, "test boundary")):
                main(["watch", "--directory", str(self.folder), *extra])
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(factory.call_args.args[1], 360)
            self.assertIs(factory.call_args.kwargs["pilot_windows"], expected)
            fetch.assert_not_called()
        self.assertEqual(self.store.database.read_bytes(), original)

    def test_full_default_pilot_fits_retention_and_shared_weekend_polls_count_once(self):
        self.time = PILOT_START - 3 * HOUR
        event = self.save(self.time)
        starts = []
        first_after = None
        with self.store.writer() as db:
            while True:
                self.time = next_due(event, 360, pilot_windows=True)
                if self.time >= PILOT_END:
                    first_after = self.time
                    break
                starts.append(self.time)
                event = {"status": "unchanged", "checked": iso(self.time)}
                Store.save(db, event)
        self.assertEqual(len(starts), 50)
        self.assertEqual(first_after, PILOT_END + 3 * HOUR)
        self.assertEqual(HISTORY, 60)
        saved = self.store.status()
        self.assertEqual(len(saved["events"]), 51)
        self.assertFalse(saved.get("historyPruned"))
        self.assertEqual(saved["events"][-1]["checked"], iso(PILOT_START - 3 * HOUR))

    def test_cli_matches_watcher_and_reports_use_a_single_read_only_snapshot(self):
        self.time = PILOT_START - 3 * HOUR
        check(self.store, fetch=archived("20261210"), now=self.time, capture_week=True,
              advertised=lambda: "2026-12-10")
        self.time = PILOT_START
        before = self.store.database.read_bytes()
        args = ["transition", "--directory", str(self.folder), "--pilot-windows"]
        with (patch("monitor.__main__.utcnow", return_value=self.time),
              patch("monitor.verification.utcnow", return_value=self.time),
              patch("monitor.source.fetch_latest") as fetch):
            with redirect_stdout(StringIO()) as out:
                main(args + ["--review"])
            review = json.loads(out.getvalue())
            with redirect_stdout(StringIO()) as out:
                main(args + ["--opportunities"])
            report = json.loads(out.getvalue())
            proof = read_verification(self.folder, self.time, pilot_windows=True)
            fetch.assert_not_called()
        self.assertEqual(self.store.database.read_bytes(), before)
        self.assertEqual(report["schedule"]["estimatedNext"], review["estimatedNext"])
        self.assertEqual(proof["estimatedNext"], review["estimatedNext"])
        self.assertEqual(self.watcher().due, datetime.fromisoformat(review["estimatedNext"]))
        self.assertEqual(report["schedule"]["intervalMinutes"], review["intervalMinutes"])
        self.assertEqual(review["intervalMinutes"], 180)
        self.assertEqual([r["intervalRisk"] for r in review["rows"]], [False] * 9)
        self.assertEqual(report["schedule"]["distinctStartsInWindows"], 14)
        self.assertEqual([len(r["nominal"]["estimatedStarts"]) for r in report["rows"]], [2] * 9)
        self.assertTrue(all(r["state"] == "pending" for r in report["rows"]))
        self.assertEqual(report["rows"][-1]["nominal"]["firstAtOrAfter"], "2026-12-20T09:00:00+01:00")

    def test_start_projection_crosses_midnight_and_a_delayed_check_can_leave_one_chance(self):
        self.time = PILOT_START - 8 * HOUR
        check(self.store, fetch=archived("20261210"), now=self.time, capture_week=True,
              advertised=lambda: "2026-12-10")
        regular = read_opportunities(self.folder, self.time)
        fast = read_opportunities(self.folder, self.time, pilot_windows=True)
        self.assertEqual(fast["schedule"]["intervalMinutes"], 360)
        self.assertEqual(fast["schedule"]["estimatedNext"], regular["schedule"]["estimatedNext"])
        self.assertEqual(fast["schedule"]["firstInWindow"], "2026-12-14T01:00:00+01:00")
        self.assertEqual(regular["schedule"]["firstInWindow"], "2026-12-14T04:00:00+01:00")
        self.time = PILOT_START + 2 * HOUR
        check(self.store, fetch=archived("20261210"), now=self.time, capture_week=True,
              advertised=lambda: "2026-12-10")
        report = read_opportunities(self.folder, self.time, pilot_windows=True)
        self.assertEqual(report["rows"][1]["nominal"]["estimatedStarts"], ["2026-12-15T02:00:00+01:00",
                                                                            "2026-12-15T05:00:00+01:00"])
        self.time += 45 * MIN
        check(self.store, fetch=archived("20261210"), now=self.time, capture_week=True,
              advertised=lambda: "2026-12-10")
        report = read_opportunities(self.folder, self.time, pilot_windows=True)
        self.assertEqual(report["rows"][1]["nominal"]["scenario"], "oneSlot")

    def test_cli_rejects_unrelated_commands_before_opening_storage(self):
        untouched = self.folder / "none"
        for args in (["once"], ["serve"], ["status"], ["rebaseline"], ["lag"], ["transition"],
                     ["transition", "--assessment"], ["watch", "--interval-minutes", "59"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main([*args, "--pilot-windows", "--directory", str(untouched)])
        self.assertFalse(untouched.exists())
