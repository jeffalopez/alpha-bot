"""R4-1: run the pre-registered Lazy Prices tests ONCE on DEV (research/prereg/round4_lazy_prices.md).

  PYTHONPATH=src .venv/bin/python scripts/round4_lazy_prices.py [--out PATH] [--dry]

(a) Monthly cross-sectional Spearman IC of the text signal vs next-1- and next-3-month returns over
    the point-in-time v2 top-500 universe (bar: 3-month IC > 0 with Newey-West t ≥ 2).
(b) A1 `quality_core` with the signal's bottom quintile excluded vs plain A1 on identical data
    (bar: ΔSharpe ≥ 0.05 at 10 bps and PSR of the daily difference ≥ 0.80).
Descriptive: equal-weight Q5 − Q1 monthly spread. Logs 8 registry rows (prereg §10); `--dry` logs
nothing (wiring check on 2016 only; prints no result statistics). Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import filing_text as ft
from alpha_bot.data.universe import load_universe
from alpha_bot.strategies.library import QualityCore
from alpha_bot.strategies.round4_text import QualityCoreLazyExcl, quintile_spread, text_signal

INPUTS = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))
OUT = Path(os.path.expanduser("~/alpha-bot/data/cache/round4_lazy_prices_results.pkl"))
SPEC = {"signal": "cos_tfidf_1a|ok_1a else cos_tfidf_full", "lag_days": 1, "max_stale_days": ft.MAX_STALE_DAYS,
        "universe": "v2 top500", "entry": "next open"}


def load(dry: bool):
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    try:
        ud, tag = load_universe(500, tag="v2"), "v2"
    except FileNotFoundError:
        ud, tag = load_universe(500), ""
    panels, _ = R.clip_to_dev(ud.panels, end=pd.Timestamp("2016-12-31") if dry else None)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500{tag}_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    inputs = pd.read_pickle(INPUTS)
    scores = ft.load_scores()
    if (scores["acceptance"] >= ft.HOLDOUT_START).any() or (scores["filing_date"] >= ft.HOLDOUT_START).any():
        raise ft.HoldoutViolation("text scores contain 2023+ filings")
    fund = {"signals": inputs["signals"], "text_scores": scores, "cik_map": ft.load_cik_map()}
    return panels, fund, uni, delist


def diff_psr(a: pd.Series, b: pd.Series) -> tuple[float, float]:
    d = (a - b.reindex(a.index)).dropna()
    sk, ku = R.return_moments(d)
    sr = R.sharpe_per_period(d)
    return R.probabilistic_sharpe(sr, len(d), sk, ku), sr * math.sqrt(R.TRADING_DAYS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--resume-overlay", action="store_true",
                    help="(a) and Q5-Q1 rows already logged (first run crashed in the overlay): recompute only")
    a = ap.parse_args()
    panels, fund, uni, delist = load(a.dry)
    print(f"universe {uni}: {panels.index[0].date()} → {panels.index[-1].date()}, {len(panels.symbols)} instruments;"
          f" haircut on {int((delist['reason'] != '').sum())}")

    # ---------------------------------------------------------------- (a) IC
    sig = text_signal(panels.index, panels.symbols, fund["text_scores"], fund["cik_map"])
    mem = panels.universe
    me = V.month_end_dates(panels.index)
    cov = (sig.reindex(me).notna() & mem.reindex(me)).sum(axis=1) / mem.reindex(me).sum(axis=1)
    print(f"signal coverage of month-end members: mean {cov.mean():.3f} (min {cov.min():.3f})")
    if a.dry:
        print("dry run: wiring OK; no statistics computed, nothing logged")
        return
    ic1 = V.cross_sectional_ic(sig, panels.open, universe=mem, lags=(1,), horizon=1)
    ic3 = V.cross_sectional_ic(sig, panels.open, universe=mem, lags=(1,), horizon=3)
    print("\n== IC, next 1 month\n" + str(ic1) + "\n\n== IC, next 3 months (overlapping; t_nw binding)\n" + str(ic3))
    s3 = ic3.summary.loc[1]
    pass_a = bool(s3["mean_ic"] > 0 and s3["t_nw"] >= 2.0)

    # ---------------------------------------------------------------- descriptive Q5 − Q1
    q = quintile_spread(sig, panels.open, mem)
    sp = q["spread"]
    q_stats = {"mean_m": sp.mean(), "t": sp.mean() / sp.std(ddof=1) * math.sqrt(len(sp)), "months": len(sp),
               "ann": (1 + sp).prod() ** (12 / len(sp)) - 1, "sharpe_ann": sp.mean() / sp.std(ddof=1) * math.sqrt(12),
               "top_mean_m": q["top"].mean(), "bottom_mean_m": q["bottom"].mean()}
    print("\n== Q5 − Q1 (equal weight, monthly)\n" + json.dumps({k: round(float(v), 5) for k, v in q_stats.items()}))
    yr = sp.groupby(sp.index.year).agg(["mean", "count"])
    print(yr.to_string(float_format=lambda v: f"{v:+.4f}"))

    # ---------------------------------------------------------------- log IC + Q5−Q1 rows (trials, no Sharpe)
    p0, p1 = str(panels.index[0].date()), str(panels.index[-1].date())
    log_ic = (lambda row: None) if a.resume_overlay else R.log_trial
    log_ic({"strategy": "lazy_prices_ic", "params": SPEC, "kind": "dev", "period_start": p0, "period_end": p1,
                 "n_obs": int(s3["months"]), "universe": uni,
                 "notes": (f"R4-1(a) pre-registered IC test; IC1 mean {ic1.summary.loc[1, 'mean_ic']:+.4f} "
                           f"t {ic1.summary.loc[1, 't_stat']:+.2f}; IC3 mean {s3['mean_ic']:+.4f} "
                           f"t {s3['t_stat']:+.2f} "
                           f"t_nw {s3['t_nw']:+.2f} months {int(s3['months'])}; bar t_nw>=2 → "
                           f"{'PASS' if pass_a else 'FAIL'}; no Sharpe (not a return series)")})
    log_ic({"strategy": "lazy_prices_q5q1", "params": {**SPEC, "quintiles": 5, "weight": "equal"}, "kind": "dev",
                 "period_start": p0, "period_end": p1, "n_obs": int(q_stats["months"]), "universe": uni,
                 "notes": (f"R4-1 descriptive long-short Q5-Q1 monthly mean {q_stats['mean_m']:+.4%} "
                           f"t {q_stats['t']:+.2f} ann {q_stats['ann']:+.2%} SR_ann {q_stats['sharpe_ann']:+.2f}; "
                           "not a bar; monthly, Sharpe left blank so it stays out of the daily SR variance")})

    # ---------------------------------------------------------------- (b) overlay vs A1
    runs = {}
    for slip in (5.0, 10.0, 20.0):
        kind = "dev" if slip == 5.0 else "stress"
        for lab, strat in (("A1v2", QualityCore()), ("R4-1", QualityCoreLazyExcl())):
            note = ("R4-1(b) comparator: plain A1 on the v2 universe" if lab == "A1v2"
                    else "R4-1(b) pre-registered overlay: A1 minus bottom text quintile")
            r = R.run_dev(strat, panels, fundamentals=fund, slippage_bps=slip, max_weight=0.10, kind=kind,
                          universe=uni, notes=note)
            runs[(lab, slip)] = r
            print(f"{lab} @{slip:g}bps: Sharpe {r.metrics.sharpe:.4f} CAGR {r.metrics.cagr:.3%} "
                  f"DD {r.metrics.max_drawdown:.1%} turnover {r.result.annual_turnover:.2f} "
                  f"SPY Sharpe {r.bench_metrics.sharpe:.3f} ({r.equity.index[0].date()}→{r.equity.index[-1].date()})")
    res_b = {}
    for slip in (5.0, 10.0, 20.0):
        o, b = runs[("R4-1", slip)], runs[("A1v2", slip)]
        psr_d, sr_d = diff_psr(o.returns, b.returns)
        res_b[slip] = {"sharpe_overlay": o.metrics.sharpe, "sharpe_a1": b.metrics.sharpe,
                       "d_sharpe": o.metrics.sharpe - b.metrics.sharpe, "psr_diff": psr_d, "sr_diff_ann": sr_d,
                       "cagr_overlay": o.metrics.cagr, "cagr_a1": b.metrics.cagr, "dd_overlay": o.metrics.max_drawdown,
                       "dd_a1": b.metrics.max_drawdown, "turn_overlay": o.result.annual_turnover,
                       "turn_a1": b.result.annual_turnover, "spy_sharpe": o.bench_metrics.sharpe,
                       "corr": float(o.returns.corr(b.returns.reindex(o.returns.index)))}
    r10 = res_b[10.0]
    pass_b = bool(r10["d_sharpe"] >= 0.05 and r10["psr_diff"] >= 0.80)
    print("\n== Overlay vs A1\n" + pd.DataFrame(res_b).T.to_string(float_format=lambda v: f"{v:.4f}"))

    # ---------------------------------------------------------------- validation (reported)
    o5 = runs[("R4-1", 5.0)]
    bench = o5.bench_equity.pct_change().reindex(o5.returns.index)
    summ = V.summarize(o5.trial, returns=o5.returns, bench=bench, turnover=o5.result.annual_turnover, cost_bps=10.0)
    print(V.format_summary(o5.trial, returns=o5.returns, bench=bench, turnover=o5.result.annual_turnover,
                           cost_bps=10.0))
    o10 = runs[("R4-1", 10.0)]
    sk, ku = R.return_moments((o10.returns - o10.bench_equity.pct_change().reindex(o10.returns.index)).dropna())
    py = {lab: R.per_year_metrics(runs[(lab, 10.0)].equity, runs[(lab, 10.0)].bench_equity) for lab in ("A1v2", "R4-1")}
    print("\n== Per year @10bps (return): overlay / A1 / SPY")
    print(pd.DataFrame({"overlay": py["R4-1"]["return"], "A1": py["A1v2"]["return"],
                        "SPY": py["R4-1"]["bench_return"]}).to_string(float_format=lambda v: f"{v:+.3f}"))
    fam = [*V.FAMILIES["A"], "quality_core_lazy_excl"]
    spa = V.spa_registry(fam, mode="excess", n_boot=5000)
    print(f"\n== SPA vs SPY over {fam}\n{spa}")
    n, _ = R.trial_stats()
    verdict = {"pass_a_ic": pass_a, "pass_b_overlay": pass_b, "pass_both": pass_a and pass_b, "registry_n": n}
    print("\n== Verdict\n" + json.dumps(verdict))
    pd.to_pickle({"ic1": ic1, "ic3": ic3, "q": q, "q_stats": q_stats, "overlay": res_b, "summary": summ,
                  "per_year": py, "spa": spa, "verdict": verdict,
                  "returns": {f"{k[0]}@{k[1]:g}": v.returns for k, v in runs.items()}}, a.out)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
