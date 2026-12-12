"""Replay actual releases at explicitly simulated observation times, offline."""
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from validation.integrity import ROOT, SNAPSHOTS, verify

from .run import check
from .store import Store, encode

# Full source digests from validation/archive/SOURCES.md. The comparison itself
# records SHA-256 for the corresponding distributed, filtered snapshots.
SOURCES = {
    "20261203": "522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7",
    "20261210": "ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d",
}


def archived(stamp):
    def fetch(directory, today, *, previous, routes):
        path = ROOT / "archive" / "fixtures" / f"blekinge-{stamp}.zip"
        version = date.fromisoformat(stamp).isoformat()
        return {"path": None if previous and previous["date"] == version else path,
                "date": version, "sha256": SOURCES[stamp]}
    return fetch


def build(directory: Path):
    verify(ROOT / "archive" / "fixtures", SNAPSHOTS["archive"])
    with TemporaryDirectory() as temp:
        store = Store(Path(temp))
        for day, snapshot, expected in [(3, "20261203", "baseline"), (10, "20261210", "updated"),
                                        (11, "20261210", "unchanged")]:
            event = check(store, fetch=archived(snapshot), advertised=lambda: None,
                          now=datetime.fromisoformat(f"2026-12-{day:02d}T09:00:00Z"),
                          start=date(2026, 12, 14))
            if event["status"] != expected:
                raise ValueError(f"Unexpected replay result on day {day}: {event['status']}")
        status = store.status(mode="demo")
        reports = directory / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        for event in status["events"]:
            if event["report"]:
                (reports / (event["id"] + ".json")).write_bytes(store.report(event["id"]))
        (directory / "demo.json").write_bytes(encode(status))
        print("Timetable monitor: verified baseline, cross-release comparison and repeat check")


if __name__ == "__main__":
    build(Path("public/monitor"))
