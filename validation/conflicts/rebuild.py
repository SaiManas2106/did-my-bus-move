"""Recreate the seven small dated inputs from the local national archives."""
import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.independent.rebuild import LINES
from validation.integrity import verify

from . import HERE, ORIGINALS, REUSED, SAMPLES, directory


def rebuild(originals):
    with TemporaryDirectory(dir=HERE) as tmp:
        work = Path(tmp)
        for stamp, expected in ORIGINALS.items():
            path = originals / f"sweden-{stamp}.zip"
            if digest(path) != expected:
                raise ValueError(f"{path.name} differs from the original publication")
            verify(directory(stamp), {stamp: SAMPLES[stamp]})
            _validate(path, date.fromisoformat(stamp))
            extract(path, work)
            labels = LINES[stamp] if stamp in REUSED else {"630", "682"}
            freeze(stamp, work, work / "slices", labels=labels)
            verify(work / "slices", {stamp: SAMPLES[stamp]})
    print("All seven national samples reproduced.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("originals", type=Path)
    rebuild(cli.parse_args().originals)
