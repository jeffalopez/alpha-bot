"""C1 factor-ETF sleeve: the single pre-registered exploration run (research/prereg/c1_factor_etf.md,
committed before this script existed).

  PYTHONPATH=src ~/alpha-bot/.venv/bin/python scripts/c1_factor_etf.py [--log] [--out results.json]

Every backtest is computed first with nothing printed; with --log, all rows are logged to the registry
(kind="exploration", returns saved; B1's DEV row as "rerun" if it reproduces the registry) before any
number is shown. Never touches the holdout: every loader refuses dates ≥ 2023-01-01.
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np
import pandas as pd

from alpha_bot.backtest.periods import run_predev
from alpha_bot.backtest.research import (
    _metrics_row,
    load_trials,
    log_trial,
    per_year_metrics,
    probabilistic_sharpe,
    return_moments,
    run_dev,
    sharpe_per_period,
    trial_stats,
)
from alpha_bot.backtest.validation import excess_matrix, pbo, spa_test, summarize
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.factor_etf import EtfHold, FactorEtfBlend, FactorEtfVolTarget
from alpha_bot.strategies.library import SpyVolTarget

UNIVERSE = "longhist_yahoo:QUAL,USMV,MTUM,SPLV,VLUE,IJR,IJH,RSP,SPY+CASH(DTB3)"
HOLDS = ("QUAL", "USMV", "MTUM", "SPLV", "VLUE", "IJR", "IJH", "RSP")
PLATEAU = [("risk_window", 47), ("risk_window", 79), ("sigma_target", 0.12), ("sigma_target", 0.20),
           ("vol_window", 15), ("vol_window", 25)]
EXTRA_END = pd.Timestamp("2015-12-31")
B1_DEV_SHARPE = 0.7553          # registry rows 101/164/444 (longhist, CASH, 5 bps)


def frame(eq: pd.Series, beq: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"ret": eq.pct_change(), "bench": beq.pct_change()}).dropna()


def compute(panel: pd.DataFrame) -> list[dict]:
    runs: list[dict] = []

    def dev(strategy, tag, bps=5.0):
        r = run_dev(strategy, panel, slippage_bps=bps, log=False, kind="exploration")
        runs.append({"tag": tag, "window": "dev", "strategy": strategy, "bps": bps, "run": r})

    dev(FactorEtfVolTarget(), "base")
    for k, v in PLATEAU:
        dev(FactorEtfVolTarget(**{k: v}), f"plateau:{k}={v}")
    dev(FactorEtfVolTarget(), "stress", 10.0)
    dev(FactorEtfVolTarget(), "stress", 20.0)
    dev(FactorEtfBlend(), "diag:blend")
    dev(SpyVolTarget(cash_symbol=CASH), "diag:b1")
    for s in HOLDS:
        dev(EtfHold(symbol=s), f"hold:{s}")

    extra = panel.clip(end=EXTRA_END)
    first = run_predev(FactorEtfVolTarget(), extra, log=False)
    start = first.equity.index[0]

    def ext(strategy, tag, bps=5.0):
        r = run_predev(strategy, extra, start=start, slippage_bps=bps, log=False)
        runs.append({"tag": tag, "window": "extra_2013_2015", "strategy": strategy, "bps": bps, "run": r})

    ext(FactorEtfVolTarget(), "base")
    ext(FactorEtfVolTarget(), "stress", 20.0)
    ext(FactorEtfBlend(), "diag:blend")
    ext(SpyVolTarget(cash_symbol=CASH), "diag:b1")
    return runs


def log_all(runs: list[dict]) -> None:
    for x in runs:
        r, st = x["run"], x["strategy"]
        kind = "exploration"
        if x["window"] == "dev" and x["tag"] == "diag:b1" and x["bps"] == 5.0 \
                and round(r.metrics.sharpe, 4) == B1_DEV_SHARPE:
            kind = "rerun"
        notes = f"C1 factor-ETF prereg c1_factor_etf.md; role={x['tag']}; window={x['window']}"
        row = _metrics_row(st.name, st.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                           r.result, x["bps"], UNIVERSE, notes)
        x["row"] = log_trial(row, returns=frame(r.equity, r.bench_equity))
        x["kind"] = kind


def stats(x: dict, rf: pd.Series) -> dict:
    r = x["run"]
    m, bm = r.metrics, r.bench_metrics
    ex = (r.equity.pct_change() - r.bench_equity.pct_change()).dropna()
    esk, eku = return_moments(ex)
    return {"tag": x["tag"], "window": x["window"], "bps": x["bps"], "kind": x.get("kind"),
            "start": str(r.equity.index[0].date()), "end": str(r.equity.index[-1].date()),
            "sharpe_xtbill": m.sharpe_excess, "spy_sharpe_xtbill": bm.sharpe_excess,
            "cagr": m.cagr, "spy_cagr": bm.cagr, "maxdd": m.max_drawdown, "spy_maxdd": bm.max_drawdown,
            "vol": m.volatility, "spy_vol": bm.volatility, "beta": m.beta, "turnover": r.result.annual_turnover,
            "psr_excess": probabilistic_sharpe(sharpe_per_period(ex), len(ex), esk, eku)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    panel = long_panels(["SPY", *HOLDS, CASH], start="2011-01-01")
    runs = compute(panel)
    if a.log:
        log_all(runs)
    rf = panel.close[CASH].pct_change()
    table = [stats(x, rf) for x in runs]
    df = pd.DataFrame(table)
    pd.set_option("display.width", 250)
    print(df.drop(columns=["kind"]).to_string(float_format=lambda v: f"{v:.4f}"))

    base = next(x for x in runs if x["tag"] == "base" and x["window"] == "dev")
    b1 = next(x for x in runs if x["tag"] == "diag:b1" and x["window"] == "dev")
    blend = next(x for x in runs if x["tag"] == "diag:blend" and x["window"] == "dev")
    fam = [x for x in runs if x["window"] == "dev" and x["bps"] == 5.0
           and (x["tag"] == "base" or x["tag"].startswith("plateau") or x["tag"] == "diag:blend")]
    series = {x["tag"]: frame(x["run"].equity, x["run"].bench_equity) for x in fam}
    out: dict = {"table": table}
    for mode in ("excess", "vol_matched_rf"):
        res = spa_test(excess_matrix(series, mode, rf=rf if mode == "vol_matched_rf" else None), mode=mode)
        out[f"spa_{mode}"] = {"p_spa_c": res.p_spa_consistent, "best": res.best}
        print(res)
    grid = pd.DataFrame({k: v["ret"] for k, v in series.items() if k != "diag:blend"}).dropna()
    pr = pbo(grid)
    out["pbo"] = pr.pbo
    print(f"PBO over {grid.shape[1]} configs: {pr.pbo:.3f}")
    br = base["run"]
    bench = br.bench_equity.pct_change().dropna()
    s = summarize(base.get("row") or _metrics_row(br.strategy, br.params, "exploration", br.equity,
                                                     br.bench_equity, br.metrics, br.bench_metrics, br.result,
                                                     5.0, UNIVERSE, ""),
                  returns=br.returns, bench=bench, turnover=br.result.annual_turnover)
    out["summary"] = {k: (str(v) if not isinstance(v, float | int) else v) for k, v in s.items()}
    print({k: out["summary"][k] for k in ("n_trials", "dsr_registry", "psr_excess", "sharpe_excess_hl_bhy",
                                           "speed_limit", "speed_limit_excess") if k in out["summary"]})
    out["n_trials_registry"] = trial_stats()[0]
    corr = pd.concat([br.returns, b1["run"].returns, blend["run"].returns, bench], axis=1,
                     keys=["c1", "b1", "blend", "spy"]).dropna().corr()
    out["corr"] = corr.round(3).to_dict()
    print(corr.round(3))
    for name, x in (("C1", base), ("B1", b1), ("blend", blend)):
        py = per_year_metrics(x["run"].equity, x["run"].bench_equity)
        rfy = rf.reindex(x["run"].returns.index).groupby(x["run"].returns.index.year)
        rr = x["run"].returns.groupby(x["run"].returns.index.year)
        bb = bench.groupby(bench.index.year)
        py["sharpe_xtbill"] = [float((g - rfy.get_group(y)).mean() / g.std() * math.sqrt(252)) for y, g in rr]
        py["spy_sharpe_xtbill"] = [float((g - rfy.get_group(y)).mean() / g.std() * math.sqrt(252)) for y, g in bb]
        out[f"per_year_{name}"] = py.round(4).reset_index().to_dict(orient="records")
        print(name, "\n", py.round(4).to_string())
    ext = [x for x in runs if x["window"] != "dev"]
    for x in ext:
        py = per_year_metrics(x["run"].equity, x["run"].bench_equity)
        out[f"per_year_extra_{x['tag']}_{x['bps']}"] = py.round(4).reset_index().to_dict(orient="records")
    t = load_trials()
    out["registry_rows_logged"] = int((t["notes"].astype(str).str.contains("c1_factor_etf.md")).sum())
    if a.out:
        with open(a.out, "w") as f:
            json.dump(out, f, indent=1, default=lambda v: None if isinstance(v, float) and np.isnan(v) else str(v))


if __name__ == "__main__":
    main()
