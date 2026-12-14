"""An archive match and a timely observation are separate findings."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from monitor.demo import archived
from monitor.run import check
from monitor.source import SourceError
from monitor.store import Store, digest, encode, IntegrityError
from monitor.transition import PILOT, capture, summarize
from monitor.verification import cross_check, main, read_verification, verify_snapshot, _extract
from monitor.verification_gtfs import inspect

SOURCE = Path(__file__).resolve().parents[2] / "validation/archive/fixtures/blekinge-20261210.zip"
EDITION = "2026-12-10"
BEFORE = "2026-12-14T04:27:59Z"
EXACT = "2026-12-14T04:28:00Z"
SYNTHETIC_STOPS = (f"stop_id,stop_name\n{PILOT[0]['fromId']},Ronneby Resecentrum\n"
                   f"{PILOT[0]['toId']},Karlskrona Kungsplan\nA,Earlier\nB,Later")


def synthetic(**edits):
    """Two Monday records on a tiny controlled calendar, including an exception."""
    h, k = PILOT[0]["fromId"], PILOT[0]["toId"]
    tables = {
        "feed_info": "feed_version\n2026-12-10",
        "agency": "agency_id,agency_name,agency_timezone\na,Blekingetrafiken,Europe/Stockholm",
        "routes": "agency_id,route_id,route_short_name,route_type\na,r,600,700",
        "trips": "trip_id,route_id,service_id\n1,r,x\n2,r,y",
        "calendar": ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date"
                     "\nx,1,0,0,0,0,0,0,20261214,20261220\ny,0,0,0,0,0,0,0,20261214,20261220"),
        "calendar_dates": "service_id,date,exception_type\ny,20261214,1",
        "stops": SYNTHETIC_STOPS,
        "stop_times": ("trip_id,stop_id,stop_sequence,arrival_time,departure_time,pickup_type,drop_off_type,timepoint"
                       f"\n1,{k},3,05:59:00,05:59:00,1,0,1\n1,{h},1,05:28:00,05:28:00,0,1,1"
                       f"\n2,A,1,05:27:00,05:27:00,0,1,1\n2,{h},2,05:28:00,05:28:00,0,0,1"
                       f"\n2,B,4,05:29:00,05:29:00,0,0,1\n2,{k},7,05:59:00,05:59:00,1,0,1"),
    }
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        for name, table in tables.items():
            if name in edits:
                before, after = edits[name]
                if before not in table:
                    raise AssertionError(before)
                table = table.replace(before, after)
            archive.writestr(name+".txt", table+"\n")
    return out.getvalue()


def evidence(payload, ids=("1", "2")):
    record = {"outcome": "match", "records": [
        {"trip": key, "reason": "match", "arrival": 21540} for key in ids]}
    return {"sha256": digest(payload), "results": [record]+[{"outcome": "missing", "records": []}]*8}


class IndependentReader(unittest.TestCase):
    def test_calendar_exceptions_and_out_of_order_calls(self):
        for changes, expected in [
            ({}, ["1", "2"]),
            ({"calendar_dates": ("y,20261214,1", "y,20261214,2")}, ["1"]),
            ({"calendar_dates": ("y,20261214,1", "y,20261214,1\nx,20261214,2")}, ["2"]),
            ({"calendar_dates": ("y,20261214,1", "y,20261215,1")}, ["1"]),
        ]:
            with self.subTest(changes=changes):
                payload = synthetic(**changes)
                result = cross_check(payload, EDITION, evidence(payload, expected))
                self.assertEqual(result["rows"][0], dict(state="verified", trips=len(expected), nearby=0))
                second = "disagrees" if "20261215" in str(changes) else "unconfirmed"
                self.assertEqual(result["rows"][1]["state"], second)

    def test_exact_ids_times_and_no_promoting_partial_agreement(self):
        payload = synthetic()
        for ids in [("1",), ("1", "3"), ("2", "2")]:
            result = cross_check(payload, EDITION, evidence(payload, ids))
            self.assertEqual(result["rows"][0]["state"], "disagrees")
        altered = evidence(payload)
        altered["results"][0]["records"][0]["arrival"] += 1
        self.assertEqual(cross_check(payload, EDITION, altered)["rows"][0]["state"], "disagrees")

    def test_uncertain_calls_access_and_conflicting_seconds(self):
        for table, before, after in [
            ("stop_times", "05:28:00,05:28:00,0,0,1", "05:28:00,05:28:01,0,0,1"),
            ("stop_times", "05:28:00,05:28:00,0,0,1", ",,0,0,0"),
            ("stop_times", "05:28:00,05:28:00,0,0,1", "05:28:00,05:28:00,1,0,1"),
            ("stop_times", "05:59:00,05:59:00,1,0,1", "05:59:00,05:59:00,1,1,1"),
            ("stop_times", "05:59:00,05:59:00,1,0,1", "05:59:01,05:59:01,1,0,1"),
            ("stop_times", "05:59:00,05:59:00,1,0,1", "05:59:00,05:59:00,1,0,0"),
            ("stops", "Ronneby Resecentrum", "Ronneby"),
            ("stops", "A,Earlier", "A,Ronneby Resecentrum"),
            ("stop_times", "2,B,4", "2,740000069,4"),
        ]:
            with self.subTest(edit=after):
                payload = synthetic(**{table: (before, after)})
                result = cross_check(payload, EDITION, evidence(payload))["rows"][0]
                self.assertEqual(result["state"], "uncertain")
                if after.startswith(",,") or "05:28:01" in after:
                    self.assertEqual(result["nearby"], 1)

    def test_conflicting_physical_platform_cannot_hide_behind_a_variant_label(self):
        h, k = PILOT[0]["fromId"], PILOT[0]["toId"]
        # A third trip leaves a different platform at 05:28 and arrives at
        # 06:03. The original reader sees only the two expected trips.
        extra = f"3,alt,1,05:28:00,05:28:00,0,1,1\n3,{k},2,06:03:00,06:03:00,1,0,1\n"
        for label, parent, other, state in [
            ("Ronneby Resecentrum ", "", "", "uncertain"),
            ("  RONNEBY\u00a0  resecentrum ", "", "", "uncertain"),
            ("Ronneby B", "P", "P", "uncertain"),
            ("Ronneby B", "", h, "uncertain"),
            ("Ronneby B", "", "P", "uncertain"),
            ("Other station", "", "", "verified"),
        ]:
            with self.subTest(label=label, parent=parent, other=other):
                stops = ("stop_id,stop_name,location_type,parent_station\n"
                         f"{h},Ronneby Resecentrum,0,{parent}\n{k},Karlskrona Kungsplan,0,\n"
                         f"A,Earlier,0,\nB,Later,0,\nalt,{label},0,{other}\nP,Ronneby Resecentrum,1,")
                payload = synthetic(stops=(SYNTHETIC_STOPS, stops), trips=("2,r,y", "2,r,y\n3,r,y"),
                                    stop_times=("2,A,1", extra+"2,A,1"))
                recorded = capture(payload, EDITION, PILOT[0]["date"])
                self.assertEqual(recorded["results"][0], evidence(payload)["results"][0])
                self.assertEqual(cross_check(payload, EDITION, recorded)["rows"][0],
                                 dict(state=state, trips=2, nearby=0))

    def test_shared_station_id_is_a_collision_even_when_no_labels_agree(self):
        h, k = PILOT[0]["fromId"], PILOT[0]["toId"]
        # A is a differently named sibling of the expected destination.
        stops = ("stop_id,stop_name,location_type,parent_station\n"
                 f"{h},Ronneby Resecentrum,0,\n{k},Karlskrona Kungsplan,0,P\n"
                 "A,Earlier,0,P\nB,Later,0,\nP,Central station,1,")
        observed, = inspect(synthetic(stops=(SYNTHETIC_STOPS, stops)), EDITION, [PILOT[0]])
        self.assertTrue(observed["uncertain"])
        self.assertEqual(observed["trips"], ["1"])

    def test_unicode_equivalence_and_case_are_only_used_to_withhold_matches(self):
        target = {**PILOT[0], "to": "Bergåsa station"}
        variant = "BERGA\u030aSA station"
        payload = synthetic(stops=("Karlskrona Kungsplan\nA,Earlier", "Bergåsa station\nA,"+variant))
        observed, = inspect(payload, EDITION, [target])
        self.assertTrue(observed["uncertain"])
        self.assertEqual(observed["trips"], ["1"])
        payload = synthetic(stops=("Karlskrona Kungsplan", variant))
        observed, = inspect(payload, EDITION, [target])
        self.assertTrue(observed["uncertain"])
        self.assertEqual(observed["trips"], [])

    def test_bad_sources_never_count_and_do_not_raise(self):
        for payload in [
            b"no", synthetic(calendar_dates=("20261214,1", "20261214,1\ny,20261214,2")),
            synthetic(agency=("Europe/Stockholm", "America/Chicago")),
            synthetic(feed_info=("2026-12-10", "2026-12-11")),
            synthetic(stop_times=("2,B,4", "2,B,2")),
            synthetic(stop_times=("05:29:00", "05:27:00")),
        ]:
            self.assertIsNone(cross_check(payload, EDITION, evidence(payload)))
        payload = synthetic()
        for bad in [None, {}, {"results": []}, {**evidence(payload), "sha256": "a"*64}]:
            self.assertIsNone(cross_check(payload, EDITION, bad))

    def test_pinned_extract_proves_all_records_and_binds_the_original_capture(self):
        payload = SOURCE.read_bytes()
        original = capture(payload, EDITION, EDITION)
        _extract.cache_clear()
        with patch("engine.gtfs.read_feed", side_effect=AssertionError), patch(
                "monitor.transition.read_feed", side_effect=AssertionError):
            result = cross_check(payload, EDITION, original)
        self.assertEqual([r["state"] for r in result["rows"]], ["verified"]*9)
        self.assertEqual([r["trips"] for r in result["rows"]], [1]*5+[3, 3, 1, 1])
        self.assertEqual(result["captureSha256"], digest(encode(original)))
        self.assertEqual(result["sha256"], digest(payload))
        result["rows"][0]["state"] = "disagrees"
        with patch("monitor.verification.inspect", side_effect=AssertionError):
            fresh = cross_check(payload, EDITION, original)
        self.assertEqual(fresh["rows"][0]["state"], "verified")


class RetainedProof(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name))

    def observe(self, at=BEFORE, signal=EDITION, record=True):
        return check(self.store, fetch=archived("20261210"), advertised=lambda: signal,
                     now=datetime.fromisoformat(at), capture_week=record)

    def view(self, at):
        return read_verification(self.store.directory, datetime.fromisoformat(at))

    def failed_check(self, at):
        with patch("monitor.source.fetch_latest", side_effect=SourceError()):
            event = check(self.store, advertised=lambda: None,
                          now=datetime.fromisoformat(at), capture_week=True)
        self.assertEqual((event["status"], event["issue"]), ("failed", "source"))
        return event

    def test_post_departure_failure_closes_the_retained_window_without_backfill(self):
        self.observe("2026-12-13T20:00:00Z")
        before = self.store.status(include_week=True)["pilotVerification"]
        self.assertEqual(before["rows"][0]["state"], "pending")
        self.assertEqual(self.view(EXACT)["rows"][0]["state"], "missed")
        failed = self.failed_check(EXACT)
        saved = self.store.status(include_week=True)["pilotVerification"]
        self.assertEqual([r["state"] for r in saved["rows"]], ["missed"]+["pending"]*8)
        self.assertEqual(saved["baseline"], before["baseline"])
        row = saved["rows"][0]
        self.assertIsNone(row["lastBefore"])
        self.assertEqual(row["lastLater"], {"id": failed["id"], "state": "unavailable"})
        self.assertEqual((row["beforeCount"], row["laterCount"]), (0, 0))
        review = self.view(EXACT)
        self.assertEqual(review["rows"][0]["state"], "missed")
        self.assertEqual(review["references"][failed["id"]]["matches"], [])
        # A later recovery establishes only a late observation.
        self.observe("2026-12-14T05:00:00Z")
        recovered = self.store.status(include_week=True)["pilotVerification"]["rows"][0]
        self.assertEqual((recovered["state"], recovered["beforeCount"], recovered["laterCount"]),
                         ("late", 0, 1))

    def test_first_failed_weekend_poll_between_departures_only_misses_earlier_line(self):
        for day in ("2026-12-19", "2026-12-20"):
            at = day+"T04:30:00Z"  # Stockholm 05:30, after 05:16 but before 06:00
            failed = self.failed_check(at)
            saved = self.store.status(include_week=True)["pilotVerification"]
            lines = {r["route"]: r for r in saved["rows"] if r["date"] == day}
            self.assertEqual(lines["1"]["state"], "missed")
            self.assertEqual(lines["150"]["state"], "unavailable")
            self.assertEqual(lines["1"]["lastLater"], {"id": failed["id"], "state": "unavailable"})
            self.assertEqual(lines["150"]["lastBefore"], lines["1"]["lastLater"])
            windows = {r["route"]: r["window"] for r in self.view(at)["rows"] if r["date"] == day}
            self.assertEqual(windows, {"1": "closed", "150": "open"})
            self.assertTrue(all(r["state"] == "pending" for r in saved["rows"] if r["date"] > day))

    def test_timing_and_service_day_not_backfilled_by_deeper_baseline_read(self):
        # The same bytes viewed before midnight do not count as a service-day check.
        self.observe("2026-12-13T22:59:59Z")
        report = self.view("2026-12-13T23:00:00Z")
        self.assertEqual(report["rows"][0]["state"], "pending")
        self.assertEqual(report["rows"][0]["archive"]["state"], "verified")
        self.assertEqual(self.view(EXACT)["rows"][0]["state"], "missed")
        with patch("monitor.verification.cross_check", return_value=None):
            old = self.observe()
        self.assertIn("pilotEvidence", old)
        self.assertNotIn("pilotVerification", old)
        self.assertEqual(self.view(EXACT)["rows"][0]["state"], "unmeasured")
        self.observe(EXACT)
        outcome = self.view(EXACT)["rows"][0]
        self.assertEqual(self.view(EXACT)["references"][old["id"]]["matches"], [])
        self.assertEqual((outcome["state"], outcome["beforeCount"], outcome["laterCount"]),
                         ("unmeasured", 0, 1))
        self.assertEqual(outcome["lastBefore"], {"id": old["id"], "state": "unmeasured"})

    def test_exact_cutoff_verified_only_on_its_own_day(self):
        first = self.observe()
        self.assertEqual(self.view(BEFORE)["rows"][0]["state"], "provisional")
        self.assertEqual(self.view(EXACT)["rows"][0]["state"], "verified")
        after = self.observe(EXACT)
        reference = self.view(EXACT)["references"][first["id"]]
        self.assertEqual(reference["sourceSha256"], first["digest"])
        self.assertEqual(reference["filteredSha256"], digest(SOURCE.read_bytes()))
        self.assertEqual(reference["matches"], [
            {"route": "600", "departure": "05:28", "tripIds": ["107600000545000001"]}])
        report = self.store.status(include_week=True)["pilotVerification"]
        target = report["rows"][0]
        self.assertEqual(target["lastBefore"], {"id": first["id"], "state": "verified"})
        self.assertEqual(target["lastLater"], {"id": after["id"], "state": "verified"})
        self.assertEqual((target["beforeCount"], target["laterCount"]), (1, 1))
        self.assertTrue(all(r["state"] == "pending" for r in report["rows"][1:]))

    def test_unavailable_source_cannot_extend_previous_confirmation(self):
        self.observe("2026-12-14T03:00:00Z")
        self.observe(signal="2026-12-11")
        report = self.view(EXACT)
        target = report["rows"][0]
        self.assertEqual(target["state"], "unverifiedSource")
        self.assertEqual(target["beforeCount"], 1)
        self.assertEqual(report["latestSource"]["state"], "behind")

    def test_new_invalid_attempt_cannot_inherit_an_older_match(self):
        self.observe("2026-12-14T03:00:00Z")
        self.observe()
        with self.store.writer() as db:
            data = self.store.snapshot(db)
            data["events"][0]["pilotVerification"]["rows"][0]["state"] = "uncertain"
            week = summarize(data, None)
            result = verify_snapshot(data, week, db)["rows"][0]
            self.assertEqual((result["state"], result["beforeCount"]), ("mixed", 1))
            self.assertEqual(result["lastBefore"]["state"], "uncertain")
            data["events"][0]["pilotVerification"] = None
            result = verify_snapshot(data, week, db)["rows"][0]
            self.assertEqual((result["state"], result["beforeCount"]), ("unmeasured", 1))

    def test_late_no_attempt_crossing_day_and_partial_history(self):
        self.observe(EXACT)
        self.assertEqual(self.view(EXACT)["rows"][0]["state"], "late")
        with self.store.writer() as db:
            data = self.store.snapshot(db)
            data["historyPruned"] = True
            rows = verify_snapshot(data, summarize(data, None), db)["rows"]
            self.assertEqual(rows[0]["state"], "partialHistory")
            data["mode"] = "demo"
            with self.assertRaises(ValueError):
                verify_snapshot(data, {}, db)
        self.observe("2026-12-16T04:00:00Z")
        rows = self.view("2026-12-16T05:30:00Z")["rows"]
        self.assertEqual([row["state"] for row in rows[:3]], ["late", "missed", "verified"])

    def test_mismatch_unavailable_age_or_missing_publication_never_verified(self):
        self.observe()
        with self.store.writer() as db:
            data = self.store.snapshot(db)
            source = data["events"][0]
            for changes, reason in [
                ({"status": "held", "issue": "coverage"}, "unavailable"),
                ({"published": None}, "unverifiedSource"),
                ({"published": "2026-12-09"}, "unverifiedSource"),
                ({"published": "2026-12-11"}, "unverifiedSource"),
                ({"version": "2026-12-06", "published": "2026-12-06"}, "unverifiedSource"),
                ({"skipped": ["2026-12-14"]}, "unavailable"),
                ({"start": "2026-12-13"}, "unavailable"),
                ({"pilotEvidence": None}, "unmeasured"),
            ]:
                altered = {**data, "events": [{**source, **changes}]}
                altered["latestPublication"] = altered["events"][0]["published"]
                rows = verify_snapshot(altered, summarize(altered, None), db)["rows"]
                self.assertEqual((rows[0]["state"], rows[0]["beforeCount"]), (reason, 0))

    def test_invalid_fingerprint_and_contradiction_disqualify_proof(self):
        self.observe()
        self.observe(EXACT)
        with self.store.writer() as db:
            data = self.store.snapshot(db)
            for change in [{"version": EDITION+"x"}, {"captureSha256": "0"*64},
                           {"sha256": "0"*64}, {"rows": []}, {"extra": False}]:
                broken = deepcopy(data)
                broken["events"][0]["pilotVerification"].update(change)
                result = verify_snapshot(broken, summarize(broken, None), db)["rows"][0]
                self.assertEqual(result["state"], "mixed")
                self.assertEqual(result["lastLater"]["state"], "invalid")
            for change in [{"trips": True}, {"nearby": True}, {"state": "outside"},
                           {"state": "unconfirmed"}, {"state": "outside", "trips": 0},
                           {"state": "unconfirmed", "trips": 0}]:
                broken = deepcopy(data)
                broken["events"][0]["pilotVerification"]["rows"][0].update(change)
                result = verify_snapshot(broken, summarize(broken, None), db)["rows"][0]
                self.assertEqual(result["lastLater"]["state"], "invalid")

    def test_closed_weekend_windows_use_separate_line_cutoffs(self):
        self.observe()
        with self.store.writer() as db:
            data = self.store.snapshot(db)
            for day, eligible in [(19, [0, 0, 1, 0]), (20, [0, 0, 0, 1])]:
                event = data["events"][0]
                stamp = f"2026-12-{day}"
                event.update(checked=stamp+"T04:16:00Z", version=stamp, published=stamp,
                             start=stamp, end=f"2026-12-{day+6}")
                event["pilotVerification"]["version"] = stamp
                data["latestPublication"] = stamp
                rows = verify_snapshot(data, summarize(data, None), db)["rows"][5:]
                self.assertEqual([r["laterCount"] for r in rows], eligible)
                self.assertEqual([r["beforeCount"] for r in rows], [int(day==19), int(day==20), 0, 0])

    def test_read_only_cli_includes_no_network_calls_or_storage_writes(self):
        with self.assertRaises(sqlite3.OperationalError):
            read_verification(self.store.directory/"absent")
        self.assertFalse((self.store.directory/"absent").exists())
        self.assertIsNone(self.view(BEFORE)["baseline"])
        self.observe()
        before = self.store.database.read_bytes()
        with (patch("monitor.source.fetch_latest") as fetch, patch("monitor.source.read_published") as signal,
              patch("monitor.verification.utcnow", return_value=datetime.fromisoformat(EXACT))):
            for args in [[], ["--text"]]:
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(main(["--directory", str(self.store.directory), *args]), 0)
                    if args:
                        self.assertIn("05:28-05:59", output.getvalue())
                    else:
                        self.assertEqual(json.loads(output.getvalue()), self.view(EXACT))
            fetch.assert_not_called()
            signal.assert_not_called()
        self.assertEqual(before, self.store.database.read_bytes())
        with self.store.writer() as db:
            db.execute("UPDATE baseline SET checksum = 'corrupt'")
        with self.assertRaises(IntegrityError):
            self.view(EXACT)
        self.assertIsNone(self.store.status(include_week=True)["pilotVerification"])
