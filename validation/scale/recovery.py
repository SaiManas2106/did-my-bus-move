"""Reconcile 93 held line 8 schedule questions. Never generate passenger advice."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.gtfs import read_feed
from validation.archive.extract import digest, extract
from validation.holiday26.assisted import rows, require
from validation.independent.__main__ import require_identical
from . import eight
from .daytime import NAMES, POSITION
from .hasto import H, S, K, C, KEY, DAYS, timings
from .predict import HERE, AGENCY, FILES, compact
from .rebuild import ORIGINALS, FOLLOWUP
from .recovery_planner import OLD, TARGET, PATHS, WINDOWS, metadata, online
from .residual_rebuild import ORIGINAL

SLICES = {**FILES, '20261214': '89daca94f02c386a0de24b41a8fc3a8ddbe336f06f0deca4591ed49af606b557'}
NATIONAL = {**ORIGINALS, **ORIGINAL}
PROJECTION = '96a6fb86b3fa31b76f3ef610a5e4ef166ac2d7f2eb175d11830f057c5225fdb1'
REGIONAL = 'a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341'
PRIOR = '8cba096acab74857a04cec85a7458d2d5b64e620af3c17155bf6d2c145559fae'
PLANNER = 'f4a9ce0a3995e4650f137d3d4304af8b10b251c778e822ab535e18f001ed0377'
REFERENCE = 'e9a20b6767ee12e5cd11d9f4a443a507afc24f55b0592ee7a6bb620ca5a50911'
IDS = {name: key for key, name in eight.STOPS.items()}
BAYS = {H: 'A', S: 'A', K: 'B', C: 'A'}
PAIRS = ((H, S), (C, K), (K, S), (S, H))
OUTPUT = HERE / 'recovery.json'


def load(name, expected):
    source = HERE / name
    require(digest(source) == expected, f'Changed {name}')
    return json.loads(source.read_bytes())


def archives(originals=None):
    """Rebuild three slices locally and compare with the 12 December projection."""
    data = eight.shared(SLICES, [HERE / 'fixtures', HERE / 'residual'])
    require(hashlib.sha256(compact(data).encode()).hexdigest() == PROJECTION and
            FOLLOWUP['20261212'] == NATIONAL['20261212'], 'Different four-edition evidence')
    if originals:
        for stamp, source in zip(('20261212', '20261214'), originals, strict=True):
            require(source.name == f'sweden-{stamp}.zip' and digest(source) == NATIONAL[stamp],
                    'Unexpected national release')
            with TemporaryDirectory() as work:
                extract(source, Path(work))
                rebuilt = eight.snapshot(Path(work) / f'blekinge-{stamp}.zip')
            require_identical(rebuilt, data, 'Reassess complete agency evidence')
    return [p for p in data['paths']['26'] if p['line'] == '8']


def regional(source):
    """Optional independent format check of identity and access, never a timing source."""
    require(digest(source) == REGIONAL, 'Unexpected regional release')
    target = date.fromisoformat(TARGET)
    journeys = read_feed(HERE / 'fixtures/blekinge-20261209.zip', {target}, routes={'8'}, agency=AGENCY)[target]
    with ZipFile(source) as z:
        lines = {t['route_id'] for t in rows(z, 'routes')
                 if t['agency_id'] == '100000000000000001' and t['route_short_name'] == '8'}
        services = {t['trip_id']: t['service_id'] for t in rows(z, 'trips') if t['route_id'] in lines}
        weekdays = 'monday tuesday wednesday thursday friday saturday sunday'.split()
        require(all(c[d] == '0' for c in rows(z, 'calendar') for d in weekdays), 'Changed regional calendar')
        active = {c['service_id'] for c in rows(z, 'calendar_dates')
                  if c['date'] == '20261226' and c['exception_type'] == '1'}
        trips = {t for t, service in services.items() if service in active}
        require(len(trips) == 28 and trips == {j.trip_id for j in journeys}, 'Different regional trips')
        stations = {s['stop_id']: s for s in rows(z, 'stops')}
        points = defaultdict(list)
        for call in rows(z, 'stop_times'):
            if call['trip_id'] in trips:
                points[call['trip_id']].append(call)
    counts = Counter()
    for journey in journeys:
        calls = sorted(points[journey.trip_id], key=lambda c: int(c['stop_sequence']))
        require(len(calls) == len(journey.stops), 'Different regional path length')
        origin = journey.stops[0].name
        for i, name in zip(POSITION[origin], NAMES[origin], strict=True):
            official, call = journey.stops[i], calls[i]
            stop = stations[call['stop_id']]
            parent = stations[stop['parent_station']]
            require(official.stop_id == IDS[name] and official.name == parent['stop_name'] == stop['stop_name'] == name
                    and stop['platform_code'] == BAYS[name] and parent['stop_id'] == '90210' + KEY[name][-8:] + '000'
                    and (official.lat, official.lon) == (float(parent['stop_lat']), float(parent['stop_lon'])),
                    'Missing regional station or different bay')
            require(int(call['stop_sequence']) == i + 1 and call['pickup_type'] == str(int(not official.pickup))
                    and call['drop_off_type'] == str(int(not official.dropoff)) and call['timepoint'] == '0'
                    and not call['pickup_booking_rule_id'] and not call['drop_off_booking_rule_id']
                    and call['departure_time'] == call['arrival_time'] == eight.clock(official.departure // 60) + ':00',
                    'Different platform access or timepoint')
            counts[name] += 1
    return dict(counts)


def legs(origin, start):
    """Derive only the unitalicized, ordered calls on the selected direct journey."""
    path = PATHS[origin, S if origin == H else H][0]
    timed = [t for t in timings(path, start) if not t[2]]
    selected = []
    for name, (sid, minute, _) in zip(NAMES[origin], timed, strict=True):
        require(KEY[name].endswith('|' + sid), 'Different timed planner stops')
        selected.append((name, minute))
    return [(a, b, t, u) for (a, t), (b, u) in zip(selected, selected[1:])]


def original(prior):
    require(prior['date'] == OLD and prior['plannerKeys'] == KEY and prior['route'] == '8',
            'Wrong original date or station keys')
    items = []
    for window in prior['searches']:
        start = window['origin']
        for sign, times in window['journeys']:
            direct = legs(start, times[0])
            require(times == [times[0]] + [t[3] for t in direct] and sign == PATHS[start, direct[-1][1]][2],
                    'Original direct journey changed')
            items.extend(direct)
    ids = prior['caseIds']
    require(len(set(items)) == len(items) == len(ids) == len(set(ids)) == 93, 'Incomplete original selection')
    return dict(zip(ids, items, strict=True))


def target_legs(paths):
    """Check all variants and access via eight.snapshot, then bind each path to its planner journey."""
    require(len(paths) == 2 and {p['calls'][0][1] for p in paths} == {H, C} and
            all(len(p['starts']) == 14 for p in paths), 'Incomplete target schedule')
    timed = set()
    for path in paths:
        origin = path['calls'][0][1]
        require(origin in NAMES and path['line'] == '8', 'Unexpected target line or branch')
        for i, name in zip(POSITION[origin], NAMES[origin], strict=True):
            sid, label, offset = path['calls'][i]
            expected = PATHS[origin, S if origin == H else H][0][i][1]
            require((sid, label, offset) == (IDS[name], name, expected), 'Changed target stop, clock or position')
        for start in path['starts']:
            require(eight.START <= start < eight.END, 'Off-window target journey')
            direct = legs(origin, eight.clock(start))
            require(not timed.intersection(direct), 'Competing target boarding')
            timed.update(direct)
    for a, b in PAIRS:
        require(eight.boardings(paths, IDS[a], IDS[b]) == {t for x, y, t, _ in timed if (x, y) == (a, b)},
                'Missing variant or other direct journey')
    return timed


def derive(prior, planner, paths):
    """No label files here. A missing target option can only reduce coverage."""
    questions = original(prior)
    target = target_legs(paths)
    require_identical({k: v for k, v in planner.items() if k != 'searches'}, metadata(),
                      'Different dated line, journey pattern, estimate flag or stop mapping')
    require([(d, a, b, q) for d, a, b, q, _ in planner['searches']] ==
            [(d, a, b, q) for (d, a, b), times in WINDOWS.items() for q in times.split()],
            'Different search windows')
    original_access = {leg for leg in questions.values() if leg[:2] == (H, S)}
    target_access, through = set(), set()
    for day, a, b, _, starts in planner['searches']:
        path, bays, _ = PATHS[a, b]
        require(bays == BAYS[a] + ' ' + BAYS[b], 'Wrong planner platform')
        for start in starts:
            if (a, b) == (C, H):
                segments, found = legs(a, start), through
            else:
                segments = [(a, b, start, timings(path, start)[-1][1])]
                found = original_access if day == OLD else target_access
            require(not found.intersection(segments), 'Duplicate journey evidence')
            found.update(segments)
    require(original_access <= set(questions.values()), 'Unexpected original journey')
    complete = target_access == target and through == {leg for leg in target if leg[:2] != (H, S)}
    decisions = {}
    for key, leg in sorted(questions.items()):
        answer = 'held'
        if complete and leg in original_access:
            answer = 'same' if any(t[:3] == leg[:3] for t in target) else 'changed'
        decisions[key] = answer
    return decisions


def score(answers, questions):
    """Only now consult the archived print reference. Each ID must match its original question."""
    group, = (g for g in load('result.json', REFERENCE)['groups'] if g['route'] == '8')
    require(group['dates'] == DAYS and set(questions) == set(answers) == {c['id'] for c in group['cases']},
            'Different case set')
    errors = Counter()
    for c in group['cases']:
        choice = answers[c['id']]
        require(questions[c['id']][:3] == (c['from'], c['to'], c['time']) and c['outcome'] == 'held'
                and type(c['retained']) is bool and choice in {'same', 'changed', 'held'}, 'Invalid comparison')
        errors['falseWarnings'] += choice == 'changed' and c['retained']
        errors['falseConfirmations'] += choice == 'same' and not c['retained']
    counts = Counter(answers.values())
    return {'questions': len(answers), 'answered': len(answers) - counts['held'], 'same': counts['same'],
            'changed': counts['changed'], 'held': counts['held'], **errors}


def report(archives_zip=None, platform_zip=None, live=False):
    prior = load('daytime.json', PRIOR)
    planner = load('recovery_planner.json', PLANNER)
    if live:
        require_identical(online(), planner, 'Planner observations changed')
    platforms = {C: 14, H: 28, K: 14, S: 28}
    if platform_zip:
        require_identical(regional(platform_zip), platforms, 'Reassess the regional platform check')
    answers = derive(prior, planner, archives(archives_zip))
    summary = score(answers, original(prior))
    return {'format': 'line-8-review/1', 'dates': DAYS, 'route': '8', 'checked': '2026-12-15',
            'passengerAlerts': False, 'firstScoreChanges': 0, 'retestChanges': 0,
            'sources': {'national': NATIONAL, 'projection': PROJECTION, 'regional': REGIONAL,
                        'prior': PRIOR, 'planner': PLANNER, 'reference': REFERENCE},
            'platformChecks': platforms, 'regionalTimepoint': '0', 'summary': summary,
            'cases': [{'id': key, 'answer': result} for key, result in answers.items()]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--archives', nargs=2, type=Path, metavar=('DEC12', 'DEC14'))
    parser.add_argument('--regional', type=Path)
    args = parser.parse_args()
    data = report(args.archives, args.regional, args.online)
    if args.check:
        require_identical(data, json.loads(OUTPUT.read_bytes()), 'Changed follow-up')
        print('Separate line 8 timetable review.', data['summary'], 'Passenger alerts disabled.')
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))
