"""In-memory `ExecutionBroker` and `LiveDataSource` for offline tests and failure drills.

`FakeBroker` keeps cash, positions, and orders. `fill_at_open()` plays the opening auction:
open orders fill at the given prices, optionally partially (`partial={sym: fraction}`) or
rejected (`reject={sym}`). `fill_auction(prices, tif)` fills only the open orders with that TIF (the
day-trade lab: ``cls`` at the close, ``opg`` at the open). `early_closes={date: time}` shortens sessions
in the calendar (half-days). Limit orders (collared legs) fill by `orders_policy.simulate_fill`
with zero slippage: an ``opg`` limit that isn't marketable at the open is canceled unfilled, a
``day`` limit fills at its limit if the session's `highs`/`lows` reach it, else expires.
`fail` injects failures: {"method_name": [exc, exc, ...]} pops one
exception per call to that method.
`margin_multiplier` (optional) models Alpaca's buying-power reservation: order buying power =
cash × multiplier − what open buy orders reserve (qty left × limit price, or × the last price for market
orders); a buy that would reserve more is rejected (403 "insufficient buying power"). Unfilled sells add
nothing. None (default) = no model (`Account.order_buying_power` is None).

`opg_expire` (optional; False = off): Alpaca PAPER's OPG expiry as measured on Mon 2026-11-02 (research/topics/
broker-alpaca-live.md: 229 of 238 OPG limit orders expired unfilled, most with the open inside the limit): an
``opg`` limit order (any ``opg`` order with `opg_expire_market`) ends ``expired`` unfilled at the auction, for
every order (True), with a seeded probability (float), or for a set of symbols. `fill_day_on_submit`: a ``day``
order submitted during the session fills at once at `prices` when marketable (paper fills a marketable limit
in seconds), else it stays open until `fill_at_open(..., tif="day")`.

`cls_expire` (optional; False = off): Alpaca PAPER's closing "auction" as seen on 2026-11-02 (market CLS buys
expired at the close with nothing filled): ``cls`` orders of the symbols (True = all) end ``expired`` unfilled; with
the model on, a partial CLS fill (`partial`) of another symbol ends ``expired`` too (IWM: 78 of 106).

`fill_model=PaperFillModel(...)` (optional) replaces the zero-cost open fill with Alpaca PAPER's simulator as
documented in research/audit/2026-11_data_broker_ops_audit.md (staff forum + docs, grade C/B):
- auction (``opg``) and at-the-open (``day``) fills happen at the opening QUOTE: buys at the ask, sells at the
  bid (open × (1 ± spread/2)); a limit is marketable when that quote is inside it, and then fills at the
  quote (price improvement), never at the limit; an ``opg`` limit that isn't marketable is canceled;
- ``opg`` orders get a random partial fill with probability `partial_prob` (seeded, reproducible): the
  order shows ``partially_filled`` and the remainder is canceled `cancel_after_open_s` (30 s) after the open
  (`advance` / any later read past that time settles it);
- optionally (`reject_premarket_fractional_day`) a fractional ``day`` order submitted before the open is
  rejected (the one order-type assumption the audit could not verify before 2026-11-02).
Fractional ``opg``/``cls`` orders are always rejected (Alpaca's rule, model or not). None (default) = the
original behaviour, unchanged.

`api=ApiModel(...)` (optional; None = off, the default) models Alpaca's trading API at the request level: every
broker call costs a seeded latency of virtual time (advances `now`; `elapsed_s` / `monotonic()` count it and
`sleep(s)` adds to it, so a client can pace and back off in virtual time), and a call that would make more than
`limit_per_min` calls in the rolling 60 s answers HTTP 429 (not executed, not counted). `api_log` records every
call (t, method, status). `lose_response={"submit_order": [exc, ...]}` (any mode) executes the call and then
raises: the ambiguous "the POST landed but the response was lost" failure. `FakeTradingClient(fb)` exposes a
FakeBroker as an alpaca-py raw-data `TradingClient`, so the real `AlpacaBroker` (pacing, retries, idempotent
submit) can be driven end to end against it.
"""
from __future__ import annotations

