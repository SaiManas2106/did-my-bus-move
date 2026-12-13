"""Predict from timetable inputs alone, then join the locked answers by case."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.integrity import SNAPSHOTS, verify
from validation.ronneby.replay import run

HERE = Path(__file__).parent
FILES = SNAPSHOTS["north"]
BASELINE = "a25ea7cca604ff9a805b2d1a78026328efdf7735"
KEY = "f006197baf9b7f509a290a05570e101871184e3e3f7e5cb6dab9ed4f07d23964"
GROUPS = {
    "northChange": (["20260730", "20261119"], ["2026-07-31", "2026-11-20"], 0, "north", "N"),
    "northControl": (["20261119", "20261203"], ["2026-11-20", "2026-12-04"], 1, "northcontrol", "Z"),
}


def locked(path, expected):
    content = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"{path.name} differs from the frozen study")
    return json.loads(content)


def departures(table, pair):
    minutes = set()
    for trip in table["trips"]:
        calls = trip.split()
        if len(calls) != 3:
            raise ValueError("Incomplete printed column")
        start, end = calls[pair:pair + 2]
        if "-" not in (start, end) and "05:00" <= start < "23:00":
            if end <= start or start in minutes:
                raise ValueError("Unexpected printed timing or duplicate")
            minutes.add(start)
    return sorted(minutes)


def labels(key, edition):
    rows = []
    for route, grid in key["grids"].items():
        for direction in ("inbound", "outbound"):
            if direction not in grid:
                continue
            stops = grid["stops"] if direction == "inbound" else grid["stops"][::-1]
            old, new = grid[direction][edition], grid[direction][1]
            for i in range(2):
                new_minutes = departures(new, i)
                for minute in departures(old, i):
                    rows.append({"route": route, "from": stops[i], "to": stops[i + 1],
                                 "before": minute, "threshold": minute, "retained": minute in new_minutes,
                                 "firstAfter": next((m for m in new_minutes if m >= minute), None),
                                 "pages": [old["page"], new["page"]]})
    return rows


def predict(key, directory, policy="pre-north"):
    verify(HERE / "fixtures", FILES)
    batches, reports = [], {}
    for group, (stamps, days, edition, sample, _) in GROUPS.items():
        paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
        dates = tuple(date.fromisoformat(d) for d in days)
        report = compare_feeds(*paths, [dates], routes={"120", "172"}, agency=AGENCY)
        if (report["hashes"] != [FILES[s] for s in stamps] or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]
                or any(d.weekday() != 4 for d in dates)):
            raise ValueError("Unexpected study inputs")
        report["source"] = "archive"
        target = directory / (sample + ".json")
        write_report(report, target)
        batches.append({"file": str(target), "policy": policy,
                        "queries": [query(c, days) for c in labels(key, edition)]})
        reports[group] = report
    return dict(zip(GROUPS, run(batches), strict=True)), reports


FIRST = "8f46810144e5625d8bece9ae7c90dc8e4616f34a10632b8a710e3347dc6ff0e0"


def investigate(case, report):
    """Describe unresolved inputs after scoring. Never change a prediction."""
    if case["reason"] == "unknown_stop":
        name, code = ("Holmsjö", "740000771") if case["route"] == "172" else ("Brömsebro", "740000597")
        observed = []
        for side in ("before", "after"):
            names = {call[0] for row in report["rows"] if row["route"] == case["route"] and row[side]
                     for stop, call in zip(row[side]["stopIds"], row[side]["calls"], strict=True)
                     if stop == code}
            (label,) = names
            observed.append(label)
        if observed[0] != observed[1] or name not in (case["from"], case["to"]):
            raise ValueError("Check the station evidence")
        return {"printed": name, "station": observed[0], "code": code}
    if case["reason"] != "unavailable":
        return None
    # Show nearby service in the original file only. A matching destination
    # does not prove which trip was advertised or when it actually ran.
    times = []
    for row in report["rows"]:
        side = row["before"]
        if row["route"] != case["route"] or not side:
            continue
        stops = side["stopIds"]
        a, b = case["originId"], case["destinationId"]
        if stops.count(a) != 1 or stops.count(b) != 1 or stops.index(a) >= stops.index(b):
            continue
        start, end = (side["calls"][stops.index(x)] for x in (a, b))
        if start[3] and end[4] and start[5] and end[5]:
            delta = start[2] - query(case, report["pairs"][0])["at"]
            if abs(delta) <= 600:
                times.append({"trip": side["id"], "at": f"{start[2]//3600:02}:{start[2]//60%60:02}"})
    return {"nearby": times}


def scored_groups(key, answers, reports):
    study = {}
    for group, (stamps, days, edition, sample, prefix) in GROUPS.items():
        cases = [score(c, response, reports[group], sample, f"{prefix}{i:02}")
                 for i, (c, response) in enumerate(zip(labels(key, edition), answers[group], strict=True), 1)]
        for case in cases:
            if detail := investigate(case, reports[group]):
                case["review"] = detail
        study[group] = {
            "dates": days, "snapshots": stamps,
            "sources": {r: [docs[edition], docs[1]] for r, docs in key["sources"].items()},
            "cases": cases, "scores": batch_scores(cases),
        }
    return study


def evaluate(directory):
    key, frozen = locked(HERE / "printed.json", KEY), locked(HERE / "first.json", FIRST)
    answers, reports = predict(key, directory)
    if answers != frozen:
        raise ValueError("Pre-north predictions differ from the published baseline. Keep changes separate.")
    return {"format": "north/1", "baseline": BASELINE, "fixtures": FILES,
            "printedSha256": KEY, "firstSha256": FIRST, **scored_groups(key, frozen, reports)}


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
            raise ValueError("Northern route results have changed")
        for group, (_, _, _, sample, _) in GROUPS.items():
            s = result[group]["scores"]["all"]
            print(group, s["hit"], "changes found,", s["correctQuiet"], "retained,",
                  s["held"] + s["missing"], "unresolved out of", s["labelled"])
            if args.reports:
                name = sample + ".json"
                write_report(json.loads((Path(work) / name).read_bytes()), args.reports / name)


if __name__ == "__main__":
    main()
