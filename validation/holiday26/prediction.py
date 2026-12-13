"""Reproduce the new holiday departures using the unmodified production checker."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.extension.__main__ import query
from validation.holdout26.__main__ import questions
from validation.integrity import SNAPSHOTS, verify
from validation.north.__main__ import locked
from validation.ronneby.replay import run

HERE = Path(__file__).parent
FILES = SNAPSHOTS["holiday26"]
BASELINE = "15c9e1f52371b98f852b44b48d5bf6a22fc3ae5f"
KEY = "b19cfd4a2d2e4ad33add3a1ed4b5b318a940b04330a0ba9c8abeb4305ba1d8b2"
DAYS = {
    "ronneby": ["2026-12-12", "2026-12-26"],
    "karlshamn": ["2026-12-19", "2026-12-26"],
    "regional": ["2026-12-18", "2026-12-25"],
}
REGIONAL = "Skånetrafiken"


def batches(key, directory):
    verify(HERE / "fixtures", FILES)
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in FILES]
    inputs, reports = {}, {}
    for group, days in DAYS.items():
        grids = key["groups"][group]
        agency = REGIONAL if group == "regional" else AGENCY
        dates = tuple(date.fromisoformat(d) for d in days)
        report = compare_feeds(*paths, [dates], routes=set(grids), agency=agency)
        if (report["hashes"] != list(FILES.values()) or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in FILES]):
            raise ValueError("Archive scope changed")
        report["source"] = "archive"
        target = directory / ("holiday" + group + ".json")
        write_report(report, target)
        reports[group] = report
        items = [query(q, days) for q, *_ in questions(grids)]
        batch = {"file": str(target), "policy": "current", "queries": items}
        if group == "regional":
            inputs["otherAgency"] = batch
            batch = {**batch, "queries": [{**q, "agency": agency} for q in items]}
        inputs[group] = batch
    return inputs, reports


def predict(key, directory):
    inputs, reports = batches(key, directory)
    answers = dict(zip(inputs, run(list(inputs.values())), strict=True))
    return answers, reports


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        answers, _ = predict(locked(HERE / "printed.json", KEY), Path(work))
        print(json.dumps(answers, ensure_ascii=False, indent=2))
