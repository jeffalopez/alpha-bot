"""Run the C3 pre-registered trial ONCE (research/prereg/round4_growth_trend.md) and log it.

  PYTHONPATH=src .venv/bin/python scripts/round4_macro_trials.py [--log] [--out results.json]

C3 `b1_growth_trend` vs B1 on PRE_DEV and DEV (5/10/20 bps), longhist SPY + CASH (extend=True),
UNRATE ALFRED vintages through real-time 2022-12-31. Weights are causal on all history ≤ window
end; evaluation starts at the window's first session (an initial decision is forced there).
Everything is computed first; rows are logged only at the end (`--log`) with daily returns
saved. C3 rows are trials (robustness_predev / dev / stress); B1 comparators are `rerun` rows.
Re-running with --log adds trials: don't.
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from alpha_bot.backtest import validation as V
from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND
from alpha_bot.backtest.research import (
    DEV,
    _metrics_row,
    log_trial,
    probabilistic_sharpe,
    return_moments,
    sharpe_per_period,
)
from alpha_bot.backtest.vector import Panels, benchmark_equity, rebalance_dates, run_vector_backtest
from alpha_bot.data.alfred import load_vintages
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round4_macro import B1GrowthTrend

UNIVERSE = "longhist_yahoo_extend SPY+CASH(DTB3); ALFRED UNRATE vintages rt≤2022-12-31"
YEARS = {"2001": ("2001-01-01", "2001-12-31"), "2008": ("2008-01-01", "2008-12-31"),
         "2020": ("2020-01-01", "2020-12-31"), "2022": ("2022-01-01", "2022-12-31"),
         "2000_02": ("2000-01-01", "2002-12-31"), "covid_crash": ("2020-02-19", "2020-03-23")}


def episode_return(eq: pd.Series, a: str, b: str) -> float | None:
    if eq.index[0] > pd.Timestamp(a) or eq.index[-1] < pd.Timestamp(b) - pd.Timedelta(days=5):
        return None
    before = eq.loc[:pd.Timestamp(a) - pd.Timedelta(days=1)]
    base = before.iloc[-1] if len(before) else eq.iloc[0]
    return float(eq.loc[:b].iloc[-1] / base - 1)


def evaluate(strategy, data: Panels, start, end, bps: float) -> dict:
    d = data.clip(end=end)
    w = strategy.weights(d)
    s0 = d.index[d.index >= pd.Timestamp(start)][0]
    reb = rebalance_dates(d.index, strategy.rebalance).union(pd.DatetimeIndex([s0]))
    res = run_vector_backtest(w, d.open, d.close, start=s0, slippage_bps=bps, band=0.002, rebalance=reb)
    beq = benchmark_equity(d, start=s0, slippage_bps=bps)
    m, bm = compute_metrics(res.equity, beq), compute_metrics(beq)
    return {"strategy": strategy, "res": res, "eq": res.equity, "beq": beq, "m": m, "bm": bm, "bps": bps,
            "w": w.loc[s0:], "data": d}


def summary(run: dict) -> dict:
    m, res = run["m"], run["res"]
    r = res.returns
    ex = (r - run["beq"].pct_change().reindex(r.index)).dropna()
    sk, ku = return_moments(ex)
    out = {"window": f"{run['eq'].index[0].date()}→{run['eq'].index[-1].date()}", "bps": run["bps"],
           "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
           "turnover": res.annual_turnover, "spy_cagr": run["bm"].cagr, "spy_sharpe": run["bm"].sharpe,
           "spy_dd": run["bm"].max_drawdown, "psr_excess": probabilistic_sharpe(sharpe_per_period(ex), len(ex), sk, ku),
           "avg_spy_weight": float(run["w"]["SPY"].mean())}
    for k, (a, b) in YEARS.items():
        out[f"ret_{k}"] = episode_return(run["eq"], a, b)
        out[f"spy_{k}"] = episode_return(run["beq"], a, b)
    return out


def gate_stats(strategy: B1GrowthTrend, run: dict) -> dict:
    """Time in market (E = 1), exit episodes and false signals (SPY beat CASH while out)."""
    d = run["data"]
    s0, s1 = run["eq"].index[0], run["eq"].index[-1]
    held, _ = strategy.exposure(d)
    held = held.loc[s0:s1]
    g = strategy.gate(d)
    e = g["exposure"].dropna()
    e = e[(e.index >= s0) & (e.index <= s1)]
    prev = held.shift().fillna(held.iloc[0])
    exits = held.index[(held == 0) & (prev == 1)]
    if held.iloc[0] == 0:
        exits = exits.insert(0, held.index[0])
    entries = held.index[(held == 1) & (prev == 0)]
    spy, cash = d.close["SPY"], d.close[CASH]
    eps = []
    for x in exits:
        later = entries[entries > x]
        y = later[0] if len(later) else s1
        rs, rc = float(spy.loc[y] / spy.loc[x] - 1), float(cash.loc[y] / cash.loc[x] - 1)
        eps.append({"exit": str(x.date()), "reentry": str(y.date()) if len(later) else None,
                    "sessions_out": int(((held.index >= x) & (held.index < y)).sum()),
                    "spy_ret": rs, "cash_ret": rc, "false": rs > rc})
    return {"time_in_market": float(held.mean()), "n_decisions": int(len(e)), "n_exits": len(eps),
            "n_false": int(sum(x["false"] for x in eps)), "episodes": eps}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)

    data = long_panels(["SPY", CASH], end=DEV[1], extend=True)
    vint = load_vintages("UNRATE", log=print)
    data.meta = {**data.meta, "calendar": data.index, "alfred": {"UNRATE": vint}}
    print("first bars:", data.meta["first_bar"], "\nspliced:", data.meta["spliced"])
    print(f"UNRATE vintages: {vint['realtime_start'].nunique()} releases, "
          f"{vint['realtime_start'].min().date()} → {vint['realtime_end'].max().date()}")

    c3, b1 = B1GrowthTrend(), SpyVolTarget(cash_symbol=CASH)
    windows = {"predev": (PRE_DEV[0], PRE_DEV[1]), "dev": (DEV[0], DEV[1])}
    runs: dict[tuple, dict] = {}
    for wname, (s, e) in windows.items():
        for bps in (5.0, 10.0, 20.0):
            runs[("c3", wname, bps)] = evaluate(c3, data, s, e, bps)
            runs[("b1", wname, bps)] = evaluate(b1, data, s, e, bps)

    rows = {f"{k[0]}|{k[1]}|{int(k[2])}": summary(v) for k, v in runs.items()}
    tbl = pd.DataFrame(rows).T
    cols = ["window", "cagr", "sharpe", "vol", "max_dd", "turnover", "psr_excess", "avg_spy_weight", "spy_sharpe",
            "spy_dd", "ret_2001", "ret_2008", "ret_2020", "ret_2022", "ret_2000_02", "ret_covid_crash"]
    print(tbl[cols].to_string(float_format=lambda x: f"{x:+.3f}"))
    print("SPY:", {k: rows[f"b1|{w}|5"][f"spy_{k}"] for w in windows for k in YEARS if rows[f"b1|{w}|5"][f"spy_{k}"]
                   is not None})

    gates = {w: gate_stats(c3, runs[("c3", w, 5.0)]) for w in windows}
    for w, gs in gates.items():
        print(f"\n[{w}] time in market {gs['time_in_market']:.3f}, decisions {gs['n_decisions']}, "
              f"exits {gs['n_exits']}, false {gs['n_false']}")
        print(pd.DataFrame(gs["episodes"]).to_string())

    # correlations with B1 / SPY (daily, 5 bps)
    cors = {}
    for w in windows:
        r, b = runs[("c3", w, 5.0)], runs[("b1", w, 5.0)]
        j = pd.concat([r["eq"].pct_change(), b["eq"].pct_change(), r["beq"].pct_change()], axis=1).dropna()
        cors[w] = {"vs_b1": float(j.iloc[:, 0].corr(j.iloc[:, 1])), "vs_spy": float(j.iloc[:, 0].corr(j.iloc[:, 2]))}
    print("correlations:", cors)

    # speed limit (absolute basis, PRE_DEV, cost 10 bps, returns net of 5 bps)
    r5 = runs[("c3", "predev", 5.0)]
    sl = V.speed_limit_from_returns(r5["res"].returns, r5["res"].annual_turnover, cost_bps=10.0,
                                    slippage_bps_in_returns=5.0, basis="absolute")
    print(sl)

    # SPA vs SPY (excess), family = this one spec; PRE_DEV and DEV at 5 bps
    spa = {}
    for w in windows:
        r = runs[("c3", w, 5.0)]
        df = pd.DataFrame({"ret": r["res"].returns, "bench": r["beq"].pct_change()}).dropna()
        for mode in ("excess", "vol_matched_rf", "vol_matched"):   # vol_matched (rf = 0) kept as legacy
            res = V.spa_test(V.excess_matrix({"b1_growth_trend": df}, mode,
                                             rf="auto" if mode == "vol_matched_rf" else None), mode=mode, n_boot=5000)
            spa[f"{w}|{mode}"] = {"p_spa_c": res.p_spa_consistent, "p_rc": res.p_rc,
                                  "mean_excess_ann": float(res.table["mean_excess_ann"].iloc[0])}
    print("SPA:", json.dumps(spa, indent=1))

    T = lambda k, w, b: rows[f"{k}|{w}|{b}"]   # noqa: E731
    v = {}
    for b in (5, 10):
        c, base = T("c3", "predev", b), T("b1", "predev", b)
        v[f"predev_sharpe_ge_b1@{b}"] = c["sharpe"] >= base["sharpe"]
        v[f"predev_dd_le_b1@{b}"] = c["max_dd"] >= base["max_dd"]
    v["speed_limit"] = sl.passes
    v["dev_noninferior"] = T("c3", "dev", 5)["sharpe"] >= T("b1", "dev", 5)["sharpe"] - 0.10
    v["PASS"] = all(v.values())
    print("C3 verdict:", v)

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"rows": rows, "gates": gates, "cors": cors, "spa": spa, "verdict": {k: bool(x) for k, x in
                       v.items()}, "speed_limit": {"cost": sl.cost_sharpe, "limit": sl.limit,
                       "pre_cost_sharpe": sl.pre_cost_sharpe}}, f, indent=1, default=str)

    if a.log:
        n = 0
        for (k, wname, bps), run in runs.items():
            if k == "c3":
                kind = "stress" if bps > 5 else (PREDEV_KIND if wname == "predev" else "dev")
                note = (f"C3 trial (prereg round4_growth_trend.md); window={wname}; gate exits="
                        f"{gates[wname]['n_exits']} false={gates[wname]['n_false']} time_in_mkt="
                        f"{gates[wname]['time_in_market']:.3f}")
            else:
                kind = "rerun"
                note = f"B1 comparator for C3 (identical spec/data to R3 B1 comparator); window={wname}"
            st = run["strategy"]
            rets = pd.DataFrame({"ret": run["res"].returns, "bench": run["beq"].pct_change()}).dropna()
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   bps, UNIVERSE, note), returns=rets)
            n += 1
        print("logged", n, "rows")
        for w, kinds in (("dev", ("dev",)), ("predev", (PREDEV_KIND,))):
            print(f"spa_registry {w}:", V.spa_registry(["b1_growth_trend"], kinds=kinds, n_boot=5000))


if __name__ == "__main__":
    main()
