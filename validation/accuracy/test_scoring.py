"""Exercise the frozen passenger question without reading a feed or the answer key."""

import unittest

from validation.accuracy.scoring import predict


BOARD = "Karlskrona centrum"
ALIGHT = "Nättraby hörnet"
AT = 7 * 3600 + 20 * 60


def trip(identifier, time=AT, *, agency="Blekingetrafiken", direction="0"):
    # The queried stops are intermediate. Boarding is one minute after arrival.
    calls = [
        ["Varvet", time - 540, time - 540, True, False, True],
        [BOARD, time - 60, time, True, False, True],
        ["Bergåsa station", time + 360, time + 360, True, True, True],
        [ALIGHT, time + 960, time + 960, False, True, True],
        ["Skillingenäs", time + 1500, time + 1500, False, True, True],
    ]
    return {
        "id": identifier, "agency": agency, "direction": direction,
        "headsign": calls[-1][0], "from": calls[0][0], "to": calls[-1][0],
        "time": calls[0][2], "arrival": calls[-1][1],
        "stopIds": ["v", "k", "b", "n", "s"], "calls": calls,
    }


def row(kind, old=None, new=None, *, route="5", reason=None, alternatives=()):
    if reason is None:
        reason = {"stop_pattern": "shared_stops", "removed": "unpaired",
                  "added": "unpaired"}.get(kind, "same_stops")
    return {"oldDate": "2026-07-31", "newDate": "2026-08-14", "route": route,
            "kind": kind, "reason": reason, "alternatives": list(alternatives),
            "before": old, "after": new}


def score(*rows, before="07:20", threshold="07:00"):
    return predict(list(rows), "5", BOARD, ALIGHT, before, threshold)


