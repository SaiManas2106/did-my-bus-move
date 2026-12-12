"""Reproduce the two Ronneby samples using only the published local slices."""
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.__main__ import write_report
from engine.report import compare_feeds
from validation.accuracy.scoring import AGENCY
from validation.extension.__main__ import query

HERE = Path(__file__).parent
KEY = "f7868bd4db1bdbaf0c404a293bdc17dac68f5b01e86a826e8b981048fe8b3722"
GROUPS = {
    "transition": ("20260709", "20261119", "ronneby"),
    "control": ("20261112", "20261119", "november"),
}


def read_key():
    raw = (HERE / "labels.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != KEY:
        raise ValueError("Check the original printed key in d3e00a1")
    return json.loads(raw)


def comparison(root, stamps, dates):
    paths = [root / f"blekinge-{s}.zip" for s in stamps]
    report = compare_feeds(*paths, [tuple(map(date.fromisoformat, dates))],
                           routes={"150", "250"}, agency=AGENCY)
    if report["pairs"] != [dates] or report["quality"]["versions"] != [
            date.fromisoformat(x).isoformat() for x in stamps]:
        raise ValueError("Unexpected Ronneby travel dates or feed editions")
    report["source"] = "archive"
    return report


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
    output = subprocess.run(["node", "--experimental-strip-types", str(HERE.parent / "boarding/run.mjs")],
                            input=json.dumps(batches).encode(), stdout=subprocess.PIPE,
                            timeout=100, check=True)
    return dict(zip(GROUPS, json.loads(output.stdout), strict=True)), reports


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        answers, _ = predict(read_key(), Path("local-notes/fresh/ronneby"), Path(temp))
        print(json.dumps(answers, sort_keys=True, ensure_ascii=False))
