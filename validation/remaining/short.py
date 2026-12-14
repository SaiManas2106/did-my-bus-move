"""X372/X397. Distinguish the opposite-direction bus at the same minute and bay."""
import argparse
import hashlib
from http.client import RemoteDisconnected
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from zipfile import ZipFile

from validation.holiday26 import regional as r
from validation.holiday26.assisted import paths, rows, require, REGIONS, ROUTES
from validation.independent.__main__ import require_identical

HERE = Path(__file__).parent
DAY = r.DATES[0]
B, A, N = r.IDS[:0:-1]  # Bromölla station, Bromölla Axeltorp, Näsum Genvägen
O, S = '740011176', '740000079'
KEYS = {**r.STATIONS, O: 'Olofströms resecentrum|10006001', S: 'Sölvesborgs Resecentrum|10004053'}
REGIONAL_STOPS = {'9022012072002001': B, '9022012072025001': A, '9022012072009001': N,
                  '9022012072025002': A, '9022012072009002': N}
SOURCE = '32c75b467fffff59bc74c790609e190d63409e20011b0ab7a1d2f18c0d9de3bb'
BASE = 'https://www.etiscloud.net/blekingeRP/'
BOARD, LINE = BASE + 'stationresults.aspx', BASE + 'lineResults.aspx?key='
SHORT, OPPOSITE, THROUGH = '121120000391025375', '121120000391023324', '121120000391026074'
SEGMENTS = {
    SHORT: [(B, '14:58'), (A, '15:11'), (N, '15:17')],
    OPPOSITE: [(N, '14:39'), (A, '14:45'), (B, '14:58')],
    THROUGH: [(B, '15:00'), (A, '15:13'), (N, '15:19')],
}
# Normalized time, bay and displayed destination on each dated public board.
BOARDS = {
    B: ('14:55', '0', [('14:58', 'A', 'Sölvesborg'), ('15:00', 'A', 'Olofström'),
                       ('15:33', 'A', 'Olofström')]),
    A: ('15:10', '0', [('15:13', 'A', 'Olofström'), ('15:15', 'B', 'Bromölla Station'),
                       ('15:42', 'B', 'Sölvesborg via Bromölla'), ('15:47', 'A', 'Olofström')]),
    N: ('15:16', '1', [('15:19', 'A', 'Olofström'), ('15:37', 'B', 'Sölvesborg via Bromölla'),
                       ('15:53', 'A', 'Olofström'), ('16:11', 'B', 'Bromölla Station')]),
}
# Full stop count and selected calls from each station board link, in travel order.
LINKED = {
    '14:58': (33, [(O, '14:15'), (N, '14:39'), (A, '14:45'), (B, '14:58'), (S, '15:14')]),
    '15:00': (24, [(B, '15:00'), (A, '15:13'), (N, '15:19'), (O, '15:39')]),
}


def read_board(page, sid):
    minute, direction, expected = BOARDS[sid]
    fields = dict(r.SearchForm(page).fields)
    require(fields.get('inpSingleStation_ajax') == fields.get('selSingleStation') == KEYS[sid] + '|0'
            and fields.get('inpTimeSingleStation') == minute and fields.get('inpDateSingleStation') == DAY
            and fields.get('selDirectionSingleStation') == direction and DAY in r.plain(page),
            'Wrong station, date or board direction')
    results, links = [], []
    for row in re.findall(r'<tr class="spot-row[^"]*">(.*?)</tr>', page, re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S)
        if len(cells) == 1 and 'colspan="7"' in row:
            # Unannotated services leave the route footnote cell empty.
            note = r.plain(cells[0])
            require(note in ('', 'b - Turen går via Olofström järnvägsstation') or
                    note.startswith('Tider angivna med kursiv stil'), 'New board notice')
            continue
        require(len(cells) == 7 and 'regionbuss.gif' in cells[0] and r.plain(cells[1]) == '561'
                and not r.plain(cells[3]), 'Different service or traffic notice')
        keys = re.findall(r"queryLine\('(\d+)'\)", cells[1])
        require(len(keys) == 1 and keys[0] not in links, 'Ambiguous service link')
        links.append(keys[0])
        results.append(tuple(r.plain(cells[i]) for i in (2, 4, 5)))
    require(results == expected, 'Changed stop board')
    return links


def read_line(page, minute):
    require(f'Linje: 561 datum: {DAY}' in r.plain(page), 'Changed line or service date')
    points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", page)
    clocks = re.findall(r'<td class="col-4">(.*?)</td>', page, re.S)
    count, timings = LINKED[minute]
    require(len(points) == len(clocks) == count, 'Incomplete stop list')
    lookup = {name: sid for sid, name in KEYS.items() if sid in (B, A, N, O, S)}
    selected = []
    for i, ((key, stamp, kind), display) in enumerate(zip(points, clocks, strict=True)):
        t = stamp[11:16]
        last = i == count - 1
        require(stamp == f'{DAY} {t}:00' and kind == str(int(last))
                and r.plain(display) == ('Ank: ' if last else 'Avg: ') + t, 'Contradictory time or date')
        if key in lookup:
            require('<em>' not in display, 'Estimated selected minute')
            selected.append((lookup[key], t))
    require(selected == timings, 'Wrong direction or time')
    return selected


