"""Regional 561 dated timetable review. The planner constrains comparisons, never rider alerts."""
import argparse
import hashlib
import json
import re
import time
from http.client import RemoteDisconnected
from pathlib import Path
from zipfile import ZipFile

from . import assisted as a
from .airport import ASSISTED, PLANNER, RESULTS, Planner, SearchForm, plain
from .prediction import DAYS, FILES, HERE, KEY, REGIONAL, locked
from validation.integrity import verify
from validation.independent.__main__ import require_identical

DATES = DAYS['regional']
IDS = [s[2] for s in a.STOPS['regional']]
STATIONS = dict(zip(IDS, (
    'Jämshög Bygatan|10006011',
    'Näsum Genvägen|12072009',
    'Bromölla Axeltorp|12072025',
    'Bromölla station|12072002',
), strict=True))
PAIRS = list(zip(IDS, IDS[1:])) + list(zip(IDS[:0:-1], IDS[-2::-1]))
require = a.require
RESULT = '0d40c899f0ef27e885701424fac9493d4fb47fd7cfc76d242135658e10b45a81'
LINKS = {
    # Two short workings in all three dated files. The planner did not surface
    # either even in direct searches at each of the four boarding minutes.
    (IDS[1], IDS[2]): '07:32', (IDS[2], IDS[3]): '07:38',
    (IDS[3], IDS[2]): '14:58', (IDS[2], IDS[1]): '15:11',
}
CUTOFF = ('23:01', '23:18', '23:23', '23:33')
FAQ = 'https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/'
STATION_IDS = dict(zip(IDS, a.REGIONS['regional'][2], strict=True))
PLATFORMS = {'9022' + parent[4:-1] + str(i): (sid, letter)
             for sid, parent in STATION_IDS.items() for i, letter in enumerate('AB', 1)}
EXTRACT = '7d0de44e738b403d760171d73011e72019519ec0862b7538d67af809b4050532'
OBSERVATIONS = 'f47a79b85a34dfb616b7ce4833d9f9c5b5baec3bc12f212e13f17e4c7867a1db'


def params(form, **values):
    return [(k, values.get(k, v)) for k, v in form.fields if k != 'trafficmask' or v == '1']


def query_minutes(times):
    # Each planner response starts with the bus preceding the requested time.
    for i in range(0, len(times), 4):
        t = times[min(i+1, len(times)-1)]
        h, m = divmod(minutes(t) - 1, 60)
        yield f'{h:02d}:{m:02d}'


def itinerary(start, end, day):
    """Planner stop IDs, including the two extra holiday stops in either direction."""
    require((start, end) in PAIRS and day in DATES, 'Unexpected pair or date')
    i, j = IDS.index(start), IDS.index(end)
    stops = [
        ['10006011', '10006067', '10006066', '10006065', '12072019', '12072041', '12072020', '12072009'],
        ['12072009', '12072022', '12072023', '12072024', '12072025'],
        ['12072025', '12072027', '12072040', '12072029', '12072030', '12072016', '12072003', '12072002'],
    ][min(i, j)][::j-i]
    if day == DATES[1] and max(i, j) == 3:
        ix = 5 if i < j else 3
        stops[ix:ix] = ['12072001', '12072038']
    return stops


def minutes(value):
    require(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value), 'Invalid clock')
    return int(value[:2])*60 + int(value[3:])


def require_direct(day, origin, destination, observed):
    headers, points, cells, icons, approximate = observed
    require(len(cells) == 7 and icons == ['regionbuss.gif'] and cells[1] == '561' and not cells[5],
            'Wrong service or new traffic notice')
    require([p[0].split('|')[-1] for p in points] == itinerary(origin, destination, day)
            and points[0][0] == STATIONS[origin] and points[-1][0] == STATIONS[destination],
            'Wrong station or stop sequence')
    clocks = []
    for i, (name, stamp, kind) in enumerate(points):
        minute = stamp[11:16]
        require(stamp == f'{day} {minute}:00' and kind == str(int(i == len(points)-1)),
                'Wrong date, direction or time')
        minutes(minute)
        clocks.append(minute)
    span = minutes(clocks[-1]) - minutes(clocks[0])
    require(clocks == sorted(clocks) and 0 < span < 60 and
            headers == [f'{day} Restid: 00:{span:02d} Byten: 0'], 'Wrong duration or interchange')
    names = [s[0].split('|')[0] for s in points]
    require(cells[2] == ' '.join(names[:-1] + ['->', names[-1]]) and
            cells[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]), 'Display differs from stop links')
    require(clocks[0] not in approximate and clocks[-1] not in approximate, 'Estimated endpoint')
    sign = re.fullmatch(r'(b )?mot: (.+)', cells[6])
    require(sign and re.fullmatch(r'[AB] [AB]', cells[3]), 'Unexpected note, destination or platform')
    return [day, origin, destination, clocks[0], clocks[-1], cells[3].replace(' ', ''),
            sign[2], 'b' if sign[1] else '']


