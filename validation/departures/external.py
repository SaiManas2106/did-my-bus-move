"""Audit line 562 timetable minutes outside the original operator and bus modes."""
import argparse
from collections import Counter
from datetime import date
import json
import re
from zipfile import ZipFile

from engine.gtfs import _calendar, _calls, _ordered, FeedInfo
from validation.archive.extract import digest
from validation.holiday26.assisted import require, rows
from .predict import HERE, grids, select

SLICES = {
    "20261212": "84054bed9e4ee46b184b7b1bcba97f9c9dde91f2b9f4b76c47be49c64d48ee72",
    "20261214": "abf599956ec6ad5e8b639dcc10842d5e749318da8e80520bfbd91830673bb974",
}
DAYS = (date(2026, 12, 16), date(2027, 1, 13))
AGENCY = "Skånetrafiken"
ROUTE = "121120000293907117-562"
MODE = "1501"
AGENCIES = {"276": AGENCY, "275": "Storstockholms Lokaltrafik", "271": "Länstrafiken Jämtland",
            "252": "Sörmlandstrafiken", "74": "SJ"}
STOPS = {
    "Älmhult station": ("740000045", "Älmhult station", 56.551427, 14.136985),
    "Loshult Kyrkan": ("740014744", "Loshult Kyrkan", 56.501361, 14.115814),
    "Hökön Ljungbacken": ("740022979", "Hökön Ljungbacken", 56.467747, 14.228882),
    "Lönsboda busstationen": ("740000029", "Lönsboda busstation", 56.396506, 14.320809),
    "Vilshult": ("740001377", "Vilshult", 56.358201, 14.481862),
}
IDS = tuple(stop[0] for stop in STOPS.values())
BRANCHES = Counter({IDS: 9, IDS[::-1]: 8, IDS[:4]: 1, IDS[3::-1]: 1, IDS[3:]: 1, IDS[:2:-1]: 1})


def operator(routes, agencies):
    require(len(routes) == 5 and len({r["route_id"] for r in routes}) == 5
            and all(r["route_short_name"] == "562" for r in routes)
            and {r["agency_id"] for r in routes} == set(agencies)
            and agencies == AGENCIES, "Unexpected line 562 candidates")
    require([(r["agency_id"], r["route_type"]) for r in routes if r["route_id"] == ROUTE] == [("276", MODE)]
            and agencies["276"] == AGENCY, "Different agency or mode")


def validate(service):
    require(len(service) == 21 and sum(map(len, service.values())) == 768, "Incomplete line 562")
    branches = Counter()
    for stops in service.values():
        require(len(set(s.stop_id for s in stops)) == len(stops), "Repeated station")
        branches[tuple(s.stop_id for s in stops if s.stop_id in IDS)] += 1
        for i, stop in enumerate(stops):
            require(stop.exact and stop.departure is not None and stop.arrival == stop.departure
                    and stop.departure % 60 == 0 and stop.pickup == (i < len(stops)-1)
                    and stop.dropoff == (i > 0), "Uncertain time or access")
            for sid, name, lat, lon in STOPS.values():
                require((sid == stop.stop_id) == (name == stop.name), "Station name mismatch")
                if sid == stop.stop_id:
                    require((lat, lon) == (stop.lat, stop.lon) and stop.source_id is None,
                            "Station location or platform changed")
    require(branches == BRANCHES, "Unexpected stop order or branch")


