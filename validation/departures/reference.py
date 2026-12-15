"""Read the planned direct boarding questions from paired Blekingetrafiken PDFs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from validation.scale.urban import expand

HERE = Path(__file__).parent
FILES = "1b50f6130d0398982e7a5138d994538a23977e6268bd283fc2b6ceb883bcd352"
EVE = ["2026-12-17", "2026-12-31"]
NEW_YEAR = ["2026-12-18", "2027-01-01"]
CONTROL = ["2026-12-16", "2027-01-13"]
# Line, first page of the return direction, service days, selected stop headings.
PLAN = [
    (1, 5, EVE, "Lyckeby Slottsbacken|Amiralen|Kungsmarken B-huset|Bergåsa centrum|Kungsplan|Varvet|Saltö"),
    (2, 3, EVE, "Jämjö Parkvägen|Jämjö centrum|Sturkövägen|Lyckeby centrum|Amiralen|Bergåsa station|Karlskrona centrum|Varvet"),
    (4, 4, NEW_YEAR, "Rödebyholm|Rödeby centrum|Uranvägen|Amiralen|Bergåsa station|Karlskrona centrum|Varvet"),
    (5, 4, NEW_YEAR, "Skillingenäs|Dalby|Roslundavägen|Nättraby hörnet|NKT Arena Karlskrona|Bergåsa station|Karlskrona centrum|Varvet"),
    (121, 3, CONTROL, "Jämjö Parkvägen|Klakebäck|Olsäng|Kristianopel|Eklunda"),
    (175, 2, CONTROL, "Eringsboda|Holmsjö"),
    (211, 2, CONTROL, "Vieryd|Skönevik|Saxemara|Risanäs|Ekenäs badplats"),
    (362, 2, CONTROL, "Ämneboda vsk|Ringamåla kyrka|Dannemark|Hokadal|Tostarp"),
    (562, 3, CONTROL, "Älmhult station|Loshult Kyrkan|Hökön Ljungbacken|Lönsboda busstationen|Vilshult"),
]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def filenames(route):
    group = "Stadsbuss" if route < 10 else "Regionbuss"
    city = "01Karlskrona_" if route < 10 else ""
    root = f"https://www.blekingetrafiken.se/Print4Web/{group}/260810_270613/"
    stem = f"{group}_{city}{route}_260810_270613"
    return root, stem + ".pdf", stem + "_Tillganglig.pdf"


def headings(words, y):
    """Stop row positions exclude smaller connection/bus exchange annotations."""
    # Footer route diagrams start below 500 points, outside the printed grids.
    end = min((top for _, _, top, size in words if top > y + 30 and size == 14.7), default=500)
    rows = sorted({top for _, x, top, size in words
                   if x < 166 and y + 32 < top < end and size == 9.4})
    return [(" ".join(t for t, x, top, size in words
                      if x < 166 and top == level and size == 9.4), level) for level in rows]


def tables(route, words, day):
    """Locate badges and time cells independently of the accessible journey listing."""
    for text, _, y, _ in words:
        if text != "Linje":
            continue
        header = " ".join(t for t, _, top, size in words if 23 < y - top < 29 and size == 14.7)
        if day == 0:
            use = header.startswith("Måndag till fredag") or header in ("Fredag", "Torsdag,Söndag")
        elif day == 1:
            use = header == "Lördag"
        else:
            use = header in ("Söndag", "Torsdag,Söndag")
        if not use:
            continue
        xs = sorted(x for t, x, top, _ in words if abs(y - top) < 4 and t == str(route))
        require(xs, f"Missing route badge on {route}, {header}")
        labels = headings(words, y)
        columns = []
        for left in xs:
            values = []
            for _, row in labels:
                matches = [t for t, x, top, size in words if abs(x - left) < 7 and abs(top - row) < 1 and size == 9.4]
                require(len(matches) <= 1, "Duplicate time cell")
                cell = matches[0] if matches else "-"
                require(re.fullmatch(r"(\d\d\.)?\d\d|-", cell), f"Unexpected time cell {cell} {row} {y}")
                values.append(cell)
            require(any(v != "-" for v in values), f"Empty column on {route}")
            columns.append(values)
        names = [name for name, _ in labels]
        for column in expand(columns):
            yield header, [(s, t) for s, t in zip(names, column, strict=True) if t != "-"]


def accessible(text, day, route):
    """Read each journey independently. Keep only the selected bus number."""
    groups = re.split(r"Avgångar (?:Måndag till Fredag|Lördag|Söndag)", text)[1:]
    require(len(groups) == (3 if route == 362 else 6), "Unexpected accessible timetable sections")
    trips = [[], []]
    for direction, section in enumerate(groups[day::3]):
        entries = section.split("Klockan ")[1:]
        require(entries, "Missing accessible journeys")
        for entry in entries:
            start = re.match(r"(\d\d:\d\d) från (.*)", entry)
            require(start is not None, "Missing origin in accessible PDF")
            if route in (121, 175) and not start[2].endswith(f", linje {route}"):
                continue
            origin = re.split(r" \(|, ", start[2])[0].strip()
            calls = [(origin, start[1])]
            for name, minute in re.findall(r"(?:Avgår från|Ankommer till) ([^\n]+?)\s+klockan (\d\d:\d\d)", entry):
                calls.append((name.strip(), minute))
            require(len(calls) >= 2 and "Ankommer till" in entry, "Incomplete trip")
            trips[direction].append((calls, "Går skoldagar." in entry))
    return trips


def read(route, split, day, pages, text):
    grids = [[], []]
    for page, words in enumerate(pages, 1):
        for header, calls in tables(route, words, day):
            grids[int(page >= split)].append((page, header, calls))
    books = accessible(text, day, route)
    for direction, (grid, entries) in enumerate(zip(grids, books, strict=True)):
        if [calls for _, _, calls in grid] != [calls for calls, _ in entries]:
            from itertools import zip_longest
            for i, (g, b) in enumerate(zip_longest(grid, entries)):
                if not g or not b or g[2] != b[0]:
                    raise ValueError(f"{route}, day {day}, direction {direction}: "
                                     f"{len(grid)} grid vs {len(entries)} text. Trip {i + 1} differs: {g} vs {b}")
        for (page, header, calls), (_, school) in zip(grid, entries, strict=True):
            restricted = route in (121, 211) or (route == 5 and page == 4 and calls[0][1] == "07:35")
            require(restricted == school, "School restriction mismatch")
            if not school and not (day == 0 and header == "Torsdag,Söndag"):
                yield direction, page, calls


def project(route, stops, pairs, journeys):
    """Retain a whole printed column whenever it contains any eligible pair."""
    result = {"forward": [], "reverse": []}
    for direction, page, calls in journeys:
        if route == 562 and page == 3 and calls[0][1] == "19:50":
            # 'Fre' is Friday only, despite appearing in the accessible weekday group.
            continue
        by_stop = dict(calls)
        require(len(by_stop) == len(calls), "Repeated timed stop in an eligible journey")
        order = list(range(len(stops)))
        if direction:
            order = [7, 6, 5, 4, 1, 2, 3, 0] if route == 5 else order[::-1]
        selected = [stops[i] for i in order]
        require([s for s in selected if s in by_stop] == [s for s, _ in calls if s in selected],
                "Incorrect travel order")
        values = [by_stop.get(stop, "-") for stop in selected]
        eligible = False
        for a, b in pairs:
            i, j = sorted((order.index(a), order.index(b)))
            if "05:00" <= values[i] < "23:00" and values[i] < values[j]:
                eligible = True
        if not eligible:
            continue
        blocks = result["reverse" if direction else "forward"]
        if not blocks or blocks[-1]["page"] != page:
            block = {"page": page, "columns": []}
            if direction and route == 5:
                block["order"] = order
            blocks.append(block)
        blocks[-1]["columns"].append(" ".join(values))
    return result


def sources(folder):
    records, hashes = [], []
    for route, split, dates, headings_text in PLAN:
        root, grid, book = filenames(route)
        for name in (grid, book):
            hashes.append(sha256((folder / name).read_bytes()).hexdigest())
        source = {"url": root + grid, "sha256": hashes[-2],
                  "accessible": root + book, "accessibleSha256": hashes[-1]}
        records.append((route, split, dates, headings_text, source, folder / grid, folder / book))
    require(sha256("".join(hashes).encode()).hexdigest() == FILES, "Unexpected operator edition")
    return records


def extract(folder):
    from pypdf import PdfReader
    import pdfplumber

    records = []
    for route, split, dates, names, source, grid, book in sources(folder):
        stops = names.split("|")
        gap = 2 if route < 10 else 1
        pairs = [[i, i + gap] for i in range(len(stops) - gap)]
        with pdfplumber.open(grid) as document:
            pages = [[(w["text"], round((w["x0"] + w["x1"]) / 2, 1), round(w["top"], 1), round(w["size"], 1))
                      for w in p.extract_words(extra_attrs=["size"], x_tolerance=1, y_tolerance=2)]
                     for p in document.pages]
        text = "\n".join(p.extract_text() for p in PdfReader(book).pages)
        first = list(read(route, split, 0, pages, text))
        old = project(route, stops, pairs, first)
        later = old
        if dates != CONTROL:
            day = 1 if dates == EVE else 2
            later = project(route, stops, pairs, read(route, split, day, pages, text))
        records.append({"route": str(route), "area": "Karlskrona" if route < 10 else "Regional", "dates": dates,
                        "source": source, "stops": stops, "pairs": pairs, "old": old, "later": later})
    return records


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pdf-dir", type=Path, required=True, help="18 original PDFs with published filenames")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    output = extract(args.pdf_dir)
    if args.check:
        expected = json.loads((HERE / "reference.json").read_bytes())
        require(json.dumps(output, sort_keys=True) == json.dumps(expected, sort_keys=True), "Readings changed")
        print("Verified the reference against all 18 timetable PDFs.")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
