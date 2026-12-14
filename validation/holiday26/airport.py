"""Audit the 47 Ronneby name holds against dated planner, regional and national records."""
import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
from http.cookiejar import CookieJar
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor
from zipfile import ZipFile

from . import assisted as a
from .prediction import DAYS, FILES, HERE, KEY, locked
from validation.integrity import verify
from validation.independent.__main__ import require_identical

PLANNER = "https://www.etiscloud.net/blekingeRP/querypage_adv.aspx"
RESULTS = "https://www.etiscloud.net/blekingeRP/resultspage.aspx"
ASSISTED = "bd0bd8922619b48637c1b7eea0ca96adf5c70c3cb2be07cafc819c198ccdea9d"
DATES = DAYS["ronneby"]
F, K = "740032204", "740000104"
STATIONS = {F: "Fanjunkarevägen Kallinge|10002014", K: "Kallinge torg|10002007"}


class SearchForm(HTMLParser):
    """Defaults from the public desktop search form, discarding the duplicate mobile form."""
    def __init__(self, body):
        super().__init__()
        self.fields, self.active = [], False
        self.choice, self.options = None, []
        self.feed(body)
        self.close()

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if tag == "form":
            self.active = info.get("id") == "frmMain"
        if not self.active:
            return
        if tag == "input" and "name" in info:
            if info.get("type") not in ("checkbox", "radio") or "checked" in info:
                self.fields.append((info["name"], info.get("value", "")))
        if tag == "select":
            self.choice, self.options = info.get("name"), []
        if tag == "option":
            self.options.append(info)

    def handle_endtag(self, tag):
        if tag == "form":
            self.active = False
        if tag == "select" and self.choice and self.options:
            chosen = next((r for r in self.options if "selected" in r), self.options[0])
            self.fields.append((self.choice, chosen["value"]))
            self.choice = None

    def params(self, values):
        return [(k, values.get(k, v)) for k, v in self.fields if k != "trafficmask" or v == "2"]


def plain(markup):
    class Visible(HTMLParser):
        def handle_data(self, value):
            text.append(value)
    text = []
    parser = Visible()
    parser.feed(markup)
    parser.close()
    return " ".join(" ".join(text).split())


def details(page, day, origin):
    """Bind the date and stop links to the same detailed itinerary, never the overview."""
    result = {}
    destination = K if origin == F else F
    a.require(origin in STATIONS and day in DATES, "Unexpected search")
    for number, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        header = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        a.require(len(header) == 1, "Missing planner date")
        date = plain(header[0])
        if not date.startswith(day + " "):
            continue  # First or last listed service can belong to another day.
        a.require(re.fullmatch(day + r" Restid: 00:0[12] Byten: 0", date), "Non-direct journey")
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", body, re.S)
        a.require(len(cells) == 7 and "stadsbuss.gif" in cells[0] and plain(cells[1]) == "1"
                  and not plain(cells[5]), "Unexpected route or service notice")
        left, right = STATIONS[origin], STATIONS[destination]
        a.require(plain(cells[2]) == left.split("|")[0] + " -> " + right.split("|")[0], "Different stop")
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", cells[2])
        times = re.fullmatch(r"Avg: (\d\d:\d\d) Ank: (\d\d:\d\d)", plain(cells[4]))
        a.require(times is not None, "Missing boarding or alighting")
        start, end = times.groups()
        a.require(points == [(left, f"{day} {start}:00", "0"), (right, f"{day} {end}:00", "1")],
                  "Planner station links disagree")
        codes = plain(cells[3]).split()
        a.require(len(codes) == 2 and plain(cells[6]).startswith("mot: "), "Missing platforms or direction")
        a.require(start not in result, "Duplicate planner departure")
        result[start] = (end, "".join(codes), plain(cells[6])[5:], f"<em>{end}</em>" in cells[4])
    a.require(result, "No planner results for requested date")
    return result


