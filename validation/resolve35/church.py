"""Verify advertised line 2 times. This evidence never authorizes a through ride."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from engine.gtfs import read_feed
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
STUDY = HERE.parent / "holdout26"
DATES = ("2026-12-16", "2027-01-06")
STAMPS = ("20261125", "20261209")
PRINTED = "63327feeed009e8151667d3bfafd11c0c39cd65291db88549934609835e1d0ff"
RETEST = "dc7f216a1b6295bd82b298b099def2f800cf8a596d883bd734a324f63fb3fe09"
TIMES = "904516ae2d83fba6e0ff5fd62266359133f2edd13ec4e92483f3301f48737527"
CHURCH = "740011106"
ORIGIN = "740010042"
DEST = "740011108"
APPROACH = ("740000073", "740032450", "740032538", ORIGIN, CHURCH)
LOOP = (CHURCH, "740017979", "740011107", DEST, CHURCH)
NAMES = {
    "740000073": "Karlshamn Resecentrum", "740032450": "City Gross",
    "740032538": "Sjukhuset Länsmansvägen", ORIGIN: "Asarum kyrka",
    CHURCH: "Mörrums kyrka", "740017979": "Mörrum Bygatan",
    "740011107": "Mörrum Kungsvägen", DEST: "Mörrum Stationsvägen",
}


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} differs from the reviewed file")
    return data


def verify_pdfs(directory, source, times):
    """Optional independent re-extraction from the original operator publications."""
    raw = directory / "03Karlshamn-2-text.pdf"
    grid = directory / "03Karlshamn-2-grid.pdf"
    checked(raw, source["accessibleSha256"])
    checked(grid, source["sha256"])
    from pypdf import PdfReader

    pages = [page.extract_text() for page in PdfReader(raw).pages]
    if len(pages) != 45 or "Från Karlshamns resecentrum mot Mörrum Stationsvägen" not in pages[24]:
        raise ValueError("Unexpected line, direction or page layout")
    # Require six consecutive events under a single originating departure.
    # No stitching between passenger journey headings or between pages.
    clock = r"(\d\d:\d\d)"
    pattern = re.compile(
        r"Klockan " + clock + r" från Karlshamns resecentrum "
        r"Avgår från City Gross klockan " + clock + r" \. "
        r"Avgår från Sjukhuset Länsmansvägen klockan " + clock + r" \. "
        r"Avgår från Asarum kyrka klockan " + clock + r" \. "
        r"Avgår från Mörrums kyrka klockan " + clock + r" \. "
        r"Ankommer till Mörrum Stationsvägen klockan " + clock + r"\.")
    observed = []
    service = None
    for page, text in enumerate(pages[24:], 25):
        for part in re.split(r"(Avgångar (?:Måndag till Fredag|Lördag|Söndag))", " ".join(text.split())):
            if part.startswith("Avgångar "):
                service = part
            elif service in ("Avgångar Måndag till Fredag", "Avgångar Söndag"):
                for calls in pattern.findall(part):
                    if "05:00" <= calls[3] < "23:00":
                        observed.append([str(page), *calls])
    if observed != times:
        raise ValueError("Accessible lines, times or pages changed")
    columns = " ".join(PdfReader(grid).pages[5].extract_text().split())
    if columns.count("18.30 18.38 18.43 - 18.50 19.00 19.04") != 1:
        raise ValueError("Recheck the H331 arrival against grid page 6")


def seconds(clock):
    h, m = map(int, clock.split(":"))
    return h * 3600 + m * 60


def exactly_one(items, context):
    if len(items) != 1:
        raise ValueError(f"Expected one {context}, found {len(items)}")
    return items[0]


def verify_pair(trips, row):
    """Match two actual records to the printed stops without joining them."""
    _, start, city, hospital, origin, boundary, destination = row
    at = seconds(boundary)
    incoming = exactly_one([t for t in trips if t.stops[-1].stop_id == CHURCH
                            and t.stops[-1].arrival == at], "arrival at Mörrums kyrka")
    outgoing = exactly_one([t for t in trips if t.stops[0].stop_id == CHURCH
                            and t.stops[0].departure == at], "departure at Mörrums kyrka")
    boarding = seconds(origin)
    original = exactly_one([t for t in trips for c in t.stops if c.stop_id == ORIGIN and
                            (c.departure is None or c.departure // 60 == boarding // 60)],
                           "Asarum call in the printed boarding minute")
    a, b = incoming.stops, outgoing.stops
    if (incoming is not original or incoming.trip_id == outgoing.trip_id or len(a) != 25 or
            any(t.route != "2" or t.agency != "Blekingetrafiken" for t in (incoming, outgoing)) or
            tuple(a[i].stop_id for i in (0, 7, 11, 15, 24)) != APPROACH or
            tuple(c.stop_id for c in b[:5]) != LOOP or
            any(c.name != NAMES[c.stop_id] for c in (*a, *b[:5]) if c.stop_id in NAMES) or
            [c.stop_id for c in b].count(CHURCH) != 2 or
            [c.stop_id for c in b].count(DEST) != 1 or
            [c.stop_id for c in a].count(ORIGIN) != 1 or
            any(c.stop_id == DEST for c in a) or
            not (a[15].pickup and a[-1].dropoff and b[0].pickup and b[3].dropoff)):
        raise ValueError("Unexpected line 2 path, destination or access")
    if any(not c.exact or c.departure is None or c.departure != c.arrival for c in (*a, *b[:5])):
        raise ValueError("Missing or estimated time")
    if any(x.departure > y.arrival for path in (a, b[:5]) for x, y in zip(path, path[1:])):
        raise ValueError("Call order conflicts with the published times")
    archive = [a[i].departure for i in (0, 7, 11, 15, 24)] + [b[3].arrival]
    if archive != list(map(seconds, (start, city, hospital, origin, boundary, destination))):
        raise ValueError("The archived times differ from the operator journey")
    return incoming.trip_id, outgoing.trip_id


def compare(rows, grids, trips, day):
    # The original grid used City Gross, the hospital, Asarum and Stationsvägen.
    # Preserve the arrival-only transcription error separately from the times read here.
    expected = [line.split() for section in grids for line in section["columns"]
                if "-" not in line.split() and "05:00" <= line.split()[2] < "23:00"]
    services = []
    for row, column in zip(rows, expected, strict=True):
        page, start, city, hospital, origin, boundary, dest = row
        incoming, outgoing = verify_pair(trips, row)
        item = dict(date=day, page=int(page), start=start, origin=origin, boundary=boundary,
                    destination=dest, incoming=incoming, outgoing=outgoing, agreement=True)
        if column != [city, hospital, origin, dest]:
            if (day != DATES[0] or column != ["18:38", "18:43", "18:50", "19:03"] or
                    row != ["34", "18:30", "18:38", "18:43", "18:50", "19:00", "19:04"]):
                raise ValueError("Unexpected difference from the frozen reading")
            item["transcribedDestination"] = column[-1]
        services.append(item)
    return services


def assemble(study, old, later):
    cases = {}
    if tuple(study["dates"]) != DATES:
        raise ValueError("Wrong service dates")
    questions = [q for q in study["cases"] if q["originId"] == ORIGIN and q["destinationId"] == DEST]
    for q, before in zip(questions, old, strict=True):
        following = next((s for s in later if s["origin"] >= before["origin"]), None)
        proof = q["throughReview"]
        if (q["route"] != "2" or q["decision"] != "held" or q["before"] != before["origin"] or
                (following and following["origin"]) != q["firstAfter"] or
                proof["at"] != seconds(before["boundary"]) or proof["arrival"] != seconds(before["destination"]) or
                any(proof[k] != before[k] for k in ("incoming", "outgoing"))):
            raise ValueError(f"Wrong journey for {q['id']}")
        cases[q["id"]] = dict(old=before, later=following)
    if list(cases) != [f"H{i}" for i in range(306, 338)]:
        raise ValueError("Incomplete review")
    return cases


def build(pdfs=None):
    printed = json.loads(checked(STUDY / "printed.json", PRINTED))
    study = json.loads(checked(STUDY / "retest.json", RETEST))["holdoutJanuary"]
    rows = [s.split() for s in checked(HERE / "church_times.txt", TIMES).decode().splitlines()[1:]]
    source = printed["sources"]["03Karlshamn-2"]
    if pdfs:
        verify_pdfs(pdfs, source, rows)
    # Check each service day in both editions. Keep the primary pair's IDs in the UI.
    verify(STUDY / "fixtures", SNAPSHOTS["holdout26"])
    days = {date.fromisoformat(d) for d in DATES}
    archives = [read_feed(STUDY / "fixtures" / f"blekinge-{stamp}.zip", days, {"2"},
                          agency="Blekingetrafiken") for stamp in STAMPS]
    dated = []
    for i, (day, key, scheduled) in enumerate(zip(DATES, ("old", "later"), (rows[:32], rows[32:]), strict=True)):
        grids = printed["groups"]["january"]["2"][key]["reverse"]
        versions = [compare(scheduled, grids, archive[date.fromisoformat(day)], day) for archive in archives]
        dated.append(versions[i])
    return {"source": source["accessible"], "sha256": source["accessibleSha256"],
            "cases": assemble(study, *dated)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdfs", type=Path, help="Optional directory with both original line 2 PDF files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    evidence = build(args.pdfs)
    target = HERE / "church.json"
    content = (json.dumps(evidence, ensure_ascii=False, indent=2) + "\n").encode()
    if args.check:
        if target.read_bytes() != content:
            raise SystemExit("The published church evidence changed")
    else:
        target.write_bytes(content)
    print("32 weekday and 16 holiday line 2 journeys matched in both editions. "
          "H331 arrival corrected in review only. Stay-aboard permission remains unverified.")


if __name__ == "__main__":
    main()
