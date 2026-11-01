"""Check the daily Form 4 feed against SEC's bulk data set over an overlap window.

    PYTHONPATH=src .venv/bin/python scripts/validate_form4_live.py 2026-09-21 2026-09-30

Syncs the daily index + filings for [start, end] (cached under data/cache/edgar/insider_live),
parses them with form4_live, and compares row-by-row with the bulk quarter's parsed trades
(edgar.load_insider_quarter, before amendment de-dupe) for the same filing dates.
"""
from __future__ import annotations

import argparse
import sys
import time

import pandas as pd

from alpha_bot.data import edgar, form4_live

KEY = ["accession", "trans_date", "code", "shares", "price"]


# Columns that describe the filing's primary reporting owner.
OWNER_COLS = ["owner_cik", "owner_name", "relationship", "title", "is_officer", "is_director", "is_ten_pct_owner",
              "is_other", "is_ceo", "is_cfo"]


def _keyed(df: pd.DataFrame) -> pd.DataFrame:
    # Same-key rows within a filing (e.g. a D and an I lot) are paired in a canonical order.
    df = df.sort_values([*KEY, "shares_after", "direct_indirect"], na_position="last").copy()
    df["_n"] = df.groupby(KEY, dropna=False).cumcount()
    return df


def compare(live: pd.DataFrame, bulk: pd.DataFrame, owners: pd.DataFrame | None = None) -> dict:
    """Row-level comparison. ``owners`` (REPORTINGOWNER rows of the live filings) lets owner
    mismatches be classified as co-owner tie-breaks: bulk picked another owner listed on the
    same filing (SEC's bulk row order for co-owners is arbitrary)."""
    m = _keyed(live).merge(_keyed(bulk), on=[*KEY, "_n"], how="outer", suffixes=("_live", "_bulk"),
                           indicator=True)
    both = m[m["_merge"] == "both"]
    cols = [c for c in edgar.INSIDER_COLUMNS if c not in KEY]
    col_mismatch = {}
    for c in cols:
        a, b = both[f"{c}_live"], both[f"{c}_bulk"]
        same = (a == b) | (a.isna() & b.isna())
        if (~same).any():
            col_mismatch[c] = both.loc[~same, ["accession", f"{c}_live", f"{c}_bulk"]]
    tie = pd.Series(False, index=both.index)
    if owners is not None and len(owners):
        co = set(zip(owners["ACCESSION_NUMBER"], pd.to_numeric(owners["RPTOWNERCIK"]).astype(int), strict=True))
        diff = both["owner_cik_live"] != both["owner_cik_bulk"]
        tie = diff & pd.Series([(a, int(o)) in co for a, o in zip(both["accession"], both["owner_cik_bulk"],
                                                                     strict=True)], index=both.index)
    return {"merged": m, "co_owner_tie": tie, "n_live": len(live), "n_bulk": len(bulk), "n_both": len(both),
            "live_only": m[m["_merge"] == "left_only"], "bulk_only": m[m["_merge"] == "right_only"],
            "col_mismatch": col_mismatch}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("start")
    ap.add_argument("end")
    ap.add_argument("--cache", default="data/cache/edgar")
    a = ap.parse_args(argv)
    c = edgar.EdgarClient(cache_dir=a.cache)
    q = "{}q{}".format(*form4_live.quarter_of(pd.Timestamp(a.start).date()))
    t0 = time.monotonic()
    days = form4_live.sync(a.start, a.end, c, progress=lambda s: print(s, flush=True))
    print(f"synced {len(days)} days in {time.monotonic() - t0:.0f}s")
    tables = form4_live.day_tables(c, days)
    live = form4_live.tables_to_trades(tables)
    bulk = edgar.load_insider_quarter(q, c, edgar.insider_quarters(c).get(q))
    bulk = bulk[bulk["filing_date"].isin(pd.to_datetime(days))]
    r = compare(live, bulk, pd.DataFrame(tables["REPORTINGOWNER"]))
    print(f"bulk rows {r['n_bulk']}, live rows {r['n_live']}, matched {r['n_both']} "
          f"({r['n_both'] / max(r['n_bulk'], 1):.2%} of bulk); live-only {len(r['live_only'])}, "
          f"bulk-only {len(r['bulk_only'])}")
    exact = r["n_both"] - len(set().union(*[set(v.index) for v in r["col_mismatch"].values()]) if r["col_mismatch"]
                             else set())
    print(f"matched rows identical in every column: {exact} ({exact / max(r['n_both'], 1):.2%})")
    tie = r["co_owner_tie"]
    print(f"rows whose primary owner differs only by co-owner tie-break: {int(tie.sum())} "
          f"({r['merged'].loc[tie[tie].index, 'accession'].nunique()} filings)")
    other: set = set()
    for c_, v in r["col_mismatch"].items():
        rest = v[~tie.reindex(v.index, fill_value=False)] if c_ in OWNER_COLS else v
        other |= set(rest.index)
        print(f"  column {c_}: {len(v)} mismatches, {len(rest)} not explained by co-owner ties"
              + (f", e.g.\n{rest.head(8).to_string()}" if len(rest) else ""))
    print(f"matched rows identical except co-owner tie-break: {r['n_both'] - len(other)} "
          f"({(r['n_both'] - len(other)) / max(r['n_both'], 1):.2%})")
    for name in ("live_only", "bulk_only"):
        if len(r[name]):
            print(f"{name} examples:\n{r[name][KEY].head(10).to_string()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
