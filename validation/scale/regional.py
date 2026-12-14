"""Cross-read the larger test's five regional timetables, independently of predictions."""
import argparse
from functools import lru_cache
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re

FIXTURE_SHA256 = '3211bfa67ecdf97da52230d8c0ee766235be141fda139a270580ff54c7292d4e'
HERE = Path(__file__).parent
FRI = ['2026-12-18', '2026-12-25']
SAT = ['2026-12-19', '2026-12-26']
CONTROL = ['2026-12-19', '2027-01-02']
PLANS = [
    ('129', FRI, ['Kättilsmåla', 'Lyckeåborg', 'Augerums kyrka', 'Mölletorp']),
    ('174', FRI, ['Ledja', 'N Buggamåla', 'Strömsberg', 'Stengöl', 'Rödeby centrum']),
    ('240', FRI, ['Växjö station', 'Väckelsång centrum', 'Tingsryd terminal', 'Backaryd v.27', 'Backaryd',
                  'Ronneby resecentrum']),
    ('370', FRI, ['Tingsryd terminal', 'Asarum Storgatan', 'Sjukhuset', 'Karlshamns resecentrum']),
    ('150', FRI, ['Ronneby resecentrum', 'Listerby E22', 'Nättraby E22', 'Motellet', 'Bergåsa station',
                  'Karlskrona centrum']),
    ('150', SAT, ['Stadshuset Maxi', 'Ronneby resecentrum', 'Listerby E22', 'Nättraby E22', 'Bergåsa station',
                  'Karlskrona centrum']),
    ('150', CONTROL, ['Viggenområdet', 'Stadshuset Maxi', 'Ronneby resecentrum', 'Listerby E22',
                      'Nättraby E22', 'Bergåsa station', 'Karlskrona centrum']),
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pairs(line, dates, stops):
    result = list(combinations(range(len(stops)), 2))
    if line == '370':
        result.remove((0, 3))
    if line == '150':
        if dates == FRI:
            result.remove((0, 5))
            result.remove((1, 4))
        else:
            result = [(i, j) for i, j in result if i == 0]
    return [list(pair) for pair in result]


def files(line):
    prefix = 'Kustbussen' if line == '240' else 'Regionbuss'
    number = '240-840' if line == '240' else line
    address = f'https://www.blekingetrafiken.se/Print4Web/{prefix}/260810_270613/{prefix}_{number}_260810_270613'
    return number, address + '.pdf', address + '_Tillganglig.pdf'

DAYS = ['Måndag till fredag', 'Lördag', 'Söndag']
DAY = dict(zip(FRI + SAT + CONTROL, [0, 2, 1, 2, 1, 1]))
PAGES = {'129': 2, '174': 2, '240': 4, '370': 2, '150': 6}
NOTES = {
    'Stannar endast på angivna hållplatser': 'b',
    'Bussen fortsätter som linje 840': 'r',
    'Turen körs t.o.m 13 december': 'd',
    'Trafikstart 14 december': 'o',
    'Går även natt efter Alla helgons dag, Juldag, Långfredag och Valborgsmässoafton.': 'S',
}


@lru_cache(maxsize=None)
def read_pdfs(root, line):
    """The offline fixture check does not need these optional PDF dependencies."""
    import pdfplumber
    import pypdf

    number, url, accessible = files(line)
    grid = root / f'{number}-grid.pdf'
    text = root / f'{number}-text.pdf'
    source = dict(url=url, sha256=hashlib.sha256(grid.read_bytes()).hexdigest(),
                  accessible=accessible, accessibleSha256=hashlib.sha256(text.read_bytes()).hexdigest())
    with pdfplumber.open(grid) as document:
        pages = [page.extract_words(x_tolerance=1) for page in document.pages]
    prose = ' '.join(' '.join(page.extract_text() for page in pypdf.PdfReader(text).pages).split())
    require(len(pages) == PAGES[line], f'{line}: page count changed')
    require('Giltig perioden 10 aug 2026 – 13 juni 2027' in prose, f'{line}: period changed')
    return source, pages, prose


def rows(words):
    grouped = {}
    for word in sorted(words, key=lambda w: w['top']):
        y = word['top']
        key = next((k for k in grouped if abs(k - y) < 2.5), y)
        grouped.setdefault(key, []).append((word['text'], (word['x0'] + word['x1']) / 2))
    return [sorted(row, key=lambda w: w[1]) for row in grouped.values()]


def aligned(row, centers, empty):
    cells = [empty] * len(centers)
    used = set()
    for word, x in row:
        matches = [i for i, center in enumerate(centers) if abs(x - center) < 2]
        require(len(matches) == 1 and matches[0] not in used, f'Ambiguous grid cell {word}')
        cells[matches[0]] = word
        used.add(matches[0])
    return cells


def grid_columns(words, line, day, stops):
    """Read by the position of each line badge, preserving blank cells and service notes."""
    table = rows(words)
    require(table[0][1][0] == '2026-08-10–2027-06-13', f'{line}: grid date range')
    result = []
    current = None
    for i, row in enumerate(table):
        label = ' '.join(word for word, x in row)
        for k, name in enumerate(DAYS):
            if label.startswith(name):
                current = k
        if row[0][0] != 'Linje' or current != day:
            continue
        centers = [x for badge, x in row[1:]]
        chosen = [k for k, (badge, x) in enumerate(row[1:]) if badge == line]
        require(chosen and table[i + 1][0][0] == 'Anmärkning', f'{line}: header changed')
        notes = aligned(table[i + 1][1:], centers, '')
        times = {}
        for cells in table[i + 2:]:
            if cells[0][0] == 'Linje':
                break
            name = ' '.join(word for word, x in cells if x < 166)
            if name in stops:
                values = aligned([(word, x) for word, x in cells if x >= 166], centers, '-')
                require(name not in times, f'{line}: repeated stop row {name}')
                times[name] = [value.replace('.', ':') for value in values]
        require(list(times) == stops, f'{line}: grid order {list(times)} vs. {stops}')
        result.extend((notes[k], ' '.join(times[s][k] for s in stops)) for k in chosen)
    return result


def text_columns(prose, line, day, reverse, stops):
    """Read journeys in the accessible PDF without consulting grid coordinates or minutes."""
    parts = re.split(r'Avgångar (Måndag till Fredag|Lördag|Söndag)', prose)
    require([part.casefold() for part in parts[1::2]] == [d.casefold() for d in DAYS] * 2,
            f'{line}: invalid accessible sections')
    section = parts[2::2][day + 3 * reverse].strip()
    if section.startswith('Inga avgångar'):
        require('Klockan' not in section, f'{line}: contradictory empty section')
        return []
    require(section.startswith('Klockan '), f'{line}: missing journeys')
    result = []
    for journey in section.split('Klockan ')[1:]:
        first = re.match(r'(\d\d:\d\d) från (.+?)(?:, linje (\d+))?(?=, Snabbuss| Obs!| Avgår| Ankommer)', journey)
        require(first, f'{line}: invalid departure {journey[:70]}')
        time, name, number = first.groups()
        if line in ('150', '370'):
            require(number is None, f'{line}: unexpected route qualifier')
        elif number != line:
            require(number is not None, f'{line}: missing route qualifier')
            continue
        flags = [code for text, code in NOTES.items() if 'Obs! ' + text in journey]
        require(len(flags) == journey.count('Obs!') <= 1, f'{line}: unfamiliar service note')
        calls = [(name, time)]
        calls.extend(re.findall(r'(?:Avgår från|Ankommer till) (.+?) klockan (\d\d:\d\d)', journey))
        require(len(calls) == journey.count(' klockan ') + 1, f'{line}: unreadable stop')
        chosen = [(s, t) for s, t in calls if s in stops]
        times = dict(chosen)
        require([s for s, t in chosen] == [s for s in stops if s in times], f'{line}: stop order')
        result.append((flags[0] if flags else '', ' '.join(times.get(s, '-') for s in stops)))
    return result


def select(pages, prose, line, date, reverse, stops):
    day = DAY[date]
    if reverse:
        stops = stops[::-1]
    result = []
    observed = []
    for page, words in enumerate(pages, 1):
        if (page > len(pages) // 2) != reverse:
            continue
        readings = grid_columns(words, line, day, stops)
        observed.extend(readings)
        # All selected dates follow the 14 December change. Exclude overnight
        # columns only when no selected call falls in the boarding window.
        columns = [row for flag, row in readings if flag != 'd'
                   and any('05:00' <= time <= '22:59' for time in row.split())]
        if columns:
            result.append(dict(page=page, columns=columns))
    accessible = text_columns(prose, line, day, reverse, stops)
    require(observed == accessible, f'{line} {date} {reverse}: grid {observed} vs. text {accessible}')
    if not observed:
        require(day == 2 and line in ('129', '174'), f'{line}: unexpected empty section')
    return result


def generate(root):
    data = []
    for line, dates, stops in PLANS:
        source, pages, prose = read_pdfs(root, line)
        entry = dict(route=line, area='Regional', dates=dates, source=source,
                     stops=stops, pairs=pairs(line, dates, stops))
        for key, date in zip(('old', 'later'), dates):
            entry[key] = {way: select(pages, prose, line, date, way == 'reverse', stops)
                          for way in ('forward', 'reverse')}
        if line == '150' and dates == SAT:
            # S is printed on the Sunday trip, but 26 December is not one
            # of the special nights. Preserve the trip and withhold credit.
            entry['uncertain'] = [[5, 0, '22:15'], [4, 0, '22:21'], [3, 0, '22:31'],
                                  [2, 0, '22:39'], [1, 0, '22:51']]
        data.append(entry)
    return data


def questions(entry, key):
    minutes = []
    size = len(entry['stops'])
    for way in ('forward', 'reverse'):
        for block in entry[key][way]:
            for column in block['columns']:
                calls = column.split()
                require(len(calls) == size, column)
                times = [t for t in calls if t != '-']
                require(len(times) >= 2 and times == sorted(set(times)) and
                        all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', t) for t in times), column)
                for i, j in entry['pairs']:
                    start, end = (i, j) if way == 'forward' else (size - 1 - j, size - 1 - i)
                    if '05:00' <= calls[start] <= '22:59' and calls[end] != '-':
                        minutes.append((i, j, calls[start]) if way == 'forward' else (j, i, calls[start]))
    return minutes


def check(data):
    require(len(data) == len(PLANS), 'Missing regional selection')
    seen = set()
    totals = [0, 0, 0]
    for entry, (line, dates, stops) in zip(data, PLANS):
        require((entry['route'], entry['dates'], entry['stops']) == (line, dates, stops) and
                entry['pairs'] == pairs(line, dates, stops), 'Selection differs from REGIONAL.md')
        for i, j in entry['pairs']:
            pair = line, frozenset((stops[i], stops[j]))
            require(pair not in seen, f'Repeated regional pair {pair}')
            seen.add(pair)
        old = set(questions(entry, 'old'))
        later = set(questions(entry, 'later'))
        withheld = set(map(tuple, entry.get('uncertain', [])))
        require(withheld <= old & later, 'Invalid uncertainty marker')
        totals[0] += len(old - later)
        totals[1] += len((old & later) - withheld)
        totals[2] += len(withheld)
    require(totals == [531, 215, 5], f'Regional counts changed {totals}')
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    require(hashlib.sha256(canonical).hexdigest() == FIXTURE_SHA256,
            'Regional source, page, or reading has changed. Review before using.')
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf-dir', type=Path, help='Re-read the ten original PDFs in this directory.')
    parser.add_argument('--check', action='store_true', help='Compare against regional.json.')
    args = parser.parse_args()
    fixture = json.loads((HERE / 'regional.json').read_bytes()) if args.check else None
    if not args.check and not args.pdf_dir:
        parser.error('Supply --check, --pdf-dir, or both.')
    data = generate(args.pdf_dir) if args.pdf_dir else fixture
    missing, same, held = check(data)
    if args.check:
        require(data == fixture, 'PDF readings disagree with regional.json')
        method = 'PDF grid and accessible text' if args.pdf_dir else 'Offline fixture'
        print(f'{method} verified. {missing} absent, {same} same, {held} uncertain.')
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
