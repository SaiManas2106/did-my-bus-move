"""Account for every scale retest hold without replacing the automated score."""
import argparse
from collections import Counter
import json

from validation.independent.__main__ import require_identical
from .predict import HERE, compact, sha

FILES = {
    "result": "e9a20b6767ee12e5cd11d9f4a443a507afc24f55b0592ee7a6bb620ca5a50911",
    "retest": "9facd7fa2db6f73852d7b5258ae7a23db042bba5517b7710d69b87396908e4bd",
    "recovery": "0ad8001b6e48d45e86e34985ac6a35b54b68dcad421280358508d812e56d6106",
    "residual": "67411113057ec1d32b6d1775ca91ad9a1f53aaee53f1666819d1cc85f3874d98",
}


def read():
    result = {}
    for key, pin in FILES.items():
        path = HERE / (key + ".json")
        if sha(path) != pin:
            raise ValueError(f"Different {key} evidence")
        result[key] = json.loads(path.read_bytes())
    return result


def outcome(c, answer):
    if answer == "held":
        return
    if answer not in {"same", "changed"} or c["retained"] is not (answer == "same"):
        raise ValueError(f"Unsupported research decision for {c['id']}")


def join(result, retest, recovery, residual):
    if any(d["passengerAlerts"] is not False for d in (result, retest, recovery, residual)):
        raise ValueError("Research only")
    original = {c["id"]: (g["route"], c) for g in result["groups"] for c in g["cases"]}
    if len(original) != 2424:
        raise ValueError("Wrong question set")
    changes = {r["id"]: r["answer"] for r in retest["changes"]}
    if len(changes) != len(retest["changes"]) or not changes.keys() <= original.keys():
        raise ValueError("Invalid retest identifiers")
    counts = Counter()
    held = set()
    for key, (_, c) in original.items():
        answer = changes.get(key, {"quiet": "same", "warn": "changed"}.get(c["decision"], "held"))
        outcome(c, answer)
        if answer == "held":
            held.add(key)
        else:
            counts[answer] += 1
    if counts != {"changed": 1672, "same": 543} or len(held) != 209:
        raise ValueError("Automated retest changed")
    entries = [dict(c, scope="original", reason="planner", route="8") for c in recovery["cases"]]
    entries.extend(residual["cases"])
    if len(entries) != len(held) or {e["id"] for e in entries} != held:
        raise ValueError("Omitted, duplicated or previously answered question")
    external = Counter()
    rows = []
    for entry in sorted(entries, key=lambda e: e["id"]):
        route, original_case = original[entry["id"]]
        other = route == "240"
        if (route != entry["route"] or (entry["reason"] == "planner") != (route == "8")
                or entry["scope"] != ("external" if other else "original")):
            raise ValueError("Wrong line or operator")
        answer = entry["answer"]
        outcome(original_case, answer)
        if other:
            external[answer] += 1
        else:
            counts[answer] += 1
        rows.append({"id": entry["id"], "reason": entry["reason"], "answer": answer, "external": other})
    verified = counts["same"] + counts["changed"]
    return {"format": "scale-review/1", "passengerAlerts": False, "automatedAnswers": 2215,
            "questions": len(original), "reviewed": len(rows), "added": verified - 2215,
            "supported": verified, "coverage": round(100 * verified / len(original), 2),
            "held": len(original) - verified, "changed": counts["changed"], "same": counts["same"],
            "external": dict(external), "unresolved": counts["held"] + external["held"], "cases": rows}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    review = join(**read())
    target = HERE / "review.json"
    if cli.parse_args().check:
        require_identical(review, json.loads(target.read_bytes()), "Combined review changed")
    else:
        with target.open("x", encoding="utf-8", newline="\n") as out:
            out.write(compact(review)+"\n")
    print({k: v for k, v in review.items() if k != "cases"})
