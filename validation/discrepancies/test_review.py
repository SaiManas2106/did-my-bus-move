"""Independently verify service dates and keep the case audit fail-closed."""
from collections import Counter
from copy import deepcopy
import csv
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from validation.discrepancies import __main__ as review
from validation.discrepancies.rebuild import ORIGINALS


def rows(z, file):
    with io.TextIOWrapper(z.open(file + ".txt"), encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((review.HERE / "result.json").read_bytes())
        cls.cases = cls.report["cases"]
        cls.by_id = {c["id"]: c for c in cls.cases}
        cls.july = review.edition("20260730", "2026-07-31")
        cls.regular = review.edition("20261119", "2026-11-20")
        cls.first = review.locked(review.HERE.parent / "north/retest.json", review.NORTH)
        cls.n13 = next(c for c in cls.first["northChange"]["cases"] if c["id"] == "N13")
        cls.z18 = next(c for c in cls.first["northControl"]["cases"] if c["id"] == "Z18")

    def test_complete_replay_sources_and_decisions(self):
        self.assertEqual(self.report, review.evaluate())
        self.assertEqual(self.report["format"], "discrepancies/1")
        self.assertEqual(set(ORIGINALS), set(review.FILES))
        self.assertEqual(Counter(c["kind"] for c in self.cases), {"boundary": 5, "column": 2, "branch": 1})
        self.assertEqual(Counter(c["deltaMinutes"] for c in self.cases), {1: 5, -1: 2, 7: 1})
        self.assertEqual(sum(len(c["editions"]) for c in self.cases), 25)
        for c in self.cases:
            self.assertEqual(c["decision"], "missing")
            self.assertEqual(c["deltaMinutes"], review.minutes(c["archived"]) - review.minutes(c["printed"]))
            for field in ("cityUrl", "gridUrl", "accessibleUrl"):
                self.assertRegex(c[field], r"^https://www\.blekingetrafiken\.se/.+\.pdf#page=[1-9][0-9]*$")
            self.assertEqual(c["cityRole"], "arrival" if c["kind"] == "column" else "departure")

    def test_original_trip_ids_service_exceptions_and_real_access_flags(self):
        for stamp, day in {**review.JULY, **review.REGULAR}.items():
            with ZipFile(review.HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                trips = rows(z, "trips")
                ids = {t["trip_id"]: t["service_id"] for t in trips}
                self.assertEqual(len(ids), len(trips))
                calendar = rows(z, "calendar_dates")
                active = {r["service_id"] for r in calendar
                          if r["date"] == day.replace("-", "") and r["exception_type"] == "1"}
                calls = rows(z, "stop_times")
                self.assertNotIn("timepoint", calls[0])
                self.assertNotIn("block_id", trips[0])
                self.assertNotIn("transfers.txt", z.namelist())
                self.assertEqual(len({(r["trip_id"], int(r["stop_sequence"])) for r in calls}), len(calls))
                at = {(r["trip_id"], r["stop_id"]): r for r in calls}
            seen = set()
            for c in self.cases:
                for r in c["editions"]:
                    if r["edition"].replace("-", "") != stamp:
                        continue
                    self.assertEqual(r["date"], day)
                    for key in ("incomingTrip", "trip", "otherTrip", "otherIncomingTrip"):
                        if r.get(key):
                            self.assertIn(ids[r[key]], active)
                    incoming = at[r["incomingTrip"], review.RODEBY]
                    self.assertEqual((incoming["pickup_type"], incoming["drop_off_type"]), ("1", "0"))
                    self.assertEqual(incoming["arrival_time"], r["incomingArrival"] + ":00")
                    start, end = at[r["trip"], c["originId"]], at[r["trip"], c["destinationId"]]
                    self.assertLess(int(start["stop_sequence"]), int(end["stop_sequence"]))
                    self.assertEqual((start["pickup_type"], end["drop_off_type"]), ("0", "0"))
                    self.assertEqual(start["departure_time"], r["archived"] + ":00")
                    self.assertEqual(end["arrival_time"], r["archivedDestination"] + ":00")
                    seen.add(c["id"])
            self.assertEqual(len(seen), 7 if stamp in review.JULY else 1)

    def test_five_boundary_differences_and_contrary_example(self):
        for code in ("N13", "N14", "N15", "N17", "N18"):
            c = self.by_id[code]
            self.assertEqual(c["incomingArrival"], c["printed"])
            self.assertEqual(c["regionalDeparture"], c["archived"])
            self.assertEqual(c["printedDestination"], c["archivedDestination"])
        control = self.report["control"]
        self.assertEqual(control["incomingArrival"], "16:27")
        self.assertEqual(control["regionalDeparture"], control["printed"])
        self.assertEqual(control["printed"], "16:28")

    def test_parallel_branches_stay_separate(self):
        c = self.by_id["Z18"]
        self.assertEqual((c["printed"], c["archived"], c["archivedDestination"]), ("17:03", "17:10", "17:21"))
        self.assertEqual({e["date"] for e in c["editions"]}, {"2026-11-20", "2026-12-04"})
        for row in c["editions"]:
            self.assertNotEqual(row["otherTrip"], row["trip"])
            self.assertEqual(row["otherCalls"][0]["departure"], "17:10")
            self.assertIn("740023361", {k["id"] for k in row["otherCalls"]})
            self.assertNotIn(review.SPJUTSBYGD, {k["id"] for k in row["otherCalls"]})
            self.assertEqual((row["regionalTerminus"], row["otherTerminus"]), ("Skogsvägen", "Fur sjukhus"))
        self.assertGreater(len({e["trip"] for e in c["editions"]}), 1)

    def test_shared_column_remains_two_questions(self):
        a, b = self.by_id["P19"], self.by_id["P25"]
        self.assertEqual(a["pairedCase"], b["id"])
        self.assertEqual(a["trip"], b["trip"])
        self.assertEqual((a["cityMinute"], a["printedBoundary"]), ("17:37", "17:38"))
        self.assertEqual((a["archivedDestination"], b["archived"]), ("17:44", "17:44"))
        self.assertEqual((b["archivedDestination"], b["printedDestination"]), ("17:52", "17:53"))
        self.assertEqual([p["departure"] for p in a["regionalCalls"]],
                         ["17:37", "17:38", "17:44", "17:52", "17:57"])

    def test_duplicate_trip_wrong_direction_missing_access_and_subminute(self):
        trip = next(t for t in self.july if t.trip_id == self.by_id["N13"]["trip"])
        peers = [t for t in self.july if t.trip_id != trip.trip_id]
        with self.assertRaisesRegex(ValueError, "direct eligible"):
            review.candidates(self.july + [replace(trip, trip_id="different")], self.n13)
        for updates in ({"pickup": False}, {"exact": False}, {"departure": trip.stops[0].departure + 1},
                        {"departure": trip.stops[0].departure - 60}):
            changed = replace(trip, stops=(replace(trip.stops[0], **updates), *trip.stops[1:]))
            with self.assertRaises(ValueError):
                review.candidates([*peers, changed], self.n13)
        for stops in (trip.stops[::-1], (*trip.stops, trip.stops[0])):
            with self.assertRaises(ValueError):
                review.candidates([*peers, replace(trip, stops=stops)], self.n13)

    def test_removed_incoming_or_conflicting_branch_rejects_the_reading(self):
        z = self.by_id["Z18"]
        for key in ("trip", "incomingTrip", "otherTrip", "otherIncomingTrip"):
            altered = [t for t in self.regular if t.trip_id != z[key]]
            with self.assertRaises(ValueError):
                review.observe(altered, self.z18, "20261119", "2026-11-20")
        t = next(t for t in self.regular if t.trip_id == z["incomingTrip"])
        opened = replace(t, stops=(*t.stops[:-1], replace(t.stops[-1], pickup=True)))
        with self.assertRaisesRegex(ValueError, "boarding access"):
            review.observe([opened if r == t else r for r in self.regular], self.z18, "20261119", "2026-11-20")

    def test_missing_cases_and_edition_corruption_fail_closed(self):
        for mutation in (lambda cases: cases.pop(), lambda cases: cases[1]["editions"].pop(0),
                         lambda cases: cases[0].update(decision="warn"),
                         lambda cases: cases[0]["editions"][0].update(date="2026-08-01"),
                         lambda cases: cases[0]["editions"][0].update(trip=cases[1]["editions"][0]["trip"]),
                         lambda cases: cases[-1]["editions"][0].update(trip="unrelated"),
                         lambda cases: cases[0]["editions"][0]["cityCalls"][-1].update(pickup=True),
                         lambda cases: cases[-1].update(pairedCase=None)):
            copy = deepcopy(self.cases)
            mutation(copy)
            with self.assertRaises(ValueError):
                review.verify_combined(copy)

    def test_corrupted_fixture_wrong_date_and_missing_time(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "blekinge-20260730.zip").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                review.verify(folder, {"20260730": review.FILES["20260730"]})
        with self.assertRaisesRegex(ValueError, "calendar"):
            review.edition("20260730", "2026-08-01")
        with self.assertRaises(ValueError):
            review.clock(None)
