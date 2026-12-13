"""Tests for explicitly separate, non-passenger stop-selection evidence."""
from collections import Counter
import json
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from . import assisted as a


class AssistedSelection(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = a.locked(a.HERE / "printed.json", a.KEY)
        cls.first = a.locked(a.HERE / "first.json", a.FIRST)
        cls.output = a.evaluate()
        cls.cases = cls.output["cases"]

    def test_exact_replay_and_original_scope(self):
        a.require_identical(self.output, json.loads((a.HERE / "assisted.json").read_bytes()),
                            "Assisted evidence changed")
        originals = [row for group in a.DAYS for row in self.first[group]]
        self.assertEqual(len(originals), 430)
        self.assertEqual(set(self.cases), {f"X{i:03}" for i, row in enumerate(originals, 1)
                                           if row["reason"] == "unknown_stop"})
        self.assertEqual(len(self.cases), 196)
        self.assertEqual(Counter(c["state"] for c in self.cases.values()), {"held": 189, "conflict": 7})
        self.assertTrue(all(not set(c) & {"decision", "earlier", "later", "replacement", "through"}
                            for c in self.cases.values()))

    def test_new_pairs_remain_distinct_after_selecting_archive_names(self):
        # The printed calls were checked before the separate name diagnostic.
        # Check both directions again using dated IDs wherever they exist.
        from .__main__ import PRIOR, pair

        def questions(group):
            if isinstance(group, list):
                for entry in group:
                    yield from questions(entry)
            elif isinstance(group, dict):
                if {"route", "from", "to", "before"} <= group.keys():
                    yield group
                else:
                    for part in group.values():
                        yield from questions(part)

        def physical(c):
            return c["route"], frozenset((c.get("originId"), c.get("destinationId")))

        earlier, names = set(), set()
        for path in (*PRIOR, "north/retest", "fresh/retest", "independent/retest", "accuracy/observed"):
            prior = json.loads((a.HERE.parent / (path + ".json")).read_bytes())
            rows = list(questions(prior))
            self.assertTrue(rows, path)
            names.update(map(pair, rows))
            earlier.update(physical(c) for c in rows if c.get("originId") and c.get("destinationId"))

        new = set()
        result = json.loads((a.HERE / "result.json").read_bytes())
        for c in questions(result["groups"]):
            mapped = {**c, **self.cases.get(c["id"], {})}
            key = physical(mapped)
            self.assertNotIn(None, key[1])
            self.assertEqual(len(key[1]), 2)
            self.assertNotIn(key, earlier, c["id"])
            self.assertNotIn(pair(c), names)
            self.assertNotIn(pair(mapped), names)
            new.add(key)
        self.assertEqual(len(new), 9)

    def test_seven_quiet_conflicts_and_no_false_warning(self):
        entries = [item for group in a.DAYS for item in a.labels(self.key["groups"][group])]
        mismatches = set()
        for uid, c in self.cases.items():
            label = entries[int(uid[1:]) - 1]
            self.assertFalse(c["raw"] == "warn" and label["retained"])
            if c["raw"] == "quiet" and not label["retained"]:
                self.assertEqual((c["state"], c["issue"]), ("conflict", "airport"))
                self.assertEqual((label["from"], label["to"]), ("Kallinge torg", "Fanjunkarevägen"))
                self.assertIn(label["before"], a.AIRPORT)
                mismatches.add(uid)
        self.assertEqual(mismatches, {"X126", "X128", "X130", "X132", "X135", "X137", "X139"})

    def test_regional_identity_is_never_an_unconditional_departure(self):
        self.assertEqual(self.output["groups"]["regional"], {
            "questions": 149, "raw": {"warn": 121, "quiet": 4, "held": 24},
            "issues": {"conditional": 125, "partial": 4, "no_nearby": 20},
        })
        self.assertEqual(self.output["groups"]["ronneby"], {
            "questions": 47, "raw": {"warn": 18, "quiet": 29},
            "issues": {"estimate": 40, "airport": 7},
        })
        self.assertEqual([self.cases["X282"][k] for k in ("from", "to", "originId", "destinationId")],
                         ["Jämshög Bygatan", "Näsum Genvägen", "740000488", "740023393"])
        self.assertTrue(all(o["reason"] == "coverage" and o["decision"] == "held"
                            for o in self.first["otherAgency"]))

    def test_verified_paths_reject_substitutions_and_shortcuts(self):
        airport = ["740026045", "740032204", "740000104", "740024285"]
        short = ["740" + s for s in "023393 024868 014610 014611 014612 014614 014627 014616 014617 014604 004345 000141".split()]
        for direction in (1, -1):
            a.path_check("ronneby", airport[::direction], True)
            a.path_check("regional", short[::direction], False)
            for group, path in (("ronneby", airport), ("regional", short)):
                for i in range(len(path)):
                    broken = path.copy()
                    broken[i] = "740099999"
                    with self.subTest(group=group, stop=i, direction=direction), self.assertRaises(ValueError):
                        a.path_check(group, broken[::direction], False)
            with self.assertRaises(ValueError):
                a.path_check("regional", short[::direction], True)
            with self.assertRaises(ValueError):
                a.path_check("ronneby", (airport + [airport[1]])[::direction], True)

    def test_altered_raw_data_blocks_selection(self):
        original = a.rows
        for stamp in a.FILES:
            with ZipFile(a.HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                for table, field, value in (("stops", "stop_lon", "0"), ("agency", "agency_name", "Other"),
                                            ("routes", "agency_id", "258"), ("calendar", "monday", "1"),
                                            ("calendar_dates", "exception_type", "2"),
                                            ("stop_times", "drop_off_type", "1"), ("stop_times", "pickup_type", "1"),
                                            ("stop_times", "timepoint", "0")):
                    def changed(source, name):
                        for item in original(source, name):
                            yield {**item, field: value} if name == table else item
                    with self.subTest(stamp=stamp, table=table, field=field), patch.object(a, "rows", changed):
                        with self.assertRaises(ValueError):
                            a.national(z, "regional", 0)

    def test_damaged_or_mismatched_selection_cannot_confirm_a_change(self):
        row = self.cases["X001"]
        k = row["originId"], row["destinationId"], "06:50"
        old = {k: [("06:51", row["oldId"])]}
        case = {"before": k[2], "retained": False}
        answer = {**row, "decision": "warn"}
        with self.assertRaisesRegex(ValueError, "still available"):
            a.classify("ronneby", case, answer, [old, old])
        with self.assertRaisesRegex(ValueError, "Wrong original"):
            a.classify("ronneby", case, {**answer, "oldId": "foreign"}, [old, {}])
        with self.assertRaisesRegex(ValueError, "Wrong retained"):
            a.classify("ronneby", case, {**answer, "decision": "quiet"}, [old, {}])
        self.assertEqual(a.classify("ronneby", {**case, "retained": True}, answer, [old, {}]),
                         ("conflict", "disagreement"))

    def test_unrecognised_regional_sources_rejected_before_decode(self):
        for group in a.ROUTES:
            with self.assertRaisesRegex(ValueError, "Different regional ZIP"):
                a.platforms(group, b"wrong")
