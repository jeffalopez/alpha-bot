"""RONI-1: run the pre-registered "Investing 101" method exploration ONCE on DEV
(research/prereg/explore_roni_method.md is the frozen spec; write-up research/results/roni_method_2026-11.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_roni_method.py [--dry] [--out PATH]

Universe: the A1 panel (`load_universe(500)`, dq1 fixes, −30% delisting haircut) plus BIL as cash. Common window:
first decision at the close of 2016-12-30 → 2022-12-30, SPY buy-and-hold on the same dates. Runs main, two
ablations (no insider overlay, no trend filter) and 6 plateau neighbours at 5 bps, main at 10 / 20 bps and with
the per-name spread model, plus the main score's IC; computes everything first and logs 13 rows at the end.
`--dry` builds the inputs and prints eligibility counts only (no return statistics). Never touches 2023+.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.costs import range_cost_bps
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import edgar
from alpha_bot.data import stock_inputs as si
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.universe import load_universe
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.explore_roni import RoniMethod, above_sma, screen_pass
from alpha_bot.strategies.library import month_end_decisions

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
INPUTS = CACHE / "stock_inputs_dev.pkl"
FUND = CACHE / "fundamentals_panel_dev.pkl"
RONI_INPUTS = CACHE / "explore" / "roni_inputs_dev.pkl"
OUT = CACHE / "explore" / "roni_method_results.pkl"
START = pd.Timestamp("2016-12-30")
BASE = {"max_debt_to_assets": 0.5, "n_names": 25, "insider_boost": 0.10, "begin": str(START.date())}
CONFIGS = {"main": BASE,
           "no_insider": {**BASE, "use_insider": False}, "no_trend": {**BASE, "use_trend": False},
           "dta0.375": {**BASE, "max_debt_to_assets": 0.375}, "dta0.625": {**BASE, "max_debt_to_assets": 0.625},
           "n19": {**BASE, "n_names": 19}, "n31": {**BASE, "n_names": 31},
           "boost0.075": {**BASE, "insider_boost": 0.075}, "boost0.125": {**BASE, "insider_boost": 0.125}}
STRESS = (10.0, 20.0)
TAG = "[prereg:explore_roni_method] [family:roni_method]"
NOTES = f"RONI-1 Investing-101 method exploration (explore_roni_method.md); common window from 2016-12-30 {TAG}"
TECH_SIC = ((3570, 3579), (3600, 3699), (7370, 7379))
LEADERS = ("AAPL", "MSFT", "AMZN", "GOOGL", "GOOG", "FB", "META", "NVDA", "TSLA", "NFLX")


def load():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500_mdv60_px5_{ud.info.get('end', '')}+haircut30+BIL"
    bulk = BulkBars(cache_dir=str(CACHE), log=lambda m: None)
    etf = bulk.fetch(["BIL", "XLK"], ALPACA_HISTORY_START, R.DEV[1].date(), adjustment="all")
    bil = etf["BIL"]
    bil = bil[bil["volume"] > 0].reindex(panels.index)
    fields = ("open", "high", "low", "close", "volume")
    data = Panels(**{f: getattr(panels, f).assign(BIL=bil[f]) for f in fields},
                  universe=panels.universe.assign(BIL=False), benchmark=panels.benchmark, meta=panels.meta)
    return data, uni, delist, etf["XLK"]["close"].reindex(panels.index)


def build_inputs(data: Panels) -> dict:
    if RONI_INPUTS.exists():
        return pd.read_pickle(RONI_INPUTS)
    base = pd.read_pickle(INPUTS)
    gp = base["signals"]["gross_profitability"]
    dates = gp.index
    cmap = base["meta"]["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items()}
    fund = pd.read_pickle(FUND)
    sig = si.roni_fundamental_panels(fund, dates, cik_of)
    trades = edgar.load_insider_trades(start_year=2015, end_year=2022, client=si.shared_client())
    trades = trades[trades["filing_date"] <= R.DEV[1]]
    sig["insider_net"] = si.insider_net_panel(trades, {i: edgar.cik_history(k) for i, k in cik_of.items()}, dates)
    sig["gross_profitability"] = gp
    out = {"signals": sig, "meta": {"sic": base["meta"]["sic"], "cik_of": cik_of,
                                    "built": pd.Timestamp.now().isoformat()}}
    RONI_INPUTS.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(out, RONI_INPUTS)
    return out


def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def is_tech(sic: int | None) -> bool:
    return sic is not None and any(a <= sic <= b for a, b in TECH_SIC)


def attribution(run: R.DevRun, data: Panels, inputs: dict) -> dict:
    """Return contribution (Σ w_{t−1} r_t) by group; weights are the engine's end-of-day weights."""
    w = run.result.weights.reindex(columns=data.close.columns).fillna(0.0)
    r = data.close.pct_change(fill_method=None).reindex(w.index).fillna(0.0)
    contrib = (w.shift(1) * r).iloc[1:]
    sic, cik_of = inputs["meta"]["sic"], inputs["meta"]["cik_of"]
    tech = [c for c in w.columns if c in cik_of and is_tech(sic.get(cik_of[c]))]
    lead = [c for c in w.columns if c.split("~")[0] in LEADERS]
    yrs = len(contrib) / 252
    out = {}
    for lab, cols in (("tech", tech), ("leaders", lead), ("cash", ["BIL"])):
        out[lab] = {"avg_weight": float(w[cols].sum(axis=1).mean()),
                    "contrib_pp_per_yr": float(contrib[cols].sum(axis=1).sum() / yrs * 100)}
    out["total_arith_pp_per_yr"] = float(contrib.sum(axis=1).sum() / yrs * 100)
    held = (w > 0).any()
    out["leaders_held"] = sorted(c for c in lead if held.get(c, False))
    top = contrib.sum().sort_values(ascending=False)
    out["top10_names_pp_total"] = {k: round(float(v) * 100, 2) for k, v in top.head(10).items()}
    out["by_year_tech_pp"] = {int(y): round(float(g[tech].sum(axis=1).sum()) * 100, 2)
                              for y, g in contrib.groupby(contrib.index.year)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    data, uni, delist, xlk = load()
    inputs = build_inputs(data)
    print(f"universe {uni}: {data.index[0].date()} → {data.index[-1].date()}, {len(data.symbols)} instruments;"
          f" haircut on {int((delist['reason'] != '').sum())}")
    if a.dry:
        s = RoniMethod(**BASE)
        me = month_end_decisions(data)
        dates = me[(me.month == 12) | (me == me[me >= START][0])]
        f = s.inputs(data, inputs, dates)
        uni_m = data.universe.reindex(index=dates, columns=data.close.columns).fillna(False).astype(bool)
        scr = screen_pass(f, 0.5) & uni_m
        tr = above_sma(data.close).reindex(dates) & scr
        nodebt = (f["debt_to_assets"].isna() & (f["assets"] > 0) & uni_m).sum(axis=1)
        ins = ((f["insider_net"] > 0) & scr).sum(axis=1)
        print(pd.DataFrame({"universe": uni_m.sum(axis=1), "screens": scr.sum(axis=1), "screens+trend": tr.sum(axis=1),
                            "no_debt_tag": nodebt, "screens&insider_net>0": ins}).to_string())
        print("dry run: no return statistics computed, nothing logged")
        return
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(data)[0], "")
    notes = f"{NOTES} {bench_tag}".strip()
    fund = {"signals": inputs["signals"]}   # dated panels only (run_dev hard-clips them to DEV)

    # ---------------------------------------------------------------- IC of the main score
    sc = RoniMethod(**BASE).scores(data, inputs).loc[START:].drop(columns="BIL")
    ic = V.cross_sectional_ic(sc, data.open.drop(columns="BIL"), universe=data.universe.drop(columns="BIL"),
                              lags=(1,), horizon=1)
    s1 = ic.summary.loc[1]
    pass_ic = bool(s1["mean_ic"] > 0 and s1["t_stat"] >= 2)
    print(f"\n== IC (main score, lag 1)\n{ic.summary.to_string(float_format=lambda v: f'{v:+.4f}')}")

    # ---------------------------------------------------------------- portfolios
    runs: dict[tuple[str, str], R.DevRun] = {}
    for k, p in CONFIGS.items():
        runs[(k, "5")] = R.run_dev(RoniMethod(**p), data, fundamentals=fund, start=START, slippage_bps=5.0,
                                   log=False, universe=uni)
        print(f"ran {k} @5: Sharpe {runs[(k, '5')].metrics.sharpe:.3f}", flush=True)
    for bps in STRESS:
        runs[("main", f"{bps:g}")] = R.run_dev(RoniMethod(**BASE), data, fundamentals=fund, start=START,
                                               slippage_bps=bps, log=False, universe=uni)
    spread = range_cost_bps(data.high, data.low, data.close, floor_bps=5.0)
    runs[("main", "spread")] = R.run_dev(RoniMethod(**BASE), data, fundamentals=fund, start=START,
                                         slippage_bps=5.0, log=False, universe=uni, slippage_panel=spread)
    rows = {}
    for (k, c), r in runs.items():
        f = frame(r)
        ex = f["ret"] - f["bench"]
        rows[f"{k}@{c}"] = {
            "sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "sharpe_rf0": r.metrics.sharpe, "spy_sharpe_rf0": r.bench_metrics.sharpe,
            "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr,
            "max_dd": r.metrics.max_drawdown, "spy_dd": r.bench_metrics.max_drawdown,
            "vol": r.metrics.volatility, "beta": r.metrics.beta, "alpha": r.metrics.alpha,
            "turnover": r.result.annual_turnover, "avg_cost_bps": R.average_cost_bps(r.result),
            "excess_ann": float(ex.mean() * 252),
            "psr_excess_spy": R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), *R.return_moments(ex)),
        }
    tbl = pd.DataFrame(rows).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    base = runs[("main", "5")]
    per_year = {k: R.per_year_metrics(runs[(k, "5")].equity, runs[(k, "5")].bench_equity)
                for k in ("main", "no_insider", "no_trend")}
    for k, py in per_year.items():
        print(f"\n== Per year {k} @5\n" + py.to_string(float_format=lambda v: f"{v:+.4f}"))
    sub = {}
    for k in ("main", "no_insider", "no_trend"):
        r = runs[(k, "5")]
        for lo, hi in (("2017-01-01", "2019-12-31"), ("2020-01-01", "2022-12-31")):
            eq, beq = r.equity.loc[lo:hi], r.bench_equity.loc[lo:hi]
            m, bm = compute_metrics(eq, beq), compute_metrics(beq)
            sub[f"{k} {lo[:4]}-{hi[:4]}"] = {"cagr": m.cagr, "sharpe": m.sharpe, "max_dd": m.max_drawdown,
                                            "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe, "spy_dd": bm.max_drawdown}
    print("\n== Sub-periods\n" + pd.DataFrame(sub).T.to_string(float_format=lambda v: f"{v:+.4f}"))

    fam = {k: frame(runs[(k, "5")]) for k in CONFIGS}
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    pbo = V.pbo(pd.DataFrame({k: v["ret"] for k, v in fam.items()}))
    print(f"\n== SPA (excess, K={len(fam)}): {spa}\n== PBO: {pbo}")
    attr = {k: attribution(runs[(k, "5")], data, inputs) for k in ("main", "no_trend")}
    w0, w1 = base.equity.index[0], base.equity.index[-1]
    xl, spy_eq = xlk.loc[w0:w1].dropna(), base.bench_equity
    yrs = (len(spy_eq) - 1) / 252
    ctx = {"xlk_cagr_price": float((xl.iloc[-1] / xl.iloc[0]) ** (1 / yrs) - 1),
           "spy_cagr_tr": float((spy_eq.iloc[-1] / spy_eq.iloc[0]) ** (1 / yrs) - 1)}
    print("\n== Attribution\n" + json.dumps(attr, indent=1) + "\n" + json.dumps(ctx))

    # ---------------------------------------------------------------- log (13 rows), then verdict
    logged = {}
    R.log_trial({"strategy": "roni_method_ic", "params": {**BASE, "score": "GP pct rank + insider boost, screened"},
                 "kind": "exploration", "period_start": str(sc.index[0].date()), "period_end": str(sc.index[-1].date()),
                 "n_obs": int(s1["months"]), "universe": uni,
                 "notes": (f"RONI-1 pre-registered IC; IC1 mean {s1['mean_ic']:+.4f} t {s1['t_stat']:+.2f}; bar → "
                           f"{'PASS' if pass_ic else 'FAIL'}; no Sharpe (not a return series) {TAG}")})
    for (k, c), r in runs.items():
        kind = "exploration" if c == "5" else "stress"
        bps = R.average_cost_bps(r.result) if c == "spread" else float(c)
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, round(bps, 3), uni, f"{notes} [{k}@{c}]")
        logged[(k, c)] = R.log_trial(row, returns=frame(r))
    n, var = R.trial_stats()
    f = frame(base)
    s5 = V.summarize(logged[("main", "5")], returns=f["ret"], bench=f["bench"], turnover=base.result.annual_turnover,
                     cost_bps=10.0)
    sl_x = V.speed_limit_from_returns(f["ret"], base.result.annual_turnover, cost_bps=10.0, bench=f["bench"],
                                      basis="excess")
    sl_abs = V.speed_limit_from_returns(f["ret"], base.result.annual_turnover, cost_bps=10.0)
    b20 = runs[("main", "20")]
    neigh = [k for k in CONFIGS if k not in ("main", "no_insider", "no_trend")]
    bars = {
        "psr_excess_ge_0.80": tbl.loc["main@5", "psr_excess_spy"] >= 0.80,
        "dsr_gt_0.95": s5["dsr_registry"] > 0.95,
        "spa_c_le_0.10": spa.p_spa_consistent <= 0.10,
        "speed_limit_excess": sl_x.passes,
        "bhy_excess_sharpe_gt_0": s5.get("sharpe_excess_hl_bhy", -1) > 0,
        "sharpe_xtbill_gt_spy_at_20": b20.metrics.sharpe_excess > b20.bench_metrics.sharpe_excess,
        "pbo_lt_0.5": pbo.pbo < 0.5,
        "plateau_psr_ge_0.70": bool((tbl.loc[[f"{k}@5" for k in neigh], "psr_excess_spy"] >= 0.70).all()),
        "ic_bar": pass_ic,
    }
    bars["PASS"] = all(bars.values())
    print(f"\n== Validation (N = {n}, SR var {var:.6f})\n" + json.dumps(
        {k: (str(v) if not isinstance(v, (int, float, bool)) else v) for k, v in s5.items()}, indent=1, default=str))
    print(f"speed limits: excess {sl_x} | absolute {sl_abs}")
    print("\n== Bars\n" + json.dumps({k: bool(v) for k, v in bars.items()}, indent=1))
    pd.to_pickle({"ic": ic, "table": tbl, "per_year": per_year, "sub": sub, "spa": spa, "pbo": pbo, "summary": s5,
                  "speed_limit": {"excess": sl_x, "absolute": sl_abs}, "bars": bars, "attribution": attr,
                  "context": ctx, "registry_n": n,
                  "returns": {f"{k}@{c}": r.returns for (k, c), r in runs.items()}}, a.out)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
