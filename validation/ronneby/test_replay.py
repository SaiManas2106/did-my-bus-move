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
        with self.assertRaisesRegex(ValueError, "evidence"):
            replay.protect_evidence(None, None, replay.HERE / "direction.json")
        with self.assertRaisesRegex(ValueError, "evidence"):
            replay.protect_evidence(Path("other.json"), None, Path("other.json"))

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
            for policy in ("pre-ronneby", "pre-direction", "current"):
                replay.predict(key, replay.HERE / "fixtures", Path(temp), policy)
                batches, = run.call_args.args
                self.assertEqual(len(batches), 2)
                for batch in batches:
                    self.assertEqual(set(batch), {"file", "queries", "policy"})
                    self.assertEqual(batch["policy"], policy)
                    self.assertEqual(len(batch["queries"]), 33)
                    for item in batch["queries"]:
                        self.assertEqual(set(item), expected)
            requests = [[b["queries"] for b in call.args[0]] for call in run.call_args_list]
            self.assertEqual(requests[0], requests[1])
            self.assertEqual(requests[1], requests[2])

    def test_saturday_direction_retest_has_the_same_labels_and_preserves_every_original_id(self):
        labels = json.loads((replay.HERE / "saturday.json").read_bytes())
        first = json.loads((replay.HERE / "result.json").read_bytes())["saturday"]
        second = json.loads((replay.HERE / "direction.json").read_bytes())
        for field in ("keySha256", "dates", "snapshots", "sources"):
            self.assertEqual(first[field], second[field])
        self.assertEqual((first["scores"]["all"]["hit"], second["scores"]["all"]["hit"]), (21, 28))
        self.assertEqual(sum("opposite" in c for c in second["cases"]), 7)
        for label, old, new in zip(labels, first["cases"], second["cases"], strict=True):
            self.assertEqual({k: new[k] for k in label}, label)
            self.assertEqual((new["originalId"], new["originalOutcome"]), (old["id"], old["outcome"]))
            self.assertEqual(new["id"], "G" + old["id"][1:])
            if old["outcome"] == "held":
                proof = new["opposite"]
                self.assertEqual({k: proof[k] for k in old["directions"]}, old["directions"])
                self.assertLess(proof["passedAt"], replay.seconds(label["before"]))
                self.assertGreater(proof["reachesAt"], replay.seconds(label["before"]))
            else:
                self.assertEqual({k: new[k] for k in old if k != "id"}, {k: v for k, v in old.items() if k != "id"})

    def test_changed_first_result_stops_the_direction_retest(self):
        with TemporaryDirectory() as temp, self.assertRaisesRegex(ValueError, "28cd4f0"):
            replay.direction_retest(Path(temp), {})

    def test_saturday_retest_uses_identical_blind_queries_and_is_row_order_independent(self):
        key = replay.read_key()
        with TemporaryDirectory() as temp:
            folders = (replay.HERE / "fixtures", Path(temp))
            with patch.object(replay, "run", wraps=replay.run) as invoke:
                first = replay.saturday(key, *folders)
                second = replay.saturday(key, *folders, retest=True)
            original, revised = [call.args[0][0] for call in invoke.call_args_list]
            self.assertEqual(original["policy"], "pre-direction")
            self.assertEqual(revised, {**original, "policy": "current"})
            for item in revised["queries"]:
                self.assertEqual(set(item), {"agency", "route", "from", "to", "at", "oldDate", "newDate"})
            path = Path(revised["file"])
            report = json.loads(path.read_bytes())
            report["rows"].reverse()
            last = len(report["rows"]) - 1
            for issue in report["quality"]["cases"]:
                issue["rows"] = [last - i for i in issue["rows"]]
            path.write_text(json.dumps(report), encoding="utf-8")
            for sample, results in zip((first, second), replay.run([original, revised]), strict=True):
                for case, answer in zip(sample["cases"], results, strict=True):
                    for field in ("decision", "reason", "oldId", "newId", "opposite", "anchors", "sameMinute"):
                        self.assertEqual(answer.get(field), case.get(field), case["id"])
                    for field in ("earlier", "later"):
                        self.assertEqual(answer[field], replay.seconds(case[field]) if case[field] else None, case["id"])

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
