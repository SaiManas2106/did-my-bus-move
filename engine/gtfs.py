"""Read local static GTFS bus schedules for a set of service dates.

The return value retains service-day seconds (a 25:00 departure belongs to
the preceding service date). Only requested, active trips are materialized.
"""

from __future__ import annotations

import csv
import re
import zlib
from collections import defaultdict
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from datetime import date
from io import TextIOWrapper
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .through import Link, resolve


class FeedError(ValueError):
    """The input cannot reliably describe the requested services."""


@dataclass(frozen=True, slots=True)
class StopCall:
    stop_id: str
    name: str
    arrival: int | None
    departure: int | None
    lat: float | None = None
    lon: float | None = None
    pickup: bool = True
    dropoff: bool = True
    exact: bool = True
    # Matching may use a parent station. Keep the actual GTFS call identifier
    # available to an operator comparing platforms or disputed stop records.
    source_id: str | None = None


@dataclass(frozen=True, slots=True)
class Journey:
    trip_id: str
    route: str
    direction: str
    headsign: str
    stops: tuple[StopCall, ...]
    agency: str = ""


def _rows(
    feed: ZipFile, table: str, required: str, *,
    optional: bool = False, selected_trips: Collection[str] | None = None,
    known_trips: set[str] | None = None,
) -> Iterator[dict[str, str]]:
    """Stream UTF-8 CSV without extracting files or retaining unrelated rows."""
    filename = table + ".txt"
    if filename not in feed.namelist():
        if optional:
            return
        raise FeedError(f"Missing {filename} at the archive root")
    if feed.namelist().count(filename) != 1:
        raise FeedError(f"Duplicate {filename} in ZIP")
    if feed.getinfo(filename).file_size > 4 * 1024**3:
        raise FeedError(f"{filename} exceeds the 4 GiB per-table limit")
    with feed.open(filename) as stream, TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
        reader = csv.reader(text, strict=True)
        header = [key.strip() for key in next(reader, [])]
        fields = required.split()
        if not header or not all(header) or len(set(header)) != len(header):
            raise FeedError(f"Empty or duplicate column name in {filename}")
        missing = set(fields).difference(header)
        if missing:
            raise FeedError(f"{filename} missing columns {', '.join(sorted(missing))}")
        if selected_trips is not None:
            index = header.index("trip_id")
        for values in reader:
            if not values:
                continue
            if len(values) != len(header):
                raise FeedError(f"Incorrect column count in {filename} line {reader.line_num}")
            if selected_trips is not None:
                trip = values[index].strip()
                if not trip or (known_trips is not None and trip not in known_trips):
                    raise FeedError(f"Unknown trip_id {trip!r} in {filename} line {reader.line_num}")
                if trip not in selected_trips:
                    continue
            row = {key: value.strip() for key, value in zip(header, values)}
            for key in fields:
                if not row[key]:
                    raise FeedError(f"Missing {key} in {filename} line {reader.line_num}")
            yield row


def _day(value: str) -> date:
    try:
        if len(value) != 8 or not value.isdecimal():
            raise ValueError
        return date.fromisoformat(value)
    except ValueError as exc:
        raise FeedError(f"Invalid GTFS date {value!r}, expected YYYYMMDD") from exc


_WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()


@dataclass(slots=True)
class FeedInfo:
    """Source declarations only. Calendar bounds are not publication dates."""
    version: str | None = None
    start: date | None = None
    end: date | None = None

    def coverage(self) -> list[str | None]:
        return [day.isoformat() if day else None for day in (self.start, self.end)]


def _calendar(
    feed: ZipFile, required: set[date], optional: set[date], metadata: FeedInfo,
) -> tuple[dict[str, set[date]], list[date]]:
    """Resolve the base calendar first, then explicit additions and removals."""
    days = sorted(required | optional)
    services: dict[str, set[date]] = {}
    first, last = date.max, date.min
    fields = "service_id start_date end_date " + " ".join(_WEEK)
    for row in _rows(feed, "calendar", fields, optional=True):
        service = row["service_id"]
        start, end = _day(row["start_date"]), _day(row["end_date"])
        if service in services or start > end or any(row[name] not in ("0", "1") for name in _WEEK):
            raise FeedError(f"Invalid or duplicate calendar.txt service {service!r}")
        first, last = min(first, start), max(last, end)
        services[service] = {d for d in days if start <= d <= end and row[_WEEK[d.weekday()]] == "1"}

    # Many feeds list every operating date explicitly. Keep exception keys only
    # for the dates being compared instead of all dates in the national feed.
    seen = {d: set() for d in days}
    for row in _rows(feed, "calendar_dates", "service_id date exception_type", optional=True):
        service, kind = row["service_id"], row["exception_type"]
        day = _day(row["date"])
        if kind not in ("1", "2"):
            raise FeedError(f"Unknown calendar_dates.txt exception type {kind!r}")
        if kind == "1":
            first, last = min(first, day), max(last, day)
        if service not in services:
            services[service] = set()
        if day not in seen:
            continue
        if service in seen[day]:
            raise FeedError(f"Duplicate exception for service {service!r} on {day}")
        seen[day].add(service)
        if kind == "1":
            services[service].add(day)
        else:
            services[service].discard(day)

    if first > last:
        raise FeedError("No service dates in calendar.txt or calendar_dates.txt")
    for index, info in enumerate(_rows(feed, "feed_info", "", optional=True)):
        if index:
            raise FeedError("Multiple feed_info.txt records")
        metadata.version = info.get("feed_version") or None
        if info.get("feed_start_date"):
            metadata.start = first = _day(info["feed_start_date"])
        if info.get("feed_end_date"):
            metadata.end = last = _day(info["feed_end_date"])
    if first > last:
        raise FeedError("Invalid feed_info.txt date range")
    for day in days:
        if day in required and not first <= day <= last:
            raise FeedError(f"{day} outside feed coverage {first} to {last}")
    covered = [day for day in days if first <= day <= last]
    if len(covered) != len(days):
        for active in services.values():
            active.intersection_update(covered)
    return services, covered


