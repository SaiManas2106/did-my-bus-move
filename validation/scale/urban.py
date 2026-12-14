"""Reproduce the urban labels from paired operator PDFs, without using any feed or predictions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
BASE = "https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_"
FRIDAY, SATURDAY, SUNDAY = "Måndag till fredag", "Lördag", "Söndag"
CHRISTMAS = ("2026-12-18", "2026-12-25")
BOXING = ("2026-12-19", "2026-12-26")
CONTROL = ("2026-12-19", "2027-01-02")
# File stem, first page of the return direction, dates, ordered printed headings.
PLAN = [
    ("01Karlskrona-1", 5, CHRISTMAS,
     "Lyckeby Slottsbacken|Amiralen|Kungsmarken B-huset|Bergåsa centrum|Kungsplan|Varvet|Saltö"),
    ("01Karlskrona-2", 3, BOXING,
     "Jämjö Parkvägen|Jämjö centrum|Sturkövägen|Lyckeby centrum|Amiralen|Bergåsa station|Karlskrona centrum|Varvet"),
    ("01Karlskrona-4", 4, BOXING,
     "Rödebyholm|Rödeby centrum|Uranvägen|Amiralen|Bergåsa station|Karlskrona centrum|Varvet"),
    ("01Karlskrona-7", 2, CONTROL, "Långö|Karlskrona centralstation|Karlskrona centrum"),
    ("01Karlskrona-8", 3, BOXING, "Hästö|Sjukhuset huvudentrén|Kyrkogården|Karlskrona centrum"),
    ("02Ronneby-4", 2, CHRISTMAS, "Ronneby resecentrum|Påtorp"),
    ("03Karlshamn-5", 2, CONTROL, "Karlshamns resecentrum|Färjeterminal Karlshamn"),
]
# Ordered fingerprints of the seven pairs. See urban.json for individual checksums.
SOURCE_KEY = "ebfe4c07480b9cbacc1b7c66eee8300c0bfd133785c795516457107b26afa6b4"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tables(page, target, route):
    """Use the physical row positions and line badges so blank cells stay blank."""
    words = []

    def collect(text, cm, tm, font, size):
        if text.strip():
            words.append((text.strip(), round(tm[4], 1), round(tm[5], 1), round(size, 1)))

    page.extract_text(visitor_text=collect)
    for i, (text, x, y, _) in enumerate(words):
        if text != "Linje":
            continue
        heading = next(w for w, left, _, size in reversed(words[:i]) if left == x and size == 14.7)
        if heading != target:
            continue
        badges = [(w, left) for w, left, top, size in words if size == 17.4 and abs(top - y) < 5]
        require(badges and all(w == route for w, _ in badges), "Different route in city timetable")
        labels = [(w, top) for w, left, top, size in words if
                  left == x and size == 9.4 and y - 135 < top <= y - 30 and w != "Linje"]
        cells = {}
        for w, left, top, size in words:
            if left <= x + 95 or size != 9.4 or not y - 135 < top <= y - 30:
                continue
            if not re.fullmatch(r"(\d\d\.)?\d\d|-", w):
                continue
            col = [j for j, (_, pos) in enumerate(badges) if abs(left - pos) < 9]
            row = [k for k, (_, pos) in enumerate(labels) if abs(top - pos) < 1.6]
            require(len(col) == len(row) == 1 and (col[0], row[0]) not in cells, "Ambiguous grid cell")
            cells[col[0], row[0]] = w
        columns = [[cells.get((j, k), "-") for k in range(len(labels))] for j in range(len(badges))]
        yield [name for name, _ in labels], columns


def expand(columns):
    """Repeat each compact block from the previous explicit departure to the next."""
    def first(col):
        return next(v for v in col if v != "-")

    def absolute(col):
        h, m = map(int, first(col).split("."))
        return h * 60 + m

    def following(v, previous):
        return previous + 1 + (int(v) - previous - 1) % 60

    i = 0
    while i < len(columns):
        if "." in first(columns[i]):
            yield [v.replace(".", ":") for v in columns[i]]
            i += 1
            continue
        j = i
        while j < len(columns) and "." not in first(columns[j]):
            j += 1
        require(i and j < len(columns), "Unbounded repeat")
        departure, limit = absolute(columns[i - 1]), absolute(columns[j])
        require(departure < limit, "Unexpected overnight repeat")
        while following(first(columns[i]), departure) < limit:
            for column in columns[i:j]:
                clock = departure
                times = []
                for value in column:
                    if value == "-":
                        times.append(value)
                    else:
                        clock = following(value, clock)
                        times.append(f"{clock // 60:02}:{clock % 60:02}")
                departure = 60 * int(first(times)[:2]) + int(first(times)[3:])
                require(departure < limit, "Partial repeat")
                yield times
        require(following(first(columns[i]), departure) == limit, "Repeat boundary changed")
        i = j


def accessible(text, day):
    """Read each journey independently, including intermediate calls and terminal arrival."""
    groups = re.split(r"Avgångar (?:Måndag till Fredag|Lördag|Söndag)", text)[1:]
    require(len(groups) in (3, 6), "Unexpected accessible sections")
    offset = (FRIDAY, SATURDAY, SUNDAY).index(day)
    result = [[], []]
    for direction, section in enumerate(groups[offset::3]):
        entries = section.split("Klockan ")[1:]
        require(entries or "Inga avgångar" in section, "Missing accessible journeys")
        for entry in entries:
            start = re.match(r"(\d\d:\d\d) från (.*)", entry)
            require(start is not None, "Missing accessible origin")
            origin = re.split(r" \(|, ", start[2])[0].strip()
            calls = [(origin, start[1])]
            for name, minute in re.findall(r"(?:Avgår från|Ankommer till) ([^\n]+?)\s+klockan (\d\d:\d\d)", entry):
                calls.append((name.strip(), minute))
            require(len(calls) >= 2 and "Ankommer till" in entry, "Incomplete accessible trip")
            result[direction].append(calls)
    return result


def read_day(name, split, day, stops, pages, text):
    trips = [[], []]
    for n, page in enumerate(pages, 1):
        for headings, columns in tables(page, day, name.split("-")[1]):
            for column in expand(columns):
                calls = [(s, t) for s, t in zip(headings, column, strict=True) if t != "-"]
                trips[int(n >= split)].append((n, calls))
    expected = accessible(text, day)
    require([[calls for _, calls in group] for group in trips] == expected, f"PDF disagreement on {name} {day}")
    if name == "02Ronneby-4":
        # Each printed loop has one outward and one returning segment.
        require(not trips[1] and all([s for s, _ in c] == [*stops, stops[0]] for _, c in trips[0]),
                "Unexpected Ronneby loop")
        trips = [[(n, calls[i:i+2]) for n, calls in trips[0]] for i in [0, 1]]
    out = {}
    for direction, group, names in zip(("forward", "reverse"), trips, (stops, stops[::-1]), strict=True):
        blocks = {}
        for page, calls in group:
            by_stop = dict(calls)
            require(len(by_stop) == len(calls), "Repeated timed stop")
            require([s for s in names if s in by_stop] == [s for s, _ in calls if s in names], "Order mismatch")
            times = [by_stop.get(stop, "-") for stop in names]
            if any("05:00" <= t < "23:00" and t < u for t, u in zip(times, times[1:])):
                blocks.setdefault(page, []).append(" ".join(times))
        out[direction] = [{"page": page, "columns": columns} for page, columns in blocks.items()]
    return out


def evaluate(folder):
    from pypdf import PdfReader

    records, hashes = [], []
    for name, split, dates, headings in PLAN:
        area, route = name[2:].split("-")
        prefix = BASE + name.replace("-", "_") + "_260810_270613"
        grid = folder / f"{name}-grid.pdf"
        book = folder / f"{name}-text.pdf"
        hashes.extend(sha256(path.read_bytes()).hexdigest() for path in (grid, book))
        source = {"url": prefix + ".pdf", "sha256": hashes[-2],
                  "accessible": prefix + "_Tillganglig.pdf", "accessibleSha256": hashes[-1]}
        pages = PdfReader(grid).pages
        text = "\n".join(p.extract_text() for p in PdfReader(book).pages)
        stops = headings.split("|")
        old = read_day(name, split, FRIDAY if dates == CHRISTMAS else SATURDAY, stops, pages, text)
        later = old if dates == CONTROL else read_day(name, split, SUNDAY, stops, pages, text)
        records.append({"route": route, "area": area, "dates": list(dates), "source": source, "stops": stops,
                        "pairs": [[i, i + 1] for i in range(len(stops) - 1)], "old": old, "later": later})
    require(sha256("".join(hashes).encode()).hexdigest() == SOURCE_KEY, "Different timetable edition")
    return records


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pdf-dir", type=Path, required=True, help="Local directory containing the 14 operator PDFs")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    output = evaluate(args.pdf_dir)
    if args.check:
        expected = json.loads((HERE / "urban.json").read_bytes())
        require(json.dumps(output, sort_keys=True) == json.dumps(expected, sort_keys=True), "Urban data changed")
        print("Verified urban calls against all 14 published PDFs")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
