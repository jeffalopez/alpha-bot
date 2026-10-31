"""Broker interface. The backtester, Alpaca paper, and Alpaca live all implement this,
so strategy and risk code never know which one they are talking to."""
from __future__ import annotations

from typing import Protocol

from alpha_bot.core.types import Account, OrderRequest, Position


class Broker(Protocol):
    def get_account(self) -> Account: ...

    def get_positions(self) -> dict[str, Position]: ...

    def submit_order(self, order: OrderRequest) -> str:
        """Submit a market order; return the broker's order id."""
        ...
