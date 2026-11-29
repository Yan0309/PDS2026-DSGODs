"""Read the course CDC WONDER archive and retain reported overdose counts."""

import argparse
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from build_population import ALL_YEARS, DROP_STATES, harmonize_fips

OVERDOSE_CODES = ("D1", "D2", "D3", "D4")


def build_mortality(archive: Path) -> pd.DataFrame:
    frames = []
    with ZipFile(archive) as source:
        for year in ALL_YEARS:
            with source.open(f"Underlying Cause of Death, {year}.txt") as handle:
                rows = pd.read_csv(handle, sep="\t", dtype="string")
            # The export ends with documentation lines that have no county code.
            rows = rows.loc[rows["County Code"].str.fullmatch(r"\d{4,5}", na=False)].copy()
            if rows.empty or not pd.to_numeric(rows["Year Code"]).eq(year).all():
                raise ValueError(f"Unexpected year or empty CDC export: {year}")
            rows["county_fips"] = rows["County Code"].str.zfill(5)
            rows["year"] = year
            frames.append(rows)

    raw = pd.concat(frames, ignore_index=True)
    raw = raw[~raw["county_fips"].str[:2].isin(DROP_STATES)]
    cause = "Drug/Alcohol Induced Cause Code"
    raw = raw[raw[cause].isin(OVERDOSE_CODES)].copy()
    raw["deaths"] = pd.to_numeric(raw["Deaths"].replace("Missing", pd.NA), errors="raise")
    raw = raw.dropna(subset=["deaths"])
    if not (raw["deaths"].ge(10) & raw["deaths"].mod(1).eq(0)).all():
        raise ValueError("Unexpected reported overdose count")
    if raw.duplicated(["county_fips", "year", cause]).any():
        raise ValueError("Duplicate CDC county-year-cause rows")

    # A redefined geography requires all constituent areas for an exact count.
    # Bedford city is excluded from exact unintentional rates before consolidation.
    raw["county_fips"] = harmonize_fips(raw["county_fips"])
    wide = raw.pivot_table(index=["county_fips", "year"], columns=cause,
                           values="deaths", aggfunc="sum").reindex(columns=OVERDOSE_CODES)
    result = wide.rename(columns=dict(zip(OVERDOSE_CODES, [
        "unintentional", "suicide", "homicide", "undetermined",
    ]))).reset_index()
    result.columns.name = None
    result.loc[result["county_fips"].eq("51019") & result["year"].le(2013),
               "unintentional"] = pd.NA
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = build_mortality(args.archive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.to_parquet(args.output, index=False)
    print(f"{len(output):,} county-years with at least one reported overdose category")
