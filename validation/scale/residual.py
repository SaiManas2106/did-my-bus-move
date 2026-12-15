"""Audit non-line-8 holds on dated schedule files. Never issue passenger advice."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
import re
from zipfile import ZipFile

from engine.gtfs import read_feed
from validation.archive.extract import digest
from validation.holiday26.assisted import require, rows
from validation.independent.__main__ import require_identical
from validation.integrity import SNAPSHOTS
from . import late, residual_planner
from .residual_rebuild import BLEKINGE, KRONOBERG, HERE


LOCKS = {
    'result.json': 'e9a20b6767ee12e5cd11d9f4a443a507afc24f55b0592ee7a6bb620ca5a50911',
    'retest.json': '9facd7fa2db6f73852d7b5258ae7a23db042bba5517b7710d69b87396908e4bd',
    **{f'fixtures/blekinge-{s}.zip': h for s, h in SNAPSHOTS['scale'].items()},
    'residual/blekinge-20261214.zip': '89daca94f02c386a0de24b41a8fc3a8ddbe336f06f0deca4591ed49af606b557',
    'residual/kronoberg-20261212.zip': '92892648e06773b790abb997b52d005d41ce0c2be8e41c4f6a83b3de182e7598',
    'residual/kronoberg-20261214.zip': '68e48624dd19c80f8e979da7e7c959d31481c2c272d3255217bd9f7abc56d134',
}
# The operator's applicability statements are evidence for the calendar review,
# not independent predictions. The separate printed question labels are scored last.
NOTICE = 'https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/'
NO_SUNDAY = {
    '4': ('Ronneby', '02Ronneby-4-text.pdf', '695b3619758619307d636a504577b877e52a699a39599373aeb658d77f7e2237'),
    '129': ('Regional', '129-text.pdf', '3b1cfc400f4089c52d3ab9324f42d75764398bfba660094bbea4b431d1d1f504'),
    '174': ('Regional', '174-text.pdf', '482b9e9a4adc3d3e447fa9265fb803e6bd48e67bf1c54c250c797552bf5ee84f'),
}
# Printed name -> verified station. No fuzzy matching or nearest-stop substitution.
NAMES = {
    'Amiralen': 'Karlskrona Amiralen', 'Kungsplan': 'Karlskrona Kungsplan',
    'Karlshamns resecentrum': 'Karlshamn Resecentrum', 'Tingsryd terminal': 'Tingsryd busstation',
    'Ronneby resecentrum': 'Ronneby Resecentrum',
}
IDS = {
    'Amiralen': '740031800', 'Lyckeby Slottsbacken': '740032193', 'Kungsplan': '740020510',
    'Bergåsa centrum': '740031781', 'Lyckeby centrum': '740000663',
    'Ronneby resecentrum': '740000069', 'Påtorp': '740032423', 'Kättilsmåla': '740010884',
    'Lyckeåborg': '740010999', 'Augerums kyrka': '740031996', 'Mölletorp': '740011100',
    'Ledja': '740010909', 'N Buggamåla': '740010195', 'Strömsberg': '740011519', 'Stengöl': '740011485',
    'Växjö station': '740000250', 'Väckelsång centrum': '740000152', 'Tingsryd terminal': '740000385',
    'Backaryd': '740001015', 'Asarum Storgatan': '740000583', 'Sjukhuset': '740010755',
    'Karlshamns resecentrum': '740000073', 'Stadshuset Maxi': '740032211',
    'Listerby E22': '740024393', 'Nättraby E22': '740023351', 'Bergåsa station': '740001537',
    'Karlskrona centrum': '740023372',
}
# The full-line totals include other towns with the same line number.
TOTALS = {'1': (423, 192), '2': (145, 95), '4': (116, 40), '129': (2, 0), '174': (2, 0),
          '150': (25, 21), '240': (46, 27), '370': (4, 2)}
WEEKDAYS = ['2026-12-18', '2026-12-23', '2026-12-28', '2027-01-08']
SUNDAYS = ['2026-12-20', '2026-12-27']
CHRISTMAS = '2026-12-25'
DAYS = {*WEEKDAYS, *SUNDAYS, CHRISTMAS, '2026-12-19', '2026-12-26'}


@dataclass(frozen=True)
class Question:
    id: str
    route: str
    origin: str
    destination: str
    minute: str
    before: str
    after: str

    @property
    def operator(self):
        return KRONOBERG if self.route == '240' else BLEKINGE


def calendar_documents(groups, folder=None):
    """Check only explicit empty-day declarations, never the printed answer field."""
    evidence = {}
    for route, (area, filename, sha) in NO_SUNDAY.items():
        found = [g for g in groups if g['route'] == route and g['area'] == area]
        require(len(found) == 1 and found[0]['dates'] == [WEEKDAYS[0], CHRISTMAS]
                and found[0]['source']['accessibleSha256'] == sha, 'Unexpected Sunday authority')
        sections = 1 if route == '4' else 2
        if folder is not None:
            from pypdf import PdfReader
            path = folder / ('scale-urban' if route == '4' else 'scale-regional') / filename
            require(digest(path) == sha, 'Unexpected operator PDF')
            text = ' '.join(' '.join(page.extract_text() for page in PdfReader(path).pages).split())
            groups_by_day = re.split(r'Avgångar (Måndag till Fredag|Lördag|Söndag)', text)
            require(groups_by_day[1::2] == ['Måndag till Fredag', 'Lördag', 'Söndag'] * sections,
                    'Incomplete operator calendar')
            for day, content in zip(groups_by_day[1::2], groups_by_day[2::2], strict=True):
                if day == 'Måndag till Fredag':
                    require('Klockan ' in content, 'Missing weekday service')
                else:
                    require(content.strip().startswith('Inga avgångar') and 'Klockan ' not in content,
                            'Changed weekend declaration')
        evidence[route] = dict(area=area, url=found[0]['source']['accessible'], sha256=sha,
                               emptySundaySections=sections, applicable=CHRISTMAS)
    return evidence


def questions(groups, retest):
    updates = {item['id']: item['answer'] for item in retest['changes']}
    selected = []
    for group in groups:
        if group['route'] == '8':
            continue
        for c in group['cases']:
            # Use only the previous decision and the original question as inputs.
            if updates.get(c['id'], c['decision']) in ('missing', 'held'):
                selected.append(Question(c['id'], group['route'], c['from'], c['to'],
                                         c['time'], *group['dates']))
    require(len(selected) == len({q.id for q in selected}) == 116, 'Changed hold set')
    return selected


def read_edition(path, agency):
    lines = {'240'} if agency == KRONOBERG else set(TOTALS) - {'240'}
    with ZipFile(path) as z:
        agencies = [(a['agency_id'], a['agency_name']) for a in rows(z, 'agency')]
        aid = '255' if agency == KRONOBERG else '258'
        require(agencies == [(aid, agency)], 'Wrong operator')
        routes = list(rows(z, 'routes'))
        require(all(r['agency_id'] == aid for r in routes)
                and lines <= {r['route_short_name'] for r in routes}, 'Incomplete operator coverage')
        if agency == KRONOBERG:
            require([r['route_id'] for r in routes] == ['76110000000004220-240'], 'Wrong 240 route')
    data = read_feed(path, {date.fromisoformat(d) for d in DAYS}, agency=agency, routes=lines)
    return {route: {d.isoformat(): [t for t in trips if t.route == route] for d, trips in data.items()}
            for route in lines}


def profile(q, trips):
    """Scan all boardable occurrences. A reverse trip cannot supply a later call."""
    a, b = IDS[q.origin], IDS[q.destination]
    minute = int(q.minute[:2]) * 3600 + int(q.minute[3:]) * 60
    direct = []
    reverse = blocked = partial = 0
    for t in trips:
        require(t.route == q.route and t.agency == q.operator, 'Unexpected line or agency')
        for s in t.stops:
            for label, sid in ((q.origin, a), (q.destination, b)):
                require((s.stop_id == sid) == (s.name == NAMES.get(label, label)), 'Stop identity changed')
            if s.stop_id in (a, b):
                require(s.exact and s.departure is not None and s.arrival is not None
                        and s.arrival <= s.departure and s.departure % 60 == s.arrival % 60 == 0,
                        'Missing or estimated time')
        destinations = [i for i, s in enumerate(t.stops) if s.stop_id == b]
        for index, s in enumerate(t.stops):
            if s.stop_id != a or not 5 * 3600 <= s.departure < 23 * 3600:
                continue
            onward = [t.stops[j] for j in destinations if j > index]
            if onward:
                require(len(onward) == 1 and onward[0].arrival > s.departure, 'Uncertain directed segment')
                if s.pickup and onward[0].dropoff:
                    direct.append(s.departure)
                elif s.departure == minute:
                    blocked += 1
            elif s.departure == minute and s.pickup:
                if len(destinations) == 1 and t.stops[destinations[0]].departure < s.departure:
                    reverse += 1
                else:
                    partial += 1
    return dict(minutes=sorted(direct), matches=direct.count(minute), reverse=reverse,
                blocked=blocked, partial=partial)


def service_signature(trips):
    return sorted(tuple((s.stop_id, s.name, s.arrival, s.departure, s.pickup, s.dropoff, s.exact)
                        for s in t.stops) for t in trips)


def check_calendar(q, service, authority):
    require(q.after == CHRISTMAS and q.before == WEEKDAYS[0], 'Wrong calendar dates')
    area, _, sha = NO_SUNDAY[q.route]
    document = authority.get(q.route, {})
    require(document.get('area') == area and document.get('sha256') == sha
            and document.get('applicable') == CHRISTMAS
            and document.get('emptySundaySections') == (1 if q.route == '4' else 2),
            'Missing operator Sunday declaration')

    def trips(day):
        if q.route != '4':
            return service[day]
        stations = {'740000069', '740032423'}
        return [t for t in service[day] if any(s.stop_id in stations for s in t.stops)]

    pattern = service_signature(trips(q.before))
    require(len(pattern) == (6 if q.route == '4' else 2) and
            all(service_signature(trips(d)) == pattern for d in WEEKDAYS), 'Weekday service changed')
    if q.route == '4':
        for trip in trips(q.before):
            require([s.stop_id for s in trip.stops if s.stop_id in {'740000069', '740032423'}]
                    == ['740000069', '740032423', '740000069'], 'Incomplete loop')
    require(all(not trips(d) for d in [*SUNDAYS, '2026-12-19', CHRISTMAS, '2026-12-26']),
            'Weekend or holiday service found')


def assess(q, service, authority):
    dates = ('2026-12-19', '2026-12-26') if q.route in {'150', '2'} else (WEEKDAYS[0], CHRISTMAS)
    require(q.route in TOTALS and (q.before, q.after) == dates and q.origin != q.destination
            and q.origin in IDS and q.destination in IDS and re.fullmatch(r'(?:0[5-9]|1\d|2[0-2]):[0-5]\d', q.minute),
            'Wrong service or boarding question')
    before, after = service[q.before], service[q.after]
    require((len(before), len(after)) == TOTALS[q.route], 'Unexpected trip counts')
    first = profile(q, before)
    later = profile(q, after)
    old, new = first['matches'], later['matches']
    if q.route == '150':
        return 'held', 'footnote', first, later
    if first['blocked']:
        return 'held', 'boardingRestricted', first, later
    if not old:
        return 'held', 'originalMissing', first, later
    require(old == 1 and new <= 1 and not (first['partial'] or later['partial'] or later['blocked']),
            'Unresolved duplicate, access or partial trip')
    if q.route in NO_SUNDAY:
        check_calendar(q, service, authority)
        require(not later['minutes'], 'Holiday service contradicts calendar')
        return 'changed', 'weekdayOnly', first, later
    require(later['minutes'], 'Missing directional service')
    controls = [profile(q, service[d]) for d in SUNDAYS]
    if q.route == '240':
        # The external agency adds late trips at Christmas. Compare its dated file
        # directly and require both adjacent Sundays to support this minute.
        require(all(p['minutes'] and p['matches'] == new for p in controls), 'External control changed')
        return ('same' if new else 'changed'), 'externalSchedule', first, later
    require(all(p['minutes'] == later['minutes'] for p in controls), 'Sunday controls disagree')
    if q.route == '370':
        require(len(later['minutes']) == 1 and min(later['minutes']) >= 17 * 3600 and not new
                and all(service_signature(after) == service_signature(service[d]) for d in SUNDAYS),
                'Unexpected regional service')
        return 'changed', 'eveningOnly', first, later
    require(q.route in {'1', '2'} and not new and later['reverse'] == 1 and first['reverse'] <= 1,
            'No unique opposite-direction explanation')
    return 'changed', 'reverseOnly', first, later


def evaluate(selected, books, documents):
    cases = []
    for q in selected:
        results = [assess(q, edition[q.route], documents) for edition in books[q.operator]]
        require(len(results) == (2 if q.operator == KRONOBERG else 3) and
                all(value == results[0] for value in results), 'Editions disagree on ' + q.id)
        answer, reason, first, later = results[0]
        cases.append(dict(id=q.id, route=q.route, scope='external' if q.operator == KRONOBERG else 'original',
                          answer=answer, reason=reason, originId=IDS[q.origin], destinationId=IDS[q.destination],
                          oldDirect=first['matches'], newDirect=later['matches'], newReverse=later['reverse']))
    return cases


def score(cases, groups):
    labels = {c['id']: c['retained'] for group in groups for c in group['cases']}
    total = {}
    for scope in ('original', 'external'):
        subset = [c for c in cases if c['scope'] == scope]
        counts = Counter(c['answer'] for c in subset)
        decisions = [c for c in subset if c['answer'] != 'held']
        require(all(c['answer'] in {'changed', 'same'} and labels[c['id']] is not None
                    for c in decisions), 'Invalid or ambiguous answer')
        total[scope] = dict(questions=len(subset), answered=len(decisions), changed=counts['changed'],
                            same=counts['same'], held=counts['held'],
                            falseWarnings=sum(c['answer'] == 'changed' and labels[c['id']] for c in decisions),
                            falseConfirmations=sum(c['answer'] == 'same' and not labels[c['id']] for c in decisions))
    return total


def report(operator=None):
    for name, sha in LOCKS.items():
        require(digest(HERE / name) == sha, 'Changed input ' + name)
    groups = json.loads((HERE / 'result.json').read_bytes())['groups']
    retest = json.loads((HERE / 'retest.json').read_bytes())
    documents = calendar_documents(groups, operator)
    selected = questions(groups, retest)
    books = {BLEKINGE: [], KRONOBERG: []}
    for path in LOCKS:
        if path.endswith('.zip'):
            agency = KRONOBERG if 'kronoberg' in path else BLEKINGE
            books[agency].append(read_edition(HERE / path, agency))
    cases = evaluate(selected, books, documents)
    residual_planner.corroborate(books, IDS)
    # This check is an additional veto on the pre-existing ambiguous branch.
    late.archive(HERE / 'residual/blekinge-20261214.zip')
    return dict(format='scale-residual/1', passengerAlerts=False, reviewed='2026-12-15', files=LOCKS,
                calendar=dict(source=NOTICE, sundayWithNightBuses=CHRISTMAS, documents=documents),
                scores=score(cases, groups), cases=cases)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--online', action='store_true', help='Repeat the seven public planner searches')
    cli.add_argument('--operator', type=Path, help='Folder containing scale-urban and scale-regional PDFs')
    options = cli.parse_args()
    evidence = report(options.operator)
    if options.online:
        residual_planner.online()
    if options.check:
        require_identical(evidence, json.loads((HERE / 'residual.json').read_bytes()), 'Changed review')
        print(evidence['scores'])
    else:
        print(json.dumps(evidence, ensure_ascii=False))
