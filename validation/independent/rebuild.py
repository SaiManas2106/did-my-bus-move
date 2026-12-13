"""Verify original nationwide files and reproduce all three study slices."""
import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

ORIGINALS = {
    "20261119": "40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2",
    "20261203": "522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7",
    "20261210": "ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d",
}

LINES = {
    "20261119": {"9", "320", "635"},
    "20261203": {"1", "9", "320", "500", "630", "635", "682"},
    "20261210": {"1", "500", "630", "682"},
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
            freeze(stamp, root, root / "slices", labels=LINES[stamp])
        verify(root / "slices", SNAPSHOTS["independent"])
    print("All three independent samples match the originals.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
