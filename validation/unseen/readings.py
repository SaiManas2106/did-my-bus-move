"""Reproduce the unseen printed references without any prediction or archive inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
# Stop order follows the forward grid. Indices refer to that order in both directions.
TABLES = {
    "3": ("holiday", ["Bastasjö", "Spandelstorp", "Lyckeby centrum", "Gullberna", "Bergåsa station"],
          [[0, 2], [1, 4], [3, 4]], {"Lördag": [[4, 5], [11]], "Söndag": [[6], [12]]}),
    "6": ("holiday", ["Verkö", "Knösö", "Lyckeby centrum", "Bergåsa station"],
          [[1, 3], [0, 2]], {"Lördag": [[2], [7]], "Söndag": [[3], [8]]}),
    "682": ("control", ["Biskopsmåla", "Norra Vilboken"], [[0, 1]], {"Lördag": [[1], [2]]}),
    "630": ("supplement", ["Olofströms resecentrum", "Kylinge"], [[0, 1]], {"Lördag": [[2], [4]]}),
}
DATES = {
    "holiday": ["2026-12-19", "2026-12-26"],
    "control": ["2026-12-19", "2027-01-02"],
    "supplement": ["2026-12-19", "2027-01-02"],
}


def expand(row):
    """Expand two printed minutes per hour, bounded by explicit full times."""
    tokens = row.replace(".", ":").split()
    if not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d|[0-5]\d", t) for t in tokens):
        raise ValueError(f"Unverified time or missing stop in {row}")

    def convert(t):
        return int(t[:2]) * 60 + int(t[3:])

    while any(len(t) == 2 for t in tokens):
        i = next(i for i, t in enumerate(tokens) if len(t) == 2)
        if i == 0 or i + 2 >= len(tokens) or len(tokens[i + 1]) != 2 or len(tokens[i + 2]) != 5:
            raise ValueError(f"Unbounded repeat in {row}")
        left, right = convert(tokens[i - 1]), convert(tokens[i + 2])
        pattern = tokens[i:i + 2]
        added = [f"{m // 60:02}:{m % 60:02}" for m in range(left + 1, right) if f"{m % 60:02}" in pattern]
        if len(added) < 2 or any(t[3:] != pattern[j % 2] for j, t in enumerate(added)):
            raise ValueError(f"Invalid repeat in {row}")
        tokens[i:i + 2] = added
    return tokens


def grid(page, stops, day, line):
    """Read each stop row and transpose the complete grid including out-of-window journeys."""
    block = page.extract_text().split(day + "\n")[1].split("Söndag\n")[0]
    if line == "682":
        # Both Saturday pages show one telephone-marked column and no line number.
        expected = "14.28" if page.page_number == 2 else "09.25"
        if ("Linje\nAnmärkning" not in block or "endast efter förbeställning" not in block
                or f"Biskopsmåla {expected}\n" not in block or re.search(r"Norra Vilboken \d", block)):
            raise ValueError("Check Saturday booking restrictions on 682")
        return []
    head = next(s for s in block.splitlines() if s.startswith("Linje "))
    if set(head.split()[1:]) != {line}:
        raise ValueError("Unexpected line or connection")
    rows = []
    for stop in stops:
        # Distinguish Verkö from Verkö färjeterminalen.
        raw, = re.findall(rf"^{re.escape(stop)} (\d\d\.\d\d.*)$", block, flags=re.MULTILINE)
        if len(raw.split()) != len(head.split()) - 1:
            raise ValueError(f"Grid alignment at {stop}")
        rows.append(expand(raw))
    return [" ".join(c) for c in zip(*rows, strict=True)]


def accessible(text, stops, day, reverse, line):
    """Read journey paragraphs separately and require one ordered visit per selected stop."""
    sections = [s for s in text.split("Avgångar ") if s.startswith(day + "\n")]
    if len(sections) != 2:
        raise ValueError(f"Missing direction for {day} on {line}")
    journeys = sections[reverse].split("Klockan ")[1:]
    if line == "682":
        only, = journeys
        if "endast efter förbeställning" not in only or "Norra Vilboken" in only:
            raise ValueError("Unexpected Saturday trip on 682")
        return []
    columns = []
    for journey in journeys:
        first = re.match(r"(\d\d:\d\d) från ([^,\n]+)", journey)
        calls = [(first[2].strip(), first[1])] + [
            (name.strip(), minute)
            for name, minute in re.findall(r"(?:Avgår från|Ankommer till) ([^\n]+?) +klockan (\d\d:\d\d)", journey)
        ]
        selected = [(s, t) for s, t in calls if s in stops]
        if [s for s, _ in selected] != stops:
            raise ValueError(f"Check ordered visits for {selected}")
        times = [t for _, t in selected]
        if times != sorted(set(times)) or ("05:00" <= times[0] < "23:00" and "Obs!" in journey):
            raise ValueError(f"Check times and notes on {line}, {day}, {times}")
        columns.append(" ".join(times))
    return columns


def read(folder):
    import pdfplumber
    from pypdf import PdfReader

    result = {"format": "unseen-grids/1", "sources": {}, "groups": {}, "dates": DATES}
    for line, (group, stops, pairs, pages) in TABLES.items():
        name = f"unseen-{line}"
        file, other = (folder / f"{name}-{suffix}.pdf" for suffix in ("grid", "text"))
        mode = "Stadsbuss" if group == "holiday" else "Regionbuss"
        stem = "Stadsbuss_01Karlskrona" if group == "holiday" else "Regionbuss"
        url = f"https://www.blekingetrafiken.se/Print4Web/{mode}/260810_270613/{stem}_{line}_260810_270613.pdf"
        result["sources"][name] = {
            "url": url, "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            "accessible": url[:-4] + "_Tillganglig.pdf",
            "accessibleSha256": hashlib.sha256(other.read_bytes()).hexdigest(),
        }
        tab = {"document": name, "stops": stops, "pairs": pairs}
        result["groups"].setdefault(group, {})[line] = tab
        text = "\n".join(p.extract_text() for p in PdfReader(other).pages)
        with pdfplumber.open(file) as pdf:
            for period in ("old", "later"):
                day = "Söndag" if group == "holiday" and period == "later" else "Lördag"
                tab[period] = {}
                for j, direction in enumerate(("forward", "reverse")):
                    order = stops[::-1] if j else stops
                    blocks = [{"page": p, "columns": grid(pdf.pages[p-1], order, day, line)}
                              for p in pages[day][j]]
                    first = [c for b in blocks for c in b["columns"]]
                    second = accessible(text, order, day, j, line)
                    if first != second or bool(first) != (line != "682"):
                        raise ValueError((line, period, direction, len(first), len(second),
                                          [(a, b) for a, b in zip(first, second) if a != b][:3]))
                    origins = [len(order) - 1 - b if j else a for a, b in pairs]
                    for block in blocks:
                        block["columns"] = [c for c in block["columns"]
                                            if any("05:00" <= c.split()[o] < "23:00" for o in origins)]
                    tab[period][direction] = blocks
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    if read(cli.parse_args().folder) != json.loads((HERE / "reference.json").read_bytes()):
        raise ValueError("Timetables or readings differ")
    print("Both formats match for four lines. Eight document hashes verified.")
