"""Cross-check the frozen study directly against dated GTFS records, without the checker."""
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

HERE = Path(__file__).parent
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# Candidates for investigating unresolved names only. Never used for a scored decision.
CANDIDATES = {
    "Nogersunds hamn": ("740001257", "Nogersund hamn"),
    "Norra Kämpaslätten": ("740078425", "Norra Kämpaslätten Sölvesborg"),
    "Ljungaviken": ("740059489", "Sölvesborg Ljungaviken"),
}


def seconds(stamp):
    h, m, s = map(int, stamp.split(":"))
    return h * 3600 + m * 60 + s


class Archive:
    def __init__(self, path, digest):
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected timetable extract")
        with ZipFile(path) as source:
            def rows(table):
                with io.TextIOWrapper(source.open(table + ".txt"), encoding="utf-8-sig") as file:
                    yield from csv.DictReader(file)

            agencies = {r["agency_id"] for r in rows("agency") if r["agency_name"] == "Blekingetrafiken"}
            routes = {r["route_id"]: r["route_short_name"] for r in rows("routes") if r["agency_id"] in agencies}
            self.names = {r["stop_id"]: r["stop_name"] for r in rows("stops")}
            self.trips = {r["trip_id"]: (routes[r["route_id"]], r["service_id"]) for r in rows("trips")}
            # Both extracts enumerate actual service additions, with no recurring weekdays.
            if any(r[d] != "0" for r in rows("calendar") for d in DAYS):
                raise ValueError("Recheck recurring service")
            self.active = defaultdict(set)
            for r in rows("calendar_dates"):
                if r["exception_type"] != "1":
                    raise ValueError("Recheck calendar removals")
                self.active[r["date"]].add(r["service_id"])
            self.calls = defaultdict(list)
            for r in rows("stop_times"):
                self.calls[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"],
                    seconds(r["arrival_time"]), seconds(r["departure_time"]),
                    r["pickup_type"] == "0", r["drop_off_type"] == "0"))
            for calls in self.calls.values():
                calls.sort()

    def dated(self, day):
        services = self.active[day.replace("-", "")]
        lines = defaultdict(dict)
        for trip, (route, service) in self.trips.items():
            if service in services:
                lines[route][trip] = self.calls[trip]
        return lines


def direct(trips, start, end):
    times = defaultdict(list)
    for trip, calls in trips.items():
        a = [c for c in calls if c[1] == start]
        b = [c for c in calls if c[1] == end]
        if len(a) == len(b) == 1 and a[0][0] < b[0][0] and a[0][4] and b[0][5] and a[0][3] < b[0][2]:
            times[a[0][3]].append(trip)
    return times


class RawArchives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        study = json.loads((HERE / "result.json").read_bytes())
        cls.files = [Archive(HERE / "fixtures" / f"blekinge-{s}.zip", study["fixtures"][s])
                     for s in ("20261125", "20261209")]
        cls.groups = [study["holdout" + k] for k in ("Weekday", "Eve", "January", "Control")]

    def test_decisions_and_open_questions(self):
        counts, names = Counter(), Counter()
        for group in self.groups:
            old, new = [f.dated(d) for f, d in zip(self.files, group["dates"], strict=True)]
            for c in group["cases"]:
                with self.subTest(case=c["id"]):
                    route, reason = c["route"], c["reason"]
                    counts[reason] += 1
                    at = seconds(c["before"] + ":00")
                    ids = []
                    for key in ("from", "to"):
                        name = c[key]
                        if name in CANDIDATES:
                            self.assertEqual(reason, "unknown_stop")
                            names[name] += 1
                            code, name = CANDIDATES[name]
                        else:
                            code, = [k for k, v in self.files[0].names.items() if v.casefold() == name.casefold()]
                        for f in self.files:
                            self.assertEqual(f.names[code].casefold(), name.casefold())
                        ids.append(code)
                    before, after = [direct(day[route], *ids) for day in (old, new)]
                    if reason == "unavailable":
                        self.assertTrue(c["retained"])
                        self.assertNotIn(at, before)
                        self.assertNotIn(at, after)
                        continue
                    if reason == "partial" and c["from"] == "Asarum kyrka":
                        self.assertFalse(before or after)
                        self.assertTrue(direct(old[route], ids[0], "740011106")[at])
                        continue
                    self.assertEqual(len(before[at]), 1)
                    self.assertEqual(len(after.get(at, [])), int(c["retained"]))
                    if reason == "unknown_stop":
                        continue
                    self.assertEqual(ids, [c["originId"], c["destinationId"]])
                    self.assertEqual(before[at], [c["oldId"]])
                    if reason == "partial":
                        self.assertEqual(c["id"], "H226")
                        self.assertEqual(sum(call[1] == ids[0] and call[3] == at and call[4]
                                             for trip in old[route].values() for call in trip), 2)
                    elif reason == "retained":
                        self.assertEqual(c["decision"], "quiet")
                        self.assertEqual(after[at], [c["newId"]])
                    else:
                        self.assertNotIn(at, after)
                        self.assertTrue(after)
                        self.assertEqual(min(abs(t - at) for t in after) <= 7200, reason == "absent")
                        self.assertEqual(c["decision"], "warn" if reason == "absent" else "held")
        self.assertEqual(counts, {"absent": 224, "retained": 75, "unknown_stop": 47,
                                  "no_nearby": 6, "unavailable": 3, "partial": 33})
        self.assertEqual(names, {"Nogersunds hamn": 31, "Norra Kämpaslätten": 10, "Ljungaviken": 6})

    def test_same_minute_handoffs_are_not_proof_of_staying_aboard(self):
        for f, day, expected in zip(self.files, self.groups[2]["dates"], (32, 16), strict=True):
            trips = f.dated(day)["2"]
            incoming = [t for t in trips.values() if t[-1][1] == "740011106" and
                        any(c[1] == "740010042" and c[4] for c in t)]
            self.assertEqual(len(incoming), expected)
            for t in incoming:
                at = t[-1][2]
                onward, = [u for u in trips.values() if u[0][1] == t[-1][1] and u[0][3] == at]
                destination, = [c for c in onward if c[1] == "740011108" and c[5]]
                self.assertIn(destination[2] - at, (240, 300))
                self.assertTrue(any(c[0] > destination[0] and c[1] == t[-1][1] for c in onward))
