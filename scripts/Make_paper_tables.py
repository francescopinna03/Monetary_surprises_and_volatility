import argparse
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from confirmation_analysis.later_activity import FED_SAMPLE, response_frame, select
from confirmation_analysis.later_activity_subsets import read_panel

PAPER = REPO/'reference_outputs'/'paper'
RUN = PAPER/'later_activity_20261224'
SUBSETS = PAPER/'later_activity_subsets_20261224'
FROZEN = PAPER/'ecb_confirmation_20260915'
ECB_MINUTE = PAPER/'ecb_minute_20260928'
FED_MINUTE = PAPER/'fed_minute_20261109'
FIRST_REPLICATION = PAPER/'fomc_replication_20260929'
REPLICATION = PAPER/'fomc_replication_20261005'
CONTROL_DAYS = PAPER/'placebo_20261109'
BLOCKS = [('5_10', '5 to 10'), ('10_15', '10 to 15'), ('15_20', '15 to 20'), ('20_25', '20 to 25'), ('5_25', '5 to 25')]
COLUMNS = [('H_2000_2012', 'announcement'), ('G_2013_2025', 'announcement'), ('G_before_20220721', 'announcement'),
           (FED_SAMPLE, 'announcement'), (FED_SAMPLE, 'minutes'), (FED_SAMPLE, 'beige_book')]
SHORT = dict(H_2000_2012='ECB 2000--2012', G_2013_2025='ECB 2013--2025', G_before_20220721='ECB to June 2022', FED_2008_2026='FOMC')
MAIN = ['H_2000_2012', 'G_2013_2025', FED_SAMPLE]
IDENTIFIED = ['G_2013_2025', 'G_before_20220721', FED_SAMPLE]
SLOPES = [('H_2000_2012', 'u', 'abs_u', 'Two-year contract'), ('G_2013_2025', 'u_z', 'abs_u', 'Two-year contract'), ('G_2013_2025', 'u_z', 'abs_z', 'Equity contract'),
          (FED_SAMPLE, 'u_z', 'abs_u', 'Two-year contract'), (FED_SAMPLE, 'u_z', 'abs_z', 'Equity contract')]
OUTCOMES = [('variation', 'Panel A. Realized variance'), ('volume', 'Panel B. Trading volume')]
PERIODS = [('ecb_2000_2007', 'ECB 2000--2007'), ('ecb_2008_2012', 'ECB 2008--2012'), ('ecb_2013_2019', 'ECB 2013--2019'), ('ecb_2020_2022', 'ECB 2020 to June 2022'),
           ('ecb_since_20220721', 'ECB since July 2022'), ('fomc_2008_2012', 'FOMC 2008--2012'), ('fomc_2013_2019', 'FOMC 2013--2019'), ('fomc_2020_2026', 'FOMC 2020--2026'),
           ('fomc_2013_2018_with_conference', 'FOMC 2013--2018, with press conference'), ('fomc_2013_2018_without_conference', 'FOMC 2013--2018, without press conference')]


def read(run, name, stem='later_activity'):
    return pd.read_csv(Path(run)/f'{stem}_{name}.csv')


def number(x, digits=2):
    return f'{round(x, digits)+0.:.{digits}f}'.replace('-', '$-$')


def percent(x, digits=0):
    return (f'{round(100*x)+0:d}' if digits == 0 else f'{100*x:.{digits}f}').replace('-', '$-$')


def probability(p):
    return '$<$0.001' if p < .001 else f'{p:.3f}'


def exact(p, places='0.0001'):
    return str(Decimal(str(round(p, 8))).quantize(Decimal(places), ROUND_HALF_UP))


def together(values):
    *head, last = values
    return f"{', '.join(head)} and {last}"


def interval(low, high, digits=2):
    return f'[{number(low, digits)}, {number(high, digits)}]'


def line(name, cells):
    return f'{name} & '+' & '.join(cells)+r' \\'


def small(cells):
    return line('', [rf'\scriptsize {c}' if c else '' for c in cells])


def table(columns, header, body, caption, label, note, wide=False):
    first, last = (r'\resizebox{\textwidth}{!}{', '}') if wide else ('', '')
    lines = [r'\begin{table}[H]\centering\small', rf'\caption{{{caption}}}\label{{{label}}}', rf'{first}\begin{{tabular}}{{{columns}}}\toprule']
    lines += header+[r'\midrule']+body+[rf'\bottomrule\end{{tabular}}{last}', rf'\begin{{minipage}}{{0.95\textwidth}}\footnotesize\vspace{{2pt}} {note}\end{{minipage}}', r'\end{table}', '']
    return '\n'.join(lines)


def pick(t, **keys):
    for name, value in keys.items():
        t = t[t[name].eq(value)]
    if len(t) != 1:
        raise ValueError(f'ROW_NOT_UNIQUE: {keys}, {len(t)}')
    return t.iloc[0]


