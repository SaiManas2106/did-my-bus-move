"""Follow up five linked line 150 holds without changing any benchmark label."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from validation.holiday26 import regional as r
from validation.holiday26.assisted import rows, require
from validation.independent.__main__ import require_identical
from validation.integrity import SNAPSHOTS, verify
from validation.remaining.short import BOARD, fetch

HERE = Path(__file__).parent
OLD, SPECIAL, LATER = DAYS = ['2026-12-19', '2026-12-25', '2026-12-26']
IDS = ['740023372', '740001537', '740023351', '740024393', '740000069', '740032211']
CASES = ['S2304', 'S2284', 'S2264', 'S2244', 'S2224']
NAMES = ['Karlskrona centrum', 'Bergåsa station', 'Nättraby E22', 'Listerby E22',
         'Ronneby Resecentrum', 'Stadshuset Maxi']
KEYS = ['Karlskrona centrum Parkgatan|10001601', 'Bergåsa station|10001036', 'Nättraby E22|10001404',
        'Listerby E22|10002301', 'Ronneby Resecentrum|10002000', 'Ronneby Stadshuset/Maxi|10002023']
BAYS = 'ABBABB'
PLATFORMS = ['9022010001601001', '9022010001036002', '9022010001404002', '9022010002301001',
             '9022010002000002', '9022010002023002']
REGIONAL = 'a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341'
NOTE = 'S - Går även natt efter Alla helgons dag, Juldag, Långfredag och Valborgsmässoafton.'
# Complete order between the endpoints, as shown by the planner. Intermediate
# estimates need not equal rounded national times. Compare only published calls.
POINTS = ('1601 1600 1937 1134 1135 1036 1037 1020 1021 1022 1408 1409 1402 1404 1405 1406 1407 '
          '2081 2113 2301 2109 2108 2107 2106 2105 2104 2103 2115 2101 2100 2000 92001 2021 2022 2023')
PATH = ['10' + n.zfill(6) for n in POINTS.split()]
TIMES = ['22:15', '22:21', '22:31', '22:39', '22:51', '22:56']
# Full direct search windows, including the first subsequent calendar day.
WINDOWS = {
    OLD: [(19, 21), (19, 22), (20, 0), (20, 2)],
    SPECIAL: [(25, 21), (25, 22), (26, 0), (26, 2)],
    LATER: [(26, 21), (27, 6), (27, 7), (27, 9)],
}


def options(day, start):
    for date, hour in WINDOWS[day]:
        minutes = [18, 25, 35, 43, 54, 59] if date == 27 else [15, 21, 31, 39, 51, 56]
        yield dict(date=f'2026-12-{date}', calls=[f'{hour:02d}:{m:02d}' for m in minutes[start:]],
                   note='S' if day == SPECIAL and hour != 21 else '',
                   towards='Ronneby Kallinge F17' if hour == 6 else 'Ronneby Kallinge')


def check_search(page, day, i):
    expected = list(options(day, i))
    observed = list(r.unpack(page))
    require(len(observed) == len(expected), 'Unexpected planner window')
    for target, (headers, points, cells, icons, estimates) in zip(expected, observed, strict=True):
        date, calls = target['date'], target['calls']
        duration = r.minutes(calls[-1]) - r.minutes(calls[0])
        require(headers == [f'{date} Restid: 00:{duration:02d} Byten: 0'] and
                icons == ['regionbuss.gif'] and cells[1] == '150' and not cells[5],
                'Wrong date, duration, service or traffic notice')
        names = [name.split('|')[0] for name, _, _ in points]
        clocks = [stamp[11:16] for _, stamp, _ in points]
        path = [name.split('|')[-1] for name, _, _ in points]
        require(path == PATH[PATH.index(KEYS[i].split('|')[-1]):], 'Different itinerary')
        require(cells[2] == ' '.join(names[:-1] + ['->', names[-1]]) and
                cells[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]) and
                clocks == sorted(clocks), 'Inconsistent stop display')
        for k, (name, stamp, kind) in enumerate(points):
            require(stamp == f'{date} {clocks[k]}:00' and kind == str(int(k == len(points)-1)),
                    'Different date or direction')
        selected = [(key, clock) for (key, _, _), clock in zip(points, clocks, strict=True) if key in KEYS]
        require(selected == list(zip(KEYS[i:], calls, strict=True)) and not set(calls).intersection(estimates),
                'Missing, changed or estimated boarding or alighting')
        sign = ('S ' if target['note'] else '') + 'mot: ' + target['towards']
        require(cells[3] == BAYS[i] + ' B' and cells[6] == sign and
                (not target['note'] or NOTE in r.plain(page)), 'Different platform, direction or note')


def check_board(page, day, i, minute):
    fields = dict(r.SearchForm(page).fields)
    require(fields.get('inpSingleStation_ajax') == fields.get('selSingleStation') == KEYS[i] + '|0'
            and fields.get('inpTimeSingleStation') == minute and fields.get('inpDateSingleStation') == day
            and fields.get('selDirectionSingleStation') == str(int(i == 5))
            and ('Ingen resa hittad!' if day == LATER else day) in r.plain(page),
            'Wrong board query')
    results = []
    for row in re.findall(r'<tr class="spot-row[^"]*">(.*?)</tr>', page, re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S)
        if len(cells) == 1 and 'colspan="7"' in row:
            note = r.plain(cells[0])
            require(not note or (day == SPECIAL and note == NOTE) or
                    note.startswith('Tider angivna med kursiv stil'), 'New board notice')
            continue
        require(len(cells) == 7 and 'regionbuss.gif' in cells[0], 'New board service')
        results.append([r.plain(c) for c in cells[1:]])
    expected = ['150', TIMES[i], '', BAYS[i], 'Kallinge' if i == 5 else 'Ronneby Kallinge',
                'S' if day == SPECIAL else '']
    require(results == [expected] * {OLD: 1, SPECIAL: 3, LATER: 0}[day] and
            'Tider angivna med kursiv stil' in r.plain(page), 'Changed or incomplete station board')


def online():
    planner = r.RegionalPlanner()
    for i, minute in enumerate(TIMES[:-1]):
        fields = r.params(planner.form, inpPointFr=NAMES[i], inpPointTo=NAMES[-1], inpDate=OLD, inpTime='12:30')
        choice = r.SearchForm(planner.fetch(r.PLANNER, fields))
        selected = dict(choice.fields)
        require(selected.get('selPointFr') == KEYS[i] + '|0' and selected.get('selPointTo') == KEYS[-1] + '|0'
                and selected.get('trafficmask') == '1', 'Changed planner station or mode')
        for day in DAYS if i == 0 else (OLD, LATER):
            page = planner.fetch(r.RESULTS, r.params(choice, inpDate=day, inpTime=minute))
            check_search(page, day, i)
            if i == 0:
                for k, hm in [(0, '22:10'), (5, '22:55')]:
                    fields = r.params(r.SearchForm(page), selSingleStation=KEYS[k] + '|0',
                                      inpDateSingleStation=day, inpTimeSingleStation=hm,
                                      selDirectionSingleStation=str(int(k == 5)), cmdAction='search')
                    check_board(fetch(planner, BOARD, fields), day, k, hm)


def expected_trips():
    return {
        OLD: {'21': ['107150000058000001'], '22': ['107150000060000001']},
        SPECIAL: {'21': ['107150000082000001'], '22': [f'10{n}150000084000001' for n in (0, 1, 2, 7)]},
        LATER: {'21': ['107150000082000001']},
    }


def archive(file, regional=False):
    """Check all active line variants for any of the five legs, including short journeys."""
    ids = PLATFORMS if regional else IDS
    with ZipFile(file) as z:
        stations = {s['stop_id']: s for s in rows(z, 'stops')}
        require([stations[s]['stop_name'] for s in ids] == NAMES, 'Changed station identity')
        if regional:
            require(''.join(stations[s]['platform_code'] for s in ids) == BAYS, 'Different bay')
        agency = '100000000000000001' if regional else '258'
        routes = {s['route_id'] for s in rows(z, 'routes')
                  if s['route_short_name'] == '150' and s['agency_id'] == agency}
        trips = {t['trip_id']: t['service_id'] for t in rows(z, 'trips') if t['route_id'] in routes}
        services = set(trips.values())
        weekdays = 'monday tuesday wednesday thursday friday saturday sunday'.split()
        calendar = [s for s in rows(z, 'calendar') if s['service_id'] in services]
        require(len(calendar) == len(services) and all(s[k] == '0' for s in calendar for k in weekdays),
                'Unexpected recurring schedule')
        by_date = {d.replace('-', ''): d for d in DAYS}
        active = defaultdict(set)
        for record in rows(z, 'calendar_dates'):
            service, date = record['service_id'], record['date']
            if service in services and date in by_date:
                require(record['exception_type'] == '1' and by_date[date] not in active[service],
                        'Unexpected date exception')
                active[service].add(by_date[date])
        calls = defaultdict(list)
        for c in rows(z, 'stop_times'):
            if c['stop_id'] in ids and c['trip_id'] in trips and active[trips[c['trip_id']]]:
                calls[c['trip_id']].append(c)
    seen = {d: {} for d in DAYS}
    for tid, points in sorted(calls.items()):
        points.sort(key=lambda c: int(c['stop_sequence']))
        if not any(a['stop_id'] != ids[-1] and b['stop_id'] == ids[-1]
                   and '21' <= a['departure_time'][:2] < '24'
                   for j, a in enumerate(points) for b in points[j+1:]):
            continue
        hour = points[0]['departure_time'][:2]
        require([c['stop_id'] for c in points] == ids, 'Different late journey or short working')
        for k, point in enumerate(points):
            require(point['arrival_time'] == point['departure_time'] == hour + TIMES[k][2:] + ':00'
                    and (point['drop_off_type'] == '0' if k == 5 else point['pickup_type'] == '0')
                    and not point.get('pickup_booking_rule_id') and not point.get('drop_off_booking_rule_id'),
                    'Different time or boarding rule')
        for day in active[trips[tid]]:
            seen[day].setdefault(hour, []).append(tid)
    require(seen == expected_trips(), 'Changed late direct services')


def report():
    results = json.loads((HERE / 'result.json').read_bytes())
    selected = [(g['route'], g['dates'], c) for g in results['groups']
                for c in g['cases'] if c['outcome'] == 'uncertain']
    require(len(selected) == 5, 'Changed number of holds')
    for i, (line, dates, c) in enumerate(reversed(selected)):
        require(line == '150' and dates == [OLD, LATER] and c['id'] == CASES[i]
                and c['from'].casefold() == NAMES[i].casefold() and c['to'] == NAMES[-1]
                and c['time'] == TIMES[i] and c['decision'] == 'warn' and c['retained'] is None,
                'Wrong first-run case')
    verify(HERE / 'fixtures', SNAPSHOTS['scale'])
    for stamp in SNAPSHOTS['scale']:
        archive(HERE / 'fixtures' / f'blekinge-{stamp}.zip')
    return {
        'format': 'late-150/1', 'checked': '2026-12-14', 'route': '150',
        'planner': r.PLANNER, 'board': BOARD, 'mode': 'regional bus',
        'passengerAlerts': False, 'originalCasesRemainUncertain': CASES,
        'stops': [dict(national=sid, planner=KEYS[i], platform=PLATFORMS[i], bay=BAYS[i])
                  for i, sid in enumerate(IDS)],
        'searches': [dict(date=day, case=CASES[i], fromId=IDS[i], toId=IDS[-1], minute=TIMES[i],
                          choices=list(options(day, i)))
                     for i in range(5) for day in (DAYS if i == 0 else (OLD, LATER))],
        'boardRows': [dict(date=d, departureFrom='22:10', arrivalFrom='22:55', note='S' if d == SPECIAL else '',
                           departures=['22:15'] * n, arrivals=['22:56'] * n)
                      for d, n in zip(DAYS, [1, 3, 0], strict=True)],
        'national': SNAPSHOTS['scale'], 'regionalSha256': REGIONAL, 'tripsByHour': expected_trips(),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--regional', type=Path)
    args = parser.parse_args()
    evidence = report()
    if args.regional:
        require(hashlib.sha256(args.regional.read_bytes()).hexdigest() == REGIONAL, 'Different regional feed')
        archive(args.regional, True)
    if args.online:
        online()
    if args.check:
        require_identical(evidence, json.loads((HERE / 'late.json').read_bytes()), 'Changed late evidence')
        print('Verified the five line 150 holds. No labels or passenger warnings changed.')
    else:
        print(json.dumps(evidence, ensure_ascii=False, indent=2))
