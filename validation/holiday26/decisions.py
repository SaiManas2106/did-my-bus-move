"""Join the two planner follow-ups without amending or grading the first study."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
OBSERVED = '2026-12-14'


def read(stem):
    return json.loads((HERE / (stem + '.json')).read_bytes())


def require(valid, error):
    if not valid:
        raise ValueError(error)


def combine(study, airport, split):
    require(airport["checked"] == split["checkedOn"] == OBSERVED, "Different observation date")
    require((airport["oldDate"], airport["newDate"]) == ("2026-12-12", "2026-12-26"),
            "Unexpected airport dates")
    records, used = [], set()
    for town, day in (("ronneby", "2026-12-12"), ("karlshamn", "2026-12-19")):
        group = study["groups"][town]
        require(group["agency"] == "Blekingetrafiken" and group["dates"] == [day, "2026-12-26"],
                "Unexpected operator or dates")
        for c in group["cases"]:
            if c["decision"] not in ("held", "missing"):
                continue
            uid = c["id"]
            require(uid not in used and c["route"] == "1", "Duplicate or wrong route")
            used.add(uid)
            initial, current = group["dates"]
            row = dict(id=uid, group=town, route=c["route"], **{"from": c["from"]}, to=c["to"],
                       oldDate=initial, date=current, oldTime=c["before"], printedSame=c["retained"],
                       oldPage=c["pages"][0], page=c["pages"][1], pdf=group["source"]["url"],
                       oldBoundary=None, boundary=None, priorOption=None, platformNote=False,
                       original=c["decision"], passengerAlert=False)
            if town == "ronneby":
                v = airport["review"][uid]
                require(c["reason"] == "unknown_stop" and v["boarding"] == c["before"] and
                        v["planner"] is True and v["state"] == "held" and
                        v["printedRetained"] is c["retained"], "Inconsistent planner reading")
                names = {"740032204": "Fanjunkarevägen", "740000104": "Kallinge torg"}
                require((names[v["originId"]], names[v["destinationId"]]) == (c["from"], c["to"]),
                        "Wrong physical stops")
                row.update(oldBoard=v["oldBoardingPlatform"], board=v["boardingPlatform"],
                           oldEnd=v["oldPlatform"], end=v["newPlatform"],
                           oldArrival=v["oldArrival"], arrival=v["arrival"], time=v["laterBoarding"],
                           same=v["sameMinute"], platformNote=v["oldRegionalPlatforms"]=="ADA" and
                           v["regionalPlatforms"]=="DA" and v["sameMinute"])
                conflict = v["sameMinute"] != c["retained"]
                require(conflict == (uid in airport["cases"]), "Unexplained disagreement with print")
                if conflict:
                    require(v["direction"] == "Ronneby Airport" and v["sameMinute"] and
                            (row["oldBoard"], row["board"], row["oldEnd"], row["end"]) == ("B","B","A","C")
                            and v["arrivalMarkedApproximate"] is True, "Missing airport evidence")
                    row["group"] = "airport"
            else:
                v = split["cases"][uid]
                a, b = v["old"], v["later"]
                require(c["reason"] == "split" and c["split"]["side"] == "before" and
                        c["split"]["stop"] == "Stora vägen" and c["originId"] == "740000583" and
                        c["destinationId"] == "740000197" and
                        all(a[key] == c["split"][key] for key in ("incoming", "outgoing")) and
                        a["boundary"] == c["split"]["at"] and a["origin"] == c["before"] and
                        a["date"] == initial and b["date"] == current and
                        b["origin"] == c["firstAfter"] and v["retained"] is c["retained"],
                        "Wrong trip or comparison")
                for t in (a, b):
                    require(type(t["transfers"]) is int and t["transfers"] == 0 and
                            t["origin"] < t["boundary"] < t["destination"] < t["returnAt"],
                            "No through evidence or wrong endpoint visit")
                require(v["retained"] or b["previous"] < a["origin"] < b["origin"],
                        "An absent departure must be bracketed")
                row.update(oldBoard="B", board="B", oldEnd="A", end="A",
                           oldBoundary=a["boundary"], boundary=b["boundary"],
                           oldArrival=a["destination"], arrival=b["destination"], time=b["origin"],
                           priorOption=b["previous"] if not v["retained"] else None, same=v["retained"])
            require(all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", row[k])
                        for k in ("oldTime", "oldArrival", "time", "arrival")) and
                    (row["oldTime"] == row["time"]) is row["same"] and
                    row["oldTime"] <= row["time"] < row["arrival"] and row["oldTime"] < row["oldArrival"],
                    "Invalid departure or arrival")
            records.append(row)
    require(used == set(airport["review"]) | set(split["cases"]) and len(records) == 70,
            "Incomplete follow-up")
    counts = Counter((r["group"], r["same"]) for r in records)
    require(counts == {("airport", True): 7, ("ronneby", True): 22, ("ronneby", False): 18,
                       ("karlshamn", True): 16, ("karlshamn", False): 7}, "Unexpected planner totals")
    return dict(format="dated-journey-review/1", checked=OBSERVED, source=airport["source"],
                same=sum(r["same"] for r in records), changed=sum(not r["same"] for r in records),
                originalDisagreements=sorted(r["id"] for r in records if r["printedSame"] != r["same"]),
                cases=records)


def build():
    return combine(read("result"), read("airport"), read("split"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = build()
    if args.check:
        require(json.dumps(report, sort_keys=True) == json.dumps(read("decisions"), sort_keys=True),
                "Reviewed itinerary changed")
        print("70 city journeys reviewed against the dated planner. 45 retained minutes, 25 changes, no alerts.")
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
