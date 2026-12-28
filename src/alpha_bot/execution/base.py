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


@dataclass(frozen=True)
class CashFlow:
    """One external cash movement of the account: a deposit, a withdrawal or a cash journal (Alpaca account
    activities ``CSD`` / ``CSW`` / ``JNLC``). Not a trade, a fee or a dividend. The broker dates it; it gives no
    time of day, so which side of that day's close it fell on is not known from here."""
    id: str                       # the broker's activity id (unique; what makes netting idempotent)
    day: date                     # the broker's activity date
    amount: float                 # signed: > 0 into the account, < 0 out of it
    kind: str                     # "CSD" | "CSW" | "JNLC"


@dataclass(frozen=True)
class FeeCharge:
    """One fee the broker charged the account (Alpaca account activity ``FEE``: the regulatory SEC Section 31 /
    FINRA TAF / CAT pass-throughs, aggregated by Alpaca per fee type, day and account). Paper charges none."""
    id: str                       # the broker's activity id
    day: date                     # the broker's activity date
    amount: float                 # charged, in dollars: > 0 a charge, < 0 a refund
    description: str = ""         # the broker's text (e.g. which fee), for the record only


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

    def get_cash_flows(self, after: date) -> list[CashFlow]:
        """External cash movements dated on or after `after`. Read-only. Raises `BrokerError` when they can't be
        read or parsed in full (the live circuit breaker then nets nothing: execution/circuit_breaker.py)."""
        ...

    # optional (read with getattr; an adapter without it = fees unknown):
    # def get_fees(self, after: date) -> list[FeeCharge]: fee activities dated on or after `after`; raises
    # `BrokerError` when they can't be read or parsed in full (the live engine then records them as unknown).
