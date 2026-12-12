"""Keep the original decisions reproducible and the evaluation labels separate."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import replay
from .verify_sources import station_check


class RonnebyTests(unittest.TestCase):
    def test_saturday_labels_are_protected_from_both_export_modes(self):
        for output, reports in ((None, replay.HERE), (replay.HERE / "saturday.json", None)):
            with self.assertRaisesRegex(ValueError, "evidence"):
                replay.protect_evidence(output, reports)
        replay.protect_evidence(Path("other.json"), Path("public/comparisons"))

    def test_first_predictions_are_frozen(self):
        first = json.loads((replay.HERE / "first.json").read_bytes())
        replay.check_first(first)
        changed = deepcopy(first)
        changed["control"][0]["decision"] = "warn"
        with self.assertRaisesRegex(ValueError, "original predictions"):
            replay.check_first(changed)

    def test_both_policies_receive_only_the_old_request_and_service_dates(self):
        key = replay.read_key()
        expected = {"agency", "route", "from", "to", "at", "oldDate", "newDate"}
        with TemporaryDirectory() as temp, patch.object(replay, "run", return_value=[[], []]) as run:
            for policy in ("pre-ronneby", "current"):
                replay.predict(key, replay.HERE / "fixtures", Path(temp), policy)
                batches, = run.call_args.args
                self.assertEqual(len(batches), 2)
                for batch in batches:
                    self.assertEqual(set(batch), {"file", "queries", "policy"})
                    self.assertEqual(batch["policy"], policy)
                    self.assertEqual(len(batch["queries"]), 33)
                    for item in batch["queries"]:
                        self.assertEqual(set(item), expected)
            self.assertEqual(*[[b["queries"] for b in call.args[0]] for call in run.call_args_list])

    def test_retests_use_the_same_labels_and_distinct_ids(self):
        data = json.loads((replay.HERE / "result.json").read_bytes())
        key = replay.read_key()
        ids = set()
        for phase, group, letters in (("change", "transition", "AB"), ("stable", "control", "DE")):
            for name, letter in zip(("First", "Retest"), letters, strict=True):
                section = data[phase + name]
                self.assertEqual(section["dates"], key["dates"][group])
                for i, (label, case) in enumerate(zip(key[group], section["cases"], strict=True), 1):
                    self.assertEqual({k: case[k] for k in label}, label)
                    self.assertEqual(case["id"], f"{letter}{i:02}")
                    ids.add(case["id"])
        self.assertEqual(len(ids), 132)
        self.assertFalse(data["calendar"]["scored"])
        self.assertNotIn("calendar", replay.GROUPS)

    def test_opposite_directions_are_diagnosed_only_after_scoring(self):
        data = json.loads((replay.HERE / "result.json").read_bytes())["saturday"]
        self.assertEqual(len(data["cases"]), 28)
        held = [c for c in data["cases"] if c["decision"] == "held"]
        self.assertEqual([c["id"] for c in held], [f"F{i}" for i in range(15, 22)])
        report = replay.comparison(replay.HERE / "fixtures", data["snapshots"], data["dates"], {"150"})
        for case in held:
            records = replay.opposite_records(report, case)
            self.assertEqual(records, case["directions"])
            self.assertNotEqual(records["towards"], records["alreadyPassed"])
            with self.assertRaisesRegex(ValueError, "inbound and outbound"):
                replay.opposite_records(report, {**case, "oldId": records["alreadyPassed"]})
        duplicate = next(r for r in report["rows"] if r["before"] and r["before"]["id"] == held[0]["oldId"])
        report["rows"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "Ambiguous Saturday"):
            replay.opposite_records(report, held[0])

    def test_station_identity_rejects_competing_ids_and_coordinate_drift(self):
        rows = [
            dict(stop_id="740000069", stop_name="Ronneby station", stop_lat="56.206976", stop_lon="15.282938"),
            dict(stop_id="740000368", stop_name="Bräkne-Hoby station", stop_lat="56.230881", stop_lon="15.115697"),
        ]
        station_check(rows)
        with self.assertRaisesRegex(ValueError, "conflicting identity"):
            station_check(rows + [{**rows[1], "stop_id": "740032365"}])
        with self.assertRaisesRegex(ValueError, "metadata changed"):
            station_check([{**rows[0], "stop_lat": "56.207000"}, rows[1]])
