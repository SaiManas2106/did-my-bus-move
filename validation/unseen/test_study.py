import copy
import json
import unittest

from validation.unseen.__main__ import check_selection, labels, require_safe
from validation.unseen.kylinge import review
from validation.unseen.predict import HERE, archive, grids, questions, sources


class NewPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = json.loads((HERE / "reference.json").read_bytes())
        cls.result = json.loads((HERE / "result.json").read_bytes())
        cls.rows = [c for line in cls.result["lines"].values() for c in line["cases"]]

    def test_blind_inputs_do_not_depend_on_the_newer_calls(self):
        sources()
        for route, grid in grids(self.key):
            before = list(questions(route, grid))
            partial = copy.deepcopy(grid)
            del partial["later"]
            self.assertEqual(list(questions(route, partial)), before)
            self.assertTrue(all(set(q) == {"route", "from", "to", "before"} for q, *_ in before))

    def test_registered_counts_and_first_score(self):
        self.assertEqual([len(list(labels(s, g))) for s, g in grids(self.key)], [174, 106, 0, 14])
        self.assertEqual(self.result["empty"], ["682"])
        self.assertEqual([c["id"] for c in self.rows], [f"U{n:03}" for n in range(1, 295)])
        self.assertEqual([self.result["primary"][k] for k in ("decided", "hit", "correctQuiet")], [280, 214, 66])
        self.assertTrue(all(self.result["targets"].values()))
        self.assertFalse(self.result["passengerAlert"])
        self.assertTrue(all(i["reason"] == "unknown_stop" and i["retained"] for i in self.rows[280:]))
        self.assertEqual(self.result["supplement"]["decided"], 0)

    def test_duplicate_and_recycled_pairs_rejected(self):
        check_selection(self.rows)
        with self.assertRaises(ValueError):
            check_selection(self.rows[:-1]+self.rows[:1])
        with self.assertRaises(ValueError):
            check_selection([{**c, "to": "Spandelstorp"} if c["id"] == "U001" else c for c in self.rows])

    def test_no_incorrect_advice_allowed(self):
        require_safe(self.result)
        for k in ("miss", "falseWarning", "disputedWarnings"):
            updated = copy.deepcopy(self.result)
            updated["lines"]["630"]["scores"][k] = 1
            with self.assertRaises(ValueError):
                require_safe(updated)

    def test_all_controls_have_two_distinct_kylinge_calls(self):
        data = archive("630")
        review(data)
        for side in ("before", "after"):
            altered = copy.deepcopy(data)
            trip = altered["rows"][1][side]
            i = trip["stopIds"].index("740010864")
            j = trip["stopIds"].index("740032687")
            self.assertEqual(trip["calls"][i][2], trip["calls"][j][2])
            trip["stopIds"][i], trip["stopIds"][j] = trip["stopIds"][j], trip["stopIds"][i]
            with self.assertRaises(ValueError):
                review(altered)
