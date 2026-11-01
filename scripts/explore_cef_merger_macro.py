"""Exploration trials X-CEF, X-MA, X-MM (research/prereg/explore_cef_merger_macro.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_cef_merger_macro.py merger-data
  PYTHONPATH=src .venv/bin/python scripts/explore_cef_merger_macro.py cef-data
  PYTHONPATH=src .venv/bin/python scripts/explore_cef_merger_macro.py run [--log] --out results.pkl

Data stages download and cache (EDGAR ≤ 5 req/s, Alpaca bulk bars, Yahoo NAV at ~1 req/s) under
`~/alpha-bot/data/cache/explore/`; they compute no returns. `run --log` runs every pre-registered
backtest once and logs it (kind exploration / stress / robustness_predev). Never touches 2023+.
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
from alpha_bot.backtest.periods import PRE_DEV, run_predev
from alpha_bot.backtest.vector import Panels, backtest_panels
from alpha_bot.data import cef as C
from alpha_bot.data import edgar_search as es
from alpha_bot.data import macro_predictors as M
from alpha_bot.data import merger_deals as MD
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.delisted import load_table
from alpha_bot.data.edgar import EdgarClient
from alpha_bot.data.longhist import load_long_history, long_panels
from alpha_bot.data.stock_inputs import repair_unadjusted_splits
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.explore_special import CefDiscountZ, CefEqualWeight, MergerArbCash, SpyVolTargetMacro
from alpha_bot.strategies.library import SpyVolTarget

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
EXPLORE = CACHE / "explore"
FIELDS = ("open", "high", "low", "close", "volume")
DEV_END = R.DEV[1]
B1_PREDEV_START = pd.Timestamp("1993-03-01")
CRASHES = {"2018Q4": ("2018-10-01", "2018-12-31"), "2020-03": ("2020-02-19", "2020-03-31")}
PREREG = "research/prereg/explore_cef_merger_macro.md"
RERUN: set[str] = set()   # keys logged by an earlier crashed run: DEV → kind="rerun", PRE_DEV not re-logged


def bulk() -> BulkBars:
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    return BulkBars(cache_dir=CACHE, log=lambda m: None)


def fetch_bars(symbols: list[str], adjustment: str) -> dict[str, pd.DataFrame]:
    return bulk().fetch(sorted(set(symbols)), ALPACA_HISTORY_START, DEV_END.date(), adjustment=adjustment)


# ============================================================== merger data
def merger_data() -> None:
    out = EXPLORE / "merger"
    out.mkdir(parents=True, exist_ok=True)
    hits_p = out / "hits.pkl"
    hits = pd.read_pickle(hits_p) if hits_p.exists() else MD.collect_hits("2015-06-01", "2022-12-31")
    hits.to_pickle(hits_p)
    print(f"FTS hits: {len(hits)} documents, {hits['adsh'].nunique()} filings")
    filings = MD.parse_filings(hits)
    filings.to_pickle(out / "filings.pkl")
    print("parse reasons:", filings["reason"].value_counts().to_dict())
    table = MD.with_active_bar_symbols(load_table())   # keep still-listed targets (broken deals)
    ok = filings[filings["price"].notna()]
    syms = set()
    for _, f in ok.iterrows():
        for cik in f["ciks"]:
            r = MD.ticker_on(table, cik, pd.Timestamp(f["file_date"]))
            if r is not None:
                syms.add(r["bar_symbol"])
    print(f"candidate bar symbols: {len(syms)}")
    raw = fetch_bars(sorted(syms), "raw")
    fetch_bars(sorted(syms), "all")
    facts_cache: dict[int, dict | None] = {}

    def shares(cik: int, day: pd.Timestamp) -> float | None:
        if cik not in facts_cache:
            facts_cache[cik] = MD.load_facts_json(cik)
        js = facts_cache[cik]
        return MD.shares_outstanding(js, day) if js else None

    deals, events = MD.build_deals(filings, table, lambda s: raw.get(s, pd.DataFrame()), shares)
    deals.to_pickle(out / "deals.pkl")
    events.to_pickle(out / "events.pkl")
    print("event verdicts:", events["verdict"].value_counts().to_dict())
    print(f"deals: {len(deals)}; by entry year: {deals['entry'].dt.year.value_counts().sort_index().to_dict()}")


# ============================================================== CEF data
def cef_data() -> None:
    out = EXPLORE / "cef"
    out.mkdir(parents=True, exist_ok=True)
    # 2 req/s: the merger stage may run concurrently at ≤ 5 req/s in total with it (it fetches ~1 doc/s)
    es._client = EdgarClient(cache_dir=es.CACHE_DIR, max_rps=2.0)
    funds = C.cef_candidates(load_table())
    funds.to_pickle(out / "funds.pkl")
    print(f"CEF candidate listings: {len(funds)}; non-muni {int((~funds['muni']).sum())}")
    syms = sorted(funds["bar_symbol"].unique())
    fetch_bars(syms, "split")
    fetch_bars(syms, "all")
    nav = C.fetch_navs(sorted(funds["ticker"].unique()))
    print(f"NAV series found: {sum(1 for v in nav.values() if v is not None and len(v))} of {len(nav)}")


def cef_inputs() -> tuple[Panels, dict, dict]:
    funds = pd.read_pickle(EXPLORE / "cef" / "funds.pkl")
    syms = sorted(funds["bar_symbol"].unique())
    raw = fetch_bars(syms, "split")
    adj = fetch_bars(syms, "all")
    nav = C.fetch_navs(sorted(funds["ticker"].unique()))
    spy = fetch_bars(["SPY", "BIL"], "all")
    return C.build_cef_inputs(funds, raw, adj, nav, spy["SPY"], spy["BIL"])


# ============================================================== helpers
def excess_psr(ret: pd.Series, bench_ret: pd.Series) -> float:
    ex = (ret - bench_ret.reindex(ret.index)).dropna()
    sk, ku = R.return_moments(ex)
    return R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku)


def summary(eq: pd.Series, bench_eq: pd.Series | None = None) -> dict:
    m = compute_metrics(eq, bench_eq)
    return {"start": str(eq.index[0].date()), "end": str(eq.index[-1].date()), "cagr": m.cagr, "sharpe": m.sharpe,
            "vol": m.volatility, "max_dd": m.max_drawdown, "total": m.total_return}


def window_return(eq: pd.Series, a: str, b: str) -> float:
    e = eq.loc[:b]
    before = e.loc[:pd.Timestamp(a) - pd.Timedelta(days=1)]
    start = before.iloc[-1] if len(before) else e.loc[a:].iloc[0]
    return float(e.iloc[-1] / start - 1)


def equity_of(weights: pd.DataFrame, panels: Panels, start, slip: float, rebalance) -> tuple[pd.Series, object]:
    res = backtest_panels(weights, panels, start=start, slippage_bps=slip, band=0.002, rebalance=rebalance)
    return res.equity, res


def log_custom(name: str, params: dict, kind: str, eq: pd.Series, beq: pd.Series, res, slip: float, universe: str,
               notes: str, log: bool) -> dict | None:
    m, bm = compute_metrics(eq, beq), compute_metrics(beq)
    row = R._metrics_row(name, params, kind, eq, beq, m, bm, res, slip, universe, notes)
    if not log:
        return row
    rets = pd.DataFrame({"ret": eq.pct_change(), "bench": beq.pct_change()}).dropna()
    return R.log_trial(row, returns=rets)


# ============================================================== A) CEF
def run_cef(log: bool, out: dict) -> None:
    panels, f, cov = cef_inputs()
    out["cef_coverage"] = cov
    print("CEF NAV coverage:", json.dumps(cov, default=str))
    if cov["eligible_nav_coverage"] < 0.90:
        out["cef_verdict"] = "STOP: NAV coverage gate failed (< 90% of eligible fund-months)"
        print(out["cef_verdict"])
        return
    note = f"exploration X-CEF ({PREREG})"
    uni = "edgar_ncsr_ceflist+alpaca_bars+yahoo_nav_X{T}X"
    runs = {}
    grid = [("base", {}), ("lb189", {"lookback": 189}), ("lb315", {"lookback": 315}), ("n8", {"top_n": 8}),
            ("n12", {"top_n": 12}), ("adv075", {"adv_min": 0.75e6}), ("adv125", {"adv_min": 1.25e6})]
    for key, p in grid:
        r = R.run_dev(CefDiscountZ(**p), panels, fundamentals=f, kind="exploration", universe=uni, notes=note,
                      log=log, benchmark_total_return=True)
        runs[key] = r
    for slip in (10.0, 20.0):
        runs[f"base@{slip:g}"] = R.run_dev(CefDiscountZ(), panels, fundamentals=f, slippage_bps=slip, kind="stress",
                                           universe=uni, notes=note + "; cost stress", log=log)
    ew = {s: R.run_dev(CefEqualWeight(), panels, fundamentals=f, slippage_bps=s,
                       kind="exploration" if s == 5 else "stress", universe=uni,
                       notes=note + "; EW universe benchmark", log=log) for s in (5.0, 20.0)}
    res = {}
    ew_ret = ew[5.0].returns
    for k, r in runs.items():
        e = ew[20.0] if k == "base@20" else ew[5.0]
        res[k] = {**summary(r.equity, r.bench_equity), "turnover": r.result.annual_turnover,
                  "psr_vs_ew": excess_psr(r.returns, e.returns),
                  "psr_vs_spy": excess_psr(r.returns, r.bench_equity.pct_change()),
                  "spy": summary(r.bench_equity), "per_year": per_year(r.equity, ew[5.0].equity)}
    res["EW"] = {**summary(ew[5.0].equity), "turnover": ew[5.0].result.annual_turnover,
                 "psr_vs_spy": excess_psr(ew_ret, ew[5.0].bench_equity.pct_change())}
    res["EW@20"] = summary(ew[20.0].equity)
    held = (runs["base"].result.weights > 0).sum(axis=1)
    res["names_held"] = {"mean": float(held[held > 0].mean()), "min": int(held[held > 0].min())}
    out["cef"] = res
    base, neigh = res["base"], [res[k] for k, _ in grid[1:]]
    passed = (base["psr_vs_ew"] >= 0.80 and all(n["psr_vs_ew"] >= 0.70 for n in neigh)
              and res["base@20"]["sharpe"] > res["EW@20"]["sharpe"])
    out["cef_verdict"] = "PASS (exploration)" if passed else "FAIL"


def per_year(eq: pd.Series, beq: pd.Series) -> dict:
    py = R.per_year_metrics(eq, beq)
    return {int(y): (round(float(r["return"]), 4), round(float(r["bench_return"]), 4)) for y, r in py.iterrows()}


# ============================================================== B) merger arb
def merger_inputs() -> tuple[Panels, dict, pd.DataFrame]:
    deals = pd.read_pickle(EXPLORE / "merger" / "deals.pkl")
    syms = sorted(deals["bar_symbol"].unique())
    raw = fetch_bars(syms, "raw")
    adj = fetch_bars(syms, "all")
    base = fetch_bars(["SPY", "BIL"], "all")
    spy = base["SPY"][base["SPY"]["volume"] > 0]
    bil, _ = repair_unadjusted_splits(base["BIL"][base["BIL"]["volume"] > 0])
    idx = spy.loc[:DEV_END].index
    cols, rawc = {}, {}
    for _, d in deals.iterrows():
        a = adj.get(d["bar_symbol"])
        rr = raw.get(d["bar_symbol"])
        if a is None or a.empty:
            continue
        a = a[(a.index >= d["seg_start"]) & (a.index <= d["seg_end"]) & (a["volume"] > 0)]
        rr = rr[(rr.index >= d["seg_start"]) & (rr.index <= d["seg_end"]) & (rr["volume"] > 0)]
        cols[d["instrument"]] = a.reindex(idx)
        rawc[d["instrument"]] = rr["close"].reindex(idx)
    deals = deals[deals["instrument"].isin(cols)].reset_index(drop=True)
    frames = {**cols, "BIL": bil.reindex(idx)}
    panels = Panels(**{fld: pd.DataFrame({s: d[fld] for s, d in frames.items()}, index=idx) for fld in FIELDS},
                    benchmark=spy.reindex(idx), meta={"calendar": idx, "benchmark_source": "alpaca"})
    dp = MD.deal_panels(deals, idx)
    tbill = tbill_rate(idx)
    f = {"deal_price": dp["deal_price"], "announce_day": dp["announce_day"],
         "raw_close": pd.DataFrame(rawc, index=idx), "tbill": tbill}
    return panels, f, deals


def tbill_rate(idx: pd.DatetimeIndex) -> pd.Series:
    """FRED DTB3 (annual, decimal) known at t: the previous day's print, forward-filled."""
    from alpha_bot.data.longhist import _Cache

    dtb3 = _Cache(None, None, False, None).fred("DTB3").loc[:DEV_END] / 100.0
    return dtb3.reindex(dtb3.index.union(idx)).ffill().reindex(idx).shift(1)