def _seconds(value: str) -> int | None:
    if not value:
        return None
    if not re.fullmatch(r"[0-9]{1,2}:[0-5][0-9]:[0-5][0-9]", value):
        raise FeedError(f"Invalid stop_times.txt time {value!r}, expected H:MM:SS or HH:MM:SS")
    h, m, s = map(int, value.split(":"))
    return h * 3600 + m * 60 + s


def _bus_routes(
    feed: ZipFile, labels: set[str] | None, agency: str | None,
) -> tuple[dict[str, tuple[str, str]], set[str]]:
    operators = {}
    for row in _rows(feed, "agency", "agency_name", optional=True):
        key = row.get("agency_id", "")
        if key in operators:
            raise FeedError(f"Duplicate agency_id {key!r}")
        operators[key] = row["agency_name"]

    buses = {}
    seen = set()
    for row in _rows(feed, "routes", "route_id route_type"):
        key, kind = row["route_id"], row["route_type"]
        if key in seen or not re.fullmatch(r"[0-9]{1,5}", kind):
            raise FeedError(f"Duplicate route_id or invalid route_type for {key!r}")
        seen.add(key)
        if int(kind) != 3 and not 700 <= int(kind) <= 799:
            continue
        operator = row.get("agency_id") or (next(iter(operators)) if len(operators) == 1 else "")
        if operators and operator not in operators:
            raise FeedError(f"Unknown agency for bus route {key!r}")
        name = operators.get(operator, operator)
        if agency is not None and agency != operator and agency.casefold() != name.casefold():
            continue
        label = row.get("route_short_name") or row.get("route_long_name")
        if not label:
            raise FeedError(f"No public name for bus route {key!r}")
        if labels is None or label in labels:
            buses[key] = label, name
    return buses, seen


def _stops(feed: ZipFile, non_platforms: set[str]) -> dict[str, tuple[str, str, float | None, float | None]]:
    places = {}
    parents = {}
    for row in _rows(feed, "stops", "stop_id"):
        key = row["stop_id"]
        if key in places:
            raise FeedError(f"Duplicate stop_id {key!r}")
        if row.get("location_type", "") not in ("", "0"):
            non_platforms.add(key)
        lat, lon = row.get("stop_lat"), row.get("stop_lon")
        if lat or lon:
            try:
                lat, lon = float(lat or ""), float(lon or "")
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
            except ValueError as exc:
                raise FeedError(f"Invalid coordinates at stop {key!r}") from exc
        else:
            lat = lon = None
        places[key] = key, row.get("stop_name", ""), lat, lon
        if row.get("parent_station") and row.get("location_type", "") in ("", "0"):
            parents[key] = row["parent_station"]
    for key, parent in parents.items():
        if parent not in places or parent in parents:
            raise FeedError(f"Invalid parent_station {parent!r} for {key!r}")
        _, name, lat, lon = places[parent]
        _, child_name, child_lat, child_lon = places[key]
        if lat is None:
            lat, lon = child_lat, child_lon
        places[key] = parent, name or child_name, lat, lon
    return places


def _regular(value: str) -> bool:
    if value not in ("", "0", "1", "2", "3"):
        raise FeedError(f"Invalid pickup or drop-off type {value!r}")
    # Prearranged or driver-dependent stops are not regular boarding options.
    return value in ("", "0")