import itertools
import math
import random
from collections import deque
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.core.types import Account, OrderRequest, Position, Side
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
from alpha_bot.execution.orders_policy import OrderSpec, simulate_fill

NY = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class PaperFillModel:
    """Alpaca paper-like fill options for `FakeBroker` (see the module docstring). Defaults: a 2 bp quoted
    spread, 10% random partial auction fills, remainder canceled 30 s after the open."""
    spread_bps: float = 2.0                          # full quoted spread at the open (half on each side)
    spread_by_symbol: tuple[tuple[str, float], ...] = ()   # per-symbol overrides, e.g. (("IWM", 3.0),)
    partial_prob: float = 0.10
    partial_range: tuple[float, float] = (0.2, 0.9)  # filled fraction of a partial fill
    seed: int = 0
    cancel_after_open_s: float = 30.0
    reject_premarket_fractional_day: bool = False

    def spread(self, symbol: str) -> float:
        return dict(self.spread_by_symbol).get(symbol, self.spread_bps) / 1e4


@dataclass(frozen=True)
class ApiModel:
    """Request-level trading-API model for `FakeBroker` (see the module docstring). Alpaca: 200 requests/min per
    account (research/topics/broker-alpaca-live.md); measured paper latency from the Mac ~85 ms warm."""
    limit_per_min: int = 200
    latency_s: tuple[float, float] = (0.15, 0.40)
    seed: int = 0
    exempt: tuple[str, ...] = ()        # methods outside the limit (Alpaca's /v2/clock has its own 1000/min)


def weekday_sessions(start: date, end: date, holidays: set[date] | None = None) -> list[date]:
    holidays = holidays or set()
    return [d.date() for d in pd.bdate_range(start, end) if d.date() not in holidays]


