"""Select different line and stop pairs using only the earlier printed columns."""
from itertools import combinations
import json
from pathlib import Path

from validation.departures.predict import compact, grids, minutes, pair, prior_pairs, select, sha

HERE = Path(__file__).parent
LIMIT = 12


def key(group, start, end):
    return pair({"route": group["route"], "from": group["stops"][start], "to": group["stops"][end]})


def sample(calls):
    """Keep both ends of a busy day while limiting each direction's weight."""
    times = sorted(calls)
    if len(times) <= LIMIT:
        return times
    return [times[k * (len(times) - 1) // (LIMIT - 1)] for k in range(LIMIT)]


def selection(groups):
    history = prior_pairs()
    planned = {key(g, i, j) for g in groups for i, j in g["pairs"]}
    if len(history) != 164 or len(planned) != 39 or history & planned:
        raise ValueError("Earlier pair inventory changed")
    previous, removed, empty = select(groups)
    earlier = {(g["route"], g["dates"][0], q["from"], q["time"])
               for g in previous for q in g["questions"]}
    if removed or len(empty) != 10 or sum(len(g["questions"]) for g in previous) != 2011:
        raise ValueError("Different previous sample")
    excluded, absent, inputs = [], [], []
    seen = set()
    serial = eligible = pairs = directions = 0
    for g in groups:
        labels, route, dates = g["stops"], g["route"], g["dates"]
        rows = []
        for i, j in combinations(range(len(labels)), 2):
            candidate = key(g, i, j)
            if candidate in seen or len(candidate[1]) != 2:
                raise ValueError("Repeated or self pair")
            seen.add(candidate)
            if candidate in history or candidate in planned:
                excluded.append([route, labels[i], labels[j], "history" if candidate in history else "departures"])
                continue
            start = len(rows)
            for a, b in ((i, j), (j, i)):
                calls = minutes(g, "old", a, b)
                if not calls:
                    absent.append([route, labels[a], labels[b]])
                    continue
                eligible += len(calls)
                directions += 1
                for t in sample(calls):
                    page, direction, column = calls[t]
                    serial += 1
                    rows.append({"id": f"U{serial:04}", "from": labels[a], "to": labels[b], "time": t,
                                 "page": page, "direction": direction, "column": column,
                                 "seenBoarding": (route, dates[0], labels[a], t) in earlier})
            pairs += len(rows) > start
        inputs.append({"route": route, "dates": dates, "questions": rows})
    return {"format": "transferable-selection/1", "plan": sha(HERE / "PLAN.md"),
            "excludedPairs": excluded, "emptyDirections": absent, "pairs": pairs, "directions": directions,
            "eligible": eligible, "sampled": serial, "groups": inputs}


def record(name, value):
    with (HERE / name).open("x", encoding="utf-8", newline="\n") as out:
        out.write(compact(value) + "\n")


if __name__ == "__main__":
    inputs = selection(grids())
    record("inputs.json", inputs)
    print("Selected", inputs["sampled"], "earlier minutes on", inputs["pairs"], "new stop pairs.")
    print("Selection SHA-256", sha(HERE / "inputs.json"))
