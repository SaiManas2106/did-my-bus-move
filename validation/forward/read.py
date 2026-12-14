"""Cross-check selected printed columns against the accessible operator PDFs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import pdfplumber
from validation.holiday26.read import accessible, expand, in_scope

HERE = Path(__file__).parent
# Selected calls and page numbers from the protocol. Dates are locked below.
TABLES = {
    "3": ("weekend", ["2027-01-02", "2027-01-03"],
          ["Bastasjö", "Spandelstorp", "Lyckeby centrum", "Amiralen", "Gullberna"],
          [([4, 5], [11]), ([6], [12])]),
    "6": ("holiday", ["2026-12-19", "2027-01-01"],
          ["Verkö färjeterminalen", "Verkö", "Knösö", "Lyckeby centrum", "Amiralen"],
          [([2], [7]), ([3], [8])]),
    "153": ("control", ["2026-12-15", "2027-01-12"],
            ["Björkeryd", "Gillabro Karlskrona", "Bränteknuva vsk", "Harstorp",
             "Allatorp norra", "Allatorps gård", "Allatorp", "Rosenholm"],
            [([1], [2])] * 2),
    "171": ("control", ["2026-12-15", "2027-01-12"],
            ["N Flymen", "Fjärdsjömåla", "Stubbelycke", "Rödeby centrum"],
            [([1], [2])] * 2),
}


def expand_all(line):
    """Expand each two-minute pattern between full times, rolling into later hours."""
    for _ in range(2):
        fields = expand(line)
        if not any(len(f) == 2 for f in fields):
            return fields
        line = " ".join(fields)
    raise ValueError(f"Unverified repetition in {line}")


def grid(page, stops, line, day):
    # On line 6 page 2 the Saturday grid starts below a weekday section.
    text = page.extract_text().split(day.replace("Fredag", "fredag") + "\n")[-1]
    title = next(x for x in text.splitlines() if x.startswith("Linje "))
    header = title.split()[1:]
    rows = []
    for stop in stops:
        value, = [s[len(stop):].strip() for s in text.splitlines()
                  if s.startswith(stop + " ") and re.match(r"^\d\d\.\d\d", s[len(stop):].strip())]
        values = expand_all(value)
        if line in ("153", "171"):
            # Connection columns on 4 and 5 share one timepoint with the tested lines.
            shared = "Rosenholm" if line == "153" else "Rödeby centrum"
            if stop == shared:
                values = [v for n, v in zip(header, values, strict=True) if n == line]
            if line == "153" and page.page_number == 1 and len(values) == 1:
                values.insert(0, "-")  # The first journey starts at Allatorp norra.
            if len(values) != header.count(line):
                raise ValueError("Missing selected control column")
        elif set(header) != {line}:
            raise ValueError("Unexpected city connection")
        elif line == "6" and page.page_number == 7 and stop == "Verkö färjeterminalen":
            values.extend(["-"] * 4)  # Four late journeys end at Verkö.
        rows.append(values)
    return [" ".join(c) for c in zip(*rows, strict=True) if in_scope(c)]


def read(folder):
    result = {"format": "forward-grids/1", "sources": {}, "groups": {}, "dates": {}}
    for line, (group, dates, stops, pages) in TABLES.items():
        name = "forward-" + line
        file, other = (folder / f"{name}-{suffix}.pdf" for suffix in ("grid", "text"))
        mode = "Regionbuss" if group == "control" else "Stadsbuss"
        stem = "Regionbuss" if group == "control" else "Stadsbuss_01Karlskrona"
        url = f"https://www.blekingetrafiken.se/Print4Web/{mode}/260810_270613/{stem}_{line}_260810_270613.pdf"
        result["sources"][name] = {
            "url": url, "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            "accessible": url[:-4] + "_Tillganglig.pdf",
            "accessibleSha256": hashlib.sha256(other.read_bytes()).hexdigest(),
        }
        tab = {"document": name, "stops": stops}
        result["dates"][group] = dates
        result["groups"].setdefault(group, {})[line] = tab
        with pdfplumber.open(file) as pdf:
            for i, period in enumerate(("old", "later")):
                day = "Måndag till Fredag" if group == "control" else ("Söndag" if i else "Lördag")
                tab[period] = {}
                for j, direction in enumerate(("forward", "reverse")):
                    order = stops[::-1] if j else stops
                    blocks = [{"page": p, "columns": grid(pdf.pages[p-1], order, line, day)} for p in pages[i][j]]
                    first = [c for b in blocks for c in b["columns"]]
                    second = accessible(other, order, day, j)
                    if first != second or not first:
                        raise ValueError((group, period, direction, len(first), len(second),
                                          [(a, b) for a, b in zip(first, second) if a != b][:3]))
                    tab[period][direction] = blocks
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    evidence = read(cli.parse_args().folder)
    if json.loads((HERE / "printed.json").read_bytes()) != evidence:
        raise ValueError("Timetables or readings differ")
    print("Both readings match on all four lines. Eight document hashes verified.")
