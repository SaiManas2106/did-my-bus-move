"""Reproduce the two Ronneby samples using only the published local slices."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY, seconds
from validation.boarding.__main__ import batch_scores
from validation.extension.__main__ import query, score
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
KEY = "f7868bd4db1bdbaf0c404a293bdc17dac68f5b01e86a826e8b981048fe8b3722"
FIRST = "bd5b9ea8241a9abe7386e3b69992dc9bf2b796f918990fe7bb609a0f04554f3c"
ORIGINAL = "8811ebfa4ce6b03fbd82dbe588e34b55f6fcec5ff9e690f078d57dc696a6f390"
GROUPS = {
    "transition": ("20260709", "20261119", "ronneby"),
    "control": ("20261112", "20261119", "november"),
}


def read_key():
    raw = (HERE / "labels.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != KEY:
        raise ValueError("Check the original printed key in d3e00a1")
    return json.loads(raw)


def comparison(root, stamps, dates, routes=None):
    paths = [root / f"blekinge-{s}.zip" for s in stamps]
    report = compare_feeds(*paths, [tuple(map(date.fromisoformat, dates))],
                           routes=routes or {"150", "250"}, agency=AGENCY)
    if report["hashes"] != [SNAPSHOTS["ronneby"][s] for s in stamps]:
        raise ValueError("Unexpected Ronneby fixture contents")
    if report["pairs"] != [dates] or report["quality"]["versions"] != [
            date.fromisoformat(x).isoformat() for x in stamps]:
        raise ValueError("Unexpected Ronneby travel dates or feed editions")
    report["source"] = "archive"
    return report


def run(batches):
    output = subprocess.run(["node", "--experimental-strip-types", str(HERE.parent / "boarding/run.mjs")],
                            input=json.dumps(batches).encode(), stdout=subprocess.PIPE,
                            timeout=100, check=True)
    return json.loads(output.stdout)


def predict(key, root, directory, policy="current"):
    batches, reports = [], {}
    for group, (left, right, sample) in GROUPS.items():
        dates = key["dates"][group]
        if len(key[group]) != 33:
            raise ValueError("Incomplete group")
        report = comparison(root, (left, right), dates)
        reports[group] = report
        path = directory / (sample + ".json")
        write_report(report, path)
        batches.append({"file": str(path), "policy": policy, "queries": [query(c, dates) for c in key[group]]})
    return dict(zip(GROUPS, run(batches), strict=True)), reports


def check_first(answers):
    raw = (HERE / "first.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FIRST or json.dumps(answers, sort_keys=True) != json.dumps(
            json.loads(raw), sort_keys=True):
        raise ValueError("The original predictions differ from commit 8109655")


def calendar_check(key, root, temp):
    dates = key["dates"]["calendar"]
    stamps = ["20261119", "20261125"]
    report = comparison(root, stamps, dates)
    path = temp / "calendar.json"
    write_report(report, path)
    base, = [c for c in key["control"] if c["route"] == "250" and c["before"] == "07:24"]
    [[answer]] = run([{"file": str(path), "queries": [query(base, dates)], "policy": "pre-direction"}])
    return {"dates": dates, "snapshots": stamps, "route": base["route"], "from": base["from"],
            "to": base["to"], "before": base["before"], "scored": False, **answer}


def opposite_records(report, case):
    """Post-test diagnosis only. Never feed these rows back into the prediction."""
    origin, destination = case["originId"], case["destinationId"]
    result = {}
    for row in report["rows"]:
        t = row["before"]
        if not t or row["route"] != case["route"] or t["agency"] != AGENCY:
            continue
        ids = t["stopIds"]
        for i, stop in enumerate(ids[:-1]):
            call = t["calls"][i]
            if stop != origin or not call[3] or call[2] != seconds(case["before"]):
                continue
            if not call[5] or ids.count(origin) != 1 or ids.count(destination) != 1:
                raise ValueError("Ambiguous stop order on Saturday")
            j = ids.index(destination)
            direction = "towards" if j > i else "alreadyPassed"
            if direction in result or not t["calls"][j][4]:
                raise ValueError("Ambiguous Saturday direction or access")
            result[direction] = t["id"]
    if set(result) != {"towards", "alreadyPassed"} or result["towards"] != case["oldId"]:
        raise ValueError("Expected distinct inbound and outbound records")
    return result


def saturday(key, root, directory, *, retest=False):
    raw = (HERE / "saturday.json").read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != "c9c36e987d615a6f906b4da93c6342cbbb5275388cf8ab0ae2538e1d3975269c":
        raise ValueError("Check Saturday readings against commit 263a811")
    labels = json.loads(raw)
    dates, stamps = ["2026-07-11", "2026-11-14"], ["20260708", "20261111"]
    report = comparison(root, stamps, dates, {"150"})
    path = directory / "saturday.json"
    write_report(report, path)
    policy, prefix = ("current", "G") if retest else ("pre-direction", "F")
    [answers] = run([{"file": str(path), "queries": [query(c, dates) for c in labels], "policy": policy}])
    cases = [score(c, a, report, "saturday", f"{prefix}{i:02}")
             for i, (c, a) in enumerate(zip(labels, answers, strict=True), 1)]
    for case in cases:
        if not retest and case["reason"] == "partial":
            case["directions"] = opposite_records(report, case)
    return {"dates": dates, "snapshots": stamps, "keySha256": digest, "sources": {"150": key["sources"]["150"]},
            "cases": cases, "scores": batch_scores(cases)}


def direction_retest(directory, original):
    raw = (HERE / "result.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != ORIGINAL or original != json.loads(raw)["saturday"]:
        raise ValueError("Check original Saturday predictions against commit 28cd4f0")
    revised = saturday(read_key(), HERE / "fixtures", directory, retest=True)
    for first, case in zip(original["cases"], revised["cases"], strict=True):
        case["originalId"] = first["id"]
        case["originalOutcome"] = first["outcome"]
        if first.get("directions"):
            proof = case.get("opposite")
            if not proof or any(proof[k] != v for k, v in first["directions"].items()):
                raise ValueError("The retest did not verify both original records")
    return {"format": "ronneby-direction/1", "originalSha256": ORIGINAL,
            "fixtures": {s: SNAPSHOTS["ronneby"][s] for s in revised["snapshots"]},
            **revised}


def evaluate(directory):
    key = read_key()
    root = HERE / "fixtures"
    verify(root, SNAPSHOTS["ronneby"])
    first, _ = predict(key, root, directory, "pre-ronneby")
    check_first(first)
    retest, reports = predict(key, root, directory, "pre-direction")
    study = {"format": "ronneby/1", "keySha256": KEY, "firstSha256": FIRST,
             "fixtures": SNAPSHOTS["ronneby"]}
    for group, (left, right, sample) in GROUPS.items():
        sources = key["sources"]
        if group == "control":
            sources = {r: [pair[1], pair[1]] for r, pair in sources.items()}
        phase, letters = ("change", "AB") if group == "transition" else ("stable", "DE")
        for label, answers, letter in zip(("First", "Retest"), (first, retest), letters, strict=True):
            cases = [score(c, a, reports[group], sample, f"{letter}{i:02}")
                     for i, (c, a) in enumerate(zip(key[group], answers[group], strict=True), 1)]
            study[phase + label] = {"dates": key["dates"][group], "snapshots": [left, right],
                                    "sources": sources, "cases": cases, "scores": batch_scores(cases)}
    study["calendar"] = calendar_check(key, root, directory)
    study["saturday"] = saturday(key, root, directory)
    return study


def protect_evidence(output, reports, direction_output=None):
    frozen = ("first.json", "labels.json", "saturday.json", "result.json", "direction.json")
    protected = {(HERE / name).resolve() for name in frozen}
    targets = [path for path in (output, direction_output) if path]
    if reports:
        targets.extend(reports / (name + ".json") for name in ("ronneby", "november", "saturday"))
    if any(path.resolve() in protected for path in targets) or len({p.resolve() for p in targets}) != len(targets):
        raise ValueError("Choose a separate output so the evidence is preserved")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--direction-output", type=Path)
    args = parser.parse_args()
    try:
        protect_evidence(args.output, args.reports, args.direction_output)
    except ValueError as error:
        parser.error(str(error))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        study = evaluate(root)
        retest = direction_retest(root, study["saturday"])
        reference = HERE / "result.json"
        if args.check and json.dumps(study, sort_keys=True) != json.dumps(
                json.loads(reference.read_bytes()), sort_keys=True):
            raise ValueError("Inspect changes to the Ronneby study before using the results")
        if args.check and json.dumps(retest, sort_keys=True) != json.dumps(
                json.loads((HERE / "direction.json").read_bytes()), sort_keys=True):
            raise ValueError("Inspect changes to the separate Saturday direction retest")
        if args.direction_output:
            args.direction_output.write_text(json.dumps(retest, ensure_ascii=False, indent=2)+"\n",
                                             encoding="utf-8", newline="\n")
        if args.output:
            args.output.write_text(json.dumps(study, ensure_ascii=False, indent=2)+"\n",
                                   encoding="utf-8", newline="\n")
        if args.reports:
            for sample in [s for _, _, s in GROUPS.values()] + ["saturday"]:
                name = sample + ".json"
                write_report(json.loads((root / name).read_bytes()), args.reports / name)
        for phase in ("changeFirst", "changeRetest", "stableFirst", "stableRetest", "saturday"):
            s = study[phase]["scores"]["all"]
            print(f"{phase}: decisions {s['decided']}/{s['labelled']}, hits {s['hit']}, "
                  f"retained {s['correctQuiet']}, false alerts {s['falseWarning']}, wrong quiet {s['miss']}, "
                  f"held {s['held']}, unavailable {s['missing']}")
        print("School-day check (unscored):", study["calendar"]["reason"])
        s = retest["scores"]["all"]
        print(f"Saturday direction retest (same cases): {s['hit']}/{s['changed']} detected, {s['held']} held")


if __name__ == "__main__":
    main()
