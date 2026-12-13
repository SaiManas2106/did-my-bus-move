"""Verify original nationwide files and reproduce both study slices."""
import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

ORIGINALS = {
    "20261125": "1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6",
    "20261209": "0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821",
}
LINES = {"1", "2", "3", "433", "434", "681"}


def rebuild(directory):
    with TemporaryDirectory() as work:
        root = Path(work)
        for stamp, expected in ORIGINALS.items():
            raw = directory / f"sweden-{stamp}.zip"
            if digest(raw) != expected:
                raise ValueError(f"National file changed for {stamp}")
            _validate(raw, date.fromisoformat(stamp))
            extract(raw, root)
            freeze(stamp, root, root / "slices", labels=LINES)
        verify(root / "slices", SNAPSHOTS["holdout26"])
    print("Both new corridor samples match the originals.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
