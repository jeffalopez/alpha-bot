"""Research periods beyond DEV/HOLDOUT (those two live in `backtest/research.py`).

PRE_DEV = (start of long history, 2015-12-31): an **additional out-of-sample robustness
window that predates DEV**, for ETF-level strategies, using `data/longhist.py` (Yahoo +
FRED; SPY starts 1993-01-29, proxies reach 1980). It covers 2000–02 and 2008.

How to use it (CLAUDE.md §6 still applies):
- Design, tune and select on DEV only. PRE_DEV is not a tuning set.
- Run each *finished* DEV candidate on PRE_DEV **once**, with its DEV-frozen parameters,
  and log it with `kind="robustness_predev"` (`run_predev` does both). It counts as a
  trial in the registry like any other run.
- Read it as a sanity check: does the edge survive regimes DEV never saw? A failure there
  is evidence against the candidate. Do not go back and re-tune to fix it; that would turn
  PRE_DEV into in-sample data.
- It never touches the holdout: `long_panels` refuses end ≥ 2023-01-01 by default.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.research import (
    _metrics_row,
    log_trial,
    probabilistic_sharpe,
    resolve_rf,
    return_moments,
    sharpe_per_period,
)
from alpha_bot.backtest.vector import (
    Panels,
    VectorResult,
    backtest_panels,
    benchmark_equity,
    rebalance_dates,
    with_initial_decision,
)
from alpha_bot.reports.metrics import Metrics, compute_metrics

LONG_HISTORY_START = pd.Timestamp("1993-01-29")   # SPY's first bar; the earliest ETF-only date
PRE_DEV = (LONG_HISTORY_START, pd.Timestamp("2015-12-31"))
PREDEV_KIND = "robustness_predev"
MIN_SLIPPAGE_BPS = 5.0


@dataclass
class PreDevRun:
    strategy: str
    params: dict
    result: VectorResult
    equity: pd.Series
    bench_equity: pd.Series
    metrics: Metrics
    bench_metrics: Metrics
    psr: float
    trial: dict | None


def clip_to_predev(panels: Panels) -> Panels:
    """Rows on [PRE_DEV start, PRE_DEV end] only; everything from 2016 on is removed."""
    return panels.clip(start=PRE_DEV[0], end=PRE_DEV[1])


def run_predev(strategy, panels: Panels, *, start: str | pd.Timestamp | None = "auto",
               slippage_bps: float = 5.0, band: float = 0.002, initial_cash: float = 100_000.0,
               max_weight: float | None = None, log: bool = True, registry: Path | None = None,
               notes: str = "", universe: str = "", save_returns: bool = True, rf="auto") -> PreDevRun:
    """Backtest a `SignalStrategy` once on PRE_DEV (hard-clipped) vs SPY buy-and-hold over the
    same window, and log it as `kind="robustness_predev"`. Mirrors `research.run_dev`.

    start="auto" starts at the first rebalance decision with non-zero weights (skips warm-up).
    rf: T-bill returns for the excess-of-T-bill Sharpe (`research.resolve_rf`; "auto" by default).
    """
    if slippage_bps < MIN_SLIPPAGE_BPS:
        raise ValueError(f"slippage_bps must be ≥ {MIN_SLIPPAGE_BPS} (CLAUDE.md §6)")
    data = clip_to_predev(panels)
    w = strategy.weights(data, None)
    if start == "auto":
        decisions = rebalance_dates(w.index, strategy.rebalance)
        held = w.loc[decisions].fillna(0).abs().sum(axis=1) > 0
        active = decisions[held.to_numpy()]
        start = active[0] if len(active) else data.index[0]
    start = max(data.index[0], pd.Timestamp(start)) if start is not None else data.index[0]
    res = backtest_panels(w, data, start=start, slippage_bps=slippage_bps, band=band, initial_cash=initial_cash,
                          rebalance=with_initial_decision(data.index, strategy.rebalance, start),
                          max_weight=max_weight)
    beq = benchmark_equity(data, start=start, initial_cash=initial_cash, slippage_bps=slippage_bps)
    rfs = resolve_rf(rf, data, res.equity.index)
    m, bm = compute_metrics(res.equity, beq, rf=rfs), compute_metrics(beq, rf=rfs)
    sk, ku = return_moments(res.returns)
    psr = probabilistic_sharpe(sharpe_per_period(res.returns), len(res.returns), sk, ku)
    row = None
    if log:
        rets = pd.DataFrame({"ret": res.returns, "bench": beq.pct_change()}).dropna() if save_returns else None
        row = log_trial(_metrics_row(strategy.name, strategy.params, PREDEV_KIND, res.equity, beq, m, bm, res,
                                     slippage_bps, universe, notes), registry, returns=rets)
    return PreDevRun(strategy.name, dict(strategy.params), res, res.equity, beq, m, bm, psr, row)
