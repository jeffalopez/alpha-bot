"""FR-X4: run the pre-registered geographic lead-lag exploration ONCE on DEV
(research/prereg/explore_geo_leadlag.md).

  PYTHONPATH=src .venv/bin/python -m alpha_bot.data.geo          # build the HQ table first (network)
  PYTHONPATH=src .venv/bin/python scripts/explore_geo_leadlag.py [--out PATH] [--dry]

(a) Monthly Spearman IC of the same-metro, other-industry peer return vs next-month own return over the
    v2 top-500 (bar: mean > 0 and Newey-West t (3 lags) ≥ 2.0).
(b) Top-quintile long portfolio (buffer 20%/40%, EW, monthly) at 5 and 10 bps vs SPY and vs the
    equal-weight universe. Descriptive: Q5 − Q1, coverage, top metros, IC by year.
Logs 6 registry rows (prereg §10). `--dry` logs nothing (wiring check on 2016; coverage only, no
return statistics). Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import filing_text as ft
from alpha_bot.data import geo
from alpha_bot.data.universe import load_universe
from alpha_bot.strategies.explore_geo import EqualWeightUniverse, GeoLeadLag
from alpha_bot.strategies.round4_text import quintile_spread

OUT = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/geo_leadlag_results.pkl"))
NW_LAGS = 3
SPEC = {"hq": "10-K header business address, PIT acceptance+1d, 456d stale", "geo": "ZIP->CBSA (Census 2020/OMB 2020)",
        "peers": "same CBSA, different SIC-2, firms of v2 top500", "min_peers": 5, "window": "1m",
        "universe": "v2 top500", "entry": "next open"}


def load(dry: bool):
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels, end=pd.Timestamp("2016-12-31") if dry else None)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    hq = geo.load_hq()
    if (hq["acceptance"] >= ft.HOLDOUT_START).any() or (hq["filing_date"] >= ft.HOLDOUT_START).any():
        raise ft.HoldoutViolation("HQ table contains 2023+ filings")
    cik_map = {k: [int(x) for x in v] for k, v in geo.load_geo_cik_map().items()}
    return panels, {"hq": hq, "cik_map": cik_map}, uni, delist


def coverage(comp: dict) -> tuple[pd.DataFrame, pd.Series]:
    mem = comp["member"]
    rows = pd.DataFrame({"members": mem.sum(axis=1),
                         "with_cbsa": (comp["cbsa"].notna() & comp["sic2"].notna() & mem).sum(axis=1),
                         "with_signal": (comp["signal"].notna() & mem).sum(axis=1)})
    rows = rows[rows["members"] > 0]
    by_year = rows.groupby(rows.index.year).sum()
    by_year["pct_cbsa"] = by_year["with_cbsa"] / by_year["members"]
    by_year["pct_signal"] = by_year["with_signal"] / by_year["members"]
    tot = rows.sum()
    return by_year, pd.Series({"pct_cbsa": tot["with_cbsa"] / tot["members"],
                               "pct_signal": tot["with_signal"] / tot["members"]})


def top_metros(comp: dict, titles: dict, n: int = 15) -> pd.DataFrame:
    has = comp["signal"].notna() & comp["member"]
    c = comp["cbsa"].where(has).stack()
    npe = comp["n_peers"].where(has).stack()
    df = pd.DataFrame({"cbsa": c, "n_peers": npe.reindex(c.index)})
    g = df.groupby("cbsa").agg(stock_months=("cbsa", "size"), mean_peers=("n_peers", "mean"))
    g["avg_stocks_per_month"] = g["stock_months"] / has.any(axis=1).sum()
    g["metro"] = g.index.map(titles)
    return g.sort_values("stock_months", ascending=False).head(n)


def diff_psr(a: pd.Series, b: pd.Series) -> tuple[float, float]:
    d = (a - b.reindex(a.index)).dropna()
    sk, ku = R.return_moments(d)
    sr = R.sharpe_per_period(d)
    return R.probabilistic_sharpe(sr, len(d), sk, ku), sr * math.sqrt(R.TRADING_DAYS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    panels, fund, uni, delist = load(a.dry)
    print(f"universe {uni}: {panels.index[0].date()} → {panels.index[-1].date()}, {len(panels.symbols)} instruments;"
          f" haircut on {int((delist['reason'] != '').sum())}")
    hq = fund["hq"]
    print(f"HQ table: {len(hq)} 10-Ks, {hq['cik'].nunique()} CIKs; CBSA methods "
          f"{hq['cbsa_method'].value_counts(dropna=False).to_dict()}; sic2 missing {int(hq['sic2'].isna().sum())}")

    strat = GeoLeadLag()
    comp = strat.components(panels, fund)
    cw = geo.load_crosswalk()
    cov_y, cov = coverage(comp)
    mem_any = [s for s in panels.symbols if comp["member"][s].any()]
    no_cik = [s for s in mem_any if not fund["cik_map"].get(s)]
    print(f"\n== Coverage (share of month-end members): CBSA+SIC {cov['pct_cbsa']:.1%}, signal (≥5 peers) "
          f"{cov['pct_signal']:.1%}; members without a CIK chain: {len(no_cik)} of {len(mem_any)}")
    print(cov_y.to_string(float_format=lambda v: f"{v:.3f}"))
    metros = top_metros(comp, cw.title)
    print("\n== Top metros (member-months with a signal)\n" + metros.to_string(float_format=lambda v: f"{v:.1f}"))
    if a.dry:
        print("dry run: wiring OK; no return statistics computed, nothing logged")
        return

    # ---------------------------------------------------------------- (a) IC
    sig = comp["signal"]
    ic = V.cross_sectional_ic(sig, panels.open, universe=panels.universe, lags=(1,), horizon=1)
    s1 = ic.summary.loc[1]
    x = ic.ic[1].dropna()
    t_nw = V.newey_west_t(x, NW_LAGS)
    pass_a = bool(s1["mean_ic"] > 0 and t_nw >= 2.0)
    by_year = ic.by_year.copy()
    by_year["t_nw3"] = [V.newey_west_t(x[x.index.year == y], NW_LAGS) for y in by_year.index]
    print(f"\n== IC, next month (lag 1)\n{ic.summary.to_string(float_format=lambda v: f'{v:+.4f}')}\n"
          f"Newey-West t ({NW_LAGS} lags): {t_nw:+.3f}  → bar mean>0 & t_nw≥2: {'PASS' if pass_a else 'FAIL'}\n"
          f"names per month: mean {ic.n_names[ic.n_names > 0].mean():.0f}, min {ic.n_names[ic.n_names > 0].min():.0f}")
    print("IC by year\n" + by_year.to_string(float_format=lambda v: f"{v:+.4f}"))

    # ---------------------------------------------------------------- descriptive Q5 − Q1
    q = quintile_spread(sig, panels.open, panels.universe)
    allcov = quintile_spread(sig, panels.open, panels.universe, n_q=1)["top"]
    sp = q["spread"]
    q_stats = {"mean_m": sp.mean(), "t": sp.mean() / sp.std(ddof=1) * math.sqrt(len(sp)),
               "t_nw3": V.newey_west_t(sp, NW_LAGS), "months": len(sp),
               "ann": (1 + sp).prod() ** (12 / len(sp)) - 1, "sharpe_ann": sp.mean() / sp.std(ddof=1) * math.sqrt(12),
               "top_mean_m": q["top"].mean(), "bottom_mean_m": q["bottom"].mean(),
               "covered_ew_mean_m": allcov.reindex(sp.index).mean()}
    print("\n== Q5 − Q1 (equal weight, monthly)\n" + json.dumps({k: round(float(v), 5) for k, v in q_stats.items()}))
    print(sp.groupby(sp.index.year).agg(["mean", "count"]).to_string(float_format=lambda v: f"{v:+.4f}"))

    p0, p1 = str(panels.index[0].date()), str(panels.index[-1].date())
    R.log_trial({"strategy": "geo_leadlag_ic", "params": SPEC, "kind": "exploration", "period_start": p0,
                 "period_end": p1, "n_obs": int(s1["months"]), "universe": uni,
                 "notes": (f"FR-X4(a) pre-registered IC test; IC1 mean {s1['mean_ic']:+.4f} t {s1['t_stat']:+.2f} "
                           f"t_nw3 {t_nw:+.2f} hit {s1['hit_rate']:.2f} months {int(s1['months'])}; coverage "
                           f"{cov['pct_signal']:.1%}; bar t_nw>=2 → {'PASS' if pass_a else 'FAIL'}; "
                           "no Sharpe (not a return series)")})
    R.log_trial({"strategy": "geo_leadlag_q5q1", "params": {**SPEC, "quintiles": 5, "weight": "equal"},
                 "kind": "exploration", "period_start": p0, "period_end": p1, "n_obs": int(q_stats["months"]),
                 "universe": uni,
                 "notes": (f"FR-X4 descriptive long-short Q5-Q1 monthly mean {q_stats['mean_m']:+.4%} "
                           f"t {q_stats['t']:+.2f} ann {q_stats['ann']:+.2%} SR_ann {q_stats['sharpe_ann']:+.2f}; "
                           "not a bar; monthly, Sharpe left blank so it stays out of the daily SR variance")})

    # ---------------------------------------------------------------- (b) portfolio vs SPY and EW universe
    runs = {}
    for slip in (5.0, 10.0):
        kind = "exploration" if slip == 5.0 else "stress"
        g = R.run_dev(GeoLeadLag(), panels, fundamentals=fund, slippage_bps=slip, max_weight=0.10, kind=kind,
                      universe=uni, notes="FR-X4(b) pre-registered top-quintile geo lead-lag (buffer 20/40, EW)")
        start = g.equity.index[0]
        e = R.run_dev(EqualWeightUniverse(), panels, slippage_bps=slip, max_weight=0.10, kind=kind, universe=uni,
                      start=start, notes="FR-X4(b) comparator: equal-weight v2 universe, same dates and costs")
        runs[("geo", slip)], runs[("ew", slip)] = g, e
        for lab, r in (("geo", g), ("ew", e)):
            print(f"{lab} @{slip:g}bps: Sharpe {r.metrics.sharpe:.4f} CAGR {r.metrics.cagr:.3%} "
                  f"DD {r.metrics.max_drawdown:.1%} turnover {r.result.annual_turnover:.2f} "
                  f"SPY Sharpe {r.bench_metrics.sharpe:.3f} CAGR {r.bench_metrics.cagr:.3%} "
                  f"({r.equity.index[0].date()}→{r.equity.index[-1].date()})")
    res_b = {}
    for slip in (5.0, 10.0):
        g, e = runs[("geo", slip)], runs[("ew", slip)]
        bench = g.bench_equity.pct_change().reindex(g.returns.index)
        psr_x, sr_x = diff_psr(g.returns, bench)
        psr_e, sr_e = diff_psr(g.returns, e.returns)
        res_b[slip] = {"sharpe_geo": g.metrics.sharpe, "sharpe_ew": e.metrics.sharpe,
                       "sharpe_spy": g.bench_metrics.sharpe,
                       "cagr_geo": g.metrics.cagr, "cagr_ew": e.metrics.cagr, "cagr_spy": g.bench_metrics.cagr,
                       "dd_geo": g.metrics.max_drawdown, "dd_ew": e.metrics.max_drawdown,
                       "dd_spy": g.bench_metrics.max_drawdown, "turn_geo": g.result.annual_turnover,
                       "turn_ew": e.result.annual_turnover, "psr_excess_spy": psr_x, "sr_excess_spy_ann": sr_x,
                       "psr_vs_ew": psr_e, "sr_vs_ew_ann": sr_e,
                       "corr_ew": float(g.returns.corr(e.returns.reindex(g.returns.index))),
                       "beta": g.metrics.beta, "alpha": g.metrics.alpha}
    print("\n== Top quintile vs SPY and EW universe\n"
          + pd.DataFrame(res_b).T.to_string(float_format=lambda v: f"{v:.4f}"))

    g5 = runs[("geo", 5.0)]
    bench5 = g5.bench_equity.pct_change().reindex(g5.returns.index)
    summ = V.summarize(g5.trial, returns=g5.returns, bench=bench5, turnover=g5.result.annual_turnover, cost_bps=10.0)
    print(V.format_summary(g5.trial, returns=g5.returns, bench=bench5, turnover=g5.result.annual_turnover,
                           cost_bps=10.0))
    py = {lab: R.per_year_metrics(runs[(lab, 10.0)].equity, runs[(lab, 10.0)].bench_equity) for lab in ("geo", "ew")}
    per_year = pd.DataFrame({"geo": py["geo"]["return"], "ew_universe": py["ew"]["return"],
                             "SPY": py["geo"]["bench_return"]})
    per_year["geo_minus_spy"] = per_year["geo"] - per_year["SPY"]
    per_year["geo_minus_ew"] = per_year["geo"] - per_year["ew_universe"]
    print("\n== Per year @10bps (return)\n" + per_year.to_string(float_format=lambda v: f"{v:+.3f}"))
    spa = V.spa_registry(["geo_leadlag"], kinds=("exploration",), mode="excess", n_boot=5000)
    print(f"\n== SPA vs SPY over geo_leadlag rows\n{spa}")

    n, _ = R.trial_stats()
    sl = summ.get("speed_limit_excess")
    promising = bool(pass_a and summ.get("psr_excess", 0) >= 0.80
                     and res_b[10.0]["sharpe_geo"] > res_b[10.0]["sharpe_ew"] and sl is not None and sl.passes)
    verdict = {"pass_a_ic": pass_a, "promising": promising, "psr_excess_5": summ.get("psr_excess"),
               "speed_limit_excess_pass": None if sl is None else sl.passes, "registry_n": n}
    print("\n== Verdict\n" + json.dumps(verdict, default=str))
    pd.to_pickle({"ic": ic, "t_nw3": t_nw, "ic_by_year": by_year, "coverage_by_year": cov_y, "coverage": cov,
                  "top_metros": metros, "q": q, "q_stats": q_stats, "portfolio": res_b, "summary": summ,
                  "per_year": per_year, "spa": spa, "verdict": verdict,
                  "returns": {f"{k[0]}@{k[1]:g}": v.returns for k, v in runs.items()},
                  "n_peers_mean": float(np.nanmean(comp["n_peers"].where(sig.notna()).to_numpy()))}, a.out)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
