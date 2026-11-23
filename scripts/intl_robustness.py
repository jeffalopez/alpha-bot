"""INTL-R: the three forward-exam books, frozen, on 12 previously untested markets (prereg
`research/prereg/intl_robustness_2026-11.md`, committed before this script's first run). Robustness only: the result
informs the post-verdict scaling pace (GO_LIVE Part D), never the forward exam.

  PYTHONPATH=src .venv/bin/python scripts/intl_robustness.py [--log] [--out <json>]

Markets: 8 country ETFs (Yahoo total return, 2000-01-03 → 2022-12-30) and 4 Ken French daily regional markets
(USD, 1993-01-29 → 2022-12-30). Mapping (prereg §4): local market in place of SPY in the B1 and R3-1 sleeves and
in growth's levered leg (synthetic 2×); US-listed trend sleeve, US T-bill cash. 10 bps per side. Rows are logged
(`robustness_intl`) only after every run has finished. Nothing ≥ 2023-01-01 is loaded.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from robustness_gates import clean
from round7_growth import FUND_SYMS, Spec, describe, excess_sharpe, log_run

from alpha_bot.backtest.research import trial_stats, use_prereg
from alpha_bot.backtest.vector import FIELDS
from alpha_bot.data import deephist as dh
from alpha_bot.data.levered import FUNDS, country_fund, fund_map, load_fund_bars, with_funds
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import SymbolSwap, country_core
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import R3_1_FDM
from alpha_bot.strategies.round7 import CoreGrowth

PREREG = "intl_robustness_2026-11"
END = pd.Timestamp("2022-12-30")
BPS = 10.0
ETF_START = pd.Timestamp("2000-01-03")
REGION_START = pd.Timestamp("1993-01-29")
SLICE_END = pd.Timestamp("1999-12-31")
ETFS = {"EWH": "Hong Kong", "EWS": "Singapore", "EWI": "Italy", "EWP": "Spain", "EWK": "Belgium",
        "EWO": "Austria", "EWN": "Netherlands", "EWD": "Sweden"}
REGIONS = {"FF_EUROPE": ("Europe", "Europe"), "FF_JAPAN": ("Japan", "Japan"),
           "FF_APXJ": ("Asia Pacific ex Japan", "Asia_Pacific_ex_Japan"),
           "FF_DEVXUS": ("Developed ex US", "Developed_ex_US")}
BAR_COUNT = 7                     # majority of 12 (prereg §7)
TOO_GOOD_SHARPE, TOO_GOOD_CAGR = 1.5, 0.08


# ===================================================================== data
def region_level(stem: str) -> pd.Series:
    """Ken French daily regional market total return (Mkt−RF + RF, USD) as a level, ≤ END. Guards: USD (RF = US RF)."""
    c = dh._Cache(None, None, None)
    name = f"{stem}_3_Factors_Daily"
    t = dh.parse_french_daily(c.get(f"french_{name}", lambda x: x.french(name)))
    us = dh.parse_french_daily(c.get(f"french_{dh.FRENCH_DAILY}", lambda x: x.french(dh.FRENCH_DAILY)))
    t = t[t.index <= END]
    common = t.index.intersection(us.index)
    if float((t.loc[common, "RF"] - us.loc[common, "RF"]).abs().max()) > 0.011:   # one 0.01 %/day rounding step
        raise ValueError(f"{stem}: regional RF is not the US T-bill (not USD?)")
    r = (t["Mkt-RF"] + t["RF"]) / 100.0
    if r.isna().any() or float(r.abs().max()) > 0.25:
        raise ValueError(f"{stem}: missing or implausible daily returns")
    return (100.0 * (1.0 + r).cumprod()).rename(stem)


def with_region(p, sym: str, level: pd.Series):
    """`p` plus column `sym` = the regional level carried onto p's (US) calendar; benchmark = that column."""
    cal = p.index
    lv = level.reindex(level.index.union(cal)).ffill().reindex(cal)
    lv = lv.where(cal >= level.index[0])
    bars = pd.DataFrame({"open": lv, "high": lv, "low": lv, "close": lv, "volume": 0.0}, index=cal)
    fields = {f: getattr(p, f).assign(**{sym: bars[f]}) for f in FIELDS}
    return type(p)(**fields, universe=None, benchmark=bars, meta={**p.meta, "country": sym})


def market_data(sym: str):
    """Growth panel (local market, trend assets, CASH, funds incl. the synthetic 2× local fund); bench = local."""
    others = list(TREND_ASSETS) + [CASH]
    if sym in ETFS:
        p = long_panels([sym, *others], end=END, benchmark=sym, extend=True)
    else:
        p = with_region(long_panels(others, end=END, extend=True), sym, region_level(REGIONS[sym][1]))
    funds = {**FUNDS, sym: country_fund(sym)}
    d = with_funds(p, funds, CASH, actual=load_fund_bars(FUND_SYMS, end=END))
    d.meta = {**d.meta, "calendar": d.index}
    if d.index.max() > END:
        raise RuntimeError("holdout leak")
    return d, funds


# ===================================================================== runs
def books(sym: str):
    d, funds = market_data(sym)
    start = ETF_START if sym in ETFS else REGION_START
    core_syms = [sym, *TREND_ASSETS, CASH]
    runs = {
        "B1": Spec(SymbolSwap(SpyVolTarget(cash_symbol=CASH), sym), d.select([sym, CASH]), END).run(start, BPS),
        "core": Spec(country_core(R3_1_FDM, sym), d.select(core_syms), END).run(start, BPS),
        "growth": Spec(CoreGrowth(core=country_core(R3_1_FDM, sym), funds=fund_map(funds)), d, END).run(start, BPS),
    }
    return runs