def edition(stamp, folder=HERE / "external"):
    path = folder / f"line562-{stamp}.zip"
    require(digest(path) == SLICES[stamp], "Unexpected line 562 extract")
    with ZipFile(path) as source:
        agencies = {r["agency_id"]: r["agency_name"] for r in rows(source, "agency")}
        operator(list(rows(source, "routes")), agencies)
        # Reuse calendar and call validation only. The bus classifier correctly
        # excludes type 1501. No type conversion or passenger report is made.
        info = FeedInfo()
        calendar, days = _calendar(source, set(DAYS), set(), info)
        require(tuple(days) == DAYS and info.version == date.fromisoformat(stamp).isoformat(),
                "Wrong dates or release")
        trips = {t["trip_id"]: t for t in rows(source, "trips")}
        calls = _calls(source, set(trips), set(trips), set())
        require(set(calls) == set(trips), "Trips with missing calls")
        records = {day: {} for day in DAYS}
        for key, trip in trips.items():
            stops = _ordered(key, calls[key])
            if trip["route_id"] != ROUTE:
                require(all(s.stop_id not in IDS for s in stops), "Station shared by competing 562")
                continue
            for day in calendar[trip["service_id"]]:
                records[day][key] = stops
        for service in records.values():
            validate(service)
        return records


def matching(service, question):
    a, b = (STOPS[question[key]][0] for key in ("from", "to"))
    require(abs(IDS.index(a) - IDS.index(b)) == 1, "Unselected station pair")
    time = question["time"]
    require(re.fullmatch(r"(?:0[5-9]|1[0-9]|2[0-2]):[0-5][0-9]", time), "Outside the control window")
    at = int(time[:2]) * 3600 + int(time[3:]) * 60
    hits, adjacent = [], []
    for trip, calls in service.items():
        ids = [s.stop_id for s in calls]
        if a not in ids or b not in ids:
            continue
        i, j = ids.index(a), ids.index(b)
        minute = calls[i].departure
        if i < j and minute in (at, at + 60):
            require(calls[i].pickup and calls[j].dropoff and calls[i].exact and calls[j].exact
                    and calls[j].arrival > minute, "Restricted or uncertain boarding")
            (hits if minute == at else adjacent).append(trip)
    if hits:
        require(len(hits) == 1, "Ambiguous ordered minute")
        trip, answer, clock = hits[0], "same", time
        reason = "Matching Skånetrafiken timetable minute outside the bus checker’s scope."
    else:
        # A nearby record may explain a discrepancy. It can never confirm an
        # original departure or support a warning that the departure moved.
        require(len(adjacent) == 1, "No unique adjacent record to explain the discrepancy")
        trip, answer = adjacent[0], "held"
        clock = f"{(at + 60) // 3600:02}:{(at + 60) // 60 % 60:02}"
        reason = "Both Skånetrafiken extracts show a minute later than print on both days."
    return dict(id=question["id"], answer=answer, agency=AGENCY, routeType=MODE,
                tripId=trip, originId=a, destinationId=b, archiveTime=clock, reason=reason)


def reconcile(editions, questions):
    require(set(editions) == set(SLICES) and all(set(e) == set(DAYS) for e in editions.values()),
            "Missing a release or day")
    baseline = editions["20261212"][DAYS[0]]
    require(all(service == baseline for e in editions.values() for service in e.values()),
            "Line 562 schedules differ")
    return [matching(baseline, q) for q in questions]


def review():
    # Build inputs from the dated earlier columns only. The parent comparison
    # scores these results separately against the published later reading.
    group, = (g for g in select(grids())[0] if g["route"] == "562")
    questions = group["questions"]
    require(group["dates"] == [d.isoformat() for d in DAYS] and len(questions) == 69
            and len({q["id"] for q in questions}) == 69
            and len({(q["from"], q["to"], q["time"]) for q in questions}) == 69, "Changed controls")
    retest = json.loads((HERE / "retest.json").read_bytes())
    original = [c["id"] for c in retest["cases"] if c["reason"] == "outsideAgency"
                and c["guarded"] == c["answer"] == "held"]
    require(original == [q["id"] for q in questions], "Different external hold set")
    return reconcile({stamp: edition(stamp) for stamp in SLICES}, questions)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", required=True)
    cli.parse_args()
    evidence = review()
    exact = [r for r in evidence if r["answer"] == "same"]
    print(f"Matched {len(exact)} external minutes on {len({r['tripId'] for r in exact})} trips. "
          f"Held {len(evidence)-len(exact)} discrepancies. "
          "All 69 remain outside the bus checker. No passenger advice.")
