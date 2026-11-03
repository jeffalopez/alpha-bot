"""Post-open spread guard (close review 2026-11-02): a wide IEX quote no longer makes the pass pay its ask.

On Mon 2026-11-02 the 10:15 ET pass priced its marketable limits off the free IEX-only quote (10–3,100 bps wide on
mid/small caps); 41 fills came in > 25 bps worse than the IEX mid, 13 at the displayed ask. Now a fresh two-sided
quote wider than `live.SPREAD_GUARD` (50 bps) with a fresh last trade caps a normal pass's buy at that trade
× (1 + `SPREAD_GUARD_CAP`) (a sell: at least trade × (1 − cap)). Everything else is unchanged: tight quotes, a
failed trade fetch (today's limit), the original collar (still binds), the gap skip, and the sell-only passes
(kill-switch flatten / raise_cash keep their usual limits). The reference used is in telemetry (``price_ref``).
"""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from test_engine_budget_parity import OCT20, OCT21
from test_execution import world  # noqa: F401 - pytest fixture re-used
from test_postopen_paper_opg import AM, NY, PO, _auction, _flags, _paper, _po_orders
from test_postopen_sell_only import FLAT_COLLAR, _flatten_morning, _held

from alpha_bot.core.types import Side
from alpha_bot.execution import telemetry
from alpha_bot.execution.live import SPREAD_GUARD, SPREAD_GUARD_CAP, spread_guard
from alpha_bot.execution.orders_policy import OrderPolicy, limit_price
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import plan_postopen_legs, postopen_limit

FRESH, STALE = "2026-11-02T15:15:01Z", "2026-11-02T14:29:00Z"
OPEN = datetime(2026, 11, 2, 9, 30, tzinfo=NY)


# ====================================================================== pure pieces
def test_spread_guard_reference_rules():
    tight = {"quote_bid": 99.8, "quote_ask": 100.2, "quote_ts": FRESH, "last": 100.0, "last_ts": FRESH}  # 40 bps
    assert spread_guard(tight, OPEN) == (None, "mid")
    wide = {"quote_bid": 95.0, "quote_ask": 105.0, "quote_ts": FRESH}                # 1,000 bps
    g, ref = spread_guard({**wide, "last": 101.0, "last_ts": FRESH}, OPEN)
    assert ref == "guard_last" and g == {Side.BUY: limit_price(Side.BUY, 101.0, SPREAD_GUARD_CAP),
                                         Side.SELL: limit_price(Side.SELL, 101.0, SPREAD_GUARD_CAP)}
    g, _ = spread_guard({**wide, "last": 110.0, "last_ts": FRESH}, OPEN)           # a trade beyond the ask
    assert g[Side.BUY] == limit_price(Side.BUY, 105.0, SPREAD_GUARD_CAP)           # ... is clamped to it
    assert spread_guard({**wide, "last": 101.0, "last_ts": STALE}, OPEN) == (None, "wide_no_trade")
    assert spread_guard(wide, OPEN) == (None, "wide_no_trade")                     # trade fetch failed: today's
    assert spread_guard({"quote_bid": 0.0, "quote_ask": 101.0, "quote_ts": FRESH, "last": 100.0,
                         "last_ts": FRESH}, OPEN) == (None, "last")                # one-sided quote
    assert spread_guard(None, OPEN) == (None, "prior_close")
    assert spread_guard({"quote_bid": "x"}, OPEN) == (None, "prior_close")
    assert SPREAD_GUARD == 0.005 and SPREAD_GUARD_CAP == 0.0025


