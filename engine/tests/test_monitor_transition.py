"""Audit scheduled trips without an internet connection or a private checkpoint."""
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import datetime
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.gtfs import Journey, StopCall
from monitor.__main__ import main
from monitor.demo import archived
from monitor.run import check
from monitor.store import Store, IntegrityError
from monitor.transition import PILOT, _result, capture, read_transition, summarize

STAMP = "2026-12-10"
BEFORE = "2026-12-13T22:59:59Z"
ON_DAY = "2026-12-13T23:00:00Z"


class PilotWeek(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name))

    def observe(self, stamp=BEFORE, signal=STAMP, capture_week=True):
        return check(self.store, fetch=archived("20261210"), advertised=lambda: signal,
                     now=datetime.fromisoformat(stamp), capture_week=capture_week)

    def test_exact_weekend_and_weekday_evidence_uses_the_archived_calendar(self):
        self.observe()
        report = read_transition(self.store.directory)
        self.assertEqual(len(report["rows"]), 9)
        self.assertEqual([row["route"] for row in report["rows"]], ["600"]*5 + ["150"]*2 + ["1"]*2)
        results = report["baseline"]["evidence"]["results"]
        self.assertEqual([r["outcome"] for r in results], ["match"]*9)
        self.assertEqual([len(r["records"]) for r in results], [1]*5 + [3, 3, 1, 1])
        self.assertEqual([r["before"]["matched"] for r in report["rows"]], [1]*6 + [0, 1, 0])
        self.assertEqual(report["rows"][6]["date"], "2026-12-20")
        self.assertTrue(all(not r["onOrAfter"]["checks"] for r in report["rows"]))
        self.assertEqual(report, self.store.status(include_week=True)["pilotWeek"])

    def test_midnight_and_departure_threshold_avoid_claiming_advance_notice(self):
        self.observe()
        self.observe(ON_DAY)
        self.observe("2026-12-14T04:27:59Z")
        self.observe("2026-12-14T04:28:00Z")
        self.observe("2026-12-14T09:30:00Z", "2026-12-11")
        self.observe("2026-12-14T12:30:00Z", None)
        self.observe("2026-12-15T12:30:00Z", None)
        report = read_transition(self.store.directory)
        self.assertEqual(report["rows"][0]["onOrAfter"],
                         dict(checks=6, covered=5, current=3, measured=3, matched=3, beforeDeparture=2))
        self.assertEqual(report["rows"][0]["before"]["matched"], 1)
        self.assertEqual(report["rows"][1]["onOrAfter"]["current"], 0)
        self.assertTrue(all(r["onOrAfter"]["checks"] == 0 for r in report["rows"][2:]))

    def test_pre_upgrade_checks_do_not_gain_unobserved_measurements(self):
        self.observe(ON_DAY, capture_week=False)
        report = read_transition(self.store.directory)
        self.assertIsNotNone(report["baseline"])
        self.assertEqual(report["rows"][0]["onOrAfter"]["measured"], 0)
        self.assertEqual(report["rows"][0]["onOrAfter"]["current"], 1)
        self.assertIsNone(report["observations"][0]["evidence"])

    def test_saturday_and_sunday_require_their_own_current_checks_and_departure_cutoffs(self):
        # Replay an exact timetable against a synthetic observation clock. The
        # Sunday check is before line 150 but exactly at the line 1 departure.
        original = self.observe(ON_DAY)
        data = self.store.status()
        data["events"] = []
        for day, checked, end in [(19, "2026-12-18T23:00:00Z", 25), (20, "2026-12-20T04:16:00Z", 26)]:
            stamp = f"2026-12-{day}"
            data["events"].insert(0, {**original, "id": str(day), "checked": checked,
                                      "start": stamp, "end": f"2026-12-{end}", "published": stamp, "version": stamp})
            data["latestPublication"] = stamp
            weekend = summarize(data, None)["rows"][5:]
            self.assertEqual([r["onOrAfter"]["matched"] for r in weekend], [1, int(day == 20)] * 2)
            self.assertEqual([r["onOrAfter"]["beforeDeparture"] for r in weekend], [1, int(day == 20), 1, 0])
            self.assertEqual([r["before"]["matched"] for r in weekend], [0, 1, 0, 1])

    def test_failed_held_and_skipped_checks_are_never_current(self):
        event = self.observe(ON_DAY)
        data = self.store.status()
        for issue, status in [("source", "failed"), ("coverage", "held"), (None, "unchanged")]:
            data["events"] = [{**event, "issue": issue, "status": status, "skipped": ["2026-12-14"] if not issue else []}]
            summary = summarize(data, None)
            self.assertEqual(summary["rows"][0]["onOrAfter"]["current"], 0)
            if issue:
                self.assertIsNone(summary["observations"][0]["evidence"])
        with self.assertRaises(ValueError):
            summarize(self.store.status(mode="demo"), None)

    def test_outside_coverage_no_service_missing_and_ambiguity_have_distinct_results(self):
        row = PILOT[0]
        a = StopCall(row["fromId"], row["from"], 19680, 19680)
        b = StopCall(row["toId"], row["to"], 21540, 21540)
        j = Journey("1", row["route"], "", "", (a, b), "Blekingetrafiken")
        for expected, service in [
            ("outside", None), ("noService", []),
            ("noService", [replace(j, agency="Other")]), ("noService", [replace(j, route="150")]),
            ("missing", [replace(j, stops=(b, a))]),
            ("missing", [replace(j, stops=(replace(a, departure=19681), b))]),
            ("missing", [replace(j, stops=(replace(a, source_id="platform"), b))]),
            ("access", [replace(j, stops=(replace(a, pickup=False), b))]),
            ("access", [replace(j, stops=(a, replace(b, dropoff=False)))]),
            ("repeated", [replace(j, stops=(a, a, b))]),
            ("repeated", [replace(j, stops=(a, b, b))]),
            ("identity", [replace(j, stops=(replace(a, name="Ronneby"), b))]),
            ("approximate", [replace(j, stops=(a, replace(b, arrival=None)))]),
            ("approximate", [replace(j, stops=(replace(a, exact=False), b))]),
            ("different", [replace(j, stops=(a, replace(b, arrival=21541)))]),
            ("conflict", [j, replace(j, trip_id="2", stops=(a, replace(b, arrival=21541)))]),
            ("match", [j, replace(j, trip_id="2")]),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(_result(row, service)["outcome"], expected)

    def test_read_only_cli_preserves_history_and_never_opens_the_source(self):
        folder = self.store.directory
        with self.assertRaises(sqlite3.OperationalError):
            main(["transition", "--directory", str(folder / "absent")])
        self.assertFalse((folder / "absent").exists())
        self.assertIsNone(read_transition(folder)["baseline"])
        self.observe()
        before = self.store.database.read_bytes()
        with (redirect_stdout(StringIO()) as output, patch("monitor.source.fetch_latest") as fetch,
              patch("monitor.source.read_published") as signal):
            self.assertEqual(main(["transition", "--directory", str(folder)]), 0)
        fetch.assert_not_called()
        signal.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), read_transition(folder))
        self.assertEqual(before, self.store.database.read_bytes())

    def test_baseline_damage_preserves_the_main_dashboard_but_disables_trip_report(self):
        self.observe()
        self.assertIsNone(capture(b"not a zip", STAMP, STAMP))
        with self.store.writer() as db:
            db.execute("UPDATE baseline SET checksum = 'changed'")
        with self.assertRaises(IntegrityError):
            read_transition(self.store.directory)
        data = self.store.status(include_week=True)
        self.assertIsNone(data["pilotWeek"])
        self.assertEqual(data["events"][0]["status"], "baseline")
