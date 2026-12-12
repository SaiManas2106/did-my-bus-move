"""Reproduce the original and additional cases with the production boarding check."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.__main__ import BASELINE, KEY_SHA256, inputs, read_key
from validation.accuracy.scoring import AGENCY, clock, outcome, predict, seconds, summarize
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
OBSERVED = HERE / "result.json"
HOLDOUT = "927f4cf4cc35f06d87a10bdd451d9ec49bc7ae0ae8e8bdfc1118ec289c4aae00"
CONFIRM = "c94b8ae2de0a17cd553b4f40af7541059f376448b2cfd1d06973b089d82e3e95"
PHASES = ("transition", "control", "holdout", "verification")
# Public label sets, never filters on a time, stop, outcome or matched record.
BATCHES = [
    ("summer", "transition", "first_departures", {"1", "5", "6"}),
    ("city", "transition", "accuracy", {"2", "3", "4"}),
    ("stable", "control", "accuracy", {"2", "3", "4"}),
    ("extra", "holdout", "boarding", {"7", "8", "123"}),
    ("regional", "verification", "boarding/confirmation", {"122", "154"}),
]


def new_labels(name="holdout"):
    expected, commit = {"holdout": (HOLDOUT, "dfb516d"), "confirm": (CONFIRM, "945fedd")}[name]
    content = (HERE / (name + ".json")).read_bytes().replace(b"\r\n", b"\n")
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"The frozen {name} key changed. See commit {commit}.")
    return json.loads(content)


def batch_scores(cases):
    def counts(group):
        score = summarize(group)
        # A missing later printed clock has no time to compare. Keep the case
        # in every applicable boarding decision denominator.
        score["firstTotal"] -= sum(c["retained"] is not None and c["firstAfter"] is None for c in group)
        return score

    groups = sorted({c["route"] for c in cases})
    return {"all": counts(cases),
            **{r: counts([c for c in cases if c["route"] == r]) for r in groups}}


def evaluate(directory):
    key = read_key()
    new = {"holdout": new_labels(), "verification": new_labels("confirm")}
    prior = json.loads(BASELINE.read_text(encoding="utf-8"))
    fixtures = {suite: SNAPSHOTS[suite] for _, _, suite, _ in BATCHES}
    for suite, hashes in fixtures.items():
        verify(HERE.parent / suite / "fixtures", hashes)
    phases = {}
    labels = {}
    for phase in PHASES:
        i = int(phase == "control")
        labels[phase] = new[phase]["cases"] if phase in new else list(inputs(key, phase))
        phases[phase] = {
            "dates": key["dates"][i:i+2],
            "snapshots": ["20260730", "20260813"] if phase in new else key["snapshots"][i:i+2],
            "cases": [],
        }
    batches, originals, rows = [], [], {}
    for sample, phase, suite, routes in BATCHES:
        meta = phases[phase]
        paths = [HERE.parent / suite / "fixtures" / f"blekinge-{s}.zip" for s in meta["snapshots"]]
        report = compare_feeds(*paths, [tuple(map(date.fromisoformat, meta["dates"]))], routes=routes, agency=AGENCY)
        if report["pairs"] != [meta["dates"]] or report["hashes"] != [fixtures[suite][s] for s in meta["snapshots"]]:
            raise ValueError("The comparison does not match the designated sources")
        report["source"] = "archive"
        rows[sample] = report["rows"]
        dest = directory / (sample + ".json")
        write_report(report, dest)
        queries, old = [], []
        for n, case in enumerate(labels[phase], 1):
            if case["route"] not in routes:
                continue
            queries.append({"agency": AGENCY, "oldDate": meta["dates"][0], "newDate": meta["dates"][1],
                            "route": case["route"], "from": case["from"], "to": case["to"],
                            "at": seconds(case["before"])})
            # Independent reference method. The sampled threshold only participates
            # in the old diagnostic for the first scheduled time on each date.
            reference = predict(report["rows"], case["route"], case["from"], case["to"],
                                case["before"], case["threshold"])
            entry = {"id": f"{phase[0].upper()}{n:02}", **case, **reference,
                     "outcome": outcome(case["retained"], reference["decision"])}
            if phase in prior and prior[phase]["cases"][n-1] != entry:
                raise ValueError("Prior comparison results drifted")
            old.append(entry)
        batches.append({"file": str(dest), "queries": queries})
        originals.append(old)
    output = subprocess.run(["node", "--experimental-strip-types", str(HERE / "run.mjs")],
                            input=json.dumps(batches).encode(), stdout=subprocess.PIPE, check=True)
    old_cases = {phase: [] for phase in phases}
    for (sample, phase, _, _), cases, answers in zip(BATCHES, originals, json.loads(output.stdout), strict=True):
        for case, answer in zip(cases, answers, strict=True):
            old_cases[phase].append(case)
            for k in ("earlier", "later"):
                answer[k] = clock(answer[k])
            if answer["split"]:
                answer["split"]["at"] = clock(answer["split"]["at"])
            current = {**case, **answer, "sample": sample, "original": case["outcome"],
                       "outcome": outcome(case["retained"], answer["decision"])}
            if answer["mapping"]:
                # Preserve the literal-name diagnostic alongside the qualified one.
                terms = [answer["mapping"] if stop in ("Dalby", "Kvarnen") else stop
                         for stop in (case["from"], case["to"])]
                current["literalFirst"] = current["first"]
                current["first"] = predict(rows[sample], case["route"], *terms,
                                           case["before"], case["threshold"])["first"]
            # Keep trip pairing (if available) distinct from stop-level availability.
            for field in ("paired", "kind", "engineReason"):
                current.pop(field)
            phases[phase]["cases"].append(current)
    for name, group in phases.items():
        group["cases"].sort(key=lambda case: case["id"])
        if len(group["cases"]) != len(labels[name]):
            raise ValueError("Incomplete evaluation")
        group["scores"] = batch_scores(group["cases"])
        group["originalScores"] = batch_scores(old_cases[name])
    return {"format": "boarding-evaluation/1", "keySha256": KEY_SHA256, "holdoutSha256": HOLDOUT,
            "confirmSha256": CONFIRM, "sources": {**key["sources"], **new["holdout"]["sources"],
                                                   **new["verification"]["sources"]},
            "fixtures": fixtures, **phases}


def verify_result(data):
    baseline = json.loads(OBSERVED.read_text(encoding="utf-8"))
    if json.dumps(data, sort_keys=True) != json.dumps(baseline, sort_keys=True):
        raise ValueError("Boarding results changed. Investigate individual differences before accepting a new run.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reports", type=Path, help="Keep the complete comparison reports for the app")
    parser.add_argument("--output", type=Path, help="Write an audit copy of the results")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as temp:
            data = evaluate(Path(temp))
            for phase in PHASES:
                group = data[phase]
                print(phase)
                for line, s in group["scores"].items():
                    old = group["originalScores"][line]
                    detected = f"{old['hit']} -> {s['hit']} of {s['changed']}" if s["changed"] else "no changed labels"
                    print(f"  {line:>3}  hits {detected}  decisions {s['decided']}/{s['labelled']}  "
                          f"false warnings {s['falseWarning']}  wrong quiet {s['miss']}  "
                          f"held {s['held']}  missing {s['missing']}  disputed {s['disputed']}")
            if args.check:
                verify_result(data)
                print("All boarding decisions and diagnostics agree with the recorded results.")
            if args.reports:
                for sample, *_ in BATCHES:
                    path = Path(temp, sample + ".json")
                    write_report(json.loads(path.read_text(encoding="utf-8")), args.reports / path.name)
            if args.output:
                args.output.parent.mkdir(exist_ok=True, parents=True)
                args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8", newline="\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
