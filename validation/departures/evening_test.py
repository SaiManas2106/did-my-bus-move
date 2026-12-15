"""Adversarial checks on the retrospective line 5 inventory and minute evidence."""
from collections import Counter
from dataclasses import replace
import unittest

from . import evening as e


def change(trip, pos, **data):
    calls = list(trip.stops)
    calls[pos] = replace(calls[pos], **data)
    return replace(trip, stops=tuple(calls))


class LineFiveReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        groups = e.grids()
        cls.grid = groups[3]
        cls.queries = {q["id"]: q for q in e.select(groups)[0][3]["questions"]}
        days = e.read_feed(e.HERE / "fixtures" / "blekinge-20261212.zip", set(e.DAYS),
                           routes={"5"}, agency=e.AGENCY)
        cls.before, cls.after = [list(days[d]) for d in e.DAYS]

    def evaluate(self, key, *, before=None, after=None, change_id=None):
        q = self.queries[key]
        return e.supported({**q, "id": change_id or key}, e.original_arrival(self.grid, q),
                           self.before if before is None else before, self.after if after is None else after)

    def test_exact_set_both_releases_and_reverse_row_order(self):
        results = e.review()
        self.assertEqual(len({r["id"] for r in results}), 43)
        self.assertEqual(Counter(r["answer"] for r in results), {"changed": 39, "held": 4})
        self.assertEqual({r["id"] for r in results if r["answer"] == "held"},
                         {"D1629", "D1721", "D1829", "D1921"})
        for r in results:
            expected = r["answer"] == "changed"
            self.assertEqual(self.evaluate(r["id"], before=self.before[::-1], after=self.after[::-1]), expected)
            self.assertEqual(self.evaluate(r["id"], change_id="renumbered"), expected)

    def test_clipped_duplicated_or_invalid_service_stops_the_review(self):
        t = self.before[0]
        variants = [replace(t, agency="Other"), replace(t, route="15"), replace(t, headsign="Elsewhere"),
                    change(t, 3, departure=None), change(t, 3, arrival=t.stops[3].arrival + 1),
                    change(t, 3, exact=False), change(t, 3, pickup=False), change(t, 3, dropoff=False),
                    change(t, 3, stop_id="foreign"), change(t, 3, name="Another stop"), self.before[1]]
        for damaged in [self.before[:-1], *(self.before[1:] + [u] for u in variants)]:
            with self.assertRaises(ValueError):
                e.inventory(damaged, e.DAYS[0])

    def test_any_later_call_including_part_of_a_possible_split_blocks_absence(self):
        q = self.queries["D1803"]
        t = next(t for t in self.before if t.stops[0].name == "Varvet"
                 and t.stops[0].departure == e.seconds("14:51"))
        i = next(i for i, s in enumerate(t.stops) if s.name == q["from"])
        self.assertEqual(t.stops[i].departure, e.seconds(q["time"]))
        self.assertTrue(self.evaluate("D1803"))
        self.assertFalse(self.evaluate("D1803", before=[trip for trip in self.before if trip != t]))
        for candidate in [t, replace(t, stops=t.stops[:i+1]),
                          change(t, i, arrival=t.stops[i].arrival-60, departure=t.stops[i].departure+60)]:
            self.assertFalse(self.evaluate("D1803", after=[*self.after, candidate]))

    def test_competing_trip_needs_a_different_terminal_without_a_handoff(self):
        q = self.queries["D1924"]
        candidates = [t for t in self.before if any(s.name == q["from"] and s.departure == e.seconds(q["time"])
                                                    for s in t.stops)]
        self.assertEqual(len(candidates), 2)
        self.assertTrue(self.evaluate("D1924", before=candidates))
        other = next(t for t in candidates if t.stops[-1].name == "Karlskrona centrum")
        self.assertFalse(self.evaluate("D1924", before=[other]))
        onward = replace(other, stops=(other.stops[-1], *other.stops))
        self.assertFalse(self.evaluate("D1924", before=[*candidates, onward]))

    def test_simultaneous_records_require_the_same_segment_and_exact_original_clocks(self):
        for key in ["D1580", "D1732", "D1854", "D1926"]:
            q = self.queries[key]
            hits = [(t, i) for t in self.before for i, s in enumerate(t.stops)
                    if s.name == q["from"] and s.departure == e.seconds(q["time"])]
            self.assertEqual(len(hits), 2)
            (one, i), (two, _) = hits
            j = next(j for j, s in enumerate(one.stops) if s.name == q["to"])
            self.assertTrue(self.evaluate(key, before=[one, two]))
            for wrong in [change(one, i, pickup=False), change(one, j, dropoff=False),
                          change(one, i+1, departure=one.stops[i+1].departure+60),
                          change(one, j, arrival=one.stops[j].arrival+60)]:
                self.assertFalse(self.evaluate(key, before=[wrong, two]))
            with self.assertRaises(ValueError):
                e.original_arrival(self.grid, {**q, "time": "00:00"})
