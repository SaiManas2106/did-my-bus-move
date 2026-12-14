"""Audit provenance, negative controls and separation from amended predictions."""
import json
import unittest

from .original_dates import FILES, HERE, STOPS, audit, direct, identities


class OriginalDateAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit()

    def test_exact_original_date_scope_and_reproduction(self):
        self.assertEqual(self.data, json.loads((HERE / "original_dates.json").read_bytes()))
        self.assertEqual(self.data["automaticDecisions"], 0)
        first = json.loads((HERE / "result.json").read_bytes())
        self.assertEqual(first["originalScope"]["unsupported"], 444)
        self.assertEqual(first["originalScope"]["scores"]["decided"], 19)
        for group, counts in [("weekend", (196, 36, 136)), ("holiday", (144, 68, 124))]:
            data = self.data["groups"][group]
            self.assertEqual(data["dates"], first["originalScope"]["dates"][group])
            self.assertNotEqual(data["dates"], first["groups"][group]["dates"])
            self.assertEqual((data["changed"], data["retained"], data["laterSegments"]), counts)
            for record, c in zip(data["cases"], first["groups"][group]["cases"], strict=True):
                self.assertEqual((record["id"], record["from"], record["to"], record["time"], record["sameMinute"]),
                                 (c["id"], c["from"], c["to"], c["before"], c["retained"]))
                self.assertEqual(set(record["archives"]), set(FILES))
                for proof in record["archives"].values():
                    self.assertTrue(proof["oldTrip"])
                    self.assertEqual(bool(proof["sameMinuteTrip"]), record["sameMinute"])
                self.assertNotIn("decision", record)

    def test_identity_conflicts_and_coordinates(self):
        stops = [dict(stop_id=code, stop_lat=lat, stop_lon=lon,
                      stop_name="Karlskrona Amiralen" if name == "Amiralen" else name)
                 for name, (code, lat, lon) in STOPS.items()]
        identities(stops)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            identities([*stops, dict(stop_id="other", stop_name="Amiralen")])
        with self.assertRaisesRegex(ValueError, "identity"):
            identities([{**stops[0], "stop_lat": "0"}, *stops[1:]])

    def test_direction_access_precision_and_repeated_stops(self):
        a, b = "Spandelstorp", "Bastasjö"
        start = dict(stop_id=STOPS[a][0], stop_sequence="3", pickup_type="0", departure_time="10:51:00")
        end = dict(stop_id=STOPS[b][0], stop_sequence="5", drop_off_type="0", arrival_time="10:57:00")
        self.assertEqual(direct([start, end], a, b), ("10:51", "10:57"))
        self.assertIsNone(direct([start, {**end, "stop_sequence": "1"}], a, b))
        self.assertIsNone(direct([{**start, "pickup_type": "1"}, end], a, b))
        for bad in ([start], [start, end, end], [{**start, "pickup_type": "3"}, end],
                    [start, {**end, "drop_off_type": "3"}], [start, {**end, "arrival_time": "10:57:33"}]):
            with self.assertRaises(ValueError):
                direct(bad, a, b)
