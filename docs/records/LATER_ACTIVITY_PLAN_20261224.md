# Analysis plan: activity after monetary policy announcements

*Record written on 11 November 2026 in Italian, confirmed on 24 December 2026 and translated into English. The original text is `docs/records/Piano_analisi_attivita_successiva_20261224.md`, whose hash is recorded in the manifest of the run. The hash quoted in section 15 also refers to the Italian text. The plan was written for the development repository.*

Status: draft of 11 November 2026, confirmed on 24 December 2026 before the estimates. It concerns the repository `Monetary_surprises_clone` alone. Every analysis described here comes after the opening of the three samples and is reported as exploratory. The pre-registered protocol of the FOMC replication does not extend to any of the tests that follow.

## 1. Purpose

The plan replaces the reading of the results as an amplitude law. The question becomes how much of the activity of the ten-year contract, in the twenty minutes that follow the initial revision of prices, is related to the announcement, how much depends on the size of that revision, and how much involves a further net movement of prices.

The comparison of 9 November with control days and the simulations of 10 and 11 November showed two channels that produce the observed relation in the absence of announcements as well. The first is arithmetic and disappears when surprise and outcome are measured over disjoint windows. The second goes through the persistence of volatility and makes the comparison between announcement and control days at equal initial movement misleading. The plan therefore fixes the windows, the measures and the criteria before the data are rebuilt.

## 2. Samples and control days

The samples are the ECB press releases of 2000–2012, the ECB press releases of 2013–2025 and the FOMC statements of 2008–2026, with the certified calendars already in use and, for the Federal Reserve, the calendar corrected on 5 October.

Control days are the days without an announcement at the same clock time. The days on which the FOMC minutes and the Beige Book are published are excluded from the ordinary reference of the Federal Reserve and remain as two separate comparison groups. The exclusion runs through the estimation of the continuation, of the scales and of the states. The dates are certified in `Raw/Certification/fomc_minutes_beige_calendar.csv`.

Since 21 July 2022 the ECB press release has come out at 14:15, and the U.S. publications of 8:30 New York time fall at the fifteenth minute of the window. Every ECB result is therefore reported with and without those meetings.

## 3. Intervals and measures

Time is measured in minutes from the instant of the release.

| Interval | Minutes | Use |
|---|---|---|
| Jump | (0, 1] | Revision of the ten-year contract in the three-interval diagnostic |
| Initial | (0, 5] | Initial revision of the ten-year, of the two-year and of the equity contract |
| Initial volatility | (1, 5] | Local measure of the variance of the ten-year contract |
| Later | (5, 25] | Later activity, in four blocks of five minutes |

The revisions of the two-year and of the equity contract are the return of the first five-minute bar. Those of the ten-year contract are built from one-minute returns. Later activity is the sum of the squared one-minute returns of the ten-year contract in each block, with no products across the boundary of the fifth minute, and the volume of the same block. The later net return and the sum of the absolute values of the twenty returns are added to them.

The continuation is the prediction of ordinary activity from the state before the release, estimated on control days alone with cross-validation by year, as in the existing modules. The normalized activity of a block is the ratio between the observed measure and its continuation.

## 4. Checks of the price resolution already carried out

The checks use aggregates by period and do not relate any measure to the surprises. Those on the Bund are of 11 November. The one on the Treasury note is of 24 December, before the estimates.

Announcement days, minutes two to five:

| Sample and period | Announcements | Median one-minute standard deviation, in ticks | Share with at least three ticks |
|---|---|---|---|
| ECB 2000–2005 | 95 | 1.50 | 17% |
| ECB 2006–2012 | 83 | 1.66 | 22% |
| ECB 2013–2019 | 64 | 2.12 | 33% |
| ECB 2020–2025 | 48 | 5.96 | 81% |
| FOMC 2008–2012 | 33 | 5.26 | 85% |
| FOMC 2013–2019 | 54 | 3.98 | 69% |
| FOMC 2020–2026 | 49 | 2.78 | 47% |
| FOMC, whole sample | 136 | 3.94 | 65% |

The simulation `sim_08` shows that with a standard deviation of about one tick the local measure overestimates variance by between 9 and 90 percent, while at three ticks the distortion stays below 8 percent.

