"""Read dated calls at a printed departure. Do not rank, connect or sell a journey."""
from validation.accuracy.scoring import AGENCY, clock, seconds


def unique_index(trip, key):
    ids = trip["stopIds"]
    if ids.count(key) != 1:
        raise ValueError(f"Stop {key} missing or repeated in {trip['id']}")
    return ids.index(key)


def trace(trips, origin, destination, at, middle):
    """Match only the boarding. Read the other two clocks after selecting records."""
    picks = [(t, i) for t in trips for i, stop in enumerate(t["stopIds"][:-1])
             if stop == origin and t["calls"][i][2] == at and t["calls"][i][3]]
    if len(picks) != 1:
        raise ValueError(f"Expected one regular boarding at {clock(at)}, found {len(picks)}")
    (start, pos), = picks
    if unique_index(start, origin) != pos or not start["calls"][pos][5]:
        raise ValueError("Unreliable boarding")
    legs = [start]
    junction = start["stopIds"][-1]
    direct = destination in start["stopIds"]
    if direct:
        end = start
        j = unique_index(end, middle)
        if not pos < j < unique_index(end, destination):
            raise ValueError("Unexpected call order")
    else:
        # Even a unique clock match is only a trace of the two source records.
        if junction != middle or unique_index(start, middle) <= pos or not start["calls"][-1][5]:
            raise ValueError("Unexpected terminal stop or estimated arrival")
        arrivals = [t for t in trips if t["stopIds"][-1] == junction and t["arrival"] == start["arrival"]]
        departures = [t for t in trips if t["stopIds"][0] == junction and t["time"] == start["arrival"]]
        if len(arrivals) != 1 or len(departures) != 1 or departures[0]["id"] == start["id"]:
            raise ValueError("Ambiguous trip boundary")
        end, = departures
        j = 0
        if start["calls"][-1][0] != end["calls"][0][0]:
            raise ValueError("Inconsistent stop names")
        legs.append(end)
    k = unique_index(end, destination)
    # A second church visit AFTER the destination is immaterial to this trace.
    if k <= j or (not direct and (middle in end["stopIds"][1:k] or origin in end["stopIds"][:k])):
        raise ValueError("Ambiguous onward order")
    mid, last = end["calls"][j], end["calls"][k]
    if not mid[5] or not last[5] or not last[4] or mid[2] is None or last[1] is None or not at <= mid[2] <= last[1]:
        raise ValueError("Unreliable middle call or destination")
    return {"trips": [t["id"] for t in legs], "middleId": middle, "middle": mid[0],
            "departure": clock(at), "intermediate": clock(mid[2]), "arrival": clock(last[1]),
            "revisits": middle in end["stopIds"][k+1:]}


def inspect(report, case, printed, stamps, rules):
    if report.get("through"):
        raise ValueError("The study expects no qualifying in-seat links. Revisit the source rules.")
    entries = []
    for i, (depart, middle, arrive, page) in enumerate(printed):
        side = "before" if not i else "after"
        trips = [r[side] for r in report["rows"] if r["route"] == case["route"]
                 and r[side] and r[side]["agency"] == AGENCY]
        middle_id = "740032468" if case["route"] == "1" else ("740017979" if not i else "740011106")
        actual = trace(trips, case["originId"], case["destinationId"], seconds(depart), middle_id)
        split = len(actual["trips"]) == 2
        minimum = rules[stamps[int(bool(i))]]["minima"][middle_id] if split else None
        if split and minimum is None:
            raise ValueError("No unique generic rule at this stop")
        entries.append({**actual, "side": side, "page": page, "printedMiddle": middle,
                        "printedArrival": arrive, "minimumSeconds": minimum})
    return entries
