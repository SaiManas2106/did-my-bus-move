"""Run a new boarding study from the published grids and exact national slices."""
import argparse
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.integrity import SNAPSHOTS, verify
from validation.north.__main__ import departures, investigate, locked
from validation.ronneby.replay import run

HERE = Path(__file__).parent
FILES = SNAPSHOTS["fresh"]
BASELINE = "3a10ba4a907300fda7f86225efa08ade07091041"
KEY = "b2b95e7cd21b349beaa6c27e4ebd9f1fffcf120817e0f0629c2b83e15d05bae4"
GROUPS = {
    "freshChange": (["20260730", "20261119"], ["2026-07-31", "2026-11-20"], "festival", "fresh", "P"),
    "freshControl": (["20261119", "20261203"], ["2026-11-20", "2026-12-04"], "regular", "freshcontrol", "Q"),
}


def questions(key, edition):
    """Derive the original questions without reading the later service."""
    for line, grid in key["grids"].items():
        if edition not in grid:
            continue
        for direction in ("inbound", "outbound"):
            stops = grid["stops"] if direction == "inbound" else grid["stops"][::-1]
            old = grid[edition][direction]
            for i in range(2):
                for minute in departures(old, i):
                    item = {"route": line, "from": stops[i], "to": stops[i + 1], "before": minute}
                    yield item, direction, i


def predict(key, directory, policy="pre-north"):
    verify(HERE / "fixtures", FILES)
    batches, reports = [], {}
    for group, (stamps, days, edition, sample, _) in GROUPS.items():
        paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
        dates = tuple(date.fromisoformat(d) for d in days)
        queries = [query(c, days) for c, _, _ in questions(key, edition)]
        routes = {c["route"] for c in queries}
        report = compare_feeds(*paths, [dates], routes=routes, agency=AGENCY)
        if (report["hashes"] != [FILES[s] for s in stamps] or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]
                or any(d.weekday() != 4 for d in dates)):
            raise ValueError("Unexpected study inputs")
        report["source"] = "archive"
        target = directory / (sample + ".json")
        write_report(report, target)
        batches.append({"file": str(target), "policy": policy, "queries": queries})
        reports[group] = report
    return dict(zip(GROUPS, run(batches), strict=True)), reports


FIRST = "9ada01f45f0a823eac221358d266620666b63e4a5d3ef6997b637a4177cb93f1"


def labels(key, edition):
    for item, direction, i in questions(key, edition):
        grid = key["grids"][item["route"]]
        old, new = grid[edition][direction], grid["regular"][direction]
        minutes = departures(new, i)
        minute = item["before"]
        yield {**item, "threshold": minute, "retained": minute in minutes,
               "firstAfter": next((m for m in minutes if m >= minute), None),
               "pages": [old["page"], new["page"]]}


def review(case, report):
    """Show the source discrepancy after scoring. Never infer a boarding."""
    if case["reason"] == "unavailable":
        # Reuse the earlier study's direct, timed ±10-minute search.
        return investigate(case, report)
    if case["reason"] != "unknown_stop":
        return None
    printed, candidate, code = "Bygatan Tving", "Tving Bygatan", "740024914"
    if case["route"] != "173" or printed not in (case["from"], case["to"]):
        raise ValueError("Unexpected printed name in this sample")
    for side in ("before", "after"):
        observed = {(stop, call[0]) for row in report["rows"] if row["route"] == "173" and row[side]
                    for stop, call in zip(row[side]["stopIds"], row[side]["calls"], strict=True)}
        matches = {(s, n) for s, n in observed if s == code or n == candidate}
        if matches != {(code, candidate)} or ("740011676", "Tving") not in observed:
            raise ValueError("Check the two Tving stop identities in both archives")
    return {"printed": printed, "station": candidate, "code": code}


def evaluate(directory):
    key = locked(HERE / "printed.json", KEY)
    frozen = locked(HERE / "first.json", FIRST)
    answers, reports = predict(key, directory)
    if answers != frozen:
        raise ValueError("Prediction drift. Keep further checks separate from the first test.")
    study = {"format": "fresh/1", "baseline": BASELINE, "fixtures": FILES,
             "printedSha256": KEY, "firstSha256": FIRST}
    for group, (stamps, days, edition, sample, prefix) in GROUPS.items():
        pairs = zip(labels(key, edition), frozen[group], strict=True)
        cases = [score(c, response, reports[group], sample, f"{prefix}{i:02}")
                 for i, (c, response) in enumerate(pairs, 1)]
        for case in cases:
            if detail := review(case, reports[group]):
                case["review"] = detail
        study[group] = {
            "dates": days, "snapshots": stamps,
            "sources": {r: [docs[edition], docs["regular"]] for r, docs in key["sources"].items()
                        if edition in docs},
            "cases": cases, "scores": batch_scores(cases),
        }
    return study


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory() as work:
        result = evaluate(Path(work))
        if not args.check:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return
        if result != json.loads((HERE / "result.json").read_bytes()):
            raise ValueError("Frozen boarding study results changed")
        for group, (_, _, _, sample, _) in GROUPS.items():
            s = result[group]["scores"]["all"]
            print(group, s["hit"], "changes found,", s["correctQuiet"], "retained,",
                  s["held"] + s["missing"], "unresolved out of", s["labelled"])
            if args.reports:
                name = sample + ".json"
                write_report(json.loads((Path(work) / name).read_bytes()), args.reports / name)


if __name__ == "__main__":
    main()
