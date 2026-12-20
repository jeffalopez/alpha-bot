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
    market_value: float | None    # None: the broker has no mark (a delisted / halted name); never read it as 0


@dataclass(frozen=True)
class Account:
    equity: float
    cash: float
    buying_power: float
    last_equity: float | None = None   # equity at the previous session's close (Alpaca `last_equity`)
    account_number: str | None = None  # broker account id (e.g. PA33TQDMN); checked against the slot config
    # The broker's own order buying power (Alpaca `buying_power`: what new buy orders are checked against, net of
    # open orders' reservations; = cash at max_margin_multiplier 1). None = unknown (no clip).
    order_buying_power: float | None = None


@dataclass(frozen=True)
class OrderRequest:
    """A market (default) or limit order. `time_in_force`: "day" (default) or "opg" (on-open, whole
    shares only). `client_order_id` makes submission idempotent: the broker refuses a second order with
    the same id. `order_type="limit"` needs `limit_price` (execution/orders_policy.py: collared limits)."""
    symbol: str
    qty: float
    side: Side
    time_in_force: str = "day"
    client_order_id: str | None = None
    order_type: str = "market"           # "market" | "limit"
    limit_price: float | None = None

    def __post_init__(self) -> None:
        if self.order_type not in ("market", "limit"):
            raise ValueError(f"order_type must be 'market' or 'limit', got {self.order_type!r}")
        if self.order_type == "limit" and not (self.limit_price is not None and self.limit_price > 0):
            raise ValueError("a limit order needs a positive limit_price")


# A strategy's output: symbol -> target portfolio weight (fraction of equity, -1.0..1.0).
TargetWeights = dict[str, float]
