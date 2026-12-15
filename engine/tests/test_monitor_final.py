"""An isolated checkpoint and simulated service times exercise the pilot-week report."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from monitor.__main__ import main
from monitor.final import read_final, readable_final
from monitor.run import check
from monitor.source import SourceError
from monitor.store import HISTORY, IntegrityError, Store, digest
from monitor.transition import PILOT

SOURCE = Path(__file__).resolve().parents[2] / "validation/archive/fixtures/blekinge-20261210.zip"
FIRST = "2026-12-14"
CUTOFF = "2026-12-14T04:28:00Z"
LAST = "2026-12-20T05:00:00Z"


def synthetic(version=FIRST, change=False):
    """Use the archive's calendar and vary only the edition and one target arrival."""
    data = BytesIO()
    with ZipFile(SOURCE) as src, ZipFile(data, "w", ZIP_DEFLATED) as out:
        for name in src.namelist():
            content = src.read(name)
            if name == "feed_info.txt":
                content = content.replace(b"2026-12-10", version.encode())
            if change and name == "stop_times.txt":
                content = content.replace(b",05:59:00,05:59:00,740020510,", b",06:01:00,06:01:00,740020510,")
            out.writestr(name, content)
    return data.getvalue()


def observe(store, at, payload, version=FIRST, signal=FIRST, capture=True, start=None):
    def fetch(folder, *_args, **_kw):
        if payload is None:
            raise SourceError()
        path = folder / "simulation.zip"
        path.write_bytes(payload)
        return {"path": path, "date": version, "sha256": digest(payload)}
    return check(store, now=datetime.fromisoformat(at), fetch=fetch, advertised=lambda: signal,
                 capture_week=capture, start=date.fromisoformat(start) if start else None)


