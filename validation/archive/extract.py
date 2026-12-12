"""Filter a GTFS Sverige 2 snapshot into a deterministic Blekingetrafiken timetable.

Run from the repository root, passing one or more local sweden-YYYYMMDD.zip
files. The script makes no network requests. It keeps all service dates and
the agency's full set of routes, without substituting any times or stop names.
Preserve explicit in-seat evidence when the selected trips support it.
"""

import argparse
import csv
import hashlib
import io
from collections import defaultdict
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


def include_stations(source, stops):
    """Keep station names and prohibitions inherited by selected platforms."""
    if "transfers.txt" not in source.namelist():
        return stops
    with io.TextIOWrapper(source.open("stops.txt"), encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        if "parent_station" not in (reader.fieldnames or ()):
            return stops
        parents = {row["parent_station"] for row in reader if row["stop_id"] in stops and row["parent_station"]}
    return stops | parents


def select_transfers(source, target, trips, stops, routes):
    """Keep relevant rules without turning a cut continuation into a unique one."""
    name = "transfers.txt"
    if name not in source.namelist():
        return
    if source.namelist().count(name) != 1:
        raise ValueError("Duplicate transfers.txt in ZIP")
    trips, stops, routes = ({value.strip() for value in group} for group in (trips, stops, routes))

    def rules():
        with io.TextIOWrapper(source.open(name), encoding="utf-8-sig", newline="") as src:
            reader = csv.reader(src, strict=True)
            header = [field.strip() for field in next(reader, [])]
            if not {"transfer_type", "from_trip_id", "to_trip_id"}.issubset(header):
                return
            if not all(header) or len(set(header)) != len(header):
                raise ValueError("Invalid transfers.txt column names")
            for values in reader:
                if not values:
                    continue
                if len(values) != len(header):
                    raise ValueError(f"{name} has malformed row {reader.line_num}")
                row = {k: v.strip() for k, v in zip(header, values)}
                a, b = row["from_trip_id"], row["to_trip_id"]
                if (a or b) and a not in trips and b not in trips:
                    continue
                if row["transfer_type"] in ("", "0", "1", "2") and not (a and b):
                    continue
                kept = all(v in allowed for side in ("from", "to")
                           for field, allowed in (("trip", trips), ("stop", stops), ("route", routes))
                           if (v := row.get(f"{side}_{field}_id")))
                yield header, values, row["transfer_type"], a, b, kept

    # Keep an incoming role distinct from an outgoing role. Removing an
    # out-of-scope branch must not silently resolve a split or a merge.
    peers = defaultdict(set)
    blocked = set()
    candidates = set()
    for _, _, kind, a, b, kept in rules():
        if kind not in ("4", "5"):
            continue
        start, end = ("from", a), ("to", b)
        if not kept or not a or not b:
            if a in trips:
                blocked.add(start)
            if b in trips:
                blocked.add(end)
            continue
        peers[start].add(end)
        peers[end].add(start)
        if kind == "4":
            candidates.add(start)
    pending = list(blocked)
    for endpoint in pending:
        for peer in peers.get(endpoint, ()):
            if peer not in blocked:
                blocked.add(peer)
                pending.append(peer)
    if not candidates.difference(blocked):
        return

    member = ZipInfo(name)
    member.compress_type = ZIP_DEFLATED
    with io.TextIOWrapper(target.open(member, "w"), encoding="utf-8", newline="") as dst:
        writer = csv.writer(dst)
        for i, (header, values, kind, a, b, kept) in enumerate(rules()):
            if i == 0:
                writer.writerow(header)
            if not kept or (kind in ("4", "5") and (("from", a) in blocked or ("to", b) in blocked)):
                continue
            writer.writerow(values)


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
            stops = include_stations(source, stops)
            matched, = keep("stops", "stop_id", stops, "stop_id")
            if stops != matched:
                raise ValueError("Missing stop definition")
            keep("calendar", "service_id", services)
            keep("calendar_dates", "service_id", services)
            select_transfers(source, target, trips, stops, routes)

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
