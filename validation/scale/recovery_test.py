"""Negative controls for the dated line 8 follow-up."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from . import recovery as review
from .recovery_planner import H, S, K, C, KEY, OLD, TARGET, direct_starts


class LineEightReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior = review.load('daytime.json', review.PRIOR)
        cls.planner = review.load('recovery_planner.json', review.PLANNER)
        cls.paths = review.archives()
        cls.saved = json.loads(review.OUTPUT.read_bytes())

    def test_derivation_needs_no_printed_labels_or_first_answers(self):
        with patch.object(review, 'load', side_effect=AssertionError('Accessed a label file')):
            answers = review.derive(self.prior, self.planner, self.paths)
            reverse = deepcopy(self.paths[::-1])
            for path in reverse:
                path['starts'].reverse()
            self.assertEqual(answers, review.derive(self.prior, self.planner, reverse))
        self.assertEqual(answers, {row['id']: row['answer'] for row in self.saved['cases']})
        self.assertEqual(self.saved['summary'], {'questions': 93, 'answered': 93, 'same': 56, 'changed': 37,
                                                'held': 0, 'falseWarnings': 0, 'falseConfirmations': 0})
        self.assertEqual(self.saved, review.report())
        self.assertFalse(self.saved['passengerAlerts'])
        self.assertEqual(0, self.saved['firstScoreChanges'])
        self.assertEqual(0, self.saved['retestChanges'])

    def test_missing_target_proof_cannot_be_a_warning(self):
        for pair in ((C, H), (H, S), (C, K), (K, S), (S, H)):
            planner = deepcopy(self.planner)
            selected = next(row for row in planner['searches'] if row[:3] == [TARGET, *pair])
            selected[-1].pop(0)
            with self.subTest(pair=pair):
                self.assertEqual({'held'}, set(review.derive(self.prior, planner, self.paths).values()))

    def test_missing_origin_access_withholds_the_exact_case(self):
        planner = deepcopy(self.planner)
        selected = next(row for row in planner['searches'] if row[:3] == [OLD, K, S])
        removed = selected[-1].pop()
        ids = [key for key, leg in review.original(self.prior).items() if leg[:3] == (K, S, removed)]
        answers = review.derive(self.prior, planner, self.paths)
        self.assertEqual(1, len(ids))
        self.assertEqual(ids, [key for key, value in answers.items() if value == 'held'])

    def test_cemetery_second_pass_never_confirms_or_removes_a_minute(self):
        legs = review.target_legs(self.paths)
        self.assertIn((C, K, '08:08', '08:15'), legs)
        self.assertIn((K, S, '08:15', '08:16'), legs)
        self.assertFalse(any(a == K and t == '08:17' for a, b, t, u in legs))
        changed = deepcopy(self.paths)
        path = next(p for p in changed if p['calls'][0][1] == C)
        path['calls'][5] = path['calls'][9]
        with self.assertRaises(ValueError):
            review.derive(self.prior, self.planner, changed)

    def test_changed_windows_station_identity_or_duplicate_proof_stop_the_review(self):
        for edit in ('date', 'loop', 'line', 'query', 'duplicate', 'station', 'missing', 'extra', 'estimate'):
            planner = deepcopy(self.planner)
            row = planner['searches'][0]
            if edit == 'date':
                row[0] = TARGET
            elif edit == 'loop':
                row[1], row[2] = row[2], row[1]
            elif edit == 'line':
                planner['line'] = '7'
            elif edit == 'query':
                row[3] = '05:01'
            elif edit == 'duplicate':
                row[-1].append(row[-1][0])
            elif edit == 'station':
                planner['stations'][C] = KEY[K]
            elif edit == 'estimate':
                planner['patterns'][0]['calls'][0][2] = True
            elif edit == 'missing':
                planner['searches'].pop()
            else:
                planner['searches'].append(row)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                review.derive(self.prior, planner, self.paths)

    def test_empty_truncated_duplicate_or_extra_archive_data_fails_closed(self):
        for edit in ('empty', 'variant', 'truncated', 'duplicate', 'night', 'extra'):
            paths = deepcopy(self.paths)
            starts = paths[0]['starts']
            if edit == 'empty':
                paths = []
            elif edit == 'variant':
                paths.pop()
            elif edit == 'truncated':
                starts.pop()
            elif edit == 'duplicate':
                starts[0] = starts[1]
            elif edit == 'night':
                starts[0] = 1435
            else:
                paths.append(paths[0])
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                review.derive(self.prior, self.planner, paths)

    def test_errors_are_counted_and_original_ids_cannot_be_swapped(self):
        answers = review.derive(self.prior, self.planner, self.paths)
        items = review.original(self.prior)
        first, second = [next(k for k, a in answers.items() if a == choice) for choice in ('same', 'changed')]
        answers[first], answers[second] = answers[second], answers[first]
        score = review.score(answers, items)
        self.assertEqual((score['falseWarnings'], score['falseConfirmations']), (1, 1))
        items[first], items[second] = items[second], items[first]
        with self.assertRaises(ValueError):
            review.score(answers, items)

    def test_wrong_national_or_regional_digest_rejected(self):
        with self.assertRaisesRegex(ValueError, 'national release'):
            review.archives((review.OUTPUT, review.OUTPUT))
        with self.assertRaisesRegex(ValueError, 'regional release'):
            review.regional(review.OUTPUT)

    def test_read_only_planner_replay_checks_every_link_and_clock(self):
        page = f'''<span id="print-journeydate-2">{OLD} Restid: 00:01 Byten: 0</span>
        <table id="advanced-details-2"><tr>
        <td><img src="stadsbuss.gif"/></td><td>8</td>
        <td><a href="queryStation('{KEY[K]}','{OLD} 08:15:00',0)">Kyrkogården Karlskrona</a>
        -&gt; <a href="queryStation('{KEY[S]}','{OLD} 08:16:00',1)">Sjukhuset huvudentrén Karlskrona</a></td>
        <td>B A</td><td><strong>Avg:&nbsp;08:15</strong><br/><strong>Ank:&nbsp;08:16</strong><br/></td>
        <td></td><td>mot: Hästö</td></tr></table>'''
        self.assertEqual(['08:15'], direct_starts(page, OLD, K, S))
        for old, new in (('08:15:00', '08:17:00'), (KEY[K], KEY[H]), ('B A', 'A A'), ('Byten: 0', 'Byten: 1'),
                         ('<strong>', '<em>'), ('08:16</strong>', '08:18</strong>'), ('<td>8', '<td>7'),
                         ('<td></td>', '<td>note</td>'), ('stadsbuss', 'regionbuss'), (OLD, TARGET),
                         ('mot: Hästö', 'mot: Centrum'), ("08:16:00',1", "08:16:00',0")):
            with self.subTest(change=old), self.assertRaises(ValueError):
                direct_starts(page.replace(old, new), OLD, K, S)