class FinalWeek(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = synthetic()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.store = Store(self.folder)

    def report(self, at=LAST, **options):
        result = read_final(self.folder, datetime.fromisoformat(at), **options)
        self.assertEqual(len(result["rows"]), 9)
        self.assertEqual(sum(result["summary"]["states"].values()), 9)
        self.assertFalse(result["readiness"]["passengerAlertsAuthorized"])
        self.assertEqual([(r["date"], r["route"]) for r in result["rows"]],
                         sorted([(r["date"], r["route"]) for r in PILOT]))
        return result

    def test_empty_history_becomes_incomplete_only_after_final_cutoff(self):
        preview = self.report("2026-12-13T21:00:00Z")
        self.assertEqual(preview["status"], "provisional")
        self.assertEqual(preview["summary"]["states"]["pending"], 9)
        self.assertEqual(preview["summary"]["maximumTimely"], 9)
        self.assertEqual(preview["summary"]["archiveMatches"], 0)
        self.assertIsNone(preview["schedule"]["firstInWindow"])
        self.assertIn("Last accepted unknown", readable_final(preview))
        ended = self.report()
        self.assertEqual(ended["status"], "incomplete")
        self.assertEqual(ended["summary"]["states"]["missed"], 9)
        self.assertEqual(ended["summary"]["maximumTimely"], 0)
        self.assertTrue(ended["readiness"]["allWindowsClosed"])
        self.assertEqual(ended["readiness"]["unresolved"], ["missed"])

    def test_complete_requires_all_nine_and_closure_even_with_verified_archive(self):
        # The same two readers inspect each retained copy on the service date.
        for day in range(14, 21):
            observe(self.store, f"2026-12-{day}T00:30:00Z", self.payload)
        open_week = self.report("2026-12-20T04:59:59Z", pilot_windows=True)
        self.assertEqual(open_week["status"], "provisional")
        self.assertEqual(open_week["summary"]["archiveMatches"], 9)
        self.assertEqual(open_week["summary"]["timelyVerified"], 8)
        self.assertEqual(open_week["summary"]["open"], 1)
        self.assertEqual(open_week["rows"][-1]["state"], "provisional")
        self.assertEqual(open_week["schedule"]["intervalMinutes"], 180)
        complete = self.report(pilot_windows=True)
        self.assertEqual(complete["status"], "complete")
        self.assertEqual(complete["summary"]["timelyVerified"], 9)
        self.assertTrue(complete["readiness"]["allTimelyVerified"])
        self.assertEqual(complete["readiness"]["unresolved"], [])
        self.assertEqual(complete["schedule"]["intervalMinutes"], 360)
        self.assertEqual(complete["history"]["retained"], 7)
        self.assertEqual(sum(r["attemptsBefore"] for r in complete["rows"]), 9)
        self.assertTrue(all(r["lastBefore"]["secondsToDeparture"] > 0 for r in complete["rows"]))
        self.assertEqual(self.report()["summary"], complete["summary"])

    def test_missing_retry_and_late_completion_do_not_create_timely_evidence(self):
        observe(self.store, "2026-12-14T01:10:00Z", None)
        first = self.report("2026-12-14T01:13:00Z")["rows"][0]["retries"][0]
        self.assertEqual(first["due"], "2026-12-14T02:40:00+01:00")
        self.assertTrue(first["dueBeforeDeparture"])
        self.assertIsNone(first["nextCompletion"])
        self.assertIsNone(first["nextBeforeDeparture"])
        observe(self.store, CUTOFF, self.payload)
        report = self.report()
        retry, = report["rows"][0]["retries"]
        self.assertEqual(retry["nextCompletion"], "2026-12-14T05:28:00+01:00")
        self.assertFalse(retry["nextBeforeDeparture"])
        self.assertEqual(report["rows"][0]["state"], "late")
        self.assertEqual(report["summary"]["timelyVerified"], 0)
        self.assertIn("next recorded completion 2026-12-14T05:28", readable_final(report))

    def test_repeated_failures_respect_service_midnight_and_separate_weekend_cutoffs(self):
        for at in ("2026-12-19T22:59:59Z", "2026-12-19T23:00:00Z", "2026-12-20T03:46:00Z"):
            observe(self.store, at, None)
        observe(self.store, "2026-12-20T04:20:00Z", self.payload)
        early, late = self.report()["rows"][-2:]
        first, retry = early["retries"]
        self.assertEqual(first["nextStatus"], "failed")
        self.assertTrue(first["nextBeforeDeparture"])
        self.assertFalse(retry["dueBeforeDeparture"])
        self.assertFalse(retry["nextBeforeDeparture"])
        self.assertTrue(late["retries"][1]["dueBeforeDeparture"])
        self.assertTrue(late["retries"][1]["nextBeforeDeparture"])
        self.assertEqual((early["state"], late["state"]), ("late", "verified"))

    def test_exact_weekend_cutoff_is_late_for_one_line_and_timely_for_the_other(self):
        observe(self.store, "2026-12-20T04:16:00Z", self.payload)
        report = self.report()
        early, late = report["rows"][-2:]
        self.assertEqual((early["route"], early["state"], early["lastLater"]["secondsToDeparture"]),
                         ("1", "late", 0))
        self.assertEqual((late["route"], late["state"], late["lastBefore"]["secondsToDeparture"]),
                         ("150", "verified", 44 * 60))
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["summary"]["states"]["missed"], 7)
        self.assertEqual(report["summary"]["maximumTimely"], 1)

    def test_early_archive_match_cannot_fill_a_day_or_credit_a_future_check(self):
        observe(self.store, "2026-12-13T21:00:00Z", synthetic("2026-12-10"),
                version="2026-12-10", signal="2026-12-10")
        self.assertEqual(self.report(CUTOFF)["summary"]["archiveMatches"], 9)
        self.assertEqual(self.report(CUTOFF)["rows"][0]["state"], "missed")
        with self.assertRaisesRegex(ValueError, "behind"):
            self.report("2026-12-13T20:59:59Z")
        with self.assertRaisesRegex(ValueError, "offset"):
            self.report("2026-12-13T21:00:00")

    def test_midnight_crossing_and_lagged_or_missing_publication_never_earn_credit(self):
        for params, state, reason in [
                ({"start": "2026-12-13"}, "unverified", "outsideWindow"),
                ({"signal": "2026-12-13"}, "unverified", "match"),
                ({"signal": None}, "unverified", "noSignal"),
                ({"capture": False}, "unverified", "noCapture"),
                ({"version": "2026-12-10"}, "lag", "behind")]:
            with self.subTest(params=params), TemporaryDirectory() as work:
                store = Store(Path(work))
                payload = synthetic(params["version"]) if "version" in params else self.payload
                observe(store, "2026-12-14T01:00:00Z", payload, **params)
                report = read_final(work, datetime.fromisoformat(CUTOFF))
                row = report["rows"][0]
                self.assertEqual((row["state"], row["lastBefore"]["result"]), (state, reason))
                self.assertEqual(report["summary"]["timelyVerified"], 0)
                if state == "lag":
                    self.assertEqual(report["source"]["editionDaysBehind"], 4)
                    self.assertIn("Edition gap in calendar days", readable_final(report))

    def test_expired_source_and_failed_late_check_do_not_repair_a_window(self):
        observe(self.store, "2026-12-19T02:00:00Z", synthetic("2026-12-10"),
                version="2026-12-10", signal="2026-12-10")
        observe(self.store, LAST, None, signal=None)
        result = self.report()
        self.assertEqual(result["summary"]["timelyVerified"], 0)
        self.assertEqual(result["rows"][5]["lastBefore"]["issue"], "outdated")
        self.assertEqual(result["rows"][-1]["state"], "missed")
        self.assertEqual(result["rows"][-1]["lastLater"]["verification"], "unavailable")

    def test_interrupted_and_late_only_readings_are_distinct(self):
        observe(self.store, "2026-12-14T01:00:00Z", self.payload)
        observe(self.store, "2026-12-14T02:00:00Z", None, signal=None)
        observe(self.store, CUTOFF, self.payload)
        row = self.report(CUTOFF)["rows"][0]
        self.assertEqual((row["state"], row["verdict"], row["verifiedBefore"], row["verifiedLater"]),
                         ("unverified", "interrupted", 1, 1))
        self.assertEqual(row["lastBefore"]["result"], "failed")
        observe(self.store, "2026-12-15T00:30:00Z", None, signal=None)
        observe(self.store, "2026-12-15T05:30:00Z", self.payload)
        self.assertEqual(self.report()["rows"][1]["state"], "late")

    def test_changed_arrival_reported_only_as_a_timetable_difference(self):
        observe(self.store, "2026-12-14T01:00:00Z", synthetic(change=True))
        result = self.report(CUTOFF)
        row = result["rows"][0]
        self.assertEqual(row["state"], "changed")
        self.assertEqual(row["lastBefore"]["observedArrival"], "06:01:00")
        self.assertEqual((row["arrival"], row["verification"]), ("05:59", "uncertain"))
        self.assertIn("different at 06:01:00", readable_final(result))
        self.assertEqual(result["summary"]["timelyVerified"], 0)

    def test_later_contradiction_or_invalid_proof_revokes_earlier_credit(self):
        observe(self.store, "2026-12-14T01:00:00Z", self.payload)
        self.assertEqual(self.report(CUTOFF)["rows"][0]["state"], "verified")
        event = self.store.status()["events"][0]
        event["pilotVerification"]["captureSha256"] = "0"*64
        event["checked"] = CUTOFF
        with self.store.writer() as db:
            Store.save(db, event)
        result = self.report(CUTOFF)
        self.assertEqual(result["rows"][0]["state"], "inconsistent")
        self.assertEqual(result["rows"][0]["lastLater"]["verification"], "invalid")
        self.assertEqual(result["summary"]["timelyVerified"], 0)

    def test_conflicting_schedule_after_departure_blocks_timely_credit(self):
        observe(self.store, "2026-12-14T01:00:00Z", self.payload)
        observe(self.store, CUTOFF, synthetic(change=True))
        result = self.report(CUTOFF)
        row = result["rows"][0]
        self.assertEqual(row["verdict"], "mixed")
        self.assertEqual(row["state"], "inconsistent")
        self.assertEqual(row["verifiedBefore"], 1)
        self.assertEqual(row["lastLater"]["observedArrival"], "06:01:00")
        self.assertEqual(result["summary"]["timelyVerified"], 0)

    def test_one_missing_day_never_counts_as_complete(self):
        base = observe(self.store, "2026-12-14T08:00:00Z", self.payload)
        with self.store.writer() as db:
            for day in range(15, 21):
                start = date(2026, 12, day)
                Store.save(db, {**base, "status": "unchanged", "start": start.isoformat(),
                                "end": (start + timedelta(days=6)).isoformat(),
                                "checked": f"2026-12-{day}T01:00:00Z"})
        final = self.report()
        self.assertEqual(final["summary"]["timelyVerified"], 8)
        self.assertEqual(final["summary"]["maximumTimely"], 8)
        self.assertEqual(final["summary"]["states"]["late"], 1)
        self.assertEqual(final["status"], "incomplete")
        self.assertFalse(final["readiness"]["allTimelyVerified"])
        self.assertIn("Later checks cannot fill it", readable_final(final))

    def test_retention_loss_marks_the_affected_service_day(self):
        attempt = observe(self.store, "2026-12-14T01:00:00Z", self.payload)
        with self.store.writer() as db:
            for i in range(HISTORY):
                saved = datetime.fromisoformat("2026-12-14T01:01:00Z") + timedelta(minutes=i)
                Store.save(db, {**attempt, "checked": saved.strftime("%Y-%m-%dT%H:%M:%SZ")})
        result = self.report(CUTOFF)
        self.assertTrue(result["history"]["pruned"])
        self.assertEqual(result["history"]["retained"], HISTORY)
        self.assertEqual(result["rows"][0]["state"], "pruned")
        self.assertEqual(result["summary"]["timelyVerified"], 0)
        self.assertEqual(result["summary"]["states"]["pending"], 8)

    def test_private_cli_read_only_and_projection_parity(self):
        observe(self.store, "2026-12-14T11:03:00Z", self.payload)
        raw = self.store.database.read_bytes()
        args = ["transition", "--final", "--pilot-windows", "--directory", str(self.folder)]
        with (patch("monitor.verification.utcnow", return_value=datetime.fromisoformat("2026-12-14T12:00:00Z")),
              patch("monitor.store.Store.snapshot", wraps=Store.snapshot) as snap,
              patch("monitor.source.fetch_latest") as fetch, patch("monitor.source.read_published") as signal):
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(args), 0)
            self.assertEqual(snap.call_count, 1)
            text = out.getvalue()
            report = json.loads(text)
            self.assertEqual(report["format"], "pilot-final/1")
            self.assertEqual(report["schedule"]["firstInWindow"], "2026-12-15T00:03:00+01:00")
            self.assertEqual(report["schedule"]["distinctStartsInWindows"], 12)
            self.assertEqual(report["summary"]["maximumTimely"], 8)
            self.assertEqual(report["summary"]["timelyVerified"], 0)
            for excluded in ('"id"', 'sha256', 'tripIds', '"references"', 'digest', str(self.folder)):
                self.assertNotIn(excluded, text)
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main([*args, "--text"]), 0)
            self.assertEqual(out.getvalue().strip(), readable_final(report))
            self.assertEqual(out.getvalue().count(" · Line "), 9)
            self.assertEqual(snap.call_count, 2)
            signal.assert_not_called()
            fetch.assert_not_called()
        self.assertEqual(raw, self.store.database.read_bytes())

    def test_missing_damaged_or_filtered_sources_fail_closed(self):
        absent = self.folder / "none"
        for args in (["once"], ["watch"], ["serve"], ["status"], ["lag"], ["rebaseline"],
                     ["transition", "--service-date", FIRST], ["transition", "--assessment"],
                     ["transition", "--opportunities"], ["transition", "--review"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main([*args, "--final", "--directory", str(absent)])
        with self.assertRaises(sqlite3.OperationalError):
            read_final(absent)
        self.assertFalse(absent.exists())
        observe(self.store, "2026-12-14T01:00:00Z", self.payload)
        with self.store.writer() as db:
            db.execute("UPDATE checks SET event='{}'")
        with self.assertRaises(IntegrityError):
            self.report()
