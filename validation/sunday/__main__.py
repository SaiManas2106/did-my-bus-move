"""Compare old and revised boarding decisions on two Sunday samples."""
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
from validation.ronneby.replay import read_key, run

HERE = Path(__file__).parent
FILES = SNAPSHOTS["sunday"]
ORIGINALS = {
    "20260710": "f6655774862af9ddc91db05905a5084e13d9509938b780361e09366474bffade",
    "20261110": "85622d1e58f81b366e6c4efb3924b84dec1b2d9d4fd681022d63e16ed580c7b1",
    "20261118": "414255eac2bf8760272276ff07268a132938e4dd4e488625317da8f4a411979a",
}
KEYS = {
    "change": "a115be2624cbcc4d51c00658bdab283e3694023123a27f8dd071343fb5d613ea",
    "control": "6d69ed5330f1576ac42165c8e5ffd4f8ed1a76c61dd230347dd2ea5b6df5628c",
}
PAIRS = {
    "change": (["20260710", "20261110"], ["2026-07-12", "2026-11-15"], "sunday", "U"),
    "control": (["20261110", "20261118"], ["2026-11-15", "2026-11-22"], "sundays", "J"),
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
            freeze(day, folder, folder / "slices", labels={"150"})
        verify(folder / "slices", FILES)


def boarding(c):
    return c["route"], c["from"], c["to"], c["before"]


def labels(group):
    content = (HERE / f"{group}.json").read_bytes().replace(b"\r\n", b"\n")
    if sha256(content).hexdigest() != KEYS[group]:
        raise ValueError("Check Sunday readings against commit 713c60f")
    cases = json.loads(content)
    if len(set(map(boarding, cases))) != len(cases):
        raise ValueError("Repeated boarding")
    return cases


def evaluate(directory):
    verify(HERE / "fixtures", FILES)
    pdfs = read_key()["sources"]["150"]
    previous = json.loads((HERE.parent / "ronneby/saturday.json").read_bytes())
    saturday = set(map(boarding, previous))
    study = {"format": "sunday/1", "fixtures": FILES}
    for group, (stamps, days, sample, prefix) in PAIRS.items():
        key = labels(group)
        paths = [HERE / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
        dates = tuple(date.fromisoformat(d) for d in days)
        report = compare_feeds(*paths, [dates], routes={"150"}, agency=AGENCY)
        if (report["hashes"] != [FILES[s] for s in stamps] or report["pairs"] != [days]
                or report["quality"]["versions"] != [date.fromisoformat(s).isoformat() for s in stamps]
                or any(d.weekday() != 6 for d in dates)):
            raise ValueError("Sunday edition mismatch")
        report["source"] = "archive"
        target = directory / (sample + ".json")
        write_report(report, target)
        requests = [query(c, days) for c in key]
        first, current = run([{"file": str(target), "policy": policy, "queries": requests}
                              for policy in ("pre-direction", "current")])
        original, revised = [], []
        for i, (c, a, b) in enumerate(zip(key, first, current, strict=True), 1):
            ident = f"{prefix}{i:02}"
            old = score(c, a, report, sample, ident)
            new = score(c, b, report, sample, ident)
            original.append(old)
            revised.append({**new, "originalOutcome": old["outcome"], "originalReason": old["reason"],
                            "sameSaturdayRequest": boarding(c) in saturday})
        study["sunday" + group.title()] = {
            "dates": days, "snapshots": stamps, "keySha256": KEYS[group],
            "sources": {"150": pdfs if group == "change" else [pdfs[1], pdfs[1]]},
            "cases": revised, "scores": batch_scores(revised), "originalScores": batch_scores(original),
            "overlap": sum(c["sameSaturdayRequest"] for c in revised),
            "journeys": len({c["oldId"] for c in revised if c["oldId"]}),
        }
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
        reference = HERE / "result.json"
        if args.check:
            if json.dumps(result, sort_keys=True) != json.dumps(json.loads(reference.read_bytes()), sort_keys=True):
                raise ValueError("Sunday results changed. Preserve the published study before any retest.")
            if args.reports:
                for file in directory.glob("*.json"):
                    write_report(json.loads(file.read_bytes()), args.reports / file.name)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        for name in ("sundayChange", "sundayControl"):
            item = result[name]
            s = item["scores"]["all"]
            print(f"{name}: {s['hit']} changes, {s['correctQuiet']} unchanged, {s['held']} held, "
                  f"{s['missing']} unavailable, {s['falseWarning']} false warnings, {s['miss']} missed")


if __name__ == "__main__":
    main()
