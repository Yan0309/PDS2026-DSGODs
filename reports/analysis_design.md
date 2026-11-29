# Backwards design and analysis decisions

## Stakeholder question and expected evidence

Do Florida's 2010 opioid-control measures and Washington's 2012 rules
coincide with changes in opioid shipments and overdose deaths? The
stakeholder needs separate answers for supply and mortality because a decline
in prescription supply can coexist with little change in fatalities.

The primary figure compares yearly treated and comparison county means for
each state and outcome. A supply reduction would appear as a sustained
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

## Comparison groups and interpretation

- **Florida:** Alabama, North Carolina and South Carolina. These Southeastern
  states provide a regional comparison and have reported overdose observations
  throughout the study period. They give a more geographically relevant pool
  than national averages, although Florida's shipment rise was substantially
  faster before 2010. Nearby states may also have experienced spillovers.
- **Washington:** California, Colorado and Oregon. These Western states
  provide a regional comparison and usable overdose coverage. Their pooled
  shipments rose faster before 2012 than Washington's. The pool reflects a
  regional benchmark. Oregon's prescription monitoring changes and other
  differences in state policies limit its role as a counterfactual.

Published comparisons of [pain clinic laws](https://pmc.ncbi.nlm.nih.gov/articles/PMC8796812/)
and [prescription monitoring policies](https://pmc.ncbi.nlm.nih.gov/articles/PMC7985821/)
inform the distinction between regional controls and states with no opioid
policy changes. We used three states per case and inspected both pre-period
outcomes. The data support descriptive comparisons because the pre-period
differences are material. Controls are pooled by county, and each observed
county gets equal weight. Shading around point estimates is one descriptive
standard error across counties. Policy is assigned at the state level, so
these bands cannot establish statistical significance for the intervention.

## Workflow and team handoffs

| Stage | Expected handoff | Repository record |
| --- | --- | --- |
| Population | Validated denominator by FIPS and year | Yan opened PR #3. Jacey reviewed it. |
| ARCOS ingestion | Aggregate shipment totals by state, county name and year | Yan opened PR #4. Independent review is pending on GitHub. |
| Mortality and panel | CDC county–year counts, county crosswalk, population-based rates | See local branch commits for the implementations. |
| Analysis and memo | Four comparative panels, four treated-only panels, and results for the stakeholder | The reusable trend helper originated in Jacey's PR #2. Alissa and Yan reviewed it. |

This retrospective record documents the current implementation and confirmed
GitHub activity. The team can use it to assign independent review of the
remaining work.
