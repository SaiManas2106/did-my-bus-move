"""Recreate and verify the three distributed samples from original national files."""
import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

ORIGINALS = {
    "20260730": "e2574bb16203419b1b97f440f787c8f639b3c04aad0ed37cd14c259ed769df8d",
    "20261119": "40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2",
    "20261203": "522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7",
}


def rebuild(directory):
    with TemporaryDirectory() as work:
        root = Path(work)
        for stamp, expected in ORIGINALS.items():
            raw = directory / f"sweden-{stamp}.zip"
            if digest(raw) != expected:
                raise ValueError(f"National file changed for {stamp}")
            _validate(raw, date.fromisoformat(stamp))
            extract(raw, root)
            freeze(stamp, root, root / "slices", labels={"120", "172"})
        verify(root / "slices", SNAPSHOTS["north"])
    print("All three samples reproduced from the original national archives.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
