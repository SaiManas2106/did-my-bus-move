"""Pairing and report behaviour for synthetic services only."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import timedelta
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.__main__ import main
from engine.gtfs import FeedError, Journey, StopCall
from engine.match import match
from engine.report import compare_feeds
from validation.challenge.fixtures import BEFORE, AFTER, make_feeds


def trip(identifier, minutes=0):
    start = (360 + minutes) * 60
    calls = tuple(StopCall(name, name, start + i * 600, start + i * 600, 56, 15 + i / 100)
                  for i, name in enumerate(("Hill", "Park", "Sea")))
    return Journey(identifier, "9", "0", "Sea", calls, "Test")


class MatchingTests(unittest.TestCase):
    def test_order_and_reused_trip_ids_cannot_steer_pairing(self):
        old = [trip("a"), trip("b", 20)]
        new = [trip("b", -3), trip("c", 9), trip("a", 21)]
        for left in permutations(old):
            for right in permutations(new):
                rows = match(list(left), list(right))
                self.assertEqual([(r.kind, r.before and r.before.trip_id, r.after and r.after.trip_id)
                                  for r in rows], [("earlier", "a", "b"), ("added", None, "c"), ("later", "b", "a")])

    def test_conflicting_identity_or_large_shift_requires_review(self):
        a = trip("a")
        x, y, z = a.stops
        for b in (replace(a, direction="1"), replace(a, agency="Other"),
                  replace(a, stops=(x, replace(y, lat=57), z)), trip("b", 31), trip("b", 95)):
            with self.subTest(candidate=b):
                rows = match([a], [b])
                self.assertEqual([r.kind for r in rows], ["review", "review"])
                self.assertTrue(all(r.alternatives for r in rows))
        self.assertEqual(match([a], [trip("b", 30)])[0].kind, "later")
        distant = trip("c", 31)
        shortened = replace(distant, stops=distant.stops[::2])
        self.assertEqual([r.kind for r in match([a], [shortened])], ["review", "review"])

    def test_unresolved_ties_in_either_direction_and_duplicates(self):
        for offset in (0, 10):
            two = [trip("a"), trip("b", offset)]
            one = [trip("c", 5)]
            for old, new in ((two, one), (one, two)):
                rows = match(old, new)
                self.assertEqual([r.kind for r in rows], ["review"] * 3)
                self.assertEqual(sum(r.reason == "duplicate" for r in rows), 2 if not offset else 0)
                self.assertIn(("a", "b"), [r.alternatives for r in rows])

    def test_intermediate_time_access_and_path_changes(self):
        a = trip("a")
        x, y, z = a.stops
        for stops, kind in (
            ((x, replace(y, departure=y.departure + 60), z), "changed"),
            ((x, replace(y, pickup=False), z), "stop_pattern"),
            ((x, z), "stop_pattern"),
            ((replace(x, exact=False), y, z), "review"),
        ):
            rows = match([a], [replace(a, stops=stops)])
            self.assertEqual([r.kind for r in rows], [kind] * (2 if kind == "review" else 1))

    def test_arrival_shift_cannot_be_hidden_by_equal_departures(self):
        x, y, z = trip("a").stops
        late = z.departure + 2400
        left = replace(trip("a"), stops=(x, y, replace(z, departure=late)))
        right = replace(trip("b"), stops=(x, y, replace(z, arrival=late, departure=late)))
        self.assertEqual([r.kind for r in match([left], [right])], ["review", "review"])

    def test_large_duplicate_group_has_bounded_alternatives(self):
        rows = match([trip(str(n)) for n in range(150)], [trip(str(n)) for n in range(150)])
        self.assertEqual(len(rows), 300)
        self.assertTrue(all(r.kind == "review" and len(r.alternatives) <= 5 for r in rows))


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.old, self.new = make_feeds(Path(tmp.name))

    def test_same_day_is_valid_but_mismatched_days_and_duplicates_fail(self):
        result = compare_feeds(self.old, self.old, [(BEFORE, BEFORE)], routes={"21"})
        self.assertEqual(result["counts"], {"unchanged": 1})
        self.assertEqual(result["hashes"][0], result["hashes"][1])
        for pairs in ([], [(BEFORE, AFTER)] * 2, [(AFTER, BEFORE)], [(BEFORE, AFTER + timedelta(days=1))]):
            with self.subTest(pairs=pairs), self.assertRaises(FeedError):
                compare_feeds(self.old, self.new, pairs)

    def test_day_missing_in_one_snapshot_of_a_shared_line(self):
        anchor, other = trip("a"), replace(trip("b"), route="10")
        for start, end in (([anchor], [anchor, other]), ([anchor, other], [anchor])):
            feeds = [{BEFORE: start, AFTER: [anchor, other]}, {BEFORE: [anchor, other], AFTER: end}]
            with patch("engine.report.read_feed", side_effect=feeds):
                report = compare_feeds(self.old, self.new, [(BEFORE, AFTER)])
            self.assertEqual(report["counts"], {"review": 1, "unchanged": 1})
            self.assertEqual(next(r for r in report["rows"] if r["route"] == "10")["reason"], "coverage_gap")

    def test_boarding_filter_reclassifies_at_the_requested_stop(self):
        a = trip("a")
        x, y, z = a.stops
        for calls, kind in (
            ((x, replace(y, departure=y.departure + 60), z), "later"),
            ((x, replace(y, pickup=False), z), "review"),
            ((x, replace(y, exact=False), z), "review"),
            ((x, z), "review"),
            ((x, y, y, z), "review"),
        ):
            feeds = [{BEFORE: [a]}, {AFTER: [replace(a, stops=calls)]}]
            with patch("engine.report.read_feed", side_effect=feeds):
                result = compare_feeds(self.old, self.new, [(BEFORE, AFTER)], board=" pARK ")
            self.assertEqual(result["counts"], {kind: 1})
            if kind == "later":
                row, = result["rows"]
                self.assertEqual(row["before"]["from"], "Park")
                self.assertEqual(row["after"]["time"] - row["before"]["time"], 60)

    def test_same_day_disagreement_and_partial_date_coverage(self):
        anchor, other = trip("a"), replace(trip("b"), route="10")
        for end in (BEFORE, AFTER):
            feeds = [{BEFORE: [anchor]}, {BEFORE: [anchor, other], end: [anchor, other]}]
            with patch("engine.report.read_feed", side_effect=feeds):
                result = compare_feeds(self.old, self.new, [(BEFORE, end)])
            self.assertEqual(result["counts"], {"review": 1, "unchanged": 1})

    def test_cli_writes_utf8_and_bad_input_preserves_previous_report(self):
        output = self.old.with_name("result.json")
        args = ["engine", str(self.old), str(self.new), "--output", str(output), "--pair", str(BEFORE), str(AFTER)]
        with patch("sys.argv", args + ["--route", "26", "--board", "Havsö, torget"]), redirect_stdout(StringIO()):
            main()
        original = output.read_bytes()
        self.assertIn("Havsö, torget", original.decode("utf-8"))
        self.assertEqual(json.loads(original)["counts"], {"later": 1, "unchanged": 1})
        damaged = self.old.with_name("invalid.zip")
        damaged.write_bytes(b"bad")
        for bad in (args[:-1] + ["invalid-date"], args + ["--route", "missing"], args + ["--board", "torget"],
                    args + ["--route", "22"], [args[0], str(damaged), *args[2:]]):
            with self.subTest(args=bad), patch("sys.argv", bad), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    main()
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(output.read_bytes(), original)
