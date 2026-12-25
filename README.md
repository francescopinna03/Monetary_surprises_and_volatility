# Bond Market Activity after Monetary Policy Announcements

This repository reproduces the empirical results of the working paper of the same title (Francesco Pinna, December 2026). The paper studies the activity of the ten-year government bond futures in the twenty minutes that follow the initial revision of prices, after the press releases of the ECB and the statements of the FOMC, and sets every estimate beside the value of days without announcements at the same clock time.

## Results

| Result | Sample | Status |
|---|---|---|
| The variance of minutes 5 to 25 is 1.96, 2.98 and 9.47 times its ordinary level, and no excess is detected after the Beige Book | ECB 2000–2012, ECB 2013–2025, FOMC 2008–2026 | Exploratory, under a plan fixed before estimation |
| Between the quartiles of the initial revision later variance rises by 64 and 40 percent, against a range from −8 to 12 percent simulated without dependence | ECB 2013–2025, FOMC 2008–2026 | Exploratory, under a plan fixed before estimation |
| The same relation on the earlier releases, where the test exceeds the declared rate of false positives | ECB 2000–2012 | Not identified |
| The later price change extends the initial revision by 10 percent, with a 90 percent interval from 4 to 15 percent | FOMC 2008–2026 | Exploratory, under a plan fixed before estimation |
| When surprise and outcome are measured over separate intervals, the slopes of variance fall by between 40 and 82 percent | All samples | Exploratory, under a plan fixed before estimation |
| F1, positive coefficient on the magnitude of the two-year surprise over a common window | FOMC 2008–2026 | Pre-registered, confirmed, Holm-adjusted p = 0.001, present on control days as well |
| F2, positive coefficient on the magnitude of the equity surprise over a common window | FOMC 2008–2026 | Pre-registered, confirmed, Holm-adjusted p = 0.010, present on control days as well |
| F3, elasticity strictly between zero and one | FOMC 2008–2026 | Pre-registered, not confirmed, p = 0.073 |
| H1 and H2, hypotheses on the signs of the two surprises | ECB 2000–2012 | Frozen before the sample was opened, not confirmed |

## Versions

| Tag | State |
|---|---|
| `v3-preprint` | Code and archived outputs of the version of December 2026 |
| `v2-preprint` | Code and archived outputs of the version of October 2026, *The Amplitude of Monetary Surprises and the Intraday Volatility of Government Bond Futures* |
| `research-history-2026-10-02` | Complete research history, including the earlier designs that neither version uses |

The analyses of the version of October 2026, on the shape of the response over a common window, its elasticity and the contrast between policy and information surprises, remain on the main branch with their archived outputs. Their tables are rebuilt from the tag `v2-preprint`.

## Repository layout

| Location | Content |
|---|---|
| `confirmation_analysis/`, `final_analysis/` | Python code for the ECB samples, the FOMC calendar, the FOMC replication and the activity after the initial revision |
| `matlab/` | MATLAB data stage: audit, cleaning, contract selection and certification of time alignment and bar labels |
| `scripts/` | One runner per stage, and `Make_paper_tables.py`, which rebuilds the tables and figures of the paper |
| `Raw/Certification/` | Certified inputs: verified ECB and FOMC calendars, calendar of the FOMC minutes and of the Beige Book, bar-label evidence, reviewed decisions, frozen specifications and the signed FOMC protocol |
| `reference_outputs/` | Archived outputs and manifests of every run behind the paper |
| `tests/` | Test suite, 173 tests |
| `docs/` | Provenance, chronology and the dated records of the project, including the plan of the analysis |

## Reproduction

The tables of the paper and its first figure can be rebuilt from the archived outputs, without market data. The figures additionally require matplotlib.

```bash
python3 -m pip install -r requirements-final-analysis.txt matplotlib
python3 scripts/Make_paper_tables.py --output tables
```

The second figure also shows the single announcements, and it requires the event panel that `scripts/Run_later_activity.sh` writes, passed with `--panel`. Event-level data are not distributed.

Rerunning the analyses from market data, stage by stage, is described in `REPLICATION.md`. The market data are not distributed with this repository, because their licence does not permit redistribution.

## Provenance

The order in which the analyses were designed and run determines the status of each result, and it is documented in `docs/provenance.md` and `docs/chronology.md`.

## Citation

Pinna, F. (2026). *Bond Market Activity after Monetary Policy Announcements.* Working paper, LUISS Guido Carli.

## Licence

The code is released under the MIT licence. The licence does not extend to the market data, which remain subject to the terms of their providers.
