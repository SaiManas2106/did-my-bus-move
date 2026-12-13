"""A second, narrow reader for the nine pilot journeys in a filtered GTFS ZIP.

Only positive agreement is useful here. Do not infer a cancellation from absence.
Do not import the comparison engine, the GTFS reader or the calendar resolver.
"""
from collections import defaultdict
import csv
from datetime import date
from io import BytesIO, TextIOWrapper
import re
from unicodedata import normalize
from zipfile import ZipFile

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


def _read(feed, table, fields, optional=False):
    member = table + ".txt"
    if optional and member not in feed.namelist():
        return
    with TextIOWrapper(feed.open(member), encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        names = rows.fieldnames or []
        if not set(fields.split()) <= set(names) or len(set(names)) != len(names) or not all(names):
            raise ValueError(f"Bad columns in {member}")
        for row in rows:
            if None in row or None in row.values() or any(not row[key] for key in fields.split()):
                raise ValueError(f"Incomplete {member} record")
            yield row


def _index(rows, key):
    found = {}
    for row in rows:
        value = row[key]
        if value in found:
            raise ValueError(f"Repeated {key}")
        found[value] = row
    return found


def _day(stamp):
    if not re.fullmatch(r"[0-9]{8}", stamp):
        raise ValueError("Invalid service date")
    return date.fromisoformat(stamp)


def _calendar(feed, wanted, info):
    active = defaultdict(set)
    first, last = date.max, date.min
    base = _index(_read(feed, "calendar", "service_id start_date end_date " + " ".join(DAYS), True),
                  "service_id")
    for service, row in base.items():
        start, end = _day(row["start_date"]), _day(row["end_date"])
        first, last = min(first, start), max(last, end)
        if start > end or any(row[k] not in ("0", "1") for k in DAYS):
            raise ValueError("Invalid weekly service")
        for day in wanted:
            if start <= day <= end and row[DAYS[day.weekday()]] == "1":
                active[service].add(day)
    seen = set()
    for row in _read(feed, "calendar_dates", "service_id date exception_type", True):
        service, day, op = row["service_id"], _day(row["date"]), row["exception_type"]
        if op not in ("1", "2") or (service, day) in seen:
            raise ValueError("Conflicting calendar exception")
        seen.add((service, day))
        if op == "1":
            first, last = min(first, day), max(last, day)
        if day in wanted:
            if op == "1":
                active[service].add(day)
            else:
                active[service].discard(day)
    if first > last:
        raise ValueError("No dates in feed")
    if info.get("feed_start_date"):
        first = _day(info["feed_start_date"])
    if info.get("feed_end_date"):
        last = _day(info["feed_end_date"])
    if first > last:
        raise ValueError("Invalid feed boundaries")
    return active, {d for d in wanted if first <= d <= last}


def _clock(value):
    if not value:
        return None
    if not re.fullmatch(r"[0-9]{1,2}:[0-5][0-9]:[0-5][0-9]", value):
        raise ValueError("Invalid GTFS time")
    hours, minutes, seconds = map(int, value.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _intersects(calls, i, start):
    # Bound unknown and estimated calls by surrounding exact times. Even a
    # one-second overlap with the passenger-facing minute requires review.
    before, after = 0, 360000
    for call in reversed(calls[:i]):
        if call["exact"] and call["dep"] is not None:
            before = call["dep"]
            break
    for call in calls[i+1:]:
        if call["exact"] and call["arr"] is not None:
            after = call["arr"]
            break
    return before < start + 60 and after >= start


def _label(name):
    return normalize("NFC", " ".join(name.split()).casefold())


def _conflicts(stops, expected, name):
    # Similar labels and station relationships can veto a match, never
    # supply one. Keep the original stop IDs and names for positive checks.
    label = _label(name)
    parent = stops.get(expected, {}).get("parent_station", "").strip()
    conflicts = set()
    for key, stop in stops.items():
        if key == expected:
            continue
        station = stop.get("parent_station", "").strip()
        if (key.strip() == expected or station == expected or
                parent and parent in (key.strip(), station) or
                _label(stop["stop_name"]) == label or
                station and _label(stops[station]["stop_name"]) == label):
            conflicts.add(key)
    return conflicts


def _candidate(calls, row, stops, conflicts):
    departure, arrival = _clock(row["departure"]+":00"), _clock(row["arrival"]+":00")
    origins, destinations = [], []
    for i, call in enumerate(calls):
        stop = call["stop_id"]
        if stop in conflicts:
            return "uncertain"
        if stop == row["fromId"]:
            origins.append(i)
        if stop == row["toId"]:
            destinations.append(i)
    for i in origins:
        if i == len(calls)-1:
            continue
        a = calls[i]
        if a["dep"] is None or not a["exact"]:
            if _intersects(calls, i, departure):
                return "nearby"
            continue
        if departure <= a["dep"] < departure+60 and a["dep"] != departure:
            return "nearby"
    if not any(calls[i]["dep"] == departure for i in origins):
        return None
    if len(origins) != 1 or len(destinations) != 1 or destinations[0] <= origins[0]:
        return "uncertain"
    a, b = calls[origins[0]], calls[destinations[0]]
    if any(stops[call["stop_id"]]["stop_name"] != row[key] or
           stops[call["stop_id"]].get("location_type", "") not in ("", "0") or not call["exact"]
           for call, key in [(a, "from"), (b, "to")]):
        return "uncertain"
    if a.get("pickup_type", "") not in ("", "0") or b.get("drop_off_type", "") not in ("", "0"):
        return "uncertain"
    return "match" if b["arr"] == arrival else "uncertain"


def _services(feed, active, covered, pilot, stops):
    operators = _index(_read(feed, "agency", "agency_id agency_name agency_timezone"), "agency_id")
    agency, = [a for a in operators.values() if a["agency_name"] == "Blekingetrafiken"]
    if agency["agency_timezone"] != "Europe/Stockholm":
        raise ValueError("Unexpected local clock")
    routes = _index(_read(feed, "routes", "agency_id route_id route_short_name route_type"), "route_id")
    trips = _index(_read(feed, "trips", "trip_id route_id service_id"), "trip_id")
    selected = {}
    for trip, body in trips.items():
        route = routes[body["route_id"]]
        days = active.get(body["service_id"], set()) & covered
        if days and route["agency_id"] == agency["agency_id"] and (
            route["route_type"] == "3" or 700 <= int(route["route_type"]) <= 799
        ) and any(r["route"] == route["route_short_name"] for r in pilot):
            selected[trip] = (route["route_short_name"], days)
    calls = defaultdict(list)
    for row in _read(feed, "stop_times", "trip_id stop_id stop_sequence"):
        trip = row["trip_id"]
        if trip not in selected:
            continue
        if row.get("timepoint", "") not in ("", "0", "1") or row["stop_id"] not in stops:
            raise ValueError("Unknown call")
        calls[trip].append({**row, "seq": int(row["stop_sequence"]),
                            "exact": row.get("timepoint") != "0",
                            "dep": _clock(row["departure_time"]), "arr": _clock(row["arrival_time"])})
    for trip, (route, days) in selected.items():
        ordered = sorted(calls[trip], key=lambda c: c["seq"])
        if len(ordered) < 2:
            raise ValueError("Incomplete stop sequence")
        previous, stamp = -1, 0
        for call in ordered:
            if call["seq"] <= previous:
                raise ValueError("Duplicated stop sequence")
            previous = call["seq"]
            for event in (call["arr"], call["dep"]):
                if event is not None:
                    if event < stamp:
                        raise ValueError("Decreasing stop times")
                    stamp = event
        yield trip, route, days, ordered


def inspect(payload, version, pilot):
    """Match physical stops and exact seconds without using engine output."""
    with ZipFile(BytesIO(payload)) as feed:
        names = feed.namelist()
        if (len(names) != len(set(names)) or "frequencies.txt" in names or
                sum(f.file_size for f in feed.infolist()) > 32 * 1024**2):
            raise ValueError("Unsupported filtered archive")
        info, = _read(feed, "feed_info", "feed_version")
        if info["feed_version"] != version:
            raise ValueError("Edition mismatch")
        days = [date.fromisoformat(row["date"]) for row in pilot]
        active, covered = _calendar(feed, set(days), info)
        stops = _index(_read(feed, "stops", "stop_id stop_name"), "stop_id")
        endpoints = {(row[side+"Id"], row[side]) for row in pilot for side in ("from", "to")}
        conflicts = {key: _conflicts(stops, *key) for key in endpoints}
        blocked = [conflicts[row["fromId"], row["from"]] | conflicts[row["toId"], row["to"]]
                   for row in pilot]
        evidence = [dict(trips=[], nearby=0, uncertain=False, outside=d not in covered) for d in days]
        for trip, route, service, calls in _services(feed, active, covered, pilot, stops):
            for day, target, result, veto in zip(days, pilot, evidence, blocked, strict=True):
                if route == target["route"] and day in service:
                    kind = _candidate(calls, target, stops, veto)
                    if kind == "match":
                        result["trips"].append(trip)
                    elif kind == "nearby":
                        result["nearby"] += 1
                    elif kind == "uncertain":
                        result["uncertain"] = True
        return evidence
