"""Round-4 macro overlay trials. Pre-registration: `research/prereg/round4_growth_trend.md`.

**C3 `b1_growth_trend`** — growth-trend timing (Philosophical Economics, 2016) as a gate on B1:

- Decision dates: the first trading session strictly after each UNRATE release that adds a new
  month (ALFRED first-release dates).
- UE_bad(d) = latest UNRATE as published on d (`alfred.as_known_on`) > mean of its 12 most recent
  monthly values (latest included).
- T_bad(d) = SPY close at the last month-end strictly before d < mean of the 10 most recent
  month-end closes (that one included). Month-ends come from `data.meta["calendar"]` when present.
- E(d) = 0 if UE_bad and T_bad, else 1, held until the next decision (1 before the first defined
  decision). SPY weight = E × B1's held weight (`SpyVolTarget`, unchanged); rest in cash.

The ALFRED vintages frame is injected as `data.meta["alfred"][series]` (no network in strategy code).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates
from alpha_bot.data.alfred import as_known_on, decision_dates_after_release, new_data_release_dates
from alpha_bot.strategies.library import SIGMA_TARGET, SpyVolTarget
from alpha_bot.strategies.signal import SignalStrategy, register_signal

UE_WINDOW = 12        # months, GTT
SMA_MONTHS = 10       # month-ends, Faber 2007 / GTT


def month_end_closes(close: pd.Series, calendar: pd.DatetimeIndex | None = None) -> pd.Series:
    """Close on the last session of each calendar month (per `calendar`, else the series' own
    index), restricted to sessions present in `close`. A clipped trailing partial month is not a
    month-end when a full calendar is given."""
    cal = pd.DatetimeIndex(calendar) if calendar is not None else close.index
    me = rebalance_dates(cal, "monthly").intersection(close.index)
    return close.reindex(me).dropna()


def unemployment_bad(ue: pd.Series, window: int = UE_WINDOW) -> tuple[bool | None, float, float]:
    """(latest > mean of the last `window` values, latest, mean); None if fewer than `window` values."""
    ue = ue.dropna().sort_index()
    if len(ue) < window:
        return None, float("nan"), float("nan")
    last, mean = float(ue.iloc[-1]), float(ue.iloc[-window:].mean())
    return last > mean, last, mean


def growth_trend_gate(vintages: pd.DataFrame, spy_close: pd.Series, *, calendar: pd.DatetimeIndex | None = None,
                      sessions: pd.DatetimeIndex | None = None, ue_window: int = UE_WINDOW,
                      sma_months: int = SMA_MONTHS, allow_holdout: bool = False) -> pd.DataFrame:
    """One row per decision date in `sessions` (default: the index of `spy_close`): release date,
    UNRATE latest / 12-month mean, SPY month-end price / SMA, the two flags and exposure E
    (NaN if either input is not yet defined). Uses only vintages published ≤ d and closes < d."""
    sessions = pd.DatetimeIndex(sessions if sessions is not None else spy_close.index)
    if len(sessions) == 0:
        return pd.DataFrame(columns=["release", "ue_last", "ue_mean", "ue_bad", "month_end", "px", "sma",
                                     "t_bad", "exposure"])
    releases = new_data_release_dates(vintages)
    releases = releases[releases < sessions[-1]]
    dec = decision_dates_after_release(releases, sessions)
    me = month_end_closes(spy_close, calendar)
    sma = me.rolling(sma_months, min_periods=sma_months).mean()
    rows = []
    for d, rel in dec.items():
        ue_bad, last, mean = unemployment_bad(as_known_on(vintages, d, allow_holdout=allow_holdout), ue_window)
        prior = me.index[me.index < d]
        m = prior[-1] if len(prior) else pd.NaT
        px = float(me.loc[m]) if len(prior) else np.nan
        s = float(sma.loc[m]) if len(prior) else np.nan
        t_bad = None if np.isnan(s) else bool(px < s)
        e = np.nan if ue_bad is None or t_bad is None else (0.0 if (ue_bad and t_bad) else 1.0)
        rows.append({"decision": d, "release": rel, "ue_last": last, "ue_mean": mean, "ue_bad": ue_bad,
                     "month_end": m, "px": px, "sma": s, "t_bad": t_bad, "exposure": e})
    return pd.DataFrame(rows).set_index("decision")


@register_signal
class B1GrowthTrend(SignalStrategy):
    """C3: SPY = E × B1 weight, E = growth-trend gate (0 iff UNRATE trend up AND SPY < 10-month SMA);
    rest in `cash_symbol`. Rebalances on B1's change dates ∪ dates where E changes."""
    name = "b1_growth_trend"
    rebalance: Any = "daily"
    default_params = {"sigma_target": SIGMA_TARGET, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH",
                      "series": "UNRATE", "ue_window": UE_WINDOW, "sma_months": SMA_MONTHS,
                      "allow_holdout": False}

    def vintages(self, data: Panels) -> pd.DataFrame:
        try:
            return data.meta["alfred"][self.params["series"]]
        except (KeyError, TypeError):
            raise ValueError(f"{self.name}: put ALFRED vintages in data.meta['alfred']['{self.params['series']}']"
                             ) from None

    def gate(self, data: Panels) -> pd.DataFrame:
        p = self.params
        cal = data.meta.get("calendar") if data.meta else None
        return growth_trend_gate(self.vintages(data), data.close["SPY"], calendar=cal, sessions=data.index,
                                 ue_window=p["ue_window"], sma_months=p["sma_months"],
                                 allow_holdout=p["allow_holdout"])

    def exposure(self, data: Panels) -> tuple[pd.Series, pd.DatetimeIndex]:
        """(held E on every session, 1 before the first defined decision; dates where E changes)."""
        g = self.gate(data)
        e = g["exposure"].dropna() if len(g) else pd.Series(dtype=float)
        held = e.reindex(data.index.union(e.index)).ffill().reindex(data.index).fillna(1.0)
        changes = e.index[e.ne(e.shift()).to_numpy()]          # includes the first defined decision
        return held, pd.DatetimeIndex(changes)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        cash = p["cash_symbol"]
        b1 = SpyVolTarget(sigma_target=p["sigma_target"], vol_window=p["vol_window"], band=p["band"],
                          cash_symbol=cash)
        cols = ["SPY"] + ([cash] if cash in data.symbols else [])
        b1_w = b1.weights(data.select(cols))
        held_e, e_changes = self.exposure(data)
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = b1_w["SPY"] * held_e
        b1_changes = pd.DatetimeIndex(b1.rebalance)
        if cash in w.columns:
            first = b1_changes[0] if len(b1_changes) else data.index[-1]
            w[cash] = np.where(data.index >= first, 1.0 - w["SPY"], 0.0)
        self.rebalance = b1_changes.union(e_changes[e_changes >= (b1_changes[0] if len(b1_changes)
                                                                  else data.index[-1])])
        return w