class FakeBroker:
    paper = True

    def __init__(self, cash: float = 100_000.0, positions: dict[str, float] | None = None,
                 prices: dict[str, float] | None = None, now: datetime | None = None,
                 assets: dict[str, AssetInfo] | None = None, holidays: set[date] | None = None,
                 early_closes: dict[date, time] | None = None, margin_multiplier: float | None = None,
                 fill_model: PaperFillModel | None = None, api: ApiModel | None = None,
                 opg_expire: bool | float | set[str] | frozenset[str] = False, opg_expire_market: bool = False,
                 fill_day_on_submit: bool = False, opg_expire_seed: int = 0,
                 cls_expire: bool | set[str] | frozenset[str] = False, account_number: str | None = None) -> None:
        self.cash = cash
        self.account_number = account_number   # the slot's pinned paper account (None: unpinned)
        self.api = api
        self._api_rng = random.Random(api.seed) if api is not None else None
        self._api_window: deque[float] = deque()
        self.api_log: list[tuple[float, str, int]] = []
        self.elapsed_s = 0.0
        self.lose_response: dict[str, list[Exception]] = {}
        self.fill_model = fill_model
        self._rng = random.Random(fill_model.seed) if fill_model is not None else None
        self.margin_multiplier = margin_multiplier
        self.qty: dict[str, float] = dict(positions or {})
        self.prices: dict[str, float] = dict(prices or {})
        self.now = now or datetime(2026, 11, 2, 9, 0, tzinfo=NY)
        self.assets = assets
        self.holidays = holidays or set()
        self.early_closes = dict(early_closes or {})
        self.orders: dict[str, dict] = {}
        self.fail: dict[str, list[Exception]] = {}
        self.submitted: list[OrderRequest] = []
        self.cash_flows: list[CashFlow] = []    # deposits / withdrawals (`transfer`)
        self.fees: list[FeeCharge] = []         # fee activities (`charge_fee`); paper charges none
        self.last_equity: float | None = None
        self._ids = itertools.count(1)
        self.opg_expire, self.opg_expire_market = opg_expire, opg_expire_market
        self._expire_rng = random.Random(opg_expire_seed)
        self.fill_day_on_submit = fill_day_on_submit
        self.cls_expire = cls_expire

    # -------------------------------------------------------------- helpers
    def _maybe_fail(self, name: str) -> None:
        self._api_call(name)
        q = self.fail.get(name)
        if q:
            raise q.pop(0)

    def sleep(self, seconds: float) -> None:
        """Virtual sleep: advances `now` and `elapsed_s`."""
        if seconds > 0:
            self.elapsed_s += seconds
            self.now = self.now + timedelta(seconds=seconds)

    def monotonic(self) -> float:
        return self.elapsed_s

    def _api_call(self, name: str) -> None:
        m = self.api
        if m is None:
            return
        assert self._api_rng is not None
        self.sleep(self._api_rng.uniform(*m.latency_s))
        t = self.elapsed_s
        if name not in m.exempt:
            while self._api_window and t - self._api_window[0] >= 60.0:
                self._api_window.popleft()
            if len(self._api_window) >= m.limit_per_min:
                self.api_log.append((t, name, 429))
                raise BrokerError('{"code":42910000,"message":"rate limit exceeded"}', 429)
            self._api_window.append(t)
        self.api_log.append((t, name, 200))

    def max_calls_per_window(self, window_s: float = 60.0, exclude: tuple[str, ...] = ()) -> int:
        """Most successful calls in any rolling `window_s` of `api_log` (pacing checks)."""
        ts = [t for t, n, c in self.api_log if c == 200 and n not in exclude]
        best, j = 0, 0
        for i, t in enumerate(ts):
            while t - ts[j] >= window_s:
                j += 1
            best = max(best, i - j + 1)
        return best

    def _settle(self) -> None:
        """Paper model: cancel the remainder of partially filled auction orders once their cancel time passed."""
        if self.fill_model is None:
            return
        for o in self.orders.values():
            if o["status"] == "partially_filled" and o.get("cancel_at") is not None and self.now >= o["cancel_at"]:
                o["status"] = "canceled"

    def advance(self, now: datetime) -> None:
        """Move the fake clock (settles paper partial fills whose remainder is due to be canceled)."""
        self.now = now
        self._settle()

    def equity(self) -> float:
        return self.cash + sum(q * self.prices.get(s, 0.0) for s, q in self.qty.items())

    def _reservation(self, side: str, qty: float, symbol: str, limit_price: float | None) -> float:
        if side != "buy":
            return 0.0
        return qty * (limit_price if limit_price is not None else self.prices.get(symbol, 0.0))

    def order_buying_power(self) -> float | None:
        if self.margin_multiplier is None:
            return None
        held = sum(self._reservation(o["side"], o["qty"] - o["filled_qty"], o["symbol"], o.get("limit_price"))
                   for o in self.orders.values() if o["status"] in ("new", "accepted", "partially_filled"))
        return max(self.cash, 0.0) * self.margin_multiplier - held

    def _info(self, o: dict) -> OrderInfo:
        return OrderInfo(o["id"], o["client_order_id"], o["symbol"], o["side"], o["qty"], o["filled_qty"],
                         o["filled_avg_price"], o["status"], o["tif"], o["submitted_at"],
                         o.get("order_type", "market"), o.get("limit_price"), o.get("filled_at"))

    def _opg_expires(self, o: dict) -> bool:
        """`opg_expire` model (Alpaca PAPER, probe 2026-11-02: 229 of 238 OPG limit orders expired unfilled, most
        with the open inside the limit): True / a probability (seeded) / a set of symbols; limit orders only unless
        `opg_expire_market`."""
        v = self.opg_expire
        if o["tif"] != "opg" or v is False or v is None:
            return False
        if o.get("order_type") != "limit" and not self.opg_expire_market:
            return False
        if isinstance(v, (set, frozenset)):
            return o["symbol"] in v
        if v is True:
            return True
        return self._expire_rng.random() < float(v)

    def _cls_expires(self, o: dict) -> bool:
        """`cls_expire` model (Alpaca PAPER, 2026-11-02: the labs' market CLS buys expired at the close, QQQ 0/43,
        TLT 0/365; IWM after 78 of 106 = use `partial`): True or a set of symbols."""
        v = self.cls_expire
        if o["tif"] != "cls" or not v:
            return False
        return v is True or o["symbol"] in v

    def _fill_now(self, o: dict) -> None:
        """`fill_day_on_submit`: a ``day`` order sent while the market is open trades at once at the current price
        (`prices`) when marketable (a limit at or through it), else it stays open."""
        s, px = o["symbol"], self.prices.get(o["symbol"])
        if px is None or px <= 0:
            return
        buy = o["side"] == "buy"
        lim = o.get("limit_price") if o.get("order_type") == "limit" else None
        if lim is not None and ((buy and px > lim) or (not buy and px < lim)):
            return
        sign = 1 if buy else -1
        self.qty[s] = self.qty.get(s, 0.0) + sign * o["qty"]
        if abs(self.qty[s]) < 1e-12:
            del self.qty[s]
        self.cash -= sign * o["qty"] * px
        o.update(filled_qty=o["qty"], filled_avg_price=px, status="filled", filled_at=self.now.astimezone(UTC))

    def fill_at_open(self, open_prices: dict[str, float], partial: dict[str, float] | None = None,
                     reject: set[str] | None = None, highs: dict[str, float] | None = None,
                     lows: dict[str, float] | None = None, tif: str | None = None) -> None:
        """Execute every open order (only those with time-in-force `tif`, if given) at `open_prices` (the
        opening auction), then cancel leftovers.

        Limit orders: `simulate_fill` on (open, high, low) with zero slippage; `highs`/`lows` default
        to the open (no intraday range). Unfilled limits end ``canceled`` (opg) or ``expired`` (day).
        """
        partial, reject, highs, lows = partial or {}, reject or set(), highs or {}, lows or {}
        if self.fill_model is not None:
            self._paper_fill(open_prices, partial, reject, highs, lows, tif)
            return
        for o in self.orders.values():
            if o["status"] not in ("new", "accepted") or tif is not None and o["tif"] != tif:
                continue
            if self._opg_expires(o) or self._cls_expires(o):    # Alpaca paper (2026-11-02): no real auctions
                o["status"] = "expired"
                continue
            s = o["symbol"]
            if s in reject or s not in open_prices:
                o["status"] = "rejected" if s in reject else "canceled"
                continue
            q = o["qty"] * partial.get(s, 1.0)
            px = open_prices[s]
            if o.get("order_type") == "limit":
                spec = OrderSpec(s, Side(o["side"]), o["qty"], o["tif"], "limit", o["limit_price"], px)
                fp = simulate_fill(spec, px, highs.get(s, px), lows.get(s, px), slippage_bps=0.0)
                if fp is None:
                    o["status"] = "canceled" if o["tif"] == "opg" else "expired"
                    continue
                px = fp
            sign = 1 if o["side"] == "buy" else -1
            self.qty[s] = self.qty.get(s, 0.0) + sign * q
            if abs(self.qty[s]) < 1e-12:
                del self.qty[s]
            self.cash -= sign * q * px
            rest = "expired" if o["tif"] == "cls" and self.cls_expire else "canceled"   # paper: partial CLS → expired
            o.update(filled_qty=q, filled_avg_price=px, status="filled" if q >= o["qty"] - 1e-12 else rest,
                     filled_at=self.now.astimezone(UTC))
        self.prices.update(open_prices)

    def _paper_fill(self, open_prices: dict[str, float], partial: dict[str, float], reject: set[str],
                    highs: dict[str, float], lows: dict[str, float], tif: str | None) -> None:
        """`fill_at_open` under `PaperFillModel`: opening-quote fills, random auction partials, late cancel."""
        m = self.fill_model
        assert m is not None and self._rng is not None
        local = self.now.astimezone(NY)
        open_at = datetime.combine(local.date(), time(9, 30), NY)
        for o in self.orders.values():
            if o["status"] not in ("new", "accepted") or tif is not None and o["tif"] != tif:
                continue
            if self._opg_expires(o):             # Alpaca paper (2026-11-02): the OPG limit expires unfilled
                o["status"] = "expired"
                continue
            s = o["symbol"]
            if s in reject or s not in open_prices:
                o["status"] = "rejected" if s in reject else "canceled"
                continue
            buy = o["side"] == "buy"
            px_open = open_prices[s]
            quote = px_open * (1 + m.spread(s) / 2) if buy else px_open * (1 - m.spread(s) / 2)
            lim = o.get("limit_price") if o.get("order_type") == "limit" else None
            if lim is None or (buy and quote <= lim) or (not buy and quote >= lim):
                px = quote
            elif o["tif"] == "opg":
                o["status"] = "canceled"
                continue
            else:                      # day limit not marketable at the open: fills at the limit if reached
                reached = (buy and lows.get(s, px_open) <= lim) or (not buy and highs.get(s, px_open) >= lim)
                if not reached:
                    o["status"] = "expired"
                    continue
                px = lim
            qty = o["qty"]
            frac = partial.get(s)
            whole = qty == int(qty)
            if frac is None and o["tif"] == "opg" and qty >= 2 and self._rng.random() < m.partial_prob:
                frac = self._rng.uniform(*m.partial_range)
            q = qty if frac is None else (math.floor(qty * frac) if whole else math.floor(qty * frac * 1e6) / 1e6)
            if frac is not None and q <= 0:
                q = 1.0 if whole and qty >= 1 else qty
            sign = 1 if buy else -1
            self.qty[s] = self.qty.get(s, 0.0) + sign * q
            if abs(self.qty[s]) < 1e-12:
                del self.qty[s]
            self.cash -= sign * q * px
            full = q >= qty - 1e-12
            o.update(filled_qty=float(q), filled_avg_price=px, filled_at=open_at.astimezone(UTC),
                     status="filled" if full else ("partially_filled" if o["tif"] == "opg" else "canceled"),
                     cancel_at=None if full else open_at + timedelta(seconds=m.cancel_after_open_s))
        self.prices.update(open_prices)
        self._settle()

    def fill_auction(self, prices: dict[str, float], tif: str, partial: dict[str, float] | None = None,
                     reject: set[str] | None = None) -> None:
        """Fill the open `tif` orders (``cls`` / ``opg`` / ``day``) at `prices`; other orders stay open."""
        self.fill_at_open(prices, partial=partial, reject=reject, tif=tif)

    def set_close(self, prices: dict[str, float]) -> None:
        self._settle()
        self.prices.update(prices)
        self.last_equity = self.equity()

    # -------------------------------------------------------------- Broker
    def get_account(self) -> Account:
        self._maybe_fail("get_account")
        eq = self.equity()
        return Account(equity=eq, cash=self.cash, buying_power=max(self.cash, 0.0),
                       last_equity=self.last_equity if self.last_equity is not None else eq,
                       order_buying_power=self.order_buying_power(), account_number=self.account_number)

    def get_positions(self) -> dict[str, Position]:
        self._maybe_fail("get_positions")
        return {s: Position(s, q, q * self.prices.get(s, 0.0)) for s, q in self.qty.items() if abs(q) > 1e-12}

    def submit_order(self, order: OrderRequest) -> str:
        self._maybe_fail("submit_order")
        cid = order.client_order_id or f"auto-{next(self._ids)}"
        if any(o["client_order_id"] == cid for o in self.orders.values()):
            raise DuplicateClientOrderId(f"client_order_id {cid} must be unique", 422)
        if order.time_in_force in ("opg", "cls") and order.qty != int(order.qty):
            raise BrokerError("fractional orders must be day orders", 422)
        if (self.fill_model is not None and self.fill_model.reject_premarket_fractional_day
                and order.time_in_force == "day" and order.qty != int(order.qty) and not self._is_open()):
            raise BrokerError("fractional orders are not accepted outside regular market hours", 422)
        if order.side is Side.SELL and order.qty > self.qty.get(order.symbol, 0.0) + 1e-9:
            raise BrokerError(f"insufficient qty for {order.symbol} (no shorting in the fake)", 403)
        bp = self.order_buying_power()
        need = self._reservation(order.side.value, float(order.qty), order.symbol, order.limit_price)
        if bp is not None and need > bp + 1e-6:
            raise BrokerError(f'{{"code":40310000,"message":"insufficient buying power"}} (needs {need:.2f}, '
                              f"has {bp:.2f})", 403)
        oid = f"o{next(self._ids)}"
        self.orders[oid] = {"id": oid, "client_order_id": cid, "symbol": order.symbol, "side": order.side.value,
                            "qty": float(order.qty), "filled_qty": 0.0, "filled_avg_price": None,
                            "status": "accepted", "tif": order.time_in_force,
                            "submitted_at": self.now.astimezone(UTC), "order_type": order.order_type,
                            "limit_price": order.limit_price}
        self.submitted.append(order)
        if self.fill_day_on_submit and order.time_in_force == "day" and self._is_open():
            self._fill_now(self.orders[oid])
        lost = self.lose_response.get("submit_order")
        if lost:
            raise lost.pop(0)
        return oid

    # -------------------------------------------------------------- ExecutionBroker
    def get_orders(self, after: datetime | None = None, status: str = "all") -> list[OrderInfo]:
        self._maybe_fail("get_orders")
        self._settle()
        out = []
        for o in self.orders.values():
            if after is not None and o["submitted_at"] <= after:
                continue
            info = self._info(o)
            if status == "open" and info.is_terminal or status == "closed" and not info.is_terminal:
                continue
            out.append(info)
        return out

    def get_order_by_client_id(self, client_order_id: str) -> OrderInfo | None:
        self._maybe_fail("get_order_by_client_id")
        self._settle()
        for o in self.orders.values():
            if o["client_order_id"] == client_order_id:
                return self._info(o)
        return None

    def cancel_order(self, order_id: str) -> None:
        self._maybe_fail("cancel_order")
        if self.orders[order_id]["status"] in ("new", "accepted", "partially_filled"):
            self.orders[order_id]["status"] = "canceled"

    def _is_open(self) -> bool:
        local = self.now.astimezone(NY)
        is_session = local.date() in {d for d in weekday_sessions(local.date(), local.date(), self.holidays)}
        close = self.early_closes.get(local.date(), time(16, 0))
        return is_session and time(9, 30) <= local.time() < close

    def get_clock(self) -> ClockInfo:
        self._maybe_fail("get_clock")
        return ClockInfo(self.now, self._is_open())

    def get_calendar(self, start: date, end: date) -> list[SessionInfo]:
        self._maybe_fail("get_calendar")
        return [SessionInfo(d, datetime.combine(d, time(9, 30), NY),
                            datetime.combine(d, self.early_closes.get(d, time(16, 0)), NY))
                for d in weekday_sessions(start, end, self.holidays)]

    def get_assets(self, symbols: list[str]) -> dict[str, AssetInfo]:
        self._maybe_fail("get_assets")
        if self.assets is None:
            return {s: AssetInfo(s, True, True, f"{s} ETF" if s in ("SPY", "BIL", "QQQ") else f"{s} Inc")
                    for s in symbols}
        return {s: self.assets[s] for s in symbols if s in self.assets}

    def transfer(self, amount: float, day: date | None = None, kind: str | None = None) -> CashFlow:
        """A deposit (> 0) or withdrawal (< 0): moves the cash now and records the activity under `day` (default:
        today). The after-close equity (`last_equity`) changes only at the next `set_close`, as at the broker."""
        self.cash += amount
        f = CashFlow(f"{(day or self.now.date()):%Y%m%d}000000000::{len(self.cash_flows) + 1}",
                     day or self.now.date(), float(amount), kind or ("CSD" if amount > 0 else "CSW"))
        self.cash_flows.append(f)
        return f

    def get_cash_flows(self, after: date) -> list[CashFlow]:
        self._maybe_fail("get_cash_flows")
        return [f for f in self.cash_flows if f.day >= after]

    def charge_fee(self, amount: float, day: date | None = None, description: str = "REG/TAF fee") -> FeeCharge:
        """A fee activity (as a live account's SEC / TAF charge): takes the cash and records it under `day`."""
        self.cash -= amount
        f = FeeCharge(f"{(day or self.now.date()):%Y%m%d}000000000::fee{len(self.fees) + 1}", day or self.now.date(),
                      float(amount), description)
        self.fees.append(f)
        return f

    def get_fees(self, after: date) -> list[FeeCharge]:
        self._maybe_fail("get_fees")
        return [f for f in self.fees if f.day >= after]