def test_plan_postopen_legs_applies_the_guard_inside_the_collar():
    pol, rcfg = OrderPolicy("collar", 0.02), RebalanceConfig(order_style="day")
    prices = {"A": 100.0, "B": 50.0}
    kw = dict(policy=pol, rcfg=rcfg, symbols={"A", "B"}, ref_prices={"A": 100.0, "B": 50.0})
    base = {o.symbol: s.limit_price for o, s in plan_postopen_legs({"A": 0.4, "B": 0.4}, {}, prices, 1e5, 1e5,
                                                                   **kw).legs}
    assert base == {"A": limit_price(Side.BUY, 100.0, 0.02), "B": limit_price(Side.BUY, 50.0, 0.02)}
    got = {o.symbol: s.limit_price for o, s in plan_postopen_legs(
        {"A": 0.4, "B": 0.4}, {}, prices, 1e5, 1e5, guard_prices={"A": 100.25, "B": 60.0}, **kw).legs}
    assert got["A"] == 100.25                                       # the guard is tighter: it wins
    assert got["B"] == base["B"]                                    # a guard above the collar: the collar binds
    sells = plan_postopen_legs({}, {"A": 100.0}, prices, 1e5, 0.0, policy=pol, rcfg=rcfg, symbols=set(),
                               sell_symbols={"A"}, ref_prices={"A": 100.0}, guard_prices={"A": 99.75})
    assert [s.limit_price for _, s in sells.legs] == [99.75]        # a sell gets at least the guard
    # the original collar vs the prior close and the gap skip are unchanged by the guard
    assert postopen_limit(Side.BUY, 100.0, 102.5, 0.02)[0] is None


# ====================================================================== the engine on a FakeBroker
def _wide(sim, wide: dict[str, float], trades: dict[str, float] | None = None, fail_trades: bool = False):
    """Quotes: tight (±1 bp) except `wide` (symbol → full spread); last trades at `trades` (default: the price)."""
    calls = []

    def latest_quotes(syms, **_kw):
        ts = sim.broker.now.astimezone(UTC).isoformat()
        out = {}
        for s in syms:
            p = sim.broker.prices.get(s)
            h = wide.get(s, 0.0002) / 2
            out[s] = {"bid": p * (1 - h), "ask": p * (1 + h), "ts": ts}
        return out

    def latest_trades(syms, **_kw):
        calls.append(sorted(syms))
        if fail_trades:
            raise RuntimeError("trades endpoint down")
        ts = sim.broker.now.astimezone(UTC).isoformat()
        return {s: {"price": (trades or {}).get(s, sim.broker.prices[s]), "ts": ts} for s in syms}

    sim.data.latest_quotes, sim.data.latest_trades = latest_quotes, latest_trades
    return calls


def _rows(tmp_path):
    return {r["symbol"]: r for r in telemetry.load(tmp_path / "reports")["orders"].values()
            if r.get("phase") == "postopen"}


