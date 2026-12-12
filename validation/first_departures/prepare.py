"""Reduce two existing Blekingetrafiken slices to the selected line labels."""

import argparse
import json
from pathlib import Path

from validation.archive.freeze import freeze

HERE = Path(__file__).parent


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=Path("local-notes/history"))
    parser.add_argument("--out", type=Path, default=HERE / "fixtures")
    args = parser.parse_args()
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    for stamp in expected["snapshots"]:
        freeze(stamp, args.local, args.out, labels=set(expected["sources"]))
