"""Pre-committed robustness gates for R4-1 `core_portfolio` before holdout look #2 (ISSUES.md → Decisions,
"Extra robustness gates before holdout look #2", committed 8faa59f before any of these results existed).
Run ONCE; rows are logged only at the end (`--log`), so a crash never leaves a partial registry.

  PYTHONPATH=src .venv/bin/python scripts/robustness_gates.py [--log] [--out results.json] \
      [--gates plateau,intl,deep,shock]

Run spec (fixed in this file before the first run; nothing below was changed after seeing a result):

**G-plateau** (gate). PRE_DEV primary window 2007-02-28 → 2015-12-31 (R4-1's registered window), 10 bps,
longhist `extend=True`, cash = `CASH`, R3-1 FDM frozen at its pre-1993 VFINX estimate (1.1316), sleeve
simulations inside the allocator at 5 bps (the frozen spec). Center = the registered core (re-run, logged as
`rerun`). Six neighbors, one parameter moved ±25% at a time (`strategies/robustness.PLATEAU_NEIGHBORS`):
σ_target 12% / 20% (B1 and R3-1 both), fixed budgets 70/30 and 50/50 between the equity-timing bucket and
the trend sleeve (B1:R3-1 kept 2:1), vol window 15 / 25 days (B1 and R3-1 both; the trend sleeve's 63-day
vol is not a ±25% parameter of the gate). Logged `kind="plateau"`. PASS iff every neighbor has Sharpe ≥ 0.8
× center Sharpe AND |max DD| ≤ 1.5 × |center max DD|.

**G-international** (gate). Countries EWJ, EWG, EWU, EWC, EWA, EWL, EWQ (all have Yahoo data 1996-03-18 →
2022, so the spares EWN/EWD are not used). Frozen core with the country ETF in place of SPY in the B1 and
R3-1 sleeves (`SymbolSwap`), trend sleeve unchanged (SPY/EFA/IEF/TLT/GLD/DBC), cash = US T-bills (`CASH`):
a USD investor's view (country returns include the currency move). Window 2000-01-03 → 2022-12-30 (≥ 3.5
years of warm-up after the ETFs' 1996 launch: R3-1 needs 256 sessions, the allocator 63 rows of all
sleeves), 10 bps (country ETFs trade wider than SPY). Comparator: that country ETF bought and held, same
window and costs. Info only: B1 alone on each country; US reference = the core with SPY, same window (partly
seen: PRE_DEV and DEV). Every run logged `kind="robustness_intl"`. PASS iff core Sharpe > country B&H
Sharpe in ≥ 4 of the 7 countries AND median |max DD| of the core < median |max DD| of the country B&Hs.

**Deep history 1970–1992** (report only; `data/deephist.py`, `backtest/monthly_proxy.py`). Monthly
evaluation 1970-01 → 1992-12 at 10 bps. B1 and R3-1 run with the actual daily rules on the Ken French daily
market (fills at the next close, a one-day delay); B1 also as a pure monthly approximation (12-month vol).
Trend sleeve monthly on equity (French market), 10y Treasury (DGS10 par-bond repricing) and gold (datahub
monthly averages, signal lagged +1 month), 12-month inverse-vol weights. Core proxy = the frozen allocator
(40/20/40, ½ fixed + ½ inverse-vol, quarterly, 5% band) on monthly sleeve returns with a 36-month covariance
window (min 12). References: the market, a monthly-rebalanced 60/40 market/bond, T-bills. Episodes (fixed
now): 1973-01 → 1974-09 bear, 1973-01 → 1981-12 stagflation (nominal and CPI-real), 1970s decade, 1980-01 →
1982-07, 1987-08 → 1987-11, 1990-06 → 1990-10, 1982-08 → 1992-12 bull. Logged `kind="robustness_deephist"`
(monthly Sharpe; no return files).

**Correlated shocks** (report only; not trials, not logged, like every rehearsal). 1980–2022 longhist panels
(as `scripts/stress_rehearsal.py --set round4`), 5 bps. Base dates: the first session of every quarter
2008-01 → 2022-10 (60 dates; all six assets trading; no date selection). Shock A "correlation-1 day": one
close-to-close day, SPY −8%, EFA −8%, TLT −5%, IEF −3%, GLD −5%, DBC −6%, no rebound
(`stress.CORRELATION_ONE_DAY`). Shock B "2022-style month": a 21-session selloff whose per-asset totals are
the 2022 calendar month in which all six assets fell with the most negative equal-weight mean (fallback:
the most negative equal-weight 2022 month), spread geometrically (`stress.per_day_sizes`). Reported for the
core and SPY B&H: loss on the shock's last session vs the unshocked run, 63-session impact and max DD.

Never touches the holdout: every loader refuses dates ≥ 2023-01-01; `backtest/holdout.py` is not imported.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from round3_trials import evaluate, first_full_month_end, summary

from alpha_bot.backtest import monthly_proxy as mp
from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, trial_stats
from alpha_bot.backtest.stress import CORRELATION_ONE_DAY, Shock, per_day_sizes, run_strategy, shock_table
from alpha_bot.backtest.validation import excess_matrix, spa_test, spa_vol_matched
from alpha_bot.data import deephist as dh
from alpha_bot.data.longhist import CASH, COUNTRY_ETFS, country_panels, long_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import PLATEAU_NEIGHBORS, SymbolSwap, core_variant, country_core
from alpha_bot.strategies.round3 import FDM_END, TREND_ASSETS, SpyCarver, estimate_fdm
from alpha_bot.strategies.round4 import CORE_ALLOCATOR, core_portfolio

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)"
PLATEAU_BPS = 10.0
INTL_BPS = 10.0
INTL_WINDOW = (pd.Timestamp("2000-01-01"), DEV[1])
DEEP_BPS = 10.0
DEEP_WINDOW = ("1970-01-31", "1992-12-31")
DEEP_PANEL_START = "1960-01-01"
DEEP_EPISODES = {
    "1973-01 → 1974-09 bear": ("1973-01-31", "1974-09-30"),
    "1973-01 → 1981-12 stagflation": ("1973-01-31", "1981-12-31"),
    "1970s (1970-01 → 1979-12)": ("1970-01-31", "1979-12-31"),
    "1980-01 → 1982-07 (Volcker)": ("1980-01-31", "1982-07-31"),
    "1987-08 → 1987-11 crash": ("1987-08-31", "1987-11-30"),
    "1990-06 → 1990-10 bear": ("1990-06-30", "1990-10-31"),
    "1982-08 → 1992-12 bull": ("1982-08-31", "1992-12-31"),
}
SHOCK_BPS = 5.0
SHOCK_HORIZON = 63
SHOCK_DATES = tuple(str(d.date()) for d in pd.date_range("2008-01-01", "2022-10-01", freq="QS"))


def rets(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()


def short(run: dict) -> dict:
    s = summary(run)
    return {k: s[k] for k in ("window", "cagr", "sharpe", "vol", "max_dd", "turnover", "spy_cagr", "spy_sharpe",
                              "spy_dd", "ret_2008", "ret_2020", "ret_2022", "ret_2000_02")}


# ===================================================================== G-plateau
def gate_plateau(fdm: float) -> dict:
    data = long_panels(list(TREND_ASSETS) + [CASH], end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    start = first_full_month_end(data, PRE_DEV[1])
    runs = {"center": evaluate(core_variant(fdm), data, start, PRE_DEV[1], PLATEAU_BPS)}
    for label, kw in PLATEAU_NEIGHBORS.items():
        runs[label] = evaluate(core_variant(fdm, **kw), data, start, PRE_DEV[1], PLATEAU_BPS)
    c = runs["center"]["m"]
    rows, ok = {}, True
    for label, r in runs.items():
        m = r["m"]
        row = {**short(r), "sharpe_ratio_vs_center": m.sharpe / c.sharpe,
               "dd_ratio_vs_center": m.max_drawdown / c.max_drawdown}
        if label != "center":
            row["pass_sharpe"] = bool(m.sharpe >= 0.8 * c.sharpe)
            row["pass_dd"] = bool(abs(m.max_drawdown) <= 1.5 * abs(c.max_drawdown))
            ok &= row["pass_sharpe"] and row["pass_dd"]
        rows[label] = row
    fam = {f"core|{k}": rets(v) for k, v in runs.items()}
    spa = spa_test(excess_matrix(fam), n_boot=2000)
    spa_vm = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000, mode="vol_matched")   # legacy rf = 0
    spa_vmrf = spa_vol_matched(fam, n_boot=2000)   # default since audit 2026-11: leverage financed at T-bills
    return {"window": f"{start.date()} → {PRE_DEV[1].date()}", "bps": PLATEAU_BPS, "rows": rows, "PASS": bool(ok),
            "bars": {"sharpe_min": 0.8 * c.sharpe, "max_dd_floor": 1.5 * c.max_drawdown},
            "spa_excess_p": spa.p_spa_consistent, "spa_volmatched_p": spa_vm.p_spa_consistent,
            "spa_volmatched_rf_p": spa_vmrf.p_spa_consistent,
            "_runs": runs}


# ===================================================================== G-international
def gate_intl(fdm: float) -> dict:
    out, runs = {}, {}
    for c in COUNTRY_ETFS:
        data = country_panels(c, list(TREND_ASSETS) + [CASH], end=INTL_WINDOW[1], extend=True)
        data.meta = {**data.meta, "calendar": data.index}
        core = evaluate(country_core(fdm, c), data, *INTL_WINDOW, INTL_BPS)
        b1 = evaluate(SymbolSwap(SpyVolTarget(cash_symbol=CASH), c), data.select([c, CASH]), *INTL_WINDOW, INTL_BPS)
        runs[("core", c)], runs[("b1", c)] = core, b1
        cm, bm, b1m = core["m"], core["bm"], b1["m"]
        out[c] = {"country": COUNTRY_ETFS[c], "window": short(core)["window"], "core_cagr": cm.cagr,
                  "core_sharpe": cm.sharpe, "core_vol": cm.volatility, "core_dd": cm.max_drawdown,
                  "bh_cagr": bm.cagr, "bh_sharpe": bm.sharpe, "bh_vol": bm.volatility, "bh_dd": bm.max_drawdown,
                  "b1_cagr": b1m.cagr, "b1_sharpe": b1m.sharpe, "b1_dd": b1m.max_drawdown,
                  "core_beats_bh_sharpe": bool(cm.sharpe > bm.sharpe),
                  "b1_beats_bh_sharpe": bool(b1m.sharpe > bm.sharpe),
                  "core_2008": short(core)["ret_2008"], "bh_2008": summary(core)["spy_2008"],
                  "core_2000_02": short(core)["ret_2000_02"], "bh_2000_02": summary(core)["spy_2000_02"],
                  "corr_core_vs_bh": float(rets(core).corr().iloc[0, 1])}
    us = long_panels(list(TREND_ASSETS) + [CASH], end=INTL_WINDOW[1], extend=True)
    us.meta = {**us.meta, "calendar": us.index}
    runs[("core", "SPY")] = evaluate(core_portfolio(fdm=fdm), us, *INTL_WINDOW, INTL_BPS)
    runs[("b1", "SPY")] = evaluate(SpyVolTarget(cash_symbol=CASH), us.select(["SPY", CASH]), *INTL_WINDOW, INTL_BPS)
    um, ub, u1 = runs[("core", "SPY")]["m"], runs[("core", "SPY")]["bm"], runs[("b1", "SPY")]["m"]
    us_ref = {"country": "United States (reference, not part of the gate)", "core_cagr": um.cagr,
              "core_sharpe": um.sharpe, "core_vol": um.volatility, "core_dd": um.max_drawdown, "bh_cagr": ub.cagr,
              "bh_sharpe": ub.sharpe, "bh_vol": ub.volatility, "bh_dd": ub.max_drawdown, "b1_cagr": u1.cagr,
              "b1_sharpe": u1.sharpe, "b1_dd": u1.max_drawdown}
    wins = sum(v["core_beats_bh_sharpe"] for v in out.values())
    med_core = float(np.median([abs(v["core_dd"]) for v in out.values()]))
    med_bh = float(np.median([abs(v["bh_dd"]) for v in out.values()]))
    return {"window": f"{INTL_WINDOW[0].date()} → {INTL_WINDOW[1].date()}", "bps": INTL_BPS, "countries": out,
            "us_reference": us_ref, "n_tested": len(out), "sharpe_wins": int(wins),
            "median_core_dd": -med_core, "median_bh_dd": -med_bh,
            "b1_sharpe_wins": int(sum(v["b1_beats_bh_sharpe"] for v in out.values())),
            "median_b1_dd": -float(np.median([abs(v["b1_dd"]) for v in out.values()])),
            "PASS": bool(wins >= 4 and med_core < med_bh), "_runs": runs}


# ===================================================================== deep history 1970–1992
def month_end_returns(eq: pd.Series) -> pd.Series:
    me = eq.groupby(eq.index.to_period("M")).last()
    me.index = me.index.to_timestamp("M")
    return me.pct_change()


def daily_sleeve_monthly(strategy, panels, bps: float) -> tuple[pd.Series, float]:
    res = run_strategy(strategy, panels, slippage_bps=bps)
    return month_end_returns(res.equity), res.annual_turnover


def proxy_checks() -> dict:
    """Data checks only (no strategy): each deep-history proxy vs the ETF it stands in for, monthly, where
    both exist (≤ 2022-12-31). Equity vs SPY, bond vs IEF (7–10y; the proxy is a 10y par bond), gold vs GLD."""
    d = dh.load_deep_history("2022-12-31")["monthly"]
    etf = long_panels(["SPY", "IEF", "GLD"], end="2022-12-31")
    out = {}
    for proxy, sym in (("EQUITY", "SPY"), ("BOND10", "IEF"), ("GOLD", "GLD")):
        e = month_end_returns(etf.close[sym].dropna())
        j = pd.concat([d[proxy], e], axis=1, keys=["proxy", "etf"]).dropna().iloc[1:]
        out[f"{proxy} vs {sym}"] = {"months": len(j), "start": str(j.index[0].date()),
                                    "corr": float(j.corr().iloc[0, 1]),
                                    "proxy_ann_ret": float((1 + j["proxy"]).prod() ** (12 / len(j)) - 1),
                                    "etf_ann_ret": float((1 + j["etf"]).prod() ** (12 / len(j)) - 1),
                                    "proxy_vol": float(j["proxy"].std() * math.sqrt(12)),
                                    "etf_vol": float(j["etf"].std() * math.sqrt(12))}
    return out


def deep_history(fdm: float) -> dict:
    d = dh.load_deep_history("1992-12-31", log=print)
    M = d["monthly"]
    panels = dh.equity_panels(d["daily_equity"], d["cash_daily"], start=DEEP_PANEL_START, end="1992-12-31")
    sleeves, turnover = {}, {}
    sleeves["B1 daily (actual rule, French daily)"], turnover["b1_daily"] = daily_sleeve_monthly(
        SpyVolTarget(cash_symbol=CASH), panels, DEEP_BPS)
    sleeves["R3-1 daily (actual rule, French daily)"], turnover["carver_daily"] = daily_sleeve_monthly(
        SpyCarver(fdm=fdm, cash_symbol=CASH), panels, DEEP_BPS)
    eq_m = M["EQUITY"].loc[DEEP_PANEL_START:]
    expo = mp.monthly_vol_target(eq_m, 0.16, 12, band=0.10)
    R2 = M[["EQUITY", "CASH"]].loc[DEEP_PANEL_START:]
    sleeves["B1 monthly approx (12-month vol)"], _ = mp.simulate(mp.exposure_targets(expo), R2, DEEP_BPS)
    assets = M[["EQUITY", "BOND10", "GOLD"]].loc[DEEP_PANEL_START:]
    tw = mp.monthly_trend_weights(assets, M["CASH"].loc[DEEP_PANEL_START:], signal_lag={"GOLD": 1})
    R4 = M[["EQUITY", "BOND10", "GOLD", "CASH"]].loc[DEEP_PANEL_START:]
    sleeves["Trend sleeve monthly (equity/bond/gold)"], tturn = mp.simulate(tw, R4, DEEP_BPS)
    S = pd.DataFrame({"b1": sleeves["B1 daily (actual rule, French daily)"],
                      "carver": sleeves["R3-1 daily (actual rule, French daily)"],
                      "trend": sleeves["Trend sleeve monthly (equity/bond/gold)"]})
    core, fr = mp.blend_sleeves(S, CORE_ALLOCATOR, cov_window=36, min_obs=12, cost_bps=DEEP_BPS)
    sleeves["Core proxy (B1 + R3-1 daily, trend monthly, allocator)"] = core
    refs = {"Market (French Mkt, buy & hold)": M["EQUITY"],
            "60/40 market/10y bond (monthly rebalanced, no costs)": 0.6 * M["EQUITY"] + 0.4 * M["BOND10"],
            "T-bills (CASH)": M["CASH"]}
    a, b = DEEP_WINDOW
    cpi = M["CPI"]
    table = {}
    for k, r in {**sleeves, **refs}.items():
        st = mp.stats(r, a, b)
        st["real_cagr"] = mp.real_cagr(r, cpi, a, b)
        st["episodes"] = {e: mp.period_return(r, s0, s1) for e, (s0, s1) in DEEP_EPISODES.items()}
        st["episodes_real_cagr"] = {e: mp.real_cagr(r, cpi, s0, s1) for e, (s0, s1) in DEEP_EPISODES.items()}
        table[k] = st
    tw_win = tw.loc[a:b].dropna()
    corr = S.loc[a:b].corr().round(3).to_dict()
    return {"window": f"{a} → {b}", "bps": DEEP_BPS, "table": table, "sleeve_corr": corr,
            "proxy_checks": proxy_checks(),
            "mean_capital": fr.loc[a:b].mean().round(3).to_dict(),
            "trend_mean_weights": tw_win.mean().round(3).to_dict(),
            "trend_turnover_per_year": float(tturn.loc[a:b].sum() / (len(tturn.loc[a:b]) / 12)),
            "daily_turnover": turnover, "first_rows": {k: str(v.first_valid_index().date()) for k, v in M.items()},
            "_series": {**sleeves, **refs}}


# ===================================================================== correlated shocks
def month_2022_sizes(data) -> tuple[str, dict[str, float]]:
    c = data.close[list(TREND_ASSETS)].loc["2021-12-01":"2022-12-31"]
    me = c.groupby(c.index.to_period("M")).last()
    mr = me.pct_change().loc["2022-01":"2022-12"]
    all_down = mr[(mr < 0).all(axis=1)]
    pool = all_down if len(all_down) else mr
    m = pool.mean(axis=1).idxmin()
    return str(m), {k: float(v) for k, v in mr.loc[m].items()}


def correlated_shocks(fdm: float) -> dict:
    data = long_panels(list(TREND_ASSETS) + [CASH], start="1980-01-01", end="2022-12-31", extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    month, totals = month_2022_sizes(data)
    core = core_portfolio(fdm=fdm)
    base = run_strategy(core, data, slippage_bps=SHOCK_BPS)
    a = shock_table(core, data, shocks=(Shock("correlation-1 day", "selloff", -0.08, 1),), dates=SHOCK_DATES,
                    horizon=SHOCK_HORIZON, slippage_bps=SHOCK_BPS, base=base, shock_symbols=CORRELATION_ONE_DAY)
    b = shock_table(core, data, shocks=(Shock(f"2022-style month ({month})", "selloff", -0.01, 21),),
                    dates=SHOCK_DATES, horizon=SHOCK_HORIZON, slippage_bps=SHOCK_BPS, base=base,
                    shock_symbols=per_day_sizes(totals, 21))

    def summ(t: pd.DataFrame) -> dict:
        def q(col: str, f: str) -> float:
            return float(t[col].quantile(0.10)) if f == "p10" else float(getattr(t[col], f)())
        cols = {"core_shock_loss": "impact_shock_end", "core_impact_63d": "impact_vs_base", "core_max_dd_63d": "max_dd",
                "spy_shock_loss": "spy_impact_shock_end", "spy_max_dd_63d": "spy_max_dd"}
        return {"n_dates": len(t), **{f"{k}_{f}": q(c, f) for k, c in cols.items() for f in ("median", "p10", "min")},
                "exposure_in_median": float(t["exposure_in"].median()),
                "exposure_in_max": float(t["exposure_in"].max()),
                "worst_core_date": str(t.loc[t["impact_shock_end"].idxmin(), "date"])}
    return {"month_2022": month, "month_totals": totals, "one_day_sizes": CORRELATION_ONE_DAY,
            "one_day": summ(a), "month": summ(b), "_tables": {"one_day": a, "month": b},
            "dates": f"{SHOCK_DATES[0]} … {SHOCK_DATES[-1]} ({len(SHOCK_DATES)} quarterly dates)", "bps": SHOCK_BPS}


# ===================================================================== logging / output
def log_rows(res: dict, fdm: float) -> int:
    n = 0
    if "plateau" in res:
        for label, run in res["plateau"]["_runs"].items():
            kind = "rerun" if label == "center" else "plateau"
            note = (f"G-plateau ({'center = registered R4-1 at 10 bps' if label == 'center' else label}); "
                    f"PRE_DEV primary; FDM={fdm:.4f}; robustness check, not a selection")
            st = run["strategy"]
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   PLATEAU_BPS, UNIVERSE, note), returns=rets(run))
            n += 1
    if "intl" in res:
        for (k, c), run in res["intl"]["_runs"].items():
            st = run["strategy"]
            what = "frozen core, country ETF in the B1/R3-1 sleeves" if k == "core" else "B1 alone (info)"
            if c == "SPY":
                what += "; US reference (partly seen: PRE_DEV+DEV)"
            note = (f"G-international {c} ({COUNTRY_ETFS.get(c, 'US')}): {what}; bench = {c} buy-and-hold; "
                    f"cash = US T-bills (USD investor); FDM={fdm:.4f}")
            log_trial(_metrics_row(st.name, st.params, "robustness_intl", run["eq"], run["beq"], run["m"], run["bm"],
                                   run["res"], INTL_BPS, f"longhist_yahoo_{c}+trend_assets+CASH(DTB3)", note),
                      returns=rets(run))
            n += 1
    if "deep" in res:
        mkt = res["deep"]["table"]["Market (French Mkt, buy & hold)"]
        for k, st in res["deep"]["table"].items():
            if k.startswith(("Market", "60/40", "T-bills")):
                continue
            r = res["deep"]["_series"][k].loc[DEEP_WINDOW[0]:DEEP_WINDOW[1]].dropna()
            log_trial({"strategy": f"deephist|{k}", "params": {"bps": DEEP_BPS, "fdm": fdm},
                       "kind": "robustness_deephist", "period_start": str(r.index[0].date()),
                       "period_end": str(r.index[-1].date()), "n_obs": len(r), "sharpe": round(st["sharpe"], 4),
                       "cagr": round(st["cagr"], 5), "total_return": round(st["total"], 5),
                       "volatility": round(st["vol"], 5), "max_drawdown": round(st["max_dd"], 5),
                       "bench_sharpe": round(mkt["sharpe"], 4), "bench_cagr": round(mkt["cagr"], 5),
                       "skew": round(float(r.skew()), 4), "kurtosis": round(float(r.kurt() + 3), 4),
                       "slippage_bps": DEEP_BPS, "universe": "ken_french_mkt+fred_dgs10+datahub_gold+fred_dtb3",
                       "notes": "deep-history proxy 1970-1992, monthly (report-only robustness check)"})
            n += 1
    return n


def clean(x):
    if isinstance(x, dict):
        return {str(k) if not isinstance(k, str) else k: clean(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, float | np.floating):
        return None if not math.isfinite(float(x)) else round(float(x), 6)
    if isinstance(x, np.integer | np.bool_):
        return x.item()
    return x


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--gates", default="plateau,intl,deep,shock")
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    gates = set(a.gates.split(","))
    fdm_data = long_panels(["SPY", CASH], end=DEV[1], extend=True)
    fdm = estimate_fdm(fdm_data.close["SPY"], 0.5, FDM_END)
    print(f"R3-1 FDM (VFINX < {FDM_END}): {fdm:.6f}")
    res: dict = {"fdm": fdm}
    if "plateau" in gates:
        res["plateau"] = gate_plateau(fdm)
        print("G-plateau:", json.dumps(clean(res["plateau"]), indent=1))
    if "intl" in gates:
        res["intl"] = gate_intl(fdm)
        print("G-international:", json.dumps(clean(res["intl"]), indent=1))
    if "deep" in gates:
        res["deep"] = deep_history(fdm)
        print("Deep history:", json.dumps(clean(res["deep"]), indent=1))
    if "shock" in gates:
        res["shock"] = correlated_shocks(fdm)
        print("Correlated shocks:", json.dumps(clean(res["shock"]), indent=1))
        for k, t in res["shock"]["_tables"].items():
            print(k, "\n", t[["date", "exposure_in", "impact_shock_end", "impact_vs_base", "max_dd",
                              "spy_impact_shock_end", "spy_max_dd"]].to_string(float_format=lambda x: f"{x:+.4f}"))
    if a.log:
        print("logged", log_rows(res, fdm), "rows")
    print("registry trial_stats():", trial_stats())
    if a.out:
        out = clean(res)
        if "shock" in res:
            out["shock"]["tables"] = {k: t.to_dict(orient="records") for k, t in res["shock"]["_tables"].items()}
            out["shock"]["tables"] = clean(out["shock"]["tables"])
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1, default=str))
        print("wrote", a.out)


if __name__ == "__main__":
    main()
