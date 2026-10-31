"""Performance metrics. Every strategy report is shown next to the benchmark (SPY buy-and-hold)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

TRADING_DAYS = 252


@dataclass(frozen=True)
class Metrics:
    total_return: float
    cagr: float
    volatility: float      # annualized
    sharpe: float          # annualized, risk-free = 0
    max_drawdown: float    # negative fraction, e.g. -0.34
    alpha: float | None = None   # annualized, vs benchmark
    beta: float | None = None


def max_drawdown(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1).min())


def compute_metrics(equity: pd.Series, benchmark: pd.Series | None = None,
                    periods_per_year: int = TRADING_DAYS) -> Metrics:
    rets = equity.pct_change().dropna()
    years = len(rets) / periods_per_year
    total = float(equity.iloc[-1] / equity.iloc[0] - 1)
    cagr = float((1 + total) ** (1 / years) - 1) if years > 0 else 0.0
    vol = float(rets.std() * np.sqrt(periods_per_year))
    sharpe = float(rets.mean() / rets.std() * np.sqrt(periods_per_year)) if rets.std() > 0 else 0.0

    alpha = beta = None
    if benchmark is not None:
        b = benchmark.pct_change().dropna()
        joined = pd.concat([rets, b], axis=1, join="inner").dropna()
        if len(joined) > 2 and joined.iloc[:, 1].var() > 0:
            beta = float(joined.cov().iloc[0, 1] / joined.iloc[:, 1].var())
            alpha = float((joined.iloc[:, 0].mean() - beta * joined.iloc[:, 1].mean()) * periods_per_year)
    return Metrics(total, cagr, vol, sharpe, max_drawdown(equity), alpha, beta)


def format_report(name: str, m: Metrics, bench_name: str, b: Metrics) -> str:
    def pct(x): return "n/a" if x is None else f"{x:+.1%}"
    def num(x): return "n/a" if x is None else f"{x:.2f}"
    rows = [
        ("Total return", pct(m.total_return), pct(b.total_return)),
        ("CAGR", pct(m.cagr), pct(b.cagr)),
        ("Volatility", f"{m.volatility:.1%}", f"{b.volatility:.1%}"),
        ("Sharpe", num(m.sharpe), num(b.sharpe)),
        ("Max drawdown", pct(m.max_drawdown), pct(b.max_drawdown)),
        ("Alpha (ann.)", pct(m.alpha), "—"),
        ("Beta", num(m.beta), "1.00"),
    ]
    w = max(len(name), 10)
    lines = [f"{'Metric':<14} {name:>{w}} {bench_name:>{w}}"]
    lines += [f"{r[0]:<14} {r[1]:>{w}} {r[2]:>{w}}" for r in rows]
    beat = m.sharpe > b.sharpe
    lines.append(f"\nRisk-adjusted (Sharpe) vs {bench_name}: {'BEAT ✅' if beat else 'did not beat ❌'}")
    return "\n".join(lines)
