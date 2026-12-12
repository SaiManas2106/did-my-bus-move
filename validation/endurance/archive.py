"""Tiny national-style feeds and an in-memory HTTP transport. Never open a socket."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from urllib.error import HTTPError
from zipfile import ZipFile, ZipInfo

from monitor import source
from monitor.store import ROUTES, digest


@dataclass(frozen=True)
class Edition:
    day: date
    minute: int = 30
    missing: bool = False

    @property
    def version(self):
        return self.day.isoformat()

    def archive(self):
        routes = ["route_id,agency_id,route_short_name,route_type"]
        trips = ["route_id,service_id,trip_id"]
        calls = ["trip_id,stop_id,arrival_time,departure_time,stop_sequence"]
        for line in ROUTES:
            if self.missing and line == "600":
                continue
            routes.append(f"r{line},258,{line},700")
            trips.append(f"r{line},daily,t{line}")
            dep = f"06:{self.minute:02d}:00" if line == "600" else "06:00:00"
            calls.extend([f"t{line},91001,{dep},{dep},1", f"t{line},91002,07:00:00,07:00:00,2"])
        tables = {
            "agency": "agency_id,agency_name,agency_timezone\n258,Blekingetrafiken,Europe/Stockholm",
            "feed_info": f"feed_id,feed_version\nSE,{self.version}",
            "routes": "\n".join(routes),
            "trips": "\n".join(trips),
            "stops": "stop_id,stop_name\n91001,Test North\n91002,Test South",
            "stop_times": "\n".join(calls),
            "calendar": (
                "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                "daily,1,1,1,1,1,1,1,20260101,20271231"
            ),
            "calendar_dates": "service_id,date,exception_type\ndaily,20251231,1",
        }
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            for name, body in tables.items():
                entry = ZipInfo(name + ".txt")
                entry.create_system = 0
                archive.writestr(entry, body)
        return buffer.getvalue()


class Response(BytesIO):
    status = 200

    def __init__(self, url, data, **headers):
        super().__init__(data)
        self.url = url
        self.headers = {"Content-Length": str(len(data)), **headers}

    def geturl(self):
        return self.url


class Transport:
    def __init__(self):
        self.counts = Counter()

    def serve(self, edition, *, fault=None, alias=None, published=None):
        self.day = edition.day
        self.body = edition.archive()
        self.etag = '"' + digest((alias or edition).archive()) + '"'
        self.signal = published or edition.version
        self.fault = fault
        self.attempts = 0

    def __call__(self, request, timeout):
        url = request.full_url
        if url == source.PUBLISHED:
            self.counts["publication"] += 1
            if self.fault == "noSignal":
                raise TimeoutError("simulated missing version")
            return Response(url, f"feed_id,feed_version\nSE,{self.signal}".encode())
        month = source.BASE + self.day.strftime("%Y/%m/")
        name = self.day.strftime("sweden-%Y%m%d.zip")
        if url.startswith(source.BASE) and url.endswith("/"):
            self.counts["index"] += 1
            listing = f'<a href="{name}">feed</a>' if url == month else "<html></html>"
            return Response(url, listing.encode())
        if url != month + name:
            raise AssertionError("Unexpected archive URL")
        self.attempts += 1
        if self.fault == "offline" or self.fault == "retry" and self.attempts == 1:
            self.counts["timeout"] += 1
            raise TimeoutError("simulated archive outage")
        if self.fault == "truncated":
            self.counts["truncated"] += 1
            return Response(url, self.body[:-12], **{"Content-Length": str(len(self.body))})
        if self.fault == "invalid":
            self.counts["invalid"] += 1
            return Response(url, b"simulated invalid zip")
        if request.get_header("If-none-match") == self.etag:
            self.counts["notModified"] += 1
            raise HTTPError(url, 304, "Not modified", {"ETag": self.etag}, BytesIO())
        self.counts["downloads"] += 1
        return Response(url, self.body, ETag=self.etag)
