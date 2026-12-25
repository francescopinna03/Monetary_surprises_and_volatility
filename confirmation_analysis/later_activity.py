import argparse
import json
import platform
import re
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from . import fed_replication as fed
from .announcement_component import component_response
from .fed_minute import load_minute_dir as load_fed_minute_dir, certify_against_five_minutes as certify_fed
from .minute import (load_minute_dir as load_bund_minute_dir, certify_against_five_minutes as certify_bund,
                     read_provider_csv, select_contract, volume_between, control_slow)
from .placebo import estimate as slope_comparison, wild_p, cr1
from .protocol import REPO, digest, dump, timestamp, new_output, code_hashes

MINUTES = 25
SPLIT = 5
LATE_SPLIT = 10
BLOCKS = [(5, 10), (10, 15), (15, 20), (20, 25)]
TICK = dict(gg=.01, zn=1/64)
ECB_SAMPLES = dict(H_2000_2012=('2000-01-01', '2012-12-31', 'input_path'),
                   G_2013_2025=('2013-01-01', '2025-12-31', 'file_name_clean'))
FED_SAMPLE = 'FED_2008_2026'
RELEASE_CLOCK_CHANGE = '2022-07-21'
FED_SINGLE_CLOCK = '2013-03-13'
FIVE_NAME = re.compile(r'^((?:gg|hf|fx)[hmuz]\d\d)_intraday-5min_historical-data-.*\.csv$')
ECB_CONTRACT = re.compile(r'((?:gg|hf|fx)[hmuz]\d\d)')
VARIANTS = [('H_2000_2012', 'H_2000_2012', None, None), ('G_2013_2025', 'G_2013_2025', None, None),
            ('G_before_20220721', 'G_2013_2025', None, RELEASE_CLOCK_CHANGE), ('G_since_20220721', 'G_2013_2025', RELEASE_CLOCK_CHANGE, None),
            (FED_SAMPLE, FED_SAMPLE, None, None)]
MAIN = ['H_2000_2012', 'G_2013_2025', FED_SAMPLE]
PERIODS = [(1999, 2005, '2000-2005'), (2005, 2012, '2006-2012'), (2012, 2019, '2013-2019'), (2019, 2030, '2020 onwards')]
CHOICES = dict(
    resolution=dict(ticks=3., share=.8, announcements=100),
    reference_response=1.5,
    resolution_check=dict(nominal=.05, false_positives=.10, power=.50, replications=1000, draws=499),
    continuation_margin=.20,
    response_margin=1.5,
    minimum_controls=60,
    minimum_controls_per_class=20,
    stale_minutes=3,
    draws=4999,
    seed=20261224)


def read_releases(path):
    t = pd.read_csv(path, dtype=str).fillna('')
    t['day'] = pd.to_datetime(t.release_date).dt.date
    return t


def longest_gap(present):
    run = best = 0
    for p in present:
        run = 0 if p else run+1
        best = max(best, run)
    return best


def minute_window(b, anchor, stale):
    target = anchor+np.arange(0, MINUTES+1)-1
    idx = np.searchsorted(b['label'], target, side='right')-1
    if idx[0] < 0:
        return None
    age = target-b['label'][idx]
    price = b['latest'][idx]
    present = age[1:] == 0
    with np.errstate(divide='ignore', invalid='ignore'):
        r = np.diff(np.log(price))
    edges = np.searchsorted(b['label'], anchor+np.arange(0, MINUTES+1), side='left')
    v = np.diff(b['cumvol'][edges])
    return dict(returns=r, volumes=v, price=float(price[0]), missing=int((~present).sum()), gap=longest_gap(present),
                complete=bool(age.max() <= stale and np.isfinite(r).all()))


def five_minute_net(b, anchor, minutes):
    p = fed.prices_at(b, anchor+np.array([0, minutes]))
    return float(np.log(p[1])-np.log(p[0])) if np.isfinite(p).all() else np.nan


def load_ecb_five_minutes(directories):
    found = {}
    for d in directories:
        for path in sorted(Path(d).glob('*_intraday-5min_*.csv')):
            m = FIVE_NAME.match(path.name)
            if m and (m.group(1) not in found or '_clean' in found[m.group(1)].name):
                found[m.group(1)] = path
    bars = {}
    for contract, path in found.items():
        t = read_provider_csv(path).drop_duplicates('label')
        vol = t.Volume.to_numpy(float)
        bars[contract] = dict(label=t.label.to_numpy(np.int64), latest=t.Latest.to_numpy(float), volume=vol,
                              cumvol=np.concatenate([[0.], np.cumsum(vol)]))
    return bars, {c: digest(p) for c, p in found.items()}


