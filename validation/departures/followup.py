"""Audit only the still-open questions, without changing either previous score."""
import argparse
from collections import Counter
import json

from validation.independent.__main__ import require_identical
from .predict import HERE, sha, record
from .retest import RESULT

RETEST = "1736bfc325e342e776540706ac27625e0fbb8385292254e9e127241d12a8a373"
DISPUTED = {"D1629", "D1721", "D1829", "D1921"}
LINES = {"early": {"2", "4"}, "evening": {"5"}, "external": {"562"}}


def locked():
    for name, digest in [("result", RESULT), ("retest", RETEST)]:
        path = HERE / f"{name}.json"
        if sha(path) != digest:
            raise ValueError(f"{name} changed")
        data = json.loads(path.read_bytes())
        if data["passengerAlerts"] is not False:
            raise ValueError("Offline review only")
        yield data


def join(first, retest, batches):
    questions = {c["id"]: (g["route"], c["retained"], c["time"]) for g in first["groups"] for c in g["cases"]}
    if list(questions) != [c["id"] for c in retest["cases"]] or len(questions) != 2011:
        raise ValueError("Mismatched question inventories")
    held = {c["id"] for c in retest["cases"] if c["answer"] == "held"}
    disputed = {c["id"] for c in retest["cases"] if c["method"] == "dispute"}
    if len(held) != 156 or disputed != DISPUTED or not disputed <= held:
        raise ValueError("Changed original holds")
    if batches.keys() != LINES.keys():
        raise ValueError("Unexpected review group")
    cases, local, other = [], Counter(), Counter()
    seen = set()
    for group, records in batches.items():
        for row in records:
            key, answer, reason = row["id"], row["answer"], row["reason"]
            if key not in held or key in seen:
                raise ValueError(f"Unexpected review of {key}")
            seen.add(key)
            route, retained, minute = questions[key]
            if route not in LINES[group]:
                raise ValueError(f"Wrong scope for {key}")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError(f"Missing evidence for {key}")
            if key in disputed and answer != "held":
                raise ValueError(f"Overrode conflict for {key}")
            if answer != "held" and (answer not in {"same", "changed"} or retained is not (answer == "same")):
                raise ValueError(f"Unsupported outcome for {key}")
            external = group == "external"
            archive_time = row.get("archiveTime")
            if external and (answer == "changed" or not archive_time or
                             (minute == archive_time) != (answer == "same")):
                raise ValueError(f"Unverified external minute for {key}")
            (other if external else local)[answer] += 1
            cases.append(dict(id=key, answer=answer, reason=reason, external=external, archiveTime=archive_time))
    if seen != held:
        raise ValueError("Missing review")
    added = local["changed"] + local["same"]
    combined = retest["review"]["answered"] + added
    return {"format": "departures-followup/1", "passengerAlerts": False, "retest": RETEST,
            "reviewed": len(seen), "local": dict(local), "external": dict(other),
            "added": added, "supported": combined, "questions": len(questions),
            "coverage": round(100 * combined / len(questions), 2),
            "outsideSupported": other["changed"] + other["same"],
            "unresolved": local["held"] + other["held"],
            "cases": sorted(cases, key=lambda row: row["id"])}


def examine():
    from . import early, evening, external
    first, retest = locked()
    return join(first, retest, {k: m.review() for k, m in
                                [("early", early), ("evening", evening), ("external", external)]})


def withheld(result):
    """Generate a negative-only list of source conflicts for imported comparisons."""
    from . import early, external
    from .predict import AGENCY
    first, _ = locked()
    queries = {c["id"]: (g, c) for g in first["groups"] for c in g["cases"]}
    original, _ = early.schedules("2")
    output = []
    for row in result["cases"]:
        key = row["id"]
        if row["answer"] != "held" or key in DISPUTED:
            continue  # The evening trip already has a full path safeguard.
        g, c = queries[key]
        route = g["route"]
        stops = external.STOPS if row["external"] else early.STATIONS

        def endpoint(label):
            sid, name = stops[label][:2]
            return {"id": sid, "names": list(dict.fromkeys([label, name]))}

        origin, dest = endpoint(c["from"]), endpoint(c["to"])
        targets = [dest]
        times = [c["time"]]
        if route == "2":
            h, m = map(int, c["time"].split(":"))
            at = h * 60 + m - 1
            if not early.direct(original, origin["id"], dest["id"], at * 60):
                raise ValueError(f"Unverified earlier minute for {key}")
            times.append(f"{at//60:02}:{at%60:02}")
        elif route == "562":
            times.append(row["archiveTime"])
            labels = list(stops)
            targets = [endpoint(label) for label in labels[labels.index(c["to"]):]]
        elif route != "4":
            raise ValueError("Unexpected line in additional disputes")
        output.append({"id": key, "agency": external.AGENCY if row["external"] else AGENCY,
                       "route": route, "from": origin, "to": targets, "times": times,
                       "dates": g["dates"] if row["external"] else g["dates"][:1]})
    if len(output) != 12:
        raise ValueError("Review the disputed journeys before changing advice")
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = examine()
    if args.check:
        require_identical(result, json.loads((HERE / "followup.json").read_bytes()),
                          "Review of remaining questions changed")
        require_identical(withheld(result), json.loads((HERE / "withheld.json").read_bytes()),
                          "Disputed times changed")
    else:
        record("followup.json", result)
        record("withheld.json", withheld(result))
    print({k: v for k, v in result.items() if k != "cases"})
