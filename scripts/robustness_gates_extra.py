"""Add-ons to `scripts/robustness_gates.py`, computed AFTER its single logged run from the same saved series.
No new specs, nothing logged.

  PYTHONPATH=src:scripts .venv/bin/python scripts/robustness_gates_extra.py [--out extra.json] [--results main.json]

1. **Excess-of-cash Sharpe** (mean and std of daily/monthly return − T-bill return) for every logged gate row
   (plateau, international) from the saved return files, and for the deep-history series. The house rf = 0
   Sharpe flatters cash-heavy rules when T-bills pay a lot (1970–1992: 5–15%), so this is the fairer view there.
   `excess_gates()` applies the coordinator's pre-committed amendment (ISSUES.md: every Sharpe gate must ALSO
   pass on excess-of-T-bills Sharpe; a gate passes only if both versions pass). Disclosure: the excess Sharpes
   were first computed here descriptively, before the amendment arrived; the amendment was written without
   seeing any gate result, and the bars are the gates' own bars with Sharpe swapped for excess Sharpe.
2. **Deep-history trend-sleeve attribution**: Σ w_asset(t−1) · r_asset(t) per asset and sub-period, from the
   same frozen monthly sleeve (identical spec re-computed; deterministic), plus the average weights. Shows
   how much of the 1970–1992 result is the 1970s gold bull (gold was not legally investable for US persons
   before 1975-01-01).
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np
import pandas as pd
from robustness_gates import DEEP_BPS, DEEP_PANEL_START, DEEP_WINDOW, clean, deep_history

from alpha_bot.backtest import monthly_proxy as mp
from alpha_bot.backtest.research import load_trials
from alpha_bot.backtest.validation import load_returns
from alpha_bot.data import deephist as dh
from alpha_bot.data.longhist import CASH, load_long_history
from alpha_bot.strategies.round3 import FDM_END, estimate_fdm


def excess_sharpe(r: pd.Series, rc: pd.Series, ppy: int) -> float:
    x = (r - rc.reindex(r.index)).dropna()
    return float(x.mean() / x.std() * math.sqrt(ppy)) if x.std() > 0 else float("nan")


def logged_rows() -> dict:
    t = load_trials()
    t = t[t["notes"].astype(str).str.startswith(("G-plateau", "G-international"))]
    cash = load_long_history([CASH])[CASH]["close"]
    out = {}
    for _, row in t.iterrows():
        df = load_returns(row["returns_hash"])
        rc = cash.reindex(cash.index.union(df.index)).ffill().pct_change().reindex(df.index)
        key = row["notes"].split(";")[0]
        if row["kind"] == "robustness_intl":
            key += " | " + ("core" if row["strategy"].startswith("core") else "B1 alone")
        out[key] = {"kind": row["kind"], "sharpe_rf0": float(row["sharpe"]),
                    "excess_sharpe": excess_sharpe(df["ret"], rc, 252),
                    "bench_sharpe_rf0": float(row["bench_sharpe"]),
                    "bench_excess_sharpe": excess_sharpe(df["bench"], rc, 252),
                    "cash_ann": float((1 + rc.dropna()).prod() ** (252 / rc.notna().sum()) - 1)}
    return out


def excess_gates(rows: dict, results_path: str) -> dict:
    """The coordinator's pre-committed amendment (ISSUES.md on main): each Sharpe gate must ALSO pass with Sharpe
    in excess of T-bills (CASH / DTB3 daily). Same bars, Sharpe replaced by excess Sharpe; the drawdown parts are
    unchanged (taken from the main run's results JSON). A gate passes only if the rf = 0 AND excess versions pass."""
    with open(results_path) as f:
        main_res = json.load(f)
    center = rows["G-plateau (center = registered R4-1 at 10 bps)"]["excess_sharpe"]
    neigh = {k: v["excess_sharpe"] for k, v in rows.items()
             if k.startswith("G-plateau (") and "center" not in k}
    pl_ok = {k: bool(v >= 0.8 * center) for k, v in neigh.items()}
    pl_dd = {k: bool(r["pass_dd"]) for k, r in main_res["plateau"]["rows"].items() if k != "center"}
    plateau = {"center_excess": center, "bar_excess": 0.8 * center, "neighbors_excess": neigh,
               "pass_excess_sharpe": pl_ok, "pass_dd": pl_dd,
               "PASS_excess": bool(all(pl_ok.values()) and all(pl_dd.values())),
               "PASS_rf0": bool(main_res["plateau"]["PASS"])}
    plateau["PASS_both"] = plateau["PASS_excess"] and plateau["PASS_rf0"]
    intl_rows = {}
    for c in main_res["intl"]["countries"]:
        k = [x for x in rows if x.startswith(f"G-international {c} ") and x.endswith("| core")][0]
        intl_rows[c] = {"core_excess": rows[k]["excess_sharpe"], "bh_excess": rows[k]["bench_excess_sharpe"],
                        "core_beats_bh_excess": bool(rows[k]["excess_sharpe"] > rows[k]["bench_excess_sharpe"])}
    wins = sum(v["core_beats_bh_excess"] for v in intl_rows.values())
    dd_ok = main_res["intl"]["median_core_dd"] > main_res["intl"]["median_bh_dd"]      # both negative: smaller loss
    intl = {"countries": intl_rows, "sharpe_wins_excess": int(wins), "median_dd_smaller": bool(dd_ok),
            "PASS_excess": bool(wins >= 4 and dd_ok), "PASS_rf0": bool(main_res["intl"]["PASS"])}
    intl["PASS_both"] = intl["PASS_excess"] and intl["PASS_rf0"]
    return {"plateau": plateau, "intl": intl}


def deep_extra(fdm: float) -> dict:
    res = deep_history(fdm)
    d = dh.load_deep_history("1992-12-31")
    M = d["monthly"]
    a, b = DEEP_WINDOW
    rc = M["CASH"]
    ex = {k: {"sharpe_rf0": mp.stats(r, a, b)["sharpe"], "excess_sharpe": excess_sharpe(r.loc[a:b], rc, 12)}
          for k, r in res["_series"].items()}
    assets = M[["EQUITY", "BOND10", "GOLD"]].loc[DEEP_PANEL_START:]
    tw = mp.monthly_trend_weights(assets, rc.loc[DEEP_PANEL_START:], signal_lag={"GOLD": 1})
    R4 = M[["EQUITY", "BOND10", "GOLD", "CASH"]].loc[DEEP_PANEL_START:]
    held = tw.ffill().shift(1)                  # decided at t−1, earns month t (monthly rebalance)
    contrib = (held * R4[held.columns]).loc[a:b]
    periods = {"1970-01 → 1992-12": (a, b), "1970-01 → 1974-12 (gold not investable)": ("1970-01-31", "1974-12-31"),
               "1975-01 → 1981-12": ("1975-01-31", "1981-12-31"), "1982-01 → 1992-12": ("1982-01-31", "1992-12-31")}
    attrib = {p: {c: float(contrib[c].loc[s0:s1].sum() / (len(contrib.loc[s0:s1]) / 12)) for c in contrib.columns}
              for p, (s0, s1) in periods.items()}
    weights = {p: tw.loc[s0:s1].mean().round(3).to_dict() for p, (s0, s1) in periods.items()}
    gold_on = {p: float((tw["GOLD"].loc[s0:s1] > 0).mean()) for p, (s0, s1) in periods.items()}
    sleeve = res["_series"]["Trend sleeve monthly (equity/bond/gold)"]
    sub = {p: {**mp.stats(sleeve, s0, s1), "excess_sharpe": excess_sharpe(sleeve.loc[s0:s1], rc, 12)}
           for p, (s0, s1) in periods.items()}
    core = res["_series"]["Core proxy (B1 + R3-1 daily, trend monthly, allocator)"]
    mkt = res["_series"]["Market (French Mkt, buy & hold)"]
    sub_core = {p: {"core": {**mp.stats(core, s0, s1), "excess_sharpe": excess_sharpe(core.loc[s0:s1], rc, 12)},
                    "market": {**mp.stats(mkt, s0, s1), "excess_sharpe": excess_sharpe(mkt.loc[s0:s1], rc, 12)}}
                for p, (s0, s1) in periods.items()}
    gold_vol = {"monthly_avg_gold_vol_1975_1992": float(M["GOLD"].loc["1975":"1992"].std() * np.sqrt(12))}
    return {"excess_sharpe": ex, "trend_attribution_ann": attrib, "trend_mean_weights": weights,
            "gold_on_share": gold_on, "trend_subperiods": sub, "core_vs_market_subperiods": sub_core,
            "cash_ann": float((1 + rc.loc[a:b]).prod() ** (12 / len(rc.loc[a:b])) - 1), "bps": DEEP_BPS,
            **gold_vol}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--results", default="reports/robustness/core_portfolio_gates_results.json")
    a = ap.parse_args(argv)
    from alpha_bot.data.longhist import long_panels
    fdm = estimate_fdm(long_panels(["SPY", CASH], end="2022-12-31", extend=True).close["SPY"], 0.5, FDM_END)
    rows = logged_rows()
    out = {"logged_rows": rows, "excess_sharpe_gates": excess_gates(rows, a.results), "deep": deep_extra(fdm)}
    print(json.dumps(clean(out), indent=1))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(clean(out), f, indent=1)


if __name__ == "__main__":
    main()
