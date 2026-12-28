"""Alpaca **paper** broker adapter (`ExecutionBroker`).

- Paper only: the constructor raises `LiveBrokerRefused` unless `settings.mode` is paper. Going
  live needs Jeff's sign-off (CLAUDE.md §3–4) and a deliberate code change here.
- Every client is created with `raw_data=True`, and responses are parsed here. That sidesteps
  alpaca-py 0.44 model-validation crashes such as the unknown `TXSE` exchange enum in
  `get_all_assets`.
- Transient failures (network errors, timeouts, 429, 5xx) are retried with jittered exponential backoff (a 429
  waits at least until the `Retry-After` / `X-RateLimit-Reset` header, capped at 60 s) and then raised as
  `BrokerError`. Order submission is safe to retry because every order carries a deterministic
  `client_order_id`: after ANY failed POST we look the id up first (GET /v2/orders:by_client_order_id), so an
  order that exists resolves to that order whatever the error text says. The (undocumented) duplicate-id
  text is only a fallback when the lookup misses.
- Pacing (`RequestPacer`): every trading-API request (GETs included: clock, account, positions, order lookups,
  and the POSTs) waits for a slot in a rolling 60 s window of `pace_per_min` (default 170) requests, under
  Alpaca's 200/min per account (research/topics/broker-alpaca-live.md). alpaca-py's own silent 429 retry
  (3 × a fixed 3 s, invisible to the pacer) is turned off on the clients built here, so every attempt is paced.
- `get_cash_flows` (deposits / withdrawals / cash journals, for the live circuit breaker) is the one call made
  through the client's generic `get` (alpaca-py's trading client has no activities method); it is read-only, uses
  the same `_call` retries and pacing, and is strict: see its docstring. `get_fees` (activity type ``FEE``, the
  regulatory fees, for the live shadow's "fees > 2x model" rule) reads the same endpoint the same strict way.
- Research lock: with `ALPHA_BOT_RESEARCH_ONLY=1` (always set by the research runner and research-run.yml)
  `submit_order` and `cancel_order` raise `ResearchOnlyRefused` before touching the client.
"""
from __future__ import annotations

import math
import os
import random
import time
from collections import deque
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from alpha_bot.config import Settings, TradingMode, load_settings
from alpha_bot.core.types import Account, OrderRequest, Position
from alpha_bot.execution.base import (
    AssetInfo,
    BrokerError,
    CashFlow,
    ClockInfo,
    DuplicateClientOrderId,
    FeeCharge,
    OrderInfo,
    SessionInfo,
)

NY = ZoneInfo("America/New_York")
T = TypeVar("T")
ORDERS_PAGE = 500     # Alpaca's max `limit` for GET /v2/orders
CASH_FLOW_TYPES = ("CSD", "CSW", "JNLC")    # account activities: cash deposit, cash withdrawal, cash journal
FEE_TYPES = ("FEE",)    # account activities: fees (SEC / TAF / CAT pass-throughs; Alpaca's fee schedule rev. 2026-12-11
# aggregates each fee type per day and account). The live row shape is not verified from this repository: the parse
# is strict and any surprise makes the fees UNKNOWN (never a measured 0). Re-verify on the first live statement.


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


def _rate_limit_wait(e: Exception, now: Callable[[], float] = time.time) -> float | None:
    """Seconds a 429 response asks us to wait (`Retry-After`, else `X-RateLimit-Reset` epoch), capped at 60."""
    headers = getattr(getattr(e, "response", None), "headers", None)
    if not headers:
        return None
    try:
        if headers.get("Retry-After") is not None:
            return min(max(float(headers["Retry-After"]), 0.0), 60.0)
        if headers.get("X-RateLimit-Reset") is not None:
            return min(max(float(headers["X-RateLimit-Reset"]) - now(), 0.0), 60.0)
    except (TypeError, ValueError):
        return None
    return None


