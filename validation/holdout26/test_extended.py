"""Post-test stop regression. Keep every original study date out of these checks."""
from collections import Counter
from copy import deepcopy
from csv import DictReader
from datetime import date
from io import TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from validation.ronneby.replay import run
from . import __main__ as study
from .test_archives import Archive, direct, seconds


FILES = [study.HERE / "fixtures" / f"blekinge-{s}.zip" for s in study.STAMPS]
ENDPOINTS = {
    "2": (("740001257", "Nogersunds hamn", "Nogersund hamn"), ("740032616", "Hanöhus", "Hanöhus")),
    "3": (("740032695", "Furulundsgymnasiet", "Furulundsgymnasiet"),
          ("740078425", "Norra Kämpaslätten", "Norra Kämpaslätten Sölvesborg")),
    "433": (("740010708", "Istaby", "Istaby"), ("740059489", "Ljungaviken", "Sölvesborg Ljungaviken")),
}
PAIRS = [("2026-12-08", "2026-12-15"), ("2026-12-12", "2026-12-19"),
         ("2026-12-13", "2026-12-20"), ("2027-01-12", "2027-01-19")]

# Readings of additional regular-service columns. See STOPS.md for the pages.
# The 23:28 departure from Hanöhus lies outside the daytime boarding window.
SATURDAY = {
    "2": ("07:25 09:31 11:31 13:31 15:31 17:31 19:31 21:31",
          "09:25 11:25 13:25 15:25 17:25 19:25 21:25 22:28"),
    "3": ("10:04 11:04 12:04 13:04", "11:30 12:30 13:30 14:30"),
}
SUNDAY = {
    "2": ("07:25 09:31 11:31 13:31 15:31 17:31 19:31", "09:25 11:25 13:25 15:25 17:25 19:25 21:28"),
    "3": SATURDAY["3"],
}


def printed(key, day):
    """Return only the two verified endpoints in their printed travel order."""
    weekday = date.fromisoformat(day).weekday()
    if weekday in (5, 6):
        grids = SATURDAY if weekday == 5 else SUNDAY
        return {route: [line.split() for line in pair] for route, pair in grids.items()}
    if weekday != 1:
        raise ValueError("Only ordinary Tuesdays, Saturdays and Sundays reviewed")
    grids = key["groups"]
    result = {}
    for route, group, index in (("2", "weekday", 0), ("3", "eve", 1), ("433", "control", 1)):
        # Line 3's old table gives Mon–Fri. Its later Christmas Eve grid
        # cannot establish service on an ordinary Tuesday.
        period = "later" if route == "2" and day >= "2026-12-14" else "old"
        result[route] = [list(study.options(grids[group][route], period, direction, (index, index + 1), 0))
                         for direction in ("forward", "reverse")]
    return result


