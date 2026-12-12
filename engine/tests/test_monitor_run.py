"""Offline transitions through the real comparison, persistence and recovery code."""

from contextlib import closing
from datetime import date, datetime
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo
import zlib

from monitor import run, source
from monitor.store import HISTORY, ROUTES, IntegrityError, Store, digest, encode


NOW = datetime.fromisoformat("2026-12-12T10:00:00+00:00")
START = date(2026, 12, 14)
FIRST = "2026-12-08"
SECOND = "2026-12-10"


def snapshot(version, minute=30, lines=ROUTES):
    """Three tiny weekday services, fixed ZIP timestamps and no network calls."""
    data = BytesIO()
    routes = ["route_id,agency_id,route_short_name,route_type"]
    trips = ["route_id,service_id,trip_id"]
    times = ["trip_id,stop_id,arrival_time,departure_time,stop_sequence"]
    for route in lines:
        routes.append(f"r{route},258,{route},700")
        trips.append(f"r{route},weekday,t{route}")
        dep = f"05:{minute:02}:00" if route == "600" else "06:00:00"
        times.extend([f"t{route},a,{dep},{dep},1", f"t{route},b,06:15:00,06:15:00,2"])
    tables = {
        "feed_info": f"feed_id,feed_version\nSE,{version}",
        "agency": "agency_id,agency_name,agency_timezone\n258,Blekingetrafiken,Europe/Stockholm",
        "routes": "\n".join(routes),
        "trips": "\n".join(trips),
        "stops": "stop_id,stop_name\na,North\nb,South",
        "stop_times": "\n".join(times),
        "calendar": (
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
            "weekday,1,1,1,1,1,0,0,20261201,20261231"
        ),
    }
    with ZipFile(data, "w") as archive:
        for name, body in tables.items():
            archive.writestr(ZipInfo(name + ".txt"), body)
    return data.getvalue()


def download(version, payload=None, fingerprint=None):
    """A missing payload means the server conditionally returned no new file."""
    def fetch(directory, today, *, previous, routes):
        target = None
        if payload is not None:
            target = directory / "incoming.zip"
            target.write_bytes(payload)
        return {
            "date": version, "path": target,
            "sha256": fingerprint if fingerprint is not None else digest(payload),
        }
    return fetch


class MonitorRunTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name))
        self.initial = snapshot(FIRST)

    def check(self, fetch, now=NOW):
        return run.check(self.store, fetch=fetch, advertised=lambda: None, now=now, start=START)

    def baseline(self):
        with closing(self.store.connect()) as db:
            return self.store.baseline(db)

    def seed(self):
        event = self.check(download(FIRST, self.initial))
        self.assertEqual((event["status"], event["previous"], event["report"]), ("baseline", None, False))
        self.assertEqual(self.baseline()[1], self.initial)
        return event

    def assert_rejected(self, fetch, issue, *, status="held", now=NOW):
        prior = self.baseline()
        event = self.check(fetch, now)
        self.assertEqual((event["status"], event["issue"]), (status, issue))
        self.assertFalse(event["report"])
        self.assertIsNone(self.store.report(event["id"]))
        self.assertEqual(self.baseline(), prior)
        self.assertEqual(self.store.status()["events"][0], event)
        return event

    def test_baseline_conditional_repeat_reissue_and_update(self):
        first = self.seed()
        self.assertEqual(first["skipped"], ["2026-12-19", "2026-12-20"])
        repeat = Mock(side_effect=download(FIRST, fingerprint=digest(self.initial)))
        same = self.check(repeat)
        self.assertEqual((same["status"], same["previous"], same["report"]), ("unchanged", FIRST, False))
        self.assertEqual(repeat.call_args.kwargs["previous"]["sha256"], digest(self.initial))
        self.assertEqual(repeat.call_args.kwargs["routes"], set(ROUTES))
        reissue = snapshot(FIRST, 28)
        correction = self.check(download(FIRST, reissue))
        self.assertEqual((correction["status"], correction["issue"]), ("reissued", None))
        raw = json.loads(self.store.report(correction["id"]))
        self.assertEqual(raw["quality"]["versions"], [FIRST, FIRST])
        self.assertEqual(raw["counts"], {"earlier": 5, "unchanged": 10})
        new = snapshot(SECOND, 29)
        update = self.check(download(SECOND, new))
        self.assertEqual((update["status"], update["previous"]), ("updated", FIRST))
        actual = json.loads(self.store.report(update["id"]))
        self.assertEqual(actual["hashes"], [digest(reissue), digest(new)])
        self.assertEqual(actual["counts"], {"later": 5, "unchanged": 10})
        self.assertEqual(self.baseline()[1], new)
        self.assertEqual(self.store.status()["events"], [update, correction, same, first])

    def test_old_future_and_rollback_protect_the_last_reference(self):
        self.seed()
        self.assert_rejected(download("2026-12-07", snapshot("2026-12-07")), "reversed")
        self.assert_rejected(download("2026-12-13", snapshot("2026-12-13")), "future")
        same = download(FIRST, fingerprint=digest(self.initial))
        self.assertEqual(self.check(same, NOW.replace(day=15))["status"], "unchanged")
        self.assert_rejected(same, "outdated", now=NOW.replace(day=16))

    def test_default_window_uses_stockholm_midnight_without_an_installed_timezone_database(self):
        with patch("monitor.run.ZoneInfo", side_effect=run.ZoneInfoNotFoundError("no local database")):
            when = datetime.fromisoformat("2026-12-13T23:01:00+00:00")
            event = run.check(self.store, fetch=download(FIRST, self.initial),
                              advertised=lambda: None, now=when)
            self.assertEqual(event["checked"], "2026-12-13T23:01:00Z")
            self.assertEqual((event["start"], event["end"]), ("2026-12-14", "2026-12-20"))
            self.assertEqual(run.stockholm_day(when.replace(hour=22)), date(2026, 12, 13))
            self.assertEqual(run.stockholm_day(when.replace(month=6, hour=22)), date(2026, 6, 14))
            with self.assertRaises(ValueError):
                run.stockholm_day(when.replace(tzinfo=None))

    def test_coverage_hold_keeps_the_evidence_but_recovery_uses_the_prior_baseline(self):
        self.seed()
        prior = self.baseline()
        incomplete = snapshot(SECOND, lines=("1", "150"))
        held = self.check(download(SECOND, incomplete))
        self.assertEqual((held["status"], held["issue"], held["report"]), ("held", "coverage", True))
        self.assertEqual(len(held["diagnostics"]), 5)
        self.assertTrue(all(d["kind"] == "missing" and d["route"] == "600" for d in held["diagnostics"]))
        self.assertEqual(self.baseline(), prior)
        stored = json.loads(self.store.report(held["id"]))
        self.assertEqual(stored["counts"], {"review": 5, "unchanged": 10})
        complete = snapshot(SECOND, 28)
        recovered = self.check(download(SECOND, complete))
        self.assertEqual((recovered["status"], recovered["diagnostics"]), ("updated", []))
        report = json.loads(self.store.report(recovered["id"]))
        self.assertEqual(report["hashes"], [digest(self.initial), digest(complete)])
        self.assertEqual(json.loads(self.store.report(held["id"])), stored)

    def test_network_and_malformed_sources_preserve_reference_and_hide_failure_details(self):
        self.assert_rejected(download(FIRST, b"broken zip"), "invalid")
        self.seed()
        failure = Mock(side_effect=source.SourceError("private response payload"))
        event = self.assert_rejected(failure, "source", status="failed")
        self.assertNotIn("private", json.dumps(event))
        self.assert_rejected(download(SECOND, b"broken zip"), "comparison")
        self.assert_rejected(Mock(side_effect=OSError("private file path")), "storage", status="failed")

    def test_held_candidate_is_conditionally_checked_without_promoting_or_redownloading(self):
        self.seed()
        incomplete = snapshot(SECOND, lines=("1", "150"))
        held = self.check(download(SECOND, incomplete))
        repeat = Mock(side_effect=download(SECOND, fingerprint=digest(incomplete)))
        repeated = self.check(repeat)
        self.assertEqual(repeat.call_args.kwargs["previous"]["date"], SECOND)
        self.assertEqual((repeated["status"], repeated["diagnostics"]), ("held", held["diagnostics"]))
        self.assertEqual(self.baseline()[1], self.initial)
        self.assertEqual(self.check(download(SECOND, snapshot(SECOND)))["status"], "updated")
        with closing(self.store.connect()) as db:
            self.assertEqual(self.store.baseline(db, candidate=True), (None, None))

    def test_explicit_recovery_validates_candidate_without_inventing_a_change(self):
        first = self.seed()
        bad = Mock(side_effect=source.InvalidSource("bad archive"))
        self.assert_rejected(bad, "invalid")
        incoming = snapshot(SECOND, 28)
        with patch("monitor.run.compare", side_effect=ValueError("old calendar expired")):
            held = self.check(download(SECOND, incoming))
        self.assertEqual(held["issue"], "comparison")
        event = run.check(self.store, rebaseline=True, advertised=lambda: None,
                          fetch=download(SECOND, fingerprint=digest(incoming)), now=NOW, start=START)
        self.assertEqual((event["status"], event["resetFrom"], event["report"]), ("baseline", FIRST, False))
        self.assertEqual(self.baseline()[1], incoming)
        self.assertEqual(self.store.status()["events"][-1], first)

    def test_invalid_versions_missing_fields_and_bad_digest_syntax(self):
        self.assert_rejected(download(SECOND, self.initial), "invalid")
        self.seed()
        for malformed in (
            {}, {"date": None, "path": None, "sha256": None},
            {"date": SECOND, "sha256": None, "path": None},
            {"date": SECOND, "sha256": "a" * 64, "path": "not a Path"},
        ):
            with self.subTest(fields=malformed):
                self.assert_rejected(Mock(return_value=malformed), "invalid")
        for version in ("not-a-date", "20261210", "2026-02-31"):
            self.assert_rejected(download(version, self.initial), "invalid")
        self.assert_rejected(download(SECOND, snapshot(SECOND), "z" * 64), "invalid")

    def test_inconsistent_digests_version_and_invalid_conditional_responses(self):
        self.assert_rejected(download(FIRST, fingerprint=digest(self.initial)), "integrity")
        self.seed()
        fingerprint = digest(self.initial)
        self.assert_rejected(download(FIRST, snapshot(FIRST, 26), fingerprint), "integrity")
        self.assert_rejected(download(SECOND, snapshot(SECOND), fingerprint), "integrity")
        self.assert_rejected(download(SECOND, fingerprint="f" * 64), "integrity")
        self.assert_rejected(download(SECOND, snapshot(FIRST, 26)), "integrity")
        with patch("monitor.run.compare", return_value={"report": {"hashes": ["0" * 64] * 2}}):
            self.assert_rejected(download(SECOND, snapshot(SECOND)), "integrity")
        with patch("monitor.run.MAX_REPORT", 1):
            self.assert_rejected(download(SECOND, snapshot(SECOND)), "comparison")

    def test_corrupt_local_reference_is_never_passed_to_the_fetcher(self):
        self.seed()
        with self.store.writer() as db:
            db.execute("UPDATE baseline SET payload=?", (b"tampered",))
        fetcher = Mock()
        result = self.check(fetcher)
        self.assertEqual((result["status"], result["issue"]), ("failed", "integrity"))
        fetcher.assert_not_called()
        with self.assertRaises(IntegrityError):
            self.baseline()

    def test_scope_mismatch_is_held_even_if_the_checkpoint_checksum_is_valid(self):
        self.seed()
        metadata, payload = self.baseline()
        metadata["scope"] = ["600"]
        raw = encode(metadata)
        with self.store.writer() as db:
            db.execute("UPDATE baseline SET meta=?, checksum=?", (raw.decode(), digest(raw + payload)))
        fetcher = Mock()
        self.assert_rejected(fetcher, "integrity")
        fetcher.assert_not_called()

    def test_report_rejects_bad_checksum_invalid_compression_trailing_data_and_oversize(self):
        self.seed()
        event = self.check(download(SECOND, snapshot(SECOND)))
        key = event["id"]
        raw = self.store.report(key)
        with patch("monitor.store.MAX_REPORT", len(raw) - 1), self.assertRaises(IntegrityError):
            self.store.report(key)
        for payload in (b"invalid", zlib.compress(raw)[:-1], zlib.compress(raw) + b"x", zlib.compress(b"changed")):
            with self.store.writer() as db:
                db.execute("UPDATE checks SET report=? WHERE id=?", (payload, key))
            with self.assertRaises(IntegrityError):
                self.store.report(key)

    def test_retention_removes_old_events_and_their_reports_only(self):
        self.seed()
        prior = self.baseline()
        # One transaction tests the real pruning SQL without polling 60 times.
        keys = []
        with self.store.writer() as db:
            for n in range(HISTORY + 1):
                event = {"position": n}
                Store.save(db, event, raw=encode({"position": n}))
                keys.append(event["id"])
        events = self.store.status()["events"]
        self.assertEqual(len(events), HISTORY)
        self.assertIsNone(self.store.report(keys[0]))
        self.assertEqual(json.loads(self.store.report(events[0]["id"])), {"position": HISTORY})
        self.assertEqual(json.loads(self.store.report(events[-1]["id"])), {"position": 1})
        self.assertEqual(self.baseline(), prior)

    def test_interrupted_transition_rolls_back_both_report_and_reference(self):
        self.seed()
        prior = self.baseline()
        history = self.store.status()
        pending = []

        def interrupt(db, event, raw, replacement):
            Store.save(db, event, raw, replacement)
            pending.append(event["id"])
            self.assertEqual(self.store.status(), history)
            raise InterruptedError("simulated failure before commit")

        fetch = download(SECOND, snapshot(SECOND))
        with patch.object(self.store, "save", side_effect=interrupt), self.assertRaises(InterruptedError):
            self.check(fetch)
        self.store = Store(self.store.directory)
        self.assertEqual(self.store.status(), history)
        self.assertEqual(self.baseline(), prior)
        self.assertIsNone(self.store.report(pending[0]))
        self.assertEqual(self.check(fetch)["status"], "updated")
