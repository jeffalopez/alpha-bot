"""R6-1 `spy_crash_only`: the single pre-registered run (research/prereg/round6_crash_only.md, committed
before this script existed). Rows are logged only at the end (`--log`), so a crash never leaves a partial
registry.

  PYTHONPATH=src:scripts .venv/bin/python scripts/round6_crash_only.py [--log] [--out results.json] \
      [--parts predev,dev,intl,deep,stress]

Windows and bars are exactly the pre-registration's (§7, §8):
- (a) PRE_DEV 1993-01-29 → 2015-12-31, longhist SPY + CASH `extend=True` (VFINX warm-up), 10 bps gate
  (5 bps and 20 bps reported). Crash-only vs SPY B&H vs B1, same dates.
- (b) international 2000-01-03 → 2022-12-30, 10 bps, 7 country ETFs via `SymbolSwap`, cash = US T-bills.
- (c) deep history 1970-01 → 1992-12 (report): the daily rule on Ken French daily, monthly returns, 10 bps.
- (d) DEV 2016-01-04 → 2022-12-30 (report), 10 bps, `research.run_dev` on longhist panels.
- Stress rehearsal (report, not logged): `stress.rehearse` 1980–2022 at 5 bps (→ reports/stress/
  spy_crash_only.md) and a one-day SPY −8% shock on the 60 quarterly base dates 2008-01 → 2022-10.

Sharpe is reported on rf = 0 (house convention) and in excess of T-bills (daily `CASH` return; monthly for
deep history). Never touches the holdout: every loader refuses dates ≥ 2023-01-01.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from robustness_gates import SHOCK_DATES, clean, month_end_returns
from round3_trials import evaluate

from alpha_bot.backtest import monthly_proxy as mp
from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, run_dev, trial_stats
from alpha_bot.backtest.stress import (
    EPISODES,
    Shock,
    episode_table,
    rehearse,
    run_strategy,
    shock_table,
    write_report,
)
from alpha_bot.backtest.validation import excess_matrix, spa_test, spa_vol_matched, speed_limit_from_returns
from alpha_bot.data import deephist as dh
from alpha_bot.data.longhist import CASH, COUNTRY_ETFS, country_panels, long_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import SymbolSwap
from alpha_bot.strategies.round6 import SpyCrashOnly

UNIVERSE = "longhist_yahoo_extend:SPY+CASH(DTB3)"
GATE_BPS = 10.0
PREDEV_WINDOW = (PRE_DEV[0], PRE_DEV[1])                 # 1993-01-29 → 2015-12-31
INTL_WINDOW = (pd.Timestamp("2000-01-01"), DEV[1])
DEEP_WINDOW = ("1970-01-31", "1992-12-31")
DEEP_PANEL_START = "1960-01-01"
DEEP_EPISODES = {"1973-01 → 1974-09 bear": ("1973-01-31", "1974-09-30"),
                 "1987-08 → 1987-11 crash": ("1987-08-31", "1987-11-30"),
                 "1970s (1970-01 → 1979-12)": ("1970-01-31", "1979-12-31"),
                 "1980-01 → 1992-12": ("1980-01-31", "1992-12-31")}
CALM_YEARS = (2013, 2017, 2019, 2021)
CRISIS_YEARS = (2000, 2001, 2002, 2008, 2020, 2022)


# ===================================================================== helpers
def excess_sharpe(r: pd.Series, rc: pd.Series, ppy: int = 252) -> float:
    x = (r - rc.reindex(r.index)).dropna()
    return float(x.mean() / x.std() * math.sqrt(ppy)) if x.std() > 0 else float("nan")


def cash_returns(data) -> pd.Series:
    return data.close[CASH].pct_change()


def rets(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()


def yearly(eq: pd.Series) -> dict[int, float]:
    ye = eq.groupby(eq.index.year).last()
    first = eq.iloc[0]
    out = ye.pct_change()
    out.iloc[0] = ye.iloc[0] / first - 1
    return {int(k): float(v) for k, v in out.items()}


def exposure_stats(w: pd.Series, start, end, changes: pd.DatetimeIndex) -> dict:
    x = w.loc[start:end]
    ch = changes[(changes >= pd.Timestamp(start)) & (changes <= pd.Timestamp(end))]
    yrs = len(x) / 252
    return {"time_in_market": float((x >= 1 - 1e-9).mean()), "mean_exposure": float(x.mean()),
            "min_exposure": float(x.min()), "switches": len(ch), "switches_per_year": len(ch) / yrs if yrs else 0.0}


def describe(run: dict, rc: pd.Series, *, strat=None, bench_label="SPY") -> dict:
    m, bm, res = run["m"], run["bm"], run["res"]
    r, rb = run["eq"].pct_change().dropna(), run["beq"].pct_change().dropna()
    out = {"window": f"{run['eq'].index[0].date()} → {run['eq'].index[-1].date()}", "bps": run["bps"],
           "cagr": m.cagr, "sharpe": m.sharpe, "excess_sharpe": excess_sharpe(r, rc), "vol": m.volatility,
           "max_dd": m.max_drawdown, "turnover": res.annual_turnover,
           f"{bench_label}_cagr": bm.cagr, f"{bench_label}_sharpe": bm.sharpe,
           f"{bench_label}_excess_sharpe": excess_sharpe(rb, rc), f"{bench_label}_vol": bm.volatility,
           f"{bench_label}_max_dd": bm.max_drawdown,
           "years": yearly(run["eq"]), f"{bench_label}_years": yearly(run["beq"])}
    if strat is not None:
        w = strat.weights_cache
        out.update(exposure_stats(w, run["eq"].index[0], run["eq"].index[-1], strat.rebalance))
    sl = speed_limit_from_returns(r, res.annual_turnover, cost_bps=GATE_BPS, slippage_bps_in_returns=run["bps"])
    out["speed_limit"] = {"cost_sharpe": sl.cost_sharpe, "limit": sl.limit, "pre_cost_sharpe": sl.pre_cost_sharpe,
                          "passes": bool(sl.passes)}
    return out


def run_eval(strategy, data, start, end, bps: float) -> dict:
    run = evaluate(strategy, data, start, end, bps)
    # keep the held SPY exposure (target weights) for time-in-market stats; same weights evaluate() used
    sym = strategy.symbol if isinstance(strategy, SymbolSwap) else "SPY"
    strategy.weights_cache = strategy.weights(data.clip(end=end))[sym]
    return run


# ===================================================================== (a) PRE_DEV
def part_predev() -> dict:
    data = long_panels(["SPY", CASH], end=PRE_DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    rc = cash_returns(data)
    out, runs = {}, {}
    for bps in (5.0, 10.0, 20.0):
        co = SpyCrashOnly(cash_symbol=CASH)
        runs[("co", bps)] = run_eval(co, data, *PREDEV_WINDOW, bps)
        out[f"crash_only@{bps:g}"] = describe(runs[("co", bps)], rc, strat=co)
    b1 = SpyVolTarget(cash_symbol=CASH)
    runs[("b1", 10.0)] = run_eval(b1, data, *PREDEV_WINDOW, GATE_BPS)
    out["b1@10"] = describe(runs[("b1", 10.0)], rc, strat=b1)
    c, b = out["crash_only@10"], out["b1@10"]
    bars = {
        "excess_sharpe_ge_spy": c["excess_sharpe"] >= c["SPY_excess_sharpe"],
        "excess_sharpe_ge_b1_minus_0.05": c["excess_sharpe"] >= b["excess_sharpe"] - 0.05,
        "sharpe_ge_spy": c["sharpe"] >= c["SPY_sharpe"],
        "sharpe_ge_b1_minus_0.05": c["sharpe"] >= b["sharpe"] - 0.05,
        "cagr_ge_spy_minus_0.5pp": c["cagr"] >= c["SPY_cagr"] - 0.005,
        "max_dd_le_0.8x_spy": abs(c["max_dd"]) <= 0.8 * abs(c["SPY_max_dd"]),
        "speed_limit_10bps": c["speed_limit"]["passes"],
    }
    fam = {"spy_crash_only": rets(runs[("co", 10.0)]), "spy_voltarget": rets(runs[("b1", 10.0)])}
    spa = spa_test(excess_matrix(fam), n_boot=2000)
    spa_vm = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000, mode="vol_matched")   # legacy rf = 0
    spa_vmrf = spa_vol_matched(fam, n_boot=2000)   # default since audit 2026-11: leverage financed at T-bills
    calm = {y: {"crash_only": c["years"].get(y), "b1": b["years"].get(y), "spy": c["SPY_years"].get(y)}
            for y in CALM_YEARS + CRISIS_YEARS if y in c["years"]}
    eps = episode_table({"crash_only": runs[("co", 10.0)]["eq"], "b1": runs[("b1", 10.0)]["eq"],
                         "SPY": runs[("co", 10.0)]["beq"]}, EPISODES)
    return {"window": c["window"], "rows": out, "bars": {k: bool(v) for k, v in bars.items()},
            "PASS": bool(all(bars.values())), "bar_values": {
                "spy_excess_sharpe": c["SPY_excess_sharpe"], "b1_excess_sharpe_minus_0.05": b["excess_sharpe"] - 0.05,
                "spy_sharpe": c["SPY_sharpe"], "b1_sharpe_minus_0.05": b["sharpe"] - 0.05,
                "cagr_floor": c["SPY_cagr"] - 0.005, "max_dd_floor": 0.8 * c["SPY_max_dd"]},
            "spa_excess_p": spa.p_spa_consistent, "spa_volmatched_p": spa_vm.p_spa_consistent,
            "spa_volmatched_rf_p": spa_vmrf.p_spa_consistent,
            "years_selected": calm, "episodes": eps.to_dict(orient="records"), "_runs": runs}


# ===================================================================== (d) DEV
def part_dev(log: bool, note_suffix: str = "") -> dict:
    data = long_panels(["SPY", CASH], end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    rc = cash_returns(data)
    out = {}
    for key, strat, kind in (("crash_only@10", SpyCrashOnly(cash_symbol=CASH), "dev"),
                             ("b1@10", SpyVolTarget(cash_symbol=CASH), "rerun")):
        note = ("R6-1 crash-only, DEV report (prereg round6_crash_only.md; DEV already seen for B1)"
                if kind == "dev" else "B1 comparator for R6-1 DEV report (identical spec to the 10-bps DEV row)")
        note += note_suffix
        dr = run_dev(strat, data, slippage_bps=GATE_BPS, kind=kind, log=log, notes=note, universe=UNIVERSE)
        run = {"eq": dr.equity, "beq": dr.bench_equity, "m": dr.metrics, "bm": dr.bench_metrics,
               "res": dr.result, "bps": GATE_BPS}
        strat.weights_cache = strat.weights(data.clip(end=DEV[1]))["SPY"]
        out[key] = describe(run, rc, strat=strat)
    c, b = out["crash_only@10"], out["b1@10"]
    years = {y: {"crash_only": c["years"].get(y), "b1": b["years"].get(y), "spy": c["SPY_years"].get(y)}
             for y in range(2016, 2023)}
    return {"window": c["window"], "rows": out, "years": years}


# ===================================================================== (b) international
def part_intl() -> dict:
    out, runs = {}, {}
    for c in COUNTRY_ETFS:
        data = country_panels(c, [CASH], end=INTL_WINDOW[1], extend=True)
        data.meta = {**data.meta, "calendar": data.index}
        rc = cash_returns(data)
        co = SymbolSwap(SpyCrashOnly(cash_symbol=CASH), c)
        b1 = SymbolSwap(SpyVolTarget(cash_symbol=CASH), c)
        runs[("co", c)] = run_eval(co, data, *INTL_WINDOW, GATE_BPS)
        runs[("b1", c)] = run_eval(b1, data, *INTL_WINDOW, GATE_BPS)
        d, d1 = describe(runs[("co", c)], rc, strat=co, bench_label="bh"), describe(runs[("b1", c)], rc, strat=b1,
                                                                                     bench_label="bh")
        out[c] = {"country": COUNTRY_ETFS[c], **{k: v for k, v in d.items() if not k.endswith("years")},
                  "b1_cagr": d1["cagr"], "b1_sharpe": d1["sharpe"], "b1_excess_sharpe": d1["excess_sharpe"],
                  "b1_max_dd": d1["max_dd"], "b1_time_in_market": d1["time_in_market"],
                  "win_excess_sharpe": bool(d["excess_sharpe"] > d["bh_excess_sharpe"]),
                  "win_sharpe": bool(d["sharpe"] > d["bh_sharpe"]),
                  "cagr_within_1pp": bool(d["cagr"] >= d["bh_cagr"] - 0.01),
                  "ret_2008": d["years"].get(2008), "bh_2008": d["bh_years"].get(2008)}
    us = long_panels(["SPY", CASH], end=INTL_WINDOW[1], extend=True)
    us.meta = {**us.meta, "calendar": us.index}
    co = SpyCrashOnly(cash_symbol=CASH)
    runs[("co", "SPY")] = run_eval(co, us, *INTL_WINDOW, GATE_BPS)
    d = describe(runs[("co", "SPY")], cash_returns(us), strat=co, bench_label="bh")
    us_ref = {"country": "United States (reference, not part of the gate)",
              **{k: v for k, v in d.items() if not k.endswith("years")}}
    n_ex = sum(v["win_excess_sharpe"] for v in out.values())
    n_sr = sum(v["win_sharpe"] for v in out.values())
    n_cg = sum(v["cagr_within_1pp"] for v in out.values())
    bars = {"excess_sharpe_wins_ge_5": n_ex >= 5, "sharpe_wins_ge_5": n_sr >= 5, "cagr_within_1pp_ge_5": n_cg >= 5}
    return {"window": f"{INTL_WINDOW[0].date()} → {INTL_WINDOW[1].date()}", "bps": GATE_BPS, "countries": out,
            "us_reference": us_ref, "excess_sharpe_wins": n_ex, "sharpe_wins": n_sr, "cagr_within_1pp": n_cg,
            "bars": {k: bool(v) for k, v in bars.items()}, "PASS": bool(all(bars.values())), "_runs": runs}


# ===================================================================== (c) deep history
def part_deep() -> dict:
    d = dh.load_deep_history("1992-12-31", log=print)
    M = d["monthly"]
    panels = dh.equity_panels(d["daily_equity"], d["cash_daily"], start=DEEP_PANEL_START, end="1992-12-31")
    series, expo = {}, {}
    for label, strat in (("Crash-only daily (French daily)", SpyCrashOnly(cash_symbol=CASH)),
                         ("B1 daily (French daily)", SpyVolTarget(cash_symbol=CASH))):
        res = run_strategy(strat, panels, slippage_bps=GATE_BPS)
        series[label] = month_end_returns(res.equity)
        w = strat.weights(panels)["SPY"]
        expo[label] = exposure_stats(w, DEEP_WINDOW[0], DEEP_WINDOW[1], strat.rebalance)
        expo[label]["turnover"] = res.annual_turnover
    series["Market (French Mkt, buy & hold)"] = M["EQUITY"]
    series["T-bills (CASH)"] = M["CASH"]
    a, b = DEEP_WINDOW
    rc = M["CASH"]
    table = {}
    for k, r in series.items():
        st = mp.stats(r, a, b)
        st["excess_sharpe"] = excess_sharpe(r.loc[a:b], rc, 12)
        st["real_cagr"] = mp.real_cagr(r, M["CPI"], a, b)
        st["episodes"] = {e: mp.period_return(r, s0, s1) for e, (s0, s1) in DEEP_EPISODES.items()}
        st["episode_excess_sharpe"] = {e: excess_sharpe(r.loc[s0:s1], rc, 12) for e, (s0, s1) in DEEP_EPISODES.items()
                                       if e.startswith(("1970s", "1980-01"))}
        table[k] = st
    return {"window": f"{a} → {b}", "bps": GATE_BPS, "table": table, "exposure": expo, "_series": series}


# ===================================================================== stress (report only)
def part_stress(n_paths: int) -> dict:
    data = long_panels(["SPY", CASH], start="1980-01-01", end="2022-12-31", extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    co = SpyCrashOnly(cash_symbol=CASH)
    r = rehearse(co, data, n_paths=n_paths)
    path = write_report(r)
    print(f"wrote {path}")
    shock = (Shock("one-day SPY −8% (correlation-1 day, SPY leg)", "selloff", -0.08, 1),)
    out = {"report": str(path), "summary": r.summary.reset_index().to_dict(orient="records")}
    curves = {}
    for label, strat in (("crash_only", co), ("b1", SpyVolTarget(cash_symbol=CASH))):
        base = run_strategy(strat, data, slippage_bps=5.0)
        curves[label] = base.equity
        t = shock_table(strat, data, shocks=shock, dates=SHOCK_DATES, horizon=63, slippage_bps=5.0, base=base,
                        shock_symbols={"SPY": -0.08})
        out[f"shock_{label}"] = {"n": len(t), "shock_loss_median": float(t["impact_shock_end"].median()),
                                 "shock_loss_min": float(t["impact_shock_end"].min()),
                                 "impact_63d_median": float(t["impact_vs_base"].median()),
                                 "impact_63d_min": float(t["impact_vs_base"].min()),
                                 "max_dd_63d_median": float(t["max_dd"].median()),
                                 "max_dd_63d_min": float(t["max_dd"].min()),
                                 "spy_shock_loss_median": float(t["spy_impact_shock_end"].median()),
                                 "spy_max_dd_63d_median": float(t["spy_max_dd"].median()),
                                 "spy_max_dd_63d_min": float(t["spy_max_dd"].min()),
                                 "exposure_in_median": float(t["exposure_in"].median()),
                                 "exposure_in_min": float(t["exposure_in"].min())}
    from alpha_bot.backtest.vector import benchmark_equity
    curves["SPY"] = benchmark_equity(data, start=curves["crash_only"].index[0], slippage_bps=5.0)
    out["episodes"] = episode_table(curves, EPISODES).to_dict(orient="records")
    return out


# ===================================================================== logging
def log_rows(res: dict) -> int:
    n = 0
    if "predev" in res:
        for (k, bps), run in res["predev"]["_runs"].items():
            st = run["strategy"]
            if k == "co":
                kind = PREDEV_KIND if bps in (5.0, 10.0) else "stress"
                note = f"R6-1 crash-only PRE_DEV {'gate' if bps == 10.0 else 'report'} @{bps:g} bps (prereg round6)"
            else:
                kind, note = "rerun", "B1 comparator for R6-1 PRE_DEV gate @10 bps (identical spec)"
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   bps, UNIVERSE, note), returns=rets(run))
            n += 1
    if "intl" in res:
        for (k, c), run in res["intl"]["_runs"].items():
            st = run["strategy"]
            if k == "co":
                kind = "robustness_intl"
                note = f"R6-1 crash-only international {c} ({COUNTRY_ETFS.get(c, 'US reference')}); bench = {c} B&H"
            else:
                kind, note = "rerun", f"B1 alone on {c} (comparator for R6-1; identical to the R4-1 gate row)"
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   GATE_BPS, f"longhist_yahoo_{c}+CASH(DTB3)", note), returns=rets(run))
            n += 1
    if "deep" in res:
        k = "Crash-only daily (French daily)"
        st = res["deep"]["table"][k]
        mkt = res["deep"]["table"]["Market (French Mkt, buy & hold)"]
        r = res["deep"]["_series"][k].loc[DEEP_WINDOW[0]:DEEP_WINDOW[1]].dropna()
        log_trial({"strategy": "deephist|spy_crash_only", "params": SpyCrashOnly(cash_symbol=CASH).params,
                   "kind": "robustness_deephist", "period_start": str(r.index[0].date()),
                   "period_end": str(r.index[-1].date()), "n_obs": len(r), "sharpe": round(st["sharpe"], 4),
                   "cagr": round(st["cagr"], 5), "total_return": round(st["total"], 5),
                   "volatility": round(st["vol"], 5), "max_drawdown": round(st["max_dd"], 5),
                   "bench_sharpe": round(mkt["sharpe"], 4), "bench_cagr": round(mkt["cagr"], 5),
                   "skew": round(float(r.skew()), 4), "kurtosis": round(float(r.kurt() + 3), 4),
                   "slippage_bps": GATE_BPS, "universe": "ken_french_daily_mkt+fred_dtb3",
                   "notes": "R6-1 crash-only deep history 1970-1992, monthly (report only)"})
        n += 1
    return n


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--parts", default="predev,dev,intl,deep,stress")
    ap.add_argument("--paths", type=int, default=10_000)
    ap.add_argument("--dev-note", default="", help="text appended to the DEV rows' registry notes")
    a = ap.parse_args(argv)
    parts = set(a.parts.split(","))
    res: dict = {}
    if "predev" in parts:
        res["predev"] = part_predev()
        print("(a) PRE_DEV:", json.dumps(clean(res["predev"]), indent=1, default=str))
    if "intl" in parts:
        res["intl"] = part_intl()
        print("(b) international:", json.dumps(clean(res["intl"]), indent=1, default=str))
    if "deep" in parts:
        res["deep"] = part_deep()
        print("(c) deep history:", json.dumps(clean(res["deep"]), indent=1, default=str))
    if "stress" in parts:
        res["stress"] = part_stress(a.paths)
        print("stress:", json.dumps(clean(res["stress"]), indent=1, default=str))
    if a.log:
        print("logged", log_rows(res), "rows")
    if "dev" in parts:      # run_dev logs itself (kind dev / rerun), so it runs after the others succeeded
        res["dev"] = part_dev(a.log, a.dev_note)
        print("(d) DEV:", json.dumps(clean(res["dev"]), indent=1, default=str))
    verdict = {k: res[k]["PASS"] for k in ("predev", "intl") if k in res}
    res["verdict"] = {**verdict, "PASS_ALL": bool(verdict and all(verdict.values()) and len(verdict) == 2)}
    print("VERDICT:", res["verdict"])
    print("registry trial_stats():", trial_stats())
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(clean(res), indent=1, default=str))
        print("wrote", a.out)


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