class ExtendedStops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = study.locked(study.HERE / "printed.json", study.KEY)
        cls.archives = [Archive(path, study.FILES[stamp]) for path, stamp in zip(FILES, study.STAMPS, strict=True)]
        cls.excluded = {day for days in study.GROUPS.values() for day in days}

    def test_geography_and_competing_names_in_each_extract(self):
        # The pier is absent from both slices. Its true ID and coordinates
        # are checked in the complete national files as documented in STOPS.md.
        positions = {
            "740001257": ("56.005380", "14.738158"), "740032616": ("56.016332", "14.701872"),
            "740032695": ("56.055510", "14.580927"), "740078425": ("56.061654", "14.563875"),
            "740010708": ("56.022433", "14.652093"), "740059489": ("56.050015", "14.610360"),
            "740078426": ("56.057047", "14.563927"), "740026078": ("56.047974", "14.682866"),
        }
        for path, archive in zip(FILES, self.archives, strict=True):
            with ZipFile(path) as source, TextIOWrapper(source.open("stops.txt"), encoding="utf-8-sig") as file:
                rows = list(DictReader(file))
            self.assertEqual(len(rows), len(archive.names))
            self.assertNotIn("740080021", archive.names)
            self.assertEqual(archive.names["740078426"], "Södra Kämpaslätten")
            self.assertEqual(archive.names["740026078"], "Mjällby Ljunga vsk")
            self.assertEqual({r["stop_id"]: (r["stop_lat"], r["stop_lon"]) for r in rows
                              if r["stop_id"] in positions}, positions)
            for pair in ENDPOINTS.values():
                for code, label, name in pair:
                    hits = [(key, n) for key, n in archive.names.items()
                            if n.casefold() in (name.casefold(), label.casefold())]
                    self.assertEqual(hits, [(code, name)])

    def test_every_remaining_common_date_in_both_archives(self):
        first, second = self.archives
        days = sorted((first.active.keys() & second.active.keys()) - {d.replace("-", "") for d in self.excluded})
        self.assertEqual((days[0], days[-1], len(days)), ("20261205", "20270217", 68))
        for archive in self.archives:
            totals, visits, absent = Counter(), Counter(), Counter()
            for day in days:
                services = archive.dated(day)
                for route, ((a, _, _), (b, _, _)) in ENDPOINTS.items():
                    trips = services[route]
                    totals[route] += len(trips)
                    if not trips:
                        absent[route] += 1
                    for trip, calls in trips.items():
                        ids = [row[1] for row in calls]
                        if a not in ids and b not in ids:
                            continue
                        context = (day, route, trip)
                        self.assertEqual((ids.count(a), ids.count(b)), (1, 1), context)
                        x, y = sorted((ids.index(a), ids.index(b)))
                        self.assertTrue(calls[x][4] and calls[y][5], context)
                        self.assertLess(calls[x][3], calls[y][2], context)
                        if route == "2":
                            x, y = (0, y) if ids[x] == a else (x, len(ids)-1)
                        if route == "433":
                            x, y = sorted((ids.index(a), ids.index("740059473")))
                        self.assertTrue(all(k.startswith("740") for k in ids[x:y+1]))
                        visits[" ".join(k[3:] for k in ids[x:y+1])] += 1
            self.assertEqual(totals, {"2": 16173, "3": 7135, "433": 301})
            self.assertEqual(absent, {"433": 25})
            self.assertEqual(visits, {
                "001257 032712 032640 032639 032638 032617 032616": 831,
                "032616 032617 032638 032639 032640 032712 001257": 763,
                "032616 032617 032638 032639 032640 032712 001257 032712 032640 032639 032622 032623 032624 010694": 122,
                "032695 072029 000079 037259 072914 078426 078425": 315,
                "078425 078426 072914 032697 037259 032646 000079 032646 072029 032695": 315,
                "010708 032613 032612 032611 032709 059489 059473": 129,
                "059473 059489 032709 032611 032612 032613 010708": 129,
            })

    def test_current_checker_across_additional_service_dates(self):
        """Check labelled minutes and every eligible GTFS departure independently."""
        self.assertFalse(self.excluded.intersection(d for days in PAIRS for d in days))
        queries, expected = [], []
        for days in PAIRS:
            old, new = [f.dated(d) for f, d in zip(self.archives, days, strict=True)]
            earlier, later = [printed(self.key, day) for day in days]
            for route, pair in ENDPOINTS.items():
                if route not in earlier:
                    self.assertEqual(route, "433")
                    self.assertFalse(old[route] or new[route])
                    continue
                for i, ((a, start, _), (b, end, _)) in enumerate((pair, pair[::-1])):
                    left, right = direct(old[route], a, b), direct(new[route], a, b)
                    for times, grid in ((left, earlier), (right, later)):
                        daytime = sorted(at for at in times if 5*3600 <= at < 23*3600)
                        self.assertEqual(daytime, [seconds(t + ":00") for t in grid[route][i]])
                        self.assertTrue(all(len(times[at]) == 1 for at in daytime))
                    for minute in earlier[route][i]:
                        q = study.query({"route": route, "from": start, "to": end, "before": minute}, days)
                        queries.append(q)
                        at = q["at"]
                        expected.append((a, b, left[at][0], right[at][0] if at in right else None))

        unique = {(q["route"], q["from"], q["to"], q["at"]) for q in queries}
        original = {(q["route"], q["from"], q["to"], seconds(q["before"] + ":00"))
                    for grids in self.key["groups"].values() for q, *_ in study.questions(grids)}
        self.assertEqual((len(queries), len(unique), len(unique - original)), (140, 73, 26))
        pairs = [(date.fromisoformat(a), date.fromisoformat(b)) for a, b in PAIRS]
        report = study.compare_feeds(*FILES, pairs, routes=set(ENDPOINTS), agency=study.AGENCY)
        report["source"] = "archive"
        with TemporaryDirectory() as work:
            path = Path(work) / "extra.json"
            study.write_report(report, path)
            batches = [{"policy": "current", "file": str(path), "queries": queries}]
            # Keep all clocks, service scopes and the other trips intact.
            # Replace just one ID per comparison and line with a real nearby
            # or confusable ID, once per edition. These are negative controls.
            traps = {"2": ("740001257", "740080021"), "3": ("740078425", "740078426"),
                     "433": ("740059489", "740026078")}
            for side in ("before", "after"):
                altered = deepcopy(report)
                altered["source"] = "synthetic"
                changed = set()
                for row in altered["rows"]:
                    trip = row[side]
                    key = row["oldDate"], row["route"]
                    code, trap = traps[row["route"]]
                    if key not in changed and trip and code in trip["stopIds"]:
                        trip["stopIds"][trip["stopIds"].index(code)] = trap
                        changed.add(key)
                self.assertEqual(changed, {(q["oldDate"], q["route"]) for q in queries})
                path = Path(work) / (side + ".json")
                study.write_report(altered, path)
                batches.append({"policy": "current", "file": str(path), "queries": queries})
            answers, bad_first, bad_second = run(batches)
        for q, answer, (a, b, trip, still) in zip(queries, answers, expected, strict=True):
            self.assertEqual((answer["originId"], answer["destinationId"]), (a, b), q)
            self.assertEqual((answer["oldId"], answer["newId"]), (trip, still), q)
            self.assertEqual((answer["anchors"], answer["sameMinute"]), (1, int(still is not None)), q)
            self.assertEqual(answer["decision"], "quiet" if still else "warn", q)
        self.assertEqual(Counter(a["decision"] for a in answers), {"warn": 1, "quiet": 139})
        for controls in (bad_first, bad_second):
            self.assertEqual(len(controls), len(queries))
            for answer in controls:
                self.assertEqual((answer["decision"], answer["reason"]), ("held", "identity"))
                for field in ("originId", "destinationId", "oldId", "newId", "mapping", "earlier", "later"):
                    self.assertIsNone(answer[field])