class Planner:
    """Optional read-only public search. Keep cookies in memory and pace each request."""
    def __init__(self):
        self.client = build_opener(HTTPCookieProcessor(CookieJar()))
        self.form = SearchForm(self.fetch(PLANNER))

    def fetch(self, url, params=None):
        a.require(url in (PLANNER, RESULTS), "Unexpected planner URL")
        data = None if params is None else urlencode(params, encoding="cp1252").encode("ascii")
        time.sleep(2)
        with self.client.open(url, data, timeout=30) as reply:
            a.require(reply.url == url, "Unexpected planner redirect")
            return reply.read().decode("cp1252")

    def select(self, origin, destination, day, minute="12:40"):
        params = self.form.params({"inpPointFr": origin, "inpPointTo": destination,
                                   "inpTime": minute, "inpDate": day})
        return SearchForm(self.fetch(PLANNER, params))

    def search(self, choice, day, minute):
        return self.fetch(RESULTS, choice.params({"inpDate": day, "inpTime": minute}))


def lookup(by_date):
    """Optional live recheck. One search per four scheduled minutes, never a request per case."""
    planner, results = Planner(), {}
    for origin in (F, K):
        destination = K if origin == F else F
        choice = planner.select(STATIONS[origin].split("|")[0].removesuffix(" Kallinge"),
                                STATIONS[destination].split("|")[0].removesuffix(" Kallinge"), DATES[1])
        defaults = dict(choice.fields)
        a.require(defaults.get("selPointFr") == STATIONS[origin] + "|0" and
                  defaults.get("selPointTo") == STATIONS[destination] + "|0", "Planner stop changed")
        for day in DATES:
            minutes = sorted(by_date[day, origin])
            seen = {}
            for i in range(0, len(minutes), 4):
                # Search one minute before the second service. The planner also shows the preceding one.
                t = minutes[min(i+1, len(minutes)-1)]
                minute = t[:3] + f"{int(t[3:])-1:02d}"
                found = details(planner.search(choice, day, minute), day, origin)
                for k, row in found.items():
                    a.require(k not in seen or seen[k] == row, "Conflicting planner records")
                    seen[k] = row
            # Keep 23:22 as a boundary control after the final 22:50 question.
            selected = {t: r for t, r in seen.items() if in_scope(day, t)}
            a.require(sorted(selected) == minutes, f"Planner schedule differs for {day} {origin}: {sorted(selected)}")
            results[day, origin] = selected
    return results


# Dated public planner observations made on 14 December 2026. Preserve both directions
# independently of the archives. The boolean records emphasis on the arrival minute.
OBSERVED = [
    ("2026-12-12", F, "DA", "Resecentrum Hjorthöjden", False,
     "06:50-06:51 07:50-07:51 08:50-08:51 09:20-09:21 09:50-09:51 10:20-10:21 10:50-10:51 11:20-11:21 "
     "11:50-11:51 12:20-12:21 12:50-12:51 13:20-13:21 13:50-13:51 14:20-14:21 14:50-14:51 15:20-15:21 "
     "15:50-15:51 16:50-16:51 17:50-17:51 18:50-18:51 19:50-19:51 20:50-20:51 21:50-21:51 22:50-22:51"),
    ("2026-12-26", F, "DA", "Resecentrum Hjorthöjden", False,
     "07:50-07:51 08:50-08:51 09:50-09:51 10:50-10:51 11:50-11:51 12:50-12:51 13:50-13:51 14:50-14:51 "
     "15:50-15:51 16:50-16:51 17:50-17:51 18:50-18:51 19:50-19:51 20:50-20:51 22:02-22:03 23:22-23:23"),
    ("2026-12-12", K, "BA", "Kallinge", False,
     "07:44-07:46 08:44-08:46 09:44-09:46 10:14-10:16 10:44-10:46 11:14-11:16 11:44-11:46 12:14-12:16 "
     "12:44-12:46 13:14-13:16 13:44-13:46 14:14-14:16 14:44-14:46 15:14-15:16 15:44-15:46 16:14-16:16 "
     "17:44-17:46 19:44-19:46 20:44-20:46 21:44-21:46 22:44-22:46"),
    ("2026-12-12", K, "BB", "Kallinge F17", False,
     "16:44-16:45 18:44-18:45"),
    ("2026-12-26", K, "BA", "Kallinge", False,
     "07:44-07:46 08:44-08:46 09:44-09:46 10:44-10:46 11:44-11:46"),
    ("2026-12-26", K, "BC", "Ronneby Airport", True,
     "12:44-12:45 13:44-13:45 14:44-14:45 15:44-15:45 17:44-17:45 19:44-19:45 21:44-21:45 22:53-22:54"),
    ("2026-12-26", K, "BB", "Kallinge F17", False,
     "16:44-16:45 18:44-18:45 20:44-20:45"),
]
# National terminal ID, planner direction, regional terminal name, regional boarding headsign.
BRANCH = {
    "DA": ("740032273", "Resecentrum Hjorthöjden", "Hjorthöjden", "Resecentrum"),
    "BA": (F, "Kallinge", "Fanjunkarevägen", "Kallinge"),
    "BB": ("740010306", "Kallinge F17", "Kallinge F17", "Kallinge F17"),
    "BC": ("740026045", "Ronneby Airport", "Ronneby Airport", "Ronneby Airport"),
}