class FakeLiveBroker(FakeBroker):
    """`FakeBroker` with ``paper = False`` for the live-path drills (tests/test_live_path.py): the account
    configuration records of `execution/alpaca_live.AlpacaLiveBroker`, and its ``L-`` client-id rule."""
    paper = False

    def __init__(self, *args, account_config: dict | None = None, account_record: dict | None = None,
                 **kw) -> None:
        kw.setdefault("margin_multiplier", 1)
        super().__init__(*args, **kw)
        self.account_config = {"max_margin_multiplier": "1", "no_shorting": True, "fractional_trading": True,
                               "suspend_trade": False, **(account_config or {})}
        self.account_record = {"multiplier": "1", "status": "ACTIVE", "shorting_enabled": False,
                               **(account_record or {})}

    def account_configuration(self) -> tuple[dict, dict]:
        self._maybe_fail("get_account_configurations")
        return dict(self.account_config), dict(self.account_record)

    def submit_order(self, order: OrderRequest) -> str:
        if not str(order.client_order_id or "").startswith("L-"):
            raise BrokerError(f"live orders need an 'L-' client id, got {order.client_order_id!r}", 422)
        return super().submit_order(order)


class FakeTradingClient:
    """alpaca-py `TradingClient(raw_data=True)` look-alike over a `FakeBroker` (raw dicts in, raw dicts out), so
    `AlpacaBroker(settings, client=FakeTradingClient(fb), sleep=fb.sleep, clock=fb.monotonic)` runs the real
    adapter (pacing, retries, by-client-id lookups) against the fake, in the fake's virtual time."""

    def __init__(self, fb: FakeBroker) -> None:
        self.fb = fb

    @staticmethod
    def _order(o: OrderInfo) -> dict:
        def iso(d):
            return d.isoformat() if d is not None else None
        return {"id": o.id, "client_order_id": o.client_order_id, "symbol": o.symbol, "side": o.side,
                "qty": str(o.qty), "filled_qty": str(o.filled_qty),
                "filled_avg_price": None if o.filled_avg_price is None else str(o.filled_avg_price),
                "status": o.status, "time_in_force": o.time_in_force, "submitted_at": iso(o.submitted_at),
                "order_type": o.order_type, "limit_price": None if o.limit_price is None else str(o.limit_price),
                "filled_at": iso(o.filled_at)}

    def get_account(self) -> dict:
        a = self.fb.get_account()
        bp = a.order_buying_power if a.order_buying_power is not None else a.cash
        return {"equity": str(a.equity), "cash": str(a.cash), "buying_power": str(bp),
                "non_marginable_buying_power": str(a.buying_power), "last_equity": str(a.last_equity),
                "account_number": a.account_number or "PAFAKE", "status": "ACTIVE"}

    def get_all_positions(self) -> list[dict]:
        return [{"symbol": p.symbol, "qty": str(p.qty), "market_value": str(p.market_value)}
                for p in self.fb.get_positions().values()]

    def submit_order(self, req) -> dict:
        def val(x):
            return getattr(x, "value", x)
        lp = getattr(req, "limit_price", None)
        oid = self.fb.submit_order(OrderRequest(req.symbol, float(req.qty), Side(val(req.side)),
                                                val(req.time_in_force), req.client_order_id,
                                                "limit" if lp is not None else "market", lp))
        return {"id": oid, "client_order_id": req.client_order_id}

    def get_orders(self, req) -> list[dict]:
        status = getattr(req.status, "value", req.status) or "all"
        return [self._order(o) for o in self.fb.get_orders(after=req.after, status=status)]

    def get_order_by_client_id(self, cid: str) -> dict:
        o = self.fb.get_order_by_client_id(cid)
        if o is None:
            raise BrokerError('{"code":40410000,"message":"order not found"}', 404)
        return self._order(o)

    def cancel_order_by_id(self, oid: str) -> None:
        self.fb.cancel_order(oid)

    def get_clock(self) -> dict:
        c = self.fb.get_clock()
        return {"timestamp": c.timestamp.isoformat(), "is_open": c.is_open}

    def get_calendar(self, req) -> list[dict]:
        return [{"date": str(s.date), "open": f"{s.open:%H:%M}", "close": f"{s.close:%H:%M}"}
                for s in self.fb.get_calendar(req.start, req.end)]

    def get_all_assets(self, req) -> list[dict]:
        syms = sorted(set(self.fb.prices) | set(self.fb.qty) | set(self.fb.assets or {}))
        return [{"symbol": a.symbol, "tradable": a.tradable, "fractionable": a.fractionable, "name": a.name,
                 "status": a.status} for a in self.fb.get_assets(syms).values()]


