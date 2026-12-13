"""Loopback-only, read-only view of the built app and retained comparisons."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from .lag import publication_lag
from .store import encode, IntegrityError

ROOT = Path(__file__).resolve().parents[1]
TYPES = {".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".woff2": "font/woff2", ".svg": "image/svg+xml", ".webp": "image/webp",
         ".png": "image/png", ".jpg": "image/jpeg"}
REPORT = re.compile(r"/monitor/reports/([0-9a-f]{24})[.]json")


class DashboardServer(ThreadingHTTPServer):
    # A browser can request the script, stylesheet, fonts and several study
    # files at once. The default backlog of five on older Python versions
    # dropped connections during two simultaneous local page loads.
    request_queue_size = max(64, ThreadingHTTPServer.request_queue_size)


def server(port, store, status, *, dist=ROOT / "dist"):
    dist = dist.resolve()
    if not (dist / "index.html").is_file() or not (dist / "monitor/demo.json").is_file():
        raise ValueError("Build the app with npm run build before starting the monitor.")
    headers = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))["headers"][0]["headers"]

    class Dashboard(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Do not log request paths or device details.

        def do_GET(self):
            try:
                result = self.view()
            except (OSError, sqlite3.Error, IntegrityError, ValueError):
                return self.send_error(503, "Monitor data unavailable")
            if not result:
                return self.send_error(404)
            raw, suffix = result
            self.send_response(200)
            for h in headers:
                self.send_header(h["key"], h["value"])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Type", TYPES[suffix])
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            if self.command == "GET":
                try:
                    self.wfile.write(raw)
                except (ConnectionError, TimeoutError):
                    pass

        do_HEAD = do_GET

        def view(self):
            host = self.headers.get("Host", "")
            if host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
                return None
            path = urlsplit(self.path).path
            if path == "/monitor/current.json":
                data = status(include_week=True)
                if data["mode"] == "local":
                    data = {**data, "publicationLag": publication_lag(data)}
                return encode(data), ".json"
            if match := REPORT.fullmatch(path):
                report = store.report(match[1])
                if report is not None:
                    return report, ".json"
            if path == "/":
                path = "/index.html"
            if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+", path):
                return None
            target = (dist / path[1:]).resolve()
            if not target.is_relative_to(dist) or target.suffix not in TYPES or not target.is_file():
                return None
            data = target.read_bytes()
            if path == "/index.html":
                data = data.replace(b"</head>", b'<meta name="local-monitor" content="enabled"/></head>')
            return data, target.suffix

    return DashboardServer(("127.0.0.1", port), Dashboard)
