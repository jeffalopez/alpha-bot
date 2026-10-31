"""Strategy interface and registry.

Every strategy, whether day, swing, or long-term, implements the same interface. It
receives only bars timestamped at or before `now` (no look-ahead) and returns target
weights. The engine, not the strategy, turns weights into orders, via the risk manager.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

import pandas as pd

from alpha_bot.core.types import TargetWeights, Timeframe


class Strategy(ABC):
    name: str
    timeframe: Timeframe
    symbols: list[str]
    lookback_bars: int = 200  # history the engine must supply

    @abstractmethod
    def target_weights(self, bars: dict[str, pd.DataFrame], now: datetime) -> TargetWeights:
        """Return desired weight per symbol. `bars[symbol]` has OHLCV columns indexed by time."""


_REGISTRY: dict[str, type[Strategy]] = {}


def register(cls: type[Strategy]) -> type[Strategy]:
    """Class decorator: makes a strategy selectable by name from config/CLI."""
    if cls.name in _REGISTRY:
        raise ValueError(f"Strategy {cls.name!r} already registered")
    _REGISTRY[cls.name] = cls
    return cls


def get_strategy(name: str) -> type[Strategy]:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown strategy {name!r}. Registered: {sorted(_REGISTRY)}") from None
