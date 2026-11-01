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
    last_equity: float | None = None   # equity at the previous session's close (Alpaca `last_equity`)
    account_number: str | None = None  # broker account id (e.g. PA33TQDMN); checked against the slot config


@dataclass(frozen=True)
class OrderRequest:
    """A market order. `time_in_force`: "day" (default) or "opg" (market-on-open, whole shares only).
    `client_order_id` makes submission idempotent: the broker refuses a second order with the same id."""
    symbol: str
    qty: float
    side: Side
    time_in_force: str = "day"
    client_order_id: str | None = None


# A strategy's output: symbol -> target portfolio weight (fraction of equity, -1.0..1.0).
TargetWeights = dict[str, float]
