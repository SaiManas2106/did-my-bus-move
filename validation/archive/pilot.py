"""Cross-check the app's dated passenger times against the 10 December file."""
from datetime import date
import json
from pathlib import Path
import sys

from engine.gtfs import read_feed
from engine.match import normal

SOURCE = Path(__file__).parent / "fixtures" / "blekinge-20261210.zip"
DESTINATIONS = {"Kungsplan Karlskrona centrum": "Karlskrona Kungsplan"}


def seconds(clock):
    h, m = map(int, clock.split(":"))
    return 3600*h + 60*m


def check(cards):
    days = {date.fromisoformat(d) for card in cards for d in card["verifiedDates"]}
    feed = read_feed(SOURCE, days, {card["route"] for card in cards})
    checked, repeated = 0, 0
    for card in cards:
        destination = card.get("alightingStop", {}).get("plannerName", card["to"])
        destination = DESTINATIONS.get(destination, destination)
        for day in card["verifiedDates"]:
            arrivals = [
                end.arrival for trip in feed[date.fromisoformat(day)] if trip.route == card["route"]
                for i, start in enumerate(trip.stops)
                if normal(start.name) == normal(card["from"]) and start.pickup and start.exact
                and start.departure == seconds(card["time"])
                for end in trip.stops[i+1:] if normal(end.name) == normal(destination) and end.dropoff
                and end.exact
            ]
            if set(arrivals) != {seconds(card["arrival"])}:
                raise ValueError(f"{day} line {card['route']} expected one consistent arrival at {destination}")
            repeated += int(len(arrivals) > 1)
            checked += 1
    if checked != 9:
        raise ValueError("Check all nine recorded journeys")
    print(f"GTFS passenger times matched {checked}/9. Multiple supporting rows on {repeated} dates.")


if __name__ == "__main__":
    check(json.load(sys.stdin))
