"""Read the public planner and two optional archived regional feeds. No operator credentials."""
from hashlib import sha256
import re
from zipfile import ZipFile

from validation.holiday26 import regional as r
from validation.holiday26.assisted import paths, require, rows

BT = 'a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341'
SK = '7741d11c4dc468d674ceaf70354689678d8190b5ec1b0c84a5b0963433104915'
NOTES = {
    's': 'Fortsätter som linje 122 mot Torhamn efter Jämjö Parkvägen.',
    'f': 'Fortsätter efter Rödeby centrum som linje 172.',
    'S': 'Går även natt efter Alla helgons dag, Juldag, Långfredag och Valborgsmässoafton.',
}
FOUR_STOPS = ["08:12", "09:12", "12:12", "16:52", "18:12"]
SEARCH = [
    ("2", "Sturkövägen", "Jämjö Parkvägen",
     [(d, t) for d in ("2026-12-17", "2026-12-31") for t in ("15:21", "16:01")]),
    ("4", "Uranvägen", "Spjutsbygd",
     [("2026-12-18", "08:12"), ("2026-12-18", "16:52"), ("2027-01-01", "08:12")]),
    ("4", "Uranvägen", "Rödebyholm",
     [(d, t) for d in ("2026-12-18", "2027-01-01") for t in FOUR_STOPS]),
    *(("5", a, b, [("2027-01-01", t), ("2026-12-25", t)]) for a, b, t in [
        ("Karlskrona centrum", "NKT Arena Karlskrona", "22:24"),
        ("Bergåsa station", "Nättraby hörnet", "22:31"),
        ("NKT Arena Karlskrona", "Roslundavägen", "22:40"),
        ("Nättraby Dalby", "Nättraby hörnet", "22:47"),
    ]),
    ("562", "Älmhult station", "Vilshult", [("2026-12-16", "17:23"), ("2027-01-13", "17:23")]),
]

# Planner IDs are distinct from the national station IDs and regional platform IDs.
ENDPOINTS = [
    ('10001139', '10001149'), ('10001101', '10001331'), ('10001101', '10001307'),
    ('10001601', '10001933'), ('10001036', '10001403'), ('10001933', '10001419'),
    ('10001414', '10001403'), ('7065130', '10006073'),
]


def journey(raw, number, line, day, query):
    """Check selected stop links against the displayed clocks and transfer count."""
    sel = raw["fields"]
    a, b = [sel['selPoint' + k].removesuffix('|0') for k in ('Fr', 'To')]
    require((a.split('|')[1], b.split('|')[1]) == ENDPOINTS[number]
            and sel['TrafficMask'] == ('1' if line == '562' else '2')
            and sel['selDirection'] == '0' and sel['inpDate'] == day and sel['inpTime'] == query,
            "Unexpected line, day, time or search stations")
    require((raw['line'], raw['date'], raw['query']) == (line, day, query), "Changed search")
    records = []
    for pos, item in enumerate(raw['rows']):
        cells, points = item['cells'], item['points']
        if len(cells) != 7:
            require(len(cells) == 14 and ' Byten: 1' in item['header']
                    and (number, query, pos) in {(1, '16:52', 0), (5, '22:40', 2)}, 'Changed transfers')
            continue  # These two results require a transfer and cannot prove a through journey.
        icon = 'regionbuss.gif' if line == '562' else 'stadsbuss.gif'
        require(item['icon'] == [icon] and cells[1] == line and not cells[5]
                and points[0][0] == a and points[-1][0] == b, "Wrong route, endpoints or notice")
        dates = points[0][1][:10]
        names = [name.split('|')[0] for name, _, _ in points]
        times = [stamp[11:16] for _, stamp, _ in points]
        code = cells[6].split('mot: ')[0].split()
        span = r.minutes(times[-1]) - r.minutes(times[0])
        require(0 < span < 60 and times == sorted(times)
                and item['header'] == f'{dates} Restid: 00:{span:02d} Byten: 0'
                and cells[2] == ' '.join(names[:-1] + ['->', names[-1]])
                and cells[4] == 'Avg: ' + ' '.join(times[:-1] + ['Ank:', times[-1]]),
                "Displayed and linked itinerary disagree")
        pieces = [s for s in re.split(r'<br\s*/>', item['raw_time']) if s.strip()]
        calls = []
        for i, ((key, stamp, kind), piece) in enumerate(zip(points, pieces, strict=True)):
            require(kind == str(int(i == len(points)-1)) and times[i] in r.plain(piece)
                    and stamp == dates + ' ' + times[i] + ':00', 'Stop clock differs')
            calls.append([key.split('|')[1], times[i], '<em>' in piece])
        require(not calls[0][2], 'Estimated boarding')
        for mark in code:
            if mark in NOTES:
                require(any(s.startswith(f'{mark} {mark} - ' + NOTES[mark]) for s in raw['notes']),
                        "Footnote meaning differs")
        records.append(dict(day=dates, sign=cells[6], bays=cells[3], calls=calls))
    require(records, 'Incomplete result')
    return dict(search=number, date=day, minute=query, direct=records)


def collect(pages):
    requests = [(n, line, day, at) for n, (line, _, _, times) in enumerate(SEARCH) for day, at in times]
    return [journey(page, *args) for page, args in zip(pages, requests, strict=True)]


