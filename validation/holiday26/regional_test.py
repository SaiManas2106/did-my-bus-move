"""Source and mutation checks for the line 561 follow-up."""
from collections import Counter
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from . import regional as r


def fixture():
    day = r.DATES[0]
    points = [
        ('Näsum Genvägen|12072009', '07:38'),
        ('Näsum Kyrkan|12072022', '07:39'),
        ('Näsum Amadeus backe|12072023', '07:41'),
        ('Näsum Axeltorpsvägen|12072024', '07:41'),
        ('Bromölla Axeltorp|12072025', '07:44'),
    ]
    linked = [f'<a onclick="queryStation(\'{name}\',\'{day} {t}:00\',{int(i==4)})">{name.split("|")[0]}</a>'
              for i, (name, t) in enumerate(points)]
    tables = ' '.join(linked[:-1]) + ' -&gt; ' + linked[-1]
    return (f'<span id="print-journeydate-2">{day} Restid: 00:06 Byten: 0</span>'
            '<table id="advanced-details-2"><tr><td><img src="regionbuss.gif"></td><td>561</td>'
            f'<td>{tables}</td><td>B B</td><td>Avg: 07:38 07:39 07:41 07:41 Ank: 07:44</td>'
            '<td></td><td>mot: Sölvesborg via Bromölla</td></tr></table>')


class PlannerTests(TestCase):
    def read(self, page):
        row, = r.unpack(page)
        return r.require_direct(r.DATES[0], r.IDS[1], r.IDS[2], row)

    def test_planner_links_and_footnotes(self):
        page = fixture()
        expected = [r.DATES[0], r.IDS[1], r.IDS[2], '07:38', '07:44', 'BB', 'Sölvesborg via Bromölla', '']
        self.assertEqual(self.read(page), expected)
        marked = page.replace('mot: ', 'b mot: ')
        with self.assertRaises(ValueError):
            self.read(marked)
        self.assertEqual(self.read(marked + '<p>b - Turen går via Olofström järnvägsstation</p>'),
                         expected[:-1] + ['b'])

    def test_wrong_service_day_stop_or_journey_detail(self):
        bad = [
            ('Restid: 00:06', 'Restid: 00:07'), ('Byten: 0', 'Byten: 1'),
            ('2026-12-18 07:39', '2026-12-19 07:39'), ('12072022', '12072023'),
            ('12072025', '12072024'), ('>561<', '>562<'), ('regionbuss.gif', 'stadsbuss.gif'),
            ('Avg: 07:38', 'Avg: 07:39'), ('Ank: 07:44', 'Ank: <em>07:44</em>'),
            ('<td></td>', '<td>Inställd</td>'), ('B B', 'B'), ('mot: ', 'x mot: '),
        ]
        for before, after in bad:
            with self.subTest(before=before), self.assertRaises(ValueError):
                self.read(fixture().replace(before, after))

    def test_missing_and_competing_results(self):
        row, = r.unpack(fixture())
        day, start, end = r.DATES[0], r.IDS[1], r.IDS[2]
        search = (start, end, day, '07:38')
        expected = {(day, start, end, '07:38')}
        for pages in ([], [(*search, [])], [(*search, [row, row])], [(*search, [row])]*2):
            with self.assertRaises(ValueError):
                r.collect(pages, expected)
        self.assertEqual(r.collect([(*search, [row])], expected), [self.read(fixture())])

    def test_interrupted_reads_back_off_but_rejections_stop_immediately(self):
        client = object.__new__(r.RegionalPlanner)
        with patch.object(r.time, 'sleep') as delay:
            with patch.object(r.Planner, 'fetch', side_effect=[r.RemoteDisconnected(), 'saved']):
                self.assertEqual(client.fetch(r.RESULTS), 'saved')
                delay.assert_called_once_with(5)
            with patch.object(r.Planner, 'fetch', side_effect=r.RemoteDisconnected()) as request:
                self.assertRaises(r.RemoteDisconnected, client.fetch, r.RESULTS)
                self.assertEqual(request.call_count, 4)
            error = HTTPError(r.RESULTS, 429, 'Pause', {}, None)
            self.addCleanup(error.close)
            with patch.object(r.Planner, 'fetch', side_effect=error) as request:
                self.assertRaises(HTTPError, client.fetch, r.RESULTS)
                self.assertEqual(request.call_count, 1)

    def test_clock_boundaries_and_short_workings(self):
        self.assertEqual(list(r.query_minutes(['09:13', '10:00', '11:01'])), ['09:59'])
        self.assertEqual(r.itinerary(r.IDS[3], r.IDS[2], r.DATES[1])[3:5], ['12072001', '12072038'])
        self.assertRaises(ValueError, r.itinerary, r.IDS[3], r.IDS[0], r.DATES[1])
        self.assertRaises(ValueError, r.minutes, '24:00')


class ReviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        key = r.locked(r.HERE / 'printed.json', r.KEY)
        cls.index = r.national(key['groups']['regional']['561'])
        cls.archive = r.locked(r.HERE / 'regional_extract.json', r.EXTRACT)
        cls.planner = r.locked(r.HERE / 'regional_planner.json', r.OBSERVATIONS)
        cls.report = r.evaluate()
        cls.cases = {q['id']: q for q in cls.report['cases']}

    def test_all_questions_and_no_alerts(self):
        saved = json.loads((r.HERE / 'regional.json').read_bytes())
        r.require_identical(self.report, saved, 'Review file differs')
        self.assertEqual(list(self.cases), [f'X{i}' for i in range(282, 431)])
        self.assertEqual(Counter((s['eligible'], s['same']) for s in self.cases.values()),
                         {(True, False): 143, (True, True): 4, (False, False): 2})
        self.assertEqual(Counter(q['reason'] for q in self.cases.values()),
                         {'absent': 121, 'partial': 4, 'retained': 4, 'no_nearby': 20})
        self.assertTrue(all(q['passengerAlert'] is False and q['listed'] for q in self.cases.values()))
        self.assertEqual(len({s['oldTrip'] for s in self.cases.values()}), 50)
        self.assertEqual(len({s['trip'] for s in self.cases.values()}), 16)

    def test_unchanged_boarding_can_have_different_arrival(self):
        held = [s for s in self.cases.values() if not s['eligible']]
        self.assertEqual([s['id'] for s in held], ['X372', 'X397'])
        self.assertTrue(all(s['original'] == 'warn' and not s['oldListed'] for s in held))
        self.assertEqual(held[0]['oldTrip'], held[1]['oldTrip'])
        self.assertEqual({q['id']: (q['oldArrival'], q['arrival']) for q in self.cases.values()
                          if q['same'] and q['arrival'] != q['oldArrival']},
                         {'X356': ('22:56', '22:59'), 'X380': ('21:13', '21:17')})

    def test_held_or_late_options_are_derived_from_the_new_day(self):
        self.assertEqual([q['time'] for q in self.cases.values() if q['afterWindow']],
                         ['23:01', '23:18', '23:23'])
        self.assertEqual(self.cases['X282']['time'], '08:25')
        self.assertIsNone(self.cases['X282']['priorOption'])
        for q in self.cases.values():
            times = sorted(k[3] for k in self.planner if k[0] == q['date']
                           and k[1:3] == [q['originId'], q['destinationId']])
            self.assertEqual(len(times), 8)
            self.assertEqual(q['time'], min(t for t in times if t >= q['oldTime']))
            self.assertEqual(q['priorOption'], max((t for t in times if t < q['oldTime']), default=None))

    def test_required_signal_cannot_be_replaced_with_booking_or_regular_access(self):
        point = dict(pickup_type='3', drop_off_type='3', pickup_booking_rule_id='', drop_off_booking_rule_id='',
                     arrival_time='05:28:00', departure_time='05:28:00', timepoint='1')
        r.require_access(point, point)
        for field, value in [('pickup_type', '0'), ('pickup_type', '2'), ('drop_off_type', '1'),
                             ('pickup_booking_rule_id', '123'), ('drop_off_booking_rule_id', '345'),
                             ('timepoint', '0'), ('departure_time', '05:28:31')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                r.require_access(dict(point, **{field: value}), dict(point, **{field: value}))

    def test_planner_and_archive_enumeration(self):
        self.assertEqual(len(r.searches(self.index)), 58)
        self.assertEqual(Counter(s[0] for s in self.archive), {r.DATES[0]: 160, r.DATES[1]: 48})
        self.assertEqual(Counter(s[0] for s in self.planner), {r.DATES[0]: 156, r.DATES[1]: 48})
        self.assertEqual(Counter((s[1], s[2]) for s in self.planner), {pair: 34 for pair in r.PAIRS})
        for args in [(self.archive[:-1], self.planner), (self.archive, self.planner[:-1]),
                     (self.archive*2, self.planner), (self.archive, self.planner*2)]:
            with self.assertRaises(ValueError):
                r.reconcile(self.index, *args)

    def test_changed_trip_platform_access_destination_or_time(self):
        for slot in (0, 1):
            for i in range(len((self.archive, self.planner)[slot][0])):
                edit = deepcopy(self.archive if slot == 0 else self.planner)
                edit[-1][i] = 'changed'
                with self.subTest(slot=slot, i=i), self.assertRaises(ValueError):
                    if slot == 0:
                        r.reconcile(self.index, edit, self.planner)
                    else:
                        r.reconcile(self.index, self.archive, edit)