def samples_table(run):
    s, t, level = read(run, 'samples').set_index(['sample', 'group']), read(run, 'ticks'), read(run, 'level')
    t = t[t.period.eq('all')].set_index('sample')
    body = [line('Release', ['press release', 'press release', 'statement']), line('Ten-year contract', ['Bund', 'Bund', 'Treasury note']),
            line('Release time', ['13:45', '13:45, 14:15', '14:15, 12:30, 14:00']), line('Release dates', ['181', '112', '138']),
            line('Announcements with a complete window', [f"{s.loc[(k, 'announcement'), 'complete']}" for k in MAIN]),
            line('Announcements with expected variance', [f"{pick(level, sample=k, group='announcement', measure='variation_5_25').n_announcements}" for k in MAIN]),
            line('Control days with a complete window', [f"{s.loc[(k, 'control'), 'complete']:,}" for k in MAIN]), r'\addlinespace',
            line('One-minute standard deviation, announcements, ticks', [number(t.loc[k, 'median_sd_ticks']) for k in MAIN]),
            line('One-minute standard deviation, control days, ticks', [number(t.loc[k, 'control_median_sd_ticks']) for k in MAIN]),
            line('Announcements with at least three ticks, percent', [percent(t.loc[k, 'share_at_least_three_ticks']) for k in MAIN]),
            line('Median absolute initial revision, ticks', [number(t.loc[k, 'median_initial_ticks'], 1) for k in MAIN])]
    minutes, beige = s.loc[(FED_SAMPLE, 'minutes'), 'complete'], s.loc[(FED_SAMPLE, 'beige_book'), 'complete']
    return table('lccc', [line('', [SHORT[k] for k in MAIN])], body, 'Samples, release times and price resolution of the one-minute data.', 'tab:samples',
                 'Release times are Central European Time for the ECB, which moved from 13:45 to 14:15 on 21 July 2022, and Eastern Time for the FOMC, which has released its statement at 14:00 since March 2013. '
                 'Three dates of the first period are not admitted, two because no document states the release time and one because the bars of the interest-rate futures are missing, and two statements of 2015 lack '
                 'part of the bars. Expected variance is not defined for announcements without a slow state or without price variation in the hour before the release. The one-minute standard deviation is the median '
                 'across days of the root mean square of the returns of minutes 2 to 5, in units of the minimum price increment, 0.01 for the Bund and 1/64 for the Treasury note. '
                 f'The two other releases of the Federal Reserve provide {minutes} complete windows for the FOMC minutes and {beige} for the Beige Book.', True)


def level_block(level, prefix):
    out = []
    for key, name in BLOCKS:
        r = [pick(level, sample=sample, group=group, measure=f'{prefix}_{key}') for sample, group in COLUMNS]
        out += [line(name, [number(q.ratio) for q in r]), small([interval(q.low, q.high) for q in r])]
    return out


def level_table(run):
    level, tests, stateless = read(run, 'level'), read(run, 'level_tests'), read(run, 'level_without_prior_state')
    body = []
    for prefix, title in OUTCOMES:
        body += [rf'\multicolumn{{7}}{{l}}{{\textit{{{title}}}}} \\[2pt]']+level_block(level, prefix)
        whole = [pick(level, sample=sample, group=group, measure=f'{prefix}_5_25') for sample, group in COLUMNS]
        cells = ['' if sample == 'G_before_20220721' else number(pick(stateless, sample=sample, group=group, measure=f'{prefix}_5_25').ratio) for sample, group in COLUMNS]
        q = [pick(tests, sample=sample, group=group, measure=prefix) for sample, group in COLUMNS]
        body += [r'\addlinespace', line('Geometric means', [number(r.geometric_ratio) for r in whole]), line('No prior hour', cells),
                 line('First over last block', [number(r.first_over_last) for r in q]), line(r'$p$, no excess', [probability(r.p_joint_no_excess) for r in q])]
        if prefix == 'variation':
            body.append(r'\midrule')
    header = [line('Minutes', ['ECB', 'ECB', 'ECB', 'FOMC', 'FOMC', 'Beige']), line('', ['2000--2012', '2013--2025', 'to June 2022', 'statements', 'minutes', 'Book'])]
    return table('lcccccc', header, body, 'Activity of the ten-year contract after the first five minutes, relative to control days.', 'tab:level',
                 'Each entry is the mean of normalized activity on the days of the column divided by the same mean on control days. Brackets hold 95 percent intervals from a wild bootstrap of the scores that '
                 'includes the estimation of expected activity. The lower rows of each panel refer to minutes 5 to 25. They report the ratio of geometric means, the ratio obtained when the hour before the release '
                 'is not among the predictors, the ratio between the first and the last block, and the $p$-value of a joint test of no excess in the four blocks. The FOMC minutes and the Beige Book are those released at 14:00 '
                 'from 13 March 2013.')