def unpack(page):
    """Bind the date and clock to one detailed itinerary, skipping no linked legs."""
    for n, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        head = re.findall(rf'<span [^>]*id="print-journeydate-{n}"[^>]*>(.*?)</span>', page, re.S)
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        require(len(cells) == 7, 'Unexpected journey detail')
        if plain(cells[6]).startswith('b '):
            require('b - Turen går via Olofström järnvägsstation' in page, 'New meaning of footnote b')
        yield ([plain(h) for h in head], points, [plain(c) for c in cells],
               re.findall(r'[\w]+\.gif', cells[0]), re.findall(r'<em>(.*?)</em>', cells[4]))


def collect(pages, expected):
    seen = {}
    require(len(pages) == len(expected) and {(d, p, q, t) for p, q, d, t, _ in pages} == expected,
            'Incomplete or duplicated search')
    for origin, destination, day, minute, options in pages:
        local = set()
        for option in options:
            require(len(option[0]) == 1, 'Missing journey date')
            if not option[0][0].startswith(day + ' '):
                require(day == DATES[0] and option[0][0].startswith('2026-12-19 '), 'Unexpected date')
                continue
            row = require_direct(day, origin, destination, option)
            key = tuple(row[:4])
            require(key not in local and seen.get(key, row) == row, 'Competing planner options')
            seen[key] = row
            local.add(key)
        require(local, 'No matching date')
    return sorted(seen.values())


def searches(index):
    requests = set()
    for origin, destination in PAIRS:
        for day in DATES:
            times = sorted(t for d, p, q, t in index if (d, p, q) == (day, origin, destination))
            requests.update((day, origin, destination, t) for t in query_minutes(times))
        if (origin, destination) in LINKS:
            requests.add((DATES[0], origin, destination, LINKS[origin, destination]))
    return requests


class RegionalPlanner(Planner):
    """Only reconnect on an interrupted read, never retry a rejection or changed evidence."""
    def fetch(self, url, params=None):
        for delay in (5, 15, 30, None):
            try:
                return super().fetch(url, params)
            except RemoteDisconnected:
                if delay is None:
                    raise
                time.sleep(delay)


def live(index):
    planner, pages = RegionalPlanner(), []
    requested = searches(index)
    for origin, destination in PAIRS:
        left, right = STATIONS[origin], STATIONS[destination]
        form = params(planner.form, inpPointFr=left.split('|')[0], inpPointTo=right.split('|')[0],
                      inpTime='12:30', inpDate=DATES[0])
        choice = SearchForm(planner.fetch(PLANNER, form))
        settings = dict(choice.fields)
        require(settings.get('selPointFr') == left + '|0' and settings.get('selPointTo') == right + '|0'
                and settings.get('trafficmask') == '1', 'Planner station selection changed')
        for day, p, q, t in sorted(requested):
            if (p, q) != (origin, destination):
                continue
            page = planner.fetch(RESULTS, params(choice, inpTime=t, inpDate=day))
            pages.append((p, q, day, t, list(unpack(page))))
    return collect(pages, requested)


def require_access(dep, arr):
    require(dep['pickup_type'] == arr['drop_off_type'] == '3'
            and dep['pickup_booking_rule_id'] == arr['drop_off_booking_rule_id'] == '',
            'Signal or booking rule differs')
    for point in (dep, arr):
        require(point['timepoint'] == '1' and point['arrival_time'] == point['departure_time']
                and point['departure_time'].endswith(':00'), 'Regional clock is estimated or ambiguous')


def project(journeys):
    result = []
    for day, trip, calls in journeys:
        for dep, arr in zip(calls, calls[1:]):
            require_access(dep, arr)
            a_id, board = PLATFORMS[dep['stop_id']]
            b_id, alight = PLATFORMS[arr['stop_id']]
            require(dep['trip_id'] == arr['trip_id'] == trip
                    and int(dep['stop_sequence']) < int(arr['stop_sequence']), 'Invalid regional journey')
            result.append([day, a_id, b_id, dep['departure_time'][:5], arr['arrival_time'][:5],
                           board + alight, dep['stop_headsign'], trip, dep['pickup_type'], arr['drop_off_type'],
                           dep['pickup_booking_rule_id'], arr['drop_off_booking_rule_id']])
    return sorted(result)


