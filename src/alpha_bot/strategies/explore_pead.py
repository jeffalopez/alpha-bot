"""E-PEAD8K (exploration): post-earnings-announcement drift keyed to the 8-K Item 2.02 (DEV only).

Pre-registered in `research/prereg/explore_pead_8k.md`; events from `data/events.py` (`earnings_8k`,
`announcement_sessions`, `sue_at_announcement`); runner `scripts/explore_pead_8k.py`.

Timing (positions on the session index, p0 = position of the announcement session d0):

- **EAR** = Π(1 + r_stock) − Π(1 + r_SPY) over sessions d0−1, d0, d0+1 (close(p0−2) → close(p0+1)),
  so it is known at the close of d0+1 (`ear_table`).
- **Decision** at the close of d0+1 (position p0+1), fill at the open of d0+2. A selected name is held
  for `hold` (60) sessions: weight rows p0+1 … p0+hold are on, the exit is decided at the close of
  p0+hold+1 (= d0+61). The event-time CAR the runner reports is close(d0+1) → close(d0+61).
- **Selection** (`PeadTopQuintile`): the score (EAR, or a SUE column supplied with the events) must be
  ≥ the **previous calendar quarter's** `quantile` (0.8) breakpoint of event scores, so nothing from
  the current quarter's later events is used. All of the previous quarter's d0 are ≤ its last
  session, so their EARs are known by the first session of the next quarter.
- `quarter_quintiles` is the event-time sort (same-quarter breakpoints, for the CAR tables only).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import equal_weights, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

HOLD = 60
TOP = 0.8


def ear_table(events: pd.DataFrame, close: pd.DataFrame, bench_close: pd.Series) -> pd.DataFrame:
    """Per event (columns instrument, d0): p0, ear (NaN if a close is missing or d0+1 is past the panel)."""
    idx = close.index
    pos = idx.get_indexer(pd.DatetimeIndex(pd.to_datetime(events["d0"])))
    col = close.columns.get_indexer(events["instrument"])
    c = close.to_numpy(dtype=float)
    b = bench_close.reindex(idx).to_numpy(dtype=float)
    ear = np.full(len(events), np.nan)
    for j, (p, k) in enumerate(zip(pos, col, strict=True)):
        if p < 2 or k < 0 or p + 1 >= len(idx):
            continue
        s0, s1, b0, b1 = c[p - 2, k], c[p + 1, k], b[p - 2], b[p + 1]
        if np.isfinite([s0, s1, b0, b1]).all() and np.isfinite(c[p - 1: p + 1, k]).all() and s0 > 0 and b0 > 0:
            ear[j] = (s1 / s0 - 1) - (b1 / b0 - 1)
    return pd.DataFrame({"p0": pos, "ear": ear}, index=events.index)


def drift_cars(events: pd.DataFrame, opens: pd.DataFrame, closes: pd.DataFrame, bench_open: pd.DataFrame,
               bench_close: pd.DataFrame, hold: int = HOLD, **kw) -> pd.DataFrame:
    """CAR over [d0+2, d0+1+hold] (close(d0+1) → close(d0+1+hold)) per event (columns instrument, d0, bench).

    Uses the harness (`backtest.events.abnormal_paths`) with entry = d0+1 and drops that entry day, so the
    window starts strictly after d0+1. Returns ok, reason, car (gross; NaN past the panel end)."""
    from alpha_bot.backtest import events as BE  # lazy: keep the strategy import light

    idx = closes.index
    p = idx.get_indexer(pd.DatetimeIndex(pd.to_datetime(events["d0"])))
    entry = [idx[i + 1] if 0 <= i < len(idx) - 1 else pd.NaT for i in p]
    paths, st = BE.abnormal_paths(events.assign(entry=entry), opens, closes, bench_open, bench_close, 1 + hold, **kw)
    car = BE.window_cars(paths, 1, (hold,))[f"car_{hold}"].to_numpy()
    return pd.DataFrame({"ok": st["ok"].to_numpy(), "reason": st["reason"].to_numpy(), "car": car},
                        index=events.index)


def quarter_quintiles(values: pd.Series, quarters: pd.Series, n: int = 5) -> pd.Series:
    """1 (lowest) … n (highest) within each quarter (rank-based, ties broken by order); NaN values stay NaN."""
    out = pd.Series(np.nan, index=values.index)
    v = values.dropna()
    for _, g in v.groupby(quarters.loc[v.index]):
        if len(g) >= n:
            r = g.rank(method="first")
            out.loc[g.index] = np.ceil(r / len(g) * n).clip(1, n)
    return out


def prior_quarter_breakpoints(values: pd.Series, quarters: pd.Series, q: float = TOP) -> pd.Series:
    """Per event: the `q` quantile of the scores of events in the previous calendar quarter (NaN if none)."""
    qq = pd.PeriodIndex(quarters, freq="Q")
    bp = values.groupby(qq).quantile(q)
    prev = pd.Series(qq - 1, index=values.index)
    return prev.map(bp).astype(float)


def holding_mask(events: pd.DataFrame, index: pd.DatetimeIndex, columns: list[str], hold: int = HOLD) -> pd.DataFrame:
    """Decision-row mask: True on positions p0+1 … p0+hold of each selected event (columns instrument, p0)."""
    m = np.zeros((len(index), len(columns)), dtype=bool)
    cpos = {c: i for i, c in enumerate(columns)}
    for inst, p0 in zip(events["instrument"], events["p0"], strict=True):
        k = cpos.get(inst)
        if k is None or p0 < 0 or p0 + 1 >= len(index):
            continue
        m[p0 + 1: min(p0 + hold + 1, len(index)), k] = True
    return pd.DataFrame(m, index=index, columns=columns)


def event_scores(events: pd.DataFrame, data: Panels, signal: str) -> pd.DataFrame:
    """events + p0, ear and `score` (EAR, or the events' own `signal` column), NaN where d0+1 isn't in `data`."""
    if data.benchmark is None:
        raise ValueError("needs data.benchmark (SPY) for EAR")
    ev = events.reset_index(drop=True)
    ev = ev.join(ear_table(ev, data.close, data.benchmark["close"]))
    known = ev["p0"].between(0, len(data.index) - 2)       # decision row d0+1 exists in `data`
    ev["score"] = (ev["ear"] if signal == "ear" else ev[signal].astype(float)).where(known)
    return ev


@register_signal
class PeadTopQuintile(SignalStrategy):
    """Hold every name whose announcement score is in the prior quarter's top quintile, from d0+2 for 60 sessions."""
    name = "pead_8k_top_q"
    rebalance = "daily"
    default_params = {"signal": "ear", "hold": HOLD, "quantile": TOP}

    def selected(self, data: Panels, fundamentals: Any) -> pd.DataFrame:
        if not isinstance(fundamentals, dict) or "events" not in fundamentals:
            raise KeyError(f"{self.name}: fundamentals needs 'events' (instrument, d0[, sue])")
        p = self.params
        ev = event_scores(fundamentals["events"], data, p["signal"])
        ev = ev[ev["score"].notna()]
        ev["bp"] = prior_quarter_breakpoints(ev["score"], pd.to_datetime(ev["d0"]), p["quantile"])
        return ev[ev["score"] >= ev["bp"]]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        sel = self.selected(data, fundamentals)
        hold = holding_mask(sel, data.index, data.symbols, self.params["hold"])
        return equal_weights(hold, max_weight=None)

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Month-end score: the latest event with d0+1 ≤ decision ≤ d0+1+hold (else NaN)."""
        ev = event_scores(fundamentals["events"], data, self.params["signal"]).dropna(subset=["score"])
        dec = month_end_decisions(data)
        dpos = data.index.get_indexer(dec)
        out = pd.DataFrame(np.nan, index=dec, columns=data.symbols)
        for inst, g in ev.sort_values("p0").groupby("instrument"):
            if inst not in out.columns:
                continue
            known = g["p0"].to_numpy() + 1
            sc = g["score"].to_numpy()
            i = np.searchsorted(known, dpos, side="right") - 1
            ok = (i >= 0) & (dpos - known[np.clip(i, 0, None)] <= self.params["hold"])
            out.loc[dec[ok], inst] = sc[i[ok]]
        return out
