"""Shared domain types used across every module."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Timeframe(StrEnum):
    """Bar size a strategy runs on. Lets day, swing, and long-term strategies share one engine."""

    MINUTE = "1Min"
    FIVE_MINUTE = "5Min"
    HOUR = "1Hour"
    DAY = "1Day"
    WEEK = "1Week"


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


@dataclass(frozen=True)
class Position:
    symbol: str
    qty: float
    market_value: float


@dataclass(frozen=True)
class Account:
    equity: float
    cash: float
    buying_power: float


@dataclass(frozen=True)
class OrderRequest:
    symbol: str
    qty: float
    side: Side


# A strategy's output: symbol -> target portfolio weight (fraction of equity, -1.0..1.0).
TargetWeights = dict[str, float]