def extract(archive):
    checksum, route, parents = a.REGIONS['regional']
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == checksum, 'Different Skåne edition')
    with ZipFile(archive) as z:
        agency = '121120000000001001'
        require([r['agency_name'] for r in a.rows(z, 'agency') if r['agency_id'] == agency] == [REGIONAL]
                and [r['route_id'] for r in a.rows(z, 'routes') if r['route_short_name'] == '561'
                     and r['agency_id'] == agency] == [route], 'Different operator or route')
        stops = {r['stop_id']: r for r in a.rows(z, 'stops')}
        for label, name, sid, lat, lon in a.STOPS['regional']:
            parent = stops[STATION_IDS[sid]]
            require(parent['stop_name'] in (label, name) and abs(float(parent['stop_lat'])-float(lat)) < .0005
                    and abs(float(parent['stop_lon'])-float(lon)) < .0005, 'Wrong parent stop')
        journeys = []
        for day in DATES:
            for trip, calls in a.paths(z, route, day):
                selected = [c for c in calls if stops[c['stop_id']]['parent_station'] in parents]
                for call in selected:
                    stop = stops[call['stop_id']]
                    sid, platform = PLATFORMS[call['stop_id']]
                    require(STATION_IDS[sid] == stop['parent_station'] and platform == stop['platform_code'],
                            'Platform changed')
                journeys.append((day, trip, selected))
        return project(journeys)


def extend_print(grid):
    """The original reading stops before 23:00. Preserve the final printed column separately."""
    published = a.printed(grid, 'regional', 'later')
    require(len(published) == 45, 'Changed original holiday scope')
    for origin, destination, t, u in zip(IDS[::-1], IDS[-2::-1], CUTOFF, CUTOFF[1:]):
        published[origin, destination, t] = u
    return published


def verify_late_column(folder, sources):
    """Optional fresh double reading of the three post-23:00 options omitted by the study design."""
    from pypdf import PdfReader

    def read(label, digest):
        pdf = folder / f'561-{label}.pdf'
        require(hashlib.sha256(pdf.read_bytes()).hexdigest() == sources[digest], 'Different operator PDF')
        return ' '.join(PdfReader(pdf).pages[-1].extract_text().split())
    grid = read('grid', 'sha256')
    text = read('text', 'accessibleSha256')
    require(' '.join(t.replace(':', '.') for t in CUTOFF) in grid, 'Last column changed')
    pattern = (r'Klockan (\d\d:\d\d) från Bromölla station Avgår från Axeltorp klockan (\d\d:\d\d) ?\. '
               r'Avgår från Näsum Genvägen klockan (\d\d:\d\d) ?\. Avgår från Jämshög klockan (\d\d:\d\d)')
    require(CUTOFF in re.findall(pattern, text), 'Accessible last column changed')


def national(grid):
    verify(HERE / 'fixtures', FILES)
    holidays = extend_print(grid)
    readings = []
    for stamp in FILES:
        with ZipFile(HERE / 'fixtures' / f'blekinge-{stamp}.zip') as archive:
            combined = {}
            for i, day in enumerate(DATES):
                entries = a.national(archive, 'regional', i)
                require(len(entries) == (160, 48)[i] and all(len(v) == 1 for v in entries.values()),
                        'Missing or competing directed boarding minute')
                combined.update({(day, *k): v[0] for k, v in entries.items()})
                if i:
                    require({k: v[0][0] for k, v in entries.items()} == holidays,
                            'Christmas departures differ from print')
            readings.append(combined)
    require(len(readings) == 2 and readings[0] == readings[1], 'National editions disagree')
    return readings[0]


def reconcile(index, regional, planner):
    checked = {}
    for day, p, q, t, u, codes, sign, trip, pickup, drop, pickup_rule, drop_rule in regional:
        k = day, p, q, t
        require(k not in checked and index.get(k) == (u, trip), 'Duplicate or conflicting regional minute')
        require((pickup, drop, pickup_rule, drop_rule) == ('3', '3', '', ''), 'Different booking rules')
        expected = 'AA' if IDS.index(p) > IDS.index(q) else 'BA' if q == IDS[-1] else 'BB'
        require(codes == expected, 'Different regional platforms')
        require((p, q) in PAIRS and minutes(t) < minutes(u) and day in DATES and sign, 'Invalid segment')
        checked[k] = (u, codes, sign, trip)
    require(index.keys() == checked.keys(), 'Missing regional minute')
    seen = {}
    for day, p, q, t, u, codes, sign, note in planner:
        k = day, p, q, t
        require(k in checked and k not in seen and checked[k][:3] == (u, codes, sign),
                'Missing, duplicate or conflicting planner evidence')
        require(note in ('', 'b'), 'Unknown note')
        seen[k] = note
    gaps = {(DATES[0], p, q, t) for (p, q), t in LINKS.items()}
    require(set(checked) - seen.keys() == gaps, 'Planner coverage changed')
    return checked, seen


