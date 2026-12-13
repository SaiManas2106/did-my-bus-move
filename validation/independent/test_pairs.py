"""Regression checks on longer journeys in the original published columns.

These questions reuse known grids, dates and archive rows. They are outside
the 274 first-run questions and cannot increase the independent sample size.
The Christmas 630 selection contains only two endpoints. The 320 school
column lacks a printed Skogsborg time even though the archive has a call.
Use only printed endpoints eligible within the original group's selection.
"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from validation.ronneby.replay import run
from . import __main__ as study


def identity(question):
    return tuple(question[k] for k in ("route", "from", "to", "before"))


def longer_pairs(key, group):
    """Select nonadjacent endpoints in travel order from the old grid only."""
    _, _, _, old, _, selection = study.GROUPS[group]
    for route, indices in selection.items():
        grid = key["grids"][route]
        for direction in grid[old]:
            for i, first in enumerate(indices):
                for last in indices[i + 2:]:
                    start, end = grid["stops"][first], grid["stops"][last]
                    if start == end:  # Both ends of the complete line 9 circuit are Bergåsa.
                        continue
                    if direction == "reverse":
                        start, end = end, start
                    # options() reverses the selected positions for reverse columns.
                    for minute in study.options(grid, old, direction, (first, last), 0):
                        question = {"route": route, "from": start, "to": end, "before": minute}
                        yield question, direction, (first, last)


class LongerPrintedPairs(unittest.TestCase):
    def test_current_checker_against_longer_pairs(self):
        key = study.locked(study.HERE / "printed.json", study.KEY)
        primary = {identity(q) for group in study.GROUPS for q, *_ in study.questions(key, group)}
        self.assertEqual(len(primary), 274)

        seen, overlap, extras = set(), Counter(), {}
        for group in study.GROUPS:
            extras[group] = []
            for question, direction, pair in longer_pairs(key, group):
                k = identity(question)
                if k in primary:
                    overlap[k[:3]] += 1
                    continue
                self.assertNotIn(k, seen)
                seen.add(k)
                extras[group].append((question, direction, pair))
        self.assertEqual(overlap, {("630", "Jämshög", "Pukaviks rondell"): 5,
                                  ("630", "Pukaviks rondell", "Jämshög"): 7})
        self.assertEqual(len(seen), 123)
        self.assertNotIn(("320", "Åryds kyrka", "Skogsborg", "07:27"), seen)

        # Reuse the checked fixture builder. Send only these extra old queries
        # to the production runner. No target minutes or labels cross over.
        def current(batches):
            inputs = []
            for group, batch in zip(study.GROUPS, batches, strict=True):
                days = study.GROUPS[group][1]
                queries = [study.query(q, days) for q, _, _ in extras[group]]
                inputs.append({"file": batch["file"], "policy": "current", "queries": queries})
            return run(inputs)

        with TemporaryDirectory() as work:
            answers, _ = study.predict(key, Path(work), checker=current)

        decisions, printed, held = Counter(), Counter(), set()
        for group, entries in extras.items():
            later = study.GROUPS[group][4]
            for (q, direction, pair), answer in zip(entries, answers[group], strict=True):
                route = q["route"]
                times = study.options(key["grids"][route], later, direction, pair, 0)
                self.assertTrue(times, (group, route, direction, pair))
                retained = q["before"] in times
                decision = answer["decision"]
                printed["retained" if retained else "changed"] += 1
                decisions[route, decision] += 1
                if decision == "held":
                    self.assertEqual(answer["reason"], "publication")
                    held.add(identity(q))
                else:
                    self.assertEqual(decision, "quiet" if retained else "warn", (group, q, answer))

        self.assertEqual(printed, {"changed": 40, "retained": 83})
        self.assertEqual(decisions, {
            ("630", "warn"): 3, ("630", "quiet"): 20, ("630", "held"): 4,
            ("682", "warn"): 1, ("682", "quiet"): 6,
            ("1", "warn"): 18, ("1", "quiet"): 29,
            ("500", "warn"): 18, ("500", "quiet"): 2,
            ("320", "quiet"): 17, ("635", "quiet"): 5,
        })
        self.assertEqual(held, {
            ("630", "Pukaviks rondell", "Norra Vilboken", "06:20"),
            ("630", "Pukaviks rondell", "Norra Vilboken", "06:22"),
            ("630", "Kylinge", "Norra Vilboken", "06:25"),
            ("630", "Kylinge", "Norra Vilboken", "06:27"),
        })
