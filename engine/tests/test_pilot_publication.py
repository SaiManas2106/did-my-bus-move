"""Reproduce pilot recovery using in-memory clocks and disposable checkpoints."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.tests.test_monitor_final import observe, synthetic
from monitor.__main__ import Poller
from monitor.final import read_final, readable_final
from monitor.opportunities import read_opportunities, readable_opportunities
from monitor.run import PILOT_END, PILOT_START, check, iso, next_due, poll_plan
from monitor.source import SourceError
from monitor.store import HISTORY, Store, digest


MIN = timedelta(minutes=1)
SECOND = timedelta(seconds=1)


def local(day, clock):
    return datetime.fromisoformat(f"2026-12-{day}T{clock}+01:00")


def accepted(when, signal=None):
    return {"start": when.astimezone(PILOT_START.tzinfo).date().isoformat(),
            "checked": iso(when), "status": "unchanged", "published": signal, "version": "2026-12-14"}


class PublicationTiming(unittest.TestCase):
    def test_middle_of_night_in_all_seven_remaining_windows(self):
        for day in range(16, 21):
            morning = local(day, "02:05:21")
            for signal in (None, "2026-12-15", "2026-12-13"):
                event = accepted(morning, signal)
                plan = poll_plan(event, 360, pilot_windows=True)
                self.assertEqual(plan.regular, morning + 180 * MIN)
                self.assertEqual(plan.publication_cutoff, local(day, "05:28" if day < 19 else "05:16"))
                self.assertEqual(plan.due, plan.publication_cutoff - 45 * MIN)
                self.assertEqual(next_due(event, 360, pilot_windows=True), plan.due)
                # If that request fails, a further retry could still complete.
                failed = {"checked": iso(plan.due + 2 * MIN), "status": "failed"}
                self.assertEqual(next_due(failed, 360, pilot_windows=True),
                                 plan.publication_cutoff - 13 * MIN)
                # Persistent misalignment can support a second, distinct
                # weekend opportunity, never a loop within the same cutoff.
                another = poll_plan(accepted(plan.due, signal), 360, pilot_windows=True)
                if day < 19:
                    self.assertIsNone(another.publication_cutoff)
                else:
                    self.assertEqual(another.publication_cutoff, local(day, "06:00"))
                    self.assertEqual(another.due, local(day, "05:31"))
                    final = poll_plan(accepted(another.due), 360, pilot_windows=True)
                    self.assertIsNone(final.publication_cutoff)

    def test_exclusive_cutoff_and_minimum_interval(self):
        # A regular poll plus a 30-minute retry ending exactly at 05:28
        # cannot establish timely evidence. One second earlier still can.
        threshold = local(16, "01:58")
        for when, due in ((threshold - SECOND, local(16, "04:57:59")),
                          (threshold, local(16, "04:43")),
                          (local(16, "03:44"), local(16, "04:44")),
                          (local(16, "04:27:59"), local(16, "05:27:59")),
                          (local(16, "04:28"), local(16, "07:28"))):
            self.assertEqual(next_due(accepted(when), 360, pilot_windows=True), due)
        for minutes in (60, 61, 110, 179, 180, 360, 1440):
            when = local(16, "04:00")
            plan = poll_plan(accepted(when), minutes, pilot_windows=True)
            self.assertGreaterEqual(plan.due - when, 60 * MIN)
            self.assertLessEqual(plan.due - when, min(minutes, 180) * MIN)
            self.assertEqual(plan.publication_cutoff is None, minutes == 60)

    def test_ordinary_schedule_unaffected_when_no_recovery_is_needed_or_permitted(self):
        when = local(16, "03:00")
        event = accepted(when)
        self.assertEqual(next_due(event, 360), when + 360 * MIN)
        for changes in ({"published": event["version"]}, {"version": None},
                        {"status": "held"}, {"start": "2026-12-15"}):
            self.assertEqual(next_due({**event, **changes}, 360, pilot_windows=True),
                             when + 180 * MIN)
        for day in (13, 21):
            outside = local(day, "03:00")
            self.assertEqual(next_due(accepted(outside), 360, pilot_windows=True), outside + 360 * MIN)
        for status in ("baseline", "updated", "reissued", "unchanged"):
            self.assertEqual(next_due({**event, "status": status}, 360, pilot_windows=True),
                             local(16, "04:43"))

    def test_waking_after_the_cutoff_drops_only_the_acceleration(self):
        event = accepted(local(16, "03:00"))
        self.assertEqual(next_due(event, 360, pilot_windows=True, now=local(16, "05:27:59")),
                         local(16, "04:43"))
        self.assertEqual(next_due(event, 360, pilot_windows=True, now=local(16, "05:28")),
                         local(16, "06:00"))
        event = accepted(local(20, "03:00"))
        self.assertEqual(next_due(event, 360, pilot_windows=True, now=local(20, "05:16")),
                         local(20, "05:15"))
        self.assertEqual(next_due(event, 360, pilot_windows=True, now=PILOT_END), local(20, "09:00"))

    def test_every_minute_alignment_fits_history_even_if_publication_never_matches(self):
        maximum = 0
        for offset in range(180):
            when = PILOT_START + offset * MIN
            starts, cutoffs = 0, set()
            while when < PILOT_END:
                plan = poll_plan(accepted(when), 360, pilot_windows=True, now=when)
                self.assertGreaterEqual(plan.due - when, 60 * MIN)
                if plan.publication_cutoff:
                    self.assertLess(plan.due, plan.publication_cutoff)
                    self.assertNotIn(plan.publication_cutoff, cutoffs)
                    cutoffs.add(plan.publication_cutoff)
                starts += 1
                when = plan.due
            maximum = max(maximum, starts)
        self.assertEqual(maximum, 53)
        self.assertLess(maximum, HISTORY)


class PublicationRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = synthetic()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.store = Store(self.folder)
        self.time = local(16, "02:05:21")
        self.event = observe(self.store, iso(self.time), self.payload, signal=None)

    def watcher(self):
        return Poller(self.store, 360, pilot_windows=True, now=lambda: self.time)

    def test_one_snapshot_agrees_with_watcher_without_credit_or_writes(self):
        watcher = self.watcher()
        before = self.store.database.read_bytes()
        with patch("monitor.source.fetch_latest") as fetch, patch("monitor.source.read_published") as signal:
            report = read_final(self.folder, self.time, pilot_windows=True)
            opportunities = read_opportunities(self.folder, self.time, pilot_windows=True)
            ordinary = read_final(self.folder, self.time)
            fetch.assert_not_called()
            signal.assert_not_called()
        self.assertEqual(before, self.store.database.read_bytes())
        self.assertEqual(watcher.status()["nextCheck"], iso(local(16, "04:43")))
        schedule = report["schedule"]
        self.assertEqual(schedule, opportunities["schedule"])
        self.assertEqual(schedule["publicationRecheck"], {
            "due": "2026-12-16T04:43:00+01:00", "regular": "2026-12-16T05:05:21+01:00",
            "untilExclusive": "2026-12-16T05:28:00+01:00"})
        self.assertEqual(schedule["estimatedNext"], schedule["publicationRecheck"]["due"])
        self.assertFalse(schedule["retry"])
        self.assertIsNone(ordinary["schedule"]["publicationRecheck"])
        self.assertEqual(report["summary"], ordinary["summary"])
        self.assertEqual(report["summary"]["timelyVerified"], 0)
        self.assertFalse(report["readiness"]["passengerAlertsAuthorized"])
        self.assertEqual(report["rows"][2]["retries"], [])
        self.assertIn("Publication unconfirmed", readable_final(report))
        self.assertIn("Publication unconfirmed", readable_opportunities(opportunities))

    def test_recovery_rechecks_once_after_restart_and_only_actual_completion_counts(self):
        watcher, stale = self.watcher(), self.watcher()
        calls = []

        def fetch(folder, *_args, **_kwargs):
            calls.append(self.time)
            if len(calls) == 1:
                raise SourceError()
            path = folder / "simulation.zip"
            path.write_bytes(self.payload)
            return {"path": path, "date": "2026-12-14", "sha256": digest(self.payload)}

        with patch("monitor.run.utcnow", side_effect=lambda: self.time), redirect_stdout(StringIO()), \
                patch("monitor.source.fetch_latest", side_effect=fetch), \
                patch("monitor.source.read_published", return_value="2026-12-14") as signal:
            self.time = watcher.due - SECOND
            self.assertIsNone(check(self.store, capture_week=True, scheduled_interval=360, pilot_windows=True))
            self.assertEqual(signal.call_count, 0)
            self.assertEqual(self.watcher().due, watcher.due)
            self.time += SECOND
            watcher.step()
            stale.step()
            self.watcher().step()
            self.assertEqual(calls, [local(16, "04:43")])
            self.assertEqual(watcher.due, local(16, "05:13"))
            self.time = watcher.due
            self.watcher().step()
            watcher.step()
            self.assertEqual(signal.call_count, 2)
        self.assertEqual(calls, [local(16, "04:43"), local(16, "05:13")])
        self.assertEqual(watcher.due, local(16, "08:13"))
        self.assertEqual(watcher.status()["events"][-1], self.event)
        provisional = read_final(self.folder, self.time, pilot_windows=True)
        self.assertEqual(provisional["rows"][2]["state"], "provisional")
        self.assertIsNone(provisional["schedule"]["publicationRecheck"])
        closed = read_final(self.folder, local(16, "05:28"), pilot_windows=True)
        self.assertEqual(closed["summary"]["timelyVerified"], 1)
        self.assertEqual(closed["rows"][2]["attemptsBefore"], 3)
        self.assertEqual(closed["rows"][2]["retries"][0]["nextStatus"], "unchanged")
        self.assertFalse(closed["readiness"]["passengerAlertsAuthorized"])

    def test_slow_recovery_completed_at_departure_is_late_and_sets_the_new_clock(self):
        watcher = self.watcher()
        self.time = watcher.due

        def delayed(folder, *_args, **_kwargs):
            self.assertEqual(self.time, local(16, "04:43"))
            self.time = local(16, "05:28")
            path = folder / "simulation.zip"
            path.write_bytes(self.payload)
            return {"path": path, "date": "2026-12-14", "sha256": digest(self.payload)}

        with patch("monitor.run.utcnow", side_effect=lambda: self.time), redirect_stdout(StringIO()), \
                patch("monitor.source.fetch_latest", side_effect=delayed), \
                patch("monitor.source.read_published", return_value="2026-12-14"):
            watcher.step()
        report = read_final(self.folder, self.time, pilot_windows=True)
        row = report["rows"][2]
        self.assertEqual(row["state"], "late")
        self.assertEqual(row["lastLater"]["secondsToDeparture"], 0)
        self.assertEqual(report["summary"]["timelyVerified"], 0)
        self.assertEqual(report["history"]["retained"], 2)
        self.assertIsNone(report["schedule"]["publicationRecheck"])
        self.assertEqual(watcher.due, local(16, "08:28"))
        self.assertEqual(watcher.due, self.watcher().due)
