#!/usr/bin/env python3
"""Descriptive diagnostics for the Lazy Prices similarity data (data/filing_text.py).

NO forward returns, NO backtest, NO trial logged: round-2 testing is pre-registered
separately (CLAUDE.md §6). Reports: extraction success by filing year, coverage of the
month-end universe by year, score distributions, year-over-year autocorrelation, correlation
among measures, and cross-sectional rank correlation with gross profitability (from the
stock_inputs cache, if present).

Usage: PYTHONPATH=src .venv/bin/python scripts/lazy_prices_diagnostics.py
"""
from __future__ import annotations

import pandas as pd

from alpha_bot.data import filing_text as ft
from alpha_bot.data.universe import load_universe


def main() -> None:
    pd.set_option("display.width", 200, "display.max_columns", 30)
    cache = ft.SHARED_EDGAR_CACHE
    out = cache / ft.TEXT_DIR
    idx = pd.read_pickle(out / "filing_index.pkl")
    meta = pd.read_pickle(out / "extraction_meta.pkl")
    scores = ft.load_scores(cache)
    cmap = ft.load_cik_map(cache)

    # -- extraction success by filing year
    m = idx.merge(meta, on="accession", how="left")
    m["year"] = m["filing_date"].dt.year
    m["fetched"] = m["chars"].notna()
    f = m[m["fetched"]]
    ext = pd.DataFrame({
        "filings": m.groupby("year").size(),
        "fetched": m.groupby("year")["fetched"].sum(),
        "errors": m.groupby("year")["error"].apply(lambda s: s.notna().sum()) if "error" in m else 0,
        "1a_item": f.groupby("year")["method_1a"].apply(lambda s: (s == "item").mean()),
        "1a_any": f.groupby("year")["method_1a"].apply(lambda s: (s != "fallback_full").mean()),
        "7_item": f.groupby("year")["method_7"].apply(lambda s: (s == "item").mean()),
        "7_any": f.groupby("year")["method_7"].apply(lambda s: (s != "fallback_full").mean()),
        "7_incorporated": f.groupby("year")["incorporated_7"].mean(),
    })
    print("== Extraction by filing year (shares of fetched filings)\n", ext.round(3).to_string())
    found_1a = (f["method_1a"] != "fallback_full").mean()
    found_7 = (f["method_7"] != "fallback_full").mean()
    print(f"overall: fetched {int(m['fetched'].sum())}/{len(m)}; 1A found {found_1a:.3f}; Item 7 found {found_7:.3f}")

    # -- coverage of the month-end universe
    ud = load_universe(n=500)
    mem = ud.membership.loc["2016-01-01":"2022-12-31"]
    panel = ft.lazy_prices_panel(mem.index, list(mem.columns), scores=scores, cik_map=cmap)
    print(f"\npanel rows {len(panel)}")
    cov = pd.DataFrame({c: ft.coverage_report(panel, mem, c)["coverage"]
                        for c in ("cos_tf_full", "cos_tfidf_1a", "cos_tfidf_7")})
    cov["ok_both_sections"] = ft.coverage_report(
        panel.assign(both=panel["cos_tf_1a"].where(panel["ok_1a"].eq(True) & panel["ok_7"].eq(True))), mem, "both"
    )["coverage"]
    print("== Coverage: share of month-end top-500 members with a score\n", cov.round(3).to_string())

    # -- distributions (filing level, scored pairs)
    sc = scores[scores["cos_tf_full"].notna()]
    cols = [c for c in ft.SCORE_COLUMNS if c in sc]
    print(f"\n== Distribution over {len(sc)} scored 10-K pairs\n",
          sc[cols].describe(percentiles=[0.1, 0.5, 0.9]).T.round(3).to_string())

    # -- correlation among measures (Spearman, filing level)
    main_cols = ["cos_tf_full", "cos_tfidf_full", "jaccard_full", "edit_full", "cos_tfidf_1a", "cos_tfidf_7",
                 "edit_1a", "edit_7", "len_chg_full"]
    print("\n== Spearman correlation among measures\n", sc[main_cols].corr("spearman").round(2).to_string())

    # -- year-over-year persistence: score of filing t vs filing t-1 of the same chain
    s2 = sc.sort_values(["chain", "acceptance"])
    print("\n== Year-over-year autocorrelation (Spearman, same firm, consecutive scored 10-Ks)")
    for c in ("cos_tf_full", "cos_tfidf_full", "cos_tfidf_1a", "cos_tfidf_7", "edit_full", "len_chg_full"):
        lag = s2.groupby("chain")[c].shift(1)
        ok = lag.notna() & s2[c].notna()
        print(f"  {c:16s} rho={s2.loc[ok, c].corr(lag[ok], method='spearman'):.3f}  n={int(ok.sum())}")

    # -- monthly cross-sectional rank correlation with gross profitability
    if ft.STOCK_INPUTS_CACHE.exists():
        sig = pd.read_pickle(ft.STOCK_INPUTS_CACHE)["signals"]
        print("\n== Mean monthly cross-sectional Spearman vs existing signals (universe members only)")
        for name in ("gross_profitability", "accruals", "net_issuance", "sue"):
            g = sig[name]
            for c in ("cos_tfidf_full", "cos_tfidf_1a", "cos_tfidf_7"):
                rhos = []
                for d in g.index:
                    if d not in mem.index:
                        continue
                    names = mem.columns[mem.loc[d]]
                    try:
                        x = panel.xs(d, level="date")[c].reindex(names)
                    except KeyError:
                        continue
                    y = g.loc[d].reindex(names)
                    ok = x.notna() & y.notna()
                    if ok.sum() >= 30:
                        rhos.append(x[ok].corr(y[ok], method="spearman"))
                if rhos:
                    print(f"  {name:20s} {c:15s} mean rho={pd.Series(rhos).mean():+.3f} months={len(rhos)}")


if __name__ == "__main__":
    main()
