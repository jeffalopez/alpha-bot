"""R31-IWM (research queue, prereg `research/prereg/r31-iwm.md`): the frozen R3-1 rule on IWM (small caps).

- `R31Iwm`: `robustness.SymbolSwap(round3.SpyCarver(frozen R3-1 params), symbol)`: the sleeve sees `symbol`'s bars
  (IWM; Vanguard NAESX before IWM's 2000-05 inception, `data/longhist.PROXIES`) under the name "SPY", the rest in
  `cash_symbol`. No new parameter: R3-1's frozen values, including its FDM estimated on VFINX before 1993-01-29.
- `SymbolBuyHold`: 100% in `symbol` from its first priced session, never rebalanced (the comparator; the runner's
  own benchmark is SPY only).

Causal: row t uses closes <= t (the engine fills at the open of t+1).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.robustness import SymbolSwap
from alpha_bot.strategies.round3 import FDM_END, SpyCarver
from alpha_bot.strategies.round4 import CASH_SYMBOL, R3_1_FDM
from alpha_bot.strategies.signal import SignalStrategy, register_signal

R3_1_FROZEN = {"sigma_target": 0.16, "vol_window": 20, "trend_weight": 0.5, "band": 0.10, "cash_symbol": CASH_SYMBOL,
               "fdm": R3_1_FDM, "fdm_end": FDM_END}


@register_signal
class R31Iwm(SignalStrategy):
    """R3-1 `spy_carver` run on `symbol` (IWM) instead of SPY (prereg r31-iwm.md)."""
    name = "r31_iwm"
    rebalance: Any = "daily"
    default_params = {**R3_1_FROZEN, "symbol": "IWM"}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        inner = {k: v for k, v in self.params.items() if k != "symbol"}
        self.swap = SymbolSwap(SpyCarver(**inner), self.params["symbol"])

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w = self.swap.weights(data, fundamentals)
        self.rebalance = self.swap.rebalance
        return w


@register_signal
class SymbolBuyHold(SignalStrategy):
    """Buy-and-hold `symbol`: weight 1 from its first priced session on, one decision only (comparator)."""
    name = "symbol_buy_hold"
    rebalance: Any = "daily"
    default_params = {"symbol": "IWM"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        s = self.params["symbol"]
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        live = data.close[s].notna()
        w.loc[live, s] = 1.0
        first = live.idxmax() if live.any() else None
        self.rebalance = pd.DatetimeIndex([first] if first is not None else [])
        return w