def slopes_table(run):
    s = read(run, 'slopes'); s = s[s.support.eq('all')]
    body = []
    for prefix, title in OUTCOMES:
        body.append(rf'\multicolumn{{7}}{{l}}{{\textit{{{title}}}}} \\[2pt]')
        for sample, coordinates, term, name in SLOPES:
            r = [pick(s, sample=sample, design=d, measure=prefix, coordinates=coordinates, term=term) for d in ('same_window', 'disjoint')]
            body += [line(f'{SHORT[sample]}, {name.split()[0].lower()}', [c for q in r for c in (number(q.event_estimate, 3), number(q.control_estimate, 3), probability(q.p_wild_difference))]),
                     small([c for q in r for c in (f'({number(q.event_se, 3)})', f'({number(q.control_se, 3)})', '')])]
        if prefix == 'variation':
            body.append(r'\midrule')
    header = [r' & \multicolumn{3}{c}{Common window, 0 to 25} & \multicolumn{3}{c}{Separate intervals, 0 to 5 and 5 to 25} \\', r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}',
              line('', ['Announcements', 'Control', '$p$, equal']*2)]
    return table('lcccccc', header, body, 'Slopes of variance and volume on the magnitude of the surprise.', 'tab:slopes',
                 'Coefficients on $|u_d|$, the two-year contract, and on $|z_d|$, the equity contract, in equation~\\eqref{eq:slopes}, with standard errors clustered by day in parentheses. In the common window surprise and '
                 'outcome cover minutes 0 to 25. In the separate design the surprise covers minutes 0 to 5 and the outcome minutes 5 to 25, and each surprise is in units of its standard deviation on control days over '
                 'its own interval. The test of equal slopes on announcement and control days is a restricted wild bootstrap with 4,999 draws. An equity contract aligned with the release is not available before mid-2011.', True)


def version(s, k, name, boundary=5):
    return pick(s, sample=k, version=name, boundary=boundary)


def response_table(run):
    r, s, v = read(run, 'response').set_index('sample'), read(run, 'response_sensitivity'), read(run, 'resolution_verdicts').set_index('sample')
    c = read(run, 'resolution_check'); c = c[c.multiple_of_reference.eq(0)]
    quartiles = c.drop_duplicates('sample').set_index('sample')

    def null_range(k):
        q = c[c['sample'].eq(k)]
        spread = quartiles.loc[k, 'third_quartile']-quartiles.loc[k, 'first_quartile']
        return f'{percent(np.expm1(q.slope_p05.min()*spread))} to {percent(np.expm1(q.slope_p95.max()*spread))}'
    each = lambda f: [f(k) for k in IDENTIFIED]
    body = [line('Announcements', each(lambda k: f"{int(r.loc[k, 'n_announcements'])}")),
            line('First and third quartile of the revision', each(lambda k: f"{number(quartiles.loc[k, 'first_quartile'])}, {number(quartiles.loc[k, 'third_quartile'])}")),
            line('Slope', each(lambda k: number(r.loc[k, 'slope'], 3))), small(each(lambda k: f"({number(r.loc[k, 'se'], 3)})")),
            line('Slope on control days', each(lambda k: number(r.loc[k, 'control_slope'], 3))), small(each(lambda k: f"({number(r.loc[k, 'control_se'], 3)})")),
            r'\addlinespace', line('Change between quartiles, percent', each(lambda k: percent(r.loc[k, 'change_between_quartiles']))),
            line(r'\quad 95 percent interval', each(lambda k: f"[{percent(r.loc[k, 'change_low95'])}, {percent(r.loc[k, 'change_high95'])}]")),
            line(r'\quad $p$, no dependence', each(lambda k: probability(r.loc[k, 'p_wild']))),
            line('Simulated without dependence, percent', each(null_range)),
            line('Exact likelihood, ordinary noise, percent', each(lambda k: percent(r.loc[k, 'component_change_between_quartiles_control_law']))),
            line('Exact likelihood, noise following activity, percent', each(lambda k: percent(r.loc[k, 'component_change_between_quartiles_follows_later_activity']))),
            r'\addlinespace', line('Raw units with year effects, percent', each(lambda k: percent(version(s, k, 'raw revision, free scale, year effects').change_between_quartiles))),
            line('Without the five largest revisions, percent', each(lambda k: percent(version(s, k, 'without the 5 largest revisions').change_between_quartiles))),
            line('Initial interval of ten minutes, percent', each(lambda k: percent(version(s, k, 'standardised revision', 10).change_between_quartiles))),
            r'\addlinespace', line('False positives of the test, percent', each(lambda k: percent(v.loc[k, 'largest_false_positive_rate'], 1))),
            line('Smallest detectable change, percent', each(lambda k: percent(v.loc[k, 'smallest_detectable_response'])))]
    return table('lccc', [line('', [SHORT[k] for k in IDENTIFIED])], body, 'Later variance and the size of the initial revision.', 'tab:response',
                 'Estimates of equation~\\eqref{eq:response} on announcement days, with standard errors in parentheses. The change is the percentage increase in the variance of minutes 5 to 25, relative to its expected value, '
                 'when the absolute standardized revision moves from its first to its third quartile across announcements. The simulated range holds the 5th and the 95th percentile of the same estimate when later variance '
                 'does not depend on the announcement component of the revision. The exact likelihood separates that component from ordinary noise. The false positives are the rejections of the nominal 5 percent test in '
                 'the samples simulated without dependence, and the smallest detectable change is the smallest dependence that the test finds in at least half of the simulated samples.')


