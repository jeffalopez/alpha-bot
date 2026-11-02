"""Shared evaluation for cross-sectional exploration studies (13F best ideas, Wikipedia attention).

* :func:`monthly_ic` — monthly Spearman rank IC of a signal panel vs the next month's return
  (research/topics/practitioner-lessons.md → Books: evaluate stock signals by monthly cross-sectional IC).
* :func:`evaluate_portfolio` — DEV backtest of a precomputed weights panel through the vector
  engine, SPY benchmark on the same window, PSR of daily excess returns, per-year table, and
  (optionally) a registry row.
* :func:`log_ic_row` — one registry row for an IC study (``sharpe`` left blank so it counts
  toward N but not toward the Sharpe variance).
* :func:`tranche_weights`, :func:`quintile_spreads` — overlapping holding periods and
  descriptive quintile spreads.

All inputs must already be clipped to DEV (`research.clip_to_dev`); forward returns that would
need data past the panel's end are NaN, never fetched.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import (
    DEV,
    HoldoutViolation,
    _metrics_row,
    log_trial,
    per_year_metrics,
    probabilistic_sharpe,
    return_moments,
    sharpe_per_period,
)
from alpha_bot.backtest.vector import Panels, backtest_panels, benchmark_equity
from alpha_bot.reports.metrics import compute_metrics


def _check_dev(index: pd.DatetimeIndex) -> None:
    if len(index) and index.max() > DEV[1]:
        raise HoldoutViolation("panel extends past DEV end; clip with research.clip_to_dev first")


def spearman_rows(a: pd.DataFrame, b: pd.DataFrame, min_names: int = 50) -> pd.Series:
    """Row-wise Spearman correlation between two aligned panels (pairs with both values only)."""
    out = {}
    for d in a.index:
        x, y = a.loc[d], b.loc[d]
        ok = x.notna() & y.notna()
        if ok.sum() < min_names:
            continue
        rx, ry = x[ok].rank(), y[ok].rank()
        if rx.std() == 0 or ry.std() == 0:
            continue
        out[d] = float(np.corrcoef(rx, ry)[0, 1])
    return pd.Series(out, dtype=float)


def ic_summary(ic: pd.Series) -> dict:
    n = len(ic)
    sd = float(ic.std()) if n > 1 else float("nan")
    return {"n_months": n, "mean": float(ic.mean()) if n else float("nan"), "sd": sd,
            "t": float(ic.mean() / sd * math.sqrt(n)) if n > 1 and sd > 0 else float("nan"),
            "pct_pos": float((ic > 0).mean()) if n else float("nan")}


def monthly_ic(signal: pd.DataFrame, close: pd.DataFrame, members: pd.DataFrame, min_names: int = 50) -> dict:
    """Spearman IC of ``signal`` at each month-end close vs the close-to-close return to the
    next month-end, over that month-end's ``members`` (bool panel) with a valid signal."""
    _check_dev(close.index)
    from alpha_bot.backtest.vector import rebalance_dates
    me = rebalance_dates(close.index, "monthly")
    c = close.loc[me]
    fwd = c.shift(-1) / c - 1                     # NaN for the last month (needs data past DEV)
    m = members.reindex(index=me, columns=signal.columns).fillna(False).astype(bool)
    s = signal.reindex(index=me).where(m)
    ic = spearman_rows(s, fwd.reindex(columns=s.columns), min_names)
    per_year = ic.groupby(ic.index.year).mean().round(4).to_dict()
    return {"series": ic, "summary": ic_summary(ic), "per_year": per_year}


def tranche_weights(w: pd.DataFrame, k: int) -> pd.DataFrame:
    """Overlapping holding: average of the last ``k`` rebalance rows (each tranche held k periods)."""
    return w.rolling(k, min_periods=1).sum() / k


def quintile_spreads(sig_rows: pd.DataFrame, close: pd.DataFrame, dates: pd.DatetimeIndex,
                     horizons: dict[str, int]) -> dict:
    """Mean equal-weight top-minus-bottom quintile return for forward horizons measured in
    rebalance periods (close at date i → close at date i+h). Overlapping horizons get a
    t-stat using non-overlapping samples (every h-th row)."""
    c = close.reindex(dates)
    q = sig_rows.rank(axis=1, pct=True)
    out = {}
    for name, h in horizons.items():
        fwd = c.shift(-h) / c - 1
        top = fwd.where(q > 0.8).mean(axis=1)
        bot = fwd.where(q <= 0.2).mean(axis=1)
        sp = (top - bot).dropna()
        sp_nov = sp.iloc[::h]
        t = float(sp_nov.mean() / sp_nov.std() * math.sqrt(len(sp_nov))) if len(sp_nov) > 2 else float("nan")
        out[name] = {"mean_bps": float(sp.mean() * 1e4), "t": t, "n": int(len(sp)),
                     "top_mean_bps": float(top.dropna().mean() * 1e4), "bot_mean_bps": float(bot.dropna().mean() * 1e4)}
    return out


