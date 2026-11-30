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
appendix shows treated-only trends and sensitivity to mortality suppression.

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
  homicide and undetermined drug poisonings. The main figures use reported
  unintentional deaths (D1), the best-covered overdose category, divided by
  population and multiplied by 100,000. The resulting averages describe
  reporting counties. The all-intent sensitivity uses counties with D1
  observed all ten years. For each absent remaining cause category, it
  computes the low and high endpoints implied by 0–9 possible deaths.
  The endpoints are calculated scenarios and are never substituted into
  the observed mortality column. The range addresses count suppression in
  that cohort and leaves selection into the cohort unresolved.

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
   changes), the two policy states, and Texas, whose own prescribing
   regulation took effect in January 2007 inside our study window.
2. **Eligibility.** At least five counties with a reported unintentional
   overdose count in every pre-policy year, so that the mortality pre-trend
   can also be checked.
3. **Ranking.** For each candidate we take the yearly county-mean shipments
   per resident over the pre-policy years (2006–2009 for Florida, 2006–2011
   for Washington), subtract the state's own pre-period mean, and compute the
   root-mean-square distance to the treated state's demeaned path. Removing
   the mean allows level differences and scores only differences in slope
   and shape. Shipments drive the ranking because they are observed for
   nearly every county, while reported mortality covers only a minority.
4. **Selection.** The three closest eligible states, the minimum the project
   requires. Adding the next-ranked states would increase the sample but
   would add states whose pre-policy trends fit less well.

| Treated state | Selected controls (rank) | Pre-trend gap in shipments, b3 (MME per resident per year) | Pre-trend gap in mortality, b3 (per 100,000 per year) |
| --- | --- | --- | --- |
| Florida (pre-period slope +70 MME/yr) | Tennessee (1), California (2), Arizona (3) | +7.0 (SE 11.9, p = 0.56) | +0.22 (SE 0.38, p = 0.56) |
| Washington (pre-period slope +10 MME/yr) | Massachusetts (1), Connecticut (2), Wisconsin (3) | −10.9 (SE 7.8, p = 0.16) | +0.08 (SE 0.26, p = 0.77) |

The b3 column is the estimated difference between treated and control
pre-policy slopes from the county fixed-effects regression below. For both
states and both outcomes it is small and statistically indistinguishable
from zero. The regional comparison groups used in the first draft did not
pass this check for shipments. Alabama, North Carolina and South Carolina grew
47 MME per resident per year more slowly than Florida (p < 0.001), and
California, Colorado and Oregon grew 34 MME per year faster than Washington
(p < 0.001). We keep those regional groups only as a sensitivity analysis
(`control_set = regional` in `reports/did_estimates.csv`).

Caveats the stakeholder should know:

- Matching on pre-trends does not guarantee that the comparison states had
  no shocks of their own after the policy date. Tennessee, Arizona and the
  Northeastern controls saw overdose deaths rise steeply after 2012 as heroin
  and later fentanyl spread. That rise widens the mortality gap without any
  change in Florida or Washington, and the mortality results change sharply
  when the regional controls are used instead. We therefore report the
  mortality comparison as fragile.
- The selected states are not geographic neighbours. Every state adopted some
  opioid measures in this period (for example prescription monitoring
  programs), so the comparison is against "typical policy change elsewhere",
  not against no policy at all.
- Counties are weighted equally, so states with many counties (Tennessee 95,
  Wisconsin 72) carry more weight than states with few (Connecticut 8,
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
| Mortality and panel | CDC county–year counts, county crosswalk, population-based rates | See local branch commits for the implementations. |
| Analysis and memo | Control selection, fitted pre/post and difference-in-differences panels, regression estimates, and results for the stakeholder | The reusable trend helper originated in Jacey's PR #2. Alissa and Yan reviewed it. |

This retrospective record documents the current implementation and confirmed
GitHub activity. The team can use it to assign independent review of the
remaining work.
