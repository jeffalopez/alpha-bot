"""Run the round-4 pre-registered trials ONCE and log them.

  PYTHONPATH=src .venv/bin/python scripts/round4_trials.py [--log] [--out results.json]

- **C2 `b1_gold`** (research/prereg/round2_b1_gold.md): PRE-2016 window 2005-01 → 2015-12 at 5 and
  10 bps vs B1 on identical data. DEV (already seen, NOT evidence) at 5 bps, descriptive.
- **R4-1 `core_portfolio`** (research/prereg/round4_core_portfolio.md): PRE_DEV primary 2007-02-28 →
  2015-12 at 5/10/20 bps, secondary 2003-01-31 → 2015-12 at 5, DEV at 5/10; comparators B1, R3-1,
  trend sleeve (and the R3-2 blend for the SPA family) on identical data.

Data: longhist (Yahoo + FRED DTB3, extend=True), cash = CASH. Weights are causal on all history ≤
the window end; evaluation starts at the window start with a forced initial decision (same
`evaluate` as round 3). Everything is computed first; rows are logged only at the end (`--log`),
so a crash never leaves a partial registry. Re-running with --log adds trials: don't.
"""
from __future__ import annotations

import argparse
import json

import pandas as pd
from round3_trials import corr, evaluate, first_full_month_end, summary

from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, trial_stats
from alpha_bot.backtest.validation import (
    excess_matrix,
    spa_test,
    spa_vol_matched,
    speed_limit_from_returns,
    summarize,
)
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import FDM_END, TREND_ASSETS, B1TrendBlend, EtfTrendSleeve, SpyCarver, estimate_fdm
from alpha_bot.strategies.round4 import B1Gold, core_portfolio

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)"
C2_WINDOW = (pd.Timestamp("2005-01-01"), PRE_DEV[1])


