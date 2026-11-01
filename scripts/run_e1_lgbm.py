"""Run exploration experiment E1 (research/prereg/explore_e1_lgbm.md) on DEV and log it.

  PYTHONPATH=src .venv/bin/python scripts/run_e1_lgbm.py [--out e1_results.pkl] [--no-log]

Trains the walk-forward LightGBM ensemble once, scores the equal-weight composite of the same 25
features, then backtests both at 5 / 10 / 20 bps (6 registry rows, kind="exploration"), and
prints per-era IC tables, portfolio metrics vs SPY, PSR / PSR excess / DSR (N = all registry
rows) and feature importances. Needs `scripts/build_stock_inputs.py` caches. Never touches the
holdout: every panel is clipped to DEV before any feature is built.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data.universe import load_universe
from alpha_bot.ml import ranker as RK
from alpha_bot.strategies.ml import LGBMRanker, MLFeatureComposite
from alpha_bot.strategies.signal import SignalStrategy

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
COSTS = (5.0, 10.0, 20.0)


def load_inputs():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    panels, _ = apply_delisting_haircut(panels, raw_close)
    si = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")
    fund = pd.read_pickle(CACHE / "fundamentals_panel_dev.pkl")
    fund = fund[fund.index.get_level_values("date") <= R.DEV[1]]
    cmap = si["meta"]["cik_map"].dropna(subset=["cik"])
    inputs = {"signals": {k: v.loc[: R.DEV[1]] for k, v in si["signals"].items()}, "fund": fund,
              "cik_of": {i: int(k) for i, k in cmap["cik"].items()}, "raw_close": raw_close}
    uni = f"alpaca_top500_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    return panels, inputs, uni


def frozen(name: str, params: dict, w: pd.DataFrame) -> SignalStrategy:
    """A strategy that returns precomputed weights (so the ensemble is trained once for 3 cost runs)."""
    cls = type(f"Frozen_{name}", (SignalStrategy,), {"name": name, "rebalance": "monthly",
                                                     "default_params": dict(params),
                                                     "weights": lambda self, data, f=None: w.reindex(data.index)})
    return cls()


def ic_stats(ic: pd.Series) -> dict:
    n = len(ic)
    sd = float(ic.std())
    return {"mean": float(ic.mean()), "std": sd, "t": float(ic.mean() / (sd / math.sqrt(n))) if sd > 0 else 0.0,
            "hit": float((ic > 0).mean()), "n": n}


def excess_psr(run: R.DevRun) -> float:
    r = run.returns
    ex = (r - run.bench_equity.pct_change().reindex(r.index)).dropna()
    sk, ku = R.return_moments(ex)
    return R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="e1_results.pkl")
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    t0 = time.monotonic()
    panels, inputs, uni = load_inputs()
    print(f"data loaded {time.monotonic() - t0:.0f}s: {panels.close.shape}")

    model = LGBMRanker()
    t1 = time.monotonic()
    w_model = model.weights(panels, inputs)
    train_s = time.monotonic() - t1
    print(f"model trained + scored in {train_s:.0f}s")
    comp = MLFeatureComposite()
    w_comp = comp.weights(panels, inputs)
    L = model.last
    wf: RK.WalkForwardOutput = L["wf"]

    # ---------------------------------------------------------------- IC (test eras with a label inside DEV)
    y_raw = L["y_raw"]
    comp_long = comp.last["composite"].stack(future_stack=True).reindex(L["X"].index)
    eras = L["eras"]
    test_eras = eras[(eras >= pd.Timestamp("2017-12-29")) & (eras <= pd.Timestamp("2022-11-30"))]

    def ic(s):
        e = s.index.get_level_values("era")
        return RK.era_spearman(s[e.isin(test_eras)], y_raw).reindex(test_eras)

    ics = pd.DataFrame({"model": ic(wf.score), "model_raw": ic(wf.raw_score), "composite": ic(comp_long)})
    ics["diff"] = ics["model"] - ics["composite"]
    ic_summary = {k: ic_stats(ics[k].dropna()) for k in ics}
    ic_year = ics.groupby(ics.index.year).mean()

    # ---------------------------------------------------------------- portfolios
    runs = {}
    for label, strat, w in (("lgbm_ranker", model, w_model), ("ml_feature_composite", comp, w_comp)):
        params = {k: (list(v) if isinstance(v, tuple) else v) for k, v in strat.params.items()}
        for slip in COSTS:
            fz = frozen(label, params, w)
            note = (f"E1 exploration (prereg research/prereg/explore_e1_lgbm.md) @ {slip:g}bps; "
                    + ("" if slip == 5.0 else "cost stress row; ")
                    + ("baseline: equal-weight composite of the same 25 features" if label != "lgbm_ranker"
                       else "LightGBM 5 seeds x 3 windows, 50% neutralization top-5 risky, purged WF 2018-22"))
            r = R.run_dev(fz, panels, slippage_bps=slip, max_weight=0.10, kind="exploration", universe=uni,
                          notes=note, log=not a.no_log)
            runs[(label, slip)] = r
            print(f"{label} @{slip:g}: Sharpe {r.metrics.sharpe:.3f} CAGR {r.metrics.cagr:.2%} "
                  f"({r.equity.index[0].date()}→{r.equity.index[-1].date()})")
    n_all, var_all = R.trial_stats()
    port = {}
    for (label, slip), r in runs.items():
        m, bm = r.metrics, r.bench_metrics
        sr = R.sharpe_per_period(r.returns)
        sk, ku = R.return_moments(r.returns)
        port[f"{label}@{slip:g}"] = {
            "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown, "beta": m.beta,
            "alpha": m.alpha, "turnover": r.result.annual_turnover, "costs": r.result.total_costs,
            "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe, "spy_dd": bm.max_drawdown, "psr": r.psr,
            "psr_excess": excess_psr(r), "dsr_all": R.deflated_sharpe(sr, len(r.returns), n_all, var_all, sk, ku),
            "n_all": n_all, "start": str(r.equity.index[0].date()), "end": str(r.equity.index[-1].date()),
            "per_year": {int(y): (float(x["return"]), float(x["bench_return"]))
                         for y, x in R.per_year_metrics(r.equity, r.bench_equity).iterrows()}}

    imp = wf.importances
    imp_mean = imp.mean().sort_values(ascending=False)
    imp_year = imp.groupby(level=0).mean().T if len(imp) else pd.DataFrame()
    beats = (ic_summary["diff"]["t"] >= 2.0 and ic_summary["diff"]["mean"] > 0
             and port["lgbm_ranker@10"]["sharpe"] > port["ml_feature_composite@10"]["sharpe"])
    res = {"ic": ics, "ic_summary": ic_summary, "ic_year": ic_year, "portfolio": port, "importance": imp_mean,
           "importance_year": imp_year, "risky": wf.risky, "train": wf.train_eras, "beats": beats,
           "train_seconds": train_s, "total_seconds": time.monotonic() - t0}
    pd.to_pickle(res, a.out)

    pd.set_option("display.width", 200)
    print("\nIC summary:\n" + pd.DataFrame(ic_summary).T.to_string(float_format=lambda x: f"{x:.4f}"))
    print("\nIC by year:\n" + ic_year.to_string(float_format=lambda x: f"{x:+.4f}"))
    print("\nPortfolio:\n" + pd.DataFrame(port).T.drop(columns="per_year").to_string(
        float_format=lambda x: f"{x:.4f}"))
    print("\nPer year (strategy, SPY):\n" + json.dumps({k: v["per_year"] for k, v in port.items()}, indent=0))
    print("\nRisky (neutralized) features by year: " + json.dumps(wf.risky))
    print("\nTraining windows: " + json.dumps({k: {kk: str(vv) for kk, vv in v.items()}
                                               for k, v in wf.train_eras.items()}))
    print("\nFeature importance (mean normalized gain):\n" + imp_mean.to_string(float_format=lambda x: f"{x:.4f}"))
    print("\nImportance by year:\n" + imp_year.to_string(float_format=lambda x: f"{x:.3f}"))
    print(f"\nModel beats composite (pre-registered rule): {beats}")
    print(f"registry N = {n_all}; train {train_s:.0f}s; total {time.monotonic() - t0:.0f}s")


if __name__ == "__main__":
    main()
