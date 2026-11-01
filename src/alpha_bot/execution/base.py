"""Broker interface. The backtester, Alpaca paper, and Alpaca live all implement this,
so strategy and risk code never know which one they are talking to.

`Broker` is the minimal trading surface. `ExecutionBroker` adds what the daily live engine
needs for safe, idempotent, unattended runs: order lookup by client id, open orders,
cancellation, the market clock and calendar, and asset tradability. `execution/fake.py`
implements it in memory for offline tests.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from alpha_bot.core.types import Account, OrderRequest, Position

TERMINAL_STATUSES = frozenset({"filled", "canceled", "expired", "rejected", "replaced", "done_for_day",
                               "stopped", "suspended"})


class BrokerError(RuntimeError):
    """A broker API call failed (network error, timeout, 5xx, rejection)."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class DuplicateClientOrderId(BrokerError):
    """The broker already has an order with this client_order_id (idempotent re-submit)."""


@dataclass(frozen=True)
class OrderInfo:
    id: str
    client_order_id: str
    symbol: str
    side: str                     # "buy" | "sell"
    qty: float                    # requested quantity
    filled_qty: float
    filled_avg_price: float | None
    status: str                   # broker status: new, accepted, filled, partially_filled, canceled, rejected...
    time_in_force: str
    submitted_at: datetime | None = None
    order_type: str = "market"    # "market" | "limit"
    limit_price: float | None = None
    filled_at: datetime | None = None   # broker's fill timestamp (day-trade lab: paper fill realism)

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES

    @property
    def signed_filled_qty(self) -> float:
        return self.filled_qty if self.side == "buy" else -self.filled_qty


@dataclass(frozen=True)
class ClockInfo:
    timestamp: datetime           # broker's current time (tz-aware)
    is_open: bool


@dataclass(frozen=True)
class SessionInfo:
    date: date
    open: datetime                # tz-aware, America/New_York
    close: datetime


@dataclass(frozen=True)
class AssetInfo:
    symbol: str
    tradable: bool
    fractionable: bool
    name: str = ""
    status: str = "active"


class Broker(Protocol):
    def get_account(self) -> Account: ...

    def get_positions(self) -> dict[str, Position]: ...

    def submit_order(self, order: OrderRequest) -> str:
        """Submit a market or limit order; return the broker's order id."""
        ...


class ExecutionBroker(Broker, Protocol):
    paper: bool

    def get_orders(self, after: datetime | None = None, status: str = "all") -> list[OrderInfo]:
        """Orders submitted after `after` (status "open" | "closed" | "all")."""
        ...

    def get_order_by_client_id(self, client_order_id: str) -> OrderInfo | None:
        """The order with this client id, or None if the broker has none."""
        ...

    def cancel_order(self, order_id: str) -> None: ...

    def get_clock(self) -> ClockInfo: ...

    def get_calendar(self, start: date, end: date) -> list[SessionInfo]: ...

    def get_assets(self, symbols: list[str]) -> dict[str, AssetInfo]:
        """Asset records for `symbols`; unknown symbols are omitted."""
        ...