def evaluate_portfolio(name: str, params: dict, weights: pd.DataFrame, panels: Panels, *,
                       rebalance: str | pd.DatetimeIndex, slippage_bps: float = 5.0, band: float = 0.002,
                       start: pd.Timestamp | None = None, kind: str = "exploration", log: bool = False,
                       universe: str = "", notes: str = "", extra_bench: dict[str, pd.Series] | None = None,
                       registry=None) -> dict:
    """Backtest a weights panel on DEV, compare with SPY, and optionally log a registry row."""
    _check_dev(panels.index)
    if slippage_bps < 5.0:
        raise ValueError("slippage_bps must be ≥ 5 (CLAUDE.md §6)")
    w = weights.reindex(columns=panels.symbols).fillna(0.0)
    if start is None:
        held = w.abs().sum(axis=1) > 0
        start = max(DEV[0], held[held].index[0]) if held.any() else DEV[0]
    res = backtest_panels(w, panels, start=start, slippage_bps=slippage_bps, band=band, rebalance=rebalance)
    beq = benchmark_equity(panels, start=start, slippage_bps=slippage_bps)
    m, bm = compute_metrics(res.equity, beq), compute_metrics(beq)
    r = res.returns
    ex = (r - beq.pct_change().reindex(r.index)).dropna()
    sk, ku = return_moments(ex)
    psr_ex = probabilistic_sharpe(sharpe_per_period(ex), len(ex), sk, ku)
    rs, rk = return_moments(r)
    py = per_year_metrics(res.equity, beq)
    out = {"start": str(res.equity.index[0].date()), "end": str(res.equity.index[-1].date()),
           "sharpe": m.sharpe, "cagr": m.cagr, "vol": m.volatility, "max_dd": m.max_drawdown,
           "alpha": m.alpha, "beta": m.beta, "bench_sharpe": bm.sharpe, "bench_cagr": bm.cagr,
           "bench_max_dd": bm.max_drawdown, "turnover": res.annual_turnover, "costs": res.total_costs,
           "psr": probabilistic_sharpe(sharpe_per_period(r), len(r), rs, rk), "psr_excess": psr_ex,
           "excess_sharpe": float(ex.mean() / ex.std() * math.sqrt(252)) if ex.std() > 0 else 0.0,
           "years_excess_pos": int((py["excess"] > 0).sum()), "n_years": len(py),
           "per_year": py[["return", "bench_return", "excess"]].round(4).to_dict(orient="index"),
           "avg_names": float((res.weights > 1e-6).sum(axis=1).iloc[1:].mean()),
           "avg_gross": float(res.weights.sum(axis=1).iloc[1:].mean()),
           "avg_target_names": float((w.reindex(res.equity.index).ffill() > 0).sum(axis=1).mean())}
    for k, s in (extra_bench or {}).items():
        s = s.loc[res.equity.index[0]:res.equity.index[-1]].dropna()
        if len(s) > 20:
            bmk = compute_metrics(s / s.iloc[0] * 100_000.0)
            out[f"{k}_sharpe"], out[f"{k}_cagr"], out[f"{k}_max_dd"] = bmk.sharpe, bmk.cagr, bmk.max_drawdown
            out[f"{k}_start"] = str(s.index[0].date())
    if log:
        row = _metrics_row(name, params, kind, res.equity, beq, m, bm, res, slippage_bps, universe,
                           f"{notes}; PSR_excess={psr_ex:.3f}")
        log_trial(row, registry)
    out["equity"] = res.equity
    out["bench_equity"] = beq
    return out


def log_ic_row(name: str, params: dict, ic: dict, *, log: bool, universe: str = "", extra: str = "",
               registry=None) -> dict:
    """Registry row for an IC study. ``sharpe`` blank → counts in N, not in the Sharpe variance."""
    s = ic["summary"]
    ser = ic["series"]
    row = {"strategy": name, "params": {**params, "metric": "monthly Spearman IC"}, "kind": "exploration",
           "period_start": str(ser.index[0].date()) if len(ser) else "",
           "period_end": str(ser.index[-1].date()) if len(ser) else "", "n_obs": s["n_months"],
           "universe": universe,
           "notes": (f"IC mean={s['mean']:.4f} t={s['t']:.2f} pos={s['pct_pos']:.2f} "
                     f"per_year={ic['per_year']}" + (f"; {extra}" if extra else ""))}
    if log:
        return log_trial(row, registry)
    return row
