"""Build (and cache) the point-in-time signal inputs for the strategy library, DEV period only.

  PYTHONPATH=src .venv/bin/python scripts/build_stock_inputs.py [--download-only]

Steps: universe (cached) → clip to DEV → instrument → CIK (Form 4 issuer CIKs, then SEC's
ticker map) → companyfacts + submissions (SIC) downloads into the shared EDGAR cache →
month-end fundamentals panel → signal panels (GP, accruals, issuance, SUE, insider) →
`~/alpha-bot/data/cache/stock_inputs_dev.pkl`.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest.research import clip_to_dev
from alpha_bot.data import edgar
from alpha_bot.data import stock_inputs as si
from alpha_bot.data.universe import load_universe, month_end_sessions

OUT = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download-only", action="store_true")
    a = ap.parse_args()
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    t0 = time.monotonic()
    ud = load_universe(500)
    panels, _ = clip_to_dev(ud.panels)
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    client = si.shared_client()
    trades = edgar.load_insider_trades(start_year=2015, end_year=2022, client=client)
    trades = trades[trades["filing_date"] <= pd.Timestamp("2022-12-31")]
    spans = si.instrument_spans(panels.close)
    tmap = edgar.ticker_map(client)
    cmap = si.resolve_ciks(spans, tmap, trades)
    print(cmap["source"].value_counts().to_dict())
    for inst in si.MANUAL_CIKS:
        if inst in cmap.index and cmap.at[inst, "source"] == "manual":
            j = client.cached(edgar.FACTS_URL.format(cik=si.MANUAL_CIKS[inst]),
                              f"companyfacts/CIK{si.MANUAL_CIKS[inst]:010d}.json")
            print(f"manual CIK {inst} -> {json.loads(j.read_text()).get('entityName')}")
    ciks = sorted({int(k) for k in cmap["cik"].dropna()})
    hist = sorted({x for k in ciks for x in edgar.cik_history(k)})
    missing = si.download_facts(hist, client)
    print(f"facts downloaded in {time.monotonic() - t0:.0f}s; {len(missing)} CIKs without facts")
    if a.download_only:
        si.fetch_sic(ciks, client)
        return

    me = month_end_sessions(panels.index)
    # month-ends from 2015-01 so 12-month lags exist at the first universe date (2016-03-31)
    dates = pd.DatetimeIndex(list(pd.date_range("2015-01-31", me[0] - pd.Timedelta(days=1), freq="BME")) + list(me))
    resolved = cmap.dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in resolved["cik"].items()}
    facts = {k: si.load_cik_facts(k, client) for k in ciks}
    facts = {k: f[f["filed"] <= pd.Timestamp("2022-12-31")] for k, f in facts.items()}   # DEV only
    print(f"facts parsed {time.monotonic() - t0:.0f}s")
    fund_cache = OUT.with_name("fundamentals_panel_dev.pkl")
    want = [k for k in ciks if len(facts[k])]
    fund = pd.read_pickle(fund_cache) if fund_cache.exists() else pd.DataFrame()
    have = set(fund.index.get_level_values("ticker")) if len(fund) else set()
    todo = [k for k in want if k not in have]
    if todo:
        fund = pd.concat([fund, edgar.fundamentals_panel(todo, dates, facts=facts)]).sort_index()
        fund.to_pickle(fund_cache)
    print(f"fundamentals panel {fund.shape} {time.monotonic() - t0:.0f}s")
    sic = si.fetch_sic(ciks, client)
    financial = {i for i, k in cik_of.items()
                 if sic.get(k) is not None and si.FINANCIAL_SIC[0] <= sic[k] <= si.FINANCIAL_SIC[1]}
    print(f"SIC done {time.monotonic() - t0:.0f}s; {len(financial)} financial instruments")
    sig = si.fundamental_signal_panels(fund, dates, cik_of, raw_close, panels.close, financial)
    print(f"fundamental signals {time.monotonic() - t0:.0f}s")
    ev = {k: si.sue_events(f[f["metric"] == "net_income"]) for k, f in facts.items()}
    sig["sue"] = si.sue_panel({i: ev[k] for i, k in cik_of.items()}, dates)
    print(f"SUE {time.monotonic() - t0:.0f}s")
    sig["insider"] = si.insider_panel(trades, {i: edgar.cik_history(k) for i, k in cik_of.items()}, dates)
    print(f"insider {time.monotonic() - t0:.0f}s")
    # restrict to the trading calendar's month-ends (strategies read these rows)
    sig = {k: v.loc[v.index >= me[0]] for k, v in sig.items()}
    meta = {"cik_map": cmap, "sic": sic, "financial": sorted(financial), "missing_facts": missing,
            "built": pd.Timestamp.now().isoformat()}
    pd.to_pickle({"signals": sig, "meta": meta}, OUT)
    for k, v in sig.items():
        m = panels.universe.reindex(v.index).fillna(False).astype(bool)
        cov = v.reindex(columns=m.columns).where(m).notna().sum(axis=1) / m.sum(axis=1)
        print(f"{k:22s} coverage of universe: mean {cov.mean():.2f}, min {cov.min():.2f}")
    print(f"saved {OUT} in {time.monotonic() - t0:.0f}s")


if __name__ == "__main__":
    main()
