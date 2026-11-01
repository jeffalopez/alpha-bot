"""LV-1: run the pre-registered low-volatility top-500 exploration ONCE on DEV
(research/prereg/explore_lowvol_top500.md, Amendment A is the frozen spec).

  PYTHONPATH=src .venv/bin/python scripts/explore_lowvol_top500.py [--out PATH] [--dry]

Universe: point-in-time top-500 v2 (Alpaca, EDGAR dead tickers, −30% delisting haircut). Common window:
first decision at the close of 2016-12-30 → 2022-12-30, SPY buy-and-hold on the same dates.
(1) IC of −vol (lag 1, next-open entry) before any portfolio; (2) base + 6 plateau neighbours at 5 bps;
(3) base at 10 / 20 bps. Everything is computed first; rows are logged only at the end
(10 rows); run it once. `--dry` prints eligibility counts only (no return statistics). Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data.universe import load_universe
from alpha_bot.strategies.explore_lowvol import LowVolTop500

OUT = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/lowvol_top500_results.pkl"))
START = pd.Timestamp("2016-12-30")
NW_LAGS = 3
BASE = {"lookback": 252, "top_n": 100, "exit_rank": 150}
CONFIGS = {"base": BASE,
           "L189": {**BASE, "lookback": 189}, "L315": {**BASE, "lookback": 315},
           "N75": {**BASE, "top_n": 75, "exit_rank": 112}, "N125": {**BASE, "top_n": 125, "exit_rank": 188},
           "X113": {**BASE, "exit_rank": 113}, "X188": {**BASE, "exit_rank": 188}}
STRESS = (10.0, 20.0)
NOTES = "LV-1 pre-registered exploration (explore_lowvol_top500.md, Amendment A); common window from 2016-12-30"


def load():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    return panels, uni, delist


def ulcer(eq: pd.Series) -> float:
    dd = eq / eq.cummax() - 1
    return float(np.sqrt((dd ** 2).mean()))


def downside_capture(r: pd.Series, b: pd.Series) -> float:
    m = (b < 0)
    return float(r[m].mean() / b[m].mean())


def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    panels, uni, delist = load()
    print(f"universe {uni}: {panels.index[0].date()} → {panels.index[-1].date()}, {len(panels.symbols)} instruments;"
          f" haircut on {int((delist['reason'] != '').sum())}")
    if a.dry:
        for k, p in CONFIGS.items():
            sc = LowVolTop500(**p).scores(panels)
            print(f"{k}: eligible names with a score at {START.date()}: {int(sc.loc[START].notna().sum())}")
        print("dry run: no return statistics computed, nothing logged")
        return
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(panels)[0], "")
    notes = f"{NOTES} {bench_tag}".strip()

    # ---------------------------------------------------------------- (1) IC first
    sc = LowVolTop500(**BASE).scores(panels).loc[START:]
    ic = V.cross_sectional_ic(sc, panels.open, universe=panels.universe, lags=(1,), horizon=1)
    s1 = ic.summary.loc[1]
    x = ic.ic[1].dropna()
    t_nw = V.newey_west_t(x, NW_LAGS)
    pass_ic = bool(s1["mean_ic"] > 0 and s1["t_stat"] >= 2 and t_nw >= 2)
    print(f"\n== IC (−vol, lag 1)\n{ic.summary.to_string(float_format=lambda v: f'{v:+.4f}')}\n"
          f"NW({NW_LAGS}) t {t_nw:+.3f} → IC bar {'PASS' if pass_ic else 'FAIL'}")
    print("IC by year\n" + ic.by_year.to_string(float_format=lambda v: f"{v:+.4f}"))

    # ---------------------------------------------------------------- (2)(3) portfolios
    runs: dict[tuple[str, float], R.DevRun] = {}
    for k, p in CONFIGS.items():
        runs[(k, 5.0)] = R.run_dev(LowVolTop500(**p), panels, start=START, slippage_bps=5.0, log=False, universe=uni)
        print(f"ran {k} @5", flush=True)
    for bps in STRESS:
        runs[("base", bps)] = R.run_dev(LowVolTop500(**BASE), panels, start=START, slippage_bps=bps, log=False,
                                        universe=uni)
    rows = {}
    for (k, bps), r in runs.items():
        f = frame(r)
        rows[f"{k}@{bps:g}"] = {
            "window": f"{r.equity.index[0].date()}→{r.equity.index[-1].date()}",
            "sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "sharpe_rf0": r.metrics.sharpe, "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr,
            "max_dd": r.metrics.max_drawdown, "spy_dd": r.bench_metrics.max_drawdown,
            "vol": r.metrics.volatility, "beta": r.metrics.beta, "turnover": r.result.annual_turnover,
            "ulcer": ulcer(r.equity), "spy_ulcer": ulcer(r.bench_equity),
            "down_capture": downside_capture(f["ret"], f["bench"]),
            "psr_excess_spy": R.probabilistic_sharpe(R.sharpe_per_period(f["ret"] - f["bench"]), len(f),
                                                     *R.return_moments(f["ret"] - f["bench"])),
        }
    tbl = pd.DataFrame(rows).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    base = runs[("base", 5.0)]
    py = R.per_year_metrics(base.equity, base.bench_equity)
    print("\n== Per year, base @5 bps\n" + py.to_string(float_format=lambda v: f"{v:+.4f}"))

    fam = {k: frame(runs[(k, 5.0)]) for k in CONFIGS}
    rf = R.resolve_rf("auto", None, base.equity.index)
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    spa_vm = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=rf.reindex(base.returns.index)), n_boot=5000,
                        seed=0, mode="vol_matched_rf")
    pbo = V.pbo(pd.DataFrame({k: v["ret"] for k, v in fam.items()}))
    print(f"\n== SPA (excess, K={len(fam)}): {spa}\n== SPA (vol-matched rf-financed, report only): {spa_vm}\n"
          f"== PBO: {pbo}")
    b1 = V.registry_returns(strategies=["spy_voltarget"], kinds=("dev", "rerun"))
    corr_b1 = {k: float(base.returns.corr(v["ret"].reindex(base.returns.index))) for k, v in b1.items()}
    print("corr with B1 saved DEV series:", corr_b1)

    # ---------------------------------------------------------------- log (10 rows), then verdict
    logged = {}
    R.log_trial({"strategy": "lowvol_top500_ic", "params": {**BASE, "score": "-vol", "entry": "next open"},
                 "kind": "exploration", "period_start": str(sc.index[0].date()), "period_end": str(sc.index[-1].date()),
                 "n_obs": int(s1["months"]), "universe": uni,
                 "notes": (f"LV-1 pre-registered IC; IC1 mean {s1['mean_ic']:+.4f} t {s1['t_stat']:+.2f} "
                           f"t_nw3 {t_nw:+.2f}; bar → {'PASS' if pass_ic else 'FAIL'}; "
                           "no Sharpe (not a return series)")})
    for (k, bps), r in runs.items():
        kind = "exploration" if bps == 5.0 else "stress"
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, bps, uni, f"{notes} [{k}]")
        logged[(k, bps)] = R.log_trial(row, returns=frame(r))
    n, var = R.trial_stats()
    summ = {}
    for key in (("base", 5.0), ("base", 20.0)):
        r = runs[key]
        f = frame(r)
        summ[key] = V.summarize(logged[key], returns=f["ret"], bench=f["bench"], turnover=r.result.annual_turnover,
                                cost_bps=10.0)
    s5 = summ[("base", 5.0)]
    sl_abs, sl_x = s5["speed_limit"], s5["speed_limit_excess"]
    b20 = runs[("base", 20.0)]
    bars = {
        "psr_excess_ge_0.80": s5["psr_excess"] >= 0.80,
        "dsr_gt_0.95": s5["dsr_registry"] > 0.95,
        "spa_c_le_0.10": spa.p_spa_consistent <= 0.10,
        "speed_limit_absolute": sl_abs.passes, "speed_limit_excess": sl_x.passes,
        "bhy_excess_sharpe_gt_0": s5.get("sharpe_excess_hl_bhy", -1) > 0,
        "sharpe_xtbill_gt_spy_at_20": b20.metrics.sharpe_excess > b20.bench_metrics.sharpe_excess,
        "pbo_lt_0.5": pbo.pbo < 0.5,
        "ic_bar": pass_ic,
        "sharpe_xtbill_ge_spy": base.metrics.sharpe_excess >= base.bench_metrics.sharpe_excess,
        "maxdd_le_0.85_spy": abs(base.metrics.max_drawdown) <= 0.85 * abs(base.bench_metrics.max_drawdown),
        "plateau_neighbours_psr_ge_0.70": bool((tbl.loc[[f"{k}@5" for k in CONFIGS if k != "base"],
                                                        "psr_excess_spy"] >= 0.70).all()),
    }
    bars["PASS"] = all(bars.values())
    print(f"\n== Validation (N = {n}, SR var {var:.6f})\n" + json.dumps(
        {k: (str(v) if not isinstance(v, (int, float, bool)) else v) for k, v in s5.items()}, indent=1, default=str))
    print(f"speed limits: {sl_abs} | {sl_x}")
    print("\n== Bars\n" + json.dumps(bars, indent=1, default=str))
    pd.to_pickle({"ic": ic, "t_nw3": t_nw, "table": tbl, "per_year": py, "spa": spa, "spa_vm": spa_vm, "pbo": pbo,
                  "summary": summ, "bars": bars, "corr_b1": corr_b1, "registry_n": n,
                  "returns": {f"{k}@{b:g}": r.returns for (k, b), r in runs.items()}}, a.out)
    print(f"saved {a.out}; sharpe excess annual of (r−SPY): {s5.get('sharpe_excess', math.nan):+.3f}")


if __name__ == "__main__":
    main()
