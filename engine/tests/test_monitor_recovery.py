"""Chronology, cache and restart regressions using temporary databases and offline HTTP."""

from contextlib import closing
from datetime import timedelta
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo

from engine.tests.test_monitor_run import FIRST, NOW, SECOND, START, download, snapshot
from engine.tests.test_monitor_source import INDEX, MODIFIED, Response, error
from monitor import run, source
from monitor.__main__ import Poller
from monitor.store import IntegrityError, Store, digest, encode


def national(minute):
    data = BytesIO(snapshot(SECOND, minute))
    with ZipFile(data, "a") as archive:
        archive.writestr(ZipInfo("calendar_dates.txt"),
                         "service_id,date,exception_type\nweekday,20261227,1")
    return data.getvalue()


class MonitorRecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name))

    def restart(self):
        self.store = Store(self.store.directory)

    def poll(self, fetch, now=NOW, published=None, start=START, **options):
        return run.check(self.store, now=now, start=start, fetch=fetch,
                         advertised=lambda: published, **options)

    def baseline(self, **options):
        with closing(self.store.connect()) as db:
            return self.store.baseline(db, **options)

    def test_watchers_share_a_due_slot_including_the_retry_after_a_failure(self):
        moment = NOW
        first = Poller(self.store, 360, now=lambda: moment)
        second = Poller(Store(self.store.directory), 360, now=lambda: moment)
        results = [source.SourceError(), download(SECOND, snapshot(SECOND))]

        def respond(*args, **kwargs):
            item = results.pop(0)
            if isinstance(item, Exception):
                raise item
            return item(*args, **kwargs)

        with (patch("monitor.run.utcnow", new=lambda: moment),
              patch.object(source, "read_published", return_value=SECOND) as signals,
              patch.object(source, "fetch_latest", side_effect=respond) as transfers,
              patch("sys.stdout", new=StringIO()) as log):
            first.step()
            second.step()
            self.assertEqual((transfers.call_count, signals.call_count), (1, 1))
            self.assertEqual(first.due, second.due)
            moment += timedelta(minutes=30)
            second.step()
            first.step()
            self.assertEqual((transfers.call_count, signals.call_count), (2, 2))
            self.assertEqual(first.due, second.due)
            self.assertEqual(first.due, moment + timedelta(hours=6))
            self.assertEqual(len(log.getvalue().splitlines()), 2)
        self.assertEqual([e["status"] for e in self.store.status()["events"]], ["baseline", "failed"])
        # Manual checks remain immediate.
        self.assertEqual(self.poll(download(SECOND, snapshot(SECOND)), now=moment)["status"], "unchanged")

    def test_legacy_record_id_is_checked_before_inserting_optional_fields(self):
        event = {"checked": run.iso(NOW), "status": "unchanged", "published": None, "issue": None}
        key = digest(encode([1, event, None]))[:24]
        with self.store.writer() as db:
            db.execute("INSERT INTO checks VALUES(1,?,?,NULL,NULL)", (key, encode({**event, "id": key}).decode()))
        self.restart()
        self.assertEqual(self.store.status()["events"], [{**event, "inputs": None, "id": key}])

    def test_locked_checkpoint_blocks_requests_then_recovers_once_after_retry(self):
        first = self.poll(download(FIRST, snapshot(FIRST)))
        moment = NOW + timedelta(hours=6)
        watching = Store(self.store.directory)
        poller = Poller(watching, 360, now=lambda: moment)
        with (patch("monitor.run.utcnow", new=lambda: moment),
              patch.object(source, "read_published", return_value=SECOND) as signals,
              patch.object(source, "fetch_latest", side_effect=download(SECOND, snapshot(SECOND))) as transfers,
              patch.object(watching, "connect", new=lambda: sqlite3.connect(watching.database, timeout=0)),
              patch("sys.stderr", new=StringIO()), patch("sys.stdout", new=StringIO())):
            with self.store.writer():
                poller.step()
                self.assertTrue(poller.status()["retrying"])
                self.assertEqual(poller.status()["events"], [first])
                self.assertEqual(poller.due, moment + timedelta(minutes=30))
            poller.step()
            signals.assert_not_called()
            transfers.assert_not_called()
            moment += timedelta(minutes=30)
            poller.step()
            poller.step()
            self.assertEqual((signals.call_count, transfers.call_count), (1, 1))
            self.assertNotIn("retrying", poller.status())
            self.assertEqual([e["status"] for e in poller.status()["events"]], ["updated", "baseline"])

    def test_corrupt_summary_and_broken_history_fail_before_contacting_the_archive(self):
        self.poll(download(FIRST, snapshot(FIRST)))
        self.poll(download(SECOND, snapshot(SECOND)))
        self.poll(download(SECOND, snapshot(SECOND)))
        previous = self.baseline()
        for edit in ("UPDATE checks SET event='{' WHERE seq=2",
                     "UPDATE checks SET event=replace(event, 'updated', 'unchanged') WHERE seq=2",
                     "UPDATE checks SET checksum='changed' WHERE seq=2",
                     "UPDATE checks SET report=NULL WHERE seq=2",
                     "DELETE FROM checks WHERE seq=2"):
            with self.subTest(edit=edit), self.assertRaises(IntegrityError):
                with self.store.writer() as db:
                    db.execute(edit)
                    self.store.history(db)
        with self.store.writer() as db:
            db.execute("UPDATE checks SET event=replace(event, 'updated', 'unchanged') WHERE seq=2")
        self.restart()
        fetch = Mock()
        with self.assertRaises(IntegrityError):
            self.poll(fetch)
        fetch.assert_not_called()
        with self.assertRaises(IntegrityError):
            self.store.status()
        self.assertEqual(self.baseline(), previous)

    def test_return_of_superseded_bytes_cannot_undo_a_correction_after_history_pruning(self):
        original, revised, later = (snapshot(FIRST, minute) for minute in (30, 28, 27))
        self.poll(download(FIRST, original))
        self.assertEqual(self.poll(download(FIRST, revised))["status"], "reissued")
        repeated = download(FIRST, fingerprint=digest(revised))
        with patch("monitor.store.HISTORY", 2):
            for _ in range(2):
                self.assertEqual(self.poll(repeated)["status"], "unchanged")
        self.assertEqual(len(self.store.status()["events"]), 2)
        self.restart()
        for reset in (False, True):
            held = self.poll(download(FIRST, original), rebaseline=reset)
            self.assertEqual((held["status"], held["issue"], held["report"]), ("held", "reversed", False))
            self.assertEqual(self.baseline()[1], revised)
        recovered = self.poll(download(FIRST, later))
        self.assertEqual(recovered["status"], "reissued")
        self.assertEqual(recovered["inputs"], [digest(revised), digest(later)])

    def test_legacy_checkpoint_recovers_reissue_and_publication_history(self):
        first, second = snapshot(FIRST), snapshot(FIRST, 28)
        self.poll(download(FIRST, first), published=SECOND)
        self.poll(download(FIRST, second))
        before = self.store.status()
        self.assertEqual(before.pop("latestPublication"), SECOND)
        with self.store.writer() as db:
            db.execute("DROP TABLE progress")
        self.restart()
        # A legacy checkpoint still exposes its original events and timestamps.
        self.assertEqual(self.store.status(), before)
        held = self.poll(download(FIRST, first), published=FIRST)
        self.assertEqual((held["issue"], held["published"]), ("reversed", None))
        self.assertEqual(self.store.status()["latestPublication"], SECOND)
        self.assertEqual(self.baseline()[1], second)

    def test_held_newer_edition_cannot_be_bypassed_even_if_the_candidate_is_lost(self):
        baseline = snapshot(FIRST)
        self.poll(download(FIRST, baseline))
        partial = snapshot(SECOND, lines=("1", "150"))
        self.assertEqual(self.poll(download(SECOND, partial))["issue"], "coverage")
        middle = "2026-12-09"
        self.assertEqual(self.poll(download(middle, snapshot(middle)))["issue"], "reversed")
        self.assertEqual(self.baseline(candidate=True)[1], partial)
        with self.store.writer() as db:
            db.execute("UPDATE candidate SET payload=x'01'")
        self.restart()
        self.assertEqual(self.poll(download(middle, snapshot(middle)))["issue"], "reversed")
        self.assertEqual(self.baseline(candidate=True), (None, None))
        corrected = snapshot(SECOND, 28)
        recovered = self.poll(download(SECOND, corrected))
        self.assertEqual(recovered["inputs"], [digest(baseline), digest(corrected)])

    def test_held_same_date_reissue_stays_pending_until_fresh_evidence(self):
        first = snapshot(FIRST)
        self.poll(download(FIRST, first))
        partial = snapshot(FIRST, lines=("1", "600"))
        self.assertEqual(self.poll(download(FIRST, partial))["issue"], "coverage")
        self.restart()
        self.assertEqual(self.poll(download(FIRST, first))["issue"], "reversed")
        self.assertEqual(self.poll(download(FIRST, fingerprint=digest(partial)))["issue"], "coverage")
        self.assertEqual(self.poll(download(FIRST, snapshot(FIRST, 26)))["status"], "reissued")
        self.assertEqual(self.baseline(candidate=True), (None, None))

    def test_incomplete_first_file_sets_chronology_without_accepting_a_baseline(self):
        partial = snapshot(SECOND, lines=("1", "150"))
        held = self.poll(download(SECOND, partial))
        self.assertEqual((held["status"], held["issue"], held["report"]), ("held", "comparison", False))
        self.assertEqual(self.baseline(), (None, None))
        self.assertEqual(self.baseline(candidate=True)[1], partial)
        self.restart()
        repeat = Mock(side_effect=download(SECOND, fingerprint=digest(partial)))
        self.assertEqual(self.poll(repeat)["issue"], "comparison")
        self.assertEqual(repeat.call_args.kwargs["previous"]["sha256"], digest(partial))
        with self.store.writer() as db:
            db.execute("DELETE FROM candidate")
        self.assertEqual(self.poll(download(FIRST, snapshot(FIRST)))["issue"], "reversed")
        self.assertEqual(self.baseline(), (None, None))
        self.assertEqual(self.poll(download(SECOND, snapshot(SECOND)))["status"], "baseline")

    def test_wrong_version_on_an_incomplete_first_file_cannot_set_chronology(self):
        partial = snapshot(FIRST, lines=("1", "150"))
        self.assertEqual(self.poll(download(SECOND, partial))["issue"], "invalid")
        self.assertEqual(self.baseline(candidate=True), (None, None))
        self.assertEqual(self.poll(download(FIRST, snapshot(FIRST)))["status"], "baseline")

    def test_incomplete_manual_reset_cannot_lower_or_replace_the_reference(self):
        self.poll(download(FIRST, snapshot(FIRST)))
        prior = self.baseline()
        partial = snapshot(SECOND, lines=("150", "600"))
        held = self.poll(download(SECOND, partial), rebaseline=True)
        self.assertEqual((held["issue"], held["previous"]), ("comparison", FIRST))
        self.assertNotIn("resetFrom", held)
        self.assertEqual(self.baseline(candidate=True)[1], partial)
        self.restart()
        middle = "2026-12-09"
        self.assertEqual(self.poll(download(middle, snapshot(middle)), rebaseline=True)["issue"], "reversed")
        self.assertEqual(self.baseline(), prior)
        accepted = self.poll(download(SECOND, snapshot(SECOND)), rebaseline=True)
        self.assertEqual((accepted["status"], accepted["resetFrom"]), ("baseline", FIRST))
        self.assertEqual(self.baseline(candidate=True), (None, None))

    def test_unchanged_file_can_lose_then_recover_service_as_the_window_rolls(self):
        data = BytesIO(snapshot(SECOND))
        with ZipFile(data, "a") as archive:
            archive.writestr(ZipInfo("calendar_dates.txt"), "service_id,date,exception_type\n" +
                             "\n".join(f"weekday,202612{day},2" for day in (15, 16, 17, 18, 21)))
        payload = data.getvalue()
        self.assertEqual(self.poll(download(SECOND, payload))["status"], "baseline")
        previous = self.baseline()
        again = download(SECOND, fingerprint=digest(payload))
        held = self.poll(again, start=START + timedelta(days=1))
        self.assertEqual((held["status"], held["issue"], held["report"]), ("held", "comparison", False))
        self.assertEqual(self.baseline(), previous)
        self.assertEqual(self.poll(again, start=START + timedelta(days=2))["status"], "unchanged")

    def test_inconsistent_candidate_identity_cannot_promote_an_unverified_payload(self):
        self.poll(download(FIRST, snapshot(FIRST)))
        partial = snapshot(SECOND, lines=("1", "600"))
        self.poll(download(SECOND, partial))
        invalid = Mock(return_value={"date": SECOND, "sha256": digest(partial)})
        self.assertEqual(self.poll(invalid)["issue"], "invalid")
        conflicting = download(SECOND, snapshot(SECOND), fingerprint=digest(partial))
        self.assertEqual(self.poll(conflicting)["issue"], "integrity")
        self.assertEqual(self.baseline(candidate=True)[1], partial)
        self.assertEqual(self.baseline()[1], snapshot(FIRST))

    def test_optional_publication_cannot_move_backwards_or_promote_future_dates(self):
        self.poll(download(FIRST, snapshot(FIRST)), published=FIRST)
        outage = Mock(side_effect=source.SourceError())
        self.assertEqual(self.poll(outage, published=SECOND)["published"], SECOND)
        self.restart()
        repeated = download(FIRST, fingerprint=digest(snapshot(FIRST)))
        with patch("monitor.store.HISTORY", 2):
            for signal in (None, "20261210", "2026-20-10", "2026-12-13", 3, FIRST):
                event = self.poll(repeated, published=signal)
                self.assertEqual((event["status"], event["published"]), ("unchanged", None))
        self.restart()
        self.assertIsNone(self.poll(repeated, published=FIRST)["published"])
        self.assertEqual(self.store.status()["latestPublication"], SECOND)
        self.assertTrue(all(e["published"] is None for e in self.store.status()["events"]))
        caught_up = self.poll(download(SECOND, snapshot(SECOND)), published=SECOND)
        self.assertEqual((caught_up["status"], caught_up["published"]), ("updated", SECOND))

    def test_corrupt_chronology_fails_closed_before_requesting_a_file(self):
        self.poll(download(FIRST, snapshot(FIRST)))
        with self.store.writer() as db:
            db.execute("UPDATE progress SET state='{}'")
        fetch = Mock()
        result = self.poll(fetch)
        self.assertEqual((result["status"], result["issue"]), ("failed", "integrity"))
        fetch.assert_not_called()
        self.assertEqual(self.baseline()[1], snapshot(FIRST))

    def test_clock_rollback_before_and_during_check_cannot_reorder_history(self):
        self.poll(download(FIRST, snapshot(FIRST)))
        before = self.store.status()
        earlier = NOW - timedelta(seconds=1)
        fetch = Mock(side_effect=download(SECOND, snapshot(SECOND)))
        with self.assertRaises(run.ClockRollback):
            self.poll(fetch, now=earlier)
        fetch.assert_not_called()
        with patch("monitor.run.utcnow", side_effect=[NOW, earlier]), self.assertRaises(run.ClockRollback):
            self.poll(fetch, now=None)
        self.restart()
        self.assertEqual(self.store.status(), before)
        self.assertEqual(self.baseline()[1], snapshot(FIRST))
        self.assertEqual(self.poll(fetch)["status"], "updated")

    def http(self, response, hours=0, listing=b'<a href="sweden-20261210.zip">latest</a>'):
        with patch.object(source, "_open", side_effect=[Response(listing, INDEX), response]) as opener:
            event = self.poll(None, now=NOW + timedelta(hours=hours))
        requests = [call.args[0] for call in opener.call_args_list]
        self.assertTrue(all(r.get_header("Cache-control") == "no-cache" for r in requests))
        return event, requests

    def test_daily_full_verification_detects_a_correction_behind_an_unchanged_etag(self):
        initial, correction = national(30), national(28)
        self.assertEqual(self.http(Response(initial, ETag='"same"'))[0]["status"], "baseline")
        event, requests = self.http(error(304), hours=23)
        self.assertEqual(event["status"], "unchanged")
        self.assertEqual(requests[-1].get_header("If-none-match"), '"same"')
        self.restart()
        event, requests = self.http(Response(correction, ETag='"same"'), hours=24)
        self.assertIsNone(requests[-1].get_header("If-none-match"))
        self.assertEqual((event["status"], event["digest"]), ("reissued", digest(correction)))
        self.assertEqual(json.loads(self.store.report(event["id"]))["counts"]["earlier"], 5)
        event, requests = self.http(error(304), hours=25)
        self.assertEqual(event["status"], "unchanged")
        self.assertEqual(requests[-1].get_header("If-none-match"), '"same"')

    def test_failed_forced_request_does_not_repeat_at_every_poll(self):
        self.http(Response(national(30), **{"Last-Modified": MODIFIED}))
        event, requests = self.http(error(304), hours=24)
        self.assertEqual(event["issue"], "source")
        self.assertIsNone(requests[-1].get_header("If-modified-since"))
        self.restart()
        _, requests = self.http(error(304), hours=25)
        self.assertEqual(requests[-1].get_header("If-modified-since"), MODIFIED)
        _, requests = self.http(Response(national(30), **{"Last-Modified": MODIFIED}), hours=48)
        self.assertIsNone(requests[-1].get_header("If-modified-since"))

    def test_rollback_of_discovery_or_modified_timestamp_and_conflicting_304(self):
        self.http(Response(national(30), ETag='"current"', **{"Last-Modified": MODIFIED}))
        prior = self.baseline()
        old_index = b'<a href="sweden-20261209.zip">earlier</a>'
        event, requests = self.http(None, listing=old_index)
        self.assertEqual((event["issue"], event["version"], len(requests)), ("reversed", "2026-12-09", 1))
        earlier = "Fri, 11 Dec 2026 22:00:00 GMT"
        event, _ = self.http(Response(national(26), **{"Last-Modified": earlier}))
        self.assertEqual((event["status"], event["issue"]), ("held", "reversed"))
        event, _ = self.http(error(304, ETag='"another"'))
        self.assertEqual((event["status"], event["issue"]), ("failed", "source"))
        self.assertEqual(self.baseline(), prior)

    def test_etag_304_cannot_contradict_the_known_modification_date(self):
        headers = {"ETag": '"current"', "Last-Modified": MODIFIED}
        self.http(Response(national(30), **headers))
        prior = self.baseline()
        for date in ("Fri, 11 Dec 2026 22:00:00 GMT", "Sat, 12 Dec 2026 10:00:00 GMT", "invalid"):
            event, requests = self.http(error(304, ETag='"current"', **{"Last-Modified": date}))
            self.assertEqual(requests[-1].get_header("If-none-match"), '"current"')
            self.assertEqual((event["status"], event["issue"]), ("failed", "source"))
            self.assertEqual(self.baseline(), prior)
        self.assertEqual(self.http(error(304, **headers))[0]["status"], "unchanged")

    def test_omitted_modified_date_preserves_order_but_is_not_a_request_validator(self):
        initial = national(30)
        self.http(Response(initial, **{"Last-Modified": MODIFIED}))
        earlier = "Fri, 11 Dec 2026 22:00:00 GMT"
        for payload, expected in ((initial, "unchanged"), (national(27), "reissued")):
            self.assertEqual(self.http(Response(payload))[0]["status"], expected)
            self.restart()
            prior = self.baseline()
            event, requests = self.http(Response(national(29), **{"Last-Modified": earlier}))
            self.assertIsNone(requests[-1].get_header("If-modified-since"))
            self.assertEqual((event["status"], event["issue"]), ("held", "reversed"))
            self.assertEqual(self.baseline(), prior)
        later = "Sat, 12 Dec 2026 10:00:00 GMT"
        self.assertEqual(self.http(Response(national(26), **{"Last-Modified": later}))[0]["status"], "reissued")
        _, requests = self.http(error(304))
        self.assertEqual(requests[-1].get_header("If-modified-since"), later)
