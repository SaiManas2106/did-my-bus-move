"""Lock first answers to original minutes, without providing later PDF calls."""
from datetime import date
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.__main__ import write_report
from engine.gtfs import read_feed
from engine.report import compare_feeds
from validation.extension.__main__ import query
from validation.forward.__main__ import PRIOR, pair, pairs
from validation.forward.prediction import AGENCY, flipped
from validation.holiday26.assisted import rows
from validation.integrity import SNAPSHOTS, verify
from validation.ronneby.replay import run
from validation.unseen.predict import sha, sources
from .rebuild import LINES

HERE = Path(__file__).parent
FILES = SNAPSHOTS["scale"]
BASELINE = "617c53ecbffb8a3b68e56f09c4bfc5c0819e0c84"
LOCKS = {
    "PLAN.md": "f16f11e537884b917d041f9e91fa3824a30c6314422588b4039377fbadbbc26f",
    "URBAN.md": "054817a816ea4447cfbb224710af6f1ac69a24233ba0d06144a8346cbac6afbe",
    "REGIONAL.md": "0b4573a1830a05ca02d1c98961393d21baaefa3e56aa89b6bf148afa2ec47b7e",
    "urban.json": "98185e312a0d75418a43526067cb9f60b12b2323898dfd3ec3782246c599985a",
    "regional.json": "8722ce4d14a2694eef6dd3a7de645b351bae9b990ed24e6bf3831eaf7fbd5d02",
}


def grids():
    sources()
    verify(HERE / "fixtures", FILES)
    for name, digest in LOCKS.items():
        if sha(HERE / name) != digest:
            raise ValueError(f"Unknown input {name}")
    groups = []
    for section in ("urban", "regional"):
        for grid in json.loads((HERE / (section + ".json")).read_bytes()):
            groups.append({**grid, "section": section})
    if {g["route"] for g in groups} != LINES | {"240"} or len(groups) != 14:
        raise ValueError("Incomplete planned selection")
    return groups


def earlier():
    previous = set()
    for path in (*PRIOR, "forward/result", "unseen/result"):
        previous.update(pairs(json.loads((HERE.parent / (path + ".json")).read_bytes())))
    if len(previous) != 96:
        raise ValueError("Different previous studies")
    return previous


def minutes(g, period, start, end):
    """Use travel order on each side. Deduplicate identical boarding minutes."""
    forward = start < end
    direction = "forward" if forward else "reverse"
    n = len(g["stops"])
    a, b = (start, end) if forward else (n - 1 - start, n - 1 - end)
    found = {}
    number = 0
    for page in g[period][direction]:
        for col in page["columns"]:
            number += 1
            calls = col.split()
            timed = [t for t in calls if t != "-"]
            if (len(calls) != n or any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in timed)
                    or sorted(timed) != timed):
                raise ValueError("Incomplete or unordered printed journey")
            if "05:00" <= calls[a] < "23:00" and calls[b] != "-":
                if calls[a] >= calls[b]:
                    raise ValueError("Ambiguous call order")
                found.setdefault(calls[a], (page["page"], direction, number))
    return dict(sorted(found.items()))


def select(groups):
    previous, seen = earlier(), set()
    inputs, removed, empty = [], [], []
    for g in groups:
        names = g["stops"]
        items = []
        for i, j in g["pairs"]:
            if not 0 <= i < j < len(names):
                raise ValueError("Invalid pair indices")
            key = pair({"route": g["route"], "from": names[i], "to": names[j]})
            if len(key[1]) != 2 or key in seen:
                raise ValueError("Duplicate selected pair")
            seen.add(key)
            selected = []
            for a, b in ((i, j), (j, i)):
                for t, (page, direction, number) in minutes(g, "old", a, b).items():
                    selected.append({"route": g["route"], "from": names[a], "to": names[b], "before": t,
                                     "indices": [a, b], "page": page, "direction": direction, "column": number})
            if key in previous or not selected:
                (removed if key in previous else empty).append([g["route"], names[i], names[j], len(selected)])
            else:
                items.extend(selected)
        inputs.append(items)
    return inputs, removed, empty


def archive(g, paths):
    route = g["route"]
    days = tuple(date.fromisoformat(d) for d in g["dates"])
    for path in paths:
        with ZipFile(path) as z:
            numbers = {r["route_short_name"] for r in rows(z, "routes") if r["agency_id"] == "258"}
            if numbers != LINES:
                raise ValueError("Different agency or route coverage")
    if route not in numbers:
        return None, "outsideAgency"
    for path, day in zip(paths, days, strict=True):
        if not read_feed(path, {day}, routes={route}, agency=AGENCY)[day]:
            return None, "emptyDay"
    report = compare_feeds(*paths, [days], routes={route}, agency=AGENCY)
    if (report["hashes"] != list(FILES.values()) or report["pairs"] != [g["dates"]]
            or report["quality"]["versions"] != ["2026-12-06", "2026-12-09"]):
        raise ValueError("Wrong service, dates or national release")
    report["source"] = "archive"
    return report, None


def predict(groups, *, reverse=False, folder=None):
    inputs, _, _ = select(groups)
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in FILES]
    answers, batches, keys = {}, [], []
    with TemporaryDirectory() as work:
        for i, (g, items) in enumerate(zip(groups, inputs, strict=True)):
            key = str(i)
            report, issue = archive(g, paths)
            if issue:
                answers[key] = [{"decision": "missing", "reason": issue} for _ in items]
                continue
            target = Path(work) / (key + ".json")
            write_report(flipped(report) if reverse else report, target)
            if folder:
                folder.mkdir(parents=True, exist_ok=True)
                name = f"scale{i}.json"
                pins = json.loads((HERE.parent / "readiness/public.sha256.json").read_bytes())
                if reverse or pins["comparisons/" + name] != sha(target):
                    raise ValueError("Unrecognised comparison")
                write_report(report, folder / name)
            keys.append(key)
            batches.append({"file": str(target), "policy": "current",
                            "queries": [query(c, g["dates"]) for c in items]})
        answers.update(zip(keys, run(batches), strict=True))
    return [answers[str(i)] for i in range(len(groups))]


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


if __name__ == "__main__":
    data = predict(grids())
    with (HERE / "predictions.json").open("x", encoding="utf-8", newline="\n") as out:
        out.write("[\n" + ",\n".join("[\n" + ",\n".join(map(compact, group)) + "\n]" for group in data) + "\n]\n")
    print(f"Saved {sum(map(len, data))} unscored predictions.")
