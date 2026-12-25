import unittest
from datetime import date
from unittest import mock
import numpy as np
from confirmation_analysis import later_activity_subsets as sub
from test_later_activity import synthetic


class Subsets(unittest.TestCase):
    def test_conference_split_covers_the_announcements_of_the_period(self):
        t, _, _ = synthetic(seed=3, days=2600)
        t['sample'] = 'x'
        whole = sub.subset(t, 'x', '2008-01-01', '2012-01-01', None)
        held, other = [sub.subset(t, 'x', '2008-01-01', '2012-01-01', c) for c in (True, False)]
        self.assertTrue(all(date(2008, 1, 1) <= d < date(2012, 1, 1) for d in whole.day))
        days = [set(s.day[s.group.eq('announcement')]) for s in (whole, held, other)]
        self.assertEqual(days[0], days[1] | days[2]); self.assertFalse(days[1] & days[2])
        self.assertTrue(all(d.month in sub.CONFERENCE_MONTHS for d in days[1]))
        self.assertTrue(all(d.month not in sub.CONFERENCE_MONTHS for d in days[2]))
        for s in (held, other):
            self.assertEqual(set(s.day[s.group.eq('control')]), set(whole.day[whole.group.eq('control')]))

    def test_level_of_a_period_is_recovered(self):
        t, _, _ = synthetic(seed=4, days=2600, every=8, ratio=3.)
        t['sample'] = 'x'
        with mock.patch.object(sub, 'SUBSETS', [('period', 'x', '2006-01-01', '2013-01-01', None)]):
            level, tests = sub.subset_levels(t, 199, 1)
        r = level.set_index('measure').loc['variation_5_25']
        self.assertLess(r.low, 3.); self.assertGreater(r.high, 3.)
        self.assertEqual(len(level), 10); self.assertEqual(len(tests), 2)
        self.assertGreaterEqual(r['first'], '2006-01-01'); self.assertLess(r['last'], '2013-01-01')

    def test_classes_of_the_revision_cover_the_sample(self):
        t, _, _ = synthetic(seed=5, days=2600, every=8, ratio=3.)
        t['sample'] = 'x'
        r = sub.response_classes(t, ('x',)).set_index('group')
        f = sub.response_frame(t)
        self.assertEqual(r.loc['announcement'].n.sum(), f.is_event.sum()); self.assertEqual(r.loc['control'].n.sum(), (~f.is_event).sum())
        self.assertEqual(len(r.loc['announcement']), 5); self.assertLessEqual(np.ptp(r.loc['announcement'].n), 1)
        self.assertTrue(np.all(np.diff(r.loc['announcement'].mean_absolute_revision) > 0)); self.assertTrue(((r.low < r.geometric_ratio) & (r.geometric_ratio < r.high)).all())
        y = f.y-f.y[~f.is_event].mean()
        self.assertAlmostEqual(np.average(np.log(r.loc['announcement'].geometric_ratio), weights=r.loc['announcement'].n), y[f.is_event].mean())


if __name__ == '__main__':
    unittest.main()
