"""Audit outcome accounting and frozen inputs without running the GTFS replay."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from validation.accuracy.__main__ import check, inputs, read_key
from validation.accuracy.scoring import outcome, summarize


def case(retained, decision, first=("07:20", "07:00")):
    return {"retained": retained, "decision": decision, "outcome": outcome(retained, decision),
            "before": "07:20", "firstAfter": "07:00", "first": list(first)}


class OutcomeTests(unittest.TestCase):
    def test_decisions_against_each_truth_class(self):
        for retained, warn, quiet in ((False, "hit", "miss"), (True, "falseWarning", "correctQuiet")):
            self.assertEqual(outcome(retained, "warn"), warn)
            self.assertEqual(outcome(retained, "quiet"), quiet)
            for decision in ("held", "missing"):
                self.assertEqual(outcome(retained, decision), decision)
            with self.assertRaises(ValueError):
                outcome(retained, "unknown")

    def test_disputed_probes_keep_raw_warnings_outside_all_denominators(self):
        probes = [case(None, d) for d in ("warn", "quiet", "held", "missing")]
        self.assertEqual([p["outcome"] for p in probes], ["disputed"] * 4)
        counts = summarize(probes)
        self.assertEqual(counts["disputed"], 4)
        self.assertEqual(counts["disputedWarnings"], 1)
        for key in ("labelled", "decided", "changed", "retained", "hit", "miss",
                    "falseWarning", "correctQuiet", "held", "missing", "firstMatches", "firstTotal"):
            self.assertEqual(counts[key], 0, key)

    def test_abstentions_stay_in_denominators_and_first_options_are_separate(self):
        cases = [
            case(False, "warn"), case(False, "quiet", ("07:20", "07:05")),
            case(False, "held"), case(False, "missing", (None, "07:00")),
            case(False, "missing", (None, None)),
            case(True, "warn"), case(True, "quiet"), case(True, "quiet"),
            case(True, "held"), case(True, "held"), case(True, "missing", (None, "07:00")),
            case(None, "warn"), case(None, "missing"),
        ]
        counts = summarize(cases)
        expected = {
            "labelled": 11, "changed": 5, "retained": 6, "decided": 5,
            "hit": 1, "miss": 1, "falseWarning": 1, "correctQuiet": 2,
            "held": 3, "heldChanged": 1, "heldRetained": 2,
            "missing": 3, "missingChanged": 2, "missingRetained": 1,
            "disputed": 2, "disputedWarnings": 1,
            "firstMatches": 17, "firstTotal": 22,
        }
        for key, value in expected.items():
            self.assertEqual(counts[key], value, key)

    def test_zero_denominators_never_imply_success(self):
        unknown = {**case(False, "missing", (None, None)), "firstAfter": None}
        self.assertEqual(summarize([unknown])["firstMatches"], 0)
        counts = summarize([])
        for key in ("labelled", "decided", "changed", "retained", "hit", "firstMatches", "firstTotal"):
            self.assertEqual(counts[key], 0, key)
        control = summarize([case(True, "quiet")])
        self.assertEqual((control["changed"], control["hit"], control["correctQuiet"]), (0, 0, 1))


class FrozenEvaluationTests(unittest.TestCase):
    def test_transition_includes_disputed_hypotheses_but_controls_exclude_them(self):
        key = read_key()
        transition = list(inputs(key, "transition"))
        self.assertEqual(transition, key["cases"])
        self.assertEqual(Counter(c["retained"] for c in transition), {False: 64, True: 8, None: 2})
        disputed = [c["before"] for c in transition if c["retained"] is None]
        self.assertCountEqual(disputed, ["26:34", "26:36"])

        controls = list(inputs(key, "control"))
        self.assertEqual(Counter(c["route"] for c in controls), {"2": 12, "3": 12, "4": 12})
        eligible = [c for c in transition if c["route"] in ("2", "3", "4") and c["retained"] is not None]
        for original, control in zip(eligible, controls, strict=True):
            for field in ("route", "from", "to", "threshold", "firstAfter"):
                self.assertEqual(control[field], original[field])
            self.assertEqual(control["before"], original["firstAfter"])
            self.assertIs(control["retained"], True)
            self.assertEqual(control["pages"], [original["pages"][1]] * 2)
        self.assertEqual(key, read_key())

    def test_key_accepts_windows_newlines_and_rejects_an_edited_label(self):
        source = Path(__file__).with_name("key.json")
        data = source.read_bytes().replace(b"\r\n", b"\n")
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "key.json"
            copy.write_bytes(data.replace(b"\n", b"\r\n"))
            self.assertEqual(read_key(copy), read_key())
            copy.write_bytes(data.replace(b'"retained": false', b'"retained": true', 1))
            with self.assertRaisesRegex(ValueError, "Frozen operator evidence"):
                read_key(copy)

    def test_baseline_checks_individual_cases_and_boolean_types(self):
        result = {"transition": {"scores": {"hit": 1}, "cases": [case(False, "warn")]}}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "baseline.json"
            path.write_text(json.dumps(result, sort_keys=True, indent=2), encoding="utf-8")
            check(result, path)
            for field, value in (("retained", 0), ("before", "07:21"), ("decision", "quiet")):
                with self.subTest(field=field):
                    changed = json.loads(path.read_text(encoding="utf-8"))
                    changed["transition"]["cases"][0][field] = value
                    with self.assertRaisesRegex(ValueError, "Historical replay changed"):
                        check(changed, path)