class RequestPacer:
    """Client-side rate limit: at most `max_calls` requests in any rolling `per_s` window. `acquire()` blocks
    (via `sleep`) until a slot is free. Works with a no-op `sleep` too (virtual time: the slot is booked at the
    time it would have been free), so it never spins."""

    def __init__(self, max_calls: int = 170, per_s: float = 60.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        if max_calls < 1:
            raise ValueError("max_calls must be >= 1")
        self.max_calls, self.per_s, self._clock, self._sleep = max_calls, per_s, clock, sleep
        self._t: deque[float] = deque()
        self.calls = 0
        self.waited_s = 0.0

    def acquire(self) -> float:
        now = self._clock()
        while self._t and now - self._t[0] >= self.per_s:
            self._t.popleft()
        wait = 0.0
        if len(self._t) >= self.max_calls:
            wait = max(self._t[0] + self.per_s - now, 0.0)
            if wait > 1e-9:
                self._sleep(wait)
                self.waited_s += wait
            self._t.popleft()
            now = max(self._clock(), now + wait)
        self._t.append(now)
        self.calls += 1
        return wait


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


def parse_cash_flow(r: dict) -> CashFlow | None:
    """One ``/v2/account/activities`` row → `CashFlow`; None for a row that is not an executed CSD / CSW / JNLC.
    Strict (the endpoint's live shape is not verified from this repository): a cash row without an id, an ISO
    date or a finite amount, or whose sign contradicts its type, raises `BrokerError`."""
    kind = str(r.get("activity_type") or "").upper()
    if kind not in CASH_FLOW_TYPES or r.get("status") not in (None, "", "executed"):
        return None
    try:
        day, amount = date.fromisoformat(str(r["date"])[:10]), float(r["net_amount"])
    except (KeyError, TypeError, ValueError) as e:
        raise BrokerError(f"account activity {r.get('id')!r} ({kind}): unreadable date / net_amount ({e})") from e
    if not r.get("id") or not math.isfinite(amount):
        raise BrokerError(f"account activity {r.get('id')!r} ({kind}): no id or a non-finite amount")
    if (kind == "CSD" and amount < 0) or (kind == "CSW" and amount > 0):
        raise BrokerError(f"account activity {r['id']!r}: {kind} with net_amount {amount} (sign contradicts type)")
    return CashFlow(str(r["id"]), day, amount, kind) if amount else None


def parse_fee(r: dict) -> FeeCharge | None:
    """One ``/v2/account/activities`` row → `FeeCharge` (amount charged > 0); None for a row that is not an executed
    ``FEE``. Strict, as `parse_cash_flow`: a fee row without an id, an ISO date or a finite amount raises."""
    if str(r.get("activity_type") or "").upper() not in FEE_TYPES or r.get("status") not in (None, "", "executed"):
        return None
    try:
        day, amount = date.fromisoformat(str(r["date"])[:10]), float(r["net_amount"])
    except (KeyError, TypeError, ValueError) as e:
        raise BrokerError(f"account activity {r.get('id')!r} (FEE): unreadable date / net_amount ({e})") from e
    if not r.get("id") or not math.isfinite(amount):
        raise BrokerError(f"account activity {r.get('id')!r} (FEE): no id or a non-finite amount")
    return FeeCharge(str(r["id"]), day, -amount, str(r.get("description") or "")[:120]) if amount else None


class AlpacaBroker:
    paper = True
    ACTIVITIES_PAGE = 100        # Alpaca's max `page_size` for GET /v2/account/activities
    ACTIVITIES_MAX_PAGES = 20

    def __init__(self, settings: Settings | None = None, client: Any | None = None, retries: int = 3,
                 backoff_s: float = 2.0, sleep: Callable[[float], None] = time.sleep,
                 pace_per_min: int | None = 170, clock: Callable[[], float] = time.monotonic,
                 rng: random.Random | None = None) -> None:
        s = settings or load_settings()
        self._check_mode(s)
        if client is None:
            client = self._make_client(s)
        self.client = client
        self.retries = retries
        self.backoff_s = backoff_s
        self._sleep = sleep
        self._rng = rng or random.Random()
        self.pacer = RequestPacer(pace_per_min, 60.0, clock, sleep) if pace_per_min else None
        self._assets: dict[str, AssetInfo] | None = None

    def _check_mode(self, s: Settings) -> None:
        if s.mode is not TradingMode.PAPER:
            raise LiveBrokerRefused("AlpacaBroker is paper-only; the live account uses execution/alpaca_live.py.")

    @staticmethod
    def _make_client(s: Settings) -> Any:
        from alpaca.trading.client import TradingClient
        if not s.api_key or not s.secret_key:
            raise BrokerError("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY")
        client = TradingClient(s.api_key, s.secret_key, paper=True, raw_data=True)
        if hasattr(client, "_retry"):
            client._retry = 0     # alpaca-py's own 429 retry bypasses the pacer; ours (jittered) replaces it
        return client

    # ------------------------------------------------------------ plumbing
    def _paced(self, fn: Callable[[], T]) -> T:
        """One HTTP request, after waiting for a pacing slot."""
        if self.pacer is not None:
            self.pacer.acquire()
        return fn()

    def _backoff(self, attempt: int, e: Exception | None = None) -> float:
        """Jittered exponential backoff (×0.5–1.5); a 429 waits at least what its headers ask."""
        d = self.backoff_s * (2 ** attempt) * self._rng.uniform(0.5, 1.5)
        if e is not None and _status_code(e) == 429:
            d = max(d, _rate_limit_wait(e) or 0.0)
        return d

    def _call(self, what: str, fn: Callable[[], T]) -> T:
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                return self._paced(fn)
            except Exception as e:  # noqa: BLE001 - classify and re-raise as BrokerError
                last = e
                if not _is_transient(e) or attempt == self.retries:
                    break
                self._sleep(self._backoff(attempt, e))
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
        # `market_value` is null for a position the broker can't mark (delisted / halted): None, never a crash or 0
        return {p["symbol"]: Position(p["symbol"], float(p["qty"]), _f(p.get("market_value"))) for p in rows}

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
            o = self._paced(lambda: self.client.submit_order(req))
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
                    self._sleep(self._backoff(attempt, e))
                    try:
                        try:
                            existing = self.get_order_by_client_id(cid)
                        except BrokerError as e3:
                            if e3.status_code is None:  # the look-up's network error (audit F3): transient
                                e = e3
                                continue
                            raise
                        if existing is not None:
                            return existing.id
                        return str(self._paced(lambda: self.client.submit_order(req))["id"])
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
        while True:   # page backwards (max ORDERS_PAGE per request)
            req = GetOrdersRequest(status=QueryOrderStatus(status), limit=ORDERS_PAGE, after=after, until=until,
                                   direction=Sort.DESC, nested=False)
            rows = self._call("get_orders", lambda r=req: self.client.get_orders(r))
            new = 0
            for o in rows:
                oid = str(o["id"])
                new += oid not in out
                out[oid] = parse_order(o)
            stamps = [t for t in (_ts(o.get("submitted_at")) for o in rows) if t is not None]
            if len(rows) < ORDERS_PAGE or not stamps:
                break
            oldest = min(stamps)
            # Coverage audit F2: the next page normally ends 1 µs AFTER the oldest timestamp seen, so orders
            # sharing that timestamp that didn't fit are re-read whether Alpaca's `until` is exclusive or inclusive
            # (overlap, de-duplicated by id above). A page with no new id means a full page sits on one timestamp:
            # step to `until = oldest` once (moves past it if `until` is exclusive), and stop if that doesn't help
            # either. Only orders beyond a full page on ONE timestamp can be missed (today: < 20 orders per run).
            if new == 0:
                if until == oldest:
                    break
                until = oldest
            else:
                until = oldest + timedelta(microseconds=1)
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

    def _activities(self, types: tuple[str, ...], after: date, parse: Callable[[dict], Any]) -> list:
        """Rows of GET /v2/account/activities of `types` dated on or after `after`, parsed by `parse` (None =
        skipped). Read-only; strict: an HTTP error, a body that is not a list of objects, a row `parse` refuses or
        more than `ACTIVITIES_MAX_PAGES` pages raises `BrokerError`."""
        base = {"activity_types": ",".join(types), "after": str(after - timedelta(days=2)),
                "direction": "desc", "page_size": self.ACTIVITIES_PAGE}
        out: dict[str, Any] = {}
        token: str | None = None
        for _ in range(self.ACTIVITIES_MAX_PAGES):
            q = {**base, **({"page_token": token} if token else {})}
            rows = self._call("get_account_activities", lambda q=q: self.client.get("/account/activities", q))
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise BrokerError(f"get_account_activities: unexpected response {str(rows)[:120]!r}")
            for r in rows:
                f = parse(r)
                if f is not None and f.day >= after:
                    out[f.id] = f
            if len(rows) < self.ACTIVITIES_PAGE:
                return list(out.values())
            token = str(rows[-1].get("id") or "")
            if not token:
                raise BrokerError("get_account_activities: a full page whose last row has no id (can't page on)")
        raise BrokerError(f"get_account_activities: more than {self.ACTIVITIES_MAX_PAGES} pages")

    def get_fees(self, after: date) -> list[FeeCharge]:
        """Fees the broker charged (activity type ``FEE``) dated on or after `after`. Read-only; raises
        `BrokerError` on any failure or surprise (the live engine then records the fees as unknown)."""
        return self._activities(FEE_TYPES, after, parse_fee)

    def get_cash_flows(self, after: date) -> list[CashFlow]:
        """Deposits, withdrawals and cash journals dated on or after `after` (GET /v2/account/activities, types
        CSD / CSW / JNLC; asked two days wider and filtered here, since whether the API's `after` includes its
        own date is not verified). Read-only. Any failure or surprise (HTTP error, a body that is not a list of
        objects, an unreadable cash row, more than `ACTIVITIES_MAX_PAGES` pages) raises `BrokerError`, so the only
        caller (the live circuit breaker) nets nothing and behaves as it did before this method existed."""
        return self._activities(CASH_FLOW_TYPES, after, parse_cash_flow)

    def raw_assets(self) -> list[dict]:
        """All active US-equity asset records (raw dicts; used by the live universe builder)."""
        from alpaca.trading.enums import AssetClass, AssetStatus
        from alpaca.trading.requests import GetAssetsRequest

        rows = self._call("get_all_assets", lambda: self.client.get_all_assets(
            GetAssetsRequest(status=AssetStatus.ACTIVE, asset_class=AssetClass.US_EQUITY)))
        return list(rows)
