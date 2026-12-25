import argparse
import json
import platform
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from .later_activity import CHOICES, FED_SAMPLE, FED_SINGLE_CLOCK, RELEASE_CLOCK_CHANGE, level_table, response_frame, select
from .protocol import REPO, digest, dump, timestamp, new_output, code_hashes

CONFERENCE_MONTHS = (3, 6, 9, 12)
EVERY_MEETING_FROM = '2019-01-01'
SUBSETS = [('ecb_2000_2007', 'H_2000_2012', None, '2008-01-01', None),
           ('ecb_2008_2012', 'H_2000_2012', '2008-01-01', None, None),
           ('ecb_2013_2019', 'G_2013_2025', None, '2020-01-01', None),
           ('ecb_2020_2022', 'G_2013_2025', '2020-01-01', RELEASE_CLOCK_CHANGE, None),
           ('ecb_since_20220721', 'G_2013_2025', RELEASE_CLOCK_CHANGE, None, None),
           ('fomc_2008_2012', FED_SAMPLE, None, '2013-01-01', None),
           ('fomc_2013_2019', FED_SAMPLE, '2013-01-01', '2020-01-01', None),
           ('fomc_2020_2026', FED_SAMPLE, '2020-01-01', None, None),
           ('fomc_2013_2018_with_conference', FED_SAMPLE, FED_SINGLE_CLOCK, EVERY_MEETING_FROM, True),
           ('fomc_2013_2018_without_conference', FED_SAMPLE, FED_SINGLE_CLOCK, EVERY_MEETING_FROM, False)]
RESPONSE_SAMPLES = ('G_2013_2025', FED_SAMPLE)
CONTROL_CLASSES = (0., .5, 1., 1.5, 2., 3., np.inf)


def read_panel(path):
    t = pd.read_csv(path, low_memory=False)
    t['day'] = pd.to_datetime(t.day).dt.date
    return t


def subset(panel, sample, first, last, conference):
    t = select(panel[panel['sample'].eq(sample)], first, last)
    if conference is None:
        return t
    held = np.array([d.month in CONFERENCE_MONTHS for d in t.day])
    other = t.group.eq('announcement').to_numpy(bool) & (held != conference)
    return t.assign(group=np.where(other, 'other_announcement', t.group))


def subset_levels(panel, draws, seed):
    rows, tests = [], []
    for k, (name, sample, first, last, conference) in enumerate(SUBSETS):
        t = subset(panel, sample, first, last, conference)
        days = t.day[t.group.eq('announcement')]
        for j, prefix in enumerate(('variation', 'volume')):
            level, test = level_table(t, 'announcement', prefix, draws, np.random.default_rng([seed, 11, k, j]))
            rows += [dict(subset=name, sample=sample, first=str(days.min()), last=str(days.max()), **r) for r in level]
            tests.append(dict(subset=name, sample=sample, measure=prefix, **test))
    return pd.DataFrame(rows), pd.DataFrame(tests)


def response_classes(panel, samples=RESPONSE_SAMPLES):
    rows = []
    for sample in samples:
        f = response_frame(select(panel[panel['sample'].eq(sample)], None, None))
        f = f.assign(size=f.x.abs(), y=f.y-f.y[~f.is_event].mean())
        for group, part in [('announcement', f[f.is_event]), ('control', f[~f.is_event])]:
            classes = pd.qcut(part['size'], 5, labels=False) if group == 'announcement' else pd.cut(part['size'], CONTROL_CLASSES, right=False, labels=False)
            for k, t in part.groupby(classes):
                mean, half = t.y.mean(), 1.96*t.y.std()/np.sqrt(len(t))
                rows.append(dict(sample=sample, group=group, size_class=int(k)+1, n=len(t), mean_absolute_revision=float(t['size'].mean()),
                                 geometric_ratio=float(np.exp(mean)), low=float(np.exp(mean-half)), high=float(np.exp(mean+half))))
    return pd.DataFrame(rows)


def later_activity_subsets(panel, main_run, out, draws=None):
    out = new_output(out)
    dump(out/'run_manifest.json', dict(status='running', mode='later_activity_subsets_exploratory'))
    draws = CHOICES['draws'] if draws is None else draws
    events = read_panel(panel)
    levels, tests = subset_levels(events, draws, CHOICES['seed'])
    levels.to_csv(out/'later_activity_subsets_level.csv', index=False)
    tests.to_csv(out/'later_activity_subsets_tests.csv', index=False)
    response_classes(events).to_csv(out/'later_activity_response_classes.csv', index=False)
    sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True, capture_output=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=REPO, text=True, capture_output=True).stdout)
    result = dict(status='complete_later_activity_subsets' if draws == CHOICES['draws'] else 'complete_smoke_not_for_inference', mode='later_activity_subsets_exploratory',
                  created_utc=timestamp(), draws=draws, seed=CHOICES['seed'], subsets=[s[0] for s in SUBSETS], panel_sha256=digest(panel),
                  main_run_manifest_sha256=digest(Path(main_run)/'run_manifest.json'), git_sha=sha, git_dirty=dirty, code_hashes=code_hashes(),
                  python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__)
    dump(out/'run_manifest.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'code_hashes'}, indent=2, default=str), flush=True)
    return result


def main():
    p = argparse.ArgumentParser(prog='python -m confirmation_analysis.later_activity_subsets')
    p.add_argument('--panel', type=Path, required=True); p.add_argument('--main-run', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True); p.add_argument('--draws', type=int)
    a = p.parse_args()
    later_activity_subsets(a.panel, a.main_run, a.output, a.draws)


if __name__ == '__main__':
    main()
