# Backwards design and analysis decisions

## Stakeholder question and expected evidence

Do Florida's 2010 opioid-control measures and Washington's 2012 rules
coincide with changes in opioid shipments and overdose deaths? The
stakeholder needs separate answers for supply and mortality because a decline
in prescription supply can coexist with little change in fatalities.

The primary figure compares fitted pre-policy and post-policy lines for
treated and comparison counties, for each state and outcome. A supply reduction would appear as a sustained
downward shift in the treated line relative to comparison counties after
similar pre-policy trends. Mortality could fall if fewer people are exposed
or stay flat or rise if people substitute other drugs. Continuing relative
pre-policy movements would give weaker evidence of a policy effect. The
appendix shows treated-only trends and how much of each state the mortality
sample covers.

## What one row represents

One row is one county or county equivalent in one calendar year, with
five-digit Census FIPS, population, shipment MME and overdose counts.
The common coverage is 2006–2015. Alaska is excluded because of changing
county equivalents. ARCOS covers 2006–2019 and the course CDC archive covers
2003–2015. The panel has 31,130 rows across 3,113 county equivalents.

- **Population.** July estimates come from the intercensal series for
  2006–2009 and Vintage 2019 for 2010–2015. The population builder checks
  uniqueness, positive denominators, annual coverage, and the 2010 overlap.
