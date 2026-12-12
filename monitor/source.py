"""Read the public GTFS Sverige 2 historical archive. No keys, uploads or redirects."""

from collections import defaultdict
from contextlib import redirect_stdout
import csv
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPException
import io
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib

from engine.gtfs import _bus_routes, _day, _rows, _WEEK, read_feed
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze

BASE = "https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/"
PUBLISHED = "https://api.resrobot.se/samtrafiken/gtfs/feed_info.txt"
MAX_INFO = 64 * 1024
MAX_INDEX = 256 * 1024
MAX_DOWNLOAD = 128 * 1024**2
MAX_EXPANDED = 1536 * 1024**2
ATTEMPTS = 3
HEADER_LIMIT = 192
TEMPORARY = {408, 429, 500, 502, 503, 504}
HEADERS = {"User-Agent": "DidMyBusMove/1.0", "Accept-Encoding": "identity", "Cache-Control": "no-cache"}


class SourceError(RuntimeError):
    """Short, display-safe failure. Do not echo response bodies or local paths."""


class InvalidSource(SourceError):
    """A completed download contains an unusable timetable."""


class ReversedSource(SourceError):
    """Discovery or the same archive's modification date moved backwards."""

    def __init__(self, version):
        super().__init__("Archive discovery returned an older version")
        self.version = version


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_open = build_opener(_NoRedirect()).open


class _ArchiveIndex(HTMLParser):
    def __init__(self, month, today):
        super().__init__()
        self.month, self.today = month, today
        self.days = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        link = dict(attrs).get("href") or ""
        matched = re.fullmatch(r"sweden-([0-9]{8})\.zip", link)
        if matched:
            try:
                day = date.fromisoformat(matched[1])
            except ValueError:
                return
            if day.replace(day=1) == self.month and day <= self.today:
                self.days.add(day)


def _validator(value, *, etag=False):
    if not isinstance(value, str) or len(value) > HEADER_LIMIT or not re.fullmatch(r"[ -~]+", value):
        return None
    if etag:
        return value if re.fullmatch(r'(?:W/)?"[!#-~]*"', value) else None
    try:
        if value.endswith(" GMT") and parsedate_to_datetime(value).tzinfo is not None:
            return value
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def _copy(response, target, limit, deadline):
    size = response.headers.get("Content-Length")
    if size is not None and (not re.fullmatch(r"[0-9]{1,12}", size) or int(size) > limit):
        raise SourceError("Archive exceeds the permitted size or has an invalid length")
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        raise SourceError("Unsupported archive response encoding")
    target.seek(0)
    target.truncate(0)
    total = 0
    checksum = sha256()
    while True:
        if time.monotonic() > deadline:
            raise SourceError("Archive download exceeded its time limit")
        block = response.read1(min(256 * 1024, limit + 1 - total))
        if not block:
            break
        total += len(block)
        if total > limit:
            raise SourceError("Archive exceeds the permitted size")
        checksum.update(block)
        target.write(block)
    if not total or (size is not None and total != int(size)):
        raise HTTPException("Incomplete archive response")
    return checksum.hexdigest()


def _version(data):
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    row = next(rows, {})
    fields = rows.fieldnames or []
    if (row.get("feed_id") != "SE" or not row.get("feed_version") or None in row
            or len(fields) != len(set(fields)) or next(rows, None) is not None):
        raise InvalidSource("Invalid national archive metadata")
    version = row["feed_version"]
    if date.fromisoformat(version).isoformat() != version:
        raise InvalidSource("Invalid feed version")
    return version


def read_published() -> str | None:
    """Optional keyless version signal only. Never substitute it for archive data."""
    request = Request(PUBLISHED, headers=HEADERS)
    try:
        deadline = time.monotonic() + 8
        with _open(request, timeout=6) as response:
            if response.status != 200 or response.geturl() != PUBLISHED:
                return None
            body = io.BytesIO()
            _copy(response, body, MAX_INFO, deadline)
            return _version(body.getvalue())
    except HTTPError as exc:
        exc.close()
    except (HTTPException, OSError, ValueError, csv.Error, SourceError):
        pass
    return None


