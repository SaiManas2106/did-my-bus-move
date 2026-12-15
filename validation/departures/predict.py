"""Freeze earlier minutes and reproduce two blind predictions in both row orders."""
from datetime import date
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from engine.gtfs import read_feed
from validation.integrity import SNAPSHOTS, verify
from validation.scale.predict import earlier, pair, sha, compact, AGENCY
from .rebuild import HERE, LINES

FILES = SNAPSHOTS["departures"]
PINS = {
    "PLAN.md": "440e8ad79d5f60ca82e7c54e00a321c745aec00b18e210deaef4a721523128f2",
    "TRIAL.md": "a0ba3fe086e2708983534bb59773a774cd2cda31895c087b7a281a19283ed7d2",
    "transfer.mjs": "ceb0d3ec13092210777dfbae3a1a0789eac33b8c4c92bfb59f542216f648eb80",
    "predict.mjs": "7ac7f27ee81db811c979f23b80794b0a143532eb3fb03c000f6daa5d23084bce",
    "reference.json": "754923942917e70a882aec157c590d8acedfff6ab7174560b806d0eda8a8a04b",
}
DATES = (["2026-12-17", "2026-12-31"], ["2026-12-18", "2027-01-01"], ["2026-12-16", "2027-01-13"])


def grids():
    verify(HERE / "fixtures", FILES)
    for name, pin in PINS.items():
        if sha(HERE / name) != pin:
            raise ValueError(f"Unknown input {name}")
    groups = json.loads((HERE / "reference.json").read_bytes())
    if tuple(g["route"] for g in groups) != LINES:
        raise ValueError("Selection changed")
    for pos, g in enumerate(groups):
        k = min(pos // 2, 2)
        step = 2 if pos < 4 else 1
        n = len(g["stops"])
        if (g["dates"] != DATES[k] or g["pairs"] != [[i, i+step] for i in range(n-step)]
                or len(set(g["stops"])) != n):
            raise ValueError("Unexpected dates, stops or pairs")
    return groups


def prior_pairs():
    seen = earlier()
    scale = json.loads((HERE.parent / "scale/result.json").read_bytes())
    for g in scale["groups"]:
        seen.update(pair({**c, "route": g["route"]}) for c in g["cases"])
    if len(seen) != 164:
        raise ValueError("Earlier studies changed")
    return seen


def minutes(g, period, start, end):
    """Actual column order matters on loops. Deduplicate across both grids."""
    n = len(g["stops"])
    found = {}
    for direction in ("forward", "reverse"):
        number = 0
        default = list(range(n))
        if direction == "reverse":
            default.reverse()
        for block in g[period][direction]:
            order = block.get("order", default)
            if sorted(order) != list(range(n)):
                raise ValueError("Invalid stop order")
            a, b = order.index(start), order.index(end)
            for column in block["columns"]:
                number += 1
                calls = column.split()
                times = [c for c in calls if c != "-"]
                if len(calls) != n or times != sorted(times) or any(
                        not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in times):
                    raise ValueError("Invalid journey column")
                if a < b and "05:00" <= calls[a] < "23:00" and calls[b] != "-":
                    if calls[a] >= calls[b]:
                        raise ValueError("Ambiguous call order")
                    found.setdefault(calls[a], (block["page"], direction, number))
    return dict(sorted(found.items()))


def select(groups):
    prior = prior_pairs()
    inputs, removed, empty = [], [], []
    seen = set()
    count = 0
    for g in groups:
        names = g["stops"]
        items = []
        for i, j in g["pairs"]:
            key = pair({"route": g["route"], "from": names[i], "to": names[j]})
            if len(key[1]) != 2 or key in seen:
                raise ValueError("Duplicate or self pair")
            seen.add(key)
            selected = []
            for a, b in ((i, j), (j, i)):
                for t, (page, direction, number) in minutes(g, "old", a, b).items():
                    selected.append({"from": names[a], "to": names[b], "time": t, "indices": [a, b],
                                     "page": page, "direction": direction, "column": number})
            if key in prior or not selected:
                (removed if key in prior else empty).append([g["route"], names[i], names[j], len(selected)])
                continue
            for item in selected:
                count += 1
                items.append({"id": f"D{count:04}", **item})
        inputs.append({"route": g["route"], "dates": g["dates"], "questions": items})
    return inputs, removed, empty


def archive(paths, route, dates):
    if route == "562":  # Absent from both authenticated operator slices.
        return None, "outsideAgency"
    days = tuple(date.fromisoformat(d) for d in dates)
    for path, day in zip(paths, days, strict=True):
        if not read_feed(path, {day}, routes={route}, agency=AGENCY)[day]:
            return None, "emptyDay"
    report = compare_feeds(*paths, [days], routes={route}, agency=AGENCY)
    if (report["hashes"] != list(FILES.values()) or report["pairs"] != [dates]
            or report["quality"]["versions"] != ["2026-12-12", "2026-12-14"]):
        raise ValueError("Wrong service, dates or national release")
    report["source"] = "archive"
    return report, None


def predict(inputs, *, review=False, runner=None, include_stops=False):
    paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in FILES]
    answers, batches, keys = {}, [], []
    with TemporaryDirectory() as work:
        for i, g in enumerate(inputs):
            if not g["questions"]:
                answers[i] = []
                continue
            report, issue = archive(paths, g["route"], g["dates"])
            if issue:
                details = ({"guarded": "held", "method": "original", "initialReason": issue} if review
                           else {"trial": "held", "why": issue, "translated": None})
                if runner:
                    details = {"previous": "held", "method": "unavailable"}
                    if include_stops:
                        details.update(originId=None, destinationId=None)
                answers[i] = [{"id": q["id"], "answer": "held", "reason": issue,
                               **details} for q in g["questions"]]
                continue
            path = Path(work) / f"{i}.json"
            write_report(report, path)
            keys.append(i)
            questions = [{k: q[k] for k in ("id", "from", "to", "time")} for q in g["questions"]]
            batches.append({"file": str(path), "route": g["route"], "dates": g["dates"], "questions": questions})
        script = runner or HERE / ("retest.mjs" if review else "predict.mjs")
        extra = ["--stops"] if include_stops else []
        proc = subprocess.run(["node", "--experimental-strip-types", str(script), *extra],
                              input=json.dumps(batches).encode(), stdout=subprocess.PIPE,
                              timeout=240, check=True)
        answers.update(zip(keys, json.loads(proc.stdout), strict=True))
    return [answers[i] for i in range(len(inputs))]


def record(name, value):
    with (HERE / name).open("x", encoding="utf-8", newline="\n") as out:
        out.write(compact(value) + "\n")


if __name__ == "__main__":
    inputs, _, _ = select(grids())
    record("predictions.json", predict(inputs))
    print("Saved unscored predictions for", sum(len(g["questions"]) for g in inputs), "questions.")
