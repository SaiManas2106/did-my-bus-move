"""Extract every national line numbered 562 without deciding the operator or mode."""
import argparse
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from validation.archive.extract import digest, include_stations, select, select_transfers
from validation.holiday26.assisted import require
from .rebuild import NATIONAL, HERE


def subset(path, stamp):
    require(digest(path) == NATIONAL[stamp], "Unexpected national archive")
    with ZipFile(path) as source, BytesIO() as data:
        require("frequencies.txt" not in source.namelist(), "Non-fixed schedule")
        with ZipFile(data, "w") as target:
            def keep(table, key, values, *fields):
                return select(source, target, table, key, values, fields)

            keep("feed_info", "feed_version", {date.fromisoformat(stamp).isoformat()})
            routes, agencies = keep("routes", "route_short_name", {"562"}, "route_id", "agency_id")
            found, = keep("agency", "agency_id", agencies, "agency_id")
            trips, services = keep("trips", "route_id", routes, "trip_id", "service_id")
            stops, served = keep("stop_times", "trip_id", trips, "stop_id", "trip_id")
            stops = include_stations(source, stops)
            defined, = keep("stops", "stop_id", stops, "stop_id")
            base, = keep("calendar", "service_id", services, "service_id")
            exceptions, = keep("calendar_dates", "service_id", services, "service_id")
            require(found == agencies and served == trips and defined == stops and base | exceptions == services,
                    "Incomplete national line slice")
            select_transfers(source, target, trips, stops, routes)
            for entry in target.infolist():
                entry.create_system = 0
        return data.getvalue()


def rebuild(paths):
    for stamp, path in zip(NATIONAL, paths, strict=True):
        data = subset(path, stamp)
        dest = HERE / "external" / f"line562-{stamp}.zip"
        dest.parent.mkdir(exist_ok=True)
        if not dest.exists():
            with dest.open("xb") as out:
                out.write(data)
        require(dest.read_bytes() == data, "Stored slice differs from the national data")
        print(dest.name, digest(dest), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs=2, type=Path)
    rebuild(cli.parse_args().paths)
