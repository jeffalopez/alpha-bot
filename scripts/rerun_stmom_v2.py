"""R2-1 `stmom_top500_long` re-run ONCE on the survivorship-complete v2 top-500 universe (own-research audit
2026-11, follow-up (c); `research/audit/2026-11_own_research_audit.md` §1 row 9 and §5).

Frozen spec, unchanged from `research/prereg/round2_stmom.md` and `scripts/run_round2.py`: same strategy class and
params, DEV 2016–2022, 5 bps, 5% name cap, the same STMOM input builder (`build_stmom_inputs`), the same $5 /
-30% delisting haircut as R2-1 and A1-on-v2. The only change is the universe input: `load_universe(500, tag="v2")`
(EDGAR dead tickers added as candidates). CIKs and financial (SIC 6000–6999) flags come from the standard
resolver output of the same 2026-10-30 bar snapshot (`explore/smallmid/inputs.pkl`, `stock_inputs.resolve_ciks`;
it agrees with the v1 map on every common name), so the dead names get share counts too.

Logged as ONE `kind="rerun"` row (not a trial: no new hypothesis, no parameter, no selection; it corrects an
input). Saves daily returns. Never touches the holdout (`run_dev` clips to DEV; filings > 2022 are dropped).

    PYTHONPATH=src .venv/bin/python scripts/rerun_stmom_v2.py [--no-log]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.backtest.validation import load_returns, speed_limit_from_returns
from alpha_bot.data import edgar, riskfree
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.stock_inputs import base_ticker
from alpha_bot.data.universe import load_universe, month_end_sessions
from alpha_bot.reports.metrics import sharpe_ratio
from alpha_bot.strategies.round2 import StmomTop500Long, build_stmom_inputs, share_events

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
CIK_SOURCE = CACHE / "explore" / "smallmid" / "inputs.pkl"   # resolve_ciks on the same 2026-10-30 snapshot
V1_RERUN_HASH = "b4bb6ae03bf47f46"   # registry rerun of R2-1 on v1 (identical spec, saved returns)


def stock_data_v2():
    """`run_round2.stock_data` with the v2 universe and the v2-complete CIK map."""
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    panels, delist = apply_delisting_haircut(panels, raw_close)
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    bulk = BulkBars(cache_dir=CACHE, log=lambda m: None)
    bases = sorted({base_ticker(s) for s in panels.symbols})
    raw = bulk.fetch(bases, ALPACA_HISTORY_START, R.DEV[1].date(), adjustment="raw")
    rv = {}
    for s in panels.symbols:
        b = raw.get(base_ticker(s))
        if b is None or b.empty:
            continue
        v = b["volume"].reindex(panels.index)
        rv[s] = v.where(raw_close[s].reindex(panels.index).notna()) if s in raw_close.columns else v
    raw_vol = pd.DataFrame(rv, index=panels.index)
    meta = pd.read_pickle(CIK_SOURCE)["meta"]
    cmap = meta["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items() if i in panels.symbols}
    financial = set(meta["financial"]) & set(panels.symbols)
    by_cik: dict[int, pd.DataFrame] = {}
    for k in sorted(set(cik_of.values())):
        js = [json.loads(p.read_text()) for c in edgar.cik_history(k)
              if (p := CACHE / "edgar" / "companyfacts" / f"CIK{c:010d}.json").exists()]
        ev = share_events(js)
        by_cik[k] = ev[ev["filed"] <= R.DEV[1]]           # DEV only: nothing filed after 2022
    events = {i: by_cik[k] for i, k in cik_of.items()}
    dates = month_end_sessions(panels.index)
    f, stats = build_stmom_inputs(panels, raw_close.reindex(panels.index), raw_vol, events, financial, dates)
    m = ud.membership.loc[: R.DEV[1]]
    info = {"members_ever_dev": int(m.any().sum()), "with_cik": len(set(m.columns[m.any()]) & set(cik_of)),
            "delist_haircuts": int((delist["reason"] != "").sum()), "shares_used": stats.get("used")}
    return panels, f, uni, info


def held_dead_names(weights: pd.DataFrame, v1_symbols: set[str]) -> list[str]:
    held = weights.columns[(weights.fillna(0) > 0).any()]
    return sorted(set(held) - v1_symbols)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-log", action="store_true", help="dry run: print only, no registry row")
    a = ap.parse_args()
    stocks, finp, uni, info = stock_data_v2()
    print("inputs:", info)
    strat = StmomTop500Long()
    r = R.run_dev(strat, stocks, fundamentals=finp, slippage_bps=5.0, max_weight=0.05, kind="rerun", universe=uni,
                  log=not a.no_log,
                  notes="rerun of pre-registered trial R2-1 (identical frozen spec, DEV @5 bps) on the v2 "
                        "survivorship-complete top-500 universe (own-research audit 2026-11 follow-up c); not a trial")
    ret, bench = r.returns, r.bench_equity.pct_change().reindex(r.returns.index)
    rf = riskfree.tbill_returns(ret.index, download=False)
    v1 = load_returns(V1_RERUN_HASH)
    common = ret.index.intersection(v1.index)
    w = strat.weights(stocks, finp)
    v1_syms = set(load_universe(500).panels.symbols)
    sl = speed_limit_from_returns(ret, r.result.annual_turnover, cost_bps=10.0, bench=bench, basis="excess")
    m, bm = r.metrics, r.bench_metrics
    ex = (ret - bench).dropna()
    sk, ku = R.return_moments(ex)
    psr_ex = R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku)
    out = {
        "window": f"{ret.index[0].date()} → {ret.index[-1].date()}", "n_obs": len(ret),
        "sharpe": m.sharpe, "sharpe_excess_tbill": sharpe_ratio(ret, rf) if rf is not None else None,
        "cagr": m.cagr, "max_dd": m.max_drawdown, "vol": m.volatility, "turnover": r.result.annual_turnover,
        "spy_sharpe": bm.sharpe,
        "spy_sharpe_excess_tbill": sharpe_ratio(bench.dropna(), rf) if rf is not None else None,
        "spy_cagr": bm.cagr, "psr_excess_vs_spy": psr_ex,
        "corr_with_v1_rerun": float(np.corrcoef(ret.loc[common], v1["ret"].loc[common])[0, 1]),
        "v1_rerun_sharpe_same_days": R.sharpe_per_period(v1["ret"].loc[common]) * np.sqrt(R.TRADING_DAYS),
        "dead_names_ever_held": held_dead_names(w, v1_syms),
        "speed_limit_10bps_excess": str(sl),
        "returns_hash": (r.trial or {}).get("returns_hash"),
    }
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
