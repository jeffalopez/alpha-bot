"""Round-5 EXPLORATION: R4-1 core portfolio levered to SPY's trailing vol (prereg round5_core_levered.md).

  PYTHONPATH=src .venv/bin/python scripts/round5_core_levered.py [--log] [--out results.json] [--report md]

Leverage is a policy change Jeff hasn't approved: this is information only, never deployable. Two
implementations (`backtest/leverage.py`): (a) margin loan at T-bill + 2.6 pp, daily act/360 accrual,
30% maintenance with forced deleveraging; (b) the SPY leg via a synthetic 2× daily ETF (2·r_SPY −
r_cash − 0.89%/yr). Windows: PRE_DEV 1993-01-29 → 2015, R4-1 primary 2007-02-28 → 2015, DEV 2016–2022;
margin stress 1987 / 2008 / 2020 on the full 1980–2022 longhist history (rehearsal, not logged).
Everything is computed first and logged only at the end (`--log`). Run once; re-running with --log adds
trials: don't.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.leverage import (
    gap_to_call,
    margin_weights,
    simulate_margin,
    sso_weights,
    synthetic_2x,
    vol_match_leverage,
)
from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, trial_stats
from alpha_bot.backtest.vector import Panels, benchmark_equity, run_vector_backtest
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS, _simulate
from alpha_bot.strategies.round4 import CorePortfolio

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)+SSO(synthetic 2x SPY)"
SSO = "SSO"
SPEC = {"vol_window": 252, "min_obs": 126, "band": 0.10, "cap": 2.0, "decisions": "month_end",
        "spread": 0.026, "maintenance": 0.30, "reset_ratio": 0.50, "sso_fee": 0.0089}
WINDOWS = {"predev": (PRE_DEV[0], PRE_DEV[1]), "primary": (pd.Timestamp("2007-02-28"), PRE_DEV[1]),
           "dev": (DEV[0], DEV[1])}
EPISODES = {"1987": ("1987-08-25", "1987-12-04"), "2008": ("2007-10-09", "2009-03-09"),
            "2020": ("2020-02-19", "2020-03-23")}


def with_sso(d: Panels) -> Panels:
    x = synthetic_2x(d.open["SPY"], d.close["SPY"], d.close[CASH], fee=SPEC["sso_fee"])
    f = {k: getattr(d, k).assign(**{SSO: x[k]}) for k in ("open", "high", "low", "close", "volume")}
    return Panels(**f, benchmark=d.benchmark, meta=dict(d.meta))


def build(data: Panels, end) -> dict:
    """Causal core weights, leverage and both levered weight panels on data ≤ end."""
    d = data.clip(end=end)
    core = CorePortfolio()
    w = core.weights(d)
    reb = pd.DatetimeIndex(core.rebalance)
    r_core = _simulate(w, d, reb, 5.0)
    r_spy = d.close["SPY"].pct_change(fill_method=None)
    L, ch = vol_match_leverage(r_core, r_spy, month_end_decisions(d), window=SPEC["vol_window"],
                               min_obs=SPEC["min_obs"], band=SPEC["band"], cap=SPEC["cap"])
    wa = margin_weights(w, L, CASH, gross_cap=SPEC["cap"])
    db = with_sso(d)
    wb = sso_weights(w.assign(**{SSO: 0.0}), L, "SPY", SSO, CASH, cap=SPEC["cap"])
    return {"d": d, "db": db, "w": w, "reb": reb, "L": L, "L_changes": ch, "wa": wa, "wb": wb,
            "reb_all": reb.union(ch)}


def run_window(b: dict, start, bps: float) -> dict:
    d, db = b["d"], b["db"]
    s0 = d.index[d.index >= pd.Timestamp(start)][0]
    first = pd.DatetimeIndex([s0])
    risky = list(b["wa"].columns)
    r_cash = d.close[CASH].pct_change(fill_method=None)
    ma = simulate_margin(b["wa"], d.open[risky], d.close[risky], r_cash, rebalance=b["reb_all"].union(first),
                         start=s0, slippage_bps=bps, band=0.002, spread=SPEC["spread"],
                         maintenance=SPEC["maintenance"], reset_ratio=SPEC["reset_ratio"], gross_cap=SPEC["cap"])
    sb = run_vector_backtest(b["wb"], db.open, db.close, start=s0, slippage_bps=bps, band=0.002,
                             rebalance=b["reb_all"].union(first))
    co = run_vector_backtest(b["w"], d.open, d.close, start=s0, slippage_bps=bps, band=0.002,
                             rebalance=b["reb"].union(first))
    beq = benchmark_equity(d, start=s0, slippage_bps=bps)
    cash_eq = d.close[CASH].loc[s0:]
    out = {"s0": s0, "bps": bps, "beq": beq, "cash": cash_eq, "runs": {}}
    for k, eq, res in (("margin", ma.equity, ma), ("sso", sb.equity, sb), ("core", co.equity, co)):
        out["runs"][k] = {"eq": eq, "res": res, "m": compute_metrics(eq, beq), "bm": compute_metrics(beq)}
    out["margin"] = ma
    out["sso_weight"] = sb.weights[SSO]
    out["L"] = b["L"].loc[s0:]
    return out


def excess_sharpe(eq: pd.Series, cash: pd.Series) -> float:
    r = eq.pct_change() - cash.reindex(eq.index).pct_change()
    r = r.dropna()
    return float(r.mean() / r.std() * math.sqrt(252)) if r.std() > 0 else float("nan")


def summarize(o: dict) -> dict:
    rows = {}
    bm = compute_metrics(o["beq"])
    for k, r in o["runs"].items():
        m = r["m"]
        rows[k] = {"cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
                   "sharpe_ex_tbill": excess_sharpe(r["eq"], o["cash"]),
                   "turnover": r["res"].annual_turnover}
    rows["spy"] = {"cagr": bm.cagr, "sharpe": bm.sharpe, "vol": bm.volatility, "max_dd": bm.max_drawdown,
                   "sharpe_ex_tbill": excess_sharpe(o["beq"], o["cash"]), "turnover": 0.0}
    ma = o["margin"]
    rows["margin"].update({"mean_L": float(o["L"].mean()), "mean_gross": float(ma.gross.mean()),
                           "max_gross": float(ma.gross.max()), "financing_drag": ma.financing_drag(),
                           "margin_calls": int(len(ma.calls)), "min_ratio": float(ma.ratio.min()),
                           "wiped_out": str(ma.wiped_out) if ma.wiped_out is not None else None})
    rows["sso"].update({"mean_sso_weight": float(o["sso_weight"].mean()),
                        "max_sso_weight": float(o["sso_weight"].max())})
    return rows


def episode_stats(eq: pd.Series, a: str, b: str) -> dict:
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    before = eq.loc[:a - pd.Timedelta(days=1)]
    base = before.iloc[-1] if len(before) else eq.iloc[0]
    seg = pd.concat([pd.Series([base]), eq.loc[a:b]])
    r = eq.pct_change().loc[a:b]
    return {"ret": float(seg.iloc[-1] / base - 1), "max_dd": float((seg / seg.cummax() - 1).min()),
            "worst_day": float(r.min())}


def stress(data: Panels) -> dict:
    """Full-history (1980–2022) run of both implementations from the core's first active decision;
    margin/maintenance diagnostics inside each episode. Rehearsal: not a trial, not logged."""
    b = build(data, DEV[1])
    w = b["w"]
    active = b["reb"][(w.reindex(b["reb"]).drop(columns=[CASH]).sum(axis=1) > 0).to_numpy()]
    o = run_window(b, active[0], 5.0)
    ma = o["margin"]
    gap = gap_to_call(ma.cash, ma.lmv, SPEC["maintenance"])
    out = {"start": str(o["s0"].date()), "episodes": {}}
    for ep, (a, z) in EPISODES.items():
        row = {k: episode_stats(r["eq"], a, z) for k, r in o["runs"].items()}
        row["spy"] = episode_stats(o["beq"], a, z)
        sl = slice(pd.Timestamp(a), pd.Timestamp(z))
        calls = ma.calls[(ma.calls["date"] >= pd.Timestamp(a)) & (ma.calls["date"] <= pd.Timestamp(z))] \
            if len(ma.calls) else ma.calls
        row["margin_diag"] = {"L_at_start": float(o["L"].loc[:a].iloc[-1]),
                              "gross_at_start": float(ma.gross.loc[:a].iloc[-1]),
                              "max_gross": float(ma.gross.loc[sl].max()), "min_ratio": float(ma.ratio.loc[sl].min()),
                              "calls": int(len(calls)), "min_gap_to_call": float(gap.loc[sl].min()),
                              "gap_to_call_at_start": float(gap.loc[:a].iloc[-1])}
        row["sso_weight_at_start"] = float(o["sso_weight"].loc[:a].iloc[-1])
        out["episodes"][ep] = row
    full = summarize(o)
    out["full"] = full
    out["all_calls"] = [] if ma.calls.empty else [
        {"date": str(r.date.date()), "when": r.when, "ratio": round(float(r.ratio), 4)} for r in ma.calls.itertuples()]
    out["wiped_out"] = str(ma.wiped_out) if ma.wiped_out is not None else None
    return out


def fmt(x, pct=True):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{x:+.1%}" if pct else f"{x:.2f}"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--report", default=None, help="markdown summary path")
    a = ap.parse_args(argv)

    data = long_panels(list(TREND_ASSETS) + [CASH], end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    built = {"predev": build(data, PRE_DEV[1]), "dev": build(data, DEV[1])}
    built["primary"] = built["predev"]
    results, tables = {}, {}
    for wname, (s, _) in WINDOWS.items():
        results[(wname, 5.0)] = run_window(built[wname], s, 5.0)
    results[("predev", 10.0)] = run_window(built["predev"], WINDOWS["predev"][0], 10.0)
    for key, o in results.items():
        tables[f"{key[0]}|{int(key[1])}"] = summarize(o)
    st = stress(data)

    L = []
    for key, rows in tables.items():
        L.append(f"\n### {key}  (start {results[tuple([key.split('|')[0], float(key.split('|')[1])])]['s0'].date()})")
        L.append("| | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD | Turnover |")
        L.append("|---|---|---|---|---|---|---|")
        for k in ("margin", "sso", "core", "spy"):
            r = rows[k]
            L.append(f"| {k} | {fmt(r['cagr'])} | {fmt(r['sharpe'], False)} | {fmt(r['sharpe_ex_tbill'], False)} | "
                     f"{fmt(r['vol'])} | {fmt(r['max_dd'])} | {fmt(r['turnover'], False)} |")
        m = rows["margin"]
        L.append(f"margin: mean L {m['mean_L']:.2f}, mean gross {m['mean_gross']:.2f} (max {m['max_gross']:.2f}), "
                 f"financing drag {m['financing_drag']:.2%}/yr of equity, calls {m['margin_calls']}, "
                 f"min equity/LMV {m['min_ratio']:.2f}; sso: mean weight {rows['sso']['mean_sso_weight']:.2f}")
    L.append(f"\n### stress (full history from {st['start']}, 5 bps)")
    for ep, row in st["episodes"].items():
        L.append(f"- {ep}: " + "; ".join(f"{k} ret {fmt(row[k]['ret'])} dd {fmt(row[k]['max_dd'])} "
                                          f"worst day {fmt(row[k]['worst_day'])}"
                                          for k in ("margin", "sso", "core", "spy")))
        L.append(f"  margin diag: {json.dumps({k: round(v, 4) for k, v in row['margin_diag'].items()})}; "
                 f"SSO weight at start {row['sso_weight_at_start']:.3f}")
    L.append(f"- all margin calls 1980–2022: {st['all_calls']}; wiped out: {st['wiped_out']}")
    f = st["full"]
    L.append("- full-history: " + "; ".join(f"{k} CAGR {fmt(f[k]['cagr'])} Sharpe {fmt(f[k]['sharpe'], False)} "
                                            f"DD {fmt(f[k]['max_dd'])}" for k in ("margin", "sso", "core", "spy")))
    text = "\n".join(L)
    print(text)

    # pre-committed reading (prereg §7): levered core "beats SPY after financing" iff, for implementation (a),
    # CAGR > SPY and Sharpe ≥ SPY on BOTH the PRE_DEV 1993–2015 and DEV windows at 5 bps.
    verdict = {}
    for impl in ("margin", "sso"):
        verdict[impl] = {w: {"cagr_gt_spy": tables[f"{w}|5"][impl]["cagr"] > tables[f"{w}|5"]["spy"]["cagr"],
                             "sharpe_ge_spy": tables[f"{w}|5"][impl]["sharpe"] >= tables[f"{w}|5"]["spy"]["sharpe"],
                             "dd_le_spy": tables[f"{w}|5"][impl]["max_dd"] >= tables[f"{w}|5"]["spy"]["max_dd"]}
                         for w in ("predev", "dev", "primary")}
    beats = all(verdict["margin"][w]["cagr_gt_spy"] and verdict["margin"][w]["sharpe_ge_spy"]
                for w in ("predev", "dev"))
    print("verdict:", json.dumps(verdict, indent=1), "\nLEVERED CORE (margin) BEATS SPY AFTER FINANCING:", beats)

    logged = []
    if a.log:
        base = {"base": "core_portfolio", "base_params": CorePortfolio().params, **SPEC}
        for key, o in results.items():
            wname, bps = key
            for impl in ("margin", "sso", "core"):
                if impl == "core" and bps != 5.0:
                    continue
                run = o["runs"][impl]
                if impl == "core":
                    name, params = "core_portfolio", CorePortfolio().params
                    kind = "exploration" if wname == "predev" else "rerun"
                    note = (f"comparator for round-5 levered core; window={wname}; unlevered R4-1 spec "
                            f"({'new window, not in R4-1 prereg' if wname == 'predev' else 'identical spec re-run'})")
                else:
                    name = f"core_levered_{impl}"
                    params = {**base, "impl": impl}
                    kind = "exploration" if bps == 5.0 else "stress"
                    note = (f"round-5 EXPLORATION (prereg round5_core_levered.md), leverage NOT approved, info only; "
                            f"window={wname}; weights causal on full history ≤ window end")
                rets = pd.DataFrame({"ret": run["eq"].pct_change(), "bench": o["beq"].pct_change()}).dropna()
                row = log_trial(_metrics_row(name, params, kind, run["eq"], o["beq"], run["m"], run["bm"], run["res"],
                                             bps, UNIVERSE, note), returns=rets)
                logged.append(row)
        print("logged", len(logged), "rows;", sum(1 for r in logged if r["kind"] != "rerun"), "trials")
        print("registry trial_stats():", trial_stats())

    payload = {"spec": SPEC, "tables": tables, "stress": st, "verdict": verdict, "beats_spy": beats,
               "starts": {f"{k[0]}|{int(k[1])}": str(v["s0"].date()) for k, v in results.items()}}
    if a.out:
        Path(a.out).write_text(json.dumps(payload, indent=1, default=lambda x: bool(x) if isinstance(x, np.bool_)
                                          else str(x)))
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text("# Round 5 exploration: levered core portfolio (generated)\n\n"
                                  "Prereg `research/prereg/round5_core_levered.md`. Information only: leverage is not "
                                  "approved.\n" + text + f"\n\nBeats SPY after financing (pre-committed reading): "
                                  f"**{beats}**\n")


if __name__ == "__main__":
    main()