def direction_table(run):
    d, p = read(run, 'direction'), read(run, 'path_ratio').set_index('sample')
    body = []
    for name, title in [('primary', 'Later return from minute 5'), ('one_minute_gap', 'Later return from minute 6'), ('boundary_at_ten', 'Initial interval of ten minutes')]:
        r = [pick(d, sample=k, version=name) for k in MAIN]
        body += [line(title, [number(q.announcement) for q in r]), line(r'\quad 90 percent interval', [interval(q.announcement_low90, q.announcement_high90) for q in r]),
                 line(r'\quad Control days', [number(q.control) for q in r]), line(r'\quad $p$, equal', [probability(q.p_difference) for q in r])]
    body += [r'\addlinespace', line('Net change over path length, announcements', [number(p.loc[k, 'announcements'], 3) for k in MAIN]),
             line(r'\quad Difference from control days', [number(p.loc[k, 'difference'], 3) for k in MAIN]),
             line(r'\quad 95 percent interval', [interval(p.loc[k, 'low'], p.loc[k, 'high'], 3) for k in MAIN])]
    return table('lccc', [line('', [SHORT[k] for k in MAIN])], body, 'Direction of the price change that follows the initial revision.', 'tab:direction',
                 'The first three blocks report the coefficient of the later return of the ten-year contract, up to minute 25, on its initial return, both divided by the expected standard deviation of the later return. '
                 'A coefficient of 0.2 means that a further fifth of the initial revision follows in the same direction, and 0.2 in absolute value is the margin declared for a small continuation. The version from minute 6 '
                 'removes the price that the two returns share. The last block compares the absolute later return with the sum of the absolute one-minute returns within classes of later variance measured in ticks. It '
                 'leaves out the 28 FOMC statements of the highest class, which have fewer than 20 comparable control days.')


def family_table():
    f, first = [pd.read_csv(d/'fed_primary_family.csv').set_index('id').loc[['F1', 'F2', 'F3']] for d in (REPLICATION, FIRST_REPLICATION)]
    c = pd.read_csv(CONTROL_DAYS/'placebo_tests.csv')
    names = dict(F1='F1, coefficient on $|u|$ above zero', F2='F2, coefficient on $|z|$ above zero', F3='F3, elasticity between zero and one')
    body = [line(names[k], [number(f.loc[k, 'estimate'], 3), exact(f.loc[k, 'p_one_sided']), exact(f.loc[k, 'p_holm']), 'yes' if f.loc[k, 'rejected_at_5pct'] else 'no']) for k in ('F1', 'F2', 'F3')]
    body += [r'\midrule', r'\multicolumn{5}{l}{\textit{Panel B. The same coefficients on control days}} \\[2pt]', line('', ['Statements', 'Control days', '$p$, equal', '']), r'\cmidrule(lr){2-4}']
    for term, name in [('abs_u', 'Coefficient on $|u|$'), ('abs_z', 'Coefficient on $|z|$')]:
        r = pick(c, sample=FED_SAMPLE, measure='BV', coordinates='u_z', spec='mean', support='all', term=term)
        body += [line(name, [number(r.event_estimate, 3), number(r.control_estimate, 3), probability(r.p_wild_difference), '']), small([f'({number(r.event_se, 3)})', f'({number(r.control_se, 3)})', '', ''])]
    body.append(line('Days', [f'{int(r.n_events)}', f'{int(r.n_controls):,}', '', '']))
    header = [r'\multicolumn{5}{l}{\textit{Panel A. Declared family of tests}} \\[2pt]', line('', ['Estimate', 'One-sided $p$', 'Holm $p$', 'Confirmed'])]
    return table('lcccc', header, body, 'Pre-registered family on FOMC statements and the same coefficients on control days.', 'tab:family',
                 'The outcome is the abnormal log bipower variation of the ten-year Treasury note future over the 25 minutes after the release, from five-minute bars, and the surprises cover the same window. F1 and F2 use a '
                 'restricted wild bootstrap with 19,999 draws, and F3 is an intersection--union of two one-sided tests. Panel A is computed on the calendar corrected on 5 October 2026. The first run, on 29 September 2026, '
                 f'gave {together(number(x, 3) for x in first.estimate)} with Holm-adjusted $p$-values of {together(exact(x) for x in first.p_holm)}, and the same decisions. In Panel B the state enters without interactions, '
                 'standard errors are clustered by day '
                 'and the test of equality uses 4,999 draws. Protocol sha256 296e6acb9bed.')


