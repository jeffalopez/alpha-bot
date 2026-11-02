"""COUNTRY-MOM (research queue, prereg `research/prereg/country-mom.md`): cross-country index momentum
(Asness-Moskowitz-Pedersen, JF 2013), long-only, with an absolute-momentum cash filter per slot.

At each month-end close t (`library.month_end_decisions`), for each market m in `markets` (SPY + 7 iShares country
ETFs, USD total-return closes): score_m = close_{t-skip} / close_{t-lookback} - 1 (12-1 month: lookback 252,
skip 21 sessions). Rank the markets with a score; the top `top_n` each get 1/top_n, except that a slot whose score
is below the T-bill index's return over the same span (`cash_symbol`) goes to cash instead. Held until the next
month-end; fill at the next open. Rows before the first month-end with >= top_n scores are 0. Ties: the earlier
market in `markets` wins (stable sort). 1 free parameter: `top_n` (3). Causal: row t uses closes <= t.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

COUNTRY_MARKETS = ("SPY", "EWJ", "EWG", "EWU", "EWC", "EWA", "EWL", "EWQ")


@register_signal
class CountryMomentum(SignalStrategy):
    """Top `top_n` of 8 markets by 12-1 month return, equal weight, each slot in T-bills if below T-bills."""
    name = "country_mom"
    rebalance: Any = "monthly"
    default_params = {"markets": list(COUNTRY_MARKETS), "cash_symbol": "CASH", "top_n": 3, "lookback": 252,
                      "skip": 21}

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        mk = [m for m in p["markets"] if m in data.symbols]
        c = data.close[mk + [p["cash_symbol"]]]
        return c.shift(p["skip"]) / c.shift(p["lookback"]) - 1.0

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        n, cash = int(p["top_n"]), p["cash_symbol"]
        if n < 1:
            raise ValueError("top_n must be >= 1")
        sc = self.scores(data)
        mk = [m for m in p["markets"] if m in data.symbols]
        dec = month_end_decisions(data)
        rows = {}
        for d in dec:
            s = sc.loc[d, mk].dropna()
            rc = sc.at[d, cash]
            if len(s) < n or not np.isfinite(rc):
                continue
            order = sorted(range(len(s)), key=lambda i: -s.iloc[i])     # stable: earlier market wins ties
            row = pd.Series(0.0, index=data.symbols)
            for i in order[:n]:
                if s.iloc[i] > rc:
                    row[s.index[i]] += 1.0 / n
                else:
                    row[cash] += 1.0 / n
            rows[d] = row
        if not rows:
            return pd.DataFrame(0.0, index=pd.DatetimeIndex([]), columns=data.symbols)
        return pd.DataFrame(rows).T

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = pd.DatetimeIndex(dw.index)
        return hold_between(dw, data.index)
