"""Reproduce the seven CC0 route slices and inspect the original transfer markers."""
import argparse
import csv
from datetime import date
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from monitor.source import _validate
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify
from validation.north.rebuild import ORIGINALS as NORTH

ORIGINALS = {
    "20260716": "aacd9ce78555e5da355223b094513cc2ae22921578220e8624efb10d8dffe4f6",
    "20260724": "34f8f6e0b086ead4adfeef757bd2ccdae423b75b365ab06ac07e9d13a0410e72",
    "20260730": NORTH["20260730"],
    "20261112": "87c432f3823a1b71da913d3ece47288a394b29778a681b04685cc5e0a4a2a776",
    "20261119": NORTH["20261119"],
    "20261125": "1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6",
    "20261203": NORTH["20261203"],
}


def table(source, name):
    with io.TextIOWrapper(source.open(name + ".txt"), encoding="utf-8-sig", newline="") as stream:
        return set(csv.DictReader(stream).fieldnames)


def rebuild(directory):
    files = SNAPSHOTS["discrepancies"]
    if set(files) != set(ORIGINALS):
        raise ValueError("Check original and distributed file inventories")
    verify(Path(__file__).parent / "fixtures", files)
    with TemporaryDirectory() as work:
        root = Path(work)
        for stamp, expected in ORIGINALS.items():
            raw = directory / f"sweden-{stamp}.zip"
            if digest(raw) != expected:
                raise ValueError(f"National file changed for {stamp}")
            _validate(raw, date.fromisoformat(stamp))
            with ZipFile(raw) as z:
                if "block_id" in table(z, "trips") or "timepoint" in table(z, "stop_times"):
                    raise ValueError("Recheck trip links and timepoint semantics")
                with io.TextIOWrapper(z.open("transfers.txt"), encoding="utf-8-sig", newline="") as stream:
                    if any(row["transfer_type"] in {"4", "5"} for row in csv.DictReader(stream)):
                        raise ValueError("Recheck explicit in-seat transfers")
            extract(raw, root)
            labels = {"4", "172", "173"} if stamp.startswith("202607") else {"4", "172"}
            freeze(stamp, root, root / "slices", labels=labels)
            verify(root / "slices", {stamp: files[stamp]})
    print("All seven samples reproduced. No explicit in-seat transfer, block or timepoint column identified.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
