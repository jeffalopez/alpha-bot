"""Performance metrics. Every strategy report is shown next to the benchmark (SPY buy-and-hold).

`sharpe` keeps the house convention (risk-free = 0). Pass `rf` (daily T-bill returns, e.g. from
`data.riskfree.tbill_returns`) to also get `sharpe_excess`, Sharpe on returns in excess of T-bills:
mean(r − rf) / std(r − rf) · √252. In plain English: return per unit of risk, after counting the
interest cash earns. The rf = 0 figure flatters books that hold a lot of T-bills (research/topics/results-round5.md →
Round 5).
"""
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
    sharpe_excess: float | None = None   # annualized Sharpe of (r − rf), rf = daily T-bill return
    alpha_excess: float | None = None    # annualized Jensen alpha on excess returns, vs benchmark


def max_drawdown(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1).min())


def align_rf(rf: pd.Series | float, index: pd.Index) -> pd.Series:
    """Per-period risk-free returns on `index`. A scalar is a constant per-period rate. A series is
    reindexed; a few missing dates (holidays in one calendar but not the other) are filled from the
    neighbouring rate. Raises if more than 5% of the dates are missing (wrong series or window)."""
    if np.isscalar(rf):
        return pd.Series(float(rf), index=index)
    s = pd.Series(rf, dtype=float).reindex(index)
    miss = int(s.isna().sum())
    if miss > max(1, 0.05 * len(index)):
        raise ValueError(f"risk-free series misses {miss} of {len(index)} return dates")
    return s.ffill().bfill().fillna(0.0)


def sharpe_ratio(rets: pd.Series, rf: pd.Series | float | None = None,
                 periods_per_year: int = TRADING_DAYS) -> float:
    """Annualized Sharpe of per-period returns, net of `rf` (None = rf 0)."""
    r = pd.Series(rets).dropna()
    if rf is not None:
        r = r - align_rf(rf, r.index)
    sd = r.std()
    return float(r.mean() / sd * np.sqrt(periods_per_year)) if sd > 0 else 0.0


def compute_metrics(equity: pd.Series, benchmark: pd.Series | None = None,
                    periods_per_year: int = TRADING_DAYS, rf: pd.Series | float | None = None) -> Metrics:
    """`rf`: per-period risk-free returns (series by date, or a constant). None → `sharpe_excess`
    and `alpha_excess` stay None; every other field is unchanged by `rf`."""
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

    sharpe_x = alpha_x = None
    if rf is not None and len(rets) > 1:
        rfa = align_rf(rf, rets.index)
        sharpe_x = sharpe_ratio(rets, rfa, periods_per_year)
        if benchmark is not None:
            b = benchmark.pct_change().dropna()
            j = pd.concat([rets - rfa, b - rfa.reindex(b.index)], axis=1, join="inner").dropna()
            if len(j) > 2 and j.iloc[:, 1].var() > 0:
                bx = float(j.cov().iloc[0, 1] / j.iloc[:, 1].var())
                alpha_x = float((j.iloc[:, 0].mean() - bx * j.iloc[:, 1].mean()) * periods_per_year)
    return Metrics(total, cagr, vol, sharpe, max_drawdown(equity), alpha, beta, sharpe_x, alpha_x)


def format_report(name: str, m: Metrics, bench_name: str, b: Metrics) -> str:
    def pct(x): return "n/a" if x is None else f"{x:+.1%}"
    def num(x): return "n/a" if x is None else f"{x:.2f}"
    rows = [
        ("Total return", pct(m.total_return), pct(b.total_return)),
        ("CAGR", pct(m.cagr), pct(b.cagr)),
        ("Volatility", f"{m.volatility:.1%}", f"{b.volatility:.1%}"),
        ("Sharpe", num(m.sharpe), num(b.sharpe)),
        ("Sharpe xT-bill", num(m.sharpe_excess), num(b.sharpe_excess)),
        ("Max drawdown", pct(m.max_drawdown), pct(b.max_drawdown)),
        ("Alpha (ann.)", pct(m.alpha), "—"),
        ("Alpha xT-bill", pct(m.alpha_excess), "—"),
        ("Beta", num(m.beta), "1.00"),
    ]
    w = max(len(name), 10)
    lines = [f"{'Metric':<14} {name:>{w}} {bench_name:>{w}}"]
    lines += [f"{r[0]:<14} {r[1]:>{w}} {r[2]:>{w}}" for r in rows]
    beat = m.sharpe > b.sharpe
    lines.append(f"\nRisk-adjusted (Sharpe, rf = 0) vs {bench_name}: {'BEAT ✅' if beat else 'did not beat ❌'}")
    if m.sharpe_excess is not None and b.sharpe_excess is not None:
        beat_x = m.sharpe_excess > b.sharpe_excess
        lines.append(f"Risk-adjusted after T-bills (Sharpe xT-bill: return per unit of risk, after counting the "
                     f"interest cash earns) vs {bench_name}: {'BEAT ✅' if beat_x else 'did not beat ❌'}")
    else:
        lines.append("Sharpe xT-bill: n/a (no T-bill series for this window)")
    return "\n".join(lines)


MIN_RISK_DAYS = 20   # fewer daily returns than this and a Sharpe ratio means nothing


def risk_adjusted_summary(equity: pd.Series, bench: pd.Series | None = None, rf: pd.Series | None = None,
                          *, rf_source: str = "none", min_days: int = MIN_RISK_DAYS,
                          periods_per_year: int = TRADING_DAYS) -> dict:
    """Since-start Sharpe (rf = 0) and Sharpe after T-bills for a paper / live equity curve and its
    benchmark, for reports. With fewer than `min_days` daily returns only `days` and a note are
    returned (the numbers would be noise)."""
    eq = pd.Series(equity, dtype=float).dropna().sort_index()
    eq = eq[~eq.index.duplicated(keep="last")]
    rets = eq.pct_change().dropna()
    out: dict = {"days": int(len(rets)), "rf_source": rf_source if rf is not None else "none"}
    if len(rets) < min_days:
        out["note"] = f"needs {min_days} trading days"
        return out
    out["sharpe"] = sharpe_ratio(rets, None, periods_per_year)
    out["sharpe_excess"] = sharpe_ratio(rets, rf, periods_per_year) if rf is not None else None
    if bench is not None:
        b = pd.Series(bench, dtype=float).dropna().sort_index()
        b = b[(b.index >= eq.index[0]) & (b.index <= eq.index[-1])].pct_change().dropna()
        if len(b) >= min_days:
            out["bench_sharpe"] = sharpe_ratio(b, None, periods_per_year)
            out["bench_sharpe_excess"] = sharpe_ratio(b, rf, periods_per_year) if rf is not None else None
    return out
