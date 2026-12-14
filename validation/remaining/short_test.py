"""Prevent a match on line, time and bay when stops occur in reverse order."""
import json
from unittest import TestCase

from . import short as s


def board():
    stop = s.KEYS[s.B] + '|0'
    fields = dict(inpSingleStation_ajax=stop, selSingleStation=stop, inpTimeSingleStation='14:55',
                  inpDateSingleStation=s.DAY, selDirectionSingleStation='0')
    form = ''.join(f'<input name="{k}" value="{v}">' for k, v in fields.items())
    body = ''
    for i, (t, bay, headsign) in enumerate(s.BOARDS[s.B][2]):
        body += (f'<tr class="spot-row "><td><img src="regionbuss.gif"></td>'
                 f'<td><a href="javascript:queryLine(\'{i}\')">561</a></td><td>{t}</td>'
                 f'<td></td><td>{bay}</td><td>{headsign}</td><td></td></tr>')
    return (f'<form id="frmMain">{form}</form><table><caption>{s.DAY}</caption>{body}'
            '<tr class="spot-row "><td colspan="7"></td></tr></table>')


def line(at):
    count, selected = s.LINKED[at]
    points = [(s.KEYS[sid], t) for sid, t in selected]
    # The unselected intermediate stops are placeholders in this parser test.
    points[1:1] = [('Intermediate|1234', points[0][1])] * (count - len(points))
    rows = []
    for i, (name, time) in enumerate(points):
        kind = int(i == count-1)
        role = 'Ank' if kind else 'Avg'
        rows.append(f'<a href="javascript:queryStation(\'{name}\',\'{s.DAY} {time}:00\',{kind})">Stop</a>'
                    f'<td class="col-4">{role}: {time}</td>')
    return f'Linje: 561 datum: {s.DAY} ' + ''.join(rows)


class ShortTripTests(TestCase):
    def test_both_holds_belong_to_one_archive_only_trip(self):
        output = s.evaluate()
        s.require_identical(output, json.loads((s.HERE / 'short.json').read_bytes()), 'Record changed')
        self.assertEqual(output['holds'], ['X372', 'X397'])
        self.assertFalse(output['passengerAlertsEnabled'])
        self.assertEqual(output['archiveOnly']['calls'], [(s.B, '14:58'), (s.A, '15:11'), (s.N, '15:17')])
        self.assertNotIn(s.SHORT, [link['trip'] for link in output['boardLinks']])

    def test_same_minute_and_bay_but_wrong_way(self):
        self.assertEqual(s.read_board(board(), s.B), ['0', '1', '2'])
        opposite = s.read_line(line('14:58'), '14:58')
        self.assertLess(opposite.index((s.A, '14:45')), opposite.index((s.B, '14:58')))
        self.assertLess(opposite.index((s.N, '14:39')), opposite.index((s.A, '14:45')))
        self.assertEqual(s.read_line(line('15:00'), '15:00')[:3],
                         [(s.B, '15:00'), (s.A, '15:13'), (s.N, '15:19')])

    def test_new_direction_new_time_or_extra_service_requires_review(self):
        for old, new in [('Sölvesborg', 'Näsum'), ('>A<', '>B<'), ('15:00', '14:58'),
                         ('12072002', '12072025'), ('2026-12-18', '2026-12-25'),
                         ('561', '560'), ("queryLine('1')", "queryLine('0')")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                s.read_board(board().replace(old, new), s.B)
        with self.assertRaises(ValueError):
            s.read_board(board() + board(), s.B)

    def test_link_must_match_date_line_identity_times_and_stop_order(self):
        for old, new in [('Linje: 561', 'Linje: 562'), ('2026-12-18', '2026-12-25'),
                         ('15:13:00', '15:11:00'), ('Avg: 15:13', 'Avg: 15:11'),
                         ('12072025', '12072009'), ('15:00', '14:58')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                s.read_line(line('15:00').replace(old, new), '15:00')
        self.assertRaises(ValueError, s.read_line, line('15:00'), '14:58')
