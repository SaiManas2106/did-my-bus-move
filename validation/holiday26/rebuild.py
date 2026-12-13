"""Recreate minimal route slices directly from both national archives."""
import argparse
import csv
from datetime import date
import io
from pathlib import Path
from zipfile import ZipFile

from validation.archive.extract import digest, select, include_stations, select_transfers

ORIGINALS = {
    "20261203": "522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7",
    "20261210": "ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d",
}


def rebuild(folder, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for stamp, expected in ORIGINALS.items():
        path = folder / f"sweden-{stamp}.zip"
        if digest(path) != expected:
            raise ValueError(f"Different national archive for {stamp}")
        with ZipFile(path) as source, io.BytesIO() as data:
            with io.TextIOWrapper(source.open("routes.txt"), encoding="utf-8-sig") as file:
                routes = [(r["agency_id"], r["route_short_name"], r["route_id"]) for r in csv.DictReader(file)
                          if r["agency_id"] in {"258", "276"} and r["route_short_name"] in {"1", "561"}]
            city = {r for agency, number, r in routes if (agency, number) == ("258", "1")}
            regional = {r for agency, number, r in routes if (agency, number) == ("276", "561")}
            if (len(city) != 5 or regional != {"121120000293907096-561"} or
                    any(a == "258" and n == "561" for a, n, _ in routes)):
                raise ValueError("Agency scope changed")
            with ZipFile(data, "w") as target:
                def keep(table, key, values, *fields):
                    return select(source, target, table, key, values, fields)

                keep("feed_info", "feed_version", {date.fromisoformat(stamp).isoformat()})
                keep("agency", "agency_id", {"258", "276"})
                keep("routes", "route_id", city | regional)
                trips, services = keep("trips", "route_id", city | regional, "trip_id", "service_id")
                stops, served = keep("stop_times", "trip_id", trips, "stop_id", "trip_id")
                stops = include_stations(source, stops)
                defined, = keep("stops", "stop_id", stops, "stop_id")
                base, = keep("calendar", "service_id", services, "service_id")
                exceptions, = keep("calendar_dates", "service_id", services, "service_id")
                if trips != served or stops != defined or services != base | exceptions:
                    raise ValueError("Incomplete trip, service or stop references")
                select_transfers(source, target, trips, stops, city | regional)
                for entry in target.infolist():
                    entry.create_system = 0
            out = directory / f"blekinge-{stamp}.zip"
            out.write_bytes(data.getvalue())
            print(out.name, digest(out), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    opts = cli.parse_args()
    rebuild(opts.folder, opts.output)