def periods_table(subsets):
    level = read(subsets, 'level', 'later_activity_subsets')
    body = []
    for key, name in PERIODS:
        if key in ('fomc_2008_2012', 'fomc_2013_2018_with_conference'):
            body.append(r'\addlinespace')
        r = [pick(level, subset=key, measure=m) for m in ('variation_5_25', 'variation_20_25', 'volume_5_25')]
        body.append(line(name, [f'{int(r[0].n_announcements)}']+[c for q in r for c in (number(q.ratio), rf'\scriptsize {interval(q.low, q.high)}')]))
    header = [r' & & \multicolumn{2}{c}{Variance, 5 to 25} & \multicolumn{2}{c}{Variance, 20 to 25} & \multicolumn{2}{c}{Volume, 5 to 25} \\', r'\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}',
              line('Period', ['Days', 'Ratio', '95\\% interval', 'Ratio', '95\\% interval', 'Ratio', '95\\% interval'])]
    return table('lccccccc', header, body, 'Later activity relative to control days, by period and by presence of a press conference.', 'tab:periods',
                 'Ratios as in Table~\\ref{tab:level}, with expected activity estimated on the control days of the same period. Days are the announcements with expected variance. From 2013 to 2018 a press conference followed '
                 'the statements of March, June, September and December, and since 2019 it has followed every statement. The statement of 30 January 2013 is left out because its release time, 14:15, has too few control days in the period. The analysis by period was added after the main results.', True)


def sensitivity_table(run):
    s = read(run, 'response_sensitivity')
    names = [('standardised revision', 'Standardized revision'), ('raw revision, free scale', 'Raw units'), ('raw revision, free scale, year effects', 'Raw units with year effects'),
             ('without the 1 largest revisions', 'Without the largest revision'), ('without the 3 largest revisions', 'Without the three largest'), ('without the 5 largest revisions', 'Without the five largest'),
             ('zero lower bound', 'Zero lower bound'), ('positive rates', 'Positive rates')]
    body = []
    for boundary, title in [(5, 'Panel A. Boundary at five minutes'), (10, 'Panel B. Boundary at ten minutes')]:
        body.append(rf'\multicolumn{{4}}{{l}}{{\textit{{{title}}}}} \\[2pt]')
        for key, name in names:
            cells = []
            for k in IDENTIFIED:
                q = s[s['sample'].eq(k) & s.version.eq(key) & s.boundary.eq(boundary)]
                cells.append(f'{percent(q.iloc[0].change_between_quartiles)} [{percent(q.iloc[0].change_low95)}, {percent(q.iloc[0].change_high95)}]' if len(q) else '')
            body.append(line(name, cells))
        if boundary == 5:
            body.append(r'\midrule')
    return table('lccc', [line('', [SHORT[k] for k in IDENTIFIED])], body, 'Later variance and the size of the initial revision, alternative specifications.', 'tab:sensitivity',
                 'Percentage changes with 95 percent intervals. In raw units the logarithm of later variance is regressed on the absolute revision, on the logarithm of expected variance and on the state, and the change refers '
                 'to the quartiles of the raw revision. Only the boundary at ten minutes was in the plan. The other versions were added after the main result in order to test it.')


def slope_sensitivity_table(run):
    s = read(run, 'slopes'); s = s[s.support.eq('all')]
    body = []
    for prefix, title in OUTCOMES:
        body.append(rf'\multicolumn{{7}}{{l}}{{\textit{{{title}}}}} \\[2pt]')
        for sample, coordinates, term, name in SLOPES[:3]+[('G_before_20220721', 'u_z', 'abs_u', 'Two-year contract'), ('G_before_20220721', 'u_z', 'abs_z', 'Equity contract')]+SLOPES[3:]:
            cells = []
            for source, design in [(sample, 'disjoint_10'), (sample+'_no_missing_minute' if sample in MAIN else sample, 'disjoint')]:
                q = pick(s, sample=source, design=design, measure=prefix, coordinates=coordinates, term=term)
                cells += [number(q.event_estimate, 3), number(q.control_estimate, 3), probability(q.p_wild_difference)]
            body.append(line(f"{SHORT[sample]}, {name.split()[0].lower()}", cells))
        if prefix == 'variation':
            body.append(r'\midrule')
    header = [r' & \multicolumn{3}{c}{Boundary at ten minutes} & \multicolumn{3}{c}{No minute without trades} \\', r'\cmidrule(lr){2-4}\cmidrule(lr){5-7}', line('', ['Announcements', 'Control', '$p$, equal']*2)]
    return table('lcccccc', header, body, 'Slopes over separate intervals, alternative specifications.', 'tab:slopesensitivity',
                 'As in the right half of Table~\\ref{tab:slopes}. In the left half the surprise covers minutes 0 to 10 and the outcome minutes 10 to 25. The right half keeps only the windows in which every minute has a trade, '
                 'and for the ECB to June 2022 it reports the specification of Table~\\ref{tab:slopes} on that subsample.', True)


