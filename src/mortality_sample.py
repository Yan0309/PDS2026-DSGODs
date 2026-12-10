"""Fixed sample of counties for the overdose mortality analysis.

CDC WONDER withholds any county-year count below 10 (and omits zeros). A county
therefore appears in the mortality data only in years when it has at least 10
unintentional overdose deaths. Averaging over whichever counties report in a
given year mixes two things: real changes in death rates, and counties entering
the sample once their deaths cross the threshold. Filling the withheld values
(with 0, 10, the mean, or a 0-9 range) means inventing data, and in small
counties a filled value turns into an implausibly high rate per resident.

Instead we keep only counties with a median population of at least
MIN_POPULATION over 2006-2015 that also report an unintentional overdose count
in every year from 2006 to 2015. Below that size the CDC withholds most
county-year counts, so the death results are scoped to counties of this size.
For these counties the rate is exact in every year, and the same counties are
compared before and after each policy, so movements in the average cannot come
from counties entering or leaving. coverage() reports how much of each state's
population they hold (87% of Florida's, 84% of Washington's). Eligibility uses
post-policy counts as well, so the sample
could select on the outcome; in practice this drops only two Florida counties
(1.9% of its residents), two of its comparison counties and no Washington
counties relative to a sample defined on pre-policy reporting alone.

Shipment outcomes are not affected: they use every county.
"""

import pandas as pd

YEARS = range(2006, 2016)
MORTALITY = "overdose_deaths_per_100k"
# In the study states about 10% of county-years are withheld at or above this
# size, against 90% below it.
MIN_POPULATION = 100_000


def large_counties(panel: pd.DataFrame) -> pd.Index:
    """Counties whose median population over the study years is at least MIN_POPULATION."""
    population = panel[panel["year"].isin(YEARS)].groupby("county_fips")["population"].median()
    return population.index[population.ge(MIN_POPULATION)]


def complete_counties(panel: pd.DataFrame, years=YEARS) -> pd.Index:
    """Large counties with a reported unintentional overdose count in every year."""
    window = panel[panel["year"].isin(years)]
    # The rate exists exactly when CDC reported the county's count.
    counts = (window.loc[window[MORTALITY].notna()]
              .groupby("county_fips")["year"].nunique())
    complete = counts.index[counts.eq(len(years))]
    return complete[complete.isin(large_counties(panel))]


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

