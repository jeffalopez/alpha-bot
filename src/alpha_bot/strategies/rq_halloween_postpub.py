"""HALLOWEEN-POSTPUB (research queue, prereg `research/prereg/halloween-postpub.md`): Bouman-Jacobsen (AER 2002)
"Sell in May": hold SPY November-April and T-bills May-October. 0 free parameters.

Decisions at the close of the last session of October (-> 100% SPY) and of April (-> 100% `cash_symbol`); the
engine fills at the next open. Every row carries the currently held state (so a window that opens mid-season holds
the right side from its first session): SPY for November-March, for April up to (not including) its last session,
and on October's last session; cash otherwise. Month-ends come from `data.meta["calendar"]` when present
(`library.month_end_decisions`), so truncating the data never turns the last row into a fake month-end. Uses no
price at all, only the calendar, so it is causal by construction. On INTL windows the runner swaps the country ETF
in for "SPY".
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

WINTER_MONTHS = (11, 12, 1, 2, 3, 4)


def halloween_exposure(index: pd.DatetimeIndex, month_ends: pd.DatetimeIndex) -> tuple[pd.Series, pd.DatetimeIndex]:
    """(equity exposure on every row of `index`, decision dates = October and April month-end sessions)."""
    m = index.month
    on = np.isin(m, WINTER_MONTHS)
    me = pd.DatetimeIndex(month_ends).intersection(index)
    is_me = index.isin(me)
    on = np.where(is_me & (m == 4), False, on)
    on = np.where(is_me & (m == 10), True, on)
    decisions = me[np.isin(me.month, (4, 10))]
    return pd.Series(on.astype(float), index=index), decisions


@register_signal
class HalloweenPostPub(SignalStrategy):
    """SPY November-April, T-bills May-October (prereg halloween-postpub.md)."""
    name = "halloween_postpub"
    rebalance: Any = "monthly"
    default_params = {"cash_symbol": "CASH"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        expo, decisions = halloween_exposure(data.index, month_end_decisions(data))
        self.rebalance = decisions
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = expo.where(data.close["SPY"].notna(), 0.0)
        cash = self.params["cash_symbol"]
        if cash in w.columns:
            w[cash] = 1.0 - w["SPY"]
        return w
