"""Mechanical bear-market / correction dating and per-episode crash metrics (prereg
`research/prereg/round8_bear_markets_oos.md`). Pure functions on equity curves; no data access.

- `date_episodes(level, theta)`: alternating peak/trough rule. In a bull phase the running peak is tracked; a
  fall of ≥ θ from it starts a bear; in a bear the running trough is tracked; a rise of ≥ θ from it closes the
  bear (peak → trough) and starts a bull. A bear still open at the end is kept (flag `open`) unless its trough
  is the last observation.
- `corrections(level)`: θ = 10% declines with depth in [10%, 20%) that don't overlap a θ = 20% bear.
- `episode_metrics(...)`: drawdown captured vs the market, lag to de-risk, recovery participation, and the
  return relative to the market from the peak to 12 months after the trough.

These are ex-post *evaluation* tools (the dates use the whole path); never feed them to a strategy.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Episode:
    peak: pd.Timestamp
    trough: pd.Timestamp
    depth: float          # market drawdown peak → trough (negative)
    open: bool = False    # bear not yet closed by a θ rally at the end of the data

    @property
    def label(self) -> str:
        return f"{self.peak.date()}→{self.trough.date()}"


def date_episodes(level: pd.Series, theta: float) -> list[Episode]:
    x = level.dropna()
    if len(x) < 2:
        return []
    v, idx = x.to_numpy(dtype=float), x.index
    out: list[Episode] = []
    bull, pk, tr = True, 0, 0
    for i in range(1, len(v)):
        if bull:
            if v[i] > v[pk]:
                pk = i
            elif v[i] <= v[pk] * (1 - theta):
                bull, tr = False, i
        else:
            if v[i] < v[tr]:
                tr = i
            elif v[i] >= v[tr] * (1 + theta):
                out.append(Episode(idx[pk], idx[tr], float(v[tr] / v[pk] - 1)))
                bull, pk = True, i
    if not bull and tr < len(v) - 1:
        out.append(Episode(idx[pk], idx[tr], float(v[tr] / v[pk] - 1), open=True))
    return out


def corrections(level: pd.Series, lo: float = 0.10, hi: float = 0.20) -> list[Episode]:
    bears = date_episodes(level, hi)
    out = []
    for e in date_episodes(level, lo):
        if -e.depth >= hi:
            continue
        if any(e.peak <= b.trough and b.peak <= e.trough for b in bears):
            continue
        out.append(e)
    return out


def window_drawdown(eq: pd.Series, start, end) -> float:
    """Max drawdown of `eq` inside [start, end], from its own running max within the window."""
    w = eq.loc[start:end].dropna()
    if len(w) < 2:
        return float("nan")
    return float((w / w.cummax() - 1).min())


def span_return(eq: pd.Series, start, end) -> float:
    w = eq.loc[start:end].dropna()
    return float(w.iloc[-1] / w.iloc[0] - 1) if len(w) >= 2 else float("nan")


def equity_exposure(weights: pd.DataFrame, multiples: dict[str, float]) -> pd.Series:
    """Σ weight × multiple over the equity columns named in `multiples` (missing columns count 0)."""
    cols = [c for c in multiples if c in weights.columns]
    if not cols:
        return pd.Series(0.0, index=weights.index)
    return (weights[cols].fillna(0.0) * pd.Series({c: multiples[c] for c in cols})).sum(axis=1)


def offset_end(index: pd.DatetimeIndex, date, n: int, cap=None) -> pd.Timestamp:
    """The n-th observation after `date` in `index` (or the last one), capped at `cap`."""
    pos = int(index.searchsorted(pd.Timestamp(date)))
    end = index[min(pos + n, len(index) - 1)]
    return min(end, pd.Timestamp(cap)) if cap is not None else end


def episode_metrics(eq: pd.Series, mkt: pd.Series, ep: Episode, *, horizon: int,
                    exposure: pd.Series | None = None, cap=None) -> dict:
    """Metrics of one book (`eq`) over one market episode (`mkt` = the market's equity on the same index)."""
    m_dd = window_drawdown(mkt, ep.peak, ep.trough)
    b_dd = window_drawdown(eq, ep.peak, ep.trough)
    after = offset_end(mkt.index, ep.trough, horizon, cap)
    m_rec, b_rec = span_return(mkt, ep.trough, after), span_return(eq, ep.trough, after)
    out = {"peak": str(ep.peak.date()), "trough": str(ep.trough.date()), "open": ep.open,
           "mkt_dd": m_dd, "book_dd": b_dd, "dd_ratio": b_dd / m_dd if m_dd < 0 else float("nan"),
           "recovery_end": str(after.date()), "mkt_recovery": m_rec, "book_recovery": b_rec,
           "recovery_participation": b_rec / m_rec if m_rec and m_rec > 0 else float("nan"),
           "rel_return_peak_to_recovery": span_return(eq, ep.peak, after) - span_return(mkt, ep.peak, after),
           "lag": None, "mkt_dd_at_derisk_share": None, "exposure_at_peak": None, "min_exposure": None}
    if exposure is not None:
        e = exposure.loc[ep.peak:ep.trough].dropna()
        if len(e):
            e0 = float(e.iloc[0])
            out["exposure_at_peak"], out["min_exposure"] = e0, float(e.min())
            hit = e.index[(e <= 0.5 * e0).to_numpy()] if e0 > 0 else pd.DatetimeIndex([])
            if len(hit):
                d = hit[0]
                out["lag"] = int(mkt.loc[ep.peak:d].shape[0] - 1)
                dd_d = float(mkt.loc[d] / mkt.loc[ep.peak] - 1)
                out["mkt_dd_at_derisk_share"] = dd_d / m_dd if m_dd < 0 else np.nan
    return out
