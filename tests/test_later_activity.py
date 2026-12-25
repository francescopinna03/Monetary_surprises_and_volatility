import unittest
from datetime import date, timedelta
import numpy as np
import pandas as pd
from confirmation_analysis import later_activity as la


def bars(prices, start=1000, volumes=None):
    volumes = np.ones(len(prices)) if volumes is None else np.asarray(volumes, float)
    return dict(label=start+np.arange(len(prices)), latest=np.asarray(prices, float), volume=volumes, cumvol=np.concatenate([[0.], np.cumsum(volumes)]))


def synthetic(seed=0, days=2600, every=20, ratio=1., persistence=0., continuation=0., additive=0., tick=1e-7, response=0.):
    rng = np.random.default_rng(seed)
    calendar = [date(2005, 1, 3)+timedelta(days=int(k)) for k in range(int(days*1.45))]
    calendar = [d for d in calendar if d.weekday() < 5][:days]
    state = rng.normal(0, .5, days)
    event = np.zeros(days, bool); event[every//2::every] = True
    shock = np.exp(rng.normal(0, .4, days)); shock /= np.exp(.08)
    scale = 1e-8*np.exp(state)
    R = np.empty((days, la.MINUTES)); V = np.empty((days, la.MINUTES))
    jump = np.where(event, 3e-4*rng.laplace(size=days), 0.)
    for i in range(days):
        common = shock[i]**persistence
        var = np.full(la.MINUTES, scale[i]*common)
        later = scale[i]*(shock[i] if persistence else 1.)*(ratio if event[i] else 1.)+(additive*1e-8 if event[i] else 0.)
        var[la.SPLIT:] = later*np.exp(response*abs(jump[i])/3e-4)
        R[i] = np.sqrt(var)*rng.normal(size=la.MINUTES)
        R[i, 0] += jump[i]
        R[i, la.SPLIT:] += continuation*R[i, :la.SPLIT].sum()/(la.MINUTES-la.SPLIT)
        V[i] = rng.poisson(100*np.exp(state[i])*np.where(event[i], ratio, 1.), size=la.MINUTES)
    t = pd.DataFrame(dict(sample='synthetic', day=calendar, clock='14:00', group=np.where(event, 'announcement', 'control'), anchor=0, contract='x',
                          log_pre_variation=np.log(scale)+rng.normal(0, .05, days), log_pre_volume=state+rng.normal(0, .02, days),
                          slow=np.roll(state, 1), complete=True, missing=0, gap=0, tick=tick))
    first = R[:, :la.SPLIT].sum(axis=1)
    for name, factor in [('policy', -.4), ('equity', 1.5)]:
        t[f'{name}_5'] = factor*first+1e-5*rng.normal(size=days); t[f'{name}_10'] = factor*R[:, :10].sum(axis=1)+1e-5*rng.normal(size=days)
        t[f'{name}_25'] = factor*R.sum(axis=1)+1e-5*rng.normal(size=days)
    return la.add_measures(t, R, V), R, V


class Windows(unittest.TestCase):
    def test_returns_volumes_and_gaps(self):
        prices = 100*np.exp(np.cumsum(np.full(60, 1e-4)))
        b = bars(prices, volumes=np.arange(60))
        m = la.minute_window(b, 1030, 3)
        self.assertTrue(m['complete']); self.assertEqual(m['missing'], 0)
        np.testing.assert_allclose(m['returns'], 1e-4, rtol=1e-9)
        np.testing.assert_allclose(m['volumes'], np.arange(30, 55))
        keep = np.ones(60, bool); keep[[35, 36]] = False
        c = dict(label=b['label'][keep], latest=b['latest'][keep], volume=b['volume'][keep], cumvol=np.concatenate([[0.], np.cumsum(b['volume'][keep])]))
        g = la.minute_window(c, 1030, 3)
        self.assertTrue(g['complete']); self.assertEqual((g['missing'], g['gap']), (2, 2))
        np.testing.assert_allclose(g['returns'][[5, 6, 7]], [0., 0., 3e-4], atol=1e-12)
        keep[[37, 38]] = False
        d = dict(label=b['label'][keep], latest=b['latest'][keep], volume=b['volume'][keep], cumvol=np.concatenate([[0.], np.cumsum(b['volume'][keep])]))
        self.assertFalse(la.minute_window(d, 1030, 3)['complete'])

    def test_later_activity_ignores_the_first_five_minutes(self):
        t, R, V = synthetic(seed=1, days=300)
        changed = R.copy(); changed[:, :la.SPLIT] *= 7
        s = la.add_measures(t, changed, V)
        for name in ['later', 'path', 'variation_5_25', 'variation_20_25', 'volume_5_25']:
            np.testing.assert_allclose(s[name], t[name])
        altered = R.copy(); altered[:, la.SPLIT:] *= 7
        s = la.add_measures(t, altered, V)
        np.testing.assert_allclose(s.initial, t.initial); np.testing.assert_allclose(s.variation_0_5, t.variation_0_5)


class Level(unittest.TestCase):
    def test_positive_mean_regression_keeps_zeros(self):
        rng = np.random.default_rng(2); n = 40000
        X = np.column_stack([np.ones(n), rng.normal(size=(n, 2))]); b = np.array([-15., .7, -.3])
        v = np.exp(X@b)*rng.gamma(.5, 2., n)*(rng.random(n) < .5)*2
        fit = la.fit_positive_mean(X, v)
        np.testing.assert_allclose(fit, b, atol=.06)
        self.assertAlmostEqual(float(np.mean(v/np.exp(X@fit))), 1., places=8)

    def test_level_ratio_and_flat_profile(self):
        t, _, _ = synthetic(seed=3, ratio=4.)
        rows, tests = la.level_table(t, 'announcement', 'variation', 499, np.random.default_rng(1))
        for r in rows:
            self.assertLess(abs(np.log(r['ratio']/4.)), .25)
            self.assertLess(r['low'], 4.*1.05); self.assertGreater(r['high'], 4./1.05)
        self.assertLess(tests['p_joint_no_excess'], .01); self.assertGreater(tests['p_first_equals_last'], .01)

    def test_no_excess_is_rarely_rejected(self):
        p = []
        for seed in range(40):
            t, _, _ = synthetic(seed=100+seed, days=700, every=10)
            psi, est = [], []
            for lo, hi in la.BLOCKS:
                m = f'variation_{lo}_{hi}'
                ratio, column, _, _, _ = la.ratio_influence(t, m, la.expected_activity(t, m), 'announcement')
                psi.append(column); est.append(np.log(ratio))
            p.append(la.score_bootstrap(la.by_day(t, np.column_stack(psi)), np.array(est), np.eye(4), np.arange(4), 199, np.random.default_rng(seed))[6])
        self.assertLessEqual(np.mean(np.array(p) <= .05), .175)

    def test_form_of_the_excess(self):
        t, _, _ = synthetic(seed=4, ratio=3., days=5200)
        f = la.excess_form(t, 'variation_5_25', 'announcement', 199, np.random.default_rng(1))
        self.assertLess(abs(f['multiplicative_excess']-2.), .5); self.assertLess(abs(f['additive_excess_at_median']), .4)
        t, _, _ = synthetic(seed=5, ratio=1., additive=3., days=5200)
        f = la.excess_form(t, 'variation_5_25', 'announcement', 199, np.random.default_rng(1))
        self.assertLess(abs(f['multiplicative_excess']), .5); self.assertGreater(f['additive_excess_at_median'], 2.)


class Direction(unittest.TestCase):
    def test_continuation_coefficient(self):
        t, _, _ = synthetic(seed=6, ratio=2., continuation=.5, every=8)
        d = la.direction_table(t, 199, np.random.default_rng(1))
        self.assertLess(abs(d['announcement']-.5), .12); self.assertFalse(d['inside_margin'])
        t, _, _ = synthetic(seed=7, ratio=2., every=8)
        d = la.direction_table(t, 199, np.random.default_rng(1))
        self.assertLess(abs(d['announcement']), .12); self.assertLess(abs(d['control']), .12)

    def test_path_ratio_of_a_random_walk(self):
        t, _, _ = synthetic(seed=8, ratio=4., every=8)
        _, r = la.path_ratio_table(t, 499, np.random.default_rng(1))
        self.assertLess(abs(r['announcements']-.22), .04); self.assertGreater(r['p'], .01)


class Slopes(unittest.TestCase):
    def test_same_window_creates_the_relation_and_disjoint_windows_remove_it(self):
        t, _, _ = synthetic(seed=9, ratio=4., every=8)
        r = pd.DataFrame(la.slope_rows(t, 'synthetic', 99, np.random.default_rng(1), ('same_window', 'disjoint')))
        r = r[r.coordinates.eq('u') & r.measure.eq('variation')].set_index('design')
        self.assertGreater(r.loc['same_window', 'control_estimate'], .05)
        self.assertLess(abs(r.loc['disjoint', 'control_estimate']), .04); self.assertLess(abs(r.loc['disjoint', 'event_estimate']), .05)

    def test_persistence_creates_a_slope_on_ordinary_days(self):
        t, _, _ = synthetic(seed=10, persistence=1., every=8)
        r = pd.DataFrame(la.slope_rows(t, 'synthetic', 99, np.random.default_rng(1), ('disjoint',)))
        r = r[r.coordinates.eq('u') & r.measure.eq('variation')].iloc[0]
        self.assertGreater(r.control_estimate, .05)

    def test_reading_rule(self):
        base = dict(design='disjoint', support='all', coordinates='u', event_estimate=.2, p_wild_announcements=.01, difference=.2)
        rows = pd.DataFrame([dict(base, sample='a', p_wild_difference=.01), dict(base, sample='b', p_wild_difference=.5), dict(base, sample='c', p_wild_difference=.01, difference=-.2)])
        self.assertEqual([r['verdict'] for r in la.read_rule(rows)], ['amplitude', 'ordinary_persistence', 'intermediate'])


class Response(unittest.TestCase):
    def test_fast_test_matches_the_reference_statistic(self):
        rng = np.random.default_rng(11); n = 120
        x, s = rng.normal(size=n), rng.normal(size=n); y = .3*np.abs(x)+.2*s+rng.normal(size=n)
        slope, p = la.fast_slope_tests(x, y, s, 4999, np.random.default_rng(1))
        reference, _, q = la.slope_test(x, y, s, 4999, np.random.default_rng(2))
        self.assertAlmostEqual(slope, reference, places=10); self.assertLess(abs(p-q), .02)

    def test_simulated_rejections_separate_response_from_none(self):
        t, _, _ = synthetic(seed=12, ratio=3., every=16)
        f = la.response_frame(t)
        none = la.simulate_response(f, 'control_law', 0., np.random.default_rng(1), 200, 99)
        strong = la.simulate_response(f, 'control_law', 1., np.random.default_rng(1), 200, 99)
        self.assertLessEqual(none['rejection'], .12); self.assertGreater(strong['rejection'], .8)


class Sources(unittest.TestCase):
    def test_choices_and_samples(self):
        self.assertEqual(la.BLOCKS, [(5, 10), (10, 15), (15, 20), (20, 25)])
        t = pd.DataFrame(dict(day=[date(2022, 7, 20), date(2022, 7, 21)]))
        self.assertEqual(len(la.select(t, None, la.RELEASE_CLOCK_CHANGE)), 1); self.assertEqual(len(la.select(t, la.RELEASE_CLOCK_CHANGE, None)), 1)


if __name__ == '__main__':
    unittest.main()