def _get(url, target, *, index=False, previous=None):
    """Retry transient HTTP and transport errors. Never retry a policy violation."""
    headers = HEADERS.copy()
    if previous:
        etag = _validator(previous.get("etag"), etag=True)
        modified = _validator(previous.get("modified"))
        if etag:
            headers["If-None-Match"] = etag
        elif modified:
            headers["If-Modified-Since"] = modified
    request = Request(url, headers=headers)
    deadline = time.monotonic() + (55 if index else 300)
    failure = "Archive service unavailable"
    for attempt in range(ATTEMPTS):
        delay = 2 ** attempt
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            with _open(request, timeout=min(20 if index else 120, remaining)) as response:
                if response.status != 200 or response.geturl() != url:
                    raise SourceError("Unexpected archive response")
                checksum = _copy(response, target, MAX_INDEX if index else MAX_DOWNLOAD, deadline)
                return {
                    "sha256": checksum,
                    "etag": _validator(response.headers.get("ETag"), etag=True),
                    "modified": _validator(response.headers.get("Last-Modified")),
                }
        except HTTPError as exc:
            with exc:
                if index and exc.code == 404:
                    return None
                if exc.code == 304 and previous and (etag or modified):
                    # Check both known validators even when only the ETag was sent.
                    validators = (("ETag", etag), ("Last-Modified", modified))
                    if exc.geturl() != url or (exc.headers and any(
                            expected and exc.headers.get(field, expected) != expected
                            for field, expected in validators)):
                        raise SourceError("Inconsistent archive validation") from None
                    if not modified and exc.headers:
                        modified = _validator(exc.headers.get("Last-Modified"))
                    return {"sha256": previous["sha256"], "etag": etag, "modified": modified}
                failure = f"Archive request failed (HTTP {exc.code})"
                if exc.code not in TEMPORARY:
                    break
                retry = exc.headers.get("Retry-After") if exc.headers else None
                if retry:
                    if not re.fullmatch("[0-9]{1,2}", retry) or int(retry) > 10:
                        break  # Respect longer server backoffs on a future run.
                    delay = max(delay, int(retry))
        except (OSError, HTTPException):
            failure = "Archive transfer failed or was interrupted"
        if attempt + 1 < ATTEMPTS and time.monotonic() + delay < deadline:
            time.sleep(delay)
        else:
            break
    raise SourceError(failure)


def _latest(today):
    month = today.replace(day=1)
    for _ in range(2):
        data = io.BytesIO()
        if _get(BASE + month.strftime("%Y/%m/"), data, index=True):
            listing = _ArchiveIndex(month, today)
            listing.feed(data.getvalue().decode("utf-8-sig"))
            listing.close()
            if listing.days:
                return max(listing.days)
        month = (month - timedelta(days=1)).replace(day=1)
    raise SourceError("No historical national feed found in the last two archive months")


def _validate(path, stamp):
    """Enforce limits before streaming only named CSV members, never extracting paths."""
    with ZipFile(path) as source:
        members = source.infolist()
        if (len(members) > 40 or len({m.filename for m in members}) != len(members)
                or sum(m.file_size for m in members) > MAX_EXPANDED
                or any(m.flag_bits & 1 or m.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                       or not re.fullmatch(r"[\w.-]+\.txt", m.filename) for m in members)):
            raise InvalidSource("Unsafe or unsupported national archive structure")
        if source.getinfo("feed_info.txt").file_size > MAX_INFO:
            raise InvalidSource("Invalid national archive metadata")
        if _version(source.read("feed_info.txt")) != stamp.isoformat():
            raise InvalidSource("Feed version does not match the archive date")


def _service_samples(path):
    """One operating date per service validates trips without expanding a year of journeys."""
    samples = {}
    removed = defaultdict(set)
    with ZipFile(path) as feed:
        # Sverige 2 normally lists each service date as an explicit addition.
        for row in _rows(feed, "calendar_dates", "service_id date exception_type"):
            service, day = row["service_id"], _day(row["date"])
            if row["exception_type"] == "1":
                samples.setdefault(service, day)
            else:
                removed[service].add(day)
        # Also admit regular weekly services whose only exceptions are removals.
        for row in _rows(feed, "calendar", "service_id start_date end_date " + " ".join(_WEEK)):
            service = row["service_id"]
            if service in samples or not any(row[name] == "1" for name in _WEEK):
                continue
            start, end = _day(row["start_date"]), _day(row["end_date"])
            for ordinal in range(start.toordinal(), end.toordinal() + 1):
                day = date.fromordinal(ordinal)
                if row[_WEEK[day.weekday()]] == "1" and day not in removed[service]:
                    samples[service] = day
                    break
    return set(samples.values())


