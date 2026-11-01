"""LV-1 (exploration): low-volatility stocks of the point-in-time top-500 universe.

Pre-registered in `research/prereg/explore_lowvol_top500.md` (Amendment A is the frozen spec).

- `trailing_vol_score()`: −(sample std of the last `lookback` daily returns up to and including d),
  NaN unless ≥ `min_obs` returns are present. Returns are adjusted close / previous close − 1 with no
  filling, so only data ≤ d is used.
- `LowVolTop500` (`lowvol_top500`): at each month-end decision, eligible = universe member with a
  close and a score; hold the best `top_n` scores with a rank buffer (keep while rank ≤ `exit_rank`,
  `library.buffered_selection`), equal weight across the held names (1/`top_n` whenever `top_n` are
  eligible), fully invested, held to the next decision.

Decision dates come from `data.meta["calendar"]` when present (`library.month_end_decisions`).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import buffered_selection, equal_weights, hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal


def min_obs_for(lookback: int) -> int:
    """Required non-missing returns: round(200 · L / 252) (prereg Amendment A.2)."""
    return int(round(200 * lookback / 252))


def trailing_vol_score(close: pd.DataFrame, lookback: int, min_obs: int) -> pd.DataFrame:
    """−(rolling std of daily returns over `lookback` rows, ≥ `min_obs` present); higher = calmer."""
    rets = close.pct_change(fill_method=None)
    return -rets.rolling(lookback, min_periods=min_obs).std()


def _eligible(data: Panels) -> pd.DataFrame:
    e = data.universe if data.universe is not None else data.close.notna()
    return e.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()


@register_signal
class LowVolTop500(SignalStrategy):
    """LV-1: the `top_n` lowest-trailing-vol members, buffered, equal weight, monthly."""
    name = "lowvol_top500"
    rebalance = "monthly"
    default_params = {"lookback": 252, "top_n": 100, "exit_rank": 150}

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        s = trailing_vol_score(data.close, p["lookback"], min_obs_for(p["lookback"]))
        return s.where(_eligible(data))

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        dec = month_end_decisions(data)
        hold = buffered_selection(self.scores(data).reindex(dec), dec, top_n=p["top_n"], exit_rank=p["exit_rank"])
        return hold_between(equal_weights(hold, None), data.index)