def _dd(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def _cagr(eq: pd.Series) -> float:
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1) if yrs > 0 else float("nan")


def slice_stats(run: dict, a, b) -> dict:
    eq, beq, rc = run["eq"].loc[a:b], run["beq"].loc[a:b], run["rc"]
    r, rb = eq.pct_change().dropna(), beq.pct_change().dropna()
    return {"window": f"{eq.index[0].date()} → {eq.index[-1].date()}", "cagr": _cagr(eq), "bh_cagr": _cagr(beq),
            "excess_sharpe": excess_sharpe(r, rc), "bh_excess_sharpe": excess_sharpe(rb, rc),
            "max_dd": _dd(eq), "bh_max_dd": _dd(beq)}


def row(run: dict, sym: str) -> dict:
    d = describe(run, "bh")
    out = {k: v for k, v in d.items() if not k.endswith("years")}
    out["market"] = ETFS.get(sym) or REGIONS[sym][0]
    out["win_sharpe"] = bool(d["excess_sharpe"] > d["bh_excess_sharpe"])
    out["win_dd"] = bool(abs(d["max_dd"]) < abs(d["bh_max_dd"]))
    out["win_cagr"] = bool(d["cagr"] > d["bh_cagr"])
    out["goal"] = bool(d["cagr"] >= d["bh_cagr"] and out["win_dd"])
    out["too_good"] = bool(d["excess_sharpe"] > TOO_GOOD_SHARPE or d["cagr"] - d["bh_cagr"] > TOO_GOOD_CAGR)
    out["cost_25bps_drag"] = run["res"].annual_turnover * 15 / 1e4      # extra cost/yr at 25 bps (prereg §4)
    if sym in REGIONS:
        out["slice_1993_1999"] = slice_stats(run, REGION_START, SLICE_END)
    return out


def verdict(rows: dict[str, dict]) -> dict:
    n = len(rows)
    s = sum(r["win_sharpe"] for r in rows.values())
    dd = sum(r["win_dd"] for r in rows.values())
    bars = {"S": s >= BAR_COUNT, "D": dd >= BAR_COUNT}
    label = "HOLDS UP" if all(bars.values()) else ("MIXED" if any(bars.values()) else "DOES NOT HOLD")
    return {"markets": n, "sharpe_wins": s, "dd_wins": dd, "cagr_wins": sum(r["win_cagr"] for r in rows.values()),
            "goal_wins": sum(r["goal"] for r in rows.values()), "bars": bars, "verdict": label,
            "too_good": [k for k, r in rows.items() if r["too_good"]],
            "median_excess_sharpe_gap": float(pd.Series([r["excess_sharpe"] - r["bh_excess_sharpe"]
                                                        for r in rows.values()]).median()),
            "median_dd": float(pd.Series([r["max_dd"] for r in rows.values()]).median()),
            "median_bh_dd": float(pd.Series([r["bh_max_dd"] for r in rows.values()]).median()),
            "median_cagr_gap": float(pd.Series([r["cagr"] - r["bh_cagr"] for r in rows.values()]).median())}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", action="store_true", help="log the 36 robustness_intl rows (once)")
    ap.add_argument("--out", type=Path, default=Path("research/results/intl_robustness_2026-11.json"))
    a = ap.parse_args(argv)
    use_prereg(PREREG)
    all_runs: dict[str, dict] = {}
    table: dict[str, dict[str, dict]] = {"B1": {}, "core": {}, "growth": {}}
    for sym in [*ETFS, *REGIONS]:
        runs = books(sym)
        all_runs[sym] = runs
        for k, run in runs.items():
            table[k][sym] = row(run, sym)
            t = table[k][sym]
            print(f"{sym:10s} {k:6s} exSR {t['excess_sharpe']:.2f} vs {t['bh_excess_sharpe']:.2f}"
                  f"  DD {t['max_dd']:.1%} vs {t['bh_max_dd']:.1%}  CAGR {t['cagr']:.1%} vs {t['bh_cagr']:.1%}",
                  flush=True)
    res = {"prereg": PREREG, "bps": BPS, "end": str(END.date()), "books": table,
           "verdicts": {k: verdict(v) for k, v in table.items()}}
    if a.log:
        n = 0
        for sym, runs in all_runs.items():
            src = (f"longhist_yahoo_{sym}+trend_assets+CASH(DTB3)" if sym in ETFS
                   else f"ken_french_daily_{REGIONS[sym][1]}+longhist trend_assets+CASH(DTB3)")
            for k, run in runs.items():
                note = (f"INTL-R {k} on {table[k][sym]['market']} ({sym}) @10 bps; bench = local B&H; "
                        f"local in B1/R3-1 sleeves (growth: synthetic 2x), US trend sleeve, US T-bills, USD")
                log_run(run, "robustness_intl", note, src + ("+levered ETFs" if k == "growth" else ""))
                n += 1
        res["logged"] = n
        res["registry_N_after"] = trial_stats()[0]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(clean(res), indent=1, default=str))
    print(json.dumps(clean(res["verdicts"]), indent=1))
    if any(v["too_good"] for v in res["verdicts"].values()):
        print("TOO GOOD: investigate before using:", {k: v["too_good"] for k, v in res["verdicts"].items()})


if __name__ == "__main__":
    main()
