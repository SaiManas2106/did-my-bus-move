"""Positive dated city bus evidence only. Keep the 93 line 8 questions on hold."""
import argparse
import json
from pathlib import Path
import re

from validation.holiday26 import regional as r
from validation.holiday26.assisted import require
from validation.independent.__main__ import require_identical

HERE = Path(__file__).parent
DAYS = ['2026-12-19', '2026-12-26']
H, S, K, C = ['Hästö', 'Sjukhuset huvudentrén', 'Kyrkogården', 'Karlskrona centrum']
KEY = {H: 'Hästö|10001091', S: 'Sjukhuset huvudentrén Karlskrona|10001072',
       K: 'Kyrkogården Karlskrona|10001073', C: 'Karlskrona centrum Parkgatan|10001601'}
# Station suffix, minutes from first stop, displayed as an estimate.
IN = [(1091, 0, False), (1090, 0, True), (1089, 1, True), (1936, 2, True), (1072, 5, False)]
OUT = [(1601, 0, False), (1600, 1, True), (1937, 2, True), (1134, 4, True), (1135, 4, True),
       (1073, 7, False), (1072, 8, False), (1074, 9, True), (1036, 9, True), (1073, 9, True),
       (1936, 10, True), (1089, 11, True), (1090, 11, True), (1091, 13, False)]
SIGN = 'Hästö via Sjukhuset huvudentrén'
# Positive direct options in the two result windows. Each row is a separate search.
SEARCHES = [
    (H, S, '12:29', 'AA', 'Centrum Långö', IN, '12:00 12:30 13:00 13:30', '11:30 12:30 13:30 14:30'),
    (C, H, '12:07', 'AA', SIGN, OUT, '11:38 12:08 12:38 13:08', '11:08 12:08 13:08 14:08'),
    (C, K, '12:07', 'AB', SIGN, OUT[:6], '12:08', '12:08'),
    (K, S, '12:14', 'BA', H, OUT[5:7], '11:45 12:15 12:45', '11:15 12:15 13:15'),
    (S, H, '12:15', 'AA', H, OUT[6:], '11:46 12:16 12:46 13:16', '11:16 12:16 13:16 14:16'),
]


def timings(path, minute):
    start = r.minutes(minute) - path[0][1]
    result = []
    for sid, offset, estimated in path:
        h, m = divmod(start + offset, 60)
        result.append((f'1000{sid}', f'{h:02d}:{m:02d}', estimated))
    return result


def direct(page):
    # The planner also offers alternatives with walking or a change on the same line.
    for number, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        if len(cells) != 7 or r.plain(cells[1]) != '8':
            continue
        header = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        require(len(header) == 1 and 'stadsbuss.gif' in cells[0], 'Wrong mode or missing journey date')
        yield r.plain(header[0]), points, [r.plain(c) for c in cells], re.findall(r'<em>(.*?)</em>', cells[4])


def check_page(page, search, day):
    origin, destination, _, bays, sign, path, *windows = search
    options = list(direct(page))
    minutes = windows[DAYS.index(day)].split()
    require(len(options) == len(minutes), 'Changed direct result window')
    for minute, (header, points, cells, estimates) in zip(minutes, options, strict=True):
        calls = timings(path, minute)
        span = path[-1][1] - path[0][1]
        require(header == f'{day} Restid: 00:{span:02d} Byten: 0' and cells[3] == ' '.join(bays)
                and not cells[5] and cells[6] == 'mot: ' + sign, 'Wrong journey details')
        require(len(points) == len(calls) and points[0][0] == KEY[origin] and points[-1][0] == KEY[destination],
                'Wrong endpoints or route length')
        for i, ((key, stamp, kind), (sid, clock, _)) in enumerate(zip(points, calls, strict=True)):
            require(key.endswith('|' + sid) and stamp == f'{day} {clock}:00' and kind == str(int(i == len(calls)-1)),
                    'Wrong stop order, date or time')
        labels = [p[0].split('|')[0] for p in points]
        clocks = [c[1] for c in calls]
        require(cells[2] == ' '.join(labels[:-1] + ['->', labels[-1]]) and
                cells[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]) and
                estimates == [clock for _, clock, estimated in calls if estimated],
                'Displayed stops, minutes or estimates changed')


def online():
    planner = r.RegionalPlanner()
    for search in SEARCHES:
        origin, destination, minute = search[:3]
        choice = planner.select(origin, destination, DAYS[0])
        fields = dict(choice.fields)
        require(fields.get('selPointFr') == KEY[origin] + '|0' and fields.get('selPointTo') == KEY[destination] + '|0'
                and fields.get('trafficmask') == '2', 'Wrong city bus selection')
        for day in DAYS:
            check_page(planner.search(choice, day, minute), search, day)


def report():
    grids = json.loads((HERE / 'urban.json').read_bytes())
    groups = json.loads((HERE / 'result.json').read_bytes())['groups']
    grid, = [g for g in grids if g['route'] == '8']
    group, = [g for g in groups if g['route'] == '8']
    require(grid['dates'] == group['dates'] == DAYS and grid['stops'] == [H, S, K, C]
            and grid['pairs'] == [[0, 1], [1, 2], [2, 3]], 'Wrong reference')
    cases = {(c['from'], c['to'], c['time']): c['id'] for c in group['cases'] if c['outcome'] == 'held'}
    require(len(cases) == len(group['cases']) == 93, 'Different original holds')
    observations, matched = [], []
    for origin, destination, query, bays, sign, path, *windows in SEARCHES:
        inbound = origin == H
        order = grid['stops'] if inbound else grid['stops'][::-1]
        a, b = order.index(origin), order.index(destination)
        for day, period, window in zip(DAYS, ('old', 'later'), windows, strict=True):
            blocks = grid[period]['forward' if inbound else 'reverse']
            columns = [row.split() for block in blocks for row in block['columns']]
            choices = []
            for t in window.split():
                calls = timings(path, t)
                timed = [clock for _, clock, estimated in calls if not estimated]
                require(sum(c[a:b+1] == timed for c in columns) == 1, 'Planner disagrees with print')
                if period == 'old' and b == a + 1:
                    matched.append(cases[origin, destination, t])
                choices.append(timed)
            observations.append(dict(date=day, origin=origin, destination=destination, time=query,
                                     bays=bays, headsign=sign, timedCalls=choices))
    require(len(set(matched)) == 12 and len(matched) == 12, 'Different spot check')
    return dict(format='hasto/1', checked='2026-12-14', route='8', planner=r.PLANNER,
                passengerAlerts=False, holds=93, checkedOldIds=matched, plannerKeys=KEY,
                outboundAtNoon=timings(OUT, '12:08'), searches=observations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--online', action='store_true')
    args = parser.parse_args()
    evidence = report()
    if args.online:
        online()
    if args.check:
        require_identical(evidence, json.loads((HERE / 'hasto.json').read_bytes()), 'Changed line 8 spot check')
        print('Verified line 8 spot check. All 93 original questions remain held.')
    else:
        print(json.dumps(evidence, ensure_ascii=False, indent=2))
