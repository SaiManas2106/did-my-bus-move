"""Audit the dated line 8 gap. No inference of service, warning or score change."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.gtfs import read_feed
from validation.archive.extract import digest, extract
from validation.holiday26.assisted import require, rows
from validation.independent.__main__ import require_identical
from validation.integrity import SNAPSHOTS
from .predict import AGENCY, FILES, HERE, compact, grids, minutes
from .rebuild import FOLLOWUP

EARLIER = {
    "20261109": "ba7db9cb93508cecca0e14e2c62c3329aef076fe247762fa3d1c4713a5878162",
    "20261110": "f01eba875a225c9b73fb0689baadb2f5059e0dc4fb1d2705b9e309ba6b4961d5",
    "20261117": "c4e6150cd34167e95849f557d89810be2aab761c6052780d8d9a2d05db17a166",
    "20261118": "0c79b21d7d8112a4495279b932dacdcb551024526df9f60c30a57d963d451e85",
}
# Digest of the compact, sorted projection shared by all four earlier editions.
FROZEN = "687b40670460c3b339b3349667a66d66d507aa02204f723dd4f8b317da74bec8"
DAYS = (16, 17, 18, 19, 20, 21, 26)
START, END = 5 * 60, 23 * 60
STOPS = {
    "740031849": "Hästö", "740024365": "Sjukhuset huvudentrén",
    "740031831": "Kyrkogården", "740023372": "Karlskrona centrum",
}
OUTPUT = HERE / "eight.json"


def clock(at):
    return f"{at // 60:02}:{at % 60:02}"


def pattern(t):
    calls = []
    previous = 0
    for i, stop in enumerate(t.stops):
        at = stop.departure
        require(stop.exact and at is not None and stop.arrival == at and at % 60 == 0 and
                at >= previous and stop.pickup == (i < len(t.stops) - 1) and stop.dropoff == (i > 0),
                "Uncertain time, order or access")
        require((stop.stop_id not in STOPS and stop.name not in STOPS.values()) or
                STOPS.get(stop.stop_id) == stop.name, "Endpoint identity changed")
        previous = at
        calls.append((stop.stop_id, stop.name, (at - t.stops[0].departure) // 60))
    require(t.agency == AGENCY and t.route in {"7", "8"} and t.headsign == calls[-1][1],
            "Unexpected operator or direction")
    return t.route, tuple(calls)


def snapshot(path):
    dates = {date(2026, 12, day) for day in DAYS}
    trips = read_feed(path, dates, routes={"7", "8"}, agency=AGENCY)
    result = {"daytimeStarts": {}, "paths": {}}
    for day in sorted(dates):
        journeys = trips[day]
        require(len(journeys) == len({t.trip_id for t in journeys}), "Repeated trip ID")
        by_path = defaultdict(list)
        count = Counter()
        for t in journeys:
            at = t.stops[0].departure // 60
            if START <= at < END:
                count[t.route] += 1
            if day.day in (19, 26):
                by_path[pattern(t)].append(at)
        result["daytimeStarts"][str(day.day)] = {n: count[n] for n in ("7", "8")}
        if by_path:
            result["paths"][str(day.day)] = [
                {"line": route, "calls": list(map(list, calls)), "starts": sorted(times)}
                for (route, calls), times in sorted(by_path.items())]
    return result


def shared(files, folders):
    studies = []
    for stamp, expected in files.items():
        name = f"blekinge-{stamp}.zip"
        found = [folder / name for folder in folders if (folder / name).is_file()]
        require(len(found) == 1 and digest(found[0]) == expected, f"Missing or different {name}")
        studies.append(snapshot(found[0]))
    for study in studies[1:]:
        require_identical(study, studies[0], "Editions disagree on dated journeys")
    return studies[0]


def outside_scope():
    skipped = {}
    for stamp in ("20261203", "20261210"):
        path = HERE.parent / "archive" / "fixtures" / f"blekinge-{stamp}.zip"
        require(digest(path) == SNAPSHOTS["archive"][stamp], "Changed archive slice")
        with ZipFile(path) as z:
            numbers = {r["route_short_name"] for r in rows(z, "routes") if r["agency_id"] == "258"}
        require(numbers and not numbers.intersection({"7", "8"}), "Revisit available lines")
        skipped[stamp] = "neitherLineInSlice"
    return skipped


def boardings(paths, a, b):
    """Keep distinct physical calls. At a loop use only an explicitly ordered pair."""
    times = []
    for path in paths:
        if path["line"] != "8":
            continue
        calls = path["calls"]
        for i, (origin, _, dep) in enumerate(calls):
            if origin != a:
                continue
            targets = [arr for dest, _, arr in calls[i+1:] if dest == b]
            if not targets:
                continue
            # Repeated destination calls prove existence only. The first
            # qualifying visit is enough. Never select a preferred arrival.
            require(dep < targets[0], "Nonpositive direct segment")
            times.extend(clock(t+dep) for t in path["starts"] if START <= t+dep < END)
    require(len(times) == len(set(times)), "Duplicate boarding minute")
    return set(times)


def inspect(older, current, g):
    require(g["route"] == "8" and g["dates"] == ["2026-12-19", "2026-12-26"] and
            g["stops"] == list(STOPS.values()) and g["pairs"] == [[0, 1], [1, 2], [2, 3]],
            "Different selection")
    require_identical(older["paths"]["26"], current["paths"]["26"], "Target paths changed")
    for day in ("19", "26"):
        old, new = [[p for p in s["paths"][day] if p["line"] == "7"] for s in (older, current)]
        require(old and old == new and all(c[0] not in list(STOPS)[:3] for p in old for c in p["calls"]),
                "Line 7 comparison changed")
    require(all(current["daytimeStarts"][str(d)]["8"] == 0 for d in (17, 18, 19, 20)) and
            all(current["daytimeStarts"][str(d)]["8"] > 0 for d in (16, 21)) and
            [t for p in current["paths"]["19"] if p["line"] == "8" for t in p["starts"]] == [1435, 1555],
            "Recheck the December gap")
    groups = []
    for left, right in g["pairs"]:
        for i, j in ((left, right), (right, left)):
            printed = set(minutes(g, "old", i, j))
            if not printed:
                continue
            a, b = list(STOPS)[i], list(STOPS)[j]
            earlier = boardings(older["paths"]["19"], a, b)
            original = boardings(current["paths"]["19"], a, b)
            later = boardings(current["paths"]["26"], a, b)
            require(not original and (not earlier or earlier == printed), "Original path evidence changed")
            require(later == set(minutes(g, "later", i, j)), "Later minutes disagree")
            groups.append({"from": a, "to": b, "questions": len(printed),
                           "originalListedNovember": len(earlier), "originalListedDecember": len(original),
                           "laterListed": len(later & printed), "laterUnlisted": len(printed - later)})
    require(sum(g["questions"] for g in groups) == 93, "Incomplete original questions")
    return groups


def audit(older):
    require(hashlib.sha256(compact(older).encode()).hexdigest() == FROZEN, "Earlier path evidence changed")
    grid, = [g for g in grids() if g["route"] == "8"]
    current = shared(FILES, [HERE / "fixtures"])
    return {"format": "scale-line-eight/1", "passengerAlerts": False, "scoreChanges": 0,
            "dates": grid["dates"], "excludedSlices": outside_scope(),
            "novemberSlices": EARLIER, "decemberSlices": FILES,
            "november": older, "december": current, "pairs": inspect(older, current, grid)}


def verify_latest(source, expected):
    """Rebuild the whole agency in isolation. Never replace a study fixture."""
    stamp = "20261212"
    require(source.name == f"sweden-{stamp}.zip" and digest(source) == FOLLOWUP[stamp],
            "Expected the checksummed 12 December national archive")
    with TemporaryDirectory() as folder:
        extract(source, Path(folder))
        latest = snapshot(Path(folder) / f"blekinge-{stamp}.zip")
    require_identical(latest, expected, "Reassess lines 7 and 8 in the later release")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--november", nargs="+", type=Path, help="Local November agency slice directories")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--latest", type=Path, help="Also check the full national sweden-20261212.zip")
    args = parser.parse_args()
    if args.latest:
        args.check = True
    saved = json.loads(OUTPUT.read_bytes()) if args.check else None
    if not args.november and saved is None:
        parser.error("Provide --november DIRECTORY to recreate the evidence or --check to verify it")
    earlier = shared(EARLIER, args.november) if args.november else saved["november"]
    result = audit(earlier)
    if args.check:
        require_identical(result, saved, "Different line 8 evidence")
        if args.latest:
            verify_latest(args.latest, result["december"])
            print("The 12 December release agrees on both lines, including the 17–20 December gap on line 8.")
    else:
        with OUTPUT.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print("Line 8: all 93 original questions remain held. No passenger alerts.")


if __name__ == "__main__":
    main()