def in_scope(day, minute):
    return "05:00" <= minute < ("23:00" if day == DATES[0] else "24:00")


def observed():
    records = {}
    for day, stop, codes, headsign, emphasis, values in OBSERVED:
        section = records.setdefault((day, stop), {})
        for item in values.split():
            start, end = item.split("-")
            a.require(start not in section and in_scope(day, start), "Repeated or out-of-scope observation")
            section[start] = (end, codes, headsign, emphasis)
    data = [[day, stop, t, *row] for (day, stop), times in sorted(records.items())
            for t, row in sorted(times.items())]
    normalized = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    a.require(hashlib.sha256(normalized).hexdigest() ==
              "030c3a5dd7afc008bed54f558c8b338fe8ae3c676699fddfc9bcac946b77f1ff",
              "Recorded planner observations changed")
    return records


def airport_arrival(boarding):
    # All eight departures fall at :44 or :53, and reach the airport three minutes later.
    a.require(boarding in a.AIRPORT, "Unknown airport service")
    return boarding[:3] + f"{int(boarding[3:]) + 3:02d}"


def verify_pdfs(folder):
    """Optional fresh extraction of the airport rows in both operator PDFs."""
    from pypdf import PdfReader

    sources = locked(HERE / "printed.json", KEY)["sources"]["02Ronneby-1"]

    def pages(suffix, digest, start, end):
        path = folder / f"02Ronneby-1-{suffix}.pdf"
        a.require(hashlib.sha256(path.read_bytes()).hexdigest() == sources[digest], "Different PDF edition")
        return "\n".join(p.extract_text() for p in PdfReader(path).pages[start-1:end])

    grid = pages("grid", "sha256", 8, 8)
    text = pages("text", "accessibleSha256", 37, 39)
    columns = re.findall(r"(\d\d\.\d\d)\s+-\s+(\d\d\.\d\d)", grid)
    calls = re.findall(r"Avgår från Kallinge torg\s+klockan (\d\d:\d\d)\s*\.\s*"
                       r"Ankommer till Ronneby Airport klockan (\d\d:\d\d)", text)
    expected = [(t, airport_arrival(t)) for t in sorted(a.AIRPORT)]
    a.require([(x.replace(".", ":"), y.replace(".", ":")) for x, y in columns] == calls == expected,
              "Published airport columns changed")


