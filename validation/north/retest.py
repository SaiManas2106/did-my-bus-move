"""Replay the same queries with evidence for two stop names, keeping first results immutable."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __main__ as study

RESULT = "3880ca658ce6dafce753b8c90bedc2f83b3d4c93ca4c1059ee2b961677a75a3b"
COUNTERPARTS = {"Torsås torg": "740000932", "Jämjö Parkvägen": "740010723", "Spjutsbygd": "740011462"}


def compare(original, revised):
    for group in study.GROUPS:
        old, new = original[group], revised[group]
        for field in ("dates", "snapshots", "sources"):
            if old[field] != new[field]:
                raise ValueError(f"{group} has different {field}")
        for a, b in zip(old["cases"], new["cases"], strict=True):
            fields = ("id", "sample", "route", "from", "to", "before", "threshold", "retained", "firstAfter", "pages")
            if any(a[f] != b[f] for f in fields):
                raise ValueError(f"Original question changed for {a['id']}")
            if a["reason"] != "unknown_stop":
                if a != b:
                    raise ValueError(f"Unrelated answer changed for {a['id']}")
                continue
            review = a["review"]
            names = [a["from"], a["to"]]
            mapped = [review["station"] if n == review["printed"] else n for n in names]
            ids = [review["code"] if n == review["printed"] else COUNTERPARTS[n] for n in names]
            if [b["originId"], b["destinationId"]] != ids or b["mapping"] != " → ".join(mapped):
                raise ValueError(f"Unexpected stop identity for {a['id']}")


def evaluate(directory):
    key = study.locked(study.HERE / "printed.json", study.KEY)
    original = study.locked(study.HERE / "result.json", RESULT)
    if study.evaluate(directory) != original:
        raise ValueError("Replayed baseline differs from the frozen study")
    answers, reports = study.predict(key, directory, policy="current")
    result = {"format": "north-retest/1", "baseline": study.BASELINE, "fixtures": study.FILES,
              "printedSha256": study.KEY, "firstSha256": study.FIRST, "resultSha256": RESULT,
              **study.scored_groups(key, answers, reports)}
    compare(original, result)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    with TemporaryDirectory() as work:
        result = evaluate(Path(work))
    if not args.check:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    if result != json.loads((study.HERE / "retest.json").read_bytes()):
        raise ValueError("Northern stop retest differs from the recorded results")
    for group in study.GROUPS:
        s = result[group]["scores"]["all"]
        print(group, "retest", s["hit"], "changes found,", s["correctQuiet"], "retained,",
              s["held"] + s["missing"], "unresolved out of", s["labelled"])


if __name__ == "__main__":
    main()