def ecb_rows(sample, build, minute_bars, five_bars, stale):
    first, last, column = ECB_SAMPLES[sample]
    w = pd.read_csv(Path(build)/'windows.csv', parse_dates=['trade_date'], low_memory=False)
    slow = control_slow(w)
    slow = slow[slow.phase.eq('PR') & slow.root_code.eq('gg')].drop_duplicates('trade_date').set_index('trade_date').slow_state_new
    w = w[w.phase.eq('PR') & w.trade_date.between(first, last)]
    g = w[w.root_code.eq('gg')].drop_duplicates('trade_date').set_index('trade_date')
    contracts = {root: w[w.root_code.eq(root)].drop_duplicates('trade_date').set_index('trade_date')[column].astype(str).map(
        lambda p: (ECB_CONTRACT.search(Path(p.replace('\\', '/')).name) or [None, None])[1]) for root in ['gg', 'hf', 'fx']}
    frozen = {root: w[w.root_code.eq(root)].drop_duplicates('trade_date').set_index('trade_date').net_post for root in ['hf', 'fx']}
    anchors = pd.to_datetime(g.phase_anchor_utc.where(g.phase_anchor_utc.notna(), g.pr_anchor_utc), utc=True)
    rows, R, V, worst = [], [], [], 0.
    for day in g.index:
        r = g.loc[day]
        if not bool(r.window_eligible):
            continue
        anchor = int(anchors[day].timestamp()//60)
        contract, _ = select_contract(day, contracts['gg'].get(day))
        m = minute_window(minute_bars[contract], anchor, stale) if contract in minute_bars else None
        row = dict(sample=sample, day=day.date(), clock=anchors[day].tz_convert('Europe/Berlin').strftime('%H:%M'),
                   group='announcement' if bool(r.is_event) else 'control', anchor=anchor, contract=contract or '',
                   log_pre_variation=float(np.log(r.BV_pre)) if r.BV_pre > 0 else np.nan, slow=float(slow.get(day, np.nan)))
        for root, name in [('hf', 'policy'), ('fx', 'equity')]:
            b = five_bars.get(contracts[root].get(day))
            for minutes in (SPLIT, LATE_SPLIT, MINUTES):
                row[f'{name}_{minutes}'] = five_minute_net(b, anchor, minutes) if b is not None else np.nan
            ref = frozen[root].get(day, np.nan)
            if np.isfinite(ref) and np.isfinite(row[f'{name}_{MINUTES}']):
                worst = max(worst, abs(ref-row[f'{name}_{MINUTES}']))
        pre, _ = volume_between(minute_bars[contract], anchor-60, anchor-5) if contract in minute_bars else (0., 0)
        row['log_pre_volume'] = float(np.log(pre)) if pre > 0 else np.nan
        append_window(row, m, TICK['gg'], rows, R, V)
    return pd.DataFrame(rows), np.array(R), np.array(V), worst


def append_window(row, m, tick, rows, R, V):
    if m is None:
        row.update(complete=False, missing=MINUTES, gap=MINUTES, tick=np.nan)
        R.append(np.full(MINUTES, np.nan)); V.append(np.full(MINUTES, np.nan))
    else:
        row.update(complete=m['complete'], missing=m['missing'], gap=m['gap'], tick=tick/m['price'])
        R.append(m['returns']); V.append(m['volumes'])
    rows.append(row)


def fed_rows(fed_dir, minute_dir, calendar, releases, stale):
    five, windows = fed.load_files(fed_dir)
    bars, files = load_fed_minute_dir(minute_dir)
    cert, verdict = certify_fed(bars, files, five, windows)
    if verdict != 'interval_start':
        raise ValueError(f'FED_MINUTE_LABELS_NOT_CERTIFIED: {verdict}')
    reg, _ = fed.registry(calendar, windows)
    rel = read_releases(releases)
    minutes_days = set(rel.day[rel.release.eq('fomc_minutes')]); beige_days = set(rel.day[rel.release.eq('beige_book')])
    at_two = set(rel.day[rel.release_time_et.eq('14:00')])
    panel = fed.build_panel(reg, five, windows)
    released = minutes_days | beige_days
    ordinary = panel[[bool(e) or d not in released for d, e in zip(panel.day, panel.is_event)]]
    slow = fed.slow_state(ordinary, fed.day_rv(five, windows, sorted(set(ordinary.day))))
    ordinary_days = np.array(sorted({d for d, e in zip(ordinary.day, ordinary.is_event) if not e}))
    rv = fed.day_rv(five, windows, list(ordinary_days))
    logs = pd.Series({d: np.log(x) if x > 0 else np.nan for d, x in rv.items()}, dtype=float)
    rows, R, V = [], [], []
    for r in panel.itertuples():
        contract = {root: fed.contract_for(windows, root, r.day) for root in ['zn', 'zt', 'es']}
        if r.is_event:
            group = 'announcement'
        elif r.day in released:
            timed = r.day in at_two and r.clock == '14:00' and str(r.day) >= FED_SINGLE_CLOCK
            group = ('minutes' if r.day in minutes_days else 'beige_book') if timed else 'released_other_clock'
        else:
            group = 'control'
        s = slow.get(r.day)
        if s is None:
            prev = logs[ordinary_days < r.day].dropna().iloc[-5:]
            s = float(prev.mean()) if len(prev) == 5 else np.nan
        row = dict(sample=FED_SAMPLE, day=r.day, clock=r.clock, group=group, anchor=int(r.anchor), contract=contract['zn'] or '',
                   log_pre_variation=float(np.log(r.pre_BV)) if r.pre_BV > 0 else np.nan, slow=s)
        for root, name in [('zt', 'policy'), ('es', 'equity')]:
            b = five.get(contract[root])
            for minutes in (SPLIT, LATE_SPLIT, MINUTES):
                row[f'{name}_{minutes}'] = five_minute_net(b, r.anchor, minutes) if b is not None else np.nan
        b = bars.get(contract['zn'])
        pre, _ = volume_between(b, r.anchor-60, r.anchor-5) if b is not None else (0., 0)
        row['log_pre_volume'] = float(np.log(pre)) if pre > 0 else np.nan
        append_window(row, minute_window(b, r.anchor, stale) if b is not None else None, TICK['zn'], rows, R, V)
    return pd.DataFrame(rows), np.array(R), np.array(V), files


def add_measures(t, R, V):
    t = t.copy().reset_index(drop=True)
    ok = t.complete.to_numpy(bool)
    R = np.where(ok[:, None], R, np.nan); V = np.where(ok[:, None], V, np.nan)
    t['initial'] = R[:, :SPLIT].sum(axis=1)
    t['later'] = R[:, SPLIT:].sum(axis=1)
    t['later_after_gap'] = R[:, SPLIT+1:].sum(axis=1)
    t['path'] = np.abs(R[:, SPLIT:]).sum(axis=1)
    t['first_minute'] = R[:, 0]
    t['local_square'] = np.mean(R[:, 1:SPLIT]**2, axis=1)
    t['local_zero'] = np.mean(R[:, 1:SPLIT] == 0, axis=1)
    t['variation_0_25'] = np.sum(R**2, axis=1); t['volume_0_25'] = V.sum(axis=1)
    t['variation_0_5'] = np.sum(R[:, :SPLIT]**2, axis=1); t['volume_0_5'] = V[:, :SPLIT].sum(axis=1)
    t['variation_5_25'] = np.sum(R[:, SPLIT:]**2, axis=1); t['volume_5_25'] = V[:, SPLIT:].sum(axis=1)
    t['initial_square'] = t.initial**2
    t['initial_10'] = R[:, :LATE_SPLIT].sum(axis=1); t['later_10'] = R[:, LATE_SPLIT:].sum(axis=1)
    t['variation_10_25'] = np.sum(R[:, LATE_SPLIT:]**2, axis=1); t['volume_10_25'] = V[:, LATE_SPLIT:].sum(axis=1)
    for k in range(MINUTES):
        t[f'variation_minute_{k+1}'] = R[:, k]**2; t[f'volume_minute_{k+1}'] = V[:, k]
    for lo, hi in BLOCKS:
        t[f'variation_{lo}_{hi}'] = np.sum(R[:, lo:hi]**2, axis=1); t[f'volume_{lo}_{hi}'] = V[:, lo:hi].sum(axis=1)
    t['year'] = [d.year for d in t.day]
    return t


def design_matrix(t, pre, state=True):
    d = pd.to_datetime(t.day)
    p = t[pre].to_numpy(float) if state else np.zeros(len(t))
    trend = (d-pd.Timestamp('2000-01-01')).dt.days.to_numpy()/365.25
    return np.column_stack([np.ones(len(t)), p, p*p, t.slow.to_numpy(float), trend,
                            *[d.dt.weekday.eq(k) for k in range(1, 5)], *[d.dt.month.eq(k) for k in range(2, 13)]]).astype(float)


def standardise(X, train):
    m, s = X[train].mean(axis=0), X[train].std(axis=0)
    keep = s > 1e-12
    keep[0] = True
    m[0], s[0] = 0., 1.
    return ((X-m)/np.where(keep, s, 1.))[:, keep]


def fit_positive_mean(X, v, tolerance=1e-14, limit=100):
    scale = float(np.mean(v))
    if not scale > 0:
        raise ValueError('NO_POSITIVE_ACTIVITY')
    y = v/scale
    b = np.zeros(X.shape[1])

    def loss(c):
        eta = X@c
        return float(np.mean(y*np.exp(-eta)+eta)) if np.abs(eta).max() < 50 else np.inf

    current = loss(b)
    for _ in range(limit):
        a = y*np.exp(-X@b)
        gradient = X.T@(1-a)/len(y)
        step = np.linalg.solve(X.T@(a[:, None]*X)/len(y)+1e-12*np.eye(X.shape[1]), gradient)
        if gradient@step < tolerance:
            b = b-step
            break
        size = 1.
        while size > 1e-8 and not loss(b-size*step) <= current:
            size /= 2
        b = b-size*step; current = loss(b)
    else:
        raise ValueError('CONTINUATION_NOT_CONVERGED')
    b[0] += np.log(scale)
    return b


def usable(t, measure, pre):
    return (t.complete.to_numpy(bool) & np.isfinite(t[[measure, pre, 'slow']].to_numpy(float)).all(axis=1)
            & t.group.isin(['announcement', 'control', 'minutes', 'beige_book']).to_numpy(bool))


def pre_column(measure):
    return 'log_pre_volume' if measure.startswith('volume') else 'log_pre_variation'


def expected_activity(t, measure, state=True):
    pre = pre_column(measure)
    ok = usable(t, measure, pre); control = t.group.eq('control').to_numpy(bool)
    X = design_matrix(t, pre, state); v = t[measure].to_numpy(float); year = t.year.to_numpy(int)
    h = np.full(len(t), np.nan)
    for clock in sorted(t.clock.unique()):
        at = ok & t.clock.eq(clock).to_numpy(bool)
        for y in np.unique(year[at]):
            train = at & control & (year != y); target = at & (year == y)
            if train.sum() < CHOICES['minimum_controls']:
                continue
            Z = standardise(X, train)
            h[target] = np.exp(Z[target]@fit_positive_mean(Z[train], v[train]))
    return h


def logarithmic_continuation(t, measure):
    pre = pre_column(measure)
    v = t[measure].to_numpy(float)
    ok = usable(t, measure, pre) & (v > 0); control = t.group.eq('control').to_numpy(bool)
    X = design_matrix(t, pre); year = t.year.to_numpy(int); p = t[pre].to_numpy(float)
    y, s = np.full(len(t), np.nan), np.full(len(t), np.nan)
    logs = np.log(np.where(v > 0, v, np.nan))
    for clock in sorted(t.clock.unique()):
        at = ok & t.clock.eq(clock).to_numpy(bool)
        for k in np.unique(year[at]):
            train = at & control & (year != k); target = at & (year == k)
            if train.sum() < CHOICES['minimum_controls']:
                continue
            Z = standardise(X, train)
            y[target] = logs[target]-Z[target]@np.linalg.lstsq(Z[train], logs[train], rcond=None)[0]
            s[target] = (p[target]-p[train].mean())/p[train].std(ddof=1)
    return y, s


def ratio_influence(t, measure, h, group, state=True):
    pre = pre_column(measure)
    v = t[measure].to_numpy(float); used = np.isfinite(h)
    control = used & t.group.eq('control').to_numpy(bool); event = used & t.group.eq(group).to_numpy(bool)
    clocks = set(t.clock[event]); control &= t.clock.isin(clocks).to_numpy(bool)
    a = np.where(used, v/h, np.nan)
    n = int(event.sum()); mean = float(a[event].mean()); base = float(a[control].mean())
    psi = np.zeros(len(t)); psi[event] = (a[event]-mean)/n
    X = design_matrix(t, pre, state)
    for clock in clocks:
        at = t.clock.eq(clock).to_numpy(bool); c, e = control & at, event & at
        Z = standardise(X, c)
        fitted = np.exp(Z@fit_positive_mean(Z[c], v[c]))
        ac, ae = v[c]/fitted[c], v[e]/fitted[e]
        H = Z[c].T@(ac[:, None]*Z[c])/c.sum()
        psi[c] -= Z[c]*(ac-1)[:, None]@np.linalg.solve(H, Z[e].T@ae)/(c.sum()*n)
    return mean/base, psi/mean, n, int(control.sum()), a


def by_day(t, psi):
    codes, _ = pd.factorize(t.day)
    out = np.zeros((codes.max()+1, psi.shape[1]))
    np.add.at(out, codes, psi)
    return out[np.any(out != 0, axis=1)]


def score_bootstrap(psi, estimates, contrasts, joint, draws, rng, batch=250):
    G = len(psi)
    C = np.asarray(contrasts, float)
    P = psi@C.T
    est = C@estimates
    se = np.sqrt(np.sum(P**2, axis=0))
    t0 = est/se
    J = psi[:, joint]
    w0 = float(estimates[joint]@np.linalg.solve(J.T@J, estimates[joint]))
    T, W = [], []
    done = 0
    while done < draws:
        m = min(batch, draws-done)
        signs = rng.choice([-1., 1.], size=(m, G))
        total = signs@P
        T.append(total/np.sqrt(np.maximum(np.sum(P**2, axis=0)-total**2/G, 1e-300)*G/(G-1)))
        totals = signs@J
        V = (J.T@J)[None]-totals[:, :, None]*totals[:, None, :]/G
        W.append(np.einsum('ij,ij->i', totals, np.linalg.solve(V*G/(G-1), totals[:, :, None])[:, :, 0]))
        done += m
    T, W = np.abs(np.concatenate(T)), np.concatenate(W)
    critical = np.quantile(T, .95, axis=0)
    p = (1+np.sum(T >= np.abs(t0), axis=0))/(draws+1)
    return est, se, est-critical*se, est+critical*se, p, w0, float((1+np.sum(W >= w0))/(draws+1))


def level_table(t, group, prefix, draws, rng, state=True):
    measures = [f'{prefix}_{lo}_{hi}' for lo, hi in BLOCKS]+[f'{prefix}_5_25']
    ratios, columns, rows = [], [], []
    for measure in measures:
        h = expected_activity(t, measure, state)
        ratio, psi, n, controls, a = ratio_influence(t, measure, h, group, state)
        y, _ = logarithmic_continuation(t, measure)
        e, c = t.group.eq(group).to_numpy(bool), t.group.eq('control').to_numpy(bool)
        used = np.isfinite(h)
        rows.append(dict(measure=measure, n_announcements=n, n_controls=controls,
                         zeros_announcements=int(((t[measure].to_numpy(float) == 0) & e & used).sum()),
                         zeros_controls=int(((t[measure].to_numpy(float) == 0) & c & used).sum()),
                         ratio=ratio, geometric_ratio=float(np.exp(np.nanmean(y[e])-np.nanmean(y[c]))),
                         median_normalised_announcements=float(np.nanmedian(a[e]))))
        ratios.append(np.log(ratio)); columns.append(psi)
    psi = by_day(t, np.column_stack(columns)); est = np.array(ratios)
    contrasts = np.vstack([np.eye(5), [1, 0, 0, -1, 0]])
    value, se, low, high, p, wald, p_joint = score_bootstrap(psi, est, contrasts, np.arange(4), draws, rng)
    for k, row in enumerate(rows):
        row.update(log_se=float(se[k]), low=float(np.exp(low[k])), high=float(np.exp(high[k])), p_no_excess=float(p[k]))
    tests = dict(joint_wald=wald, p_joint_no_excess=p_joint, first_over_last=float(np.exp(value[5])),
                 first_over_last_low=float(np.exp(low[5])), first_over_last_high=float(np.exp(high[5])), p_first_equals_last=float(p[5]))
    return rows, tests


def least_squares_wild(y, X, names, clusters, draws, rng):
    g = pd.factorize(clusters)[0]
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    V = cr1(X, y-X@beta, g)
    out = {}
    for name in names:
        j = names.index(name)
        est, se, p = wild_p(y, X, g, j, draws, rng)
        out[name] = dict(estimate=est, se=se, p_wild=p)
    return out, V


def excess_form(t, measure, group, draws, rng):
    h = expected_activity(t, measure)
    e = np.isfinite(h) & t.group.eq(group).to_numpy(bool)
    c = np.isfinite(h) & t.group.eq('control').to_numpy(bool)
    a = t[measure].to_numpy(float)[e]/h[e]/float(np.mean(t[measure].to_numpy(float)[c]/h[c]))
    centre = float(np.median(h[e]))
    X = np.column_stack([np.ones(e.sum()), centre/h[e]])
    fit, _ = least_squares_wild(a-1, X, ['multiplicative', 'additive'], t.day[e].astype(str), draws, rng)
    return dict(measure=measure, n_announcements=int(e.sum()), multiplicative_excess=fit['multiplicative']['estimate'],
                p_multiplicative=fit['multiplicative']['p_wild'], additive_excess_at_median=fit['additive']['estimate'],
                p_additive=fit['additive']['p_wild'])


def direction_table(t, draws, rng, first='initial', column='later', scale='variation_5_25'):
    h = expected_activity(t, scale)
    used = np.isfinite(h) & np.isfinite(t[[first, column]].to_numpy(float)).all(axis=1) & t.group.isin(['announcement', 'control']).to_numpy(bool)
    f = t[used]; w = 1/np.sqrt(h[used])
    e = f.group.eq('announcement').to_numpy(float)
    x, y = f[first].to_numpy(float)*w, f[column].to_numpy(float)*w
    X = np.column_stack([w, e*w, x, e*x])
    g = pd.factorize(f.day)[0]
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    V = cr1(X, y-X@beta, g)
    difference, difference_se, p = wild_p(y, X, g, 3, draws, rng)
    out = dict(n_announcements=int(e.sum()), n_controls=int((1-e).sum()), control=float(beta[2]), control_se=float(np.sqrt(V[2, 2])),
               difference=difference, difference_se=difference_se, p_difference=p)
    ev = e > 0
    Xe = np.column_stack([w[ev], x[ev]])
    est, se, p = wild_p(y[ev], Xe, pd.factorize(f.day[ev])[0], 1, draws, rng)
    low, high = est-1.645*se, est+1.645*se
    margin = CHOICES['continuation_margin']
    moved = ev & (x != 0) & (y != 0)
    out.update(announcement=est, announcement_se=se, p_announcement=p, announcement_low90=low, announcement_high90=high,
               inside_margin=bool(low > -margin and high < margin), margin=margin,
               same_sign_share=float(np.mean(np.sign(x[moved]) == np.sign(y[moved]))), same_sign_n=int(moved.sum()))
    return out


def path_ratio_table(t, draws, rng):
    ticks = np.sqrt(t.variation_5_25/(MINUTES-SPLIT))/t.tick
    used = t.complete.to_numpy(bool) & (t.path.to_numpy(float) > 0) & t.group.isin(['announcement', 'control']).to_numpy(bool)
    f = t[used].assign(ticks=ticks[used]); f['ratio'] = f.later.abs()/f.path
    e = f.group.eq('announcement').to_numpy(bool)
    edges = np.unique(np.quantile(f.ticks[e], np.linspace(0, 1, 6))); edges[0], edges[-1] = -np.inf, np.inf
    cls = np.searchsorted(edges, f.ticks.to_numpy(float), side='right')-1
    rows, psi = [], np.zeros(len(f)); total, weight = 0., 0
    kept = []
    for k in range(len(edges)-1):
        a, b = e & (cls == k), ~e & (cls == k)
        row = dict(ticks_class=k+1, ticks_low=float(f.ticks[a].min()), ticks_high=float(f.ticks[a].max()), n_announcements=int(a.sum()),
                   n_controls=int(b.sum()), announcements=float(f.ratio[a].mean()), controls=float(f.ratio[b].mean()) if b.any() else np.nan,
                   used=bool(b.sum() >= CHOICES['minimum_controls_per_class']))
        rows.append(row)
        if row['used']:
            kept.append((a, b)); weight += int(a.sum()); total += a.sum()*(row['announcements']-row['controls'])
    if not weight:
        return rows, dict(n_announcements=0, difference=np.nan, se=np.nan, p=np.nan)
    ratio = f.ratio.to_numpy(float)
    for a, b in kept:
        psi[a] = (ratio[a]-ratio[a].mean())/weight
        psi[b] = -(ratio[b]-ratio[b].mean())*a.sum()/(weight*b.sum())
    P = by_day(f, psi[:, None]); est = np.array([total/weight])
    value, se, low, high, p, _, _ = score_bootstrap(P, est, np.eye(1), np.array([0]), draws, rng)
    inside = np.any([a for a, _ in kept], axis=0)
    return rows, dict(n_announcements=weight, announcements=float(ratio[inside].mean()), difference=float(value[0]), se=float(se[0]),
                      low=float(low[0]), high=float(high[0]), p=float(p[0]))


def announcement_slopes(f, coordinates, draws, rng):
    e = f[f.is_event]
    columns = [np.ones(len(e)), np.abs(e.u), e.u]+([np.abs(e.z), e.z] if coordinates == 'u_z' else [])+[e.s]
    X = np.column_stack(columns); g = pd.factorize(e.cluster)[0]
    return {name: wild_p(e.y.to_numpy(float), X, g, j, draws, rng)[2] for name, j in [('abs_u', 1)]+([('abs_z', 3)] if coordinates == 'u_z' else [])}


def slope_rows(t, sample, draws, rng, designs=('same_window', 'disjoint', 'disjoint_10')):
    rows = []
    control = t.group.eq('control').to_numpy(bool)
    windows = dict(same_window=('0_25', MINUTES), disjoint=('5_25', SPLIT), disjoint_10=('10_25', LATE_SPLIT))
    for design in designs:
        window, minutes = windows[design]
        for prefix in ('variation', 'volume'):
            y, s = logarithmic_continuation(t, f'{prefix}_{window}')
            policy, equity = -t[f'policy_{minutes}'].to_numpy(float), t[f'equity_{minutes}'].to_numpy(float)
            keep = np.isfinite(y) & np.isfinite(s) & np.isfinite(policy) & t.group.isin(['announcement', 'control']).to_numpy(bool)
            both = keep & np.isfinite(equity)
            with_equity = bool((both & control).sum() > .5*(keep & control).sum())
            base = both if with_equity else keep
            u = policy/np.std(policy[base & control], ddof=1)
            z = equity/np.std(equity[base & control], ddof=1) if with_equity else np.full(len(t), np.nan)
            f = pd.DataFrame(dict(cluster=t.day.astype(str), is_event=t.group.eq('announcement'), u=u, z=z, s=s, y=y))[base].reset_index(drop=True)
            for coordinates in (['u', 'u_z'] if with_equity else ['u']):
                alone = announcement_slopes(f, coordinates, draws, rng)
                for support in ('all', 'common'):
                    if support == 'common' and coordinates == 'u' and with_equity:
                        continue
                    for r in slope_comparison(f, coordinates, 'mean', support, draws, rng):
                        rows.append(dict(sample=sample, design=design, measure=prefix, **r,
                                         p_wild_announcements=alone[r['term']] if support == 'all' else np.nan))
    return rows


def response_frame(t, start='initial', outcome='variation_5_25'):
    t = t.assign(initial_square=t[start]**2)
    first = expected_activity(t, 'initial_square'); later = expected_activity(t, outcome)
    y, s = logarithmic_continuation(t, outcome)
    v = t[outcome].to_numpy(float)
    keep = np.isfinite(first) & np.isfinite(later) & np.isfinite(y) & np.isfinite(s) & (v > 0) & t.group.isin(['announcement', 'control']).to_numpy(bool)
    f = t[keep]
    return pd.DataFrame(dict(day=f.day.astype(str), is_event=f.group.eq('announcement').to_numpy(bool), x=f[start].to_numpy(float)/np.sqrt(first[keep]),
                             unit=np.sqrt(first[keep])/f.tick.to_numpy(float), a=v[keep]/later[keep], y=y[keep], s=s[keep], raw=f[start].abs().to_numpy(float),
                             log_activity=np.log(v[keep]), log_expected=np.log(later[keep]), year=f.year.to_numpy(int))).reset_index(drop=True)


def slope_test(x, y, s, draws, rng):
    X = np.column_stack([np.ones(len(x)), np.abs(x), s])
    est, se, p = wild_p(y, X, np.arange(len(x)), 1, draws, rng)
    return est, se, p


def fast_slope_tests(x, y, s, draws, rng):
    n = len(x)
    X = np.column_stack([np.ones(n), np.abs(x), s])
    inv = np.linalg.inv(X.T@X); beta = inv@X.T@y; res = y-X@beta
    a = (inv@X.T)[1]; c = n/(n-3)
    t0 = beta[1]/np.sqrt(c*np.sum((a*res)**2))
    R = X[:, [0, 2]]; fitted = R@np.linalg.lstsq(R, y, rcond=None)[0]; e = y-fitted
    Y = fitted[:, None]+e[:, None]*rng.choice([-1., 1.], size=(n, draws))
    B = inv@X.T@Y; E = Y-X@B
    T = B[1]/np.sqrt(c*np.sum((a[:, None]*E)**2, axis=0))
    return float(beta[1]), float((1+np.sum(np.abs(T) >= abs(t0)))/(draws+1))


def fit_jump_law(x, noise, scale, rng, draws=20000):
    levels = np.linspace(.05, .95, 19)
    target = np.quantile(np.abs(x), levels)
    base = scale*rng.choice(noise, size=draws); uniform = rng.random(draws); laplace = rng.laplace(size=draws)

    def distance(p):
        share, tau = 1/(1+np.exp(-p[0])), np.exp(p[1])
        return float(np.sum((np.quantile(np.abs(base+np.where(uniform < share, 0., tau*laplace)), levels)-target)**2))

    best = None
    for share in (-2., 0., 2.):
        for tau in np.log(np.maximum(np.std(x), .05)*np.array([.3, 1., 2.])):
            r = scipy.optimize.minimize(distance, [share, tau], method='Nelder-Mead', options=dict(maxiter=400))
            if best is None or r.fun < best.fun:
                best = r
    return float(1/(1+np.exp(-best.x[0]))), float(np.exp(best.x[1])), float(best.fun)


def simulate_response(f, law, response, rng, replications, draws):
    e, c = f[f.is_event], f[~f.is_event]
    ratio = float(np.exp(e.y.mean()-c.y.mean()))
    scale = 1. if law == 'control_law' else np.sqrt(ratio)
    share, tau, distance = fit_jump_law(e.x.to_numpy(float), c.x.to_numpy(float), scale, rng)
    unit, s = e.unit.to_numpy(float), e.s.to_numpy(float)
    nx, ny = c.x.to_numpy(float), c.y.to_numpy(float)
    n = len(e); slopes, rejected = [], []
    for _ in range(replications):
        j = rng.integers(len(c), size=n)
        jump = np.where(rng.random(n) < share, 0., tau*rng.laplace(size=n))
        effect = response*np.abs(jump)
        noise = nx[j]*(np.sqrt(ratio*np.exp(effect-effect.mean())) if law != 'control_law' else 1.)
        x = np.round((jump+noise)*unit)/unit
        b, p = fast_slope_tests(x, np.log(ratio)+ny[j]+effect, s, draws, rng)
        slopes.append(b); rejected.append(p <= CHOICES['resolution_check']['nominal'])
    return dict(law=law, response=response, jump_free_share=share, jump_scale=tau, quantile_distance=distance, median_slope=float(np.median(slopes)),
                slope_p05=float(np.quantile(slopes, .05)), slope_p95=float(np.quantile(slopes, .95)), rejection=float(np.mean(rejected)))


def resolution_check(t, sample, seed, smoke=False):
    f = response_frame(t)
    e = f[f.is_event]
    q1, q3 = np.quantile(np.abs(e.x), [.25, .75])
    reference = float(np.log(CHOICES['reference_response'])/(q3-q1))
    k = CHOICES['resolution_check']; reps, draws = (20, 49) if smoke else (k['replications'], k['draws'])
    rows = []
    for law in ('control_law', 'follows_later_activity'):
        for multiple in (0., .1, .2, .3, .5, 1., 2., 3., 4.):
            rng = np.random.default_rng([seed, int(10*multiple), int(law == 'control_law')])
            rows.append(dict(sample=sample, n_announcements=len(e), first_quartile=float(q1), third_quartile=float(q3), reference_slope=reference,
                             multiple_of_reference=multiple, **simulate_response(f, law, multiple*reference, rng, reps, draws)))
    r = pd.DataFrame(rows)
    null = r[r.multiple_of_reference.eq(0)].rejection.max(); power = r[r.multiple_of_reference.eq(1)].rejection.min()
    powers = r[r.multiple_of_reference.gt(0)].groupby('multiple_of_reference').rejection.min()
    enough = powers[powers >= k['power']]
    detectable = float(CHOICES['reference_response']**enough.index.min()-1) if len(enough) else np.nan
    verdict = dict(sample=sample, n_announcements=len(e), largest_false_positive_rate=float(null), smallest_power=float(power), smallest_detectable_response=detectable,
                   passed=bool(null <= k['false_positives'] and power >= k['power']))
    return rows, verdict, f


def response_estimate(f, simulated, draws, rng):
    e, c = f[f.is_event], f[~f.is_event]
    est, se, p = slope_test(e.x.to_numpy(float), e.y.to_numpy(float), e.s.to_numpy(float), draws, rng)
    control, control_se, _ = slope_test(c.x.to_numpy(float), c.y.to_numpy(float), c.s.to_numpy(float), 99, rng)
    q1, q3 = np.quantile(np.abs(e.x), [.25, .75]); margin = np.log(CHOICES['response_margin'])/(q3-q1)
    null = simulated[simulated.multiple_of_reference.eq(0)].set_index('law')
    out = dict(n_announcements=len(e), slope=est, se=se, p_wild=p, control_slope=control, control_se=control_se,
               change_between_quartiles=float(np.exp(est*(q3-q1))-1), change_low95=float(np.exp((est-1.96*se)*(q3-q1))-1),
               change_high95=float(np.exp((est+1.96*se)*(q3-q1))-1), low90=est-1.645*se, high90=est+1.645*se, margin=float(margin),
               inside_margin=bool(est-1.645*se > -margin and est+1.645*se < margin),
               simulated_without_response_control_law=float(null.loc['control_law', 'median_slope']),
               simulated_without_response_following_activity=float(null.loc['follows_later_activity', 'median_slope']))
    base = float(c.a.mean())
    for law, v in [('control_law', 1.), ('follows_later_activity', np.maximum(e.a.to_numpy(float)/base, 1e-3))]:
        r = component_response(e.x, e.y, e.s, v)
        out.update({f'component_{name}_{law}': value for name, value in r.items()},
                   **{f'component_change_between_quartiles_{law}': float(np.exp(r['beta']*(q3-q1))-1)})
    return out


def response_sensitivity(t, draws, rng):
    rows = []
    for boundary, start, outcome in [(SPLIT, 'initial', 'variation_5_25'), (LATE_SPLIT, 'initial_10', 'variation_10_25')]:
        f = response_frame(t, start, outcome); e = f[f.is_event].reset_index(drop=True)
        x, raw, one = np.abs(e.x.to_numpy(float)), e.raw.to_numpy(float), np.ones(len(e))
        years = (e.year.to_numpy()[:, None] == np.unique(e.year)[1:]).astype(float)
        spread, raw_spread = np.subtract(*np.quantile(x, [.75, .25])), np.subtract(*np.quantile(raw, [.75, .25]))
        order = np.argsort(-x)

        def add(version, y, X, keep=None):
            keep = np.ones(len(y), bool) if keep is None else keep
            X = X[keep][:, np.ptp(X[keep], axis=0) + (np.arange(X.shape[1]) == 0) > 0]
            est, se, p = wild_p(y[keep], X, np.arange(int(keep.sum())), 1, draws, rng)
            rows.append(dict(boundary=boundary, version=version, n_announcements=int(keep.sum()), change_between_quartiles=float(np.exp(est)-1),
                             change_low95=float(np.exp(est-1.96*se)-1), change_high95=float(np.exp(est+1.96*se)-1), p_wild=p))

        y, free = e.y.to_numpy(float), e.log_activity.to_numpy(float)
        standard = np.column_stack([one, x/spread, e.s])
        scale_free = np.column_stack([one, raw/raw_spread, e.s, e.log_expected])
        add('standardised revision', y, standard)
        add('raw revision, free scale', free, scale_free)
        add('raw revision, free scale, year effects', free, np.column_stack([scale_free, years]))
        for k in (1, 3, 5):
            keep = np.ones(len(e), bool); keep[order[:k]] = False
            add(f'without the {k} largest revisions', y, standard, keep)
        if t['sample'].iloc[0] == FED_SAMPLE:
            zero = np.array([fed.in_zlb(pd.Timestamp(d)) for d in e.day])
            add('zero lower bound', y, standard, zero); add('positive rates', y, standard, ~zero)
    return rows


def tick_audit(t, sample):
    rows = []
    e = t[t.group.eq('announcement') & t.complete]
    sd = np.sqrt(e.local_square)/e.tick
    rule = CHOICES['resolution']
    for lo, hi, name in PERIODS+[(1999, 2030, 'all')]:
        at = (e.year > lo) & (e.year <= hi)
        if not at.any():
            continue
        c = t[t.group.eq('control') & t.complete & (t.year > lo) & (t.year <= hi)]
        rows.append(dict(sample=sample, period=name, announcements=int(at.sum()), median_sd_ticks=float(sd[at].median()),
                         first_quartile_sd_ticks=float(sd[at].quantile(.25)), share_at_least_three_ticks=float((sd[at] >= rule['ticks']).mean()),
                         zero_returns=float(e.local_zero[at].mean()), median_first_minute_ticks=float((e.first_minute[at].abs()/e.tick[at]).median()),
                         median_initial_ticks=float((e.initial[at].abs()/e.tick[at]).median()), controls=len(c),
                         control_median_sd_ticks=float((np.sqrt(c.local_square)/c.tick).median()), control_zero_returns=float(c.local_zero.mean())))
    last = rows[-1]
    return rows, bool(last['share_at_least_three_ticks'] >= rule['share'] and last['announcements'] >= rule['announcements'])


def minute_profile(t, group, sample):
    rows = []
    for prefix in ('variation', 'volume'):
        for k in range(1, MINUTES+1):
            measure = f'{prefix}_minute_{k}'
            ratio, psi, n, controls, _ = ratio_influence(t, measure, expected_activity(t, measure), group)
            rows.append(dict(sample=sample, group=group, measure=prefix, minute=k, n_announcements=n, ratio=ratio,
                             log_se=float(np.sqrt(np.sum(by_day(t, psi[:, None])**2)))))
    return rows


def select(t, first, last):
    d = pd.to_datetime(t.day)
    keep = np.ones(len(t), bool)
    if first is not None:
        keep &= (d >= first).to_numpy(bool)
    if last is not None:
        keep &= (d < last).to_numpy(bool)
    return t[keep].reset_index(drop=True)


def read_rule(slopes):
    out = []
    main = slopes[slopes.design.eq('disjoint') & slopes.support.eq('all')]
    for sample, g in main.groupby('sample', sort=False):
        widest = 'u_z' if g.coordinates.eq('u_z').any() else 'u'
        g = g[g.coordinates.eq(widest)]
        holds = bool(((g.event_estimate > 0) & (g.p_wild_announcements < .05) & (g.difference > 0) & (g.p_wild_difference < .05)).any())
        ordinary = bool((g.p_wild_difference >= .10).all())
        out.append(dict(sample=sample, coordinates=widest, verdict='amplitude' if holds else ('ordinary_persistence' if ordinary else 'intermediate')))
    return out


def build_panel(historical_build, generation_build, ecb_minute_dir, ecb_five_dirs, fed_dir, fed_minute_dir, calendar, releases):
    stale = CHOICES['stale_minutes']
    bund, bund_files = load_bund_minute_dir(ecb_minute_dir)
    _, verdict = certify_bund(bund, bund_files, ecb_five_dirs)
    if verdict != 'interval_start':
        raise ValueError(f'BUND_MINUTE_LABELS_NOT_CERTIFIED: {verdict}')
    five, five_hashes = load_ecb_five_minutes(ecb_five_dirs)
    tables, returns, volumes, worst = [], [], [], {}
    for sample, build in [('H_2000_2012', historical_build), ('G_2013_2025', generation_build)]:
        t, R, V, gap = ecb_rows(sample, build, bund, five, stale)
        if gap > 1e-9:
            raise ValueError(f'FROZEN_NET_RETURNS_NOT_REPRODUCED: {sample}, {gap}')
        tables.append(t); returns.append(R); volumes.append(V); worst[sample] = gap
    t, R, V, fed_files = fed_rows(fed_dir, fed_minute_dir, calendar, releases, stale)
    tables.append(t); returns.append(R); volumes.append(V)
    panel = add_measures(pd.concat(tables, ignore_index=True), np.vstack(returns), np.vstack(volumes))
    source = dict(bund_minute_files=len(bund_files), fed_minute_files=len(fed_files), ecb_five_minute_contracts=len(five_hashes),
                  largest_difference_from_frozen_returns=worst, fed_calendar_sha256=digest(calendar), releases_sha256=digest(releases),
                  historical_build_sha256=digest(Path(historical_build)/'status.json'), generation_build_sha256=digest(Path(generation_build)/'status.json'))
    return panel, source


def sample_counts(panel):
    rows = []
    for (sample, group), g in panel.groupby(['sample', 'group'], sort=False):
        rows.append(dict(sample=sample, group=group, days=len(g), complete=int(g.complete.sum()), with_missing_minutes=int((g.complete & (g.missing > 0)).sum()),
                         policy_available=int(np.isfinite(g.policy_5).sum()), equity_available=int(np.isfinite(g.equity_5).sum()),
                         first=str(g.day.min()), last=str(g.day.max())))
    return pd.DataFrame(rows)


def analyse(panel, out, smoke=False):
    draws, seed = (49 if smoke else CHOICES['draws']), CHOICES['seed']
    sample_counts(panel).to_csv(out/'later_activity_samples.csv', index=False)
    ticks, tick_rule = [], {}
    for sample in MAIN:
        rows, passed = tick_audit(panel[panel['sample'].eq(sample)], sample)
        ticks += rows; tick_rule[sample] = passed
    pd.DataFrame(ticks).to_csv(out/'later_activity_ticks.csv', index=False)
    level, tests, form, direction, path, classes, slopes, checks, verdicts, responses, profile, sensitivity = ([] for _ in range(12))
    for k, (name, sample, first, last) in enumerate(VARIANTS):
        t = select(panel[panel['sample'].eq(sample)], first, last)
        groups = ['announcement']+(['minutes', 'beige_book'] if sample == FED_SAMPLE else [])
        for i, group in enumerate(groups):
            for j, prefix in enumerate(('variation', 'volume')):
                rows, test = level_table(t, group, prefix, draws, np.random.default_rng([seed, 1, k, i, j]))
                level += [dict(sample=name, group=group, **r) for r in rows]
                tests.append(dict(sample=name, group=group, measure=prefix, **test))
                form.append(dict(sample=name, group=group, **excess_form(t, f'{prefix}_5_25', group, draws, np.random.default_rng([seed, 2, k, i, j]))))
        for i, (label, start, column, scale) in enumerate([('primary', 'initial', 'later', 'variation_5_25'), ('one_minute_gap', 'initial', 'later_after_gap', 'variation_5_25'),
                                                            ('boundary_at_ten', 'initial_10', 'later_10', 'variation_10_25')]):
            direction.append(dict(sample=name, version=label, **direction_table(t, draws, np.random.default_rng([seed, 3, k, i]), start, column, scale)))
        rows, summary = path_ratio_table(t, draws, np.random.default_rng([seed, 4, k]))
        classes += [dict(sample=name, **r) for r in rows]; path.append(dict(sample=name, **summary))
        slopes += slope_rows(t, name, draws, np.random.default_rng([seed, 5, k]))
        for group in groups:
            profile += minute_profile(t, group, name)
        if name == 'G_since_20220721':
            continue
        rows, verdict, f = resolution_check(t, name, seed+k, smoke)
        checks += rows; verdicts.append(verdict)
        if verdict['passed']:
            responses.append(dict(sample=name, **response_estimate(f, pd.DataFrame(rows), draws, np.random.default_rng([seed, 6, k]))))
            sensitivity += [dict(sample=name, **r) for r in response_sensitivity(t, draws, np.random.default_rng([seed, 9, k]))]
    strict, stateless = [], []
    for k, sample in enumerate(MAIN):
        t = panel[panel['sample'].eq(sample)].copy(); t['complete'] = t.complete & t.missing.eq(0); t = t.reset_index(drop=True)
        for column in [c for c in t if c.startswith(('variation_', 'volume_'))]:
            t.loc[~t.complete, column] = np.nan
        strict_sample = t
        for j, prefix in enumerate(('variation', 'volume')):
            rows, _ = level_table(t, 'announcement', prefix, draws, np.random.default_rng([seed, 7, k, j]))
            strict += [dict(sample=sample, group='announcement', **r) for r in rows]
        t = panel[panel['sample'].eq(sample)].reset_index(drop=True)
        for i, group in enumerate(['announcement']+(['minutes', 'beige_book'] if sample == FED_SAMPLE else [])):
            for j, prefix in enumerate(('variation', 'volume')):
                rows, _ = level_table(t, group, prefix, draws, np.random.default_rng([seed, 10, k, i, j]), state=False)
                stateless += [dict(sample=sample, group=group, **r) for r in rows]
        t = strict_sample
        slopes += [dict(r, sample=sample+'_no_missing_minute') for r in slope_rows(t, sample, draws, np.random.default_rng([seed, 8, k]), ('disjoint',))]
    tables = dict(level=level, level_tests=tests, excess_form=form, direction=direction, path_ratio=path, path_ratio_classes=classes, slopes=slopes,
                  resolution_check=checks, resolution_verdicts=verdicts, response=responses, response_sensitivity=sensitivity, minute_profile=profile, level_no_missing_minute=strict, level_without_prior_state=stateless)
    for name, rows in tables.items():
        pd.DataFrame(rows).to_csv(out/f'later_activity_{name}.csv', index=False)
    reading = read_rule(pd.DataFrame(slopes))
    pd.DataFrame(reading).to_csv(out/'later_activity_slope_reading.csv', index=False)
    return dict(tick_rule=tick_rule, resolution=verdicts, slope_reading=reading)


def later_activity(out, plan, smoke=False, private=None, **sources):
    out = new_output(out)
    dump(out/'run_manifest.json', dict(status='running', mode='later_activity_exploratory'))
    panel, provenance = build_panel(**sources)
    if private is not None:
        Path(private).mkdir(parents=True, exist_ok=True)
        panel.to_csv(Path(private)/'later_activity_panel.csv', index=False)
    summary = analyse(panel, out, smoke)
    sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True, capture_output=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=REPO, text=True, capture_output=True).stdout)
    result = dict(status='complete_smoke_not_for_inference' if smoke else 'complete_later_activity', mode='later_activity_exploratory', created_utc=timestamp(),
                  plan_sha256=digest(plan), choices=CHOICES, git_sha=sha, git_dirty=dirty, provenance=provenance, summary=summary, code_hashes=code_hashes(),
                  python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__)
    dump(out/'run_manifest.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'code_hashes'}, indent=2, default=str), flush=True)
    return result


def main():
    p = argparse.ArgumentParser(prog='python -m confirmation_analysis.later_activity')
    p.add_argument('--historical-build', type=Path, required=True); p.add_argument('--generation-build', type=Path, required=True)
    p.add_argument('--ecb-minute-dir', type=Path, required=True); p.add_argument('--ecb-five-dir', type=Path, action='append', required=True)
    p.add_argument('--fed-dir', type=Path, required=True); p.add_argument('--fed-minute-dir', type=Path, required=True)
    p.add_argument('--fed-calendar', type=Path, required=True); p.add_argument('--releases', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--private-dir', type=Path); p.add_argument('--smoke', action='store_true')
    a = p.parse_args()
    later_activity(a.output, a.plan, a.smoke, a.private_dir, historical_build=a.historical_build, generation_build=a.generation_build,
                   ecb_minute_dir=a.ecb_minute_dir, ecb_five_dirs=a.ecb_five_dir, fed_dir=a.fed_dir, fed_minute_dir=a.fed_minute_dir,
                   calendar=a.fed_calendar, releases=a.releases)


if __name__ == '__main__':
    main()
