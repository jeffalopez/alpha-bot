"""FOMC-CYCLE (research queue, prereg `research/prereg/fomc-cycle.md`): Cieslak, Morse & Vissing-Jorgensen
(JF 2019) "Stock Returns over the FOMC Cycle": the US equity premium is earned in even weeks (0, 2, 4, 6) of the
FOMC cycle. Hold SPY on even-week sessions, T-bills otherwise. 0 free parameters.

The row decided at the close of session t targets 100% SPY if session t+1 is in an even week
(`data.fomc_dates.even_week`), else 100% `cash_symbol`; the engine fills at t+1's open. Sessions come from
`data.meta["calendar"]` when present (the exchange calendar, known ahead), else `data.index`, so truncating the data
never changes an earlier row. The last calendar session has no t+1 and keeps its own week's state. Uses the published
meeting schedule only, no price, so it is causal by construction. `even_week` refuses sessions after 2022-12-31.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.fomc_dates import even_week
from alpha_bot.strategies.signal import SignalStrategy, register_signal


def next_session_even(index: pd.DatetimeIndex, calendar: pd.DatetimeIndex) -> pd.Series:
    """For each row t of `index`: is the next calendar session after t in an even FOMC-cycle week?"""
    cal = pd.DatetimeIndex(calendar).unique().sort_values()
    ev = even_week(cal).to_numpy()
    pos = cal.searchsorted(index, side="right")              # first calendar session strictly after t
    own = cal.searchsorted(index, side="left")
    out = np.zeros(len(index), dtype=bool)
    has_next = pos < len(cal)
    out[has_next] = ev[pos[has_next]]
    last = ~has_next & (own < len(cal)) & (cal[np.minimum(own, len(cal) - 1)] == index)
    out[last] = ev[own[last]]
    return pd.Series(out, index=index)


@register_signal
class FomcCycleEvenWeeks(SignalStrategy):
    """SPY when the next session is in an even FOMC-cycle week, T-bills otherwise (prereg fomc-cycle.md)."""
    name = "fomc_cycle_even"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": "CASH"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        cal = data.meta.get("calendar") if data.meta else None
        cal = pd.DatetimeIndex(cal) if cal is not None else data.index
        on = next_session_even(data.index, cal).astype(float)
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = on.where(data.close["SPY"].notna(), 0.0)
        cash = self.params["cash_symbol"]
        if cash in w.columns:
            w[cash] = 1.0 - w["SPY"]
        return w
