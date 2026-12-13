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


def _static_files(dist):
    """Keep the running dashboard on one build, even during a later Vite rebuild."""
    inventory = json.loads((ROOT / "validation/readiness/public.sha256.json").read_bytes())
    # Only the public inventory and compiled resources belong in the static view.
    # Current observations and local reports are looked up separately on every request.
    names = ["index.html", *inventory]
    assets = dist / "assets"
    if assets.is_dir() and assets.resolve() == assets:
        names.extend("assets/" + p.name for p in assets.iterdir()
                     if re.fullmatch(r"[a-zA-Z0-9_-]+\.(?:js|css|woff2)", p.name))
    files = {}
    for name in names:
        target = dist / name
        if (target.resolve() != target or not target.is_relative_to(dist)
                or target.suffix not in TYPES or not target.is_file()):
            continue
        data = target.read_bytes()
        files["/" + name] = (data, target.suffix)
    if "/index.html" not in files or "/monitor/demo.json" not in files:
        raise ValueError("Build the app with npm run build before starting the monitor.")
    html = files["/index.html"][0]
    if (dist / "index.html").read_bytes() != html:
        raise ValueError("Build changed while starting the monitor. Restart after the build completes.")
    files["/index.html"] = (html.replace(b"</head>", b'<meta name="local-monitor" content="enabled"/></head>'), ".html")
    return files


def server(port, store, status, *, dist=ROOT / "dist"):
    dist = dist.resolve()
    files = _static_files(dist)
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
            return files.get(path)

    return DashboardServer(("127.0.0.1", port), Dashboard)