def _subset(raw, day, scratch, routes):
    """Keep partial coverage for comparison, but never accept an empty schedule."""
    try:
        _validate(raw, day)
        stamp = day.strftime("%Y%m%d")
        name = f"blekinge-{stamp}.zip"
        # The archive reproduction commands print checksums and require an
        # exact label set. Only request bus labels present in this edition.
        with redirect_stdout(io.StringIO()):
            extract(raw, scratch)
            with ZipFile(scratch / name) as agency:
                buses, _ = _bus_routes(agency, routes, "Blekingetrafiken")
            labels = {label for label, _ in buses.values()}
            if not labels:
                raise InvalidSource("Archive contains none of the selected bus lines")
            freeze(stamp, scratch, scratch / "filtered", labels=labels)
        path = scratch / "filtered" / name
        dates = _service_samples(path)
        if not dates or not any(read_feed(path, dates, labels, agency="Blekingetrafiken").values()):
            raise InvalidSource("Archive has no active service on the selected bus lines")
        return path
    except (ValueError, OverflowError, KeyError, IndexError, StopIteration, BadZipFile,
            csv.Error, zlib.error, NotImplementedError, EOFError) as exc:
        # read_feed wraps even local filesystem failures in FeedError.
        if isinstance(exc.__cause__, OSError):
            raise SourceError("Unable to read the selected timetable") from None
        raise InvalidSource("Invalid national archive or selected timetable") from None


def fetch_latest(directory: Path, today: date, *, previous: dict | None = None,
                 routes: set[str], stamp: date | None = None) -> dict:
    """Fetch one dated source and atomically publish a complete, route-filtered ZIP.

    A previous result must describe the same route selection. Supply no previous
    metadata when rebuilding a missing local file or changing the selected lines.
    """
    if (type(today) is not date or today.year < 2012 or
            stamp is not None and (type(stamp) is not date or stamp > today or stamp.year < 2012)):
        raise SourceError("Invalid archive date")
    if not routes or any(not isinstance(label, str) or not label.strip() for label in routes):
        raise SourceError("Select at least one route label")
    try:
        day = stamp or _latest(today)
        version = day.isoformat()
        date_key = day.strftime("%Y%m%d")
        name = f"sweden-{date_key}.zip"
        url = BASE + day.strftime("%Y/%m/") + name
        if not stamp and previous and isinstance(previous.get("date"), str) and previous["date"] > version:
            raise ReversedSource(version)
        if not (previous and previous.get("date") == version and previous.get("url") == url
                and re.fullmatch("[0-9a-f]{64}", str(previous.get("sha256", "")))):
            previous = None
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory) as work:
            scratch = Path(work)
            raw = scratch / name
            with raw.open("wb") as target:
                # Keep the prior digest and modification date for comparison
                # even when this check must retrieve the bytes unconditionally.
                conditional = previous if previous and not previous.get("refresh") else None
                metadata = _get(url, target, previous=conditional)
            result = {"date": version, "url": url, "path": None, **metadata}
            if previous:
                # A missing header must neither erase chronology nor cause an
                # old validator to be sent for newly downloaded bytes.
                floor = _validator(previous.get("modified")) or _validator(previous.get("modifiedFloor"))
                if floor and not metadata["modified"]:
                    result["modifiedFloor"] = floor
                elif floor and parsedate_to_datetime(metadata["modified"]) < parsedate_to_datetime(floor):
                    raise ReversedSource(version)
            if previous and metadata["sha256"] == previous["sha256"]:
                return result
            subset = _subset(raw, day, scratch, routes)
            output = directory / f"blekinge-{date_key}-{digest(subset)}.zip"
            subset.replace(output)
            result["path"] = output
            return result
    except (OSError, ValueError, OverflowError):
        raise SourceError("Unable to retrieve or store the selected timetable") from None
