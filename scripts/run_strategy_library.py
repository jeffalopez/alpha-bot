"""Run the pre-registered strategy-library trials on DEV (2016–2022) and log every one.

  PYTHONPATH=src .venv/bin/python scripts/run_strategy_library.py [--trials A1,A2,...] [--notes "..."]
                                                                    [--stress A1,B1] [--out results.pkl]

Trials (pre-registered 2026-10-31, see research/topics/results-round1.md):
  A1 quality_core, A2 quality_plus, A3 quality_plus_mom (top-500 universe, 50 names, buffer 50/100,
  10% cap, delisting haircut 30%), B1 spy_voltarget, B2 spy_trend_vol (SPY + BIL), and
  C1 best_A_voltarget (the A trial with the best DEV Sharpe, scaled by the B1 rule).

Needs `scripts/build_stock_inputs.py` to have been run. Never touches the holdout.
These trials predate prereg files: any new logged run needs `--prereg <id>` (a committed research/prereg/<id>.md,
`research.check_prereg`); `--stress` rows are exempt.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.backtest.vector import Panels
from alpha_bot.data.benchmark import TR_PATCHED, with_total_return_benchmark
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.stock_inputs import repair_unadjusted_splits
from alpha_bot.data.universe import load_universe
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.library import (
    BestAVolTarget,
    QualityCore,
    QualityPlus,
    QualityPlusMom,
    SpyTrendVol,
    SpyVolTarget,
)

INPUTS = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))
A_TRIALS = {"A1": QualityCore, "A2": QualityPlus, "A3": QualityPlusMom}
B_TRIALS = {"B1": SpyVolTarget, "B2": SpyTrendVol}
FAMILIES = {"A": ["quality_core", "quality_plus", "quality_plus_mom", "best_A_voltarget"],
            "B": ["spy_voltarget", "spy_trend_vol"]}


def load_data(spy_total_return: bool = True):
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    inputs = pd.read_pickle(INPUTS)
    bulk = BulkBars(cache_dir=os.path.expanduser("~/alpha-bot/data/cache"), log=lambda m: None)
    bil = bulk.fetch(["BIL"], ALPACA_HISTORY_START, R.DEV[1].date(), adjustment="all")["BIL"]
    # BIL 1:2 reverse split 2017-11-30: BulkBars repairs it now (bulk.repairs); this second pass is a no-op.
    bil, bil_fix = repair_unadjusted_splits(bil[bil["volume"] > 0])
    print(f"BIL split repairs: loader {[str(r) for r in bulk.repairs]}, extra {bil_fix}")
    bil = bil.reindex(panels.index)
    spy = panels.benchmark
    if spy_total_return:   # patch Alpaca's 2 missed SPY dividends, for SPY-as-asset (B trials) and benchmark
        spy = with_total_return_benchmark(panels).benchmark
    fields = ("open", "high", "low", "close", "volume")
    spy_meta = {"calendar": panels.index, **({"benchmark_adjustment": TR_PATCHED} if spy_total_return else {})}
    spy_panels = Panels(**{f: pd.DataFrame({"SPY": spy[f], "BIL": bil[f]}) for f in fields}, benchmark=spy,
                        meta=spy_meta)
    stock_cash = Panels(**{f: getattr(panels, f).assign(BIL=bil[f]) for f in fields},
                        universe=panels.universe.assign(BIL=False), benchmark=spy, meta={**panels.meta, **spy_meta})
    return panels, stock_cash, spy_panels, inputs, delist, uni


def excess_psr(run: R.DevRun) -> float:
    r = run.returns
    b = run.bench_equity.pct_change().reindex(r.index)
    ex = (r - b).dropna()
    sk, ku = R.return_moments(ex)
    return R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku)


def summarize(label: str, run: R.DevRun) -> dict:
    m, bm = run.metrics, run.bench_metrics
    py = R.per_year_metrics(run.equity, run.bench_equity)
    return {"label": label, "strategy": run.strategy, "params": run.params,
            "start": str(run.equity.index[0].date()), "end": str(run.equity.index[-1].date()),
            "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown, "beta": m.beta,
            "alpha": m.alpha, "turnover": run.result.annual_turnover, "costs": run.result.total_costs,
            "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe, "spy_vol": bm.volatility, "spy_dd": bm.max_drawdown,
            "psr": run.psr, "psr_excess": excess_psr(run),
            "per_year": {int(y): (float(r["return"]), float(r["bench_return"])) for y, r in py.iterrows()},
            "sr_pp": R.sharpe_per_period(run.returns), "n_obs": len(run.returns),
            "moments": R.return_moments(run.returns)}


def subperiods(run: R.DevRun) -> dict:
    out = {}
    for a, b in (("2017-01-01", "2019-12-31"), ("2020-01-01", "2022-12-31")):
        eq = run.equity.loc[a:b]
        beq = run.bench_equity.loc[a:b]
        m, bm = compute_metrics(eq, beq), compute_metrics(beq)
        out[f"{a[:4]}-{b[:4]}"] = {"cagr": m.cagr, "sharpe": m.sharpe, "max_dd": m.max_drawdown, "spy_cagr": bm.cagr,
                                   "spy_sharpe": bm.sharpe, "spy_dd": bm.max_drawdown}
    return out


def dsr_for(s: dict, family: list[str] | None = None, registry: Path | None = None) -> tuple[float, int]:
    """DSR under the house rule (`research.trial_stats`: N = the whole registry, V = daily-class rows); with
    `family`, N and V of that family's rows only (context, not the house number)."""
    n, var = R.trial_stats(registry, strategy=family)
    sk, ku = s["moments"]
    return R.deflated_sharpe(s["sr_pp"], s["n_obs"], n, var, sk, ku), n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", default="A1,A2,A3,B1,B2,C1")
    ap.add_argument("--stress", default="", help="labels to rerun at 10 and 20 bps (kind=stress)")
    ap.add_argument("--c1-base", default="", help="override: A strategy name for C1 (else best A by Sharpe)")
    ap.add_argument("--notes", default="")
    ap.add_argument("--prereg", default=None, help="committed research/prereg/<id>.md the logged rows belong to")
    ap.add_argument("--out", default="research_library_results.pkl")
    ap.add_argument("--no-spy-total-return", action="store_true",
                    help="use Alpaca's SPY as-is (misses 2 DEV dividends, ~15 bp/yr low); default patches it")
    a = ap.parse_args()
    if a.prereg:
        R.use_prereg(a.prereg)
    stocks, stock_cash, spy_panels, inputs, delist, uni = load_data(not a.no_spy_total_return)
    fund = {"signals": inputs["signals"]}
    hit = delist[delist["reason"] != ""]
    print(f"delisted in DEV: {len(delist)}, haircut applied to {len(hit)}: {hit['reason'].to_dict()}")
    out_path = Path(a.out)
    results = pd.read_pickle(out_path) if out_path.exists() else {"runs": {}, "stress": {}, "sub": {}}
    runs: dict[str, R.DevRun] = {}
    want = a.trials.split(",") if a.trials else []

    def run(label, strat, panels, f=None, slip=5.0, kind="dev"):
        note = f"pre-registered trial {label}" + (f"; {a.notes}" if a.notes else "")
        r = R.run_dev(strat, panels, fundamentals=f, slippage_bps=slip, max_weight=0.10 if label[0] == "A" else None,
                      kind=kind, universe=uni if label[0] in "AC" else "SPY+BIL", notes=note,
                      benchmark_total_return=not a.no_spy_total_return)
        print(f"{label} {strat.name} slip={slip}: Sharpe {r.metrics.sharpe:.3f} CAGR {r.metrics.cagr:.3%} "
              f"DD {r.metrics.max_drawdown:.1%} SPY Sharpe {r.bench_metrics.sharpe:.3f} "
              f"({r.equity.index[0].date()}→{r.equity.index[-1].date()})")
        return r

    for lab, cls in A_TRIALS.items():
        if lab in want:
            runs[lab] = run(lab, cls(), stocks, fund)
    for lab, cls in B_TRIALS.items():
        if lab in want:
            runs[lab] = run(lab, cls(), spy_panels)
    for lab, r in runs.items():
        results["runs"][lab] = summarize(lab, r)
        results["sub"][lab] = subperiods(r)
    if "C1" in want:
        a_sh = {lab: results["runs"][lab]["sharpe"] for lab in A_TRIALS if lab in results["runs"]}
        base = a.c1_base or results["runs"][max(a_sh, key=a_sh.get)]["strategy"]
        print(f"C1 base selection by DEV Sharpe: {a_sh} → {base}")
        runs["C1"] = run("C1", BestAVolTarget(base=base), stock_cash, fund)
        results["runs"]["C1"] = summarize("C1", runs["C1"])
        results["sub"]["C1"] = subperiods(runs["C1"])
        results["c1_selection"] = {"sharpes": a_sh, "base": base}
    for lab in [x for x in a.stress.split(",") if x]:
        s = results["runs"][lab]
        for slip in (10.0, 20.0):
            if lab[0] == "A":
                strat, panels, f = A_TRIALS[lab](), stocks, fund
            elif lab[0] == "B":
                strat, panels, f = B_TRIALS[lab](), spy_panels, None
            else:
                strat, panels, f = BestAVolTarget(base=s["params"]["base"], slippage_bps=slip), stock_cash, fund
            r = run(lab, strat, panels, f, slip=slip, kind="stress")
            results["stress"][f"{lab}@{slip:g}"] = summarize(lab, r)
    # DSR for everything, with the registry as it stands now
    for _key, s in [*results["runs"].items(), *results["stress"].items()]:
        fam = FAMILIES["A"] if s["strategy"] in FAMILIES["A"] else FAMILIES["B"]
        s["dsr_all"], s["n_all"] = dsr_for(s)
        s["dsr_family"], s["n_family"] = dsr_for(s, fam)
    pd.to_pickle(results, out_path)
    print(json.dumps({k: {kk: v[kk] for kk in ("sharpe", "cagr", "psr", "psr_excess", "dsr_all", "n_all",
                                                "dsr_family", "n_family")}
                      for k, v in [*results["runs"].items(), *results["stress"].items()]}, indent=1, default=str))


if __name__ == "__main__":
    main()