def rets(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()


def allocation_diag(strategy, run: dict) -> dict:
    """Average capital fractions, approximate risk shares and resets of the core allocator inside a window."""
    alloc = strategy.last["allocation"]
    R = strategy.last["sleeve_returns"]
    s0, s1 = run["eq"].index[0], run["eq"].index[-1]
    fr = alloc.fractions.loc[s0:s1]
    vol = R.loc[s0:s1].std() * (252 ** 0.5)
    risk = fr.mean() * vol
    return {"mean_capital": fr.mean().round(3).to_dict(), "min_capital": fr.min().round(3).to_dict(),
            "max_capital": fr.max().round(3).to_dict(), "sleeve_vol": vol.round(4).to_dict(),
            "approx_risk_share": (risk / risk.sum()).round(3).to_dict(),
            "resets_in_window": int(((alloc.decisions >= s0) & (alloc.decisions <= s1)).sum()),
            "sleeve_corr": R.loc[s0:s1].corr().round(3).to_dict()}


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
    gold = data.select(["SPY", "GLD", CASH])
    print("first bars:", data.meta["first_bar"], "\nspliced:", data.meta["spliced"])
    fdm = estimate_fdm(spy.close["SPY"], 0.5, FDM_END)
    print(f"R3-1 FDM (VFINX < {FDM_END}): {fdm:.4f}")

    b1, carver, sleeve, blend = SpyVolTarget(cash_symbol=CASH), SpyCarver(fdm=fdm), EtfTrendSleeve(), B1TrendBlend()
    c2 = B1Gold()
    core = core_portfolio(fdm=fdm)
    runs: dict[tuple, dict] = {}
    kinds: dict[tuple, str] = {}
    diag: dict[str, dict] = {}

    # ---- C2 b1_gold: PRE-2016 2005-01 → 2015-12 at 5 and 10 bps; DEV descriptive
    for bps in (5.0, 10.0):
        runs[("c2", "pre2016", bps)] = evaluate(c2, gold, *C2_WINDOW, bps)
        runs[("c2_b1", "pre2016", bps)] = evaluate(b1, spy, *C2_WINDOW, bps)
        k = PREDEV_KIND if bps == 5 else "stress"
        kinds[("c2", "pre2016", bps)] = kinds[("c2_b1", "pre2016", bps)] = k
    runs[("c2", "dev", 5.0)] = evaluate(c2, gold, DEV[0], DEV[1], 5.0)
    kinds[("c2", "dev", 5.0)] = "dev"
    c = c2.components(gold.clip(end=C2_WINDOW[1]))
    fr = c["frac_b1"].loc[C2_WINDOW[0]:C2_WINDOW[1]]
    diag["c2_allocation"] = {"mean_b1_frac": round(float(fr.mean()), 4), "min": round(float(fr.min()), 4),
                             "max": round(float(fr.max()), 4),
                             "resets": int(((c["resets"] >= C2_WINDOW[0]) & (c["resets"] <= C2_WINDOW[1])).sum())}

    # ---- R4-1 core portfolio
    p_start = first_full_month_end(data, PRE_DEV[1])
    print("R4-1 primary window start:", p_start.date())
    windows = {"primary": (p_start, PRE_DEV[1]), "secondary": (pd.Timestamp("2003-01-31"), PRE_DEV[1]),
               "dev": (DEV[0], DEV[1])}
    for bps in (5.0, 10.0, 20.0):
        runs[("core", "primary", bps)] = evaluate(core, data, *windows["primary"], bps)
        kinds[("core", "primary", bps)] = PREDEV_KIND if bps == 5 else "stress"
        if bps == 5.0:
            diag["core_primary_allocation"] = allocation_diag(core, runs[("core", "primary", bps)])
    runs[("core", "secondary", 5.0)] = evaluate(core, data, *windows["secondary"], 5.0)
    kinds[("core", "secondary", 5.0)] = PREDEV_KIND
    diag["core_secondary_allocation"] = allocation_diag(core, runs[("core", "secondary", 5.0)])
    for bps in (5.0, 10.0):
        runs[("core", "dev", bps)] = evaluate(core, data, *windows["dev"], bps)
        kinds[("core", "dev", bps)] = "dev" if bps == 5 else "stress"
        if bps == 5.0:
            diag["core_dev_allocation"] = allocation_diag(core, runs[("core", "dev", bps)])
    for bps in (5.0, 10.0):
        runs[("b1", "primary", bps)] = evaluate(b1, spy, *windows["primary"], bps)
        runs[("carver", "primary", bps)] = evaluate(carver, spy, *windows["primary"], bps)
        runs[("sleeve", "primary", bps)] = evaluate(sleeve, data, *windows["primary"], bps)
        kinds[("b1", "primary", bps)] = kinds[("sleeve", "primary", bps)] = "rerun"
        kinds[("carver", "primary", bps)] = PREDEV_KIND if bps == 5 else "stress"
    runs[("blend", "primary", 5.0)] = evaluate(blend, data, *windows["primary"], 5.0)
    kinds[("blend", "primary", 5.0)] = "rerun"
    for k, s, d in (("b1", b1, spy), ("carver", carver, spy), ("sleeve", sleeve, data)):
        runs[(k, "dev", 5.0)] = evaluate(s, d, *windows["dev"], 5.0)
        kinds[(k, "dev", 5.0)] = "rerun"

    rows = {f"{k[0]}|{k[1]}|{int(k[2])}": summary(v) for k, v in runs.items()}
    tbl = pd.DataFrame(rows).T
    cols = ["window", "cagr", "sharpe", "vol", "max_dd", "turnover", "cost_sr_10", "precost_sharpe", "spy_sharpe",
            "spy_dd", "ret_2008", "ret_2020", "ret_2022", "ret_covid_crash"]
    print(tbl[cols].to_string(float_format=lambda x: f"{x:+.3f}"))

    T = lambda k, w, b: rows[f"{k}|{w}|{b}"]   # noqa: E731
    cors = {
        "c2_vs_b1_pre2016": corr(runs[("c2", "pre2016", 5.0)]["eq"], runs[("c2_b1", "pre2016", 5.0)]["eq"]),
        "core_vs_b1_primary": corr(runs[("core", "primary", 5.0)]["eq"], runs[("b1", "primary", 5.0)]["eq"]),
        "core_vs_spy_primary": corr(runs[("core", "primary", 5.0)]["eq"], runs[("core", "primary", 5.0)]["beq"]),
        "core_vs_b1_dev": corr(runs[("core", "dev", 5.0)]["eq"], runs[("b1", "dev", 5.0)]["eq"]),
    }
    print("allocation diagnostics:", json.dumps(diag, indent=1, default=str))
    print("correlations:", json.dumps(cors, indent=1))

    # ---- verdicts
    vc2 = {}
    for b in (5, 10):
        r, cmp = T("c2", "pre2016", b), T("c2_b1", "pre2016", b)
        vc2[f"sharpe_gt_b1@{b}"] = r["sharpe"] > cmp["sharpe"]
        vc2[f"dd_le_b1@{b}"] = r["max_dd"] >= cmp["max_dd"]
    vc2["PASS"] = all(vc2.values())
    v4 = {}
    for b in (5, 10):
        r = T("core", "primary", b)
        for k in ("b1", "carver", "sleeve"):
            v4[f"sharpe_gt_{k}@{b}"] = r["sharpe"] > T(k, "primary", b)["sharpe"]
        v4[f"dd_le_b1@{b}"] = r["max_dd"] >= T("b1", "primary", b)["max_dd"]
    core5 = runs[("core", "primary", 5.0)]
    sl = speed_limit_from_returns(rets(core5)["ret"], core5["res"].annual_turnover, cost_bps=10.0,
                                  slippage_bps_in_returns=5.0, basis="absolute")
    v4["speed_limit"] = sl.passes
    v4["dev_noninferior"] = T("core", "dev", 5)["sharpe"] >= T("b1", "dev", 5)["sharpe"] - 0.10
    v4["PASS"] = all(v4.values())
    print("C2 verdict:", vc2, "\nR4-1 verdict:", v4, "\nR4-1 speed limit:", sl)
    c2r = runs[("c2", "pre2016", 5.0)]
    sl_c2 = speed_limit_from_returns(rets(c2r)["ret"], c2r["res"].annual_turnover, cost_bps=10.0, basis="absolute")
    print("C2 speed limit (reported, not a C2 bar):", sl_c2)

    # ---- SPA vs SPY (reported, not a bar)
    spa = {}
    pr = {"core_portfolio": rets(runs[("core", "primary", 5.0)])}
    spa["core_primary"] = spa_test(excess_matrix(pr), n_boot=2000)
    fam = {"core_portfolio": pr["core_portfolio"], "spy_voltarget": rets(runs[("b1", "primary", 5.0)]),
           "spy_carver": rets(runs[("carver", "primary", 5.0)]),
           "etf_trend_sleeve": rets(runs[("sleeve", "primary", 5.0)]),
           "b1_trend_blend": rets(runs[("blend", "primary", 5.0)]), "b1_gold": rets(runs[("c2", "pre2016", 5.0)])}
    spa["etf_family_primary"] = spa_test(excess_matrix(fam), n_boot=2000)
    spa["etf_family_primary_volmatched_rf"] = spa_vol_matched(fam, n_boot=2000)   # default: financed at T-bills
    spa["etf_family_primary_volmatched"] = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000,
                                                    mode="vol_matched")   # legacy rf = 0 (pre-2026-11 tables)
    spa["c2_pre2016"] = spa_test(excess_matrix({"b1_gold": rets(runs[("c2", "pre2016", 5.0)])}), n_boot=2000)
    for k, v in spa.items():
        print(f"SPA {k}:", v)

    logged = []
    if a.log:
        notes = {"c2": "C2 trial (prereg round2_b1_gold.md)", "c2_b1": "comparator for C2 (B1, same data/window)",
                 "core": "R4-1 trial (prereg round4_core_portfolio.md)",
                 "b1": "comparator for R4-1 (B1 re-run, same data/window)",
                 "carver": "comparator for R4-1 (R3-1 spy_carver, same data/window)",
                 "sleeve": "comparator for R4-1 (R3-2 sleeve re-run)",
                 "blend": "R3-2 blend re-run for the SPA family"}
        for key, run in runs.items():
            k, wname, bps = key
            st = run["strategy"]
            note = f"{notes[k]}; window={wname}; weights causal on full history ≤ window end"
            if key == ("c2", "dev", 5.0):
                note += "; DEV ALREADY SEEN (informal 80/20 blend): descriptive only, NOT evidence"
            if k in ("carver", "core"):
                note += f"; FDM={fdm:.4f}"
            row = log_trial(_metrics_row(st.name, st.params, kinds[key], run["eq"], run["beq"], run["m"], run["bm"],
                                         run["res"], bps, UNIVERSE, note), returns=rets(run))
            logged.append(row)
        print("logged", len(logged), "rows;", sum(1 for k in kinds.values() if k != "rerun"), "trials")

    summ = {}
    for key in (("core", "primary", 5.0), ("c2", "pre2016", 5.0), ("core", "dev", 5.0)):
        run = runs[key]
        r = rets(run)
        row = {"strategy": run["strategy"].name, "sharpe": run["m"].sharpe, "n_obs": len(r), "kind": kinds[key],
               "slippage_bps": 5.0}
        s = summarize(row, returns=r["ret"], bench=r["bench"], turnover=run["res"].annual_turnover)
        summ["|".join(map(str, key))] = {k: (v if isinstance(v, int | float | str) else str(v)) for k, v in s.items()}
    print("validation summaries:", json.dumps(summ, indent=1, default=str))
    print("registry trial_stats():", trial_stats())

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"fdm": fdm, "rows": rows, "cors": cors, "diag": diag,
                       "vc2": {k: bool(x) for k, x in vc2.items()}, "v4": {k: bool(x) for k, x in v4.items()},
                       "speed_limit_core": str(sl), "speed_limit_c2": str(sl_c2),
                       "spa": {k: {"p_spa_c": v.p_spa_consistent, "p_rc": v.p_rc, "n_obs": v.n_obs,
                                   "table": v.table.round(4).to_dict()} for k, v in spa.items()},
                       "summaries": summ, "primary_start": str(p_start.date())}, f, indent=1, default=str)


if __name__ == "__main__":
    main()