def observations(page, line, day, at):
    sel = dict(r.SearchForm(page).fields)
    records = []
    for n, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        head, = re.findall(rf'<span [^>]*id="print-journeydate-{n}"[^>]*>(.*?)</span>', page, re.S)
        fields = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        records.append(dict(header=r.plain(head), cells=[r.plain(s) for s in fields],
                            points=points, raw_time=fields[4], icon=re.findall(r'[\w]+\.gif', fields[0])))
    notes = r.plain(page).split('Anm: ')[1:]
    return dict(line=line, date=day, query=at, fields=sel, notes=notes, rows=records)


def live():
    planner = r.RegionalPlanner()
    for line, origin, destination, times in SEARCH:
        def form(query, **values):
            return r.params(query, **values) if line == '562' else query.params(values)
        day, at = times[0]
        request = form(planner.form, inpPointFr=origin, inpPointTo=destination, inpDate=day, inpTime=at)
        selection = r.SearchForm(planner.fetch(r.PLANNER, request))
        for day, at in times:
            page = planner.fetch(r.RESULTS, form(selection, inpDate=day, inpTime=at))
            yield observations(page, line, day, at)

# Selected platforms only. Every service day is replayed from the complete regional file.
BLEKINGE = {
    '2': ('9011010002000000', '2026-12-17', ['9022010001139002', '9022010001149001'],
          {'15:21', '16:02', '16:22'}),
    '4': ('9011010000400000', '2026-12-18',
          ['9022010001101002', '9022010001304002', '9022010001307001'],
          {'08:13', '09:13', '12:13', '16:53', '18:13'}),
    '172': ('9011010017200000', '2026-12-18',
            ['9022010001304002', '9022010001307002', '9022010001331002'],
            {'08:23', '09:23', '12:23', '17:10', '18:23'}),
}
SKANE = ['9022012007022008', '9022012073015002', '9022012073047001', '9022012073039001', '9022012010015001']


def selected(z, line, route, day, platforms, times):
    agency, = [r['agency_id'] for r in rows(z, 'routes') if r['route_id'] == route
               and r['route_short_name'] == line and r['route_type'] == '700']
    require(agency == ('121120000000001001' if line == '562' else '100000000000000001'),
            'Changed regional operator')
    labels = {s['stop_id']: s['stop_name'] for s in rows(z, 'stops') if s['stop_id'] in platforms}
    answer = []
    for trip, sequence in paths(z, route, day):
        filtered = [s for s in sequence if s['stop_id'] in platforms]
        if not filtered or filtered[0]['stop_id'] != platforms[0] or filtered[0]['departure_time'][:5] not in times:
            continue
        indexes = [platforms.index(s['stop_id']) for s in filtered]
        require(indexes == sorted(set(indexes)), 'Repeated or out-of-order platform')
        calls = []
        for s in filtered:
            require(not s['pickup_booking_rule_id'] and not s['drop_off_booking_rule_id']
                    and s['arrival_time'] == s['departure_time'] and s['departure_time'].endswith(':00'),
                    'Changed service or clock')
            calls.append([s['stop_id'], labels[s['stop_id']], s['departure_time'][:5],
                          s['timepoint'], s['pickup_type'], s['drop_off_type']])
        answer.append(dict(trip=trip, calls=calls))
    return sorted(answer, key=lambda x: (x['calls'][0][2], x['trip']))


def regional(bt, sk):
    require(sha256(bt.read_bytes()).hexdigest() == BT and sha256(sk.read_bytes()).hexdigest() == SK,
            'Wrong regional archive')
    with ZipFile(bt) as z:
        records = {line: selected(z, line, *selection) for line, selection in BLEKINGE.items()}
    with ZipFile(sk) as z:
        for day in ['2026-12-16', '2027-01-13']:
            records['562/' + day] = selected(z, '562', '9011012056200000', day, SKANE, {'17:25'})
    return records


OPERATOR = {
    "source": "https://www.skanetrafiken.se/gw-timetables/Regionbuss/261213_270612/Regionbuss_562_261213_270612.pdf",
    "sha256": "aeb32ac10c422339844149fda41fcfc523340a1953be7490cd6f64961891bcd4",
    "page": 2,
    "from": "2026-12-13",
    "until": "2027-06-12",
    "rows": ["Älmhult station", "Loshult Kyrkan", "Hökön Ljungbacken", "Lönsboda busstation", "Vilshult",
             "Olofström resecentrum"],
    "minutes": ["17:25", "17:34", "17:43", "17:54", "18:07", "18:19"],
}


def check_operator(path):
    """Optional independent re-read of the six clocks in the original weekday column."""
    require(sha256(path.read_bytes()).hexdigest() == OPERATOR["sha256"], "Different Skånetrafiken PDF")
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[OPERATOR["page"] - 1]
        heading, separator, _ = page.extract_text().partition("lördag")
        require(separator and "562 Älmhult–Lönsboda–Olofström" in heading and "måndag–fredag" in heading
                and "13 december 2026–12 juni 2027" in heading, "Different operation or calendar")
        words = page.extract_words()
        lower, = [w["top"] for w in words if w["text"] == "lördag"]
        clock_column = []
        for name, minute in zip(OPERATOR["rows"], OPERATOR["minutes"], strict=True):
            left, right = name.split()[0], minute.replace(":", ".")
            cell, = [w for w in words if w["text"] == right and w["top"] < lower]
            row = [w for w in words if abs(w["top"] - cell["top"]) < 1]
            require(row[0]["text"] == left and " ".join(w["text"] for w in row).startswith(name + " "),
                    "Wrong stop row")
            clock_column.append(cell)
        require(max(w["x0"] for w in clock_column) - min(w["x0"] for w in clock_column) < 1 and
                clock_column == sorted(clock_column, key=lambda w: w["top"]), "Clocks span multiple journeys")
