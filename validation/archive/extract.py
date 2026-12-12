"""Filter a GTFS Sverige 2 snapshot into a deterministic Blekingetrafiken timetable.

Run from the repository root, passing one or more local sweden-YYYYMMDD.zip
files. The script makes no network requests. It keeps all service dates and
the agency's full set of routes, without substituting any times or stop names.
Transfers between journeys are outside this departure comparison.
"""

import argparse
import csv
import hashlib
import io
from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def select(source, target, table, column, values, collect=()):
    """Stream rows. Preserve field values, leading zeros and original ordering."""
    name = table + ".txt"
    groups = [set() for _ in collect]
    rows = 0
    member = ZipInfo(name)  # fixed ZIP timestamp
    member.compress_type = ZIP_DEFLATED
    with (
        io.TextIOWrapper(source.open(name), encoding="utf-8-sig", newline="") as src,
        io.TextIOWrapper(target.open(member, "w"), encoding="utf-8", newline="") as dst,
    ):
        reader = csv.reader(src, strict=True)
        writer = csv.writer(dst)
        header = next(reader)
        key = header.index(column)
        indices = [header.index(field) for field in collect]
        writer.writerow(header)
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{name} has malformed row {reader.line_num}")
            if row[key] in values:
                writer.writerow(row)
                rows += 1
                for group, index in zip(groups, indices):
                    group.add(row[index])
    if not rows:
        raise ValueError(f"No matching {name} rows")
    return groups


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def extract(path, directory):
    with ZipFile(path) as source, io.BytesIO() as data:
        if "frequencies.txt" in source.namelist():
            raise ValueError("This extract requires a fixed timetable")
        with io.TextIOWrapper(source.open("feed_info.txt"), encoding="utf-8-sig", newline="") as info:
            version = date.fromisoformat(next(csv.DictReader(info))["feed_version"])
        stamp = version.strftime("%Y%m%d")
        if path.name != f"sweden-{stamp}.zip":
            raise ValueError(f"Expected sweden-{stamp}.zip based on feed_version")
        with ZipFile(data, "w") as target:
            def keep(table, key, values, *fields):
                return select(source, target, table, key, values, fields)

            keep("feed_info", "feed_version", {version.isoformat()})
            agencies, = keep("agency", "agency_name", {"Blekingetrafiken"}, "agency_id")
            if agencies != {"258"}:
                raise ValueError("Check Blekingetrafiken's agency identifier")
            routes, = keep("routes", "agency_id", agencies, "route_id")
            trips, services = keep("trips", "route_id", routes, "trip_id", "service_id")
            stops, = keep("stop_times", "trip_id", trips, "stop_id")
            matched, = keep("stops", "stop_id", stops, "stop_id")
            if stops != matched:
                raise ValueError("Missing stop definition")
            keep("calendar", "service_id", services)
            keep("calendar_dates", "service_id", services)

        directory.mkdir(parents=True, exist_ok=True)
        output = directory / f"blekinge-{stamp}.zip"
        output.write_bytes(data.getvalue())
        print(f"{path.name}  SHA-256 {digest(path)}")
        print(f"{output.name}  SHA-256 {digest(output)}")
        print(f"{len(routes)} routes, {len(trips)} trips, {len(stops)} stops")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("local-notes/history"))
    args = parser.parse_args()
    for archive in args.sources:
        extract(archive, args.out)
