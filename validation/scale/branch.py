"""Bound the ambiguous 26 December service using the original 19 December path."""
from zipfile import ZipFile
import json

from validation.holiday26.assisted import paths, rows, require
from validation.independent.__main__ import require_identical
from .predict import HERE, FILES, verify


def calls(path):
    with ZipFile(path) as z:
        routes = [r["route_id"] for r in rows(z, "routes")
                  if r["agency_id"] == "258" and r["route_short_name"] == "150"]
        found = [trip for route in routes for _, trip in paths(z, route, "2026-12-19")
                 if trip[0]["stop_id"] == "740023372" and trip[0]["departure_time"] == "22:15:00"]
        require(len(found) == 1, "Ambiguous late journey")
        sequence = [[c["stop_id"], c["departure_time"][:5]] for c in found[0]]
        require(len(sequence) == len(set(a for a, _ in sequence)) == 41 and
                sequence[-1] == ["740000104", "23:04"], "Different late journey")
        return sequence


def verified():
    verify(HERE / "fixtures", FILES)
    first, second = [calls(HERE / "fixtures" / f"blekinge-{s}.zip") for s in FILES]
    require_identical(first, second, "Late path changed")
    return first


if __name__ == "__main__":
    require_identical(verified(), json.loads((HERE / "branch.json").read_bytes()), "Late service data changed")
    print("Both editions agree on the 41 calls of the original 22:15. No 26 December advice.")
