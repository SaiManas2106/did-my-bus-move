"""Rebuild three offline fixtures for Blekingetrafiken lines 2, 3 and 4."""

import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if not __package__:  # Support direct execution as well as python -m.
    sys.path.insert(0, str(HERE.parents[1]))

from validation.archive.extract import digest
from validation.archive.freeze import freeze


# Original national ZIPs recorded in first_departures/README.md and archive/SOURCES.md.
NATIONAL_SHA256 = {
    "20260724": "34f8f6e0b086ead4adfeef757bd2ccdae423b75b365ab06ac07e9d13a0410e72",
    "20260807": "0d124d86d451fe922c9e5690025b1185f4cbd6f48009347083a002e216b9edd1",
    "20261210": "ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d",
}


def prepare(local: Path, out: Path) -> None:
    """Check all available originals before writing any route-filtered ZIP."""
    for stamp, expected in NATIONAL_SHA256.items():
        original = local / f"sweden-{stamp}.zip"
        if original.exists():
            if digest(original) != expected:
                raise ValueError(f"{original.name} differs from its recorded SHA-256. Check the source.")
            print(f"Verified {original.name}")
        else:
            print(f"{original.name} unavailable. Using the local agency slice without verifying the original.")
        agency = local / f"blekinge-{stamp}.zip"
        if not agency.is_file():
            raise ValueError(f"Missing {agency}. Rebuild the full agency slice with validation/archive/extract.py.")

    for stamp in NATIONAL_SHA256:
        freeze(stamp, local, out, labels={"2", "3", "4"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=Path("local-notes/history"),
                        help="Directory holding the full agency slices and any original national ZIPs")
    parser.add_argument("--out", type=Path, default=HERE / "fixtures",
                        help="Separate output directory for the three line-filtered ZIPs")
    args = parser.parse_args()
    try:
        prepare(args.local, args.out)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
