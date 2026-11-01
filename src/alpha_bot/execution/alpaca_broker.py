"""Alpaca **paper** broker adapter (`ExecutionBroker`).

- Paper only: the constructor raises `LiveBrokerRefused` unless `settings.mode` is paper. Going
  live needs Jeff's sign-off (CLAUDE.md §3–4) and a deliberate code change here.
- Every client is created with `raw_data=True`, and responses are parsed here. That sidesteps
  alpaca-py 0.44 model-validation crashes such as the unknown `TXSE` exchange enum in
  `get_all_assets`.
- Transient failures (network errors, timeouts, 429, 5xx) are retried with backoff and then
  raised as `BrokerError`. Order submission is safe to retry because every order carries a
  deterministic `client_order_id`: after ANY failed POST we look the id up first
  (GET /v2/orders:by_client_order_id), so an order that exists resolves to that order whatever the
  error text says. The (undocumented) duplicate-id text is only a fallback when the lookup misses.
- Research lock: with `ALPHA_BOT_RESEARCH_ONLY=1` (always set by the research runner and research-run.yml)
  `submit_order` and `cancel_order` raise `ResearchOnlyRefused` before touching the client.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from datetime import date, datetime
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from alpha_bot.config import Settings, TradingMode, load_settings
from alpha_bot.core.types import Account, OrderRequest, Position
from alpha_bot.execution.base import (
    AssetInfo,
    BrokerError,
    ClockInfo,
    DuplicateClientOrderId,
    OrderInfo,
    SessionInfo,
)

NY = ZoneInfo("America/New_York")
T = TypeVar("T")


class LiveBrokerRefused(RuntimeError):
    """AlpacaBroker is paper-only."""


RESEARCH_ONLY_ENV = "ALPHA_BOT_RESEARCH_ONLY"


class ResearchOnlyRefused(RuntimeError):
    """An order action was attempted in a research-only process (`ALPHA_BOT_RESEARCH_ONLY=1`)."""


def research_only() -> bool:
    """True when this process is a research run (set by `research/runner.py` and research-run.yml)."""
    return os.environ.get(RESEARCH_ONLY_ENV, "").strip().lower() not in ("", "0", "false", "no")


def refuse_if_research_only(what: str) -> None:
    if research_only():
        raise ResearchOnlyRefused(f"{what} refused: {RESEARCH_ONLY_ENV} is set (research runs never touch orders)")


def _f(x: Any) -> float | None:
    return None if x is None or x == "" else float(x)


def _ts(x: Any) -> datetime | None:
    if not x:
        return None
    return datetime.fromisoformat(str(x).replace("Z", "+00:00"))


def _status_code(e: Exception) -> int | None:
    code = getattr(e, "status_code", None)
    return int(code) if isinstance(code, int) else None


def _is_transient(e: Exception) -> bool:
    import requests

    if isinstance(e, requests.RequestException | TimeoutError | ConnectionError):
        return True
    code = _status_code(e)
    return code is not None and (code == 429 or code >= 500)


def _is_duplicate_id_error(e: Exception) -> bool:
    """Best-effort reading of a duplicate-client-id rejection (Alpaca's text is not documented: used only
    when the by-client-id lookup can't find the order). Needs a 4xx (or no code) AND a message about the
    client order id being taken; ``must be unique`` on another field doesn't count."""
    code = _status_code(e)
    if code is not None and not 400 <= code < 500:
        return False
    text = str(e).lower()
    return "client_order_id" in text and any(w in text for w in ("unique", "duplicate", "already exists"))


def parse_order(o: dict) -> OrderInfo:
    return OrderInfo(
        id=str(o["id"]), client_order_id=str(o.get("client_order_id") or ""), symbol=o["symbol"],
        side=str(o["side"]).lower(), qty=_f(o.get("qty")) or 0.0, filled_qty=_f(o.get("filled_qty")) or 0.0,
        filled_avg_price=_f(o.get("filled_avg_price")), status=str(o["status"]).lower(),
        time_in_force=str(o.get("time_in_force", "")).lower(), submitted_at=_ts(o.get("submitted_at")),
        order_type=str(o.get("order_type") or o.get("type") or "market").lower(),
        limit_price=_f(o.get("limit_price")), filled_at=_ts(o.get("filled_at")),
    )


class AlpacaBroker:
    paper = True

    def __init__(self, settings: Settings | None = None, client: Any | None = None, retries: int = 3,
                 backoff_s: float = 2.0, sleep: Callable[[float], None] = time.sleep) -> None:
        s = settings or load_settings()
        if s.mode is not TradingMode.PAPER:
            raise LiveBrokerRefused("AlpacaBroker is paper-only; live trading is not enabled in this codebase.")
        if client is None:
            from alpaca.trading.client import TradingClient
            if not s.api_key or not s.secret_key:
                raise BrokerError("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY")
            client = TradingClient(s.api_key, s.secret_key, paper=True, raw_data=True)
        self.client = client
        self.retries = retries
        self.backoff_s = backoff_s
        self._sleep = sleep
        self._assets: dict[str, AssetInfo] | None = None

    # ------------------------------------------------------------ plumbing
    def _call(self, what: str, fn: Callable[[], T]) -> T:
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                return fn()
            except Exception as e:  # noqa: BLE001 - classify and re-raise as BrokerError
                last = e
                if not _is_transient(e) or attempt == self.retries:
                    break
                self._sleep(self.backoff_s * (2 ** attempt))
        raise BrokerError(f"{what} failed: {type(last).__name__}: {last}", _status_code(last)) from last

    # ------------------------------------------------------------ Broker
    def get_account(self) -> Account:
        a = self._call("get_account", self.client.get_account)
        if a.get("trading_blocked") or a.get("account_blocked"):
            raise BrokerError(f"account blocked (status={a.get('status')})")
        return Account(equity=float(a["equity"]), cash=float(a["cash"]),
                       buying_power=float(a.get("non_marginable_buying_power") or a["buying_power"]),
                       last_equity=_f(a.get("last_equity")), account_number=a.get("account_number"),
                       order_buying_power=_f(a.get("buying_power")))

    def get_positions(self) -> dict[str, Position]:
        rows = self._call("get_positions", self.client.get_all_positions)
        return {p["symbol"]: Position(p["symbol"], float(p["qty"]), float(p["market_value"])) for p in rows}

    @staticmethod
    def build_request(order: OrderRequest):
        """alpaca-py request for `order`: `MarketOrderRequest`, or `LimitOrderRequest` for collared legs
        (TIF ``opg`` = limit-on-open for whole shares, ``day`` for the fractional leg). TIF ``cls`` (market-
        on-close, the day-trade lab) is whole shares only, like ``opg``."""
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest

        if order.qty <= 0:
            raise ValueError(f"order qty must be > 0, got {order.qty}")
        if order.order_type == "limit" and order.time_in_force == "opg" and order.qty != int(order.qty):
            raise ValueError("fractional orders can't be opg (limit-on-open is whole shares only)")
        if order.time_in_force == "cls" and order.qty != int(order.qty):
            raise ValueError("fractional orders can't be cls (on-close orders are whole shares only)")
        kw = dict(symbol=order.symbol, qty=round(order.qty, 9), side=OrderSide(order.side.value),
                  time_in_force=TimeInForce(order.time_in_force), client_order_id=order.client_order_id)
        if order.order_type == "limit":
            # Alpaca: ≤ 2 decimals at/above $1, ≤ 4 below (orders_policy.limit_price already rounds to the tick)
            lp = order.limit_price
            return LimitOrderRequest(limit_price=round(lp, 2 if lp >= 1 else 4), **kw)
        return MarketOrderRequest(**kw)

    def submit_order(self, order: OrderRequest) -> str:
        """Submit and return the broker's order id. Idempotent by `client_order_id`: after ANY failed POST
        the id is looked up (GET /v2/orders:by_client_order_id) before deciding, so an order that exists
        (an earlier attempt landed, or a duplicate-id rejection) resolves to that order instead of an error,
        whatever the error text says."""
        refuse_if_research_only(f"submit {order.symbol}")     # before anything else, incl. the request build
        req = self.build_request(order)
        try:
            o = self.client.submit_order(req)
            return str(o["id"])
        except Exception as e:  # noqa: BLE001
            cid = order.client_order_id
            if cid and not _is_transient(e):
                # A rejection. If an order with this id exists, it is ours (ids are deterministic per slot and
                # fill day): treat it as submitted. The broker's text is only a fallback for a lookup miss.
                try:
                    existing = self.get_order_by_client_id(cid)
                except BrokerError:
                    existing = None      # can't tell: decide from the error below (the engine looks again)
                if existing is not None:
                    return existing.id
                if _is_duplicate_id_error(e):
                    raise DuplicateClientOrderId(f"duplicate client_order_id {cid}", _status_code(e) or 422) from e
                raise BrokerError(f"submit {order.symbol} {order.side.value} {order.qty} rejected: {e}",
                                  _status_code(e)) from e
            if cid and _is_transient(e):
                # The POST may have landed. Look before retrying (client id makes the retry safe anyway).
                for attempt in range(self.retries):
                    self._sleep(self.backoff_s * (2 ** attempt))
                    try:
                        existing = self.get_order_by_client_id(cid)
                        if existing is not None:
                            return existing.id
                        return str(self.client.submit_order(req)["id"])
                    except Exception as e2:  # noqa: BLE001
                        if not _is_transient(e2):
                            raise BrokerError(f"submit {cid} failed: {e2}", _status_code(e2)) from e2
                        e = e2
            raise BrokerError(f"submit {order.symbol} {order.side.value} {order.qty} failed: {e}",
                              _status_code(e)) from e

    # ------------------------------------------------------------ ExecutionBroker
    def get_orders(self, after: datetime | None = None, status: str = "all") -> list[OrderInfo]:
        from alpaca.common.enums import Sort
        from alpaca.trading.enums import QueryOrderStatus
        from alpaca.trading.requests import GetOrdersRequest

        out: dict[str, OrderInfo] = {}
        until: datetime | None = None
        while True:   # page backwards (max 500 per request)
            req = GetOrdersRequest(status=QueryOrderStatus(status), limit=500, after=after, until=until,
                                   direction=Sort.DESC, nested=False)
            rows = self._call("get_orders", lambda r=req: self.client.get_orders(r))
            for o in rows:
                out[str(o["id"])] = parse_order(o)
            if len(rows) < 500:
                break
            until = min(_ts(o["submitted_at"]) for o in rows)
        return sorted(out.values(), key=lambda o: (o.submitted_at or datetime.min.replace(tzinfo=NY)))

    def get_order_by_client_id(self, client_order_id: str) -> OrderInfo | None:
        try:
            return parse_order(self._call("get_order_by_client_id",
                                          lambda: self.client.get_order_by_client_id(client_order_id)))
        except BrokerError as e:
            if e.status_code == 404:
                return None
            raise

    def cancel_order(self, order_id: str) -> None:
        refuse_if_research_only(f"cancel {order_id}")
        self._call("cancel_order", lambda: self.client.cancel_order_by_id(order_id))

    def get_clock(self) -> ClockInfo:
        c = self._call("get_clock", self.client.get_clock)
        return ClockInfo(timestamp=_ts(c["timestamp"]), is_open=bool(c["is_open"]))

    def get_calendar(self, start: date, end: date) -> list[SessionInfo]:
        from alpaca.trading.requests import GetCalendarRequest

        rows = self._call("get_calendar", lambda: self.client.get_calendar(GetCalendarRequest(start=start, end=end)))
        out = []
        for r in rows:
            d = date.fromisoformat(r["date"])
            o = datetime.combine(d, datetime.strptime(r["open"], "%H:%M").time(), NY)
            c = datetime.combine(d, datetime.strptime(r["close"], "%H:%M").time(), NY)
            out.append(SessionInfo(d, o, c))
        return out

    def get_assets(self, symbols: list[str]) -> dict[str, AssetInfo]:
        if self._assets is None:
            from alpaca.trading.enums import AssetClass, AssetStatus
            from alpaca.trading.requests import GetAssetsRequest

            rows = self._call("get_all_assets", lambda: self.client.get_all_assets(
                GetAssetsRequest(status=AssetStatus.ACTIVE, asset_class=AssetClass.US_EQUITY)))
            self._assets = {a["symbol"]: AssetInfo(a["symbol"], bool(a.get("tradable")),
                                                   bool(a.get("fractionable")), a.get("name") or "",
                                                   a.get("status", "active")) for a in rows}
        return {s: self._assets[s] for s in symbols if s in self._assets}

    def raw_assets(self) -> list[dict]:
        """All active US-equity asset records (raw dicts; used by the live universe builder)."""
        from alpaca.trading.enums import AssetClass, AssetStatus
        from alpaca.trading.requests import GetAssetsRequest

        rows = self._call("get_all_assets", lambda: self.client.get_all_assets(
            GetAssetsRequest(status=AssetStatus.ACTIVE, asset_class=AssetClass.US_EQUITY)))
        return list(rows)
