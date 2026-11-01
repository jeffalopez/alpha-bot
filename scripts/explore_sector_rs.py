"""SRS-1: run the pre-registered sector relative-strength rotation ONCE on DEV, then PRE_DEV
(research/prereg/explore_sector_rs_rotation.md, Amendment A is the frozen spec).

  PYTHONPATH=src .venv/bin/python scripts/explore_sector_rs.py [--out PATH] [--dry]

Data: Yahoo total-return bars (longhist, extend=False) for the 9 SPDR sector ETFs + SPY; cash = CASH
(FRED DTB3 index). Weights are causal on all history ≤ the window end; evaluation starts at the
window's first session with a forced initial decision (`round3_trials.evaluate`), SPY on the same dates.
DEV 2016-01-04 → 2022-12-30: base + 6 plateau neighbours + ex-XLK at 5 bps, base at 10 / 20 bps.
PRE_DEV 2000-01-03 → 2015-12-31: base at 5 bps. Everything is computed first; 11 rows are logged at
the end; run it once. `--dry` prints data coverage only. Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import pandas as pd
from round3_trials import evaluate

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.periods import PREDEV_KIND
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.explore_sector_rs import SECTORS, SectorRSRotation

OUT = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/sector_rs_results.pkl"))
UNIVERSE = "longhist_yahoo_9spdr_noextend+SPY+CASH(DTB3)"
DEV = (pd.Timestamp("2016-01-04"), pd.Timestamp("2022-12-30"))
PREDEV = (pd.Timestamp("2000-01-03"), pd.Timestamp("2015-12-31"))
SUBPERIODS = {"2000-2005": ("2000-01-01", "2005-12-31"), "2006-2010": ("2006-01-01", "2010-12-31"),
              "2011-2015": ("2011-01-01", "2015-12-31")}
BASE = {"lookback": 126, "top_k": 3, "filter_window": 210}
CONFIGS = {"base": BASE,
           "LB95": {**BASE, "lookback": 95}, "LB158": {**BASE, "lookback": 158},
           "K2": {**BASE, "top_k": 2}, "K4": {**BASE, "top_k": 4},
           "F158": {**BASE, "filter_window": 158}, "F262": {**BASE, "filter_window": 262},
           "exXLK": {**BASE, "sectors": tuple(s for s in SECTORS if s != "XLK")}}
PLATEAU = [k for k in CONFIGS if k not in ("base", "exXLK")]
NOTES = "SRS-1 pre-registered exploration (explore_sector_rs_rotation.md, Amendment A)"


def run(cfg: str, data, window, bps: float) -> dict:
    st = SectorRSRotation(**CONFIGS[cfg])
    out = evaluate(st, data, window[0], window[1], bps)
    d = data.clip(end=window[1])
    rf = R.resolve_rf("auto", d, out["eq"].index)
    out["m"], out["bm"] = compute_metrics(out["eq"], out["beq"], rf=rf), compute_metrics(out["beq"], rf=rf)
    out["rf"] = rf
    out["frame"] = pd.DataFrame({"ret": out["eq"].pct_change(), "bench": out["beq"].pct_change()}).dropna()
    return out


def psr_excess(f: pd.DataFrame) -> float:
    x = f["ret"] - f["bench"]
    return R.probabilistic_sharpe(R.sharpe_per_period(x), len(x), *R.return_moments(x))


def ann_sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std() * math.sqrt(R.TRADING_DAYS)) if x.std() > 0 else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    data = long_panels(list(SECTORS) + ["SPY", CASH], end=DEV[1], extend=False)
    data.meta = {**data.meta, "calendar": data.index}
    print("first bars:", data.meta["first_bar"], "| repairs:", data.meta.get("repairs"))
    if a.dry:
        print("dry run: no return statistics computed, nothing logged")
        return

    runs: dict[tuple[str, str, float], dict] = {}
    for k in CONFIGS:
        runs[(k, "dev", 5.0)] = run(k, data, DEV, 5.0)
    for bps in (10.0, 20.0):
        runs[("base", "dev", bps)] = run("base", data, DEV, bps)
    runs[("base", "predev", 5.0)] = run("base", data, PREDEV, 5.0)

    rows = {}
    for (k, w, bps), r in runs.items():
        m, bm, res = r["m"], r["bm"], r["res"]
        rows[f"{k}|{w}|{bps:g}"] = {
            "window": f"{r['eq'].index[0].date()}→{r['eq'].index[-1].date()}",
            "sharpe_xtbill": m.sharpe_excess, "spy_sharpe_xtbill": bm.sharpe_excess, "sharpe_rf0": m.sharpe,
            "cagr": m.cagr, "spy_cagr": bm.cagr, "max_dd": m.max_drawdown, "spy_dd": bm.max_drawdown,
            "vol": m.volatility, "beta": m.beta, "turnover": res.annual_turnover,
            "psr_excess_spy": psr_excess(r["frame"]),
            "sr_excess_spy": ann_sharpe(r["frame"]["ret"] - r["frame"]["bench"]),
            "cash_share": float((res.weights[CASH] > 0.5).mean()) if CASH in res.weights else math.nan,
        }
    tbl = pd.DataFrame(rows).T
    print("\n== Runs\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    for w in ("dev", "predev"):
        b = runs[("base", w, 5.0)]
        py = R.per_year_metrics(b["eq"], b["beq"])
        print(f"\n== Per year, base {w} @5 bps\n" + py.to_string(float_format=lambda v: f"{v:+.4f}"))
    pre = runs[("base", "predev", 5.0)]["frame"]
    sub = {}
    for name, (x, y) in SUBPERIODS.items():
        f = pre.loc[x:y]
        sub[name] = {"sr_excess_spy": ann_sharpe(f["ret"] - f["bench"]),
                     "ret": float((1 + f["ret"]).prod() - 1), "spy_ret": float((1 + f["bench"]).prod() - 1)}
    print("\n== PRE_DEV sub-periods\n" + json.dumps(sub, indent=1))

    fam = {k: runs[(k, "dev", 5.0)]["frame"] for k in CONFIGS}
    base = runs[("base", "dev", 5.0)]
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    spa_vm = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=base["rf"].reindex(base["frame"].index)),
                        n_boot=5000, seed=0, mode="vol_matched_rf")
    pbo = V.pbo(pd.DataFrame({k: fam[k]["ret"] for k in ["base", *PLATEAU]}))
    print(f"\n== SPA (excess, K={len(fam)}): {spa}\n== SPA vol-matched rf-financed (report only): {spa_vm}\n"
          f"== PBO (7 configs): {pbo}")
    corrs = {}
    for name in ("spy_voltarget", "b1_trend_blend"):
        for k, v in V.registry_returns(strategies=[name], kinds=("dev", "rerun")).items():
            corrs[k] = float(base["frame"]["ret"].corr(v["ret"].reindex(base["frame"].index)))
    print("corr with saved DEV series:", corrs)

    # ---------------------------------------------------------------- log (11 rows), then verdict
    logged = {}
    for (k, w, bps), r in runs.items():
        kind = PREDEV_KIND if w == "predev" else ("exploration" if bps == 5.0 else "stress")
        st = r["strategy"]
        row = R._metrics_row(st.name, st.params, kind, r["eq"], r["beq"], r["m"], r["bm"], r["res"], bps, UNIVERSE,
                             f"{NOTES} [{k}|{w}]")
        logged[(k, w, bps)] = R.log_trial(row, returns=r["frame"])
    n, var = R.trial_stats()
    s5 = V.summarize(logged[("base", "dev", 5.0)], returns=base["frame"]["ret"], bench=base["frame"]["bench"],
                     turnover=base["res"].annual_turnover, cost_bps=10.0)
    b20 = runs[("base", "dev", 20.0)]
    bars = {
        "psr_excess_ge_0.80": s5["psr_excess"] >= 0.80,
        "dsr_gt_0.95": s5["dsr_registry"] > 0.95,
        "spa_c_le_0.10": spa.p_spa_consistent <= 0.10,
        "speed_limit_excess": s5["speed_limit_excess"].passes,
        "bhy_excess_sharpe_gt_0": s5.get("sharpe_excess_hl_bhy", -1) > 0,
        "sharpe_xtbill_gt_spy_at_20": b20["m"].sharpe_excess > b20["bm"].sharpe_excess,
        "pbo_lt_0.5": pbo.pbo < 0.5,
        "plateau_neighbours_psr_ge_0.70": bool((tbl.loc[[f"{k}|dev|5" for k in PLATEAU], "psr_excess_spy"]
                                                >= 0.70).all()),
        "ex_xlk_psr_ge_0.70": bool(tbl.loc["exXLK|dev|5", "psr_excess_spy"] >= 0.70),
    }
    bars["DEV_PASS"] = all(bars.values())
    predev_pass = sum(v["sr_excess_spy"] > 0 for v in sub.values()) >= 2
    print(f"\n== Validation (N = {n}, SR var {var:.6f})\n" + json.dumps(s5, indent=1, default=str))
    print(f"speed limits: {s5['speed_limit']} | {s5['speed_limit_excess']}")
    print("\n== DEV bars\n" + json.dumps(bars, indent=1, default=str) + f"\nPRE_DEV rule (≥2 of 3 sub-periods "
          f"excess SR > 0): {'PASS' if predev_pass else 'FAIL'}")
    pd.to_pickle({"table": tbl, "subperiods": sub, "spa": spa, "spa_vm": spa_vm, "pbo": pbo, "summary": s5,
                  "bars": bars, "predev_pass": predev_pass, "corrs": corrs, "registry_n": n,
                  "returns": {f"{k}|{w}|{b:g}": r["frame"] for (k, w, b), r in runs.items()}}, a.out)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
