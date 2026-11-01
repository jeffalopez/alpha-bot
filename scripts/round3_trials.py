"""Run the round-3 pre-registered trials ONCE (research/prereg/round3_*.md) and log them.

  PYTHONPATH=src .venv/bin/python scripts/round3_trials.py [--log] [--out results.json]

R3-1 spy_carver vs B1, R3-2 b1_trend_blend (+ standalone etf_trend_sleeve) vs B1, on PRE_DEV and
DEV using longhist (Yahoo + FRED DTB3, extend=True proxies). Weights are computed causally on all
history ≤ the window end; evaluation starts at the window start (an initial decision is forced on
the window's first session). Everything is computed first; rows are logged only at the end
(`--log`), so a crash never leaves a partial registry. Re-running with --log adds trials: don't.
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial
from alpha_bot.backtest.vector import Panels, benchmark_equity, rebalance_dates, run_vector_backtest
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import (
    FDM_END,
    TREND_ASSETS,
    B1TrendBlend,
    EtfTrendSleeve,
    SpyCarver,
    estimate_fdm,
    ewmac_forecasts,
    uncentered_corr,
)

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)"
EPISODES = {"2008": ("2008-01-01", "2008-12-31"), "2020": ("2020-01-01", "2020-12-31"),
            "2022": ("2022-01-01", "2022-12-31"), "covid_crash": ("2020-02-19", "2020-03-23"),
            "2000_02": ("2000-01-01", "2002-12-31")}


def episode_return(eq: pd.Series, a: str, b: str) -> float | None:
    if eq.index[0] > pd.Timestamp(a) or eq.index[-1] < pd.Timestamp(b) - pd.Timedelta(days=5):
        return None
    before = eq.loc[:pd.Timestamp(a) - pd.Timedelta(days=1)]
    base = before.iloc[-1] if len(before) else eq.iloc[0]
    return float(eq.loc[:b].iloc[-1] / base - 1)


def evaluate(strategy, data: Panels, start, end, bps: float) -> dict:
    """Causal weights on data ≤ end; backtest from the first session ≥ start."""
    d = data.clip(end=end)
    w = strategy.weights(d)
    s0 = d.index[d.index >= pd.Timestamp(start)][0]
    reb = rebalance_dates(d.index, strategy.rebalance).union(pd.DatetimeIndex([s0]))
    res = run_vector_backtest(w, d.open, d.close, start=s0, slippage_bps=bps, band=0.002, rebalance=reb)
    beq = benchmark_equity(d, start=s0, slippage_bps=bps)
    m, bm = compute_metrics(res.equity, beq), compute_metrics(beq)
    return {"strategy": strategy, "res": res, "eq": res.equity, "beq": beq, "m": m, "bm": bm, "bps": bps}


def summary(run: dict) -> dict:
    m, res = run["m"], run["res"]
    cost_sr = lambda b: res.annual_turnover * b / 1e4 / m.volatility if m.volatility > 0 else float("nan")  # noqa: E731
    out = {"window": f"{run['eq'].index[0].date()}→{run['eq'].index[-1].date()}", "bps": run["bps"],
           "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
           "turnover": res.annual_turnover, "cost_sr_10": cost_sr(10), "cost_sr_run": cost_sr(run["bps"]),
           "spy_cagr": run["bm"].cagr, "spy_sharpe": run["bm"].sharpe, "spy_dd": run["bm"].max_drawdown}
    out["precost_sharpe"] = m.sharpe + out["cost_sr_run"]
    for k, (a, b) in EPISODES.items():
        out[f"ret_{k}"] = episode_return(run["eq"], a, b)
        out[f"spy_{k}"] = episode_return(run["beq"], a, b)
    return out


def corr(a: pd.Series, b: pd.Series, monthly: bool = False) -> float:
    if monthly:
        a, b = a.resample("ME").last(), b.resample("ME").last()
    ra, rb = a.pct_change(), b.pct_change()
    j = pd.concat([ra, rb], axis=1).dropna()
    return float(j.iloc[:, 0].corr(j.iloc[:, 1]))


def first_full_month_end(data: Panels, end) -> pd.Timestamp:
    """First month-end where every trend asset has a signal and vol (the R3-2 primary window start)."""
    d = data.clip(end=end)
    close = d.close[list(TREND_ASSETS)]
    ok = (close.shift(252).notna() & close.pct_change().rolling(63, min_periods=63).std().notna()).all(axis=1)
    me = rebalance_dates(d.index, "monthly")
    return me[ok.reindex(me).to_numpy()][0]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)

    data = long_panels(list(TREND_ASSETS) + [CASH], end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    spy = data.select(["SPY", CASH])
    print("first bars:", data.meta["first_bar"], "\nspliced:", data.meta["spliced"])

    # ---- R3-1: FDM on pre-1993 proxy history, frozen
    fdm = estimate_fdm(spy.close["SPY"], 0.5, FDM_END)
    fc = ewmac_forecasts(spy.close["SPY"])
    pre = fc[fc.index < pd.Timestamp(FDM_END)].dropna()
    fc_full = pd.concat([pd.Series(10.0, index=pre.index, name="constant"), pre], axis=1)
    diag = {"fdm": fdm, "fdm_rows": len(pre), "fdm_window": f"{pre.index[0].date()}→{pre.index[-1].date()}",
            "mean_abs_forecast_pre1993": pre.abs().mean().round(2).to_dict(),
            "mean_abs_forecast_predev": fc.loc[PRE_DEV[0]:PRE_DEV[1]].abs().mean().round(2).to_dict(),
            "uncentered_corr_pre1993": uncentered_corr(fc_full).round(3).to_dict()}
    print("R3-1 FDM diagnostics:", json.dumps(diag, indent=1, default=str))
    carver = SpyCarver(fdm=fdm)
    b1 = SpyVolTarget(cash_symbol=CASH)

    windows = {"predev": (PRE_DEV[0], PRE_DEV[1]), "dev": (DEV[0], DEV[1])}
    runs: dict[tuple, dict] = {}
    for wname, (s, e) in windows.items():
        for bps in (5.0, 10.0, 20.0):
            runs[("r3_1", wname, bps)] = evaluate(carver, spy, s, e, bps)
            runs[("b1_spy", wname, bps)] = evaluate(b1, spy, s, e, bps)

    # ---- R3-2
    r32_start = first_full_month_end(data, PRE_DEV[1])
    print("R3-2 primary window start:", r32_start.date())
    w32 = {"predev": (r32_start, PRE_DEV[1]), "predev2003": (pd.Timestamp("2003-01-31"), PRE_DEV[1]),
           "dev": (DEV[0], DEV[1])}
    blend, sleeve = B1TrendBlend(), EtfTrendSleeve()
    for wname, (s, e) in w32.items():
        costs = (5.0,) if wname == "predev2003" else (5.0, 10.0, 20.0)
        for bps in costs:
            runs[("r3_2_blend", wname, bps)] = evaluate(blend, data, s, e, bps)
            runs[("r3_2_sleeve", wname, bps)] = evaluate(sleeve, data, s, e, bps)
            runs[("b1_multi", wname, bps)] = (runs[("b1_spy", "dev", bps)] if wname == "dev"
                                              else evaluate(b1, spy, s, e, bps))

    rows = {f"{k[0]}|{k[1]}|{int(k[2])}": summary(v) for k, v in runs.items()}
    tbl = pd.DataFrame(rows).T
    cols = ["window", "cagr", "sharpe", "vol", "max_dd", "turnover", "cost_sr_10", "precost_sharpe", "spy_sharpe",
            "spy_dd", "ret_2008", "ret_2020", "ret_2022", "ret_covid_crash", "ret_2000_02"]
    print(tbl[cols].to_string(float_format=lambda x: f"{x:+.3f}"))

    # correlations
    cors = {}
    for wname in windows:
        r, b = runs[("r3_1", wname, 5.0)], runs[("b1_spy", wname, 5.0)]
        cors[f"r3_1|{wname}"] = {"vs_b1_daily": corr(r["eq"], b["eq"]), "vs_spy_daily": corr(r["eq"], r["beq"]),
                                 "vs_b1_monthly": corr(r["eq"], b["eq"], True)}
    for wname in w32:
        sl, bl, b = runs[("r3_2_sleeve", wname, 5.0)], runs[("r3_2_blend", wname, 5.0)], runs[("b1_multi", wname, 5.0)]
        cors[f"r3_2|{wname}"] = {"sleeve_vs_b1_daily": corr(sl["eq"], b["eq"]),
                                 "sleeve_vs_b1_monthly": corr(sl["eq"], b["eq"], True),
                                 "sleeve_vs_spy_daily": corr(sl["eq"], sl["beq"]),
                                 "blend_vs_b1_daily": corr(bl["eq"], b["eq"])}
    print("correlations:", json.dumps(cors, indent=1))

    # verdicts
    T = lambda k, w, b: rows[f"{k}|{w}|{b}"]   # noqa: E731
    v1 = {}
    for b in (5, 10):
        r, c = T("r3_1", "predev", b), T("b1_spy", "predev", b)
        v1[f"predev_sharpe_ge_b1@{b}"] = r["sharpe"] >= c["sharpe"]
        v1[f"predev_dd_le_b1@{b}"] = r["max_dd"] >= c["max_dd"]
    r5 = T("r3_1", "predev", 5)
    v1["speed_limit"] = r5["cost_sr_10"] <= (0.75 * r5["precost_sharpe"]) / 3
    v1["dev_noninferior"] = T("r3_1", "dev", 5)["sharpe"] >= T("b1_spy", "dev", 5)["sharpe"] - 0.10
    v1["PASS"] = all(v1.values())
    v2 = {}
    for b in (5, 10):
        bl, c = T("r3_2_blend", "predev", b), T("b1_multi", "predev", b)
        v2[f"predev_sharpe_gt_b1@{b}"] = bl["sharpe"] > c["sharpe"]
        v2[f"predev_2008_gt_b1@{b}"] = bl["ret_2008"] > c["ret_2008"]
    v2["predev_corr_lt_0.5"] = cors["r3_2|predev"]["sleeve_vs_b1_daily"] < 0.5
    s5 = T("r3_2_sleeve", "predev", 5)
    v2["speed_limit"] = s5["cost_sr_10"] <= (0.75 * s5["precost_sharpe"]) / 3
    v2["dev_noninferior"] = T("r3_2_blend", "dev", 5)["sharpe"] >= T("b1_multi", "dev", 5)["sharpe"] - 0.10
    v2["dev_corr_lt_0.5"] = cors["r3_2|dev"]["sleeve_vs_b1_daily"] < 0.5
    v2["PASS"] = all(v2.values())
    print("R3-1 verdict:", v1, "\nR3-2 verdict:", v2)

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"diag": diag, "rows": rows, "cors": cors, "v1": {k: bool(x) for k, x in v1.items()},
                       "v2": {k: bool(x) for k, x in v2.items()}, "r32_start": str(r32_start.date())},
                      f, indent=1, default=str)

    if a.log:
        names = {"r3_1": ("R3-1 trial (prereg round3_spy_carver.md)", ""),
                 "b1_spy": ("comparator for R3-1 (B1 re-run, same data/window)", ""),
                 "r3_2_blend": ("R3-2 trial: B1+trend 70/30 risk (prereg round3_etf_trend_sleeve.md)", ""),
                 "r3_2_sleeve": ("R3-2 standalone sleeve (prereg round3_etf_trend_sleeve.md)", ""),
                 "b1_multi": ("comparator for R3-2 (B1 re-run, same window)", "")}
        for (k, wname, bps), run in runs.items():
            if k == "b1_multi" and wname == "dev":
                continue                      # identical to the b1_spy DEV run, logged once
            kind = "stress" if bps > 5 else (PREDEV_KIND if wname.startswith("predev") else "dev")
            st = run["strategy"]
            note = f"{names[k][0]}; window={wname}; weights causal on full history ≤ window end"
            if k == "r3_1":
                note += f"; FDM={fdm:.4f} est. on VFINX < {FDM_END}"
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   bps, UNIVERSE, note))
        print("logged", sum(1 for k in runs if not (k[0] == "b1_multi" and k[1] == "dev")), "rows")


if __name__ == "__main__":
    main()