def excess_table(run):
    e = read(run, 'excess_form')
    rows = [('H_2000_2012', 'announcement', 'ECB 2000--2012'), ('G_2013_2025', 'announcement', 'ECB 2013--2025'), (FED_SAMPLE, 'announcement', 'FOMC statements'), (FED_SAMPLE, 'minutes', 'FOMC minutes'),
            (FED_SAMPLE, 'beige_book', 'Beige Book')]
    body = []
    for sample, group, name in rows:
        q = [pick(e, sample=sample, group=group, measure=m) for m in ('variation_5_25', 'volume_5_25')]
        body.append(line(name, [c for r in q for c in (number(r.multiplicative_excess), probability(r.p_multiplicative), number(r.additive_excess_at_median), probability(r.p_additive))]))
    header = [r' & \multicolumn{4}{c}{Variance} & \multicolumn{4}{c}{Volume} \\', r'\cmidrule(lr){2-5}\cmidrule(lr){6-9}', line('', ['Multiplicative', '$p$', 'Additive', '$p$']*2)]
    return table('lcccccccc', header, body, 'Multiplicative and additive components of the excess of minutes 5 to 25.', 'tab:excess',
                 'Regression of the excess of normalized activity over its mean on control days on a constant, the multiplicative component, and on the inverse of expected activity divided by its median, the additive component, '
                 'announcement days only. The sum of the two components is the excess at median expected activity.', True)


def ticks_table(run):
    t = read(run, 'ticks')
    label = {'2000-2005': '2000--2005', '2006-2012': '2006--2012', '2013-2019': '2013--2019', '2020 onwards': '2020 onwards'}
    body = []
    for sample, name in [('H_2000_2012', 'ECB'), ('G_2013_2025', 'ECB'), (FED_SAMPLE, 'FOMC')]:
        for r in t[t['sample'].eq(sample) & t.period.ne('all')].itertuples():
            period = '2008--2012' if sample == FED_SAMPLE and r.period == '2006-2012' else label[r.period]
            body.append(line(f'{name} {period}', [f'{r.announcements}', number(r.median_sd_ticks), number(r.control_median_sd_ticks), percent(r.share_at_least_three_ticks), number(r.median_initial_ticks, 1),
                                                  percent(r.zero_returns), percent(r.control_zero_returns)]))
    header = [r' & & \multicolumn{2}{c}{Standard deviation, ticks} & Three ticks & Initial & \multicolumn{2}{c}{Zero returns, percent} \\', r'\cmidrule(lr){3-4}\cmidrule(lr){7-8}',
              line('Period', ['Days', 'Announcements', 'Control', 'or more, percent', 'revision, ticks', 'Announcements', 'Control'])]
    return table('lccccccc', header, body, 'Price resolution of the one-minute returns by period.', 'tab:ticks',
                 'Returns of minutes 2 to 5 after the release. The standard deviation is the median across days of the root mean square of the returns in units of the tick, and the initial revision is the median absolute return '
                 'of the first five minutes.', True)


def composition_table():
    e = pd.read_csv(ECB_MINUTE/'minute_jump_descriptives.csv').set_index(['sample', 'is_event']); f = pd.read_csv(FED_MINUTE/'fed_minute_window_descriptives.csv').set_index('is_event')
    rows = [('ECB 2000--2012', e.loc[('H_2000_2012', True)], e.loc[('H_2000_2012', False)]), ('ECB 2013--2025', e.loc[('G_2013_2025', True)], e.loc[('G_2013_2025', False)]), ('FOMC', f.loc[True], f.loc[False])]
    body = []
    for name, a, b in rows:
        for days, r in [('announcements', a), ('controls', b)]:
            share = percent(1-r['median_VOL_first_five_share']) if 'median_VOL_first_five_share' in r.index else ''
            body.append(line(f'{name}, {days}', [f"{int(r['n']):,}", number(r['median_jump_share']), percent(r['median_BV_excl1_over_BV']), percent(r['median_BV_excl5_over_BV']), share, f"{round(r['median_VOL']):,}"]))
    header = [line('Sample and days', ['Days', 'Jump share', 'Variation after', 'Variation after', 'Volume after', 'Median']), line('', ['', '', 'minute 1, percent', 'minute 5, percent', 'minute 5, percent', 'volume'])]
    return table('lcccccc', header, body, 'Composition of the first twenty-five minutes after the release, medians across days.', 'tab:composition',
                 'One-minute bars. The jump share is the difference between realized variance and bipower variation over realized variance. Variation after a given minute is the bipower variation of the returns that follow it, '
                 'as a percentage of the bipower variation of the whole window. The share of volume by minute was not computed for the ECB samples. The runs behind this table are those of 28 September 2026 for the ECB, whose '
                 'calendar includes the releases of 2026 and the dates that are not admitted in Table~\\ref{tab:samples}, and of 9 November 2026 for the FOMC.', True)


