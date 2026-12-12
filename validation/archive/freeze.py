"""Build the small offline replay inputs from local Blekingetrafiken slices."""

import argparse
import io
from datetime import date
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .extract import digest, include_stations, select, select_transfers
else:
    from extract import digest, include_stations, select, select_transfers


ROUTES = {
    "2024": {"2", "6", "7", "8", "154", "172", "250", "256", "320"},
    "2026": {"1", "5", "150", "600", "630", "682"},
}
DATES = ("20241009", "20241017", "20261203", "20261210", "20241021")


def freeze(stamp, local, directory, *, labels=None):
    name = f"blekinge-{stamp}.zip"
    archive = local / name
    output = directory / name
    if output.resolve() == archive.resolve():
        raise ValueError("Keep the full agency slice separate from its fixture")

    with ZipFile(archive) as source, io.BytesIO() as data:
        with ZipFile(data, "w") as target:
            def keep(table, key, values, *fields):
                return select(source, target, table, key, values, fields)

            keep("feed_info", "feed_version", {date.fromisoformat(stamp).isoformat()})
            keep("agency", "agency_id", {"258"})
            if labels is None:
                labels = ROUTES[stamp[:4]]
            routes, found, agencies = keep(
                "routes", "route_short_name", labels,
                "route_id", "route_short_name", "agency_id",
            )
            if found != labels or agencies != {"258"}:
                raise ValueError(f"{name} has missing lines or an unexpected agency")
            trips, services = keep("trips", "route_id", routes, "trip_id", "service_id")
            stops, served = keep("stop_times", "trip_id", trips, "stop_id", "trip_id")
            stops = include_stations(source, stops)
            defined, = keep("stops", "stop_id", stops, "stop_id")
            base, = keep("calendar", "service_id", services, "service_id")
            exceptions, = keep("calendar_dates", "service_id", services, "service_id")
            if trips != served or stops != defined or services != base | exceptions:
                raise ValueError(f"{name} has incomplete trip, stop or service references")
            select_transfers(source, target, trips, stops, routes)
            # Avoid platform-specific file metadata in the ZIP central directory.
            for member in target.infolist():
                member.create_system = 0

        directory.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data.getvalue())
        print(f"{name}  SHA-256 {digest(output)}")
        print(f"{len(routes)} route IDs, {len(trips)} trips, {len(stops)} stops")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=Path("local-notes/history"))
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "fixtures")
    args = parser.parse_args()
    for snapshot in DATES:
        freeze(snapshot, args.local, args.out)
