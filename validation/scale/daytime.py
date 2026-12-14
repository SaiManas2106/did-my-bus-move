"""Positive public planner evidence for the 19 December daytime line 8 selection."""
import argparse
import hashlib
import json
from pathlib import Path

from validation.independent.__main__ import require_identical
from .hasto import H, S, K, C, KEY, DAYS, IN, OUT, SIGN, direct, timings, require, r

HERE = Path(__file__).parent
DAY = DAYS[0]
QUERIES = {
    H: ['08:29', '10:59', '12:59', '14:59', '16:59', '20:29'],
    C: ['09:07', '11:07', '13:07', '15:07', '17:07', '21:07'],
}
# The second Kyrkogården call, at index 9, is an estimated intermediate
# time after the hospital. Only the earlier call at index 5 is timed.
POSITION = {H: [0, 4], C: [0, 5, 6, 13]}
NAMES = {H: [H, S], C: [C, K, S, H]}


def inspect(page, origin):
    path = IN if origin == H else OUT
    journeys = []
    for header, points, cells, estimates in direct(page):
        if not header.startswith(DAY + ' '):
            continue
        require(points, 'Missing itinerary')
        start = points[0][1][11:16]
        if not '05:00' <= start < '23:00':
            continue
        calls = timings(path, start)
        require(header == f'{DAY} Restid: 00:{path[-1][1]:02d} Byten: 0' and cells[3] == 'A A'
                and not cells[5] and cells[6].startswith('mot: '), 'Changed duration, bay or note')
        require(len(points) == len(calls), 'Different path length')
        for i, ((key, stamp, kind), (sid, clock, _)) in enumerate(zip(points, calls, strict=True)):
            require(key.endswith('|' + sid) and stamp == f'{DAY} {clock}:00' and kind == str(int(i == len(calls)-1)),
                    'Wrong route, date or stop sequence')
        labels = [p[0].split('|')[0] for p in points]
        clocks = [c[1] for c in calls]
        require(cells[2] == ' '.join(labels[:-1] + ['->', labels[-1]]) and
                cells[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]) and
                estimates == [clock for _, clock, estimated in calls if estimated],
                'Displayed stops, minutes or estimates changed')
        require([points[i][0] for i in POSITION[origin]] == [KEY[s] for s in NAMES[origin]],
                'Different timed stops')
        journeys.append([cells[6][5:], [clocks[i] for i in POSITION[origin]]])
    return journeys


def online():
    planner = r.RegionalPlanner()
    observations = []
    for origin, destination in ((H, S), (C, H)):
        choice = planner.select(origin, destination, DAY)
        fields = dict(choice.fields)
        require(fields.get('selPointFr') == KEY[origin] + '|0' and fields.get('selPointTo') == KEY[destination] + '|0'
                and fields.get('trafficmask') == '2', 'Wrong city bus selection')
        for minute in QUERIES[origin]:
            page = planner.search(choice, DAY, minute)
            observations.append(dict(origin=origin, minute=minute, journeys=inspect(page, origin)))
    return observations


def report(observations):
    grid, = [g for g in json.loads((HERE / 'urban.json').read_bytes()) if g['route'] == '8']
    group, = [g for g in json.loads((HERE / 'result.json').read_bytes())['groups'] if g['route'] == '8']
    cases = {(c['from'], c['to'], c['time']): c['id'] for c in group['cases'] if c['outcome'] == 'held'}
    require(grid['dates'] == group['dates'] == DAYS and grid['stops'] == [H, S, K, C]
            and len(cases) == len(group['cases']) == 93, 'Wrong original selection')
    require([(o['origin'], o['minute']) for o in observations] ==
            [(s, q) for s, window in QUERIES.items() for q in window], 'Different grouped searches')
    matched, journeys, paths = [], set(), {}
    for origin in QUERIES:
        names = NAMES[origin]
        inbound = origin == H
        path = IN if inbound else OUT
        paths[origin] = [[f'1000{sid}', offset, estimated] for sid, offset, estimated in path]
        require(POSITION[origin] == [i for i, (_, _, est) in enumerate(path) if not est], 'Lost timed station')
        direction = 'forward' if inbound else 'reverse'
        printed = [column.split() for block in grid['old'][direction] for column in block['columns']]
        for search in observations:
            if search['origin'] != origin:
                continue
            for sign, calls in search['journeys']:
                expected = [t for _, t, estimated in timings(path, calls[0]) if not estimated]
                require(calls == expected and sign == ('Centrum Långö' if inbound else SIGN),
                        'Unverified route pattern')
                require(sum(c[:2] == calls if inbound else c == calls for c in printed) == 1,
                        'No unique corresponding earlier column')
                key = origin, calls[0]
                require(key not in journeys, 'Repeated option')
                journeys.add(key)
                for i, (start, end) in enumerate(zip(names, names[1:])):
                    matched.append(cases[start, end, calls[i]])
    require(len(matched) == len(set(matched)), 'Repeated case')
    require(len(journeys) == 47 and set(matched) == set(cases.values()), 'Missing earlier evidence')
    return {
        'format': 'daytime-8/1', 'checked': '2026-12-14', 'date': DAY, 'route': '8',
        'planner': r.PLANNER, 'mode': 'city bus', 'passengerAlerts': False,
        'originalHolds': len(cases), 'journeys': len(journeys), 'corroborated': len(matched),
        'unmatched': sorted(set(cases.values()) - set(matched)), 'caseIds': matched,
        'plannerKeys': KEY, 'orderedPaths': paths, 'searches': observations,
    }


def check(saved, observations):
    evidence = report(observations)
    digest = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    require(digest == 'c6c6148b0e71b1233d8c9fc232f7bf1c96996c3d9ec77dc901c6c35fc92c142e',
            'Changed daytime evidence')
    require_identical(evidence, saved, 'Different saved line 8 observations')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--online', action='store_true')
    args = parser.parse_args()
    saved = json.loads((HERE / 'daytime.json').read_bytes())
    searches = online() if args.online else saved['searches']
    if args.check:
        check(saved, searches)
        print('Verified 47 line 8 journeys and 93 earlier boarding minutes. All original holds remain.')
    else:
        print(json.dumps(report(searches), ensure_ascii=False, indent=2))
