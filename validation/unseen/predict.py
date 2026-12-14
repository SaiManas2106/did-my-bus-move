"""Generate answers without passing later timetable labels to the checker."""
import hashlib
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.gtfs import read_feed
from engine.report import compare_feeds
from validation.extension.__main__ import query
from validation.forward.prediction import AGENCY, FILES, check_sources, flipped
from validation.independent.__main__ import options
from validation.integrity import SNAPSHOTS, verify
from validation.ronneby.replay import run

HERE = Path(__file__).parent
LOCKS = {
    "reference.json": "620a83d7eb184bfb3252c7bb624d43e20623cae6595854ffaaab6cd827be4359",
    "../../src/terminalDirection.ts": "c70cca6cca9f4982a8e6d9c3e21c35b4d6c737c5b05118a43c56145a025db2c4",
    "PLAN.md": "b77bc4ae809b8c7ed1ee8b3ba63a642ffc8a83241d2d9bf4b65db3c71e8607ae",
    "CONTROL.md": "3f2468c285f81c07bdcefbd590ed35b5480009539fb139ed6e3ca953c40b85e9",
    "PROTOCOL.md": "1e34ad54e8595dcd402d1e39c464813618ace43f433beee160fb44b505ad7992",
}
DATES = {"3": ["2026-12-19", "2026-12-26"], "6": ["2026-12-19", "2026-12-26"],
         "682": ["2026-12-19", "2027-01-02"], "630": ["2026-12-19", "2027-01-02"]}
REPORT = {"3": "forwardweekend", "6": "forwardholiday", "630": "unseen630"}
STAMPS = ["20261203", "20261210"]


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def sources():
    check_sources()
    for name, value in LOCKS.items():
        if sha(HERE / name) != value:
            raise ValueError(f"Unrecognised study file {name}")
    verify(HERE.parent / "archive/fixtures", {k: SNAPSHOTS["archive"][k] for k in STAMPS})


def grids(reference):
    for group, routes in reference["groups"].items():
        for route, grid in routes.items():
            if reference["dates"][group] != DATES[route]:
                raise ValueError("Unexpected service dates")
            yield route, grid


def questions(route, grid):
    for i, j in grid["pairs"]:
        for direction in ("forward", "reverse"):
            origin, destination = (i, j) if direction == "forward" else (j, i)
            names = grid["stops"]
            for minute, (page, column) in options(grid, "old", direction, (i, j), 0).items():
                item = {"route": route, "from": names[origin], "to": names[destination], "before": minute}
                yield item, direction, (i, j), page, column


def archive(route):
    dataset, files = ("forward", FILES) if route in ("3", "6") else ("archive", SNAPSHOTS["archive"])
    feeds = [HERE.parent / dataset / "fixtures" / f"blekinge-{s}.zip" for s in STAMPS]
    days = tuple(date.fromisoformat(d) for d in DATES[route])
    for feed in feeds:
        active = read_feed(feed, set(days), routes={route}, agency=AGENCY)
        if any(not active[day] for day in days):
            raise ValueError(f"Missing service on {route} in {feed.name}")
    result = compare_feeds(*feeds, [days], routes={route}, agency=AGENCY)
    if (result["hashes"] != [files[s] for s in STAMPS] or result["pairs"] != [DATES[route]]
            or result["quality"]["versions"] != ["2026-12-03", "2026-12-10"]):
        raise ValueError("Wrong service, dates or source files")
    result["source"] = "archive"
    return result


def predict(reference, *, reverse=False):
    sources()
    inputs = {route: [query(item, DATES[route]) for item, *_ in questions(route, grid)]
              for route, grid in grids(reference)}
    if set(inputs) != set(DATES) or inputs["682"]:
        raise ValueError("Invalid selection or 682 booking-only journeys included")
    reports = {route: archive(route) for route in REPORT}
    batches = []
    with TemporaryDirectory() as work:
        for route, report in reports.items():
            target = Path(work) / (route + ".json")
            write_report(flipped(report) if reverse else report, target)
            batches.append({"file": str(target), "policy": "current", "queries": inputs[route]})
        return dict(zip(reports, run(batches), strict=True)), reports


if __name__ == "__main__":
    answers, _ = predict(json.loads((HERE / "reference.json").read_bytes()))
    print(json.dumps(answers, ensure_ascii=False, indent=2))
