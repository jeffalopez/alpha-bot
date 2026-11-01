"""Study XWIKI: Wikipedia attention shock (research/prereg/explore_13f_wiki.md). EXPLORATION track.

  PYTHONPATH=src python scripts/explore_wiki.py fetch            # mapping + pageviews (network, cached)
  PYTHONPATH=src python scripts/explore_wiki.py run [--log] [--out results.json]

Nothing is written to the registry unless `--log` is passed (re-running with --log duplicates
trials, which count against the DSR).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import DEV, clip_to_dev
from alpha_bot.backtest.xsection import (
    evaluate_portfolio,
    log_ic_row,
    monthly_ic,
    quintile_spreads,
    tranche_weights,
)
from alpha_bot.data import wikiviews as wv

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
PREREG = "research/prereg/explore_13f_wiki.md"


def load_inputs():
    ud = pd.read_pickle(sorted(CACHE.glob("universe_top500_*.pkl"))[-1])
    cik_map = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")["meta"]["cik_map"]
    panels, _ = clip_to_dev(ud.panels)
    return ud, panels, cik_map


def mapping(client: wv.WikiClient, cik_map: pd.DataFrame, instruments: list[str]) -> pd.DataFrame:
    by_cik = wv.parse_cik_rows(client.sparql(wv.CIK_QUERY, "wikidata_cik.json"))
    by_tk = wv.parse_ticker_rows(client.sparql(wv.TICKER_QUERY, "wikidata_ticker.json"))
    inst = cik_map.reindex(instruments)[["base", "cik"]].copy()
    inst["base"] = inst["base"].fillna(pd.Series(instruments, index=instruments).str.split("~").str[0])
    return wv.map_instruments(inst, by_cik, by_tk)


def fetch() -> None:
    _, panels, cik_map = load_inputs()
    ever = list(panels.universe.columns[panels.universe.any()])
    client = wv.WikiClient()
    m = mapping(client, cik_map, ever)
    m.to_pickle(wv.CACHE_DIR / "mapping.pkl")
    print(m["source"].value_counts().to_dict())
    views = wv.build_views(m["title"].dropna().unique(), client, end=DEV[1])
    views.to_pickle(wv.CACHE_DIR / "views_dev.pkl")
    print(f"views {views.shape}, {client.requests_made} requests")


def run(log: bool, out: str | None) -> None:
    ud, panels, _ = load_inputs()
    m = pd.read_pickle(wv.CACHE_DIR / "mapping.pkl")
    views = pd.read_pickle(wv.CACHE_DIR / "views_dev.pkl").loc[:DEV[1]]
    sessions = panels.index
    abn_t = wv.abnormal_attention(views, sessions)
    # instrument panel: each instrument takes its article's signal
    mapped = m["title"].dropna()
    abn = pd.DataFrame({inst: abn_t[t] for inst, t in mapped.items() if t in abn_t.columns}, index=sessions)
    abn = abn.reindex(columns=panels.symbols)
    members = panels.universe.fillna(False).astype(bool)
    sig = abn.where(members)

    ever = members.columns[members.any()]
    cov_month = (sig.notna().sum(axis=1) / members.sum(axis=1).replace(0, np.nan)).resample("ME").last()
    coverage = {"instruments_ever_in_dev_universe": len(ever),
                "mapped": int(m["title"].notna().sum()), "by_source": m["source"].value_counts().to_dict(),
                "mapped_pct": float(m["title"].notna().mean()),
                "valid_signal_share_of_members_mean": float(cov_month.mean()),
                "valid_signal_share_by_year": cov_month.groupby(cov_month.index.year).mean().round(3).to_dict()}
    print(json.dumps(coverage, indent=1, default=str))

    weekly = _week_ends(sessions)
    q = sig.loc[weekly].rank(axis=1, pct=True)
    n_valid = sig.loc[weekly].notna().sum(axis=1)
    ok = n_valid >= 50
    top = (q > 0.8).where(ok, False)
    bot = (q <= 0.2).where(ok, False)
    w_top = top.astype(float).div(top.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    w_bot = bot.astype(float).div(bot.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    w_rev = tranche_weights(w_bot, 4)

    results = {"coverage": coverage, "trials": []}
    specs = [("XWIKI-1", "wiki_attention_cont", w_top, {"leg": "top quintile", "hold_weeks": 1}),
             ("XWIKI-2", "wiki_attention_rev", w_rev, {"leg": "bottom quintile", "hold_weeks": 4,
                                                      "tranches": 4})]
    for tid, name, w, p in specs:
        for bps, kind in ((5.0, "exploration"), (10.0, "stress")):
            r = evaluate_portfolio(name, {**p, "trial_id": tid, "prereg": PREREG, "signal": "abn_5d_vs_260_20"},
                                   w, panels, rebalance=weekly, slippage_bps=bps, kind=kind, log=log,
                                   universe="alpaca_top500_wiki_mapped",
                                   notes=f"{tid} Wikipedia attention (exploration track)")
            results["trials"].append({"id": tid, "kind": kind, "bps": bps, **r})
            print(tid, kind, bps, {k: r[k] for k in ("sharpe", "cagr", "max_dd", "psr_excess", "bench_sharpe")})

    # IC (monthly) + descriptive weekly quintile spreads
    ic = monthly_ic(sig, panels.close, members)
    fwd = {"1w": 1, "4w": 4}
    spreads = quintile_spreads(sig.loc[weekly], panels.close, weekly, fwd)
    results["ic"] = ic["summary"]
    results["ic_per_year"] = ic["per_year"]
    results["spreads"] = spreads
    print("IC", ic["summary"], ic["per_year"])
    print("spreads", spreads)
    log_ic_row("wiki_attention_ic", {"trial_id": "XWIKI-IC", "prereg": PREREG, "signal": "abn_5d_vs_260_20"},
               ic, log=log, universe="alpaca_top500_wiki_mapped",
               extra=f"Q5-Q1 1w {spreads['1w']['mean_bps']:.1f}bp t={spreads['1w']['t']:.2f}; "
                     f"4w {spreads['4w']['mean_bps']:.1f}bp t={spreads['4w']['t']:.2f}")
    if out:
        Path(out).write_text(json.dumps(results, indent=1, default=str))


def _week_ends(sessions: pd.DatetimeIndex) -> pd.DatetimeIndex:
    from alpha_bot.backtest.vector import rebalance_dates
    return rebalance_dates(sessions, "weekly")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fetch", "run"])
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    fetch() if a.step == "fetch" else run(a.log, a.out)


if __name__ == "__main__":
    main()
