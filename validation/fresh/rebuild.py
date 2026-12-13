"""Rebuild the study slices from the three verified nationwide ZIPs."""
import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify
from validation.north.rebuild import ORIGINALS


def rebuild(directory):
    with TemporaryDirectory() as work:
        root = Path(work)
        for stamp, expected in ORIGINALS.items():
            raw = directory / f"sweden-{stamp}.zip"
            if digest(raw) != expected:
                raise ValueError(f"National file changed for {stamp}")
            _validate(raw, date.fromisoformat(stamp))
            extract(raw, root)
            labels = {"173"} if stamp == "20260730" else {"173", "255", "256"}
            freeze(stamp, root, root / "slices", labels=labels)
        verify(root / "slices", SNAPSHOTS["fresh"])
    print("All three samples reproduced from the original national archives.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