class PassengerDecisionTests(unittest.TestCase):
    def test_normalizes_stop_labels_but_does_not_guess_aliases(self):
        old = trip("old", direction="")
        old["calls"][1][0] = "  Karlskrona\tCENTRUM "
        old["calls"][3][0] = "NA\u0308TTRABY   HO\u0308RNET"
        pair = row("unchanged", old, trip("new", direction=""))
        result = score(pair)
        self.assertEqual(result["decision"], "quiet")
        self.assertEqual(result["paired"], "07:20")
        self.assertEqual(result["sameMinute"], 1)
        old["calls"][3][0] = "Nattraby hornet"
        self.assertEqual(score(pair)["decision"], "missing")

    def test_earlier_extra_bus_never_replaces_a_retained_minute(self):
        retained = row("unchanged", trip("old"), trip("new"))
        at_threshold = row("added", new=trip("extra", 7 * 3600))
        too_early = row("added", new=trip("early", 7 * 3600 - 60))
        result = score(retained, too_early, at_threshold)
        self.assertEqual(result["decision"], "quiet")
        self.assertEqual(result["first"], ["07:20", "07:00"])
        self.assertEqual(result["paired"], "07:20")
        self.assertEqual(result["sameMinute"], 1)

    def test_same_minute_elsewhere_is_diagnostic_only(self):
        pair = row("later", trip("old"), trip("new", AT + 180))
        extra = row("added", new=trip("extra"))
        for rows in ((pair, extra), (extra, pair)):
            result = score(*rows)
            self.assertEqual(result["decision"], "warn")
            self.assertEqual(result["kind"], "later")
            self.assertEqual(result["paired"], "07:23")
            self.assertEqual(result["first"], ["07:20", "07:20"])
            self.assertEqual(result["sameMinute"], 1)

    def test_neither_trip_id_nor_first_option_selects_the_pair(self):
        # A reused old identifier belongs to another new service.
        pair = row("earlier", trip("old"), trip("new", AT - 120))
        first = row("unchanged", trip("early", AT - 600), trip("old", AT - 600))
        result = score(first, pair)
        self.assertEqual(result["decision"], "warn")
        self.assertEqual(result["first"], ["07:10", "07:10"])
        self.assertEqual(result["paired"], "07:18")

    def test_multiple_new_options_count_even_when_engine_requests_review(self):
        rows = [row("review", new=trip(name), reason="duplicate") for name in ("a", "b")]
        result = score(row("review", trip("old"), reason="uncertain_match",
                           alternatives=["a", "b"]), *rows)
        self.assertEqual(result["decision"], "held")
        self.assertEqual(result["sameMinute"], 2)
        self.assertIsNone(result["paired"])

    def test_compare_boarding_departure_even_when_other_times_change(self):
        new = trip("new")
        new["calls"][3][1:3] = [AT + 1020, AT + 1020]
        pair = row("changed", trip("old"), new)
        self.assertEqual(score(pair)["decision"], "quiet")
        new["calls"][1][2] += 60
        result = score(pair)
        self.assertEqual(result["decision"], "warn")
        self.assertEqual(result["paired"], "07:21")

    def test_detour_uses_ids_at_the_two_actual_stops(self):
        for shift, decision in ((0, "quiet"), (-60, "warn")):
            new = trip("new", AT + shift)
            new["calls"].insert(1, ["Torget", AT - 300, AT - 300, True, True, True])
            new["stopIds"].insert(1, "t")
            pair = row("stop_pattern", trip("old"), new)
            self.assertEqual(score(pair)["decision"], decision)
            for index in (2, 4):
                with self.subTest(shift=shift, index=index):
                    new["stopIds"][index] += "-other"
                    self.assertEqual(score(pair)["decision"], "held")
                    new["stopIds"][index] = new["stopIds"][index].removesuffix("-other")

    def test_unique_removal_and_no_old_record_are_distinct(self):
        result = score(row("removed", trip("old")))
        self.assertEqual(result["decision"], "warn")
        self.assertEqual(result["kind"], "removed")
        self.assertIsNone(result["paired"])
        self.assertEqual(result["first"], ["07:20", None])
        result = score(row("added", new=trip("new")))
        self.assertEqual(result["decision"], "missing")
        self.assertIsNone(result["kind"])
        self.assertEqual(result["first"], [None, "07:20"])
        self.assertEqual(result["sameMinute"], 1)
        self.assertEqual(score()["first"], [None, None])

    def test_review_is_held_even_if_an_alternative_has_the_same_minute(self):
        old = row("review", trip("old"), reason="uncertain_match", alternatives=["new"])
        new = row("review", new=trip("new", direction="1"),
                  reason="uncertain_match", alternatives=["old"])
        result = score(old, new)
        self.assertEqual(result["decision"], "held")
        self.assertEqual(result["kind"], "review")
        self.assertIsNone(result["paired"])
        self.assertEqual(result["sameMinute"], 1)

    def test_two_old_journeys_reaching_the_same_pair_are_ambiguous(self):
        other = trip("other")
        other["calls"][0][0] = other["from"] = "Hamnen"
        other["stopIds"][0] = "h"
        a = row("removed", other)
        b = row("unchanged", trip("old"), trip("new"))
        for rows in ((a, b), (b, a)):
            self.assertEqual(score(*rows)["decision"], "held")

    def test_repeated_stop_is_held_on_either_side(self):
        for side in ("before", "after"):
            for name in (BOARD, ALIGHT):
                with self.subTest(side=side, name=name):
                    pair = row("stop_pattern", trip("old"), trip("new"))
                    pair[side]["calls"][2][0] = name
                    self.assertEqual(score(pair)["decision"], "held")

    def test_no_inferred_transfer_or_wrong_direction(self):
        reverse = trip("reverse", AT - 960, direction="1")
        reverse["calls"][1][0], reverse["calls"][3][0] = ALIGHT, BOARD
        reverse["stopIds"][1], reverse["stopIds"][3] = "n", "k"
        reverse["calls"][1][4] = reverse["calls"][3][3] = True
        first, second = trip("first"), trip("second")
        first["calls"][3][0] = "Torget"
        second["calls"][1][0] = "Torget"
        result = score(*(row("removed", t) for t in (first, second, reverse)))
        self.assertEqual(result["decision"], "missing")
        self.assertEqual(result["first"], [None, None])

    def test_wrong_line_or_operator_cannot_supply_a_departure(self):
        rows = [row("unchanged", trip("a"), trip("b"), route="15"),
                row("unchanged", trip("x", agency="Other"), trip("y", agency="Other"))]
        result = score(*rows)
        self.assertEqual(result["decision"], "missing")
        self.assertEqual(result["first"], [None, None])
        self.assertEqual(result["sameMinute"], 0)

    def test_restricted_or_unsupported_segments(self):
        # Pickup, drop-off, exact times and stop presence all matter on both sides.
        for index, field, value in ((1, 3, False), (3, 4, False),
                                    (1, 5, False), (3, 5, False),
                                    (1, 2, None), (3, 1, None),
                                    (1, 0, "Other"), (3, 0, "Other")):
            for side, expected in (("before", "missing"), ("after", "held")):
                with self.subTest(index=index, field=field, side=side):
                    pair = row("stop_pattern", trip("old"), trip("new"))
                    pair[side]["calls"][index][field] = value
                    result = score(pair)
                    self.assertEqual(result["decision"], expected)
                    self.assertIsNone(result["first"][int(side == "after")])
                    self.assertEqual(result["sameMinute"], int(side == "before"))

    def test_service_day_hours_survive_midnight(self):
        overnight = 26 * 3600 + 34 * 60
        pair = row("later", trip("old", overnight), trip("new", overnight + 120))
        early = row("unchanged", trip("a", overnight - 86400), trip("b", overnight - 86400))
        result = score(early, pair, before="26:34", threshold="26:30")
        self.assertEqual(result["decision"], "warn")
        self.assertEqual(result["first"], ["26:34", "26:36"])
        self.assertEqual(result["paired"], "26:36")
        self.assertEqual(result["sameMinute"], 0)

    def test_midnight_is_a_valid_departure(self):
        # The first stop departs at zero seconds on the service day.
        old = trip("old", 540)
        new = trip("new", 540)
        result = predict([row("unchanged", old, new)], "5", "Varvet", ALIGHT, "00:00", "00:00")
        self.assertEqual(result["decision"], "quiet")
        self.assertEqual(result["first"], ["00:00", "00:00"])
        self.assertEqual(result["sameMinute"], 1)

    def test_seconds_are_not_rounded_or_truncated(self):
        for delta, label in ((-1, "07:19:59"), (1, "07:20:01")):
            with self.subTest(delta=delta):
                off = trip("off", AT + delta)
                result = score(row("removed", off))
                self.assertEqual(result["decision"], "missing")
                self.assertEqual(result["first"], [label, None])
                kind = "earlier" if delta < 0 else "later"
                result = score(row(kind, trip("old"), off))
                self.assertEqual(result["decision"], "warn")
                self.assertEqual(result["sameMinute"], 0)
                self.assertEqual(result["paired"], label)

    def test_incomplete_ids_cannot_establish_stable_endpoints(self):
        for ids in (None, [], ["v", "k"], ["v", "", "b", "n", "s"]):
            with self.subTest(ids=ids):
                pair = row("unchanged", trip("old"), trip("new"))
                for side in ("before", "after"):
                    pair[side]["stopIds"] = ids
                result = score(pair)
                self.assertEqual(result["decision"], "held")
                self.assertIsNone(result["paired"])

    def test_malformed_queries_are_not_missing_records(self):
        for before in ("7:20", "07:60", "07:20:01", "06:59"):
            with self.subTest(before=before), self.assertRaises(ValueError):
                score(before=before)
        with self.assertRaises(ValueError):
            predict([], "5", BOARD, " Karlskrona   Centrum ", "07:20", "07:00")
