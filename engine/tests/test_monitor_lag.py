"""Retention, unavailable signals and date boundaries in local lag reports."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monitor.__main__ import main
from monitor.lag import publication_lag, read_lag
from monitor.run import iso
from monitor.store import HISTORY, IntegrityError, Store

OLD = "2026-12-10"
SIGNAL = "2026-12-11"
LATER = "2026-12-12"
TARGET = "2026-12-14"
START = datetime.fromisoformat("2026-12-12T16:00:00Z")


def event(hours, published=SIGNAL, version=OLD, status="unchanged", **fields):
    return {"checked": iso(START + timedelta(hours=hours)), "published": published,
            "version": version, "digest": "a" * 64, "status": status, "issue": None,
            "start": LATER, "end": "2026-12-18", "skipped": [], **fields}


def report(*rows, **kw):
    return publication_lag({"mode": "local", "events": list(reversed(rows)), **kw})


class Lag(unittest.TestCase):
    def test_open_gap_stops_at_last_older_check_and_counts_unavailable_checks(self):
        data = report(event(0), event(6, None), event(7, status="failed", issue="source"),
                      event(11, version=SIGNAL, status="held", issue="coverage"))
        self.assertEqual((data["checks"], data["missingSignals"], data["unusableChecks"]), (4, 1, 2))
        self.assertEqual(data["longestGapSeconds"], 6 * 3600)
        self.assertEqual(data["editions"], [{
            "published": SIGNAL, "firstSignal": iso(START), "lastBehind": event(6)["checked"],
            "outcome": "pending", "acceptedAt": None, "acceptedVersion": None,
            "behindChecks": 2, "spanSeconds": 6 * 3600, "waitSeconds": None,
        }])
        self.assertEqual(data["transition"]["currentChecks"], 0)
        self.assertEqual(data["transition"]["coveringChecks"], 2)

    def test_exact_arrival_without_fresh_signal_closes_once_but_does_not_count_as_current(self):
        data = report(event(0), event(1), event(3, None, SIGNAL, "updated"),
                      event(9, version=SIGNAL, status="reissued"))
        edition, = data["editions"]
        self.assertEqual((edition["outcome"], edition["waitSeconds"]), ("accepted", 10800))
        self.assertEqual(edition["spanSeconds"], 3600)
        self.assertEqual(edition["acceptedAt"], event(3)["checked"])
        self.assertEqual(data["transition"]["firstCurrent"], event(9)["checked"])

    def test_skipped_edition_closes_separately_and_never_yields_an_exact_wait(self):
        newest, older = report(event(0), event(1, LATER), event(2, LATER, LATER))["editions"]
        self.assertEqual((older["outcome"], older["acceptedVersion"]), ("superseded", LATER))
        self.assertIsNone(older["waitSeconds"])
        self.assertEqual(newest["waitSeconds"], 3600)
        self.assertEqual(older["acceptedAt"], newest["acceptedAt"])

    def test_immediate_and_failed_only_checks_have_no_measurable_wait(self):
        exact, = report(event(0, version=SIGNAL))["editions"]
        failed, = report(event(0, status="failed", issue="source"))["editions"]
        self.assertEqual([exact["outcome"], failed["outcome"]], ["accepted", "unknown"])
        for entry in exact, failed:
            self.assertIsNone(entry["waitSeconds"])
            self.assertIsNone(entry["spanSeconds"])
        self.assertEqual(report()["editions"], [])
        self.assertIsNone(report()["firstCheck"])
        self.assertEqual(report(event(1, None))["editions"], [])

    def test_cutover_is_stockholm_midnight_and_window_must_include_service(self):
        rows = [event(30, version=SIGNAL, skipped=[TARGET]),
                event(31, version=SIGNAL), event(57, version=SIGNAL, start="2026-12-15")]
        data = report(*rows)
        self.assertEqual(data["transition"], {
            "date": TARGET, "checksBefore": 1, "checksOnOrAfter": 2,
            "lastBefore": rows[0]["checked"], "firstOnOrAfter": rows[1]["checked"],
            "coveringChecks": 1, "currentChecks": 1, "firstCurrent": rows[1]["checked"]})

    def test_clock_or_source_regressions_and_replays_cannot_give_local_readings(self):
        for rows in ([event(6), event(2)], [event(0, LATER), event(1, SIGNAL)],
                     [event(0, version=SIGNAL), event(3)], [event(0, TARGET)],
                     [event(0, checked="2026-12-12T18:00:00")]):
            with self.assertRaises(ValueError):
                report(*rows)
        for data in ({"mode": "demo"}, {"mode": "local", "simulation": True}):
            with self.assertRaises(ValueError):
                publication_lag(data)

    def test_same_second_order_is_stable_and_only_one_check_has_no_duration(self):
        data = report(event(0), event(0, version=SIGNAL))
        self.assertEqual(data["longestGapSeconds"], 0)
        self.assertEqual(data["editions"][0]["waitSeconds"], 0)
        self.assertIsNone(report(event(0, version=SIGNAL))["editions"][0]["waitSeconds"])

    def test_retention_reports_a_remembered_signal_without_an_invented_start(self):
        with TemporaryDirectory() as folder:
            store = Store(Path(folder))
            with store.writer() as db:
                store.save_progress(db, {"published": SIGNAL})
                store.save(db, event(0))
                for i in range(HISTORY):
                    store.save(db, event(i + 1, None))
            lag = read_lag(Path(folder))
            self.assertTrue(lag["historyPruned"])
            self.assertEqual(lag["checks"], HISTORY)
            entry, = lag["editions"]
            self.assertEqual(entry["outcome"], "unknown")
            self.assertIsNone(entry["firstSignal"])
            self.assertIsNone(entry["waitSeconds"])
            self.assertIsNone(entry["lastBehind"])

    def test_cli_is_read_only_even_when_the_path_does_not_exist(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "monitor"
            with self.assertRaises(sqlite3.OperationalError):
                main(["lag", "--directory", str(folder)])
            self.assertFalse(folder.exists())
            store = Store(folder)
            with store.writer() as db:
                store.save(db, event(0))
            before = store.database.read_bytes()
            with (redirect_stdout(StringIO()) as output, patch("monitor.source.fetch_latest") as fetch,
                  patch("monitor.source.read_published") as signal):
                self.assertEqual(main(["lag", "--directory", str(folder), "--service-date", LATER]), 0)
            self.assertEqual(store.database.read_bytes(), before)
            self.assertEqual(json.loads(output.getvalue()), publication_lag(store.status(), LATER))
            signal.assert_not_called()
            fetch.assert_not_called()
            with self.assertRaises(ValueError):
                read_lag(folder, "2026-02-31")
            with store.writer() as db:
                db.execute("UPDATE checks SET event=replace(event, '2026-12-11', '2026-12-12')")
            with self.assertRaises(IntegrityError):
                read_lag(folder)
