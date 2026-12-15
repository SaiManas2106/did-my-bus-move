"""Independent timetable reader tests. No network, GTFS files or predictions."""
from collections import Counter
from hashlib import sha256
import json
import unittest

from . import reference as reader
from . import reference_direct as direct
from . import reference_late as late


def questions(record, period):
    # Rebuild direct minutes from the physically ordered stop names and
    # times, independently of the comparison code.
    pairs = {frozenset(pair) for pair in record["pairs"]}
    counts = Counter()
    stops = list(range(len(record["stops"])))
    for direction, blocks in record[period].items():
        for block in blocks:
            order = block.get("order", stops if direction == "forward" else stops[::-1])
            for column in block["columns"]:
                actual = [(s, t) for s, t in zip(order, column.split(), strict=True) if t != "-"]
                for i, (start, at) in enumerate(actual):
                    for end, arrival in actual[i + 1:]:
                        if frozenset((start, end)) in pairs and "05:00" <= at < "23:00" and at < arrival:
                            counts[start, end, at] += 1
    return counts


class TimetableReadings(unittest.TestCase):
    def test_selected_pairs_and_two_publications(self):
        tables = json.loads((reader.HERE / "reference.json").read_bytes())
        digests = []
        totals = {}
        for table, (route, _, dates, names) in zip(tables, reader.PLAN, strict=True):
            self.assertEqual((table["route"], table["dates"], table["stops"]), (str(route), dates, names.split("|")))
            gap = 2 if route < 10 else 1
            self.assertEqual(table["pairs"], [[x, x + gap] for x in range(len(table["stops"]) - gap)])
            root, grid, book = reader.filenames(route)
            source = table["source"]
            self.assertEqual((source["url"], source["accessible"]), (root + grid, root + book))
            digests.extend([source["sha256"], source["accessibleSha256"]])
            old = questions(table, "old")
            later = questions(table, "later")
            totals[route] = (len(old), len(old.keys() & later.keys()))
            self.assertEqual((old.total() - len(old), later.total() - len(later)), (45, 14) if route == 5 else (0, 0))
            if route > 10:
                self.assertEqual(table["old"], table["later"])
        self.assertEqual(sha256("".join(digests).encode()).hexdigest(), reader.FILES)
        self.assertEqual(totals, {1: (887, 293), 2: (491, 14), 4: (197, 14), 5: (361, 5),
                                 121: (0, 0), 175: (2, 2), 211: (0, 0), 362: (4, 4), 562: (69, 69)})

    def test_compact_repeats_keep_a_missing_stop(self):
        words = [
            ("Måndag", 65, 69, 14.7), ("till", 104, 69, 14.7), ("fredag", 137, 69, 14.7),
            ("Linje", 49, 96, 9.4), ("A", 50, 132, 9.4), ("B", 50, 144, 9.4), ("C", 50, 156, 9.4),
        ]
        for center, start, end in [(190, "05.58", "06.01"), (230, "58", "01"), (270, "08.58", "09.01")]:
            words.extend([("1", center, 94, 17.4), (start, center, 132, 9.4), (end, center, 156, 9.4)])
        columns = [calls for _, calls in reader.tables(1, words, 0)]
        self.assertEqual(columns, [[("A", f"0{hour}:58"), ("C", f"0{hour + 1}:01")] for hour in range(5, 9)])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(reader.tables(1, [*words, words[-1]], 0))

    def test_grid_and_text_must_agree_and_school_notes_must_match(self):
        words = [
            ("Måndag", 65, 69, 14.7), ("till", 104, 69, 14.7), ("fredag", 137, 69, 14.7),
            ("Linje", 49, 96, 9.4), ("A", 50, 132, 9.4), ("B", 50, 144, 9.4),
            ("362", 193, 95, 10.7), ("05.00", 193, 132, 9.4), ("05.03", 193, 144, 9.4),
        ]
        text = ("Avgångar Måndag till Fredag\nKlockan 05:00 från A\nAnkommer till B klockan 05:03.\n"
                "Avgångar Lördag\nInga avgångar\nAvgångar Söndag\nInga avgångar")
        self.assertEqual(list(reader.read(362, 2, 0, [words], text)), [(0, 1, [("A", "05:00"), ("B", "05:03")])])
        with self.assertRaisesRegex(ValueError, "differs"):
            list(reader.read(362, 2, 0, [words], text.replace("05:03", "05:04")))
        with self.assertRaisesRegex(ValueError, "School restriction"):
            list(reader.read(362, 2, 0, [words], text.replace("Ankommer", "Obs!  Går skoldagar.\nAnkommer")))

    def test_unserved_stops_and_window_edges(self):
        trips = [(0, 1, [("A", start), ("C", end)]) for start, end in
                 [("04:59", "05:02"), ("05:00", "05:03"), ("22:59", "23:07"), ("23:00", "23:08")]]
        self.assertEqual(reader.project(4, list("ABC"), [[0, 2]], trips)["forward"],
                         [{"page": 1, "columns": ["05:00 - 05:03", "22:59 - 23:07"]}])
        self.assertFalse(reader.project(4, list("ABC"), [[0, 1]], trips)["forward"])
        with self.assertRaisesRegex(ValueError, "Repeated"):
            reader.project(4, list("ABC"), [[0, 2]], [(0, 1, [("A", "06:00"), ("A", "06:02"), ("C", "06:03")])])

    def test_direction_is_the_stop_order_on_the_bus(self):
        calls = [("G", "22:25"), ("B", "22:48"), ("D", "22:54")]
        blocks = reader.project(5, list("ABCDEFGH"), [[1, 3]], [(1, 5, calls)])["reverse"]
        self.assertEqual(blocks, [{"page": 5, "order": [7, 6, 5, 4, 1, 2, 3, 0],
                                   "columns": ["- 22:25 - - 22:48 - 22:54 -"]}])
        with self.assertRaisesRegex(ValueError, "Incorrect travel order"):
            reader.project(5, list("ABCDEFGH"), [[1, 3]], [(1, 5, calls[::-1])])


