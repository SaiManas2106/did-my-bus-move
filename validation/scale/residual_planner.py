"""Seven public planner searches on 15 December. These observations cannot release a hold."""
import re

from validation.holiday26 import regional as r
from validation.holiday26.assisted import require
from .residual_rebuild import BLEKINGE, KRONOBERG

# Displayed station string plus its linked planner ID. Keep the two Storgatan
# stops distinct and identify a timed occurrence by position, never by clock alone.
KEYS = {
    'T': ('Tingsryd terminal|7063400', 'Tingsryd terminal'),
    'R': ('Ronneby Resecentrum|10002000', 'Ronneby resecentrum'),
    'V': ('Väckelsång centrum|7063358', 'Väckelsång centrum'),
    'B': ('Backaryd|10002127', 'Backaryd'),
    'N': ('N Buggamåla|10001395', 'N Buggamåla'),
    'L': ('Ledja|10001400', 'Ledja'),
    'S': ('Stengöl|10001328', 'Stengöl'),
    'D': ('Strömsberg|10001389', 'Strömsberg'),
    'A': ('Storgatan Asarum|10003014', 'Asarum Storgatan'),
    'H': ('Sjukhuset Karlshamn|10003010', 'Sjukhuset'),
    'K': ('Karlshamn Resecentrum|10003001', 'Karlshamns resecentrum'),
}
WEEK, HOLIDAY = '2026-12-18', '2026-12-25'
# Only positive direct journeys. No absence is inferred from this limited window.
SEARCHES = [
    ('240', WEEK, '05:50', 'TBR', '05:55 06:16 06:42', 'A E', 'mot: Ronneby'),
    ('240', WEEK, '07:55', 'VT', '07:52 08:14', 'A A', 'mot: Tingsryd'),
    ('174', WEEK, '17:27', 'NL', '', '', ''),
    ('370', HOLIDAY, '07:02', 'TAHK', '18:05 18:39 18:44 18:53', 'A E', 'b mot: Karlshamn'),
    ('370', HOLIDAY, '06:00', 'KHAT', '17:02 17:12 17:17 17:54', 'E C', 'b mot: Tingsryd Växjö'),
    ('174', WEEK, '17:19', 'SDNL', '17:19 17:24 17:27 17:30', 'B A', 'mot: Ledja'),
    ('240', WEEK, '05:50', 'TB', '05:55 06:16', 'A A', 'mot: Ronneby'),
]


def corroborate(books, ids):
    """Match the six positive observations to timed stops on the same permitted trip."""
    for line, day, _, points, times, _, _ in SEARCHES:
        if not times:
            continue
        stops = [ids[KEYS[k][1]] for k in points]
        expected = list(zip(stops, times.split(), strict=True))
        for edition in books[KRONOBERG if line == '240' else BLEKINGE]:
            matches = []
            for trip in edition[line][day]:
                calls = [s for s in trip.stops if s.stop_id in stops]
                observed = [(s.stop_id, f'{s.departure // 3600:02}:{s.departure // 60 % 60:02}')
                            for s in calls]
                if observed == expected:
                    require(calls[0].pickup and calls[-1].dropoff and all(
                        s.exact and s.departure % 60 == 0 for s in calls), 'Unusable planner observation')
                    if line == '174':
                        require(not calls[2].pickup and calls[2].dropoff, 'Different Buggamåla access')
                    matches.append(trip.trip_id)
            require(len(matches) == 1, 'No unique corresponding planner trip')


def inspect(page, search):
    line, day, minute, keys, times, bays, sign = search
    names = [KEYS[k][0] for k in keys]
    form = dict(r.SearchForm(page).fields)
    require(form.get('selPointFr') == names[0] + '|0' and form.get('selPointTo') == names[-1] + '|0'
            and form.get('inpDate') == day and form.get('inpTime') == minute, 'Wrong planner query')
    tables = re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S)
    if not times:
        require(not tables and 'Ingen resa hittad!' in r.plain(page), 'Changed planner search result')
        return
    target = times.split()
    duration = r.minutes(target[-1]) - r.minutes(target[0])
    hits = 0
    for number, body in tables:
        header = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        if [r.plain(h) for h in header] != [f'{day} Restid: 00:{duration:02d} Byten: 0']:
            continue
        points = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", body)
        if not points or points[0][1] != f'{day} {target[0]}:00':
            continue
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        value = [r.plain(c) for c in cells]
        require(len(cells) == 7 and 'regionbuss.gif' in cells[0] and value[1] == line and value[3] == bays
                and value[5:] == ['', sign], 'Different direct service, bay, notice or direction')
        if line == '370':
            path = ('Rå och Karlshamns resecentrum' if keys[0] == 'T' else 'Karlshamns resecentrum och Rå')
            require('b - Stannar endast på angivna hållplatser mellan ' + path + '.' in r.plain(page),
                    'Changed service restriction')
        clocks = [s[11:16] for _, s, _ in points]
        stops = [s.split('|')[0] for s, _, _ in points]
        require(value[2] == ' '.join(stops[:-1] + ['->', stops[-1]]) and
                value[4] == 'Avg: ' + ' '.join(clocks[:-1] + ['Ank:', clocks[-1]]) and clocks == sorted(clocks),
                'Planner displays different stops or times')
        fields = [f for f in re.split(r'<br\s*/>', cells[4]) if f.strip()]
        selected = []
        for i, ((key, stamp, kind), field) in enumerate(zip(points, fields, strict=True)):
            require(kind == str(int(i == len(points) - 1)) and stamp == f'{day} {clocks[i]}:00'
                    and clocks[i] in r.plain(field), 'Different boarding order or date')
            if key in names:
                require('<em' not in field, 'Estimated selected call')
                selected.append((key, clocks[i]))
        require(points[0][0] == names[0] and points[-1][0] == names[-1]
                and selected == list(zip(names, target, strict=True)), 'Changed timed path')
        hits += 1
    require(hits == 1, 'Missing or duplicate direct observation')


def online():
    planner = r.RegionalPlanner()
    for search in SEARCHES:
        _, day, minute, keys, *_ = search
        a, b = [KEYS[k][0] for k in (keys[0], keys[-1])]
        fields = r.params(planner.form, inpPointFr=a.split('|')[0], inpPointTo=b.split('|')[0],
                          inpDate=day, inpTime='12:30')
        choice = r.SearchForm(planner.fetch(r.PLANNER, fields))
        result = dict(choice.fields)
        require(result.get('selPointFr') == a + '|0' and result.get('selPointTo') == b + '|0'
                and result.get('trafficmask') == '1', 'Wrong selected stations or bus mode')
        inspect(planner.fetch(r.RESULTS, r.params(choice, inpDate=day, inpTime=minute)), search)
