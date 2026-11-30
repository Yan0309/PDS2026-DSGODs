"""Join ARCOS, Census and CDC at harmonized county FIPS by year."""

import argparse
from pathlib import Path
import re
import unicodedata

import pandas as pd

from build_population import ALL_YEARS, FIPS_HARMONIZATION

KEYS = ["county_fips", "year"]
SHIPMENTS = ["mme_mg", "mme_mg_with_hosp", "mme_mg_with_bupe", "n_transactions"]
CAUSES = ["unintentional", "suicide", "homicide", "undetermined"]


def normalize(name: str) -> str:
    name = re.sub(r"^SAINTE?\b", "ST", name.upper())
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", name))


def shipment_fips(arcos: pd.DataFrame, population: pd.DataFrame,
                  states: pd.DataFrame) -> pd.Series:
    counties = population[["state_fips", "county_fips", "county_name"]].drop_duplicates()
    counties = counties.merge(states, on="state_fips", validate="many_to_one")
    names = {}
    # ARCOS uses the bare county name and explicitly adds CITY for independent
    # cities with the same name. Keep the full Census name as another spelling.
    counties = counties.sort_values("county_name", key=lambda x: x.str.endswith(" city"))
    for row in counties.itertuples(index=False):
        full = row.county_name
        short = re.sub(r" (County|Parish|Municipality|Borough|Census Area|city)$", "", full)
        names[(row.state, normalize(full))] = row.county_fips
        names.setdefault((row.state, normalize(short)), row.county_fips)
    names["SD", "SHANNON"] = FIPS_HARMONIZATION["46113"]
    names["MO", "STGENEVIEVE"] = "29186"  # Census spells it Ste. Genevieve
    names["VA", "BEDFORDCITY"] = FIPS_HARMONIZATION["51515"]
    return pd.Series(
        [names.get((state, normalize(county)))
         for state, county in zip(arcos["buyer_state"], arcos["buyer_county"])],
        index=arcos.index, dtype="string",
    )


def build_panel(args: argparse.Namespace) -> pd.DataFrame:
    pop = pd.read_parquet(args.population)
    if pop.duplicated(KEYS).any() or not pop["population"].gt(0).all():
        raise ValueError("Invalid population panel")
    arcos = pd.read_parquet(args.arcos)
    arcos = arcos.loc[arcos["year"].isin(ALL_YEARS)].copy()
    states = pd.read_csv(args.states, sep="|", dtype="string",
                         usecols=["STATE", "STUSAB"]).rename(
        columns={"STATE": "state_fips", "STUSAB": "state"}
    )
    arcos["county_fips"] = shipment_fips(arcos, pop, states)
    unmatched = arcos[arcos["county_fips"].isna()]
    unmatched.to_csv(args.output.parent / "arcos_unmatched.csv", index=False)
    # These two labels are not Census counties in their respective states.
    excluded = {("CT", "ANDERSON"), ("MT", "BURLINGTON")}
    unknown = set(zip(unmatched["buyer_state"], unmatched["buyer_county"])) - excluded
    if unknown:
        raise ValueError(f"Unrecognized ARCOS county names: {sorted(unknown)}")
    mapped = arcos.dropna(subset=["county_fips"])
    shipping = mapped.groupby(KEYS, as_index=False)[SHIPMENTS].sum(min_count=1)
    mortality = pd.read_parquet(args.mortality)
    for name, frame in [("ARCOS", shipping), ("CDC", mortality)]:
        extra = frame[KEYS].merge(pop[KEYS], how="left", indicator=True)
        if extra["_merge"].ne("both").any():
            raise ValueError(f"{name} contains mapped keys outside Census population")
    panel = pop.merge(shipping, on=KEYS, how="left", validate="one_to_one")
    panel = panel.merge(mortality, on=KEYS, how="left", validate="one_to_one")
    panel["shipments_per_capita"] = panel["mme_mg"] / panel["population"]
    panel["overdose_deaths_per_100k"] = panel["unintentional"] / panel["population"] * 100_000
    panel["reported_all_intent_deaths"] = panel[CAUSES].sum(axis=1, min_count=1)
    print(f"{len(panel):,} county-years; {panel.mme_mg.count():,} ARCOS; "
          f"{panel.unintentional.count():,} with reported unintentional deaths; "
          f"{len(unmatched)} unresolved source rows ({unmatched.mme_mg.sum():,.0f} MME mg)")
    return panel.sort_values(KEYS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for input_name in ["population", "arcos", "mortality", "states", "output"]:
        parser.add_argument(input_name, type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = build_panel(args)
    result.to_parquet(args.output, index=False)
    result.to_csv(args.output.with_suffix(".csv"), index=False)
