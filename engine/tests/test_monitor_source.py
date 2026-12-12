"""Exercise the monitor's source boundary without making network requests."""

from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile, ZIP_DEFLATED

from monitor import source
from monitor.compare import compare

DAY = date(2026, 12, 10)
URL = source.BASE + "2026/12/sweden-20261210.zip"
INDEX = source.BASE + "2026/12/"
MODIFIED = "Fri, 11 Dec 2026 23:00:40 GMT"


def archive(version=DAY, *, departure="05:28", extra=None, overrides=None):
    """Two lines sharing one calendar and one pair of stops."""
    files = {
        "feed_info": "feed_id,feed_version\nSE," + version.isoformat(),
        "agency": "agency_id,agency_name\n258,Blekingetrafiken",
        "routes": "route_id,agency_id,route_short_name,route_type\nr,258,600,700\ns,258,150,700",
        "trips": "route_id,service_id,trip_id\nr,01,a\ns,01,b",
        "stop_times": ("trip_id,stop_id,arrival_time,departure_time,stop_sequence\n"
                       f"a,x,{departure}:00,{departure}:00,1\na,y,05:59:00,05:59:00,2\n"
                       "b,x,06:00:00,06:00:00,1\nb,y,06:43:00,06:43:00,2"),
        "stops": "stop_id,stop_name\nx,Resecentrum\ny,Bergåsa",
        "calendar": ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                     "01,0,0,0,0,0,0,0,20261201,20261231"),
        "calendar_dates": "service_id,date,exception_type\n01,20261214,1",
    }
    files.update(overrides or {})
    data = BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED) as z:
        for name, body in files.items():
            z.writestr(f"{name}.txt", body.encode("utf-8"))
        if extra:
            z.writestr(extra, b"other")
    return data.getvalue()


class Response(BytesIO):
    status = 200

    def __init__(self, data, url=URL, **headers):
        super().__init__(data)
        self.url = url
        self.headers = headers

    def geturl(self):
        return self.url


def error(code, **headers):
    return HTTPError(URL, code, "sensitive server message", headers, BytesIO())


class MonitorSourceTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.opener = self.enterContext(patch.object(source, "_open"))
        self.sleep = self.enterContext(patch.object(source.time, "sleep"))

    def fetch(self, **options):
        return source.fetch_latest(self.root, DAY, routes={"600"}, **options)

    def test_published_version_is_a_small_independent_request(self):
        self.opener.return_value = Response(
            b"\xef\xbb\xbffeed_id,feed_publisher_name,feed_version\nSE,Samtrafiken,2026-12-11\n",
            source.PUBLISHED,
        )
        self.assertEqual(source.read_published(), "2026-12-11")
        request = self.opener.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.resrobot.se/samtrafiken/gtfs/feed_info.txt")
        self.assertLess(self.opener.call_args.kwargs["timeout"], 10)
        self.assertIsNone(request.get_header("Authorization"))
        self.sleep.assert_not_called()

    def test_unavailable_or_malformed_version_signal_is_optional(self):
        for body in (b"", b"not data", b"feed_id,feed_version\nDK,2026-12-11",
                     b"feed_id,feed_version\nSE,2026-12-11\nSE,2026-12-12",
                     b"feed_id,feed_version\nSE,2026-12-32",
                     b"feed_id,feed_version\nSE,20261211",
                     b"feed_id,feed_version,feed_version\nSE,2026-12-11,2026-12-12",
                     b"x" * (source.MAX_INFO + 1)):
            self.opener.side_effect = [Response(body, source.PUBLISHED)]
            self.assertIsNone(source.read_published())
        for failure in (error(404), error(503), TimeoutError("sensitive"), Response(b"x", URL)):
            self.opener.side_effect = [failure]
            self.assertIsNone(source.read_published())
        self.sleep.assert_not_called()

    def test_latest_valid_index_links_only_and_small_output(self):
        listing = b"""
          <a href="sweden-20261209.zip">earlier</a>
          <a href="sweden-20261210.zip">latest</a>
          <a href="trafiklab-extra-20261210.zip">other</a>
          <a href="https://elsewhere.test/sweden-20261211.zip">off-site</a>
          <a href="../sweden-20261210.zip">relative</a>
          <a href="sweden-20261211.zip">future</a>
          <a href="sweden-20261232.zip">invalid</a>"""
        raw = archive()
        self.opener.side_effect = [Response(listing, INDEX), Response(raw, ETag='"v1"')]
        result = self.fetch()
        self.assertEqual([call.args[0].full_url for call in self.opener.call_args_list], [INDEX, URL])
        self.assertEqual(result["date"], DAY.isoformat())
        self.assertEqual(result["sha256"], sha256(raw).hexdigest())
        self.assertEqual(result["etag"], '"v1"')
        self.assertEqual(list(self.root.iterdir()), [result["path"]])
        with ZipFile(result["path"]) as feed:
            self.assertEqual(feed.testzip(), None)
            self.assertIn(b"600", feed.read("routes.txt"))
            self.assertNotIn(b"150", feed.read("routes.txt"))
            self.assertIn(b"01,a", feed.read("trips.txt"))
            self.assertNotIn(b"01,b", feed.read("trips.txt"))

    def test_month_rollover_and_bounded_discovery(self):
        nov = source.BASE + "2026/11/"
        url = nov + "sweden-20261130.zip"
        raw = archive(date(2026, 11, 30))
        self.opener.side_effect = [
            error(404), Response(b'<a href="sweden-20261130.zip">Nov</a>', nov), Response(raw, url)
        ]
        self.assertEqual(self.fetch()["url"], url)
        self.opener.reset_mock()
        self.opener.side_effect = [Response(b"no links", INDEX), error(404)]
        with self.assertRaisesRegex(source.SourceError, "No historical"):
            self.fetch()
        self.assertEqual(self.opener.call_count, 2)

    def test_304_validators_and_same_day_reissue_preserve_both_versions(self):
        first, changed = archive(), archive(departure="05:26")
        self.opener.side_effect = [
            Response(first, ETag='"a"', **{"Last-Modified": MODIFIED}),
            error(304), Response(changed, ETag='"b"'),
        ]
        initial = self.fetch(stamp=DAY)
        previous = {key: value for key, value in initial.items() if key != "path"}
        self.assertEqual(self.fetch(stamp=DAY, previous=previous), {**previous, "path": None})
        self.assertEqual(self.opener.call_args.args[0].get_header("If-none-match"), '"a"')
        updated = self.fetch(stamp=DAY, previous=previous)
        self.assertEqual(updated["sha256"], sha256(changed).hexdigest())
        self.assertEqual(updated["etag"], '"b"')
        self.assertNotEqual(updated["path"], initial["path"])
        self.assertTrue(initial["path"].is_file())

    def test_last_modified_or_digest_fallback(self):
        raw = archive()
        self.opener.side_effect = [
            Response(raw, **{"Last-Modified": MODIFIED}), error(304), Response(raw)
        ]
        previous = self.fetch(stamp=DAY)
        unchanged = self.fetch(stamp=DAY, previous=previous)
        self.assertIsNone(unchanged["path"])
        self.assertEqual(self.opener.call_args.args[0].get_header("If-modified-since"), MODIFIED)
        previous.update(etag='"bad"\r\nUnexpected: x', modified="invalid")
        self.assertIsNone(self.fetch(stamp=DAY, previous=previous)["path"])
        self.assertIsNone(self.opener.call_args.args[0].get_header("If-none-match"))
        self.assertIsNone(self.opener.call_args.args[0].get_header("If-modified-since"))

    def test_unrelated_state_cannot_control_address_or_send_validators(self):
        previous = {"date": DAY.isoformat(), "url": "https://elsewhere.test",
                    "sha256": "0"*64, "etag": '"old"', "modified": MODIFIED}
        self.opener.side_effect = [error(304), error(302), Response(archive(), "https://elsewhere.test")]
        for _ in range(3):
            with self.assertRaises(source.SourceError):
                self.fetch(stamp=DAY, previous=previous)
            request = self.opener.call_args.args[0]
            self.assertEqual(request.full_url, URL)
            self.assertIsNone(request.get_header("If-none-match"))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_bounded_retries_and_no_sensitive_errors(self):
        self.opener.side_effect = [error(503), TimeoutError("secret"), Response(archive())]
        self.assertTrue(self.fetch(stamp=DAY)["path"].is_file())
        self.assertEqual(self.sleep.call_count, 2)
        self.opener.reset_mock()
        self.opener.side_effect = [error(503) for _ in range(source.ATTEMPTS)]
        with self.assertRaisesRegex(source.SourceError, r"^Archive request failed \(HTTP 503\)$") as raised:
            self.fetch(stamp=DAY)
        self.assertNotIsInstance(raised.exception, source.InvalidSource)
        self.assertEqual(self.opener.call_count, source.ATTEMPTS)
        self.opener.reset_mock()
        self.opener.side_effect = error(429, **{"Retry-After": "600"})
        with self.assertRaises(source.SourceError):
            self.fetch(stamp=DAY)
        self.assertEqual(self.opener.call_count, 1)

    def test_partial_download_is_truncated_before_retry(self):
        raw = archive()
        self.opener.side_effect = [Response(b"short", **{"Content-Length": "50"}), Response(raw)]
        self.assertEqual(self.fetch(stamp=DAY)["sha256"], sha256(raw).hexdigest())
        self.assertEqual(self.opener.call_count, 2)

    def test_corrupt_mislabeled_or_unsafe_archive_leaves_no_files(self):
        for raw in (b"not a zip", archive(date(2026, 12, 9)), archive(extra="../escape.txt"),
                    archive(extra="frequencies.txt"), archive(overrides={"feed_info": "feed_id,feed_version\nSE,bad"}),
                    archive(overrides={"feed_info": "feed_id,feed_version\nDK,2026-12-10"})):
            self.opener.side_effect = [Response(raw)]
            with self.assertRaises(source.InvalidSource):
                self.fetch(stamp=DAY)
            self.assertEqual(list(self.root.iterdir()), [])
        self.sleep.assert_not_called()

    def test_partial_selection_preserves_missing_route_evidence(self):
        labels = {"600", "150"}
        missing = archive(overrides={
            "routes": "route_id,agency_id,route_short_name,route_type\nr,258,600,700\ns,258,151,700",
        })
        self.opener.side_effect = [Response(archive()), Response(missing)]
        old = source.fetch_latest(self.root, DAY, routes=labels, stamp=DAY)
        new = source.fetch_latest(self.root, DAY, routes=labels, stamp=DAY, previous=old)
        with ZipFile(new["path"]) as feed:
            self.assertIn(b"600", feed.read("routes.txt"))
            self.assertNotIn(b"150", feed.read("routes.txt"))
            self.assertNotIn(b"01,b", feed.read("trips.txt"))
        result = compare(old["path"], new["path"], date(2026, 12, 14), 1, labels)
        self.assertEqual(result["diagnostics"], [
            {"kind": "missing", "date": "2026-12-14", "route": "150", "old": 1, "new": 0}
        ])

    def test_empty_inactive_nonbus_or_malformed_selection_is_invalid(self):
        for raw in (
            archive(overrides={"routes": "route_id,agency_id,route_short_name,route_type\ns,258,150,700"}),
            archive(overrides={"routes": "route_id,agency_id,route_short_name,route_type\nr,258,600,2"}),
            archive(overrides={"trips": "route_id,service_id,trip_id\ns,01,b"}),
            archive(overrides={"calendar_dates": "service_id,date,exception_type\n01,20261214,2"}),
            archive(overrides={"stops": "stop_id,stop_name\nx,Resecentrum"}),
            archive(overrides={"trips": "route_id,trip_id\nr,a"}),
            archive(departure="secret"),
        ):
            self.opener.side_effect = [Response(raw)]
            with self.assertRaises(source.InvalidSource) as raised:
                self.fetch(stamp=DAY)
            self.assertNotIn("secret", str(raised.exception))
            self.assertEqual(list(self.root.iterdir()), [])
        self.sleep.assert_not_called()

    def test_weekly_service_accounts_for_removed_dates(self):
        calendar = ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                    "01,1,0,0,0,0,0,0,20261214,")
        for end in ("20261220", "20261221"):
            self.opener.side_effect = [Response(archive(overrides={
                "calendar": calendar + end, "calendar_dates": "service_id,date,exception_type\n01,20261214,2",
            }))]
            if end == "20261220":
                with self.assertRaises(source.InvalidSource):
                    self.fetch(stamp=DAY)
            else:
                self.assertTrue(self.fetch(stamp=DAY)["path"].is_file())

    def test_storage_failure_is_not_an_invalid_timetable(self):
        for operation in ("monitor.source.extract", "engine.gtfs.ZipFile"):
            self.opener.side_effect = [Response(archive())]
            with patch(operation, side_effect=OSError("private path")):
                with self.assertRaises(source.SourceError) as raised:
                    self.fetch(stamp=DAY)
            self.assertNotIsInstance(raised.exception, source.InvalidSource)
            self.assertNotIn("private", str(raised.exception))
            self.assertEqual(list(self.root.iterdir()), [])

    def test_expanded_declared_and_streamed_size_limits(self):
        with patch.object(source, "MAX_EXPANDED", 1):
            self.opener.side_effect = [Response(archive())]
            with self.assertRaises(source.InvalidSource):
                self.fetch(stamp=DAY)
        with patch.object(source, "MAX_DOWNLOAD", 4):
            for response in (Response(b"test", **{"Content-Length": "10000"}), Response(b"12345")):
                self.opener.side_effect = [response]
                with self.assertRaisesRegex(source.SourceError, "size"):
                    self.fetch(stamp=DAY)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_forbid_invalid_date_empty_selection_and_rollback(self):
        with self.assertRaises(source.SourceError):
            self.fetch(stamp=date(2026, 12, 11))
        with self.assertRaises(source.SourceError):
            source.fetch_latest(self.root, DAY, routes=set())
        self.opener.assert_not_called()
        self.opener.side_effect = [Response(b'<a href="sweden-20261209.zip">old</a>', INDEX)]
        with self.assertRaisesRegex(source.SourceError, "older"):
            self.fetch(previous={"date": DAY.isoformat()})
