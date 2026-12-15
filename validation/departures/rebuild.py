"""Reproduce the fixed nine-line test inputs from national GTFS Sverige 2 archives."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse

from monitor.source import _subset
from validation.archive.extract import digest

HERE = Path(__file__).parent
LINES = ("1", "2", "4", "5", "121", "175", "211", "362", "562")
NATIONAL = {
    "20261212": "a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74",
    "20261214": "e6ddf9bb23db47ae21ee6c4ad9643bead3c6f5b170938d072bff727ac5257bac",
}


def build(paths):
    for (stamp, checksum), path in zip(NATIONAL.items(), paths, strict=True):
        if digest(path) != checksum or path.name != f"sweden-{stamp}.zip":
            raise ValueError(f"Unexpected input for {stamp}")
        with TemporaryDirectory() as work:
            part = _subset(path, date.fromisoformat(stamp), Path(work), set(LINES))
            dest = HERE / "fixtures" / part.name
            dest.parent.mkdir(exist_ok=True)
            if dest.exists() and digest(dest) != digest(part):
                raise ValueError("Rebuilt file differs from the original")
            if not dest.exists():
                dest.write_bytes(part.read_bytes())
            print(stamp, digest(dest), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs=2, type=Path)
    build(cli.parse_args().paths)