def run_merger(log: bool, out: dict) -> None:
    panels, f, deals = merger_inputs()
    out["merger_deals"] = {"n": len(deals), "by_year": deals["entry"].dt.year.value_counts().sort_index().to_dict(),
                           "median_mcap": float(deals["mcap"].median())}
    note = f"exploration X-MA ({PREREG})"
    uni = f"edgar_fts_cash_deals_n{len(deals)}+BIL"
    grid = [("base", {}), ("prem15", {"premium": 0.015}), ("prem25", {"premium": 0.025}), ("cap1125", {"cap": 0.1125}),
            ("cap1875", {"cap": 0.1875}), ("h90", {"horizon_days": 90}), ("h150", {"horizon_days": 150})]
    runs = {}
    for key, p in grid:
        runs[key] = R.run_dev(MergerArbCash(**p), panels, fundamentals=f, kind="exploration", universe=uni, notes=note,
                              log=log, start=R.DEV[0])
    for slip in (10.0, 20.0):
        runs[f"base@{slip:g}"] = R.run_dev(MergerArbCash(), panels, fundamentals=f, slippage_bps=slip, kind="stress",
                                           universe=uni, notes=note + "; cost stress", log=log, start=R.DEV[0])
    bil = panels.close["BIL"]
    res = {}
    for k, r in runs.items():
        b = bil.reindex(r.equity.index)
        b_eq = b / b.iloc[0]
        w = r.result.weights.drop(columns=["BIL"])
        res[k] = {**summary(r.equity, r.bench_equity), "turnover": r.result.annual_turnover,
                  "psr_vs_bil": excess_psr(r.returns, b.pct_change()),
                  "excess_cagr_vs_bil": (1 + summary(r.equity)["cagr"]) / (1 + summary(b_eq)["cagr"]) - 1,
                  "beta_spy": compute_metrics(r.equity, r.bench_equity).beta,
                  "avg_deal_weight": float(w.sum(axis=1).mean()), "avg_deals_held": float((w > 0).sum(axis=1).mean()),
                  "crash": {c: {"strategy": window_return(r.equity, a, z), "bil": window_return(b_eq, a, z),
                                "spy": window_return(r.bench_equity, a, z)} for c, (a, z) in CRASHES.items()},
                  "per_year": per_year(r.equity, b_eq)}
    r0 = runs["base"]
    b = bil.reindex(r0.equity.index)
    res["BIL"] = summary(b / b.iloc[0])
    res["SPY"] = summary(r0.bench_equity)
    out["merger"] = res
    base = res["base"]
    neigh = [res[k] for k, _ in grid[1:]]
    passed = (base["psr_vs_bil"] >= 0.80 and all(n["psr_vs_bil"] >= 0.70 for n in neigh) and base["max_dd"] >= -0.10
              and all(v["strategy"] >= -0.05 for v in base["crash"].values()))
    out["merger_verdict"] = "PASS (exploration)" if passed else "FAIL"


