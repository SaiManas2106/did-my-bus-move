"""Independently labelled lines 350 and 370. Preserve first predictions and replay the app."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from monitor.source import _validate
from validation.accuracy.scoring import AGENCY
from validation.archive.extract import extract, digest
from validation.archive.freeze import freeze
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.integrity import SNAPSHOTS, verify
from validation.ronneby.replay import run

HERE = Path(__file__).parent
FILES = SNAPSHOTS["west"]
ROUTES = {"350", "370"}
PREVIOUS = "41b823b6af9f22eb61bf926e4c1b6154f00eaa2b"
ORIGINALS = {
    "20260714": "64c3d441c268d64d68cf3a7c372d27cb50fb5e90ca6132c700698698c3d8f449",
    "20260715": "f5f581697a899642c159127ef93bfe5f2dd7ff8817183bd633381ef9b92a7707",
    "20260716": "aacd9ce78555e5da355223b094513cc2ae22921578220e8624efb10d8dffe4f6",
    "20261109": "056a126ebbb51a1423b3cd9c967483fd3c7a141ae8fa92cfc2ad1e1135f339bf",
    "20261117": "910fe7366a7d300b73606466c1c087d966b02840520fb30071844751e5ce58e0"
}
KEYS = {
    "change": "8bdb2960ed83c2ec9fd8d1594911fda042666a02cd274b5eb34433463b481e93",
    "control": "c9b1c5fe6c82a60dcd2cd5ddac22454a9c4f9a38cbbc749c82736dee2b8e2096",
    "sources": "fec15c3ba6036bf6bc09cda10719c6f423252ee96f5b8924638968b49d2c5089",
    "first": "af5459a85c75c12f64821f6b9e4166bf28e3fea74b36e2fdb8a7ce1e3562af98",
}
GROUPS = {
    "change": (["20260714", "20261109"], ["2026-07-17", "2026-11-13"], "west", "W", 17),
    "control": (["20261109", "20261117"], ["2026-11-13", "2026-11-20"], "westcontrol", "Y", 16),
}


def original_check(root):
    with TemporaryDirectory() as work:
        folder = Path(work)
        for day, expected in ORIGINALS.items():
            raw = root / f"sweden-{day}.zip"
            if digest(raw) != expected:
                raise ValueError(f"National file changed for {day}")
            _validate(raw, date.fromisoformat(day))
            extract(raw, folder)
            freeze(day, folder, folder / "slices", labels=ROUTES)
        verify(folder / "slices", FILES)


def locked(name, root=HERE):
    content = (root / f"{name}.json").read_bytes().replace(b"\r\n", b"\n")
    if sha256(content).hexdigest() != KEYS[name]:
        raise ValueError(f"The frozen {name} file has changed")
    return json.loads(content)


def report_for(group, root=HERE):
    stamps, days, *_ = GROUPS[group]
    paths = [root / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
    dates = tuple(date.fromisoformat(d) for d in days)
    report = compare_feeds(*paths, [dates], routes=ROUTES, agency=AGENCY)
    if (report["hashes"] != [FILES[s] for s in stamps] or report["pairs"] != [days]
            or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]
            or any(d.weekday() != 4 for d in dates)):
        raise ValueError("Unexpected comparison inputs")
    report["source"] = "archive"
    return report


def source_conflict():
    """Trace a single printed column across three editions, strictly after scoring."""
    day = date(2026, 7, 17)
    stop_ids = ["740000073", "740032600", "740011865", "740000079"]
    printed = ["06:42", "07:09", "07:22", "07:32"]
    trips = []
    for stamp in ("20260714", "20260715", "20260716"):
        path = HERE / "fixtures" / f"blekinge-{stamp}.zip"
        report = compare_feeds(path, path, [(day, day)], routes={"350"}, agency=AGENCY)
        if report["quality"]["versions"] != [date.fromisoformat(stamp).isoformat()] * 2:
            raise ValueError("Unexpected follow-up edition")
        # Inspect the complete morning for a direct, regularly boardable
        # segment. No attempt to identify a specific replacement vehicle.
        matches = []
        for row in report["rows"]:
            side = row["before"]
            if not side or not all(side["stopIds"].count(i) == 1 for i in stop_ids):
                continue
            indices = [side["stopIds"].index(i) for i in stop_ids]
            if indices != sorted(indices):
                continue
            calls = [side["calls"][i] for i in indices]
            if not all(c[5] and c[3] for c in calls[:-1]) or not calls[-1][4] or not calls[-1][5]:
                continue
            times = [c[2] for c in calls[:-1]] + [calls[-1][1]]
            if times[0] < 9 * 3600:
                matches.append((side["id"], times))
        (trip, seconds), = matches
        if any(s % 60 for s in seconds):
            raise ValueError("Sub-minute evidence")
        times = [f"{s//3600:02}:{s//60%60:02}" for s in seconds]
        trips.append({"edition": stamp, "trip": trip, "times": times})
    if len({(entry["trip"], tuple(entry["times"])) for entry in trips}) != 1:
        raise ValueError("The July editions disagree. Do not display a single archive time.")
    return {"date": day.isoformat(), "stops": stop_ids, "printed": printed, "records": trips,
            "affected": ["W02", "W14", "W25"]}


def evaluate(directory):
    verify(HERE / "fixtures", FILES)
    pdfs, frozen = locked("sources"), locked("first")
    study = {"format": "west/1", "baseline": PREVIOUS, "fixtures": FILES, "firstSha256": KEYS["first"]}
    for group, (stamps, days, sample, prefix, columns) in GROUPS.items():
        key = locked(group)
        report = report_for(group)
        target = directory / (sample + ".json")
        write_report(report, target)
        requests = [query(c, days) for c in key]
        # Never pass a PDF answer, trip ID, alternative time or threshold into the matcher.
        prior, observed = run([{"file": str(target), "policy": policy, "queries": requests}
                               for policy in ("pre-west", "current")])
        if prior != frozen[group]:
            raise ValueError(f"{group} no longer matches the raw predictions from {PREVIOUS}")
        first, current = [], []
        for i, (c, a, b) in enumerate(zip(key, frozen[group], observed, strict=True), 1):
            ident = f"{prefix}{i:02}"
            first.append(score(c, a, report, sample, ident))
            current.append(score(c, b, report, sample, ident))
        study["west" + group.title()] = {
            "dates": days, "snapshots": stamps, "keySha256": KEYS[group], "journeys": columns,
            "sources": {r: docs if group == "change" else [docs[1], docs[1]] for r, docs in pdfs.items()},
            "cases": first, "scores": batch_scores(first),
            "recheck": {"cases": current, "scores": batch_scores(current)},
        }
    study["conflict"] = source_conflict()
    return study


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--reports", type=Path)
    cli.add_argument("--originals", type=Path)
    args = cli.parse_args()
    if args.originals:
        original_check(args.originals)
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        result = evaluate(directory)
        if not args.check:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if result != json.loads((HERE / "result.json").read_bytes()):
            raise ValueError("The two-route study changed. Inspect the first test and retest independently.")
        if args.reports:
            for file in directory.glob("*.json"):
                write_report(json.loads(file.read_bytes()), args.reports / file.name)
        for name in ("westChange", "westControl"):
            item = result[name]
            for label, group in (("first", item), ("recheck", item["recheck"])):
                s = group["scores"]["all"]
                detection = f"{s['hit']}/{s['changed']} changes" if s["changed"] else "no changed minutes"
                print(f"{name} {label}: {detection}, {s['correctQuiet']}/{s['retained']} retained, "
                      f"{s['held']} held, {s['missing']} unavailable, {s['falseWarning']} false warnings, {s['miss']} missed")


if __name__ == "__main__":
    main()
