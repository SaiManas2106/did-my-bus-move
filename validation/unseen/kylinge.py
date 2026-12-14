"""Verify the separate line 630 stop review against the dated public planner."""
import argparse
import json
from pathlib import Path

from validation.holiday26.regional import (RegionalPlanner, SearchForm, PLANNER, RESULTS,
                                           params, require, unpack)
from .predict import HERE, DATES, archive
from .__main__ import labels

PATH = ("10006001 10096024 10006023 10006022 10006021 10006020 10006126 10006128 "
        "10006011 10006012 10006013 10006014 10006015 10006016 10004103 10004101 10004100").split()
STOPS = ("Olofströms resecentrum|10006001", "Kylinge Pukaviksvägen|10004100")
IDS = ("740011176 740032789 740032788 740032787 740032786 740032785 740032880 740032882 "
       "740000488 740032779 740032780 740011290 740032781 740010468 740010130 740032688 740010864").split()
DAYS = DATES["630"]


def parse(page, reverse, day, first):
    items = list(unpack(page))
    require(len(items) == 4, "Expected four direct results")
    order = -1 if reverse else 1
    for i, (head, points, cells, icons, _) in enumerate(items):
        require(head == [day + " Restid: 00:16 Byten: 0"] and icons == ["regionbuss.gif"]
                and cells[1] == "630" and cells[3] == ("B C" if reverse else "C A") and not cells[5]
                and cells[6] == ("mot: Olofström" if reverse else "mot: Karlshamn"), "Changed route")
        require([p[0].split("|")[-1] for p in points] == PATH[::order]
                and (points[0][0], points[-1][0]) == STOPS[::order], "Missing or unexpected station")
        clocks = [p[1][11:16] for p in points]
        hour = f"{first+2*i:02d}"
        require(clocks[0] == hour + (":07" if reverse else ":31")
                and clocks[-1] == hour + (":23" if reverse else ":47")
                and clocks == sorted(clocks) and cells[4] == "Avg: " + " ".join(clocks[:-1]) + " Ank: " + clocks[-1],
                "Changed boarding or arrival")
        for j, (_, stamp, kind) in enumerate(points):
            require(stamp == f"{day} {clocks[j]}:00" and kind == str(int(j == 16)), "Different travel day")


def review(data):
    calls = json.loads((HERE / "reference.json").read_bytes())["groups"]["supplement"]["630"]
    selected = list(labels("630", calls))
    require(len(selected) == 14 and all(i["retained"] for i in selected), "Changed controls")
    for day, side in zip(DAYS, ("before", "after"), strict=True):
        trips = [row[side] for row in data["rows"] if row[side]]
        require(len(trips) == 17, "Incomplete line")
        for t in trips:
            seq = t["stopIds"]
            start, end = seq.index(IDS[0]), seq.index(IDS[-1])
            ordered = seq[start::1 if start < end else -1]
            require(ordered[:18] == IDS + ["740032687"] and len(seq) == len(set(seq)), "Distinct Kylinge calls required")
        for item in selected:
            rev = item["from"] == "Kylinge"
            a, b = (IDS[-1], IDS[0]) if rev else (IDS[0], IDS[-1])
            hour = int(item["before"][:2])
            require(hour in range(9, 22, 2) and item["before"][2:] == (":07" if rev else ":31"),
                    "Planner boarding missing")
            dep = hour * 3600 + (7 if rev else 31) * 60
            rows = []
            for t in trips:
                i, j = map(t["stopIds"].index, (a, b))
                if i < j and t["calls"][i][2] == dep:
                    rows.append((t["calls"][i], t["calls"][j]))
            require(len(rows) == 1, "Ambiguous controls")
            start, end = rows[0]
            require(start[3] and start[5] and end[4] and end[5] and end[1] == dep + 960,
                    "Endpoint timing or access changed")


def lookup(folder=None):
    planner = None if folder else RegionalPlanner()
    for rev in (0, 1):
        a, b = ("Olofströms resecentrum", "Kylinge väg 121")[::-1 if rev else 1]
        if planner:
            form = params(planner.form, inpPointFr=a, inpPointTo=b, inpDate=DAYS[0], inpTime="11:00")
            choice = SearchForm(planner.fetch(PLANNER, form))
            fields = dict(choice.fields)
            require(fields.get("selPointFr") == STOPS[rev] + "|0" and fields.get("selPointTo") == STOPS[1-rev] + "|0"
                    and fields.get("trafficmask") == "1", "Unexpected planner selection")
        for day in DAYS:
            for hour in (11, 19):
                if folder:
                    page = (folder / f"ky9-{rev}-{day}-{hour}.html").read_text(encoding="utf-8")
                else:
                    page = planner.fetch(RESULTS, params(choice, inpTime=f"{hour}:00", inpDate=day))
                parse(page, rev, day, hour-2)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--online", action="store_true")
    source.add_argument("--pages", type=Path)
    opt = cli.parse_args()
    review(archive("630"))
    if opt.online or opt.pages:
        lookup(opt.pages)
        print("Verified eight dated planner searches including four after-hours boundaries.")
    print("Both dates support all 14 line 630 control journeys in the archives.")
