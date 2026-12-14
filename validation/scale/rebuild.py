"""Recreate the study GTFS slices from the checksummed national archives."""
import argparse
import csv
from datetime import date
import io
from pathlib import Path
from zipfile import ZipFile

from validation.archive.extract import digest, select, include_stations, select_transfers

HERE = Path(__file__).parent
ORIGINALS = {
    "20261206": "1eb22be876bab90fa00861b902b10610427ebc5305b81d60bbb6b8e4ce9e27d4",
    "20261209": "0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821",
}
FOLLOWUP = {"20261212": "a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74"}
LINES = {"1", "2", "4", "5", "7", "8", "129", "150", "174", "370"}


def rebuild(folder, followup=False):
    originals = FOLLOWUP if followup else ORIGINALS
    scope = {"258": {"1"}, "276": {"561"}} if followup else {"258": LINES | {"240"}}
    directory = (HERE.parent / "remaining" if followup else HERE) / "fixtures"
    directory.mkdir(exist_ok=True, parents=True)
    for stamp, expected in originals.items():
        path = folder / f"sweden-{stamp}.zip"
        if digest(path) != expected:
            raise ValueError(f"Different national archive for {stamp}")
        with ZipFile(path) as source, io.BytesIO() as data:
            with io.TextIOWrapper(source.open("routes.txt"), encoding="utf-8-sig") as file:
                routes = {r["route_id"]: r["route_short_name"] for r in csv.DictReader(file)
                          if r["route_short_name"] in scope.get(r["agency_id"], set())}
            if set(routes.values()) != ({"1", "561"} if followup else LINES):
                raise ValueError("Missing selected route")
            with ZipFile(data, "w") as target:
                def keep(table, key, values, *fields):
                    return select(source, target, table, key, values, fields)

                keep("feed_info", "feed_version", {date.fromisoformat(stamp).isoformat()})
                keep("agency", "agency_id", scope)
                keep("routes", "route_id", routes)
                trips, services = keep("trips", "route_id", routes, "trip_id", "service_id")
                stops, served = keep("stop_times", "trip_id", trips, "stop_id", "trip_id")
                stops = include_stations(source, stops)
                defined, = keep("stops", "stop_id", stops, "stop_id")
                base, = keep("calendar", "service_id", services, "service_id")
                exceptions, = keep("calendar_dates", "service_id", services, "service_id")
                if trips != served or stops != defined or services != base | exceptions:
                    raise ValueError("Incomplete trip, service or stop references")
                select_transfers(source, target, trips, stops, routes)
                for entry in target.infolist():
                    entry.create_system = 0
            out = directory / f"blekinge-{stamp}.zip"
            out.write_bytes(data.getvalue())
            print(out.name, digest(out), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--followup", action="store_true")
    opts = cli.parse_args()
    rebuild(opts.folder, opts.followup)
