"""Keep cross-operator schedule evidence distinct from eligible boarding results."""
from copy import deepcopy
from dataclasses import replace
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from zipfile import ZipFile

from engine.gtfs import read_feed
from validation.holiday26.assisted import rows
from .external import (AGENCY, DAYS, HERE, IDS, ROUTE, SLICES, edition, matching, operator,
                       reconcile, review, validate)
from .predict import grids, select


class External(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editions = {s: edition(s) for s in SLICES}
        cls.service = cls.editions["20261212"][DAYS[0]]
        cls.questions = select(grids())[0][-1]["questions"]
        cls.first = cls.questions[0]
        cls.trip = matching(cls.service, cls.first)["tripId"]

    def test_only_exact_external_matches_and_no_automatic_credit(self):
        evidence = review()
        self.assertEqual(len(evidence), 69)
        self.assertTrue(all(c["agency"] == AGENCY and c["routeType"] == "1501" for c in evidence))
        exact = [r for r in evidence if r["answer"] == "same"]
        self.assertEqual((len(exact), len({r["tripId"] for r in exact})), (65, 17))
        printed = {q["id"]: q for q in json.loads((HERE / "result.json").read_bytes())["groups"][-1]["cases"]}
        self.assertEqual(set(printed), {r["id"] for r in evidence})
        self.assertTrue(all(printed[r["id"]]["retained"] is True and
                            printed[r["id"]]["time"] == r["archiveTime"] for r in exact))
        self.assertTrue(all(q["answer"] == q["trial"] == "held" for q in printed.values()))
        for stamp in SLICES:
            buses = read_feed(HERE / "external" / f"line562-{stamp}.zip", set(DAYS),
                              routes={"562"}, agency=AGENCY)
            self.assertTrue(all(buses[d] == [] for d in DAYS))

    def test_one_minute_is_a_dispute_even_with_identical_archives(self):
        evidence = review()
        conflicts = [r for r in evidence if r["answer"] == "held"]
        self.assertEqual({r["tripId"] for r in conflicts}, {"121120000397143060"})
        self.assertEqual([(r["id"], r["archiveTime"]) for r in conflicts],
                         [("D1950", "17:25"), ("D1967", "17:34"), ("D1984", "17:43"), ("D2002", "17:54")])
        self.assertEqual([(r["originId"], r["destinationId"]) for r in conflicts], list(zip(IDS, IDS[1:])))

    def test_route_number_alone_cannot_choose_agency_or_change_mode(self):
        with ZipFile(HERE / "external/line562-20261212.zip") as source:
            agencies = {r["agency_id"]: r["agency_name"] for r in rows(source, "agency")}
            routes = list(rows(source, "routes"))
        operator(routes[::-1], agencies)
        for key, value in [("route_type", "700"), ("agency_id", "258"), ("route_id", "other")]:
            with self.assertRaises(ValueError):
                operator([{**r, key: value} if r["route_id"] == ROUTE else r for r in routes], agencies)
        with self.assertRaises(ValueError):
            operator(routes, {**agencies, "276": "Blekingetrafiken"})
        with self.assertRaises(ValueError):
            operator(routes[:-1], agencies)

    def test_malformed_service_is_rejected(self):
        trip = self.service[self.trip]
        for field, value in [("name", "Different"), ("stop_id", "Other"), ("exact", False),
                             ("pickup", False), ("lat", None), ("source_id", "changed"), ("arrival", 0)]:
            changed = (replace(trip[0], **{field: value}), *trip[1:])
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate({**self.service, self.trip: changed})
        with self.assertRaises(ValueError):
            validate({**self.service, self.trip: trip[:1] + trip})
        changed = tuple(replace(s, dropoff=False) if s.stop_id == IDS[1] else s for s in trip)
        with self.assertRaises(ValueError):
            matching({**self.service, self.trip: changed}, self.first)

    def test_direction_duplicates_and_cross_day_changes_cannot_qualify(self):
        reversed_order = dict(reversed(self.service.items()))
        self.assertEqual(matching(self.service, self.first), matching(reversed_order, self.first))
        with self.assertRaises(ValueError):
            matching({**self.service, "duplicate": self.service[self.trip]}, self.first)
        with self.assertRaises(ValueError):
            matching({self.trip: self.service[self.trip][::-1]}, self.first)
        with self.assertRaises(ValueError):
            matching(self.service, {**self.first, "to": "Vilshult"})
        for invalid in ("05:60", "23:00", "04:59", "05:45:00"):
            with self.assertRaisesRegex(ValueError, "control window"):
                matching(self.service, {**self.first, "time": invalid})
        edited = deepcopy(self.editions)
        del edited["20261214"][DAYS[1]][self.trip]
        with self.assertRaises(ValueError):
            reconcile(edited, self.questions)
        with self.assertRaises(ValueError):
            reconcile({"20261212": self.editions["20261212"]}, self.questions)

    def test_damaged_slice_cannot_be_read(self):
        source = (HERE / "EXTERNAL.md").read_text(encoding="utf-8").splitlines()
        for stamp, digest in SLICES.items():
            self.assertTrue(any(f"line562-{stamp}.zip" in row and digest in row for row in source))
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "line562-20261214.zip").write_bytes(b"partial file")
            with self.assertRaisesRegex(ValueError, "extract"):
                edition("20261214", folder)
