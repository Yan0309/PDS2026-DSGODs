"""Stream the ARCOS ZIP/TSV into transaction-category totals without extracting it."""

import argparse
from contextlib import contextmanager
import csv
from pathlib import Path
import time
from zipfile import ZipFile

import pandas as pd

KEYS = ["BUYER_STATE", "BUYER_COUNTY", "year", "TRANSACTION_CODE", "BUYER_BUS_ACT", "DRUG_NAME"]
TEXT = [name for name in KEYS if name != "year"] + ["TRANSACTION_DATE"]
NUM = ["CALC_BASE_WT_IN_GM", "MME_Conversion_Factor", "DOSAGE_UNIT"]
TOTALS = ["MME", "mme_recomputed", "DOSAGE_UNIT", "n_transactions", "n_mme_missing"]


@contextmanager
def open_source(path: Path, member: str | None):
    if path.suffix.lower() != ".zip":
        if member:
            raise ValueError("--member applies to ZIP archives only")
        with path.open("rb") as source:
            yield source
        return

    with ZipFile(path) as archive:
        members = [name for name in archive.namelist()
                   if name.lower().endswith((".tsv", ".txt"))
                   and not name.startswith("__MACOSX/")]
        if member is None:
            if len(members) != 1:
                raise ValueError("Specify the ARCOS data file with --member")
            member = members[0]
        with archive.open(member) as source:
            yield source


def aggregate(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby(KEYS, dropna=False, as_index=False)[TOTALS].sum()


def stream_arcos(args: argparse.Namespace) -> pd.DataFrame:
    with open_source(args.source, args.member) as source:
        header = source.readline().decode("utf-8-sig").rstrip("\r\n").split("\t")
    required = set(TEXT + NUM)
    if missing := required.difference(header):
        raise ValueError(f"Missing ARCOS columns: {sorted(missing)}")
    has_mme = "MME" in header
    metrics = NUM + (["MME"] if has_mme else [])
    rows, start = 0, time.monotonic()

    partials = []
    with open_source(args.source, args.member) as source:
        # The C parser projects only these columns. Invalid numeric fields are
        # counted through the missing-MME and invalid-year summaries.
        chunks = pd.read_csv(source, sep="\t", usecols=TEXT + metrics,
                             dtype="string", quoting=csv.QUOTE_NONE,
                             chunksize=args.chunk_rows, nrows=args.max_rows)
        for chunk in chunks:
            for column in metrics:
                chunk[column] = pd.to_numeric(chunk[column], errors="coerce")
            date = chunk["TRANSACTION_DATE"].str.strip()
            year_first = date.str.extract(r"^((?:19|20)\d{2})(?:-\d{2}-\d{2}|[01]\d[0-3]\d)$")[0]
            year_last = date.str.extract(r"^\d{3,4}((?:19|20)\d{2})$")[0]
            chunk["year"] = pd.to_numeric(year_first.fillna(year_last)).astype("Int64")
            chunk["mme_recomputed"] = (
                chunk["CALC_BASE_WT_IN_GM"] * 1000 * chunk["MME_Conversion_Factor"]
            )
            if not has_mme:
                chunk["MME"] = chunk["mme_recomputed"]
            chunk["n_transactions"] = 1
            chunk["n_mme_missing"] = chunk["MME"].isna().astype(int)
            partials.append(aggregate(chunk))
            rows += len(chunk)
            if len(partials) >= 8:
                partials = [aggregate(pd.concat(partials, ignore_index=True))]
            print(f"{rows:,} rows scanned, {(time.monotonic() - start) / 60:.1f} min", flush=True)

    if rows == 0:
        raise ValueError("No ARCOS transactions read")
    result = aggregate(pd.concat(partials, ignore_index=True))
    invalid_year = result.loc[result["year"].isna(), "n_transactions"].sum()
    print(f"{len(result):,} groups; {invalid_year:,} transactions with invalid dates; "
          f"{result['n_mme_missing'].sum():,} transactions missing MME")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("max_rows", nargs="?", type=int, help="limit rows for a smoke run")
    parser.add_argument("--chunk-rows", type=int, default=500_000)
    parser.add_argument("--member", help="data member inside ZIP, if ambiguous")
    args = parser.parse_args()
    if args.chunk_rows <= 0 or (args.max_rows is not None and args.max_rows <= 0):
        parser.error("row limits must be positive")
    result = stream_arcos(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp.parquet")
    result.to_parquet(temporary, index=False)
    temporary.replace(args.output)
