"""CORE-LAG1 (research queue, prereg `research/prereg/core-lag1.md`): the frozen R4-1 core with every target
executed `lag` sessions late, the self-heal case of a missed daily run.

`CoreLag1` builds `round4.CorePortfolio(cash_symbol, fdm, slippage_bps)`, computes its daily target weights `W`
on the data it is given and returns `W.shift(lag)`; the first `lag` rows hold cash (weight 1 on `cash_symbol`).
`rebalance` = the inner decision dates moved forward by `lag` sessions on the data index (dates that would fall
past the last session are dropped). The engine still fills row t at the open of t+1, so the effective fill is the
open of t+1 for a decision made at close t-lag. Causal: row t uses data <= t-lag.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.round4 import CASH_SYMBOL, R3_1_FDM, CorePortfolio
from alpha_bot.strategies.signal import SignalStrategy, register_signal


def shift_sessions(dates: pd.DatetimeIndex, index: pd.DatetimeIndex, lag: int) -> pd.DatetimeIndex:
    """Each date in `dates` (members of `index`) moved `lag` sessions later on `index`; past-the-end ones dropped."""
    pos = index.get_indexer(pd.DatetimeIndex(dates))
    pos = pos[pos >= 0] + lag
    return pd.DatetimeIndex(index[pos[pos < len(index)]])


@register_signal
class CoreLag1(SignalStrategy):
    """R4-1 core, every target executed `lag` sessions late (prereg core-lag1.md)."""
    name = "core_lag1"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "slippage_bps": 5.0, "lag": 1}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        lag = self.params["lag"]
        if isinstance(lag, bool) or not isinstance(lag, int) or lag < 0:
            raise ValueError("lag must be an int >= 0")
        p = self.params
        self.inner = CorePortfolio(cash_symbol=p["cash_symbol"], fdm=p["fdm"], slippage_bps=p["slippage_bps"])

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        lag = self.params["lag"]
        w = self.inner.weights(data, fundamentals)
        inner_reb = pd.DatetimeIndex(self.inner.rebalance)
        if lag == 0:
            self.rebalance = inner_reb
            return w
        out = w.shift(lag)
        out.iloc[:lag] = 0.0
        cash = self.params["cash_symbol"]
        if cash in out.columns:
            out.iloc[:lag, out.columns.get_loc(cash)] = 1.0
        self.rebalance = shift_sessions(inner_reb, data.index, lag)
        return out
