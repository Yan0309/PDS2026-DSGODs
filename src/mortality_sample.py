"""Fixed sample of counties for the overdose mortality analysis.

CDC WONDER withholds any county-year count below 10 (and omits zeros). A county
therefore appears in the mortality data only in years when it has at least 10
unintentional overdose deaths. Averaging over whichever counties report in a
given year mixes two things: real changes in death rates, and counties entering
the sample once their deaths cross the threshold. We leave withheld values missing and use the 0–9 range only to bound
a separate all-county sensitivity comparison.

Instead we keep only counties that report an unintentional overdose count in
every year from 2006 to 2015. For these counties the rate is exact in every
year, and the same counties are compared before and after each policy, so
movements in the average cannot come from counties entering or leaving. The
cost is coverage: the sample is mostly larger counties. coverage() reports how
much of each state's population they hold (87% of Florida's, 84% of
Washington's). Eligibility uses post-policy counts as well, so the restricted
sample may select on the outcome.

Shipment outcomes are not affected: they use every county.
"""

import pandas as pd

YEARS = range(2006, 2016)
MORTALITY = "overdose_deaths_per_100k"


def complete_counties(panel: pd.DataFrame, years=YEARS) -> pd.Index:
    """Counties with a reported unintentional overdose count in every year."""
    window = panel[panel["year"].isin(years)]
    # The rate exists exactly when CDC reported the county's count.
    counts = (window.loc[window[MORTALITY].notna()]
              .groupby("county_fips")["year"].nunique())
    return counts.index[counts.eq(len(years))]


def restrict_mortality(panel: pd.DataFrame, years=YEARS) -> pd.DataFrame:
    """Copy of the panel with the mortality rate kept only for complete counties.

    Idempotent: counties outside the sample get a missing mortality rate and so
    are never complete on a second pass.
    """
    keep = panel["county_fips"].isin(complete_counties(panel, years))
    result = panel.copy()
    for column in (MORTALITY, "unintentional"):
        if column in result:
            result[column] = result[column].where(keep)
    return result


def coverage(panel: pd.DataFrame, states, year: int = 2010) -> pd.DataFrame:
    """Share of counties, population and reported deaths covered by the sample."""
    complete = set(complete_counties(panel))
    data = panel[panel["state_fips"].isin(states) & panel["year"].eq(year)].copy()
    data["complete"] = data["county_fips"].isin(complete)
    rows = []
    for (state, name), group in data.groupby(["state_fips", "state_name"]):
        inside = group[group["complete"]]
        rows.append({
            "state_fips": state, "state_name": name, "year": year,
            "counties": len(group), "complete_counties": len(inside),
            "population_share": inside["population"].sum() / group["population"].sum(),
            "reported_deaths_share": inside["unintentional"].sum() / group["unintentional"].sum(),
        })
    return pd.DataFrame(rows)


def suppression_bounds(panel, treated, controls, before, after):
    """Bound the raw two-year DiD of equally weighted county mortality rates."""
    years = (before, after)
    states = (treated, *controls)
    data = panel.loc[panel["state_fips"].isin(states) & panel["year"].isin(years)].copy()
    if data.duplicated(["county_fips", "year"]).any():
        raise ValueError("Duplicate county-year in the mortality panel")
    if set(data["state_fips"]) != set(states) or not data.groupby("county_fips")["year"].size().eq(2).all():
        raise ValueError("Both comparison years must contain the same counties in each state")
    if data["population"].isna().any() or data["population"].le(0).any():
        raise ValueError("Mortality bounds require positive county populations")

    missing = data["unintentional"].isna()
    # These Bedford rows are missing because of a geography change, not suppression.
    if (missing & data["county_fips"].eq("51019") & data["year"].le(2013)).any():
        raise ValueError("Cannot use suppression bounds for pre-consolidation Bedford")
    data["lower"] = data["unintentional"].fillna(0) * 100_000 / data["population"]
    data["upper"] = data["unintentional"].fillna(9) * 100_000 / data["population"]
    data["treated"] = data["state_fips"].eq(treated)
    rates = data.groupby(["treated", "year"])[["lower", "upper"]].mean()
    positive = [(True, after), (False, before)]
    negative = [(True, before), (False, after)]
    return {
        "before_year": before,
        "after_year": after,
        "suppressed_county_years": int(missing.sum()),
        "did_lower": rates.loc[positive, "lower"].sum() - rates.loc[negative, "upper"].sum(),
        "did_upper": rates.loc[positive, "upper"].sum() - rates.loc[negative, "lower"].sum(),
    }
