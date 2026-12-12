"""Reproduce the two national comparisons, preserving every held decision."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from validation.accuracy.scoring import seconds
from validation.extension.__main__ import checked_report, confirmed_key, FOLLOWUP, query
from validation.integrity import SNAPSHOTS
from . import connections, other, regional, transfers
from .trace import inspect

HERE = Path(__file__).parent
OBSERVATIONS = HERE / "review.json"
PRINTED = "03ca9557bdbfb00253109fc8cf4d30806e771665dfcddc2f88f8d0611e415a08"


def selected():
    raw = (HERE / "printed.json").read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != PRINTED:
        raise ValueError("Printed readings have changed")
    labels = confirmed_key(FOLLOWUP.parent / "labels.json")
    cases = json.loads(FOLLOWUP.read_bytes())["cases"]
    printed = json.loads(raw)
    held = {}
    for i, (label, case) in enumerate(zip(labels["cases"], cases, strict=True), 1):
        if case["reason"] != "split":
            continue
        key = case["id"]
        if (key != f"S{i:02}" or case["decision"] != "held" or case["route"] not in ("1", "2")
                or any(case[k] != v for k, v in label.items())):
            raise ValueError("Unrecognised historical case")
        july, *december = printed[key]
        options = [row[0] for row in december]
        if (july[0] != case["before"] or july[3] != case["pages"][0] or options != sorted(set(options))
                or (july[0] in options) != case["retained"]
                or sum(s < july[0] for s in options) != 1 or sum(s > july[0] for s in options) != 1):
            raise ValueError(f"Check printed departure options for {key}")
        for *clocks, page in printed[key]:
            if len(clocks) != 3 or list(map(seconds, clocks)) != sorted(map(seconds, clocks)) or not 1 <= page <= 50:
                raise ValueError("Invalid printed journey")
        held[key] = case
    if held.keys() != printed.keys() or len(held) != 11:
        raise ValueError("The complete set of 11 split cases is required")
    return labels, held, printed


def replay(suite, labels, cases, printed, rules):
    dates = labels["dates"]
    report = checked_report(suite, dates, {"1", "2"})
    stamps = list(SNAPSHOTS[suite])
    if report["quality"]["versions"] != [rules[s]["feedVersion"] for s in stamps]:
        raise ValueError("Transfer facts belong to a different edition")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "report.json"
        write_report(report, path)
        payload = {"file": str(path), "queries": [query(c, dates) for c in cases.values()]}
        proc = subprocess.run(["node", "--experimental-strip-types", str(HERE / "run.mjs")],
                              input=json.dumps(payload).encode(), stdout=subprocess.PIPE, check=True, timeout=90)
    result = {}
    for (key, case), measured in zip(cases.items(), json.loads(proc.stdout), strict=True):
        if measured["decision"] != "held" or measured["reason"] != "split" or not measured["stopTime"]:
            raise ValueError(f"Unexpected boarding check for {key}")
        readings = inspect(report, case, printed[key], stamps, rules)
        first = readings[0]
        if (first["trips"] != [measured["split"]["incoming"], measured["split"]["outgoing"]]
                or first["middle"] != measured["split"]["stop"]
                or seconds(first["intermediate"]) != measured["split"]["at"]):
            raise ValueError("Source trace differs from the checker")
        result[key] = {"route": case["route"], "from": case["from"], "to": case["to"],
                       "decision": measured["decision"], "stopTime": measured["stopTime"], "entries": readings}
    return result


def compare_regional(review, region):
    if review.keys() != region["cases"].keys():
        raise ValueError("Mismatched regional set")
    for key, case in review.items():
        for entry, item in zip(case["entries"], region["cases"][key], strict=True):
            if entry["side"] == "before":
                if item is not None:
                    raise ValueError("July regional data requires separate verification")
                continue
            if (not item or item["trips"] != entry["trips"] or item["departure"] != entry["departure"]
                    or item["arrival"] != entry["arrival"] or item["boundary"] != entry["intermediate"]
                    or bool(item["platform"]) != (len(entry["trips"]) == 2)):
                raise ValueError(f"Inspect regional differences before using {key}")
            entry["platform"] = item["platform"]
            entry["departureExact"] = item["departureExact"]


def evaluate():
    labels, held, printed = selected()
    rules = transfers.frozen()
    main = replay("extension", labels, held, printed, rules)
    repeat = replay("continuity", labels, held, printed, rules)
    if main != repeat:
        raise ValueError("These findings no longer repeat on adjacent editions")
    region = regional.frozen()
    compare_regional(main, region)
    return {"format": "split-journey-review/1", "dates": labels["dates"],
            "editions": {s: SNAPSHOTS[s] for s in ("extension", "continuity")},
            "national": rules, "regional": region["source"],
            "sources": {r: labels["sources"][r] for r in ("1", "2")}, "cases": main}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = evaluate()
    other.check(confirmed_key(FOLLOWUP.parent / "labels.json"))
    print("Verified six coincident records on different lines and one restricted festival pickup.")
    if args.check:
        ordinary = connections.check(data)["cases"]
        print(f"Verified {sum(map(len, ordinary.values()))} later transfer options over {len(ordinary)} cases.")
    if args.check and json.dumps(data, sort_keys=True) != json.dumps(json.loads(OBSERVATIONS.read_bytes()), sort_keys=True):
        raise ValueError("Split journey evidence changed. Keep the original and inspect the differences.")
    if args.output:
        if args.output.resolve() == OBSERVATIONS.resolve() and OBSERVATIONS.exists():
            parser.error("Choose a separate output path for the new review")
        args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    cases = list(data["cases"].values())
    rows = [e for c in cases for e in c["entries"]]
    missing = sum(c["stopTime"]["status"] == "absent" for c in cases)
    different = sum(e["printedArrival"] != e["arrival"] or e["printedMiddle"] != e["intermediate"] for e in rows)
    print(f"Two national comparisons agree on {len(cases)} held rides. {missing} old minutes absent at the stop.")
    print(f"{len(rows)} printed journeys checked, {different} with clock differences.")


if __name__ == "__main__":
    main()
