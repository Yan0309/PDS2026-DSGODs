# Opioid shipments and overdose deaths after state prescribing regulations

This Practical Data Science project compares Florida (2010) and Washington (2012)
with three comparison states each over 2006–2015. Comparison states are chosen
by how closely they tracked each treated state before its policy
(`src/select_controls.py`): Tennessee, California and Arizona for Florida, and
Massachusetts, Connecticut and Wisconsin for Washington. The
[stakeholder memo](reports/policy_memo.pdf) contains the results. The
[analysis design](reports/analysis_design.md) records outcome definitions, data
limitations, and the rationale for the comparison groups.

## Reproduce the results

Use Python 3.10 or later with Git LFS installed. From the repository root:

```bash
git lfs install
git lfs pull
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python src/build_panel.py \
  data/intermediate/population_county_year.parquet \
  data/intermediate/arcos_county_year.parquet \
  data/intermediate/mortality_county_year.parquet \
  data/intermediate/census_states.txt data/analysis/county_year.parquet
python src/plot_policy_results.py
python -m unittest discover -s tests
```

The analysis panel contains one row per harmonized county and year. The build
also writes a local CSV for the trend CLI and a small audit of unmatched ARCOS
names. The plot script ranks candidate control states
(`reports/control_selection.csv`), fits the pre/post and difference-in-differences
regressions (`src/did_regression.py`) and writes:

- `reports/figures/difference_in_differences.png` and `pre_post.png`: fitted
  pre- and post-policy lines with 95% county-clustered confidence bands;
- `reports/did_estimates.csv`: county fixed-effects estimates of the pre-trend
  gap, level change, slope change and the 2- and 3-year difference-in-differences,
  for the pre-trend matched controls and the regional sensitivity controls;
- `reports/figures/robustness.png`: the 3-year estimates under both comparison
  groups side by side;
- `reports/fitted_lines.csv`, `reports/annual_trends.csv` (yearly means, counts
  and standard errors), `reports/event_contrasts.csv` (changes relative to
  year −1) and `reports/mortality_coverage.csv` (how much of each state the
  mortality sample covers);
- `reports/mortality_suppression_bounds.csv`: the all-county two-year
  mortality contrast range implied by suppressed counts of 0–9.

Suppressed overdose counts remain missing in the county panel and are never
imputed. Mortality is analysed on the fixed set of counties that report a count
in every year 2006–2015 (`src/mortality_sample.py`); see the analysis design for
why and how the all-county sensitivity check complements it. The memo PDF
is printed from `reports/policy_memo.html` with headless Chrome.

## Rebuild the intermediate tables

Keep input archives and Census CSVs in the team's shared raw-data directory.
The example below uses a local `data/raw/` directory. The course
[project description](PDS_ProjectSummary.pdf) links the ARCOS archive and CDC
WONDER extract. Population inputs are the Census
[2000–2010 intercensal estimates](https://www2.census.gov/programs-surveys/popest/datasets/2000-2010/intercensal/county/co-est00int-tot.csv)
and [Vintage 2019 estimates](https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/counties/totals/co-est2019-alldata.csv).
The bundled state abbreviation lookup comes from the
[Census state reference](https://www2.census.gov/geo/docs/reference/state.txt).

```bash
python src/build_population.py \
  --intercensal data/raw/co-est00int-tot.csv \
  --vintage2019 data/raw/co-est2019-alldata.csv --outdir data/intermediate
python src/build_mortality.py data/raw/US_VitalStatistics.zip \
  data/intermediate/mortality_county_year.parquet
python src/arcos_chunks.py data/raw/arcos_all.zip \
  data/intermediate/arcos_aggregated.parquet
python src/arcos_filter.py
```

The ARCOS ZIP is about 17.7 GB compressed and 245 GB expanded. The reader
streams the TSV member directly, projects the needed columns, and aggregates
500,000 transactions at a time. The rolling reduction retains grouped sums
and at most seven reduced chunks between reductions. Add a third positional
argument such as `500000` for a smoke run and use a separate output path for
that run. The committed ARCOS intermediates originated in
[PR #4](https://github.com/Yan0309/PDS2026-DSGODs/pull/4).
