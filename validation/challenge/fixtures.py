"""Two fictional GTFS schedules written without using any engine or answer-key code."""

import csv
import io
from datetime import date
from pathlib import Path
from zipfile import ZipFile, ZipInfo

BEFORE = date(2026, 12, 17)
AFTER = date(2026, 12, 24)

# Trip ID, line, first departure in GTFS service time, direction, service ID.
# A and B label separate places using the same public line number.
_FIRST = (
    ("P92", "21", "06:10", 0, "ordinary"),
    ("P11", "22", "07:46", 0, "ordinary"),
    ("P75", "24", "09:01", 0, "ordinary"),
    ("P16", "25", "10:00", 0, "ordinary"),
    ("P38", "25", "10:10", 0, "ordinary"),
    ("P09", "26", "11:08", 0, "ordinary"),
    ("P23", "26", "11:15", 1, "ordinary"),
    ("P66", "27", "12:02", 0, "regular"),
    ("P03", "27", "12:13", 0, "holiday"),
    ("P04", "28", "24:09", 0, "ordinary"),
    ("P53", "29A", "13:20", 0, "ordinary"),
    ("P61", "29B", "13:35", 0, "ordinary"),
)
_SECOND = (
    ("Q29", "29A", "13:20", 0, "ordinary"),
    ("Q01", "29B", "13:30", 0, "ordinary"),
    ("Q39", "28", "23:59", 0, "ordinary"),
    ("Q28", "27", "12:13", 0, "holiday"),
    ("Q98", "27", "12:02", 0, "regular"),
    ("Q26", "26", "11:15", 1, "ordinary"),
    ("Q35", "26", "11:15", 0, "ordinary"),
    ("Q04", "25", "10:05", 0, "ordinary"),
    ("Q72", "24", "09:01", 0, "ordinary"),
    ("Q52", "23", "08:12", 0, "ordinary"),
    ("Q13", "21", "06:29", 0, "ordinary"),
    ("Q61", "21", "06:04", 0, "ordinary"),
)
_TOWNS = {
    "21": "Skärby", "22": "Rävnäs", "23": "Vågvik", "24": "Myrkulla",
    "25": "Forsdal", "26": "Havsö", "27": "Gläntan", "28": "Granby",
    "29A": "Solås", "29B": "Månås",
}


def _write_table(archive, name, columns, rows):
    table = io.StringIO(newline="")
    csv.writer(table).writerows([columns.split(), *rows])
    # ZipInfo fixes the timestamp. Stored CSV keeps the bytes independent of zlib.
    archive.writestr(ZipInfo(name + ".txt"), table.getvalue().encode("utf-8"))


def _write_archive(path, prefix, services):
    routes, stops, trips, calls = [], [], [], []
    for i, (line, town) in enumerate(_TOWNS.items()):
        if not any(row[1] == line for row in services):
            continue
        route_id = prefix + line
        routes.append((route_id, "A", line[:2], town + " station – hamnen", 3))
        stations = []
        for j, suffix in enumerate(("station", "torget", "hamnen")):
            stop_id = f"{route_id}-{j}"
            name = f"{town}, {suffix}"
            stops.append((stop_id, name, f"{56 + i * .05:.5f}", f"{15 + j * .02:.5f}"))
            stations.append((stop_id, name))
        for trip, code, departure, direction, service in services:
            if code != line:
                continue
            ordered = stations[::-1] if direction else stations
            trips.append((route_id, service, trip, ordered[-1][1], direction))
            hour, minute = map(int, departure.split(":"))
            for k, (stop_id, _) in enumerate(ordered):
                h, m = divmod(hour * 60 + minute + 7 * k, 60)
                clock = f"{h:02}:{m:02}:00"
                calls.append((trip, clock, clock, stop_id, k + 1))

    with ZipFile(path, "w") as archive:
        _write_table(archive, "agency", "agency_id agency_name agency_url agency_timezone", [
            ("A", "Fictional Transit", "https://example.org", "Europe/Stockholm"),
        ])
        _write_table(archive, "calendar",
                     "service_id monday tuesday wednesday thursday friday saturday sunday start_date end_date", [
            ("ordinary", 0, 0, 0, 1, 0, 0, 0, "20261201", "20261231"),
            ("regular", 0, 0, 0, 1, 0, 0, 0, "20261201", "20261231"),
            ("holiday", 0, 0, 0, 0, 0, 1, 0, "20261201", "20261231"),
        ])
        _write_table(archive, "calendar_dates", "service_id date exception_type", [
            ("regular", "20261224", 2), ("holiday", "20261224", 1),
        ])
        _write_table(archive, "routes", "route_id agency_id route_short_name route_long_name route_type", routes)
        _write_table(archive, "stops", "stop_id stop_name stop_lat stop_lon", stops)
        _write_table(archive, "trips", "route_id service_id trip_id trip_headsign direction_id", trips)
        _write_table(archive, "stop_times", "trip_id arrival_time departure_time stop_id stop_sequence", calls)


def make_feeds(directory: Path) -> tuple[Path, Path]:
    """Create both input files under the caller's temporary directory."""
    first = directory / "fictional-before.zip"
    second = directory / "fictional-after.zip"
    _write_archive(first, "old", _FIRST)
    _write_archive(second, "new", _SECOND)
    return first, second