def _calls(
    feed: ZipFile, trips: Collection[str], known_trips: set[str], non_platforms: set[str],
) -> dict[str, list[tuple[int, StopCall]]]:
    places = _stops(feed, non_platforms)
    calls = defaultdict(list)
    for row in _rows(feed, "stop_times", "trip_id stop_sequence", selected_trips=trips, known_trips=known_trips):
        trip = row["trip_id"]
        point = row.get("stop_id")
        if not point or row.get("start_pickup_drop_off_window") or row.get("end_pickup_drop_off_window"):
            raise FeedError(f"Missing stop_id or unsupported on-demand service on trip {trip!r}")
        if point not in places or not places[point][1]:
            raise FeedError(f"Unknown or unnamed stop {point!r} on trip {trip!r}")
        seq = row["stop_sequence"]
        if not re.fullmatch(r"[0-9]{1,10}", seq):
            raise FeedError(f"Invalid stop_sequence {seq!r} on trip {trip!r}")
        stop_id, name, lat, lon = places[point]
        arrival, departure = _seconds(row.get("arrival_time", "")), _seconds(row.get("departure_time", ""))
        marker = row.get("timepoint", "")
        if marker not in ("", "0", "1") or (marker == "1" and None in (arrival, departure)):
            raise FeedError(f"Invalid timepoint on trip {trip!r} at {point!r}")
        call = StopCall(
            stop_id, name, arrival, departure, lat, lon,
            _regular(row.get("pickup_type", "")), _regular(row.get("drop_off_type", "")),
            marker != "0" and (arrival is not None or departure is not None),
            point if point != stop_id else None,
        )
        calls[trip].append((int(seq), call))
    return calls


def _ordered(trip: str, calls: list[tuple[int, StopCall]]) -> tuple[StopCall, ...]:
    calls.sort(key=lambda pair: pair[0])
    if len(calls) < 2 or calls[0][1].departure is None or calls[-1][1].arrival is None:
        raise FeedError(f"Incomplete stops or missing endpoint times on trip {trip!r}")
    previous, clock = -1, -1
    for sequence, call in calls:
        if sequence == previous:
            raise FeedError(f"Duplicate stop_sequence {sequence} on trip {trip!r}")
        previous = sequence
        for time in (call.arrival, call.departure):
            if time is not None:
                if time < clock:
                    raise FeedError(f"Decreasing stop times on trip {trip!r} at {call.name!r}")
                clock = time
    return tuple(call for _, call in calls)


def read_feed(
    path: str | Path, dates: set[date], routes: set[str] | None = None, *,
    agency: str | None = None, optional_dates: set[date] | None = None,
    metadata: FeedInfo | None = None, through: dict[date, list[Link]] | None = None,
) -> dict[date, list[Journey]]:
    """Read bus trips by service day and optional public route labels and operator name/ID.

    An in-range day with no matching service has an empty list. Out-of-range
    optional dates are omitted. An out-of-range required date or an unsupported
    active trip raises FeedError. Optional metadata receives only the declared
    feed_info fields from this same read, with absent fields set to None.
    Pass an empty through dictionary to collect dated in-seat transfer evidence.
    """
    optional_dates = optional_dates or set()
    if not dates or any(type(day) is not date for day in dates | optional_dates):
        raise FeedError("Provide at least one service date as a datetime.date")
    try:
        with ZipFile(path) as feed:
            if through is not None:
                through.clear()
            collect = through is not None and "transfers.txt" in feed.namelist()
            active, raw_routes = {}, {}
            info = FeedInfo()
            services, days = _calendar(feed, dates, optional_dates, info)
            if metadata is not None:
                metadata.version, metadata.start, metadata.end = info.version, info.start, info.end
            result: dict[date, list[Journey]] = {d: [] for d in days}
            buses, known_routes = _bus_routes(feed, routes, agency)
            trips = {}
            seen = set()
            for row in _rows(feed, "trips", "route_id service_id trip_id"):
                trip, service = row["trip_id"], row["service_id"]
                if trip in seen:
                    raise FeedError(f"Duplicate trip_id {trip!r}")
                seen.add(trip)
                if row["route_id"] not in known_routes:
                    raise FeedError(f"Unknown route_id on trip {trip!r}")
                if collect and service in services:
                    active[trip] = services[service]
                if row["route_id"] not in buses:
                    continue
                if service not in services:
                    raise FeedError(f"Unknown service_id on trip {trip!r}")
                if services[service]:
                    direction = row.get("direction_id", "")
                    if direction not in ("", "0", "1"):
                        raise FeedError(f"Invalid direction_id on trip {trip!r}")
                    label, operator = buses[row["route_id"]]
                    trips[trip] = label, operator, direction, row.get("trip_headsign", ""), service
                    if collect:
                        raw_routes[trip] = row["route_id"]
            if not trips:
                return result
            for row in _rows(feed, "frequencies", "trip_id", optional=True, selected_trips=trips, known_trips=seen):
                raise FeedError(f"Unsupported frequency-based trip {row['trip_id']!r} in frequencies.txt")

            non_platforms = set()
            calls = _calls(feed, trips, seen, non_platforms)
            for trip, (label, operator, direction, headsign, service) in trips.items():
                journey = Journey(trip, label, direction, headsign, _ordered(trip, calls.pop(trip, [])), operator)
                for day in services[service]:
                    result[day].append(journey)
            if collect and through is not None:
                through.update(resolve(_rows(feed, "transfers", ""), result, raw_routes, active, non_platforms))
            return result
    except (OSError, EOFError, BadZipFile, RuntimeError, UnicodeError, csv.Error, zlib.error) as exc:
        raise FeedError(f"Cannot read GTFS ZIP {Path(path).name!r}: {exc}") from exc