def fetch(client, url, fields):
    require(url == BOARD or (url.startswith(LINE) and re.fullmatch(r'\d+&id=undefined', url[len(LINE):])),
            'Unexpected public link')
    data = urlencode(fields, encoding='cp1252').encode('ascii')
    for wait in (2, 7, 17):
        time.sleep(wait)
        try:
            with client.client.open(url, data, timeout=30) as reply:
                require(reply.url == url, 'Redirected station request')
                return reply.read().decode('cp1252')
        except RemoteDisconnected:
            if wait == 17:
                raise


def online():
    client = r.RegionalPlanner()
    values = r.params(client.form, inpPointFr='Bromölla station', inpPointTo='Bromölla Axeltorp',
                      inpDate=DAY, inpTime='12:30')
    selection = r.SearchForm(client.fetch(r.PLANNER, values))
    page = client.fetch(r.RESULTS, r.params(selection, inpDate=DAY, inpTime='14:58'))
    form = r.SearchForm(page)
    for sid, (minute, direction, _) in BOARDS.items():
        fields = r.params(form, selSingleStation=KEYS[sid] + '|0', inpDateSingleStation=DAY,
                          inpTimeSingleStation=minute, selDirectionSingleStation=direction, cmdAction='search')
        board = fetch(client, BOARD, fields)
        keys = read_board(board, sid)
        if sid == B:
            for i, at in enumerate(LINKED):
                # The public station link supplies only a line key. Its second
                # JavaScript argument becomes the literal "undefined" in the URL.
                result = fetch(client, LINE + keys[i] + '&id=undefined', r.SearchForm(board).fields)
                read_line(result, at)


def national(archive):
    relevant = {}
    for trip, calls in paths(archive, ROUTES['regional'][3], DAY):
        if not any(s['stop_id'] == B and s['departure_time'] in ('14:58:00', '15:00:00') for s in calls):
            continue
        selected = [(s['stop_id'], s['departure_time'][:5]) for s in calls if s['stop_id'] in (B, A, N, O, S)]
        relevant[trip] = len(calls), selected
    require(relevant == {SHORT: (12, SEGMENTS[SHORT]), OPPOSITE: LINKED['14:58'], THROUGH: LINKED['15:00']},
            'Competing 561 departures changed')
    return relevant


def regional(file):
    digest, route, _ = REGIONS['regional']
    require(hashlib.sha256(file.read_bytes()).hexdigest() == digest, 'Different regional edition')
    with ZipFile(file) as archive:
        stops = {s['stop_id']: s for s in rows(archive, 'stops')}
        seen = {}
        for trip, calls in paths(archive, route, DAY):
            if trip not in SEGMENTS:
                continue
            segment = [s for s in calls if s['stop_id'] in REGIONAL_STOPS]
            bays = ''.join(stops[s['stop_id']]['platform_code'] for s in segment)
            require(bays == ('BBA' if trip == OPPOSITE else 'AAA'), 'Direction or bay changed')
            board = next(s for s in segment if REGIONAL_STOPS[s['stop_id']] == B)
            require(stops[board['stop_id']]['platform_code'] == 'A' and board['pickup_type'] == '3'
                    and board['pickup_booking_rule_id'] == '', 'Different station bay or boarding restriction')
            for dep, arr in zip(segment, segment[1:]):
                r.require_access(dep, arr)
            seen[trip] = [(REGIONAL_STOPS[s['stop_id']], s['departure_time'][:5]) for s in segment]
        require(seen == SEGMENTS, 'Regional direction changed')


def evaluate():
    study = r.locked(r.HERE / 'regional.json', SOURCE)
    r.verify(r.HERE / 'fixtures', r.FILES)
    for stamp in r.FILES:
        with ZipFile(r.HERE / 'fixtures' / f'blekinge-{stamp}.zip') as archive:
            national(archive)
    results = [s for s in study['cases'] if not s['eligible']]
    require([s['id'] for s in results] == ['X372', 'X397'], 'Changed hold set')
    for i, row in enumerate(results):
        require(row['oldTrip'] == SHORT and row['oldDate'] == DAY and not row['oldListed']
                and (row['originId'], row['oldTime']) == SEGMENTS[SHORT][i]
                and (row['destinationId'], row['oldArrival']) == SEGMENTS[SHORT][i+1],
                'Wrong short working')
    return {
        'format': 'short-working/1', 'checked': '2026-12-14', 'date': DAY, 'route': '561',
        'agency': r.REGIONAL, 'planner': r.PLANNER, 'passengerAlertsEnabled': False,
        'holds': [s['id'] for s in results], 'stations': {k: KEYS[k] for k in (B, A, N, O, S)},
        'boards': [{'stop': sid, 'fromTime': t, 'mode': 'arrival' if mode == '1' else 'departure',
                    'options': opts} for sid, (t, mode, opts) in BOARDS.items()],
        'archiveOnly': {'trip': SHORT, 'calls': SEGMENTS[SHORT]},
        'boardLinks': [{'trip': tid, 'count': LINKED[t][0], 'calls': LINKED[t][1]}
                       for t, tid in [('14:58', OPPOSITE), ('15:00', THROUGH)]],
    }


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--regional', type=Path)
    cli.add_argument('--online', action='store_true')
    args = cli.parse_args()
    report = evaluate()
    if args.regional:
        regional(args.regional)
    if args.online:
        online()
    if args.check:
        require_identical(report, json.loads((HERE / 'short.json').read_bytes()), 'Short route trace changed')
        print('Verified two 561 holds. The board shows 14:58 in the opposite direction and 15:00 northbound.')
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
