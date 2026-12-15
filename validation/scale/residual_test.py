"""Regression and adversarial checks for supplementary evidence only."""
from copy import deepcopy
from dataclasses import replace
import json
import unittest

from . import residual as review
from . import residual_planner as planner


def load(name):
    return json.loads((review.HERE / (name + '.json')).read_bytes())


class ResidualReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = load('result')['groups']
        cls.retest = load('retest')
        cls.saved = load('residual')
        cls.questions = {q.id: q for q in review.questions(cls.groups, cls.retest)}
        cls.docs = review.calendar_documents(cls.groups)
        cls.books = {review.BLEKINGE: [], review.KRONOBERG: []}
        for path in review.LOCKS:
            if path.endswith('.zip'):
                owner = review.KRONOBERG if 'kronoberg' in path else review.BLEKINGE
                cls.books[owner].append(review.read_edition(review.HERE / path, owner))

    def service(self, q):
        return {day: list(trips) for day, trips in self.books[q.operator][-1][q.route].items()}

    def test_decisions_without_labels_and_in_reverse_order(self):
        groups = deepcopy(self.groups)
        for group in groups:
            for c in group['cases']:
                for key in ('retained', 'outcome', 'samePage'):
                    del c[key]
        selected = review.questions(groups, self.retest)
        reverse = {operator: [{route: {d: trips[::-1] for d, trips in days.items()}
                               for route, days in edition.items()} for edition in books[::-1]]
                   for operator, books in self.books.items()}
        cases = review.evaluate(selected, reverse, review.calendar_documents(groups))
        self.assertEqual(self.saved['cases'], cases)
        self.assertEqual(self.saved['scores'], review.score(cases, self.groups))
        self.assertEqual(self.saved['scores']['original'], dict(questions=71, answered=65, changed=65,
                          same=0, held=6, falseWarnings=0, falseConfirmations=0))
        self.assertEqual(self.saved['scores']['external'], dict(questions=45, answered=42, changed=37,
                          same=5, held=3, falseWarnings=0, falseConfirmations=0))
        self.assertIs(self.saved['passengerAlerts'], False)

    def test_empty_service_needs_authority_and_a_matching_calendar(self):
        for route in review.NO_SUNDAY:
            q = next(q for q in self.questions.values() if q.route == route)
            service = self.service(q)
            with self.subTest(route=route):
                with self.assertRaises(ValueError):
                    review.assess(q, service, {})
                for day in review.SUNDAYS + review.WEEKDAYS[1:]:
                    altered = {**service, day: service[q.before] if day in review.SUNDAYS else []}
                    with self.assertRaises(ValueError):
                        review.assess(q, altered, self.docs)
                with self.assertRaises(ValueError):
                    review.assess(q, {**service, q.after: service[q.before]}, self.docs)
                with self.assertRaises(ValueError):
                    review.assess(replace(q, after='2026-12-27'), service, self.docs)

    def test_repeated_station_requires_distinct_calls(self):
        trip = next(q for q in self.questions.values() if q.route == '4' and q.origin == 'Påtorp')
        service = self.service(trip)
        correct = review.profile(trip, service[trip.before])
        self.assertEqual(correct['matches'], 1)
        shortened = [replace(t, stops=t.stops[:-1]) if t.stops[0].stop_id == '740000069' else t
                     for t in service[trip.before]]
        self.assertEqual(review.profile(trip, shortened)['matches'], 0)
        self.assertEqual(review.assess(trip, {**service, trip.before: shortened}, self.docs)[0], 'held')

    def test_regular_boarding_must_precede_a_permitted_arrival(self):
        for case in ('S1687', 'S1727'):
            q = self.questions[case]
            service = self.service(q)
            self.assertEqual(review.assess(q, service, self.docs)[:2], ('held', 'boardingRestricted'))
        q = self.questions['S0090']
        service = self.service(q)
        for endpoint, change in [(q.origin, {'pickup': False}), (q.destination, {'dropoff': False})]:
            service[q.before] = [replace(t, stops=tuple(
                replace(s, **change) if s.stop_id == review.IDS[endpoint] else s for s in t.stops))
                for t in self.service(q)[q.before]]
            self.assertEqual(review.assess(q, service, self.docs)[0], 'held')

    def test_wrong_stop_unknown_estimate_and_wrong_operator(self):
        q = self.questions['S0090']
        trip = next(t for t in self.service(q)[q.before] if any(s.stop_id == review.IDS[q.origin] for s in t.stops))
        for change in ({'stop_id': 'other'}, {'name': 'other'}, {'exact': False}, {'departure': None}):
            stops = tuple(replace(s, **change) if s.stop_id == review.IDS[q.origin] else s for s in trip.stops)
            with self.assertRaises(ValueError):
                review.profile(q, [replace(trip, stops=stops)])
        for change in ({'agency': review.KRONOBERG}, {'route': '2'}):
            with self.assertRaises(ValueError):
                review.profile(q, [replace(trip, **change)])
        with self.assertRaises(ValueError):
            review.read_edition(review.HERE / 'residual/kronoberg-20261214.zip', review.BLEKINGE)

    def test_opposite_trip_is_not_a_direct_boarding(self):
        q = self.questions['S0146']
        service = self.service(q)
        _, _, old, new = review.assess(q, service, self.docs)
        self.assertEqual((old['matches'], old['reverse'], new['matches'], new['reverse']), (1, 1, 0, 1))
        direct = next(t for t in service[q.before] if review.profile(q, [t])['matches'])
        service[q.after][0] = direct
        with self.assertRaises(ValueError):
            review.assess(q, service, self.docs)

    def test_missing_evening_trip_cannot_explain_370(self):
        q = next(q for q in self.questions.values() if q.route == '370')
        service = self.service(q)
        self.assertEqual(review.assess(q, service, self.docs)[:2], ('changed', 'eveningOnly'))
        service[q.after] = []
        with self.assertRaises(ValueError):
            review.assess(q, service, self.docs)

    def test_footnote_and_missing_original_are_not_filled(self):
        for case, reason in [('S2304', 'footnote'), ('S1738', 'originalMissing'), ('S1740', 'originalMissing')]:
            q = self.questions[case]
            self.assertEqual(review.assess(q, self.service(q), self.docs)[:2], ('held', reason))
        with self.assertRaises(ValueError):
            review.score([{'id': 'S2304', 'scope': 'original', 'answer': 'changed'}], self.groups)

    def test_edition_conflict_or_missing_evidence(self):
        q = self.questions['S0090']
        with self.assertRaises(ValueError):
            review.evaluate([q], {q.operator: self.books[q.operator][:-1]}, self.docs)
        service = self.service(q)
        service[q.before] = [replace(t, stops=tuple(
            replace(s, pickup=False) if s.stop_id == review.IDS[q.origin] else s for s in t.stops))
            for t in service[q.before]]
        with self.assertRaisesRegex(ValueError, 'Editions disagree'):
            review.evaluate([q], {q.operator: [*self.books[q.operator][:-1], {q.route: service}]}, self.docs)

    def test_planner_link_fields_and_estimates(self):
        search = planner.SEARCHES[-1]
        html = """
        <form id="frmMain">
          <input name="inpDate" value="2026-12-18"><input name="inpTime" value="05:50">
          <input name="selPointFr" value="Tingsryd terminal|7063400|0">
          <input name="selPointTo" value="Backaryd|10002127|0">
        </form>
        <span id="print-journeydate-1">2026-12-18 Restid: 00:21 Byten: 0</span>
        <table id="advanced-details-1"><td>regionbuss.gif</td><td>240</td>
          <td><a onclick="queryStation('Tingsryd terminal|7063400','2026-12-18 05:55:00',0)">Tingsryd terminal</a>
          <a onclick="queryStation('Intermediate|999','2026-12-18 05:55:00',0)">Intermediate</a> ->
          <a onclick="queryStation('Backaryd|10002127','2026-12-18 06:16:00',1)">Backaryd</a></td><td>A A</td>
          <td>Avg: 05:55<br /><em>05:55</em><br />Ank: 06:16</td><td></td><td>mot: Ronneby</td></table>
        """
        planner.inspect(html, search)
        for a, b in [('Avg: 05:55', 'Avg: <em>05:55</em>'), ('240', '840'), ('10002127', '10002128'),
                     ('Byten: 0', 'Byten: 1'), ('2026-12-18 06:16:00', '2026-12-19 06:16:00')]:
            with self.assertRaises(ValueError):
                planner.inspect(html.replace(a, b), search)


if __name__ == '__main__':
    unittest.main()
