# Provenance

## Status of the results

Every result of the paper belongs to one of three categories, recorded in the manifest of the run that produced it.

| Category | Meaning | Results |
|---|---|---|
| Frozen | Hypotheses, sample, specification and decisions fixed before any outcome of the sample was computed, with a single estimation | Cone tests on ECB 2000–2012 |
| Pre-registered | Hypotheses written in a protocol signed and committed before any outcome of the sample was computed | F1, F2 and F3 on FOMC 2008–2026 |
| Post-opening | Analyses designed after the outcomes of the sample had been seen | Every result on the activity after the initial revision, the comparison with control days, and the ECB results of the version of October 2026 on the amplitude law, its shape, its robustness and the measurement-error check |

The ECB sample of 2013–2025 generated the original design and was never a confirmation sample. The ECB sample of 2000–2012 was frozen on 14 September 2026 and opened after its single estimation, with a declared second estimation on 15 September 2026 after a correction of scale. The amplitude law was found on both ECB samples after opening and was then tested on the FOMC sample, which had not been used for any earlier analysis.

The comparison with control days of 9 November 2026 showed that the coefficients confirmed on the FOMC sample are present on ordinary days as well, and it led to the current version of the paper.

## The FOMC protocol

The protocol `Raw/Certification/fed_protocol_v1.json` was signed on 29 September 2026, after the release times had been checked against the reaction of the two coordinates and the bar counts of every window had been tallied, and before any post-window price of the ten-year contract had been read. It was amended once, after its first signature and before it was committed or any run took place. The amendment rewrote F3, which in its first version stated only that the elasticity is below one and would therefore have been satisfied by a null effect, as an intersection–union test of a positive elasticity below one, added the completeness rule and set the review date in ISO format. The replication was run once under the committed protocol on the calendar certified on 29 September 2026, and once more under the same protocol and code after the correction of the calendar on 5 October 2026, described in `records/FOMC_CALENDAR_CORRECTION_20261005.md`. The hash of the protocol, `296e6acb9bedc40e4f3f9254a66d39d44f3559e853f31f0a7d173ef4759a25a9`, is recorded in both manifests.

## The plan on later activity

The analysis of the activity after the initial revision follows a plan drafted on 11 November 2026 and fixed on 24 December 2026 at 12:07 Central European Time, before its estimates. The plan sets the intervals, the measures, the assumptions, the check that decides whether the relation with the initial revision is estimated in a sample, and the thresholds. It also states what had already been seen at that date, namely the slopes over the common window in the three samples and a first estimate over separate intervals on the FOMC sample, and it closes with a log of the deviations, among them the specifications added after the main results. All three samples had been opened, and the plan does not turn these analyses into confirmatory ones.

The plan is kept in both languages. The hash of the Italian original, `records/Piano_analisi_attivita_successiva_20261224.md`, is recorded in the manifest of the run, and `records/LATER_ACTIVITY_PLAN_20261224.md` is its translation.

## Runs and archived outputs

The runs up to 30 September 2026 were executed in a separate development repository, and the later ones from this repository. The analysis of later activity was first run on 24 December 2026 in the development repository. Its archived outputs come from the repetition of 25 December 2026 from this repository, at commit `23d8a41`, which reproduces every table of the paper. The aggregate outputs and the manifests of all the runs are archived in `reference_outputs/paper` and `reference_outputs/cross_epoch_20260916`, with event-level panels excluded. Each manifest records the commit, the hashes of the executed code, the versions of the numerical libraries and the hashes of the certified inputs that the run uses, namely the calendars, the frozen builds, the signed protocol and the plan. The five-minute files of the ECB samples are identified by the hashes stored in the frozen builds, while the one-minute files and the files of the FOMC sample are recorded by their number.

| Run | Date | Archive | Status |
|---|---|---|---|
| Confirmation freeze and second estimation | 14–15 September 2026 | `ecb_confirmation_20260915` | Frozen |
| Cross-period comparison | 16 September 2026 | `cross_epoch_20260916` | Post-opening |
| One-minute outcomes | 28 September 2026 | `ecb_minute_20260928` | Post-opening |
| Radial exponent and sector information | 28 September 2026 | `ecb_design_information_20260928` | Post-opening |
| FOMC replication | 29 September 2026 | `fomc_replication_20260929` | Pre-registered, calendar before correction |
| FOMC post-replication decomposition | 30 September 2026 | `fomc_post_replication_20260930` | Descriptive, calendar before correction |
| Measurement-error check | 30 September 2026 | `measurement_check_20260930` | Post-opening, calendar before correction |
| FOMC replication | 5 October 2026 | `fomc_replication_20261005` | Pre-registered, corrected calendar |
| FOMC post-replication decomposition | 5 October 2026 | `fomc_post_replication_20261005` | Descriptive, corrected calendar |
| Measurement-error check | 5 October 2026 | `measurement_check_20261005` | Post-opening, corrected calendar |
| FOMC one-minute outcomes | 9 November 2026 | `fed_minute_20261109` | Descriptive, after the pre-registered replication, corrected calendar |
| Placebo against control days | 9 November 2026 | `placebo_20261109` | Post-opening, all three samples, corrected calendar |
| Activity after the initial revision | 24 December 2026 | `later_activity_20261224` | Post-opening, all three samples, under the plan fixed before estimation |
| Later activity by period and by press conference, means of the second figure | 24 December 2026 | `later_activity_subsets_20261224` | Post-opening, added after the main results |

For the pre-registered family the paper reports the run of 5 October 2026. The FOMC runs of 29 and 30 September 2026 remain archived as the record of the calendar in force when the protocol was signed. The current version uses the frozen tests, the one-minute outcomes, the FOMC replication, the placebo and the two runs on later activity, and the other archives belong to the version of October 2026.

The code of the runs up to 30 September 2026 is the code of the development repository at that date, with comments removed from newly added files and the runners moved into `scripts/`. Because the integrity guards described below compare byte-level hashes, the manifest hashes of those runs refer to the development files and not to the published ones. Reproduction is verified on the results instead: rerunning the FOMC replication from this repository on the same inputs reproduces the archived family of tests exactly, and `scripts/Make_paper_tables.py` reproduces every number in the tables of the paper from the archived outputs.

## Integrity guards

Three mechanisms protect the results. Confirmatory stages refuse to estimate on a build whose code hashes differ from those recorded at the freeze, so that a frozen result cannot be recomputed with different code. The FOMC replication refuses to run without a signed protocol and records its hash. Post-opening analyses label their outputs as such and never overwrite confirmatory outputs. The first guard implies that the estimation on the frozen 2000–2012 build and the preparation of the cross-period inputs, both of which check the hashes of the code against frozen builds, cannot be re-executed on those builds with the published code. Their archived outputs remain the record, and every other stage runs from this repository.

## Research history

The main branch contains what the versions of October and December 2026 use, and the tags `v2-preprint` and `v3-preprint` identify their states. The tag `research-history-2026-10-02` preserves the repository as it stood before the reorganization of 2 October 2026, including the complete MATLAB pipeline of twenty-eight steps, the earlier sign-based, rotation and dynamic designs, the testing facility and their records.
