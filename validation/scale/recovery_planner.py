"""Verify positive direct line 8 options at the actual boarding and alighting stops."""
import re
from .hasto import H, S, K, C, KEY, DAYS, IN, OUT, SIGN, timings, require, r

OLD, TARGET = DAYS
# The long outbound query checks continuity. Separate queries at the three
# adjacent pairs establish access. Only the first cemetery visit is timed.
PATHS = {
    (H, S): (IN, 'A A', 'Centrum Långö'),
    (C, H): (OUT, 'A A', SIGN),
    (C, K): (OUT[:6], 'A B', SIGN),
    (K, S): (OUT[5:7], 'B A', H),
    (S, H): (OUT[6:], 'A A', H),
}
WINDOWS = {
    (OLD, C, K): '08:07 09:07 09:37 10:07 10:37 11:07 11:37 12:07 12:37 13:07 13:37 '
                 '14:07 14:37 15:07 15:37 16:07 16:37 17:07 18:07 19:07 20:07 21:07 22:07',
    (OLD, K, S): '09:14 10:44 12:14 13:44 15:14 16:44 19:14 22:14',
    (OLD, S, H): '09:15 11:15 13:15 15:15 17:15 21:15',
    (TARGET, H, S): '08:29 12:29 16:29 20:29',
    (TARGET, C, H): '09:07 13:07 17:07 21:07',
    (TARGET, C, K): '08:07 09:07 10:07 11:07 12:07 13:07 14:07 15:07 16:07 17:07 18:07 19:07 20:07 21:07',
    (TARGET, K, S): '09:14 12:14 15:14 18:14 21:14',
    (TARGET, S, H): '09:15 13:15 17:15 21:15',
}


def direct_starts(page, day, a, b):
    """Keep position as well as minute. An estimate can share a timed call's clock."""
    path, bays, sign = PATHS[a, b]
    duration = path[-1][1] - path[0][1]
    stations = {key.split('|')[1]: key for key in KEY.values()}
    starts = []
    for number, body in re.findall(r'<table id="advanced-details-(\d+)"[^>]*>(.*?)</table>', page, re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
        if len(cells) != 7 or r.plain(cells[1]) != '8':
            continue
        headings = re.findall(rf'<span [^>]*id="print-journeydate-{number}"[^>]*>(.*?)</span>', page, re.S)
        require(len(headings) == 1, 'Missing or repeated journey date')
        header = r.plain(headings[0])
        if header.startswith('2026-12-20 ' if day == OLD else '2026-12-27 '):
            continue  # Some final windows also list tomorrow's morning journeys.
        require(header == f'{day} Restid: 00:{duration:02d} Byten: 0' and
                re.findall(r'[\w]+\.gif', cells[0]) == ['stadsbuss.gif'] and
                r.plain(cells[3]) == bays and not r.plain(cells[5]) and r.plain(cells[6]) == 'mot: ' + sign,
                'Wrong day, time, mode, transfer, platform, notice or direction')
        links = re.findall(r"queryStation\('([^']+)','([^']+)',([01])\)", cells[2])
        require(len(links) == len(path) and links[0][0] == KEY[a] and links[-1][0] == KEY[b],
                'Unexpected stop count or endpoints')
        labels = [point.split('|')[0] for point, _, _ in links]
        require(r.plain(cells[2]) == ' '.join(labels[:-1] + ['->', labels[-1]]), 'Different visible stops')
        start = links[0][1][11:16]
        calls = timings(path, start)
        visible = []
        for i, ((key, stamp, kind), (sid, minute, estimated)) in enumerate(zip(links, calls, strict=True)):
            last = i == len(path) - 1
            require(key.endswith('|' + sid) and key == stations.get(sid, key) and
                    stamp == f'{day} {minute}:00' and kind == str(int(last)), 'Wrong stop, order, date or time')
            if i == 0 or last:
                require(not estimated, 'Estimated endpoint')
                tag = 'Ank' if last else 'Avg'
                visible.append(f'<strong>{tag}:&nbsp;{minute}</strong>')
            else:
                visible.append(f'<em>{minute}</em>' if estimated else minute)
        require(''.join(cells[4].split()) == ''.join(v + '<br/>' for v in visible),
                'Wrong displayed minute or estimate position')
        require('05:00' <= start < '23:00' and start not in starts, 'Unexpected or duplicate daytime option')
        starts.append(start)
    require(starts and starts == sorted(starts), 'Empty or unordered result window')
    return starts


def metadata():
    return {
        'format': 'line-8-planner/1', 'planner': r.PLANNER, 'checked': '2026-12-15', 'line': '8',
        'stations': KEY,
        'patterns': [{'from': a, 'to': b, 'bays': bays, 'headsign': sign,
                      'calls': [[f'1000{sid}', offset - path[0][1], est] for sid, offset, est in path]}
                     for (a, b), (path, bays, sign) in PATHS.items()],
    }


def observations(fetch):
    searches = [[day, a, b, q, direct_starts(fetch(day, a, b, q), day, a, b)]
                for (day, a, b), times in WINDOWS.items() for q in times.split()]
    return {**metadata(), 'searches': searches}


def online():
    planner = r.RegionalPlanner()
    choices = {}

    def fetch(day, a, b, minute):
        if (a, b) not in choices:
            choices[a, b] = planner.select(a, b, day)
            fields = dict(choices[a, b].fields)
            require(fields.get('selPointFr') == KEY[a] + '|0' and fields.get('selPointTo') == KEY[b] + '|0'
                    and fields.get('trafficmask') == '2', 'Wrong selected endpoint or city bus mode')
        return planner.search(choices[a, b], day, minute)

    return observations(fetch)