class DatedSources(unittest.TestCase):
    def setUp(self):
        self.reference = json.loads((reader.HERE / "reference.json").read_bytes())
        self.late = json.loads((reader.HERE / "reference_late.json").read_bytes())

    def test_continuations_are_specific_to_the_reference(self):
        direct.check_reference(self.reference)
        record, = [r for r in self.reference if r["route"] == "4"]
        record["old"]["reverse"][0]["columns"] = []
        with self.assertRaisesRegex(ValueError, "Missing printed"):
            direct.check_reference(self.reference)

    def test_continuations_require_one_direct_journey(self):
        line = "5"
        window = direct.WINDOWS[line][0]
        points = list(zip(direct.STOPS[line], ["2026-12-18 " + t + ":00" for t in window[2].split()], "001"))
        cells = ["", line, "Bergåsa station Motellet Karlskrona -> Nättraby hörnet", "B A",
                 "Avg: 15:46 15:49 Ank: 15:56", "", window[3]]
        row = ["2026-12-18 Restid: 00:10 Byten: 0", points, cells, ["15:49"]]
        direct.check_window(line, window, [row])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            direct.check_window(line, window, [row, row])
        row[0] = row[0][:-1] + "1"
        with self.assertRaisesRegex(ValueError, "changes"):
            direct.check_window(line, window, [row])

    def test_late_windows_preserve_missing_evidence(self):
        late.verify(self.late, self.reference)
        for key in ["path", "windows"]:
            with self.subTest(key=key):
                altered = {**self.late, key: self.late[key][1:]}
                with self.assertRaises(ValueError):
                    late.verify(altered, self.reference)
        data = self.late["windows"]
        w = next(w for w in data if w["date"] == "2027-01-01")
        w["journeys"][1][0:2] = ["2027-01-01", "22:25"]
        with self.assertRaisesRegex(ValueError, "Disputed search"):
            late.verify(self.late, self.reference)

    def test_late_windows_reject_changed_dates_and_estimates(self):
        day = "2026-12-18"
        path = self.late["path"][:15]
        stamps = [(key, f"{day} {clock}:00", str(int(i == 14))) for i, (key, clock, _) in enumerate(path)]
        labels = [key.split("|")[0] for key, _, _ in path]
        times = [clock for _, clock, _ in path]
        cells = ["", "5", " ".join(labels[:-1] + ["->", labels[-1]]), "A A",
                 "Avg: " + " ".join(times[:-1] + ["Ank:", times[-1]]), "", "mot: Nättraby"]
        estimates = [t for _, t, unknown in path if unknown]
        row = ["2026-12-18 Restid: 00:16 Byten: 0", stamps, cells, estimates]
        _, observed = late.inspect(day, late.ENDS[0], [row])
        self.assertEqual(observed, path)
        with self.assertRaisesRegex(ValueError, "Unexpected service day"):
            late.inspect("2027-01-01", late.ENDS[0], [row])
        estimates.append("22:25")
        with self.assertRaisesRegex(ValueError, "Estimate markers"):
            late.inspect(day, late.ENDS[0], [row])