def frozen_table():
    t = pd.read_csv(FROZEN/'primary_tests.csv').set_index('hypothesis')
    names = dict(H1_MP_cone_mean='H1, mean over the policy cone', H2_MP_minus_CBI='H2, policy cone minus information cone')
    body = [line(name, [number(t.loc[key, 'estimate'], 3), probability(t.loc[key, 'p_wild']), probability(t.loc[key, 'p_holm'])]) for key, name in names.items()]
    return table('lccc', [line('Frozen hypothesis', ['Estimate', 'Wild $p$', 'Holm $p$'])], body, 'Frozen tests on the ECB sample of 2000--2012, after the declared second opening.', 'tab:frozen',
                 f"The outcome is the abnormal log bipower variation of the Bund future over the 25 minutes after the release, from five-minute bars, and the sample holds {int(t.n_rows.iloc[0])} releases. The equity surprise is "
                 f"the change of the EURO STOXX~50 recorded in the database of \\citet{{altavilla2019}}. Restricted wild bootstrap with {int(t.draws.iloc[0]):,} draws.")


def style(plt):
    plt.rcParams.update({'font.size': 9, 'axes.labelsize': 9, 'axes.titlesize': 9, 'legend.fontsize': 8, 'xtick.labelsize': 7, 'ytick.labelsize': 7, 'axes.spines.top': False,
                         'axes.spines.right': False, 'pdf.fonttype': 42, 'ps.fonttype': 42, 'savefig.dpi': 400, 'legend.frameon': False, 'axes.titlelocation': 'left'})


def profile_figure(plt, run):
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
    q = read(run, 'minute_profile')
    left = [(FED_SAMPLE, 'announcement', 'FOMC statement', '#0B3C6F', 'o'), ('G_2013_2025', 'announcement', 'ECB 2013–2025', '#C8102E', 's'), ('H_2000_2012', 'announcement', 'ECB 2000–2012', '#7A7A7A', '^')]
    right = [(FED_SAMPLE, 'announcement', 'FOMC statement', '#0B3C6F', 'o'), (FED_SAMPLE, 'minutes', 'FOMC minutes', '#B8860B', 'D'), (FED_SAMPLE, 'beige_book', 'Beige Book', '#2E8B7A', 'v')]
    fig, axes = plt.subplots(2, 2, figsize=(6.9, 4.2), sharex=True, sharey='row', layout='constrained')
    for row, (measure, label) in enumerate([('variation', 'Variance ratio'), ('volume', 'Volume ratio')]):
        for column, series in enumerate([left, right]):
            ax = axes[row, column]
            ax.axvspan(0, 5.5, color='#EFEFEF', lw=0, zorder=0)
            ax.axhline(1, color='#6B6B6B', lw=.8, zorder=1)
            for sample, group, name, color, marker in series:
                g = q[q['sample'].eq(sample) & q.group.eq(group) & q.measure.eq(measure)].sort_values('minute')
                ax.fill_between(g.minute, g.ratio*np.exp(-1.96*g.log_se), g.ratio*np.exp(1.96*g.log_se), color=color, alpha=.15, lw=0, zorder=2)
                ax.plot(g.minute, g.ratio, color=color, marker=marker, ms=2.8, lw=1.1, label=name, zorder=3)
            ax.set_yscale('log')
            ticks = [.5, 1, 3, 10, 30, 100, 300, 1000] if measure == 'variation' else [1, 2, 4, 8, 16]
            ax.yaxis.set_major_locator(FixedLocator(ticks)); ax.yaxis.set_minor_locator(NullLocator())
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
            ax.set_ylim((.45, 1300) if measure == 'variation' else (.6, 15))
            ax.set_xlim(0, 26); ax.set_xticks([1, 5, 10, 15, 20, 25])
            if column == 0:
                ax.set_ylabel(label)
            if row == 1:
                ax.set_xlabel('Minute after the release')
            if row == 0:
                ax.legend(loc='upper right', handlelength=1.6, borderaxespad=.2)
            ax.text(-.02 if column else -.16, 1.03, 'abcd'[2*row+column], transform=ax.transAxes, fontsize=10, fontweight='bold')
    return fig


