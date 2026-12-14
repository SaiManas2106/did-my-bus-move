"""Recheck the disputed legs on every edition, without using a neighbouring trip."""
from pathlib import Path
import json
from zipfile import ZipFile

from validation.holiday26.assisted import national, require
from validation.integrity import SNAPSHOTS, verify
from .short import B, A, N, SHORT, OPPOSITE, THROUGH

HERE = Path(__file__).parent


def check(options, key, arrival, trip):
    expected = [(arrival, trip)] if arrival else []
    require(options.get(key, []) == expected, f"Reopen the review for {key}")


def audit():
    retest = json.loads((HERE.parent / "holiday26/timetable.json").read_bytes())
    air = json.loads((HERE / "airport.json").read_bytes())["cases"]
    short = json.loads((HERE / "short.json").read_bytes())
    disputed = {row["id"]: row for row in retest["cases"] if row["status"] == "disputed"}
    require(set(disputed) == set(air) | set(short["holds"]) and len(disputed) == 9, "Different holds")
    for suite in ("holiday26", "remaining"):
        folder = HERE.parent / suite / "fixtures"
        verify(folder, SNAPSHOTS[suite])
        for stamp in SNAPSHOTS[suite]:
            with ZipFile(folder / f"blekinge-{stamp}.zip") as z:
                first, later = (national(z, "ronneby", i) for i in (0, 1))
                for uid, cell in air.items():
                    row = disputed[uid]
                    key = (row["originId"], row["destinationId"], cell["boarding"])
                    check(first, key, cell["oldArrival"], row["oldTrip"])
                    # The 3 December edition assigned a different ID to 14:44.
                    expected = "100021000162000001" if (stamp, uid) == ("20261203", "X130") else row["match"]
                    check(later, key, cell["arrival"], expected)
                    require(cell["printedArrival"] == "-" and cell["arrivalMarkedApproximate"]
                            and cell["state"] == "held" and cell["passengerAlert"] is False,
                            "Different printed or planner evidence")
                first, later = (national(z, "regional", i) for i in (0, 1))
                for uid, key, arrival in (("X372", (B, A, "14:58"), "15:11"),
                                          ("X397", (A, N, "15:11"), "15:17")):
                    row = disputed[uid]
                    require((row["originId"], row["destinationId"], row["oldTrip"], row["match"])
                            == (*key[:2], SHORT, None), "Short trip identity changed")
                    check(first, key, arrival, SHORT)
                    check(later, key, None, None)
                check(first, (N, A, "14:39"), "14:45", OPPOSITE)
                check(first, (A, B, "14:45"), "14:58", OPPOSITE)
                check(first, (B, A, "15:00"), "15:13", THROUGH)
                check(first, (A, N, "15:13"), "15:19", THROUGH)
    return len(disputed)


if __name__ == "__main__":
    print(f"{audit()} disputed journeys reproduced on 3, 10 and 12 December. No alert or confirmation.")