def questions(study, grid, pdf, assisted, checked, seen):
    names = {s[0]: s[2] for s in a.STOPS['regional']}
    selected = a.printed(grid, 'regional', 'old')
    cases = []
    for n, row in enumerate(study['cases'], 282):
        qid = row['id']
        p, q, start = names[row['from']], names[row['to']], row['before']
        old = DATES[0], p, q, start
        old_end, platforms, old_sign, old_trip = checked[old]
        require(qid == f'X{n}' and row['route'] == '561' and row['decision'] == 'missing'
                and row['reason'] == 'unknown_stop', 'Different original case')
        require(selected.pop((p, q, start), None) == old_end, 'Unmatched printed departure')
        # Select the first option directly from the complete dated source before consulting
        # any old answer. The planner is a positive cross-check, never an absence oracle.
        targets = sorted(t for day, origin, destination, t in checked
                         if (day, origin, destination) == (DATES[1], p, q))
        require(len(targets) == 8 and all((DATES[1], p, q, t) in seen for t in targets),
                'Holiday coverage incomplete')
        t = next((t for t in targets if t >= start), None)
        require(t, 'No later option')
        end, new_platforms, new_sign, trip = checked[DATES[1], p, q, t]
        prior = max((u for u in targets if u < start), default=None)
        require(row['retained'] == (t == start) and row['firstAfter'] == (t if t < '23:00' else None),
                'Comparison differs from the original printed key')
        original = assisted[qid]
        require((original['originId'], original['destinationId'], original['oldId']) == (p, q, old_trip),
                'Different assisted question')
        cases.append({
            'id': qid, 'from': STATIONS[p].split('|')[0], 'to': STATIONS[q].split('|')[0],
            'originId': p, 'destinationId': q, 'oldDate': DATES[0], 'date': DATES[1],
            'oldTime': start, 'oldArrival': old_end, 'time': t, 'arrival': end,
            'oldBoard': platforms[0], 'oldEnd': platforms[1], 'board': new_platforms[0], 'end': new_platforms[1],
            'oldPage': row['pages'][0], 'page': row['pages'][1], 'pdf': pdf,
            'same': t == start, 'priorOption': prior, 'original': original['raw'], 'reason': original['reason'],
            'oldHeadsign': old_sign, 'headsign': new_sign, 'oldTrip': old_trip, 'trip': trip,
            'access': 'signal', 'oldListed': old in seen, 'listed': True, 'afterWindow': t >= '23:00',
            'eligible': old in seen, 'passengerAlert': False,
        })
    require(not selected and len(cases) == 149, 'Incomplete questions')
    require([r['id'] for r in cases if not r['eligible']] == ['X372', 'X397'], 'Changed planner omissions')
    return cases


def evaluate(archive=None, pdf_dir=None, planner=False):
    key = locked(HERE / 'printed.json', KEY)
    source = key['sources']['561']
    grid = key['groups']['regional']['561']
    study = locked(HERE / 'result.json', RESULT)['groups']['regional']
    assisted = locked(HERE / 'assisted.json', ASSISTED)['cases']
    index = national(grid)
    regional = locked(HERE / 'regional_extract.json', EXTRACT)
    observed = locked(HERE / 'regional_planner.json', OBSERVATIONS)
    if archive:
        require_identical(extract(archive), regional, 'Different regional source')
    if pdf_dir:
        verify_late_column(pdf_dir, source)
    if planner:
        require_identical(live(index), observed, 'Different dated journey results')
    checked, seen = reconcile(index, regional, observed)
    cases = questions(study, grid, source['url'], assisted, checked, seen)
    same = sum(row['same'] for row in cases)
    return {
        'format': 'regional-561/1', 'checked': '2026-12-14', 'source': PLANNER, 'accessSource': FAQ,
        'agency': REGIONAL, 'route': '561', 'same': same, 'changed': len(cases)-same,
        'eligible': sum(row['eligible'] for row in cases), 'plannerSegments': len(observed),
        'archiveSegments': len(checked), 'cases': cases,
    }


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--regional', type=Path, dest='archive')
    cli.add_argument('--pdf-dir', type=Path)
    cli.add_argument('--planner', action='store_true', help='Repeat the public dated planner searches')
    args = vars(cli.parse_args())
    check = args.pop('check')
    report = evaluate(**args)
    if check:
        require_identical(report, json.loads((HERE / 'regional.json').read_bytes()), 'Changed regional review')
        print('Verified 149 line 561 questions. 147 corroborated comparisons, two short-turn holds.')
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
