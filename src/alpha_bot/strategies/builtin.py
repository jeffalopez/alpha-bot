"""Built-in strategies. Importing this module registers them."""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from alpha_bot.core.types import TargetWeights, Timeframe
from alpha_bot.strategies.base import Strategy, register


@register
class BuyAndHold(Strategy):
    """Benchmark: hold the symbols in equal weight forever (default: SPY)."""

    name = "buy_and_hold"
    timeframe = Timeframe.DAY
    lookback_bars = 1

    def __init__(self, symbols: list[str] | None = None) -> None:
        self.symbols = symbols or ["SPY"]

    def target_weights(self, bars: dict[str, pd.DataFrame], now: datetime) -> TargetWeights:
        return {s: 1.0 / len(self.symbols) for s in self.symbols}


@register
class TrendSMA(Strategy):
    """S2 starter: hold each symbol only while its close is above its N-day moving average,
    otherwise hold cash. A classic trend filter that aims to sidestep big bear markets."""

    name = "trend_sma"
    timeframe = Timeframe.DAY

    def __init__(self, symbols: list[str] | None = None, window: int = 200) -> None:
        self.symbols = symbols or ["SPY"]
        self.window = window
        self.lookback_bars = window

    def target_weights(self, bars: dict[str, pd.DataFrame], now: datetime) -> TargetWeights:
        w = 1.0 / len(self.symbols)
        out: TargetWeights = {}
        for s in self.symbols:
            close = bars[s]["close"]
            if len(close) >= self.window and close.iloc[-1] > close.mean():
                out[s] = w
        return out