- **Shipments.** Use DEA ARCOS retail pharmacy and practitioner sales,
  excluding buprenorphine in the main measure. Divide morphine milligram
  equivalents (MME) shipped into the county by population. Shipments measure
  distribution to purchasers and serve as a proxy for prescribing. The
  pipeline also retains two broader shipment totals. See
  [PR #4](https://github.com/Yan0309/PDS2026-DSGODs/pull/4) for filter decisions.
- **Deaths.** CDC WONDER categories D1–D4 cover unintentional, suicide,
  homicide and undetermined drug poisonings. The outcome is unintentional
  drug overdose deaths (D1), the largest and best-reported category, per
  100,000 residents. The panel keeps suppressed counts missing.

### Handling suppressed death counts

CDC WONDER withholds any county-year count below 10 and omits zeros, so a
county appears in the death data only in years when it had at least 10
unintentional overdose deaths. Two tempting fixes are both invalid:

- **Averaging whichever counties report each year** (our first draft). As
  deaths rise, more counties cross the threshold and enter the average, and
  they enter *because* their deaths rose. The yearly average then moves for
  reasons unrelated to any policy.
- **Filling the gaps** with 0, 10, the mean, or a 0–9 range. Each invents data
  the CDC chose not to publish, and in small counties a filled value becomes an
  implausibly high rate: nine deaths in the smallest suppressed counties in our
  comparisons would be up to 798 per 100,000, against a typical reported rate
  of 13. Bounds built from the 0–9 range are therefore far wider than any
  plausible policy effect and cannot inform the question.

The death results have two scope conditions (`src/mortality_sample.py`):

1. **Population size.** Only counties with a median population of at least
   100,000 over 2006–2015. The floor sits where missing counts become
   uncommon: across the states in this analysis, about 90% of county-year
   counts are withheld below 100,000 people and about 10% at or above it.
   Below that size there is too little published data to measure a rate, so
   the results do not describe small or rural counties.
2. **Suppressed death counts.** Within those counties, only the ones that
   report a count in every year 2006–2015. For these counties the rate is
   exact every year, and the same counties are compared before and after each
   policy, so nothing enters or leaves the sample. Nothing is imputed.

Because eligibility also uses post-policy years, the sample could exclude
counties whose deaths fell below 10 after a policy. In practice this matters
little. Compared with a sample defined on pre-policy reporting alone, it drops
two Florida counties (1.9% of Florida's residents) and no Washington
counties. Each Florida regression gains those two counties plus a few in its
comparison states: 83 to 88 counties against the matched states and 59 to 63
against the regional states. Re-estimating Florida with the
pre-policy-defined sample gives −4.6 per 100,000 (95% CI −6.5 to −2.6)
against the matched states, close to the main −4.7, and −2.3 (95% CI −4.3
to −0.2) against the regional states.

Coverage in 2010
(`reports/mortality_coverage.csv`):

| State | Counties in sample | Share of population | Share of reported deaths |
| --- | --- | --- | --- |
| Florida | 27 of 67 | 87% | 95% |
| Washington | 12 of 39 | 84% | 95% |
| California / Arizona / Pennsylvania | 28 / 5 / 23 | 94% / 87% / 75% | 95% / 92% / 91% |
| Massachusetts / Connecticut / Wisconsin | 9 / 5 / 7 | 94% / 88% / 44% | 96% / 88% / 84% |
| Alabama / North Carolina / South Carolina | 5 / 16 / 11 | 34% / 53% / 62% | 48% / 59% / 86% |
| California / Colorado / Oregon | 28 / 7 / 6 | 94% / 67% / 66% | 95% / 87% / 88% |

Shipment outcomes are unaffected and use every county.

The panel starts with all Census county-years. ARCOS keys come from matching
state and normalized county names against the Census reference. For identical
bare names, the county takes precedence and the independent city is matched
by its explicit CITY suffix. Shannon County and Bedford city are mapped to
the same current FIPS as in the population builder. Pre-consolidation Bedford
is treated conservatively in the primary reported mortality outcome.
Unresolved ARCOS labels are written to the audit table, and unknown labels
stop the build. The two known unresolved labels represent 324 MME mg across
five rows, all outside the analysis groups. Missing shipment join keys stay
missing. All joins are one-to-one after aggregation.

## Comparison groups: selected by pre-policy trends

A difference-in-differences comparison is only credible if the comparison
counties were moving like the treated counties *before* the policy (parallel
trends). Levels may differ; trends should not. We therefore chose the control
states with an explicit, reproducible rule (`src/select_controls.py`, full
ranking in `reports/control_selection.csv`) instead of by geography alone.

1. **Candidate pool.** All other states and DC, excluding Alaska (county
   changes), the two policy states, Texas, whose own prescribing
   regulation took effect in January 2007 inside our study window, and
   Tennessee, which required pain clinics to register from 2012, inside both
   post-policy windows. A state that changes its own rules during the
   comparison window cannot stand in for the policy state without a policy.
2. **Eligibility.** At least five counties in the fixed mortality sample
   (at least 100,000 people and reporting a count in every year 2006–2015),
   so that the state contributes
   to the mortality comparison and its pre-trend can be checked.
3. **Ranking.** For each candidate we take the yearly county-mean shipments
   per resident over the pre-policy years (2006–2009 for Florida, 2006–2011
   for Washington), subtract the state's own pre-period mean, and compute the
   root-mean-square distance to the treated state's demeaned path. Removing
   the mean allows level differences and scores only differences in slope
   and shape. Shipments drive the ranking because they are observed for
   nearly every county, while the mortality sample covers fewer counties.
4. **Selection.** The three closest eligible states, the minimum the project
   requires. Adding the next-ranked states would increase the sample but
   would add states whose pre-policy trends fit less well.

| Treated state | Selected controls (rank) | Pre-trend gap in shipments, b3 (MME per resident per year) | Pre-trend gap in mortality, b3 (per 100,000 per year) |
| --- | --- | --- | --- |
| Florida (pre-period slope +70 MME/yr) | California (1), Arizona (2), Pennsylvania (3) | +20.7 (SE 11.6, p = 0.08) | +0.21 (SE 0.38, p = 0.58) |
| Washington (pre-period slope +10 MME/yr) | Massachusetts (1), Connecticut (2), Wisconsin (3) | −10.9 (SE 7.8, p = 0.16) | +0.27 (SE 0.26, p = 0.29) |

The b3 column is the estimated difference between treated and control
pre-policy slopes from the county fixed-effects regression below. For both
states and both outcomes it is not statistically different from zero at the
5% level. Florida's shipment gap is the largest (Florida rose about 21 MME
per resident per year faster, p = 0.08), so its shipment estimate should be
read with that in mind. The regional comparison groups used in the first draft did not
pass this check for shipments. Alabama, North Carolina and South Carolina grew
47 MME per resident per year more slowly than Florida (p < 0.001), and
California, Colorado and Oregon grew 34 MME per year faster than Washington
(p < 0.001). We keep those regional groups only as a sensitivity analysis
(`control_set = regional` in `reports/did_estimates.csv`).

Caveats the stakeholder should know:

- Matching on pre-trends does not guarantee that the comparison states had
  no shocks of their own after the policy date. Mortality rose in Washington’s matched comparison group after 2012. That rise produces Washington's large relative mortality decline
  (−10.1 per 100,000) while Washington’s own rate stayed roughly flat; against Western
  neighbours the estimate is −0.3. We therefore call Washington's mortality
  result inconclusive. Florida's relative mortality decline appears with
  both comparison groups (−4.7 and −2.8 per 100,000), and so does its
  shipment decline (−137 and −224 MME per resident), though the sizes differ.
- The selected states are not geographic neighbours. Comparison states could also change their opioid policies during the study period.
- Counties are weighted equally, so states with many counties (Wisconsin 72,
  Pennsylvania 67) carry more weight than states with few (Connecticut 8,
  Massachusetts 14).

## Estimation and figures

The figures follow the project's pre/post and difference-in-differences
format. For each group and period we fit an OLS line through the county-year
observations. This is specification (2) of the project description, estimated
without fixed effects. Shading is a 95% confidence band from county-clustered
standard errors, and dots are the yearly county means. Event year 0 is the
first policy year (2010 for Florida, 2012 for Washington).

`src/did_regression.py` also estimates specification (2) with county fixed
effects and county-clustered standard errors. `reports/did_estimates.csv`
lists the level change (b5), the slope change (b7) and the difference-in-
differences *k* years after the policy relative to one year before,
(k + 1)·b3 + b5 + k·b7, for k = 2 and 3. The worked example in the project
description writes this combination as b3 + b5 + 2·b7, but the treated–control
difference contains b3·t, so moving from t = −1 to t = 2 adds 3·b3. Policy is
assigned to whole states and each comparison has only four states, so the
county-clustered intervals describe precision across counties and overstate
how certain we can be about a state-level policy effect.

## Workflow and team handoffs

| Stage | Expected handoff | Repository record |
| --- | --- | --- |
| Population | Validated denominator by FIPS and year | Yan opened PR #3. Jacey reviewed it. |
| ARCOS ingestion | Aggregate shipment totals by state, county name and year | Yan opened PR #4. Jacey reviewed and merged it. |
| Mortality, panel and analysis | CDC county–year counts, county crosswalk, rates, control selection, regressions, memo | Jacey opened PR #5 and PR #6. |
| Analysis and memo | Control selection, fitted pre/post and difference-in-differences panels, regression estimates, and results for the stakeholder | The reusable trend helper originated in Jacey's PR #2. Alissa and Yan reviewed it. |

This retrospective record documents the current implementation and confirmed
GitHub activity. The team can use it to assign independent review of the
remaining work.
