"""R7-1 `core_growth`: the single pre-registered run (research/prereg/round7_growth.md, committed before this
script existed). Each part is one window, run once; its registry rows are logged right after that part
succeeds (`--log`), so a crash in a later part never leaves a partial part in the registry.

  PYTHONPATH=src:scripts .venv/bin/python scripts/round7_growth.py [--log] [--out results.json] \
      [--parts check,predev,intl,deep,dev,stress]

- check: synthetic vs actual leveraged-ETF returns on the overlap 2010–2022 (data check, not logged).
- predev (gate): PRE_DEV 1993-01-29 → 2015-12-31 at 10 bps (5 / 20 reported), plateau ±25% on σ*, gross cap,
  vol window; unlevered core comparator; SPA (reported); speed limit (bar).
- intl (gate): 7 country ETFs 2000-01-03 → 2022-12-30 at 10 bps; country leg via a synthetic 2× fund.
- deep (report): 1970–1992 monthly proxy (the R4-1 core proxy levered monthly, prereg §7).
- dev (report): DEV 2016-01-04 → 2022-12-30 at 10 bps.
- stress (report, not logged): 1980–2022 at 5 bps: episodes, worst day, analytic one-day shocks on the held
  book, block-bootstrap p99 1-year drawdown → reports/stress/core_growth.md.

Never touches the holdout: every loader refuses dates ≥ 2023-01-01.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from robustness_gates import clean, deep_history

from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND
from alpha_bot.backtest.research import (
    DEV,
    _metrics_row,
    deflated_sharpe,
    log_trial,
    probabilistic_sharpe,
    return_moments,
    trial_stats,
)
from alpha_bot.backtest.stress import EPISODES, bootstrap_table, episode_table, longest_underwater
from alpha_bot.backtest.validation import excess_matrix, spa_test, spa_vol_matched, speed_limit_from_returns
from alpha_bot.backtest.vector import benchmark_equity, rebalance_dates, run_vector_backtest
from alpha_bot.data.levered import (
    FUNDS,
    country_fund,
    fund_map,
    load_fund_bars,
    synthetic_fund,
    tracking_check,
    with_funds,
)
from alpha_bot.data.longhist import CASH, COUNTRY_ETFS, country_panels, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.robustness import country_core
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import R3_1_FDM, CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)+levered ETFs (actual from inception, synthetic before)"
GATE_BPS = 10.0
INTL_WINDOW = (pd.Timestamp("2000-01-01"), DEV[1])
DEEP_WINDOW = ("1970-01-31", "1992-12-31")
PLATEAU = {"sigma_target=15%": {"sigma_target": 0.15}, "sigma_target=25%": {"sigma_target": 0.25},
           "gross_cap=1.875": {"gross_cap": 1.875}, "gross_cap=3.125": {"gross_cap": 3.125},
           "vol_window=47": {"vol_window": 47}, "vol_window=79": {"vol_window": 79}}
FUND_SYMS = [f.symbol for f in FUNDS.values()]
CORR_ONE_DAY = {"SPY": -0.08, "EFA": -0.08, "TLT": -0.05, "IEF": -0.03, "GLD": -0.05, "DBC": -0.06}
DAY_1987 = {"SPY": -0.205, "EFA": -0.205}          # Black Monday on the equity legs, bonds/gold flat
DEEP_FEE = 0.005 + 0.010 / 2                       # prereg §7: spread + 1.0% fee on ≈ ½ capital per unit of L − 1


# ===================================================================== helpers
def excess_sharpe(r: pd.Series, rc: pd.Series, ppy: int = 252) -> float:
    x = (r - rc.reindex(r.index)).dropna()
    return float(x.mean() / x.std() * math.sqrt(ppy)) if x.std() > 0 else float("nan")


def yearly(eq: pd.Series) -> dict[int, float]:
    ye = eq.groupby(eq.index.year).last()
    out = ye.pct_change()
    out.iloc[0] = ye.iloc[0] / eq.iloc[0] - 1
    return {int(k): float(v) for k, v in out.items()}


def growth_data(end, *, country: str | None = None, start=None):
    """Underlying longhist panel (+ country ETF) with the fund columns spliced on (actual + synthetic)."""
    if country is None:
        p = long_panels(list(TREND_ASSETS) + [CASH], start=start, end=end, extend=True)
        funds = dict(FUNDS)
    else:
        p = country_panels(country, list(TREND_ASSETS) + [CASH], start=start, end=end, extend=True)
        funds = {**FUNDS, country: country_fund(country)}
    actual = load_fund_bars(FUND_SYMS, end=end)
    d = with_funds(p, funds, CASH, actual=actual)
    d.meta = {**d.meta, "calendar": d.index}
    return d, funds


class Spec:
    """Weights computed once (causal on data ≤ end), backtested at several costs."""

    def __init__(self, strategy, data, end):
        self.strategy = strategy
        self.d = data.clip(end=end)
        self.w = strategy.weights(self.d)
        self.reb = pd.DatetimeIndex(rebalance_dates(self.d.index, strategy.rebalance))
        self.last = dict(getattr(strategy, "last", {}))

    def run(self, start, bps: float) -> dict:
        d = self.d
        s0 = d.index[d.index >= pd.Timestamp(start)][0]
        res = run_vector_backtest(self.w, d.open, d.close, start=s0, slippage_bps=bps, band=0.002,
                                  rebalance=self.reb.union(pd.DatetimeIndex([s0])))
        beq = benchmark_equity(d, start=s0, slippage_bps=bps)
        rc = d.close[CASH].pct_change().loc[s0:]
        return {"strategy": self.strategy, "res": res, "eq": res.equity, "beq": beq, "bps": bps, "rc": rc,
                "m": compute_metrics(res.equity, beq, rf=rc), "bm": compute_metrics(beq, rf=rc), "spec": self}


def describe(run: dict, label="SPY") -> dict:
    m, bm, res = run["m"], run["bm"], run["res"]
    r, rb, rc = run["eq"].pct_change().dropna(), run["beq"].pct_change().dropna(), run["rc"]
    out = {"window": f"{run['eq'].index[0].date()} → {run['eq'].index[-1].date()}", "bps": run["bps"],
           "cagr": m.cagr, "sharpe": m.sharpe, "excess_sharpe": excess_sharpe(r, rc), "vol": m.volatility,
           "max_dd": m.max_drawdown, "turnover": res.annual_turnover, "worst_day": float(r.min()),
           "worst_day_date": str(r.idxmin().date()), "longest_underwater": longest_underwater(run["eq"]),
           f"{label}_cagr": bm.cagr, f"{label}_sharpe": bm.sharpe, f"{label}_excess_sharpe": excess_sharpe(rb, rc),
           f"{label}_vol": bm.volatility, f"{label}_max_dd": bm.max_drawdown, f"{label}_worst_day": float(rb.min()),
           "years": yearly(run["eq"]), f"{label}_years": yearly(run["beq"])}
    last = run["spec"].last
    if "diag" in last:
        s0, s1 = run["eq"].index[0], run["eq"].index[-1]
        g = last["diag"]["gross"].loc[s0:s1]
        L = last["leverage"].loc[s0:s1]
        fw = res.weights[[c for c in res.weights.columns if c in set(fund_symbols_of(run["strategy"]))]].sum(axis=1)
        cw = res.weights[CASH] if CASH in res.weights else pd.Series(0.0, index=res.weights.index)
        out.update({"mean_L": float(L.mean()), "max_L": float(L.max()), "min_L": float(L.min()),
                    "mean_gross_target": float(g.mean()), "max_gross_target": float(g.max()),
                    "share_days_gross_at_cap": float((g >= run["strategy"].params["gross_cap"] - 1e-9).mean()),
                    "mean_fund_weight": float(fw.mean()), "max_fund_weight": float(fw.max()),
                    "mean_cash_weight": float(cw.mean()), "L_changes_per_year":
                    float(((last["L_changes"] >= s0) & (last["L_changes"] <= s1)).sum() / (len(L) / 252))})
    return out


def fund_symbols_of(strategy) -> list[str]:
    return strategy.fund_symbols() if hasattr(strategy, "fund_symbols") else []


def rets(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()


def log_run(run: dict, kind: str, note: str, universe: str = UNIVERSE) -> dict:
    st = run["strategy"]
    return log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                  run["bps"], universe, note), returns=rets(run))


# ===================================================================== data check
def part_check() -> dict:
    p = long_panels(list(TREND_ASSETS) + [CASH], end=DEV[1], extend=True)
    actual = load_fund_bars(FUND_SYMS, end=DEV[1])
    out = {}
    for u, f in FUNDS.items():
        syn = synthetic_fund(p.open[u], p.close[u], p.close[CASH], f.multiple, f.fee)
        a = actual[f.symbol].reindex(p.index).dropna(subset=["close"])
        out[f.symbol] = {"underlying": u, "multiple": f.multiple, "fee": f.fee, "first_bar": str(a.index[0].date()),
                         **tracking_check(a, syn, "2010-01-01", DEV[1])}
    return out


# ===================================================================== (a) PRE_DEV gate + plateau
def part_predev(log: bool) -> dict:
    data, _ = growth_data(PRE_DEV[1])
    start = PRE_DEV[0]
    center = Spec(CoreGrowth(), data, PRE_DEV[1])
    runs = {("center", b): center.run(start, b) for b in (5.0, 10.0, 20.0)}
    for label, kw in PLATEAU.items():
        runs[(label, GATE_BPS)] = Spec(CoreGrowth(**kw), data, PRE_DEV[1]).run(start, GATE_BPS)
    core = Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), PRE_DEV[1])
    runs[("core", GATE_BPS)] = core.run(start, GATE_BPS)
    rows = {f"{k}@{b:g}": describe(r) for (k, b), r in runs.items()}
    c = rows["center@10"]
    c10 = runs[("center", GATE_BPS)]
    r, rb = c10["eq"].pct_change().dropna(), c10["beq"].pct_change().dropna()
    sl = speed_limit_from_returns(r, c10["res"].annual_turnover, cost_bps=GATE_BPS, slippage_bps_in_returns=GATE_BPS,
                                  bench=rb, basis="excess")
    plateau = {k: {"excess_sharpe_ge_spy": rows[f"{k}@10"]["excess_sharpe"] >= rows[f"{k}@10"]["SPY_excess_sharpe"],
                   "dd_le_spy": abs(rows[f"{k}@10"]["max_dd"]) <= abs(rows[f"{k}@10"]["SPY_max_dd"])}
               for k in PLATEAU}
    bars = {"cagr_ge_spy_plus_2pp": c["cagr"] >= c["SPY_cagr"] + 0.02,
            "excess_sharpe_ge_spy": c["excess_sharpe"] >= c["SPY_excess_sharpe"],
            "max_dd_le_spy": abs(c["max_dd"]) <= abs(c["SPY_max_dd"]),
            "speed_limit_10bps_excess": bool(sl.passes),
            "plateau_all_neighbors": all(all(v.values()) for v in plateau.values())}
    fam = {"core_growth|center": rets(c10), **{f"core_growth|{k}": rets(runs[(k, GATE_BPS)]) for k in PLATEAU}}
    spa = spa_test(excess_matrix(fam), n_boot=2000)
    spa_vm = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000, mode="vol_matched")   # legacy rf = 0
    spa_vmrf = spa_vol_matched(fam, n_boot=2000)   # default since audit 2026-11: leverage financed at T-bills
    ex = (r - rb.reindex(r.index)).dropna()
    sk, ku = return_moments(ex)
    sr_ex = float(ex.mean() / ex.std())
    n_trials, sr_var = trial_stats()
    reported = {"spa_excess_p": spa.p_spa_consistent, "spa_volmatched_p": spa_vm.p_spa_consistent,
            "spa_volmatched_rf_p": spa_vmrf.p_spa_consistent,
                "psr_excess_vs_spy": probabilistic_sharpe(sr_ex, len(ex), sk, ku),
                "dsr_excess_vs_spy": deflated_sharpe(sr_ex, len(ex), max(n_trials, 2), sr_var, sk, ku),
                "excess_vs_spy_sharpe_ann": sr_ex * math.sqrt(252), "registry_N": n_trials,
                "speed_limit": {"cost_sharpe": sl.cost_sharpe, "limit": sl.limit,
                                "pre_cost_sharpe": sl.pre_cost_sharpe},
                "sharpe_20bps_gt_spy": rows["center@20"]["sharpe"] > rows["center@20"]["SPY_sharpe"],
                "corr_with_spy": float(pd.concat([r, rb], axis=1).dropna().corr().iloc[0, 1])}
    episodes = episode_table({"growth": c10["eq"], "core": runs[("core", GATE_BPS)]["eq"], "SPY": c10["beq"]},
                             EPISODES)
    out = {"window": c["window"], "rows": rows, "bars": {k: bool(v) for k, v in bars.items()},
           "plateau": {k: {kk: bool(vv) for kk, vv in v.items()} for k, v in plateau.items()},
           "PASS": bool(all(bars.values())), "bar_values": {"cagr_floor": c["SPY_cagr"] + 0.02,
                                                            "spy_excess_sharpe": c["SPY_excess_sharpe"],
                                                            "spy_max_dd": c["SPY_max_dd"]},
           "reported": reported, "episodes": episodes.to_dict(orient="records")}
    if log:
        for (k, b), run in runs.items():
            if k == "center":
                kind = PREDEV_KIND if b == GATE_BPS else "stress"
                note = f"R7-1 core_growth PRE_DEV {'gate' if b == GATE_BPS else 'report'} @{b:g} bps (prereg round7)"
            elif k == "core":
                kind, note = "rerun", "unlevered R4-1 core comparator for R7-1 PRE_DEV @10 bps (identical spec)"
            else:
                kind, note = "plateau", f"R7-1 plateau {k} PRE_DEV @10 bps (prereg round7 §5)"
            log_run(run, kind, note)
        out["logged"] = len(runs)
    return out


# ===================================================================== (b) international gate
def part_intl(log: bool) -> dict:
    out, runs = {}, {}
    for c in COUNTRY_ETFS:
        data, funds = growth_data(INTL_WINDOW[1], country=c)
        st = CoreGrowth(core=country_core(R3_1_FDM, c), funds=fund_map(funds))
        run = Spec(st, data, INTL_WINDOW[1]).run(INTL_WINDOW[0], GATE_BPS)
        runs[c] = run
        d = describe(run, "bh")
        out[c] = {"country": COUNTRY_ETFS[c], **{k: v for k, v in d.items() if not k.endswith("years")},
                  "ret_2008": d["years"].get(2008), "bh_2008": d["bh_years"].get(2008),
                  "win_cagr": bool(d["cagr"] > d["bh_cagr"]), "win_dd": bool(abs(d["max_dd"]) <= abs(d["bh_max_dd"]))}
    us, _ = growth_data(INTL_WINDOW[1])
    runs["SPY"] = Spec(CoreGrowth(), us, INTL_WINDOW[1]).run(INTL_WINDOW[0], GATE_BPS)
    d = describe(runs["SPY"], "bh")
    us_ref = {"country": "United States (reference, not part of the gate)",
              **{k: v for k, v in d.items() if not k.endswith("years")}}
    n_c = sum(v["win_cagr"] for v in out.values())
    n_d = sum(v["win_dd"] for v in out.values())
    bars = {"cagr_wins_ge_5": n_c >= 5, "dd_wins_ge_5": n_d >= 5}
    res = {"window": f"{INTL_WINDOW[0].date()} → {INTL_WINDOW[1].date()}", "bps": GATE_BPS, "countries": out,
           "us_reference": us_ref, "cagr_wins": n_c, "dd_wins": n_d, "bars": {k: bool(v) for k, v in bars.items()},
           "PASS": bool(all(bars.values()))}
    if log:
        for c, run in runs.items():
            note = (f"R7-1 international {c} ({COUNTRY_ETFS.get(c, 'US reference')}); country leg via synthetic 2x; "
                    f"bench = {c} B&H; cash = US T-bills")
            log_run(run, "robustness_intl", note, f"longhist_yahoo_{c}+trend_assets+levered ETFs+CASH(DTB3)")
        res["logged"] = len(runs)
    return res


# ===================================================================== (c) deep history (report)
def lever_monthly(r_core: pd.Series, r_cash: pd.Series, sigma_target=0.20, cap=2.5, window=12, min_obs=6,
                  bps=GATE_BPS) -> tuple[pd.Series, pd.Series]:
    """Prereg §7 monthly proxy: L set at month-end t from the trailing 12 monthly core returns, applied to t+1."""
    sig = r_core.rolling(window, min_periods=min_obs).std() * math.sqrt(12)
    L = (sigma_target / sig).clip(upper=cap).shift(1).fillna(1.0)
    rc = r_cash.reindex(r_core.index).fillna(0.0)
    cost = (L - 1).clip(lower=0) * DEEP_FEE / 12 + L.diff().abs().fillna(0) * bps / 1e4
    return (L * r_core - (L - 1) * rc - cost).rename("growth_proxy"), L


def part_deep(log: bool) -> dict:
    dh = deep_history(R3_1_FDM)
    s = dh["_series"]
    core = s["Core proxy (B1 + R3-1 daily, trend monthly, allocator)"]
    from alpha_bot.backtest import monthly_proxy as mp
    from alpha_bot.data import deephist
    M = deephist.load_deep_history("1992-12-31")["monthly"]
    g, L = lever_monthly(core.dropna(), M["CASH"])
    a, b = DEEP_WINDOW
    series = {"Growth proxy (core × L, monthly)": g, "Core proxy": core, "Market (French Mkt, buy & hold)": M["EQUITY"],
              "T-bills (CASH)": M["CASH"]}
    eps = {"1973-01 → 1974-09 bear": ("1973-01-31", "1974-09-30"), "1987-08 → 1987-11 crash": ("1987-08-31",
           "1987-11-30"), "1970s": ("1970-01-31", "1979-12-31"), "1980-01 → 1992-12": ("1980-01-31", "1992-12-31")}
    table = {}
    for k, r in series.items():
        st = mp.stats(r, a, b)
        st["excess_sharpe"] = excess_sharpe(r.loc[a:b], M["CASH"], 12)
        st["real_cagr"] = mp.real_cagr(r, M["CPI"], a, b)
        st["episodes"] = {e: mp.period_return(r, s0, s1) for e, (s0, s1) in eps.items()}
        table[k] = st
    gk, mk = "Growth proxy (core × L, monthly)", "Market (French Mkt, buy & hold)"
    reading = bool(table[gk]["cagr"] > table[mk]["cagr"] and table[gk]["excess_sharpe"] >= table[mk]["excess_sharpe"])
    out = {"window": f"{a} → {b}", "table": table, "mean_L": float(L.loc[a:b].mean()), "max_L": float(L.loc[a:b].max()),
           "min_L": float(L.loc[a:b].min()), "share_L_at_cap": float((L.loc[a:b] >= 2.5 - 1e-9).mean()),
           "consistent": reading}
    if log:
        st, mkt = table[gk], table[mk]
        r = g.loc[a:b].dropna()
        log_trial({"strategy": "deephist|core_growth", "params": {**CoreGrowth().params, "deep_window_months": 12,
                                                                    "deep_fee": DEEP_FEE},
                   "kind": "robustness_deephist", "period_start": str(r.index[0].date()),
                   "period_end": str(r.index[-1].date()), "n_obs": len(r), "sharpe": round(st["sharpe"], 4),
                   "cagr": round(st["cagr"], 5), "total_return": round(st["total"], 5),
                   "volatility": round(st["vol"], 5), "max_drawdown": round(st["max_dd"], 5),
                   "bench_sharpe": round(mkt["sharpe"], 4), "bench_cagr": round(mkt["cagr"], 5),
                   "sharpe_excess": round(st["excess_sharpe"], 4),
                   "skew": round(float(r.skew()), 4), "kurtosis": round(float(r.kurt() + 3), 4),
                   "slippage_bps": GATE_BPS, "universe": "deephist core proxy (french+dgs10+gold+dtb3) levered monthly",
                   "notes": "R7-1 core_growth deep history 1970-1992, monthly proxy (report only, prereg §7)"})
        out["logged"] = 1
    return out


# ===================================================================== (d) DEV (report)
def part_dev(log: bool) -> dict:
    data, _ = growth_data(DEV[1])
    g = Spec(CoreGrowth(), data, DEV[1]).run(DEV[0], GATE_BPS)
    c = Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), DEV[1]).run(DEV[0], GATE_BPS)
    out = {"growth": describe(g), "core": describe(c),
           "episodes": episode_table({"growth": g["eq"], "core": c["eq"], "SPY": g["beq"]}, EPISODES).to_dict(
               orient="records")}
    if log:
        log_run(g, "dev", "R7-1 core_growth DEV report @10 bps (DEV seen for the core and R5-X1)")
        log_run(c, "rerun", "unlevered R4-1 core comparator for R7-1 DEV @10 bps (identical spec)")
        out["logged"] = 2
    return out


# ===================================================================== stress (report, not logged)
def part_stress(n_paths: int) -> dict:
    data, funds = growth_data(DEV[1], start="1980-01-01")
    st = CoreGrowth()
    spec = Spec(st, data, DEV[1])
    w = spec.w
    first = w.index[(w.drop(columns=[CASH]).sum(axis=1) > 0).to_numpy()][0]
    run = spec.run(first, 5.0)
    core = Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), DEV[1]).run(first, 5.0)
    eq, beq = run["eq"], run["beq"]
    curves = {"growth": eq, "core": core["eq"], "SPY": beq}
    ep = episode_table(curves, EPISODES)
    diag, L = spec.last["diag"], spec.last["leverage"]
    ep_diag = {e.name: {"gross_at_start": float(diag["gross"].loc[:e.start].iloc[-1]),
                        "L_at_start": float(L.loc[:e.start].iloc[-1]),
                        "max_gross": float(diag["gross"].loc[e.start:e.end].max()),
                        "min_gross": float(diag["gross"].loc[e.start:e.end].min()),
                        "worst_day": float(eq.pct_change().loc[e.start:e.end].min()),
                        "spy_worst_day": float(beq.pct_change().loc[e.start:e.end].min())}
               for e in EPISODES if e.start >= eq.index[0]}
    # analytic one-day shocks on the book actually held at each close (no trading inside the day)
    H = run["res"].weights
    mult = {f.symbol: (u, f.multiple) for u, f in funds.items()}

    def shock_loss(sizes: dict[str, float]) -> pd.Series:
        loss = pd.Series(0.0, index=H.index)
        for col in H.columns:
            if col in sizes:
                loss += H[col] * sizes[col]
            elif col in mult and mult[col][0] in sizes:
                loss += H[col] * max(-1.0, mult[col][1] * sizes[mult[col][0]])
        return loss
    shocks = {}
    for name, sizes in (("correlation-1 day", CORR_ONE_DAY), ("1987-style day (SPY/EFA −20.5%)", DAY_1987)):
        s = shock_loss(sizes)
        shocks[name] = {"median": float(s.median()), "p01": float(s.quantile(0.01)), "worst": float(s.min()),
                        "worst_date": str(s.idxmin().date()), "spy": sizes["SPY"]}
    r, rb = eq.pct_change().dropna(), beq.pct_change().dropna()
    bt = bootstrap_table(r, (63, 252, 756), n_paths, 21, 0)
    bbt = bootstrap_table(rb, (63, 252, 756), n_paths, 21, 0)
    full = describe(run)
    worst = {"growth": (float(r.min()), str(r.idxmin().date())), "SPY": (float(rb.min()), str(rb.idxmin().date())),
             "core": (float(core["eq"].pct_change().min()), str(core["eq"].pct_change().idxmin().date()))}
    out = {"start": str(first.date()), "full": {k: v for k, v in full.items() if not k.endswith("years")},
           "core_full": {k: v for k, v in describe(core).items() if not k.endswith("years")},
           "episodes": ep.to_dict(orient="records"), "episode_diag": ep_diag, "shocks": shocks, "worst_day": worst,
           "bootstrap": {f"{h}|{s}": row.to_dict() for (h, s), row in bt.iterrows()},
           "spy_bootstrap": {f"{h}|{s}": row.to_dict() for (h, s), row in bbt.iterrows()},
           "years": full["years"], "spy_years": full["SPY_years"]}
    write_stress_report(out, n_paths)
    return out


def pct(x) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x * 100:+.1f}%"


def write_stress_report(o: dict, n_paths: int) -> Path:
    p = Path(__file__).resolve().parents[1] / "reports" / "stress" / "core_growth.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    f, c = o["full"], o["core_full"]
    L = ["# Stress rehearsal: `core_growth` (R7-1)", "",
         f"Generated by `scripts/round7_growth.py --parts stress`. {o['start']} → 2022-12-30, 5 bps, vector engine "
         "(decide at close, fill next open). Longhist (VFINX/VUSTX/VFITX NAVs before the ETFs; open = close, so "
         "1987 fills land a day late) with leveraged funds synthetic before inception (UPRO 2009, TMF/TYD 2009, UGL "
         "2008, EFO 2009) and actual after. Not a trial: nothing logged.", "",
         "| Curve | CAGR | Vol | Sharpe | Excess Sharpe | Max DD | Worst day | Longest underwater |",
         "|---|---|---|---|---|---|---|---|",
         f"| Growth | {pct(f['cagr'])} | {f['vol']:.1%} | {f['sharpe']:.2f} | {f['excess_sharpe']:.2f} | "
         f"{pct(f['max_dd'])} | {pct(f['worst_day'])} ({f['worst_day_date']}) | {f['longest_underwater']} |",
         f"| Core (unlevered) | {pct(c['cagr'])} | {c['vol']:.1%} | {c['sharpe']:.2f} | {c['excess_sharpe']:.2f} | "
         f"{pct(c['max_dd'])} | {pct(c['worst_day'])} | {c['longest_underwater']} |",
         f"| SPY | {pct(f['SPY_cagr'])} | {f['SPY_vol']:.1%} | {f['SPY_sharpe']:.2f} | {f['SPY_excess_sharpe']:.2f} | "
         f"{pct(f['SPY_max_dd'])} | {pct(f['SPY_worst_day'])} | |", "",
         f"Mean L {f['mean_L']:.2f} (min {f['min_L']:.2f}, max {f['max_L']:.2f}); mean target gross "
         f"{f['mean_gross_target']:.2f} (max {f['max_gross_target']:.2f}, at the 2.5 cap on "
         f"{f['share_days_gross_at_cap']:.0%} of days); mean weight in leveraged funds {f['mean_fund_weight']:.0%} "
         f"(max {f['max_fund_weight']:.0%}); turnover {f['turnover']:.1f}×/yr.", "",
         "## Episodes", "", "| Episode | Growth return / max DD | Core | SPY | Gross at start → min / max | Worst day "
         "(growth / SPY) |", "|---|---|---|---|---|---|"]
    eps = {}
    for row in o["episodes"]:
        eps.setdefault(row["episode"], {})[row["curve"]] = row
    for name, g in eps.items():
        d = o["episode_diag"].get(name, {})
        if "growth" not in g:
            continue
        L.append(f"| {name} | {pct(g['growth']['return'])} / {pct(g['growth']['max_dd'])} | "
                 f"{pct(g['core']['return'])} / {pct(g['core']['max_dd'])} | {pct(g['SPY']['return'])} / "
                 f"{pct(g['SPY']['max_dd'])} | {d.get('gross_at_start', float('nan')):.2f} → "
                 f"{d.get('min_gross', float('nan')):.2f} / {d.get('max_gross', float('nan')):.2f} | "
                 f"{pct(d.get('worst_day'))} / {pct(d.get('spy_worst_day'))} |")
    L += ["", "## One-day shocks on the book actually held (analytic)", "",
          "Loss if the shock hits the next day, on every close of the run (funds move m × their leg, floored at −100%; "
          "no trading inside the day). Without margin, the loss can never exceed the capital.", "",
          "| Shock | Median | 1-in-100 days | Worst (date) |", "|---|---|---|---|"]
    for k, s in o["shocks"].items():
        L.append(f"| {k} | {pct(s['median'])} | {pct(s['p01'])} | {pct(s['worst'])} ({s['worst_date']}) |")
    L += ["", f"## Monte Carlo (block bootstrap, {n_paths:,} paths, 21-day blocks, seed 0)", "",
          "| Horizon | Growth p50 / p95 / p99 max DD | SPY p50 / p95 / p99 |", "|---|---|---|"]
    for key, row in o["bootstrap"].items():
        h, s = key.split("|")
        if s != "max_dd":
            continue
        b = o["spy_bootstrap"][key]
        L.append(f"| {h} sessions | {pct(row['p50'])} / {pct(row['p95'])} / {pct(row['p99'])} | "
                 f"{pct(b['p50'])} / {pct(b['p95'])} / {pct(b['p99'])} |")
    L += ["", "## Calendar years (growth / SPY)", "", " · ".join(
        f"{y} {pct(v)}/{pct(o['spy_years'].get(y))}" for y, v in o["years"].items()), ""]
    p.write_text("\n".join(L))
    return p


# ===================================================================== main
def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--parts", default="check,predev,intl,deep,dev,stress")
    ap.add_argument("--paths", type=int, default=10_000)
    a = ap.parse_args(argv)
    parts = a.parts.split(",")
    prev = json.loads(Path(a.out).read_text()) if a.out and Path(a.out).exists() else {}
    res: dict = dict(prev)
    fns = {"check": lambda: part_check(), "predev": lambda: part_predev(a.log), "intl": lambda: part_intl(a.log),
           "deep": lambda: part_deep(a.log), "dev": lambda: part_dev(a.log), "stress": lambda: part_stress(a.paths)}
    for k in parts:
        res[k] = clean(fns[k]())
        print(f"== {k}:", json.dumps({kk: vv for kk, vv in res[k].items() if kk not in ("episodes",)}, indent=1,
                                     default=str))
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    verdict = {k: res[k]["PASS"] for k in ("predev", "intl") if k in res}
    res["verdict"] = {**verdict, "PASS_ALL": bool(len(verdict) == 2 and all(verdict.values()))}
    print("VERDICT:", res["verdict"])
    print("registry trial_stats():", trial_stats())
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
