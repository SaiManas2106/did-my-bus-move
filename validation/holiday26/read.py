"""Audit the two timetable formats. Optional, requires pdfplumber and pypdf."""
from argparse import ArgumentParser
import re
import hashlib
import json
from pathlib import Path

import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).parent
DOCUMENTS = [
    "https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf",
    "https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613.pdf",
    "https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf"
]
# Timetables, selected stops and pages in the order old then holiday, both directions.
TABLES = [
    ("ronneby", "02Ronneby-1", "1",
     ["Fanjunkarevägen", "Kallinge torg", "Ronneby resecentrum", "Hjorthöjden"],
     [[[3], [7]], [[4], [8]]]),
    ("karlshamn", "03Karlshamn-1", "1",
     ["Svängsta centrum", "Asarum Storgatan", "Östralycke", "Sjukhuset"],
     [[[3], [8]], [[4], [9]]]),
    ("regional", "561", "561", ["Jämshög", "Näsum Genvägen", "Axeltorp", "Bromölla station"],
     [[[1, 2], [5, 6]], [[4], [8]]]),
]


def accessible(pdf, stops, day, reverse):
    text = "\n".join(p.extract_text() for p in PdfReader(pdf).pages)
    section = text.split("Avgångar " + day)[1 + reverse].split("Avgångar ")[0]
    columns = []
    for journey in section.split("Klockan ")[1:]:
        head = re.match(r"(\d\d:\d\d) från ([^,\n]+)", journey)
        times = {head[2].strip(): head[1]}
        for name, minute in re.findall(r"(?:Avgår från|Ankommer till) ([^\n]+?) +klockan (\d\d:\d\d)", journey):
            if name.strip() in times:
                raise ValueError(f"Repeated stop in {journey[:50]}")
            times[name.strip()] = minute
        row = [times.get(s, "-") for s in stops]
        if in_scope(row):
            columns.append(" ".join(row))
    return columns


def in_scope(row):
    return any("05:00" <= a < "23:00" and b != "-" for a, b in zip(row, row[1:]))


def expand(line):
    # The two unprefixed minute fields repeat until the next complete time.
    tokens = line.strip().replace(".", ":").split()
    if not any(len(t) == 2 for t in tokens):
        return tokens
    i = next(i for i, t in enumerate(tokens) if len(t) == 2)
    start, end = [int(a[:2]) * 60 + int(a[3:]) for a in (tokens[i - 1], tokens[i + 2])]
    pattern = list(map(int, tokens[i:i + 2]))
    repeated = [f"{m // 60:02}:{m % 60:02}" for m in range(start + 1, end) if m % 60 in pattern]
    if not repeated or list(map(lambda t: int(t[3:]), repeated[:2])) != pattern:
        raise ValueError(f"Unverified frequency block {line}")
    return tokens[:i] + repeated + tokens[i + 2:]


def grid(page, stops, town, number):
    lines = page.extract_text().splitlines()
    rows = []
    for stop in stops:
        values = [l[len(stop):] for l in lines if l.startswith(stop + " ") and re.search(r"\d\d\.\d\d", l)]
        # The second row is the F17 branch, aligned to the printed columns.
        if town == "ronneby" and number in (7, 8) and stop == "Fanjunkarevägen":
            first, second = [line.strip().replace(".", ":").split() for line in values]
            positions = [6, 8] if number == 7 else [9, 11, 13]
            for i, minute in zip(positions, second, strict=True):
                if first[i] != "-":
                    raise ValueError("Both branches serve a single column")
                first[i] = minute
            values = [" ".join(first)]
        if len(values) != 1:
            raise ValueError((stop, values))
        row = expand(values[0])
        if town == "ronneby" and number == 7 and stop == "Hjorthöjden":
            row.append("-")  # Last overnight trip starts further along the line.
        if town == "regional" and number == 6 and stop == "Jämshög":
            row.insert(1, "-")  # 14:58 ends at Näsum Genvägen.
        rows.append(row)
    return [" ".join(c) for c in zip(*rows, strict=True) if in_scope(c)]


def read(folder):
    result = {"format": "holiday-grids/1", "sources": {}, "groups": {}}
    for (group, name, line, stops, pages), url in zip(TABLES, DOCUMENTS, strict=True):
        file = folder / (name + "-grid.pdf")
        alternative = folder / (name + "-text.pdf")
        result["sources"][name] = {
            "url": url, "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            "accessible": url[:-4] + "_Tillganglig.pdf",
            "accessibleSha256": hashlib.sha256(alternative.read_bytes()).hexdigest(),
        }
        tab = {"document": name, "stops": stops}
        result["groups"][group] = {line: tab}
        with pdfplumber.open(file) as pdf:
            for i, period in enumerate(("old", "later")):
                day = "Söndag" if i else ("Måndag till Fredag" if line == "561" else "Lördag")
                tab[period] = {}
                for j, direction in enumerate(("forward", "reverse")):
                    order = stops[::-1] if j else stops
                    blocks = [{"page": p, "columns": grid(pdf.pages[p-1], order, group, p)} for p in pages[i][j]]
                    first = [c for b in blocks for c in b["columns"]]
                    second = accessible(alternative, order, day, j)
                    if first != second:
                        raise ValueError((group, period, direction, len(first), len(second),
                                          [(a, b) for a, b in zip(first, second) if a != b][:3]))
                    tab[period][direction] = blocks
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    opt = cli.parse_args()
    evidence = read(opt.folder)
    if json.loads((ROOT / "printed.json").read_bytes()) != evidence:
        raise ValueError("Timetable key changed")
    print("Both timetable readings and all six documents verified.")
