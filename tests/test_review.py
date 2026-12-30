from copy import deepcopy
import json
import random
import unittest

from review.cases import examples, hours, record
from review.policy import decide
from review.report import ROOT, build, evaluate, load_key, validate


class Decisions(unittest.TestCase):
    def setUp(self):
        self.x = examples()[1]

    def test_decisions_and_reasons(self):
        key = load_key()
        for case in examples():
            with self.subTest(case=case['id']):
                got = decide(case)
                for field in ('decision', 'reason'):
                    self.assertEqual(key[case['id']][field], got[field])

    def test_open_for_first_30(self):
        out = decide(examples()[0])
        self.assertEqual(out['coverage'], '1' * 30 + '0' * 15)
        self.assertEqual(out['reason'], 'closed')

    def test_closing_boundary(self):
        for i in (1, 25, 44, 45, 59):
            self.x['evidence'][0]['value'] = hours((2, '08:00', '19:%02d' % i))
            self.assertEqual(decide(self.x)['decision'], 'FIT' if i >= 45 else 'SKIP')

    def test_minute_after_midnight(self):
        self.x['start'] = '2026-12-16T23:10Z'
        self.x['evidence'][0]['value'] = hours((2, '22:30', '00:55'))
        self.assertEqual(decide(self.x)['decision'], 'FIT')
        self.x['minutes'] += 1
        self.assertEqual(decide(self.x)['coverage'], '1' * 45 + '0')

    def test_spring_gap_and_fall_repeat(self):
        # US Eastern. Cross the spring jump and both instances of 01:30 in fall.
        for start, length, end, schedule in (
            ('2026-03-08T06:45Z', 30, '2026-03-08T03:15-04:00', ('01:30', '03:15')),
            ('2026-11-01T05:30Z', 60, '2026-11-01T01:30-05:00', ('01:00', '02:00')),
        ):
            when = start[:10] + 'T02:00Z'
            self.x.update(start=start, zone='America/New_York', as_of=when, minutes=length)
            self.x['evidence'][0]['value'] = hours((6, *schedule))
            for r in self.x['evidence']:
                r['checked'] = when
            got = decide(self.x)
            self.assertEqual(got['decision'], 'FIT')
            self.assertEqual(got['end_local'], end)
            self.assertNotEqual(got['start_local'][-6:], end[-6:])

    def test_sunday_into_monday(self):
        self.x.update(start='2026-12-20T23:00Z')
        self.x['evidence'][0]['value'] = hours((6, '22:30', '01:00'))
        self.assertEqual(decide(self.x)['decision'], 'FIT')

    def test_newer_bad_data_is_withheld_until_observed(self):
        self.x['evidence'].append(record('news', 'calls', 1, '2026-12-16T17:01Z'))
        got = decide(self.x)
        self.assertEqual(got['decision'], 'FIT')
        self.assertEqual(got['checks'][1]['future'], ['news'])
        self.x['as_of'] = '2026-12-16T17:01Z'
        self.assertEqual(decide(self.x)['reason'], 'invalid')

    def test_expired_data_and_exact_cutoff(self):
        for stamp, wanted in [('16:59', 'stale'), ('17:00', 'verified')]:
            self.x['evidence'][2]['checked'] = '2026-11-16T' + stamp + 'Z'
            self.assertEqual(decide(self.x)['reason'], wanted)

    def test_missing_and_invalid_records_are_not_votes(self):
        self.x['evidence'] = []
        self.assertEqual(decide(self.x)['reason'], 'missing')
        self.assertIsNone(decide(self.x)['coverage'])
        self.x['evidence'].append(record('notice', 'hours', hours((3, '09:00', '09:00'))))
        self.assertEqual(decide(self.x)['reason'], 'invalid')

    def test_malformed_hours(self):
        for invalid in (None, {}, {'week': 1}, hours((3, '24:00', '21:00')),
                        hours((7, '00:00', '18:00')), hours((1, '7:30', '19:30')),
                        hours((True, '10:00', '12:00')), hours(closed=['2026-02-31'])):
            self.x['evidence'][0]['value'] = invalid
            self.assertEqual(decide(self.x)['reason'], 'invalid')

    def test_two_sources_agree_for_this_window(self):
        self.x['evidence'].append(record('board', 'hours', hours((2, '18:00', '20:00'))))
        self.assertEqual(decide(self.x)['decision'], 'FIT')

    def test_invalid_requests(self):
        for bad in [dict(minutes=n) for n in (False, 0, 181, 2.5)] + [
                dict(as_of='2026-12-16T19:00Z'), dict(start='2026-12-16T19:00'),
                dict(evidence=[self.x['evidence'][0]] * 2),
                dict(evidence=[record('r', 'unknown', True)])]:
            with self.assertRaises(ValueError):
                decide({**self.x, **bad})

    def test_order_independent_and_no_mutation(self):
        rng = random.Random(144)
        for example in examples():
            clean = deepcopy(example)
            got = decide(example)
            self.assertEqual(clean, example)
            for _ in range(5):
                rng.shuffle(example['evidence'])
                self.assertEqual(decide(example), got)


class Benchmark(unittest.TestCase):
    def test_summary(self):
        report, _ = evaluate()
        self.assertEqual(report['wrong_reasons'], [])
        self.assertEqual(len(report['errors']), 13)
        self.assertEqual([(r['correct'], r['false_fits']) for r in report['summary']],
                         [(7, 13), (20, 0)])

    def test_always_ask_does_not_win(self):
        guesses = [{'id': key, 'decision': 'ASK'} for key in load_key()]
        report, _ = evaluate(guesses)
        ai = next(s for s in report['summary'] if s['model'] == 'external')
        self.assertEqual((ai['correct'], ai['false_fits'], ai['clarifications']), (6, 0, 20))

    def test_incomplete_guesses_never_scored(self):
        one = {'id': 'w', 'decision': 'FIT'}
        for value in (None, {}, [], [one, one], [dict(one, comment='')], [dict(one, id='a')],
                      [dict(one, decision='MAYBE')]):
            with self.assertRaises(ValueError):
                validate(value, {'w'})

    def test_packaged_artifacts_are_current(self):
        for path, data in build().items():
            self.assertEqual((ROOT / path).read_text(encoding='utf-8'), data, path)
        self.assertEqual(json.loads((ROOT / 'examples/input.json').read_text(encoding='utf-8')),
                         examples())


if __name__ == '__main__':
    unittest.main()
