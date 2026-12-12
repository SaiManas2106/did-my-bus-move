"""Run the frozen historical evaluation offline. No current service data is used."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from engine.report import compare_feeds
from validation.integrity import SNAPSHOTS, verify
from .scoring import AGENCY, outcome, predict, summarize

HERE = Path(__file__).parent
KEY_SHA256 = "4dfb9bfd462535c3018801615f4d5bfd400da0a3018811ebad0ddd177f84ad90"
BASELINE = HERE / "observed.json"


def read_key(path=HERE / "key.json"):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != KEY_SHA256:
        raise ValueError("Frozen operator evidence has changed. Check the original key at 606437e.")
    return json.loads(data)


def inputs(key, phase):
    for case in key["cases"]:
        if phase == "transition":
            yield case
        elif case["route"] in key["controlRoutes"] and case["retained"] is not None:
            # The same weekday listing applies to both regular Fridays.
            yield {**{k: case[k] for k in ("route", "from", "to", "threshold", "firstAfter")},
                   "before": case["firstAfter"], "retained": True, "pages": [case["pages"][1]] * 2}


def compare(key, index, suite, routes):
    stamps = key["snapshots"][index:index + 2]
    dates = key["dates"][index:index + 2]
    files = [HERE.parent / suite / "fixtures" / f"blekinge-{s}.zip" for s in stamps]
    report = compare_feeds(*files, [tuple(map(date.fromisoformat, dates))], routes=routes, agency=AGENCY)
    if (report["hashes"] != [SNAPSHOTS[suite][s] for s in stamps]
            or report["pairs"] != [dates]
            or any([row["oldDate"], row["newDate"]] != dates for row in report["rows"])):
        raise ValueError("Comparison dates or input files differ from plan")
    return report["rows"]


def evaluate():
    key = read_key()
    for suite in ("first_departures", "accuracy"):
        verify(HERE.parent / suite / "fixtures", SNAPSHOTS[suite])
    result = {"format": "historical-accuracy/1", "keySha256": KEY_SHA256, "sources": key["sources"],
              "fixtures": {s: SNAPSHOTS[s] for s in ("first_departures", "accuracy")}}
    controls = set(key["controlRoutes"])
    for index, phase in enumerate(("transition", "control")):
        rows = compare(key, index, "accuracy", controls)
        if not index:
            rows += compare(key, index, "first_departures", set(key["sources"]) - controls)
        cases = []
        for number, item in enumerate(inputs(key, phase), 1):
            prediction = predict(rows, item["route"], item["from"], item["to"], item["before"], item["threshold"])
            cases.append({"id": f"{phase[0].upper()}{number:02}", **item, **prediction,
                          "outcome": outcome(item["retained"], prediction["decision"])})
        routes = sorted({c["route"] for c in cases})
        result[phase] = {
            "dates": key["dates"][index:index + 2], "snapshots": key["snapshots"][index:index + 2],
            "scores": {"all": summarize(cases),
                       **{r: summarize([c for c in cases if c["route"] == r]) for r in routes}},
            "cases": cases,
        }
    return result


def check(result, path=BASELINE):
    # Compare canonical structures including types (Python treats False and 0 as equal).
    previous = json.loads(path.read_text(encoding="utf-8"))
    if json.dumps(result, sort_keys=True) != json.dumps(previous, sort_keys=True):
        raise ValueError("Historical replay changed. Inspect case differences before revising the baseline.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Require agreement with every recorded result")
    parser.add_argument("--output", type=Path, help="Write an audit copy of all results")
    args = parser.parse_args()
    try:
        result = evaluate()
        for phase in ("transition", "control"):
            print(f"{phase}:")
            for route, c in result[phase]["scores"].items():
                detection = (f"found {c['hit']}/{c['changed']} changed" if c["changed"]
                             else "no changed labels")
                print(f"  {route:>3}  decisions {c['decided']}/{c['labelled']}  "
                      f"{detection}  false warnings {c['falseWarning']}  "
                      f"misses {c['miss']}  held {c['held']}  unavailable {c['missing']}  "
                      f"disputed {c['disputed']}  first options {c['firstMatches']}/{c['firstTotal']}")
        if args.check:
            check(result)
            print("Matched the frozen historical baseline.")
        if args.output:
            args.output.parent.mkdir(exist_ok=True, parents=True)
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8", newline="\n")
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
