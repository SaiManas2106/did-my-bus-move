"""Run the locked boarding checker without passing in any later printed calls."""
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.gtfs import FeedError, read_feed
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.extension.__main__ import query
from validation.holdout26.__main__ import questions
from validation.integrity import verify
from validation.north.__main__ import locked
from validation.ronneby.replay import run

HERE = Path(__file__).parent
BASELINE = "ae9eb79cc79adfff3a0b8d54d2fd671eab9af40a"
PLAN = "302df2f0d3127199bbd4cd3f2af776d7183c185f120e3fd8481e4f10e95249ac"
AMENDMENT = "96cf9404b431b07bf6abfa0a7dbd73c0366dfb6146e00acf028be4f9c35829ab"
SATURDAYS = ["2026-12-19", "2026-12-26"]
MANIFEST = "c73faad4a4b86f476008d04e50c63159477f3dd35cb4b8ce5eb09d0531f676f6"
KEY = "8428783eb1ccf6d75ae09135f77a556889b0511e5e116663813583377198adcb"
FILES = {
    "20261203": "24dc4e5b0adbdc85fae5c258dd3ffb9c00eef4af3ab8c06d51158f5aa7f02b80",
    "20261210": "e7d0338da0e45364337fbc829cda5a0c097556d75b109a454669ec8edc12ab34",
}


def check_sources():
    manifest = locked(HERE / "checker.sha256.json", MANIFEST)
    for name, digest in manifest.items():
        data = (HERE.parents[1] / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} changed. Preserve the checker at {BASELINE} for this evaluation.")
    for name, digest in (("PLAN.md", PLAN), ("AMENDMENT.md", AMENDMENT)):
        if hashlib.sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise ValueError("The study plan changed")
    verify(HERE / "fixtures", FILES)


def dates(key, group):
    return key["dates"][group] if group == "control" else SATURDAYS


def preflight(key, paths):
    """Preserve both unsupported comparisons and require service in each edition."""
    required = {}
    unsupported = {}
    for group, grids in key["groups"].items():
        if group != "control":
            old = tuple(date.fromisoformat(d) for d in key["dates"][group])
            try:
                compare_feeds(*paths, [old], routes=set(grids), agency=AGENCY)
            except FeedError as exc:
                if str(exc) != "Compare the same weekday on equal or later service dates":
                    raise
                unsupported[group] = sum(1 for _ in questions(grids))
            else:
                raise ValueError("Revisit the original weekday refusal before running this test")
        for day in dates(key, group):
            required.setdefault(date.fromisoformat(day), set()).update(grids)
    if unsupported != {"weekend": 232, "holiday": 212}:
        raise ValueError("Unsupported date scope changed")
    for path in paths:
        services = read_feed(path, set(required), routes=set().union(*required.values()), agency=AGENCY)
        for day, routes in required.items():
            if routes - {trip.route for trip in services[day]}:
                raise ValueError(f"{path.name} lacks selected service for {day}")
    return unsupported


def inputs(key):
    """Only original printed calls, route IDs, travel dates and operator are used."""
    return {group: [query(item, dates(key, group)) for item, *_ in questions(grids)]
            for group, grids in key["groups"].items()}


def flipped(report):
    result = deepcopy(report)
    result["rows"].reverse()
    last = len(result["rows"]) - 1
    for case in result["quality"]["cases"]:
        case["rows"] = [last - i for i in case["rows"]]
    return result


def predict(key, *, reverse=False):
    check_sources()
    queries = inputs(key)
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in FILES]
    preflight(key, paths)
    reports, batches = {}, []
    with TemporaryDirectory() as work:
        for group, items in queries.items():
            days = dates(key, group)
            pair = tuple(date.fromisoformat(d) for d in days)
            report = compare_feeds(*paths, [pair], routes={q["route"] for q in items}, agency=AGENCY)
            if (report["hashes"] != list(FILES.values()) or report["pairs"] != [days]
                    or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in FILES]):
                raise ValueError("Archive scope changed")
            report["source"] = "archive"
            target = Path(work) / (group + ".json")
            write_report(flipped(report) if reverse else report, target)
            reports[group] = report
            batches.append({"file": str(target), "policy": "current", "queries": items})
        return dict(zip(queries, run(batches), strict=True)), reports


if __name__ == "__main__":
    answers, _ = predict(locked(HERE / "printed.json", KEY))
    print(json.dumps(answers, ensure_ascii=False, indent=2))
