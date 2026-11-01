"""Run the pre-registered round-2 confirmation trials ONCE and log every run.

  PYTHONPATH=src .venv/bin/python scripts/run_round2.py --out /path/results.pkl [--check-only]

R2-1 `stmom_top500_long` (research/prereg/round2_stmom.md): DEV at 5 bps (kind=dev), stress
at 10 and 20 bps (kind=stress); 2019–2022 reported from the DEV run (not a new trial).
R2-2 `spy_vixtarget` (research/prereg/round2_vixtarget.md): DEV at 5 bps (kind=dev) and
PRE_DEV 1993–2015 (kind=robustness_predev) on the same window as B1's logged pre-DEV gate
rows, which are reused for the head-to-head after an unlogged reproduction check.

`--check-only` builds the inputs and reproduces B1 without logging anything (no R2 backtest).
Run with logging exactly once (2026-10-31): re-running adds trials to the registry.
Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.backtest.periods import PRE_DEV, run_predev
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import edgar
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.longhist import load_long_history, long_panels
from alpha_bot.data.stock_inputs import base_ticker, repair_unadjusted_splits
from alpha_bot.data.universe import load_universe, month_end_sessions
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round2 import SpyVixTarget, StmomTop500Long, build_stmom_inputs, share_events

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
FIELDS = ("open", "high", "low", "close", "volume")
B1_PREDEV_START = pd.Timestamp("1993-03-01")    # start of B1's logged robustness_predev rows


def excess_psr(ret: pd.Series, bench_eq: pd.Series) -> float:
    b = bench_eq.pct_change().reindex(ret.index)
    ex = (ret - b).dropna()
    sk, ku = R.return_moments(ex)
    return R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku)


def summarize(run, label: str) -> dict:
    m, bm = run.metrics, run.bench_metrics
    py = R.per_year_metrics(run.equity, run.bench_equity)
    return {"label": label, "strategy": run.strategy, "params": run.params,
            "start": str(run.equity.index[0].date()), "end": str(run.equity.index[-1].date()),
            "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown, "beta": m.beta,
            "alpha": m.alpha, "turnover": run.result.annual_turnover, "costs": run.result.total_costs,
            "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe, "spy_dd": bm.max_drawdown, "psr": run.psr,
            "psr_excess": excess_psr(run.equity.pct_change().dropna(), run.bench_equity),
            "per_year": {int(y): (float(r["return"]), float(r["bench_return"])) for y, r in py.iterrows()},
            "sr_pp": R.sharpe_per_period(run.equity.pct_change().dropna()),
            "n_obs": len(run.equity) - 1, "moments": R.return_moments(run.equity.pct_change().dropna())}


def subperiod(run, a: str, b: str) -> dict:
    eq, beq = run.equity.loc[a:b], run.bench_equity.loc[a:b]
    m, bm = compute_metrics(eq, beq), compute_metrics(beq)
    return {"start": str(eq.index[0].date()), "end": str(eq.index[-1].date()), "cagr": m.cagr, "sharpe": m.sharpe,
            "max_dd": m.max_drawdown, "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe, "spy_dd": bm.max_drawdown,
            "psr_excess": excess_psr(eq.pct_change().dropna(), beq)}


def dsr_all(s: dict) -> tuple[float, int, float]:
    t = R.load_trials()
    sr = pd.to_numeric(t["sharpe"], errors="coerce").dropna() / math.sqrt(R.TRADING_DAYS)
    n, var = len(t), float(sr.var())
    sk, ku = s["moments"]
    return R.deflated_sharpe(s["sr_pp"], s["n_obs"], n, var, sk, ku), n, var


# ---------------------------------------------------------------- data
def stock_data():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    panels, delist = apply_delisting_haircut(panels, raw_close)
    uni = f"alpaca_top500_mdv60_px5_{ud.info.get('end', '')}+haircut30"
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
    inputs = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")
    cmap = inputs["meta"]["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items()}
    financial = set(inputs["meta"]["financial"])
    by_cik: dict[int, pd.DataFrame] = {}
    for k in sorted(set(cik_of.values())):
        js = [json.loads(p.read_text()) for c in edgar.cik_history(k)
              if (p := CACHE / "edgar" / "companyfacts" / f"CIK{c:010d}.json").exists()]
        ev = share_events(js)
        by_cik[k] = ev[ev["filed"] <= R.DEV[1]]           # DEV only: nothing filed after 2022
    events = {i: by_cik[k] for i, k in cik_of.items() if i in panels.symbols}
    dates = month_end_sessions(panels.index)
    f, stats = build_stmom_inputs(panels, raw_close.reindex(panels.index), raw_vol, events, financial, dates)
    return panels, f, delist, uni, stats


def spy_dev_panels(index: pd.DatetimeIndex, spy: pd.DataFrame) -> Panels:
    bulk = BulkBars(cache_dir=CACHE, log=lambda m: None)
    bil = bulk.fetch(["BIL"], ALPACA_HISTORY_START, R.DEV[1].date(), adjustment="all")["BIL"]
    bil, fix = repair_unadjusted_splits(bil[bil["volume"] > 0])
    print(f"BIL split repairs: {fix}")
    bil = bil.reindex(index)
    vix = load_long_history(["VIX"], end=R.DEV[1])["VIX"].reindex(index)
    print(f"VIX DEV rows missing on SPY sessions: {int(vix['close'].isna().sum())}")
    frames = {"SPY": spy, "BIL": bil, "VIX": vix}
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in FIELDS}, benchmark=spy,
                  meta={"calendar": index})


def coverage(panels: Panels, f: dict) -> dict:
    me = f["shares"].index
    uni = panels.universe.reindex(me).fillna(False).astype(bool)
    nf = f["non_financial"].reindex(me).astype(bool)
    has = f["shares"].notna() & f["mcap"].notna()
    elig = uni & nf
    cov = (has & elig).sum(axis=1) / elig.sum(axis=1)
    return {"nonfin_members_mean": float(elig.sum(axis=1).mean()), "with_shares_mean": float(cov.mean()),
            "with_shares_min": float(cov[cov.index >= "2016-03-31"].min())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    out: dict = {"runs": {}, "sub": {}, "checks": {}}

    stocks, finp, delist, uni, stats = stock_data()
    out["checks"]["stmom_coverage"] = coverage(stocks, finp)
    out["checks"]["share_cleaning"] = {k: (v if not isinstance(v, list) else {"n": len(v), "names": sorted(
        {x[0] for x in v})}) for k, v in stats.items()}
    print("share cleaning:", out["checks"]["share_cleaning"])
    print("STMOM input coverage:", out["checks"]["stmom_coverage"])
    spy_p = spy_dev_panels(stocks.index, stocks.benchmark)
    pre = long_panels(["SPY", "CASH", "VIX"], end=PRE_DEV[1])

    # B1 reproduction (unlogged) to decide whether the registry rows can be reused
    b1_dev = R.run_dev(SpyVolTarget(), spy_p.select(["SPY", "BIL"]), log=False)
    b1_pre = run_predev(SpyVolTarget(cash_symbol="CASH"), pre.select(["SPY", "CASH"]), log=False)
    b1_pre10 = run_predev(SpyVolTarget(cash_symbol="CASH"), pre.select(["SPY", "CASH"]), slippage_bps=10.0, log=False)
    out["checks"]["b1_repro"] = {k: summarize(r, k) for k, r in
                                 (("B1_dev", b1_dev), ("B1_predev", b1_pre), ("B1_predev10", b1_pre10))}
    for k, s in out["checks"]["b1_repro"].items():
        print(f"repro {k}: {s['start']}→{s['end']} Sharpe {s['sharpe']:.4f} CAGR {s['cagr']:.5f} "
              f"turnover {s['turnover']:.3f}")
    if a.check_only:
        pd.to_pickle(out, a.out)
        return

    # ---- R2-1
    note = "pre-registered trial R2-1 (research/prereg/round2_stmom.md)"
    for slip, kind in ((5.0, "dev"), (10.0, "stress"), (20.0, "stress")):
        r = R.run_dev(StmomTop500Long(), stocks, fundamentals=finp, slippage_bps=slip, max_weight=0.05, kind=kind,
                      universe=uni, notes=note + ("" if kind == "dev" else "; cost stress"))
        key = f"R2-1@{slip:g}"
        out["runs"][key] = summarize(r, key)
        if slip == 5.0:
            out["sub"]["R2-1 2019-2022"] = subperiod(r, "2019-01-01", "2022-12-31")
            out["sub"]["R2-1 2016-2018"] = subperiod(r, "2016-01-01", "2018-12-31")
            w = r.result.weights
            held = (w > 0).sum(axis=1)
            out["checks"]["stmom_names_held"] = {"mean": float(held[held > 0].mean()), "min": int(held[held > 0].min()),
                                                 "max": int(held.max())}
        print(f"{key}: Sharpe {r.metrics.sharpe:.3f} CAGR {r.metrics.cagr:.2%} SPY {r.bench_metrics.sharpe:.3f}")

    # ---- R2-2
    note = "pre-registered trial R2-2 (research/prereg/round2_vixtarget.md)"
    r = R.run_dev(SpyVixTarget(), spy_p, kind="dev", universe="SPY+BIL+VIX(FRED VIXCLS)", notes=note)
    out["runs"]["R2-2 dev"] = summarize(r, "R2-2 dev")
    print(f"R2-2 dev: Sharpe {r.metrics.sharpe:.3f} turnover {r.result.annual_turnover:.2f}")
    r = run_predev(SpyVixTarget(cash_symbol="CASH"), pre, start=B1_PREDEV_START,
                   universe="longhist_yahoo_SPY+CASH(DTB3)+VIX(FRED VIXCLS)",
                   notes=note + "; PRE_DEV window aligned to B1's logged gate rows (start 1993-03-01)")
    out["runs"]["R2-2 predev"] = summarize(r, "R2-2 predev")
    print(f"R2-2 predev: Sharpe {r.metrics.sharpe:.3f} turnover {r.result.annual_turnover:.2f}")

    for s in out["runs"].values():
        s["dsr_all"], s["n_all"], s["sr_var"] = dsr_all(s)
    pd.to_pickle(out, a.out)
    print(json.dumps({k: {kk: v[kk] for kk in ("start", "end", "sharpe", "cagr", "max_dd", "turnover", "spy_sharpe",
                                                "psr", "psr_excess", "dsr_all", "n_all")}
                      for k, v in out["runs"].items()}, indent=1, default=str))
    print(json.dumps(out["sub"], indent=1, default=str))
    print(json.dumps({k: v for k, v in out["checks"].items() if k != "b1_repro"}, indent=1, default=str))


if __name__ == "__main__":
    main()
