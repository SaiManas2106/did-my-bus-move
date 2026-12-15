"""Verify the disputed line 5 journey and its continuation in both national releases."""
from datetime import date
import json

from engine.gtfs import read_feed
from validation.integrity import verify
from .predict import HERE, FILES, AGENCY

DAYS = ("20261220", "20261226", "20261227", "20270101", "20270103", "20270106")
BEFORE = ("20261217", "20261218", "20261225", "20261231")


def branch(trips):
    def one(origin, at):
        matches = [t for t in trips if t.stops[0].stop_id == origin and t.stops[0].departure == at]
        if len(matches) != 1:
            raise ValueError("Missing or duplicate line 5 journey")
        return matches[0].stops

    first = one("740023372", 80700)
    onward = one("740011165", 82080)
    if (len(first) != 20 or first[-1].stop_id != onward[0].stop_id or first[-1].arrival != onward[0].departure
            or onward[6].stop_id != "740000564" or onward[6].arrival != 82440):
        raise ValueError("Different line 5 continuation")
    stops = [*first[:-1], *onward[:7]]
    if len({s.stop_id for s in stops}) != 26:
        raise ValueError("Repeated line 5 stop")
    output = []
    for i, stop in enumerate(stops):
        t = stop.arrival if i == 25 else stop.departure
        if not stop.exact or t is None or t % 60 or (i < 25 and not stop.pickup):
            raise ValueError("Unexpected line 5 timing or access")
        output.append([stop.stop_id, f"{t//3600:02}:{t//60%60:02}", stop.name])
    return output


def derive():
    verify(HERE / "fixtures", FILES)
    paths = []
    for stamp in FILES:
        trips = read_feed(HERE / "fixtures" / f"blekinge-{stamp}.zip",
                          {date.fromisoformat(d) for d in BEFORE + DAYS}, routes={"5"}, agency=AGENCY)
        for day in BEFORE:
            paths.append(branch(trips[date.fromisoformat(day)]))
        for day in DAYS:
            service = trips[date.fromisoformat(day)]
            direct = [t for t in service if t.stops[0].stop_id == "740023372"
                      and any(s.stop_id == "740032192" for s in t.stops)]
            if not direct or max(t.stops[0].departure for t in direct) != 78240:
                raise ValueError("Changed evening service, review the conflicting timetable")
    if len(paths) != 8 or any(p != paths[0] for p in paths):
        raise ValueError("The line 5 path differs between editions")
    # The planner rounds some estimated intermediate minutes differently.
    # Protect the entire interval between the two displayed values for each
    # physical stop. Neither estimate is evidence of an exact boarding.
    planner = json.loads((HERE / "reference_late.json").read_bytes())["path"]
    estimates = {}
    labels = {}
    for (sid, minute, national), (regional, clock, estimated) in zip(paths[0], planner, strict=True):
        labels[sid] = list(dict.fromkeys([national, regional.split("|")[0]]))
        if sid == "740011165":
            labels[sid].append("Dalby")
        if minute == clock:
            continue
        minutes = lambda t: int(t[:2]) * 60 + int(t[3:])
        if not estimated or abs(minutes(minute)-minutes(clock)) != 1:
            raise ValueError("Check non-estimated stop or changed rounding")
        estimates[sid] = clock
    return {"days": [date.fromisoformat(d).isoformat() for d in DAYS],
            "calls": [call[:2] for call in paths[0]], "estimates": estimates, "labels": labels}


def check():
    if derive() != json.loads((HERE / "line5.json").read_bytes()):
        raise ValueError("Different line 5 safeguard")


if __name__ == "__main__":
    check()
