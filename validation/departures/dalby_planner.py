"""Verify direct planner journeys across the Dalby boundary without printed answers."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from validation.holiday26 import regional as r
from validation.holiday26.assisted import require
from validation.independent.__main__ import require_identical

FILE = Path(__file__).with_name('dalby.json')
PIN = 'db4e2d16821112a63baeb9559ef080a58e3d161fe6143c30981027c749144877'
OLD, NEW = '2026-12-18', '2027-01-01'
# Each tuple gives the search minute and the response slots used. Keep only the
# 22:02 itinerary in the last weekday window. Nothing later supplies evidence.
SEARCH = [
    ('B', OLD, [('06:18', '0123'), ('07:34', '0123'), ('08:58', '0123'), ('10:18', '0123'),
                ('11:38', '0123'), ('12:57', '0123'), ('14:16', '012'), ('18:31', '0123'),
                ('20:31', '0123'), ('22:10', '0')]),
    ('P', OLD, [('15:10', '0123'), ('16:32', '0123'), ('17:50', '0')]),
    ('D', OLD, [('05:37', '01')]),
    ('B', NEW, [('09:50', '0123'), ('13:50', '0123'), ('17:50', '0123'), ('21:50', '01')]),
    ('D', NEW, [('07:34', '1')]),
]
NAMES = ['Bergåsa station|10001036', 'NKT Arena Karlskrona Rosenholm|10001933',
         'Dalby Nättraby|10001414', 'Roslundavägen Nättraby|10001419', 'Nättraby hörnet|10001403']
PATH = ('10001036 10001037 10001020 10001021 10001022 10001408 10001409 10001402 10001429 10001933 '
        '10001489 10001385 10001412 10001413 10001414 10001415 10001491 10001419 10001418 10001417 10001403').split()
ORIGINS = {'B': NAMES[0], 'P': 'Galgamarkstrappan Karlskrona|10001135', 'D': NAMES[2]}
OPTIONS = {'selPriority': '1', 'selChangeTime': '2'}
NOTES = {'o': 'o - Anslutning till linje 153 vid hållplats Rosenholm.', 'T': 'T - Går skoldagar.'}


def inspect(page, code, day, minute, slots):
    form = dict(r.SearchForm(page).fields)
    expected = dict(selPointFr=ORIGINS[code] + '|0', selPointTo=NAMES[-1] + '|0',
                    inpDate=day, inpTime=minute, TrafficMask='2', selDirection='0')
    if code == 'P':
        expected.update(OPTIONS)
    require(expected.items() <= form.items(), 'Wrong search mode or date')
    tables = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    path = (['10001135'] if code == 'P' else []) + PATH[14 if code == 'D' else 0:]
    positions = [2, 3, 4] if code == 'D' else range(5)
    results = []
    for index in slots:
        body, = [s for n, s in tables if n == index]
        header, = re.findall(rf'<span [^>]*id="print-journeydate-{index}"[^>]*>(.*?)</span>', page, re.S)
        fields = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        values = [r.plain(s) for s in fields]
        require(len(fields) == 7 and 'stadsbuss.gif' in fields[0] and values[1] == '5'
                and values[3] == 'B A' and not values[5], 'Different line, platforms or notice')
        sign = re.fullmatch(r'(?:(o|T) )?mot: (Nättraby(?: Hasslö| Färmanstorp/Hasslö| Björkeryd)?|Centrum)', values[6])
        require(sign and (not sign[1] or NOTES[sign[1]] in r.plain(page)), 'Different sign or note')
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        require([p[0].split('|')[-1] for p in points] == path, 'Different directed path')
        names = [name.split('|')[0] for name, _, _ in points]
        clocks = [stamp[11:16] for _, stamp, _ in points]
        duration = r.minutes(clocks[-1]) - r.minutes(clocks[0])
        require(r.plain(header) == f'{day} Restid: 00:{duration:02d} Byten: 0' and 0 < duration < 60
                and values[2] == ' '.join(names[:-1] + ['->', names[-1]]) and clocks == sorted(clocks)
                and values[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]),
                'Unexpected date, duration, display or transfers')
        cells = [f for f in re.split(r'<br\s*/>', fields[4]) if f.strip()]
        selected = []
        for i, ((key, stamp, kind), cell) in enumerate(zip(points, cells, strict=True)):
            require(kind == str(int(i == len(points) - 1)) and stamp == f'{day} {clocks[i]}:00'
                    and clocks[i] in r.plain(cell), 'Wrong date, direction or time')
            if key in NAMES:
                require('<em' not in cell, 'Estimated selected call')
                selected.append((key, clocks[i]))
        require([s for s, _ in selected] == [NAMES[i] for i in positions], 'Changed timed stops')
        results.append([values[6], [t for _, t in selected]])
    return results


def collect(read):
    groups = []
    for code, day, windows in SEARCH:
        for minute, slots in windows:
            calls = inspect(read(code, day, minute), code, day, minute, slots)
            groups.append(dict(origin=code, day=day, minute=minute, slots=slots, journeys=calls))
    return dict(format='dalby-planner/1', checked='2026-12-15', passengerAlerts=False, planner=r.PLANNER,
                path=PATH, timed=NAMES, origins=ORIGINS, searches=groups)


def online():
    planner = r.RegionalPlanner()
    forms = {}

    def fetch(code, day, minute):
        if (code, day) not in forms:
            origin = {'B': 'Bergåsa station', 'P': 'Galgamarkstrappan', 'D': 'Nättraby Dalby'}[code]
            form = planner.select(origin, 'Nättraby hörnet', day)
            selection = dict(form.fields)
            require(selection.get('selPointFr') == ORIGINS[code] + '|0'
                    and selection.get('selPointTo') == NAMES[-1] + '|0' and selection.get('trafficmask') == '2',
                    'Unexpected city bus stop selection')
            forms[code, day] = form
        values = dict(inpDate=day, inpTime=minute, **(OPTIONS if code == 'P' else {}))
        return planner.fetch(r.RESULTS, forms[code, day].params(values))

    return collect(fetch)


def verify(data):
    require(data['passengerAlerts'] is False and data['path'] == PATH and data['timed'] == NAMES
            and data['origins'] == ORIGINS, 'Unexpected scope')
    counts = {(OLD, False): 45, (OLD, True): 2, (NEW, False): 14, (NEW, True): 1}
    expected = [(code, day, minute, slots) for code, day, windows in SEARCH for minute, slots in windows]
    seen = {OLD: set(), NEW: set()}
    for query, row in zip(expected, data['searches'], strict=True):
        code, day, _, slots = query
        require(query == tuple(row[k] for k in ('origin', 'day', 'minute', 'slots'))
                and len(row['journeys']) == len(slots), 'Changed planner window')
        for sign, calls in row['journeys']:
            values = [r.minutes(t) for t in calls]
            require(len(values) == (3 if code == 'D' else 5) and values == sorted(set(values))
                    and 300 <= values[0] < values[-1] <= 22 * 60 + 25 and sign
                    and values[-3] not in seen[day], 'Duplicate, disputed or incomplete journey')
            seen[day].add(values[-3])
            counts[day, code == 'D'] -= 1
    require(not any(counts.values()), 'Journey count changed')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', required=True)
    cli.add_argument('--online', action='store_true')
    raw = FILE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PIN, 'Different planner evidence')
    saved = json.loads(raw)
    verify(saved)
    if cli.parse_args().online:
        require_identical(online(), saved, 'Changed public planner observations')
    print('Verified 59 continuous line 5 paths and 3 early Dalby journeys. No passenger advice.')