class FakeData:
    """`LiveDataSource` over in-memory bars (symbol → OHLCV frame with session-date index)."""

    def __init__(self, bars: dict[str, pd.DataFrame], corporate_actions: set[str] | None = None,
                 members: list[str] | None = None, splits: list[dict] | None = None) -> None:
        self.bars = bars
        self.ca = corporate_actions or set()
        self.splits = list(splits or [])      # {"symbol", "ex_date", "ratio"} (split_actions)
        self.actions: list[dict] = []          # parse_position_actions rows (position_actions)
        self.split_fail: list[Exception] = []
        self.split_calls: list[tuple] = []
        self.members = members
        self.calls: list[tuple] = []
        self.fail: list[Exception] = []

    def daily_bars(self, symbols, start, end, adjustment="all"):
        self.calls.append(("bars", tuple(sorted(symbols)), start, end, adjustment))
        if self.fail:
            raise self.fail.pop(0)
        out = {}
        for s in symbols:
            df = self.bars.get(s)
            if df is not None:
                part = df.loc[pd.Timestamp(start):pd.Timestamp(end)]
                if not part.empty:
                    out[s] = part
        return out

    def corporate_action_symbols(self, symbols, start, end):
        return set(symbols) & self.ca

    def position_actions(self, symbols, start, end):
        return [dict(a) for a in self.actions if {a["old"], a.get("new")} & set(symbols)]

    def split_actions(self, symbols, start, end):
        self.split_calls.append((tuple(sorted(symbols)), start, end))
        if self.split_fail:
            raise self.split_fail.pop(0)
        return [dict(x) for x in self.splits if x["symbol"] in set(symbols) and start <= x["ex_date"] <= end]

    def universe(self, n, asof, sessions):
        return sorted(self.members or [s for s in self.bars if s != "SPY"])[:n]


def make_bars(closes: dict[str, list[float]] | dict[str, pd.Series], end: date, opens_gap: float = 0.0,
              holidays: set[date] | None = None) -> dict[str, pd.DataFrame]:
    """Synthetic daily bars ending on session `end` (open = previous close × (1 + gap))."""
    out = {}
    for s, c in closes.items():
        c = list(c)
        days = weekday_sessions(end - timedelta(days=3 * len(c) + 10), end, holidays)[-len(c):]
        idx = pd.DatetimeIndex(days)
        close = pd.Series(c, index=idx, dtype=float)
        op = close.shift(1).fillna(close.iloc[0]) * (1 + opens_gap)
        out[s] = pd.DataFrame({"open": op, "high": pd.concat([op, close], axis=1).max(axis=1),
                               "low": pd.concat([op, close], axis=1).min(axis=1), "close": close,
                               "volume": 1e6})
    return out