def verify_national(records, grid):
    """Match the direct dated calls, not just departures somewhere on the line."""
    verify(HERE / "fixtures", FILES)
    a.verify_calls(grid, "ronneby")
    evidence = {}
    for period, day in enumerate(DATES):
        for stamp in FILES:
            with ZipFile(HERE / "fixtures" / f"blekinge-{stamp}.zip") as z:
                options = a.national(z, "ronneby", period)
                paths = dict(a.paths(z, a.ROUTES["ronneby"][3], day))
            expected = {(s, K if s == F else F, t) for s in STATIONS for t in records[day, s]}
            a.require({k for k in options if in_scope(day, k[2])} == expected, "Planner minute set changed")
            for s, dest, t in expected:
                arrival, codes, sign, emphasis = records[day, s][t]
                matches = options[s, dest, t]
                a.require(len(matches) == 1 and matches[0][0] == arrival, "Ambiguous arrival")
                trip = matches[0][1]
                terminal, direction, _, _ = BRANCH[codes]
                a.require((s == F) == (codes == "DA") and paths[trip][-1]["stop_id"] == terminal
                          and sign == direction and emphasis is (codes == "BC"), "Branch or precision changed")
                if codes == "BC":
                    a.require(paths[trip][-1]["arrival_time"] == airport_arrival(t) + ":00",
                              "Wrong airport arrival")
                evidence.setdefault((day, s, t), {})[stamp] = trip
    return evidence


def regional_call(stops, sequence, codes, start, end):
    """Validate the stop occurrence including any second platform at the same time."""
    calls = [c for c in sequence if stops[c["stop_id"]]["parent_station"] in a.REGIONS["ronneby"][2]]
    actual = "".join(stops[c["stop_id"]]["platform_code"] for c in calls)
    a.require(actual == codes and all(c["timepoint"] == "0" for c in calls), "Wrong platforms or precision")
    a.require(all(c["pickup_type"] == "0" and not c["pickup_booking_rule_id"] for c in calls[:-1])
              and calls[-1]["drop_off_type"] == "0" and not calls[-1]["drop_off_booking_rule_id"],
              "Boarding or alighting changed")
    a.require(all(c["departure_time"] == start + ":00" for c in calls[:-1])
              and calls[-1]["arrival_time"] == end + (":11" if codes == "BC" else ":00"), "Wrong seconds")
    _, _, terminal, sign = BRANCH[codes[-2:]]
    a.require(stops[sequence[-1]["stop_id"]]["stop_name"] == terminal and
              calls[-2]["stop_headsign"] == sign, "Wrong regional branch")
    if codes == "BC":
        a.require([r["stop_id"] for r in sequence[-4:]] == [
            "9022010002006002", "9022010002007002", "9022010002014003", "9022010002288001"
        ], "Wrong airport approach")
        a.require(sequence[-1]["arrival_time"] == airport_arrival(start) + ":00", "Wrong terminal time")


def platform_codes(origin, codes, route):
    # The airport return is the only branch with just D. Other services
    # towards Kallinge use A and D at the same Fanjunkarevägen minute.
    if origin == F and route[0]["stop_id"] != "740026045":
        return "A" + codes
    return codes


def archive_platforms(records, ids, regional=None):
    """The offline profile is checked against the optionally supplied, hash-pinned regional file."""
    platform = {}
    later = list(FILES)[1]
    if regional is not None:
        a.platforms("ronneby", regional.read_bytes())
        with ZipFile(regional) as z:
            stops = {r["stop_id"]: r for r in a.rows(z, "stops")}
            agency = "100000000000000001"
            route = a.REGIONS["ronneby"][1]
            a.require([(r["agency_name"], r["agency_timezone"]) for r in a.rows(z, "agency")
                       if r["agency_id"] == agency] == [("Blekinge", "Europe/Stockholm")], "Wrong agency")
            a.require([(r["agency_id"], r["route_short_name"]) for r in a.rows(z, "routes")
                       if r["route_id"] == route] == [(agency, "1")], "Wrong regional line")
            journeys = {d: dict(a.paths(z, route, d)) for d in DATES}
    with ZipFile(HERE / "fixtures" / f"blekinge-{later}.zip") as z:
        for day in DATES:
            national = dict(a.paths(z, a.ROUTES["ronneby"][3], day))
            for s in STATIONS:
                for t, (arrival, codes, _, _) in records[day, s].items():
                    trip = ids[day, s, t][later]
                    profile = platform_codes(s, codes, national[trip])
                    if regional is not None:
                        regional_call(stops, journeys[day][trip], profile, t, arrival)
                    platform[day, s, t] = profile
    return platform


