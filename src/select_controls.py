"""Rank candidate comparison states by how closely they track each treated state before its policy.

Rule (applied separately to Florida and Washington):
  1. Candidate pool: the 48 other states and DC, minus Alaska, both policy
     states, Texas (its own prescribing rule took effect in January 2007,
     inside the study window) and Tennessee (pain clinics had to register from
     2012, inside both post-policy windows).
  2. Eligibility: at least MIN_MORTALITY_COUNTIES counties in the fixed
     mortality sample (counties of at least 100,000 people that report an
     unintentional overdose count in every year 2006-2015; see
     mortality_sample.py), so the state contributes
     to the mortality comparison and its pre-trend can be checked.
  3. Ranking: root-mean-square distance between the candidate's and the treated
     state's pre-policy path of county-mean shipments per resident, after
     removing each state's own pre-policy mean. Level differences are allowed
     (difference-in-differences only needs parallel trends); the distance
     measures differences in slope and shape.
  4. The N_CONTROLS closest eligible states form the comparison group.

Shipments drive the ranking because they are observed for nearly every county.
The mortality sample covers fewer counties per state, so its pre-policy slope
gap is reported for each candidate and checked afterwards with the pooled
regression.

Usage:
  python src/select_controls.py --panel data/analysis/county_year.parquet \
      --out reports/control_selection.csv
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from mortality_sample import restrict_mortality

POLICY_YEARS = {"12": 2010, "53": 2012}
# Alaska, both policy states, Texas (2007 rule), Tennessee (2012 pain-clinic rule)
EXCLUDED = {"02", "12", "53", "48", "47"}
FIRST_YEAR = 2006
MIN_MORTALITY_COUNTIES = 5
N_CONTROLS = 3


def _slope(years: pd.Series, values: pd.Series) -> float:
    ok = values.notna()
    return float(np.polyfit(years[ok], values[ok], 1)[0]) if ok.sum() >= 3 else np.nan


def rank_candidates(panel: pd.DataFrame, treated: str) -> pd.DataFrame:
    """One row per candidate state with pre-policy trend diagnostics and a rank."""
    policy_year = POLICY_YEARS[treated]
    panel = restrict_mortality(panel)
    pre = panel[panel["year"].between(FIRST_YEAR, policy_year - 1)]
    by_state = pre.groupby(["state_fips", "year"]).agg(
        shipments=("shipments_per_capita", "mean"),
        mortality=("overdose_deaths_per_100k", "mean"),
        mortality_counties=("overdose_deaths_per_100k", "count"),
        counties=("county_fips", "nunique"),
    ).reset_index()

    target = by_state[by_state["state_fips"].eq(treated)].set_index("year")
    target_path = target["shipments"] - target["shipments"].mean()
    target_ship_slope = _slope(target.index.to_series(), target["shipments"])
    target_mort_slope = _slope(target.index.to_series(), target["mortality"])

    rows = []
    for state, data in by_state.groupby("state_fips"):
        if state in EXCLUDED:
            continue
        data = data.set_index("year").reindex(target.index)
        path = data["shipments"] - data["shipments"].mean()
        years = data.index.to_series()
        rows.append({
            "state_fips": state,
            "counties": int(data["counties"].max()),
            "min_mortality_counties": int(data["mortality_counties"].fillna(0).min()),
            "shipment_path_rmse": float(np.sqrt(((path - target_path) ** 2).mean())),
            "shipment_slope_gap": _slope(years, data["shipments"]) - target_ship_slope,
            "mortality_slope_gap": _slope(years, data["mortality"]) - target_mort_slope,
        })
    ranked = pd.DataFrame(rows)
    ranked["eligible"] = ranked["min_mortality_counties"].ge(MIN_MORTALITY_COUNTIES)
    ranked = ranked.sort_values(["eligible", "shipment_path_rmse"], ascending=[False, True])
    ranked["rank"] = np.where(ranked["eligible"], np.arange(1, len(ranked) + 1), np.nan)
    ranked["selected"] = ranked["rank"].le(N_CONTROLS)
    ranked.insert(0, "policy_state_fips", treated)
    ranked.insert(1, "treated_shipment_slope", target_ship_slope)
    ranked.insert(2, "treated_mortality_slope", target_mort_slope)
    return ranked.reset_index(drop=True)


def choose_controls(panel: pd.DataFrame, treated: str) -> tuple[str, ...]:
    ranked = rank_candidates(panel, treated)
    return tuple(ranked.loc[ranked["selected"], "state_fips"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--panel", type=Path, default=Path("data/analysis/county_year.parquet"))
    parser.add_argument("--out", type=Path, default=Path("reports/control_selection.csv"))
    args = parser.parse_args()
    panel = pd.read_parquet(args.panel)
    table = pd.concat([rank_candidates(panel, state) for state in POLICY_YEARS])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False)
    for state in POLICY_YEARS:
        print(state, "controls:", choose_controls(panel, state))


if __name__ == "__main__":
    main()