def fitted_response(f):
    e = f[f.is_event]
    b = np.linalg.lstsq(np.column_stack([np.ones(len(e)), e.x.abs(), e.s]), e.y, rcond=None)[0]
    base = f.y[~f.is_event].mean()
    return e.x.abs().to_numpy(), (e.y-base).to_numpy(), lambda x: b[0]+b[1]*x+b[2]*e.s.mean()-base


def response_figure(plt, panel, subsets):
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
    classes = read(subsets, 'response_classes')
    settings = [('G_2013_2025', 'ECB, 2013–2025', '#C8102E', [0, 1, 2, 4, 8, 12, 16], (-.04, 16.5)), (FED_SAMPLE, 'FOMC, 2008–2026', '#0B3C6F', [0, 1, 4, 10, 20, 40, 60], (-.16, 66))]
    root = (lambda v: np.sign(v)*np.sqrt(np.abs(v)), lambda v: np.sign(v)*np.square(v))
    fig, axes = plt.subplots(1, 2, figsize=(6.25, 3.2), sharey=True, layout='constrained')
    for ax, letter, (sample, title, color, ticks, limits) in zip(axes, 'ab', settings):
        x, y, fitted = fitted_response(response_frame(select(panel[panel['sample'].eq(sample)], None, None)))
        g, h = [classes[classes['sample'].eq(sample) & classes.group.eq(group)] for group in ('announcement', 'control')]
        ax.set_xscale('function', functions=root); ax.set_yscale('log')
        ax.axhline(1, color='#6B6B6B', lw=.7, zorder=1)
        ax.scatter(x, np.exp(y), s=9, color=color, alpha=.28, lw=0, zorder=2)
        grid = np.linspace(0, x.max(), 400); ax.plot(grid, np.exp(fitted(grid)), color=color, lw=1.1, zorder=3)
        for t, options in [(h, dict(fmt='s', ms=3.8, mfc='white', color='#222222', mew=.9, elinewidth=.9, zorder=4)), (g, dict(fmt='o', ms=4.6, color=color, mec='white', mew=.5, elinewidth=1., zorder=5))]:
            ax.errorbar(t.mean_absolute_revision, t.geometric_ratio, yerr=[t.geometric_ratio-t.low, t.high-t.geometric_ratio], capsize=0, **options)
        ax.set_xlim(*limits); ax.set_ylim(.2, 230)
        for axis, places in [(ax.xaxis, ticks), (ax.yaxis, [.3, 1, 3, 10, 30, 100])]:
            axis.set_major_locator(FixedLocator(places)); axis.set_minor_locator(NullLocator()); axis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
        ax.set_title(title); ax.set_xlabel('Initial revision, standard deviations')
        ax.text(-.17 if letter == 'a' else -.07, 1.02, letter, transform=ax.transAxes, fontsize=10, fontweight='bold')
    axes[0].set_ylabel('Variance, ratio to control days')
    dark = '#4D4D4D'
    handles = [Line2D([], [], marker='o', ls='', ms=3.2, color='#B5B5B5'), Line2D([], [], marker='o', ls='', ms=4.6, color=dark, mec='white', mew=.5), Line2D([], [], color=dark, lw=1.1),
               Line2D([], [], marker='s', ls='', ms=3.8, mfc='white', color='#222222', mew=.9)]
    fig.legend(handles, ['Announcements', 'Announcements, mean by fifth', 'Line fitted on announcements', 'Control days, mean by class'], loc='outside lower center', ncols=2, handlelength=1.8, columnspacing=2.)
    return fig


def figures(out, run, subsets, panel):
    try:
        import matplotlib
    except ImportError:
        print('figures skipped: install matplotlib to draw them')
        return
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    style(plt)
    drawn = {'fig_profile': profile_figure(plt, run)}
    if panel is None:
        print('fig_response skipped: pass --panel with the event panel written by Run_later_activity.sh to draw it')
    else:
        drawn['fig_response'] = response_figure(plt, read_panel(panel), subsets)
    for name, fig in drawn.items():
        fig.savefig(out/f'{name}.pdf')
        plt.close(fig)


def main():
    p = argparse.ArgumentParser(prog='python scripts/Make_paper_tables.py')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--panel', type=Path)
    p.add_argument('--run', type=Path, default=RUN)
    p.add_argument('--subsets', type=Path, default=SUBSETS)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    tables = dict(samples=samples_table(a.run), slopes=slopes_table(a.run), level=level_table(a.run), response=response_table(a.run), direction=direction_table(a.run), family=family_table(), frozen=frozen_table(),
                  ticks=ticks_table(a.run), slope_sensitivity=slope_sensitivity_table(a.run), periods=periods_table(a.subsets), sensitivity=sensitivity_table(a.run), composition=composition_table(), excess=excess_table(a.run))
    for name, text in tables.items():
        (a.output/f'{name}.tex').write_text(text)
    figures(a.output, a.run, a.subsets, a.panel)
    print(f'{len(tables)} tables written to {a.output}')


if __name__ == '__main__':
    main()