## 5. Rule for discrete prices

1. Zero outcomes stay in the sample. Analyses in levels use means of ratios or estimators defined at zero. No constant is added to the logarithm.
2. Every reference distribution is built on control days with the same sampling and the same tick as the announcements.
3. Corrections that presuppose continuous returns, namely the chi-square law of the local measure and the identities on the moments, apply to a sample only if at least 80 percent of its announcements have a one-minute standard deviation of at least three ticks in the interval of initial volatility, and if the announcements are at least one hundred.
4. Where the condition of point 3 does not hold, the corresponding analysis is not carried out and the sample is reported as not analysable for that question.

The condition holds in none of the three samples.

## 6. Estimands

**Level and time profile.** For each block, the ratio between the mean of normalized activity on announcement days and the same mean on control days. A joint test over the four blocks examines the absence of excess, and a second test the equality of the first and the last block. The regression of the excess in original units on the continuation separates an additive from a multiplicative increase. The same analysis is repeated on volume and, for the Federal Reserve, on the minutes and on the Beige Book. This estimand does not condition on the initial revision.

**Directional content.** The coefficient of the regression of the later net return on the signed initial revision of the ten-year contract, on announcement and on control days, and their difference. The ratio between the absolute value of the later net return and the sum of the absolute values of the twenty returns, compared between announcement and control days within classes of later variance expressed in ticks.

**Dependence on the initial revision.** The slope, estimated on announcement days alone, of the logarithm of later normalized activity on the absolute value of the initial revision, in units of the expected ordinary standard deviation. It is reported together with three elements: the value that the same procedure produces in the absence of a response, simulated from the reference estimated on control days with discretized prices; the estimates of the exact likelihood under the two formulations of the noise, the one in which the ordinary movement keeps the law of control days and the one in which its scale follows the realized later variance; the outcome of the resolution check of section 8. The difference between the slopes of announcement and control days is reported as a description and not as an estimate of the response.

**Price revision and jump of volatility.** Where the rule of section 5 allows it, the projection with corrected moments of later activity on the energy of the jump of the first minute and on the logarithm of initial variance. It is not carried out, because no sample satisfies the rule.

## 7. Declared assumptions

1. The law of the ordinary movement and of ordinary later activity, conditional on the state before the release, is the same on announcement and on control days. The two formulations of the noise are two versions of it, and both are reported.
2. The standardized innovation of the ordinary movement is independent of the announcement component.
3. The announcement component does not depend on the background volatility that the state before the release does not predict. The simulations show that a violation of this assumption produces an apparent response in every replication.
4. The jump is exhausted within the assigned interval. The sensitivity analysis moves the boundary of the initial interval from five to ten minutes.

## 8. Resolution check before estimation

Before the dependence on the initial revision is estimated in a sample, the declared procedure is simulated with the reference of control days and the marginal distribution of the initial revision on announcement days alone. The estimate is carried out if the test rejects in no more than 10 percent of the samples simulated without a response, at the nominal level of 5 percent, and in at least 50 percent of the samples simulated with the reference response. Otherwise the sample is reported as not identified, together with the smallest detectable response.

The reference response is the one that increases later variance by 50 percent between the first and the third quartile of the initial revision. The two thresholds must hold under both formulations of the noise.

## 9. Inference

Inference uses the wild bootstrap with signs drawn by day and 4,999 draws. For linear regressions the bootstrap is restricted. For ratios of means it is applied to the scores and includes the estimation of the continuation. Effect sizes and intervals are reported. Where the aim is to conclude that a difference is small, a declared equivalence margin is used, with a 90 percent interval.

## 10. What is abandoned

The coordinates measured over the twenty-five minutes of the outcome as evidence of a dependence on amplitude. The instrumented elasticity as a structural estimate. The first version of the module with a latent jump. The expression amplitude law as the title of the result.

## 11. Sequence

1. Resolution check on the ten-year Treasury note and certification of the dates of the minutes and of the Beige Book. Done.
2. A single module for the construction of the data, `confirmation_analysis/later_activity.py`. Done and tested on simulated data.
3. Level, time profile and directional content.
4. Resolution check and, where it is passed, dependence on the initial revision.

