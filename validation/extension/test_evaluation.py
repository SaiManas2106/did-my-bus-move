"""Compare source labels and counts independently of the TypeScript replay."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from validation.boarding.__main__ import new_labels
from .__main__ import HERE, RESULT, FOLLOWUP, check, confirmed_key, query


class ExtensionTests(unittest.TestCase):
    def test_locked_evidence_rejects_a_changed_date_or_label(self):
        src = HERE / "labels.json"
        raw = src.read_bytes().replace(b"\r\n", b"\n")
        with TemporaryDirectory() as root:
            dest = Path(root) / "copy.json"
            dest.write_bytes(raw.replace(b"\n", b"\r\n"))
            self.assertEqual(confirmed_key(dest), confirmed_key(src))
            for old, new in ((b"2026-07-17", b"2026-07-18"), (b"false", b"true")):
                dest.write_bytes(raw.replace(old, new, 1))
                with self.assertRaises(ValueError):
                    confirmed_key(dest)

    def test_production_query_ignores_all_future_answers(self):
        key = confirmed_key(HERE / "labels.json")
        case = key["cases"][0]
        changed = dict(case, retained=not case["retained"], threshold="18:44", firstAfter="00:04", pages=[999, 999])
        self.assertEqual(query(case, key["dates"]), query(changed, key["dates"]))
        self.assertEqual(set(query(case, key["dates"])), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})

    def test_no_pooling_or_cherry_picking_across_towns_and_retests(self):
        key = confirmed_key(HERE / "labels.json")
        frozen = json.loads(RESULT.read_bytes())
        updated = json.loads(FOLLOWUP.read_bytes())
        for group, labels, prefix, changed, kept in (
            (frozen["karlshamn"], key, "K", 12, 13),
            (updated, key, "S", 12, 13),
            (frozen["regional"], new_labels("confirm"), "R", 16, 0)
        ):
            self.assertEqual(group["sources"], labels["sources"])
            self.assertEqual(group["dates"], labels.get("dates", ["2026-07-31", "2026-08-14"]))
            cases = group["cases"]
            self.assertEqual(len(cases), changed + kept)
            self.assertEqual(len({(c["route"], c["from"], c["to"], c["before"]) for c in cases}), len(cases))
            for n, (c, label) in enumerate(zip(cases, labels["cases"], strict=True), 1):
                self.assertEqual(c["id"], f"{prefix}{n:02}")
                self.assertEqual({k: c[k] for k in label}, label)
                if c["decision"] == "warn":
                    self.assertTrue(c["earlier"] or c["later"])
                    self.assertEqual(c["sameMinute"], 0)
                if c["decision"] == "quiet":
                    self.assertEqual(c["sameMinute"], 1)
                if c["split"]:
                    self.assertEqual(c["decision"], "held")
            total = group["scores"]["all"]
            self.assertEqual((total["changed"], total["retained"]), (changed, kept))
            counts = Counter(c["outcome"] for c in cases)
            for k in ("hit", "miss", "falseWarning", "correctQuiet", "held", "missing"):
                self.assertEqual(total[k], counts[k])
                self.assertEqual(total[k], sum(group["scores"][route][k] for route in labels["sources"]))
            self.assertEqual(total["decided"] + total["held"] + total["missing"], len(cases))
        self.assertEqual(frozen["karlshamn"]["scores"]["all"]["missing"], 25)
        self.assertEqual(frozen["regional"]["scores"]["all"]["hit"], 15)
        self.assertEqual(updated["scores"]["all"]["decided"], 7)
        self.assertEqual(sum(bool(c["split"]) for c in updated["cases"]), 11)

    def test_edited_diagnostics_fail_even_when_counts_match(self):
        data = json.loads(FOLLOWUP.read_bytes())
        check(data, FOLLOWUP)
        data["cases"][0]["originId"] = "different"
        with self.assertRaises(ValueError):
            check(data, FOLLOWUP)