# ============================================================== C) macro modifier
def macro_counts(index: pd.DatetimeIndex) -> tuple[pd.Series, pd.DataFrame]:
    gwz = M.load_gwz()
    lh = load_long_history(["VIX", "SPY"], end=DEV_END, extend=True)
    table = M.signal_table(gwz, lh["VIX"]["close"], lh["SPY"]["close"], start="1990-01", end="2022-12")
    return M.daily_count(table, index), table


def run_macro(log: bool, out: dict) -> None:
    note = f"exploration X-MM ({PREREG})"
    # PRE_DEV panels (same as B1's logged gate rows)
    pre = long_panels(["SPY", "CASH"], end=PRE_DEV[1])
    cnt_pre, table = macro_counts(pre.index)
    out["macro_table"] = table
    pre = add_series(pre, "MACRO", cnt_pre)
    # DEV panels: Alpaca SPY + BIL
    base = fetch_bars(["SPY", "BIL"], "all")
    spy = base["SPY"][base["SPY"]["volume"] > 0].loc[:DEV_END]
    bil, _ = repair_unadjusted_splits(base["BIL"][base["BIL"]["volume"] > 0])
    idx = spy.index
    dev = Panels(**{fld: pd.DataFrame({"SPY": spy[fld], "BIL": bil[fld].reindex(idx)}) for fld in FIELDS},
                 benchmark=spy, meta={"calendar": idx, "benchmark_source": "alpaca"})
    cnt_dev, _ = macro_counts(idx)
    dev = add_series(dev, "MACRO", cnt_dev)
    b1_dev = R.run_dev(SpyVolTarget(), dev.select(["SPY", "BIL"]), log=False)
    b1_pre = run_predev(SpyVolTarget(cash_symbol="CASH"), pre.select(["SPY", "CASH"]), start=B1_PREDEV_START, log=False)
    res = {"B1_dev": {**summary(b1_dev.equity), "turnover": b1_dev.result.annual_turnover},
           "B1_pre": {**summary(b1_pre.equity), "turnover": b1_pre.result.annual_turnover},
           "SPY_dev": summary(b1_dev.bench_equity), "SPY_pre": summary(b1_pre.bench_equity)}
    grid = [("base", {}), ("thr2", {"threshold": 2}), ("thr4", {"threshold": 4}), ("s0375", {"scale": 0.375}),
            ("s0625", {"scale": 0.625})]
    for key, p in grid:
        kd = "rerun" if key in RERUN else "exploration"
        rd = R.run_dev(SpyVolTargetMacro(**p), dev, kind=kd, universe="SPY+BIL+MACRO(GWZ+VRP)",
                       notes=note, log=log)
        rp = run_predev(SpyVolTargetMacro(cash_symbol="CASH", **p), pre, start=B1_PREDEV_START,
                        universe="longhist_SPY+CASH+MACRO(GWZ+VRP)", notes=note, log=log and key not in RERUN)
        res[key] = {"dev": {**summary(rd.equity), "turnover": rd.result.annual_turnover,
                            "psr_vs_b1": excess_psr(rd.returns, b1_dev.returns),
                            "frac_scaled": float((rd.result.weights["SPY"] < b1_dev.result.weights["SPY"].reindex(
                                rd.result.weights.index) - 0.05).mean())},
                    "pre": {**summary(rp.equity), "turnover": rp.result.annual_turnover,
                            "psr_vs_b1": excess_psr(rp.result.returns, b1_pre.result.returns)}}
    me = table.loc["1993-03":"2022-12"]
    res["bearish_freq"] = {c: float(me[c].mean()) for c in M.SIGNALS}
    res["count_ge3_freq_pre"] = float((me.loc[:"2015-12", "count"] >= 3).mean())
    res["count_ge3_freq_dev"] = float((me.loc["2016-01":, "count"] >= 3).mean())
    out["macro"] = res

    def beats(k):
        x = res[k]
        return all(x[w]["sharpe"] > res[f"B1_{w}"]["sharpe"] for w in ("dev", "pre"))
    # "no worse" with a 1e-9 float tolerance: on DEV both drawdowns are the same 2020 trough (diff 1e-16)
    base_ok = beats("base") and all(res["base"][w]["max_dd"] >= res[f"B1_{w}"]["max_dd"] - 1e-9 for w in ("dev", "pre"))
    neigh_ok = sum(all(res[k][w]["sharpe"] >= res[f"B1_{w}"]["sharpe"] for w in ("dev", "pre")) for k, _ in grid[1:])
    out["macro_verdict"] = "PASS (exploration)" if base_ok and neigh_ok >= 3 else "FAIL"


def add_series(p: Panels, name: str, s: pd.Series) -> Panels:
    s = s.reindex(p.index)
    def add(df):
        return df.assign(**{name: s})
    return Panels(open=add(p.open), high=add(p.high), low=add(p.low), close=add(p.close),
                  volume=add(p.volume).assign(**{name: np.nan}), universe=p.universe, benchmark=p.benchmark,
                  meta=dict(p.meta))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["merger-data", "cef-data", "run"])
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--only", choices=["cef", "merger", "macro"])
    ap.add_argument("--rerun", default="", help="comma-separated grid keys already logged")
    a = ap.parse_args()
    RERUN.update(k for k in a.rerun.split(",") if k)
    if a.stage == "merger-data":
        return merger_data()
    if a.stage == "cef-data":
        return cef_data()
    out: dict = {}
    parts = [a.only] if a.only else ["macro", "merger", "cef"]
    for part in parts:
        {"cef": run_cef, "merger": run_merger, "macro": run_macro}[part](a.log, out)
        if a.out:
            pd.to_pickle(out, a.out)
    print(json.dumps({k: v for k, v in out.items() if k != "macro_table"}, indent=1, default=str))


if __name__ == "__main__":
    main()
