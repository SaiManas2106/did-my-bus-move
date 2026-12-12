"""Rebuild all six Ronneby samples in isolation and verify the station coordinates."""
import argparse
import csv
from io import TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

ORIGINALS = {
    "20260708": "8c667fb0a75740a72ff599555ba007e132536b6a9f3662c46a4961385dbd7b99",
    "20260709": "19c955a69d7fb34521cc18afec8901e6e875085c8a3a5ac7bceae8fadaa7dd70",
    "20261111": "77b66447c8662efadd87f3b25fa6874b0dd332017556be061df0dad75e7f9a7e",
    "20261112": "87c432f3823a1b71da913d3ece47288a394b29778a681b04685cc5e0a4a2a776",
    "20261119": "40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2",
    "20261125": "1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6"
}
STATIONS = {
    "740000069": ({"Ronneby station", "Ronneby Resecentrum"}, "56.206976", "15.282938"),
    "740000368": ({"Bräkne-Hoby station"}, "56.230881", "15.115697"),
}


def station_check(rows):
    for key, (names, lat, lon) in STATIONS.items():
        matches = [r for r in rows if r["stop_id"] == key or r["stop_name"] in names]
        if len(matches) != 1:
            raise ValueError(f"Missing or conflicting identity for {key}")
        row, = matches
        if (row["stop_id"] != key or row["stop_name"] not in names or
                (row["stop_lat"], row["stop_lon"]) != (lat, lon)):
            raise ValueError(f"Station metadata changed for {key}")


def rebuild(root):
    with TemporaryDirectory() as work:
        folder = Path(work)
        for day, expected in ORIGINALS.items():
            raw = root / f"sweden-{day}.zip"
            if digest(raw) != expected:
                raise ValueError(f"Unexpected national input for {day}")
            extract(raw, folder)
            with ZipFile(folder / f"blekinge-{day}.zip") as z, TextIOWrapper(
                    z.open("stops.txt"), encoding="utf-8-sig", newline="") as stream:
                station_check(list(csv.DictReader(stream, strict=True)))
            labels = {"150"} if day in ("20260708", "20261111") else {"150", "250"}
            freeze(day, folder, folder / "slices", labels=labels)
        verify(folder / "slices", SNAPSHOTS["ronneby"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    rebuild(cli.parse_args().directory)
    print("All Ronneby station checks and archive rebuilds passed.")