## 12. Choices confirmed on 24 December 2026

| Choice | Value |
|---|---|
| Resolution threshold | Three ticks, 80 percent of the announcements, at least one hundred announcements |
| Reference response | Increase of 50 percent between the first and the third quartile |
| Thresholds of the resolution check | False positives within 10 percent, power of at least 50 percent |
| Margin for the continuation coefficient | 0.20, that is one fifth of the initial revision |
| Margin for the response | The reference response, that is 50 percent between the first and the third quartile |
| ECB press releases since July 2022 | Included, with every result also reported without them |
| Confirmation sample | None in this version. The Bank of England is excluded |

The two margins were not fixed in the draft of November. Their values are proposed and written here before the estimates.

## 13. Operational details, written before the estimates

1. **Completeness.** A window is complete if no interval without trades exceeds three minutes. A minute without trades counts as a zero return and zero volume. The rule is the same in the three samples and replaces the stricter one used on the Federal Reserve on 27 November, which removed the quietest days from the control group. Levels and slopes are also repeated on the windows without missing minutes alone.
2. **Continuation for the level.** It is a positive mean with a logarithmic link, estimated with the QLIKE loss on control days of the same clock time, leaving out one year at a time. It is defined when the outcome is zero. The regressors are those of the existing modules.
3. **Continuation for the slopes.** It is the one in logarithms of the existing modules. Zero outcomes are excluded and counted.
4. **Slopes on the surprises of the two-year and of the equity contract.** The test of 27 November on the Federal Reserve is extended to the ECB as a description, with the same reading rule. The core holds if, for variance or for volume, the slope on announcement days is positive with p below 0.05 and the difference from control days, on the same coordinate, is positive with p below 0.05. The reading is ordinary persistence if all the differences have p of at least 0.10. Any other outcome is intermediate. For the ECB in 2000–2012 the two-year contract is the only coordinate available.
5. **Bounce between bid and ask.** The initial revision and the later return share the price of the fifth minute. The directional content is repeated with one minute of distance.
6. **Minutes and Beige Book.** The two groups use the publications of 14:00 since 13 March 2013, when control days share the same hour. The minutes of 10 April 2013 came out at 9:00 and stay out of the two groups and of the control days.
7. **Simulation of the resolution check.** The announcement component is a mixture of zero and a Laplace law, fitted to the quantiles of the initial revision on announcement days. The simulated response depends on the announcement component. Prices are rounded to the tick.

## 14. What had already been seen

At the date of the confirmation the following were known: the slopes over the common window in the three samples and their comparison with control days, of 9 November; level and slopes over disjoint windows on the Federal Reserve, of 27 November and of a repetition of 24 December with approximate dates of the minutes; the checks on the ticks of section 4. No result over disjoint windows had been computed on the ECB.

## 15. Log of deviations

The text of sections 1–14 is the one fixed on 24 December 2026 at 12:07, before the estimates. Its SHA-256 hash, with section 15 empty, is `3f67c8ee36a22b82fd61746baa06197a533293df857c6432d35376a04337d324`. The entries below are of the same day, after the first run.

1. **Exact likelihood.** It is foreseen by section 6 and was written after the first run, in `confirmation_analysis/announcement_component.py`. It is computed only in the samples that pass the check of section 8.
2. **Smallest detectable response.** The grid of the simulation is extended below the reference response, in order to report the smallest detectable response required by section 8. The thresholds do not change.
3. **Sensitivity analyses added after the results had been seen.** They concern the dependence on the initial revision: revision in raw units with a free scale, year effects, exclusion of the meetings with the largest revisions, zero and positive policy rates for the Federal Reserve. Only the boundary at ten minutes was foreseen. They serve to try to bring the result down, not to choose its best version.
4. **ECB sample of 2000–2012.** It does not pass the check of section 8, so the dependence on the initial revision is not identified there and does not enter the results. The slope was nevertheless computed once during the robustness checks, before the exclusion was applied, and it has the same sign as in the other samples.
5. **Level without the state before the release.** Added after the results had been seen. In the hour before the FOMC statement variation is about a quarter lower than on control days, and this can inflate the ratio. The continuation is therefore also estimated without the variables of that hour.
