"""Run the production boarding check on a frozen winter comparison and a retest."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY, clock, outcome, predict, seconds
from validation.boarding.__main__ import batch_scores, new_labels, CONFIRM
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
KEY = "b9ef8cf1c03b2cf200f5dcf56cf1b11fe9d881c9c106b0c3e2686032fb4b8f81"
RESULT = HERE / "result.json"


def confirmed_key(path):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != KEY:
        raise ValueError("The Karlshamn evidence changed. See commit f6f9977.")
    return json.loads(raw)


def checked_report(suite, dates, routes):
    directory = HERE.parent / suite / "fixtures"
    hashes = SNAPSHOTS[suite]
    verify(directory, hashes)
    paths = [directory / f"blekinge-{s}.zip" for s in hashes]
    report = compare_feeds(*paths, [tuple(map(date.fromisoformat, dates))], routes=routes, agency=AGENCY)
    if report["hashes"] != list(hashes.values()) or report["pairs"] != [dates]:
        raise ValueError("Unexpected report inputs")
    report["source"] = "archive"
    return report


def query(c, dates):
    return {"agency": AGENCY, "route": c["route"], "from": c["from"], "to": c["to"],
            "at": seconds(c["before"]), "oldDate": dates[0], "newDate": dates[1]}


def score(label, result, report, sample, case_id):
    # The first-departure diagnostic uses the names of verified stop IDs.
    # It is calculated after the production decision and cannot affect it.
    start, end = label["from"], label["to"]
    if result["mapping"] and result["originId"] and result["destinationId"]:
        names = {stop: call[0] for r in report["rows"] if r["route"] == label["route"] and r["before"]
                 for stop, call in zip(r["before"]["stopIds"], r["before"]["calls"], strict=True)}
        start, end = names[result["originId"]], names[result["destinationId"]]
    first = predict(report["rows"], label["route"], start, end, label["before"], label["threshold"])["first"]
    item = {**label, **result, "sample": sample, "id": case_id, "first": first,
            "outcome": outcome(label["retained"], result["decision"])}
    for k in ("earlier", "later"):
        item[k] = clock(result[k])
    if result["split"]:
        item["split"] = {**result["split"], "at": clock(result["split"]["at"])}
    return item


def evaluate(directory):
    key = confirmed_key(HERE / "labels.json")
    groups = [
        ("karlshamn", "K", "extension", key, key["dates"], KEY),
        ("regional", "R", "boarding/confirmation", new_labels("confirm"), ["2026-07-31", "2026-08-14"], CONFIRM),
    ]
    data = {"format": "boarding-followup/1"}
    for sample, prefix, suite, labels, dates, digest in groups:
        report = checked_report(suite, dates, set(labels["sources"]))
        out = directory / (sample + ".json")
        write_report(report, out)
        payload = [{"file": str(out), "policy": "current",
                    "queries": [query(c, dates) for c in labels["cases"]]}]
        proc = subprocess.run(["node", "--experimental-strip-types", str(HERE.parent / "boarding/run.mjs")],
                              input=json.dumps(payload).encode(), stdout=subprocess.PIPE, check=True, timeout=120)
        answers, = json.loads(proc.stdout)
        cases = [score(c, answer, report, sample, f"{prefix}{i:02}")
                 for i, (c, answer) in enumerate(zip(labels["cases"], answers, strict=True), 1)]
        data[sample] = {"dates": dates, "snapshots": list(SNAPSHOTS[suite]), "fixtures": SNAPSHOTS[suite],
                        "keySha256": digest, "sources": labels["sources"], "cases": cases,
                        "scores": batch_scores(cases)}
    return data


def check(data):
    if json.dumps(data, sort_keys=True) != json.dumps(json.loads(RESULT.read_bytes()), sort_keys=True):
        raise ValueError("The extension results changed. Investigate individual cases before accepting new results.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        path = Path(temp)
        data = evaluate(path)
        for sample in ("karlshamn", "regional"):
            print(sample, "fresh sample" if sample == "karlshamn" else "retest")
            for route, s in data[sample]["scores"].items():
                print(f"  {route:>3} changes {s['hit']}/{s['changed']}  kept {s['correctQuiet']}/{s['retained']}"
                      f"  held {s['held']}  missing {s['missing']}  false alerts {s['falseWarning']}"
                      f"  wrong quiet {s['miss']}  decisions {s['decided']}/{s['labelled']}")
        if args.check:
            check(data)
        if args.reports:
            # The regional report is also built by the frozen evaluation.
            for sample in ("regional", "karlshamn"):
                name = sample + ".json"
                write_report(json.loads((path / name).read_bytes()), args.reports / name)
        if args.output:
            args.output.parent.mkdir(exist_ok=True, parents=True)
            args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