def review(grid, records, ids, platform):
    old, new = DATES
    assisted = locked(HERE / "assisted.json", ASSISTED)["cases"]
    first = locked(HERE / "first.json", a.FIRST)["ronneby"]
    review, cases = {}, {}
    for i, (q, prediction) in enumerate(zip(a.labels({"1": grid}), first, strict=True), 1):
        if prediction["reason"] != "unknown_stop":
            continue
        uid = f"X{i:03}"
        raw = assisted[uid]
        s, t = raw["originId"], q["before"]
        old_arrival, old_codes = records[old, s][t][:2]
        next_boarding = min(k for k in records[new, s] if k >= t)
        arrival, codes, sign, approx = records[new, s][next_boarding]
        same = next_boarding == t
        before, after = ids[old, s, t], ids[new, s, next_boarding]
        a.require([raw["originId"], raw["destinationId"]] == ([F, K] if s == F else [K, F])
                  and raw["raw"] == ("quiet" if same else "warn") and raw["oldId"] == before[list(FILES)[0]]
                  and raw["newId"] == (after[list(FILES)[1]] if same else None), "Exact-name diagnostic changed")
        conflict = same != q["retained"]
        a.require(conflict == (raw["issue"] == "airport") and (not conflict or codes == "BC"),
                  "Unexpected print discrepancy")
        review[uid] = {
            "originId": s, "destinationId": raw["destinationId"], "boarding": t, "oldArrival": old_arrival,
            "oldBoardingPlatform": old_codes[0], "oldPlatform": old_codes[1],
            "laterBoarding": next_boarding, "arrival": arrival, "boardingPlatform": codes[0],
            "newPlatform": codes[1], "sameMinute": same, "planner": True, "state": "held",
            "oldTripIds": before, "laterTripIds": after, "archiveNameResult": raw["raw"],
            "oldRegionalPlatforms": platform[old, s, t], "regionalPlatforms": platform[new, s, next_boarding],
            "arrivalMarkedApproximate": approx, "direction": sign, "printedRetained": q["retained"],
        }
        if conflict:
            cases[uid] = {"boarding": t, "arrival": arrival, "oldArrival": old_arrival, "boardingPlatform": codes[0],
                          "oldPlatform": old_codes[1], "newPlatform": codes[1], "oldBranch": BRANCH[old_codes][2],
                          "newBranch": sign, "planner": True, "state": "held"}
    counts = Counter(r["sameMinute"] for r in review.values())
    a.require(counts == {True: 29, False: 18} and len(cases) == 7, "Unexpected scope")
    return {"format": "holiday-airport/1", "oldDate": old, "newDate": new, "checked": "2026-12-14",
            "source": PLANNER, "regionalSha256": a.REGIONS["ronneby"][0], "nationalSha256": FILES,
            "cases": cases, "review": review}


def evaluate(regional=None, live=False):
    key = locked(HERE / "printed.json", KEY)
    grid = key["groups"]["ronneby"]["1"]
    records = observed()
    ids = verify_national(records, grid)
    platform = archive_platforms(records, ids, regional)
    if live:
        a.require(lookup(records) == records, "Live journey details differ from dated observations")
    return review(grid, records, ids, platform)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--regional", type=Path, help="Local 9 December Blekinge regional ZIP")
    cli.add_argument("--planner", action="store_true", help="Repeat the 20 public dated planner searches online")
    cli.add_argument("--pdf-dir", type=Path, help="Local Ronneby PDF pair, requires pypdf")
    args = cli.parse_args()
    if args.pdf_dir:
        verify_pdfs(args.pdf_dir)
    output = evaluate(args.regional, args.planner)
    if args.check:
        require_identical(output, json.loads((HERE / "airport.json").read_bytes()), "Airport review changed")
        print("Verified 47 Ronneby questions. Seven airport calls corroborated. All remain held.")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