def test_wide_spread_buy_uses_the_guarded_price_tight_ones_unchanged(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    calls = _wide(sim, {"BBB": 0.03})                                  # BBB: a 300 bps IEX quote
    px = dict(sim.broker.prices)
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    assert calls == [["BBB"]]                                          # last trades only for the wide quote
    lim = {o.symbol: o.limit_price for o in _po_orders(sim, Side.BUY)}
    prior = sim.close_of(sim.prev_session(OCT20))
    assert lim["BBB"] == limit_price(Side.BUY, px["BBB"], SPREAD_GUARD_CAP)
    for s in ("AAA", "SPY"):                                           # tight: the pre-guard limit exactly
        assert lim[s] == min(limit_price(Side.BUY, px[s], 0.02), limit_price(Side.BUY, prior[s], 0.02))
    refs = {s: r["price_ref"] for s, r in _rows(tmp_path).items()}
    assert refs == {"AAA": "mid", "BBB": "guard_last", "SPY": "mid"}
    assert rep["postopen_prices"]["BBB"]["guard_buy"] == lim["BBB"]
    assert sim.state()["pending"]["orders"][next(c for c in sim.state()["pending"]["orders"]
                                                 if c.endswith("BBB-bp"))]["price_ref"] == "guard_last"


def test_trade_fetch_failure_falls_back_to_todays_limit(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    _wide(sim, {"BBB": 0.03}, fail_trades=True)
    px = dict(sim.broker.prices)
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok"
    bbb = next(o for o in _po_orders(sim, Side.BUY) if o.symbol == "BBB")
    prior = sim.close_of(sim.prev_session(OCT20))
    assert bbb.limit_price == min(limit_price(Side.BUY, px["BBB"], 0.02), limit_price(Side.BUY, prior["BBB"], 0.02))
    assert _rows(tmp_path)["BBB"]["price_ref"] == "wide_no_trade"
    assert any("last trades unavailable" in n for n in rep["notes"])


def test_a_guarded_buy_that_does_not_fill_is_left_for_the_repair_as_today(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    px = dict(sim.broker.prices)
    _wide(sim, {"BBB": 0.03}, trades={"BBB": px["BBB"] * 0.99})       # the last trade 1% below: limit not marketable
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok" and not rep["alerts"], rep["alerts"]
    bbb = next(o for o in _po_orders(sim, Side.BUY) if o.symbol == "BBB")
    assert bbb.limit_price < px["BBB"] and sim.broker.get_order_by_client_id(bbb.client_order_id).status != "filled"
    assert sim.state()["last_target"]["postopen"]["status"] == "submitted"
    assert len(_po_orders(sim)) == 3
    sim.run(OCT20, PO)                                                 # a rerun sends nothing more (no retry storm)
    assert len(_po_orders(sim)) == 3
    for o in sim.broker.orders.values():                               # Alpaca expires the day limit at the close
        if o.get("client_order_id") == bbb.client_order_id:
            o["status"] = "expired"
    sim.broker.set_close(sim.close_of(OCT20))
    rep = sim.run(OCT21, AM)                                           # carried to the next morning's repair
    assert rep["status"] == "ok" and rep["trade_reason"] == "repair", (rep["trade_reason"], rep["checks"])
    assert "BBB" in {o["symbol"] for o in rep["orders"]}
    assert not _flags(tmp_path)


def test_flatten_sells_ignore_the_guard(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _held(world, tmp_path)
    _flatten_morning(sim, monkeypatch)
    _wide(sim, {s: 0.03 for s in ("AAA", "BBB", "SPY")})
    px = dict(sim.broker.prices)
    held = dict(sim.broker.qty)
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok" and rep["postopen_sell_only"] == "kill_switch_flatten"
    prior = sim.close_of(OCT20)
    sells = {o.symbol: o for o in _po_orders(sim, Side.SELL)}
    assert {s: o.qty for s, o in sells.items()} == pytest.approx(held)
    for s, o in sells.items():                                         # the usual flatten limit, not the guard
        assert o.limit_price == max(limit_price(Side.SELL, px[s], FLAT_COLLAR),
                                    limit_price(Side.SELL, prior[s], FLAT_COLLAR))
        assert o.limit_price < limit_price(Side.SELL, px[s], SPREAD_GUARD_CAP)
    assert not sim.broker.qty                                          # all sold
    assert {r["price_ref"] for r in _rows(tmp_path).values()} == {"guard_last_unguarded_kill_switch_flatten"}
    assert all(v["guard_sell"] is None for v in rep["postopen_prices"].values())


def test_raise_cash_sells_ignore_the_guard(world, tmp_path):  # noqa: F811
    sim = _held(world, tmp_path)
    sim.broker.cash = -0.01 * sim.broker.equity()                     # an overdraft: a raise_cash morning
    n = len(sim.broker.submitted)
    rep = sim.run(OCT21, AM)
    assert rep["trade_reason"] == "raise_cash"
    cure = {o.symbol: o.qty for o in sim.broker.submitted[n:]}
    sim.broker.opg_expire = True
    _auction(sim, OCT21)
    _wide(sim, {s: 0.03 for s in cure})
    px = dict(sim.broker.prices)
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok" and rep["postopen_sell_only"] == "raise_cash"
    prior = sim.close_of(OCT20)
    sells = _po_orders(sim, Side.SELL)
    assert {o.symbol: o.qty for o in sells} == cure and sim.broker.cash >= 0
    for o in sells:
        assert o.limit_price == max(limit_price(Side.SELL, px[o.symbol], 0.02),
                                    limit_price(Side.SELL, prior[o.symbol], 0.02))
