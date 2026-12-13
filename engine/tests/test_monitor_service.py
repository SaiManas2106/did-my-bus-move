"""Exercise scheduling with a virtual clock and the actual local HTTP handler."""
from datetime import datetime, timedelta
from http.client import HTTPConnection
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from monitor.__main__ import Poller, main
from monitor.run import ClockRollback, iso, stockholm_day
from monitor.server import server
from monitor.store import Store, encode

NOW = datetime.fromisoformat("2026-12-12T10:00:00Z")


class Service(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root / "private")
        self.dist = self.root / "dist"
        (self.dist / "monitor").mkdir(parents=True)
        (self.dist / "index.html").write_text("<head></head>", encoding="utf-8")
        (self.dist / "monitor/demo.json").write_text("{}", encoding="utf-8")
        self.now = NOW

    def now_utc(self):
        return self.now

    def record(self, status="baseline", payload=None):
        event = {"checked": iso(self.now), "status": status, "published": None,
                 "version": "2026-12-10", "issue": None, "inputs": None}
        with self.store.writer() as db:
            self.store.save(db, event, payload)
        return event

    def poller(self):
        return Poller(self.store, 360, now=self.now_utc)

    def test_schedule_resumes_without_duplicate_or_catchup_storm(self):
        self.record()
        poller = self.poller()
        self.assertEqual(poller.status()["nextCheck"], "2026-12-12T16:00:00Z")
        with patch("monitor.__main__.check") as check, patch("sys.stdout", new=StringIO()):
            poller.step()
            check.assert_not_called()
            self.now += timedelta(days=2)
            check.return_value = {"status": "unchanged", "checked": iso(self.now), "issue": None,
                                  "version": "2026-12-10", "published": "2026-12-11"}
            poller.step()
            poller.step()
            check.assert_called_once_with(self.store, scheduled_interval=360, capture_week=True)
            self.assertEqual(poller.due, self.now + timedelta(hours=6))

    def test_first_run_and_failure_retry(self):
        self.assertEqual(self.poller().due, self.now)
        self.record("failed")
        self.assertEqual(self.poller().due, self.now + timedelta(minutes=30))
        self.now += timedelta(hours=2)
        poller = self.poller()
        with patch("monitor.__main__.check", side_effect=sqlite3.OperationalError()), patch("sys.stderr", new=StringIO()):
            poller.step()
            self.assertEqual(poller.due, self.now + timedelta(minutes=30))

    def test_unrecorded_failures_block_last_success_until_the_next_commit(self):
        event = self.record()
        poller = self.poller()
        self.now += timedelta(hours=6)
        with patch("monitor.__main__.check", side_effect=sqlite3.OperationalError()), patch("sys.stderr", new=StringIO()):
            for _ in range(2):
                poller.step()
                state = poller.status()
                self.assertEqual(state["events"], [event])
                self.assertTrue(state["retrying"])
                self.now += timedelta(minutes=30)
                self.assertEqual(state["nextCheck"], iso(self.now))
        success = {**event, "checked": iso(self.now)}
        with patch("monitor.__main__.check", return_value=success), patch("sys.stdout", new=StringIO()):
            poller.step()
        self.assertNotIn("retrying", poller.status())
        self.assertEqual(poller.due, self.now + timedelta(hours=6))

    def test_status_distinguishes_an_older_advertisement_from_a_new_reading(self):
        self.record()
        with self.store.writer() as db:
            self.store.save_progress(db, {"archive": "2026-12-10", "published": "2026-12-11",
                                          "hashes": [], "probe": None})
        state = self.poller().status()
        self.assertEqual(state["latestPublication"], "2026-12-11")
        self.assertIsNone(state["events"][0]["published"])
        self.assertNotIn("latestPublication", self.store.status(mode="demo"))

    def test_stockholm_dates_are_independent_of_host_zone(self):
        for month, hour in ((1, 23), (7, 22)):
            moment = NOW.replace(month=month, hour=hour)
            self.assertEqual(stockholm_day(moment).day, 13)
            self.assertEqual(stockholm_day(moment - timedelta(seconds=1)).day, 12)

    def test_clock_adjustment_during_a_check_schedules_a_retry_without_an_event(self):
        poller = self.poller()
        with patch("monitor.__main__.check", side_effect=ClockRollback()), patch("sys.stderr", new=StringIO()) as log:
            poller.step()
        self.assertIn("Clock moved backwards", log.getvalue())
        self.assertTrue(poller.status()["retrying"])
        self.assertEqual(poller.due, self.now + timedelta(minutes=30))
        self.assertEqual(self.store.status()["events"], [])

    def test_no_write_to_site_and_no_aggressive_schedule(self):
        for options in (["--directory", "public/db"], ["--directory", "dist/db"],
                        ["--interval-minutes", "2"], ["--port", "0"]):
            with self.assertRaises(SystemExit), patch("sys.stderr", new=StringIO()):
                main(["watch", *options])

    def test_dashboard_exposes_only_static_assets_status_and_valid_comparisons(self):
        payload = encode({"note": "sample"})
        event = self.record(payload=payload)
        http = server(0, self.store, self.poller().status, dist=self.dist)
        self.addCleanup(http.server_close)
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(http.shutdown)

        def get(target, method="GET", headers=None):
            client = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
            try:
                client.request(method, target, headers=headers or {})
                response = client.getresponse()
                return response.status, response.headers, response.read()
            finally:
                client.close()

        self.assertEqual(http.server_address[0], "127.0.0.1")
        self.assertIn(b"local-monitor", get("/?view=monitor")[2])
        code, headers, body = get("/monitor/current.json")
        self.assertEqual(code, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(json.loads(body)["events"], [event])
        lag = json.loads(body)["publicationLag"]
        self.assertEqual(lag["format"], "publication-lag/1")
        self.assertEqual((lag["checks"], lag["missingSignals"]), (1, 1))
        self.assertEqual(lag["editions"], [])
        self.assertEqual(lag["transition"]["date"], "2026-12-14")
        report = "/monitor/reports/" + event["id"] + ".json"
        self.assertEqual(get(report)[2], payload)
        self.assertEqual(get(report, "HEAD")[2], b"")
        self.assertEqual(get("/monitor/current.json", headers={"Host": "invalid.test"})[0], 404)
        self.assertEqual(get("/monitor/current.json", "POST")[0], 501)
        for path in ("/monitor.sqlite3", "/../private/monitor.sqlite3", "/%2e%2e/data.json",
                     "/monitor/reports/unknown.json", "/monitor/", "/.git/config"):
            self.assertEqual(get(path)[0], 404)
        with self.store.writer() as db:
            db.execute("UPDATE checks SET report=x'ff'")
        self.assertEqual(get(report)[0], 503)
        with self.store.writer() as db:
            db.execute("UPDATE checks SET event=replace(event, '2026-12-10', '2026-12-11')")
        self.assertEqual(get("/monitor/current.json")[0], 503)

    def test_dashboard_keeps_one_static_build_while_observations_stay_live(self):
        assets = self.dist / "assets"
        assets.mkdir()
        (assets / "app-old.js").write_bytes(b"old")
        (self.dist / "private.json").write_bytes(b"unlisted")
        http = server(0, self.store, self.store.status, dist=self.dist)
        self.addCleanup(http.server_close)
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(http.shutdown)

        def get(target):
            client = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
            try:
                client.request("GET", target)
                response = client.getresponse()
                return response.status, response.read()
            finally:
                client.close()

        original = get("/")
        self.assertEqual(json.loads(get("/monitor/current.json")[1])["events"], [])
        (assets / "app-old.js").rename(assets / "app-new.js")
        (self.dist / "index.html").write_bytes(b"changed")
        (self.dist / "monitor/demo.json").write_bytes(b"changed")
        event = self.record(payload=encode({"note": "new"}))
        self.assertEqual(get("/"), original)
        self.assertEqual(get("/assets/app-old.js"), (200, b"old"))
        self.assertEqual(get("/monitor/demo.json"), (200, b"{}"))
        self.assertEqual(get("/assets/app-new.js")[0], 404)
        self.assertEqual(get("/private.json")[0], 404)
        self.assertEqual(json.loads(get("/monitor/current.json")[1])["events"], [event])
        self.assertEqual(json.loads(get("/monitor/reports/" + event["id"] + ".json")[1]), {"note": "new"})

    def test_simultaneous_dashboard_loads_can_queue_before_the_next_accept(self):
        # Two tabs can each request six resources before the server thread
        # next runs. Fill that queue deterministically, without sleep timing.
        http = server(0, self.store, self.store.status, dist=self.dist)
        self.addCleanup(http.server_close)
        clients = []
        for path in ["/", "/monitor/demo.json"] * 6:
            client = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
            self.addCleanup(client.close)
            client.request("GET", path)
            clients.append((client, path))
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(http.shutdown)
        for client, path in clients:
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            body = response.read()
            self.assertIn(b"local-monitor" if path == "/" else b"{}", body)

    def test_unbuilt_server_does_not_contact_the_archive(self):
        with self.assertRaises(ValueError):
            server(0, self.store, self.store.status, dist=self.root / "missing")
