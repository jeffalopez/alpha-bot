"""FakeBroker's Alpaca-paper-like fill model (`PaperFillModel`), used by the first-week rehearsal
(tests/test_rehearsal_week.py). What it models comes from research/audit/2026-11_data_broker_ops_audit.md:
OPG fills at the opening quote (buys at the ask, sells at the bid), ~10% random partial auction fills with the
remainder canceled 30 s after the open, collared limits, fractional OPG rejected, optionally fractional `day`
orders rejected before the open, and (existing option) buying-power reservation at the limit."""
from __future__ import annotations

from datetime import datetime, time

import pytest

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.fake import NY, FakeBroker, PaperFillModel

MON = datetime(2026, 11, 2, 7, 50, tzinfo=NY)
OPEN = datetime(2026, 11, 2, 9, 30, tzinfo=NY)


def _broker(**kw) -> FakeBroker:
    return FakeBroker(cash=100_000.0, prices={"SPY": 100.0, "QQQ": 50.0}, positions={"QQQ": 100.0}, now=MON, **kw)


def test_default_behaviour_is_unchanged_without_a_model():
    b = _broker()
    b.submit_order(OrderRequest("SPY", 10, Side.BUY, "opg", "a", "limit", 102.0))
    b.submit_order(OrderRequest("QQQ", 10, Side.SELL, "opg", "b"))
    b.now = OPEN
    b.fill_at_open({"SPY": 100.0, "QQQ": 50.0})
    assert [(o["status"], o["filled_avg_price"]) for o in b.orders.values()] == [("filled", 100.0), ("filled", 50.0)]
    assert b.cash == pytest.approx(100_000.0 - 1000.0 + 500.0)


def test_opening_quote_fills_buys_at_the_ask_and_sells_at_the_bid():
    b = _broker(fill_model=PaperFillModel(spread_bps=10.0, partial_prob=0.0))
    b.submit_order(OrderRequest("SPY", 10, Side.BUY, "opg", "a", "limit", 102.0))
    b.submit_order(OrderRequest("QQQ", 10, Side.SELL, "opg", "b", "limit", 49.0))
    b.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "c", "limit", 102.0))
    b.advance(OPEN)
    b.fill_at_open({"SPY": 100.0, "QQQ": 50.0})
    fills = {o["client_order_id"]: o for o in b.orders.values()}
    assert fills["a"]["filled_avg_price"] == pytest.approx(100.05)       # ask = open + half the spread
    assert fills["b"]["filled_avg_price"] == pytest.approx(49.975)       # bid
    assert fills["c"]["filled_avg_price"] == pytest.approx(100.05)       # day limit, marketable at the open
    assert all(o["status"] == "filled" for o in fills.values())


def test_collar_is_checked_against_the_quote_not_the_open():
    """Open exactly at the limit: the ask is above it, so the auction limit is not marketable (canceled)."""
    b = _broker(fill_model=PaperFillModel(spread_bps=10.0, partial_prob=0.0))
    b.submit_order(OrderRequest("SPY", 10, Side.BUY, "opg", "a", "limit", 102.0))
    b.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "f", "limit", 102.0))
    b.advance(OPEN)
    b.fill_at_open({"SPY": 102.0}, lows={"SPY": 101.0})
    o = {x["client_order_id"]: x for x in b.orders.values()}
    assert o["a"]["status"] == "canceled" and o["a"]["filled_qty"] == 0
    assert o["f"]["status"] == "filled" and o["f"]["filled_avg_price"] == 102.0   # day limit later at the limit


def test_random_partials_are_seeded_and_the_remainder_is_canceled_30s_after_the_open():
    def run(seed):
        b = _broker(fill_model=PaperFillModel(partial_prob=0.5, seed=seed))
        for i in range(40):
            b.submit_order(OrderRequest("SPY", 10, Side.BUY, "opg", f"o{i}", "limit", 102.0))
        b.advance(OPEN)
        b.fill_at_open({"SPY": 100.0})
        return b

    b = run(7)
    part = [o for o in b.orders.values() if o["filled_qty"] < o["qty"]]
    assert 5 <= len(part) <= 35 and all(0 < o["filled_qty"] < o["qty"] for o in part)
    assert all(o["status"] == "partially_filled" for o in part)
    # the remainder is still working (and reserved) until 30 s after the open, then canceled
    b.advance(datetime.combine(OPEN.date(), time(9, 30, 29), NY))
    assert b.get_order_by_client_id(part[0]["client_order_id"]).status == "partially_filled"
    b.advance(datetime.combine(OPEN.date(), time(9, 30, 30), NY))
    assert {b.get_order_by_client_id(o["client_order_id"]).status for o in part} == {"canceled"}
    assert b.qty["SPY"] == pytest.approx(sum(o["filled_qty"] for o in b.orders.values()))
    # reproducible with the seed, different with another seed
    assert [o["filled_qty"] for o in run(7).orders.values()] == [o["filled_qty"] for o in b.orders.values()]
    assert [o["filled_qty"] for o in run(8).orders.values()] != [o["filled_qty"] for o in b.orders.values()]


def test_partial_is_never_a_zero_fill_and_one_share_orders_fill_whole():
    b = _broker(fill_model=PaperFillModel(partial_prob=1.0, partial_range=(0.01, 0.02)))
    b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "one", "limit", 102.0))
    b.submit_order(OrderRequest("SPY", 5, Side.BUY, "opg", "five", "limit", 102.0))
    b.advance(OPEN)
    b.fill_at_open({"SPY": 100.0})
    o = {x["client_order_id"]: x for x in b.orders.values()}
    assert o["one"]["filled_qty"] == 1 and o["one"]["status"] == "filled"
    assert o["five"]["filled_qty"] == 1 and o["five"]["status"] == "partially_filled"


def test_fractional_opg_is_rejected_and_premarket_fractional_day_optionally():
    b = _broker(fill_model=PaperFillModel(reject_premarket_fractional_day=True))
    with pytest.raises(BrokerError) as ei:
        b.submit_order(OrderRequest("SPY", 1.5, Side.BUY, "opg", "x", "limit", 102.0))
    assert ei.value.status_code == 422
    with pytest.raises(BrokerError):
        b.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "y", "limit", 102.0))
    b.submit_order(OrderRequest("SPY", 2, Side.BUY, "opg", "z", "limit", 102.0))        # whole shares are fine
    b.advance(datetime(2026, 11, 2, 10, 0, tzinfo=NY))
    b.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "y2", "limit", 102.0))    # accepted in hours
    # without the option the pre-market fractional day order is accepted (the audit's expectation)
    _broker(fill_model=PaperFillModel()).submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "y", "limit", 102.0))


def test_multiplier_1_reserves_at_the_limit_and_quote_fills_never_overdraw_cash():
    b = FakeBroker(cash=10_000.0, prices={"SPY": 100.0}, now=MON, margin_multiplier=1,
                   fill_model=PaperFillModel(spread_bps=20.0, partial_prob=0.0))
    b.submit_order(OrderRequest("SPY", 98, Side.BUY, "opg", "a", "limit", 102.0))       # reserves 9,996
    with pytest.raises(BrokerError):
        b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "b", "limit", 102.0))
    b.advance(OPEN)
    b.fill_at_open({"SPY": 101.8})                                                     # ask 101.90 < limit
    assert b.cash >= 0 and b.orders["o1"]["filled_avg_price"] == pytest.approx(101.8 * 1.001)


def test_a_partially_filled_order_reserves_its_remainder_until_canceled():
    b = FakeBroker(cash=10_000.0, prices={"SPY": 100.0}, now=MON, margin_multiplier=1,
                   fill_model=PaperFillModel(partial_prob=1.0, partial_range=(0.5, 0.5), spread_bps=0.0))
    b.submit_order(OrderRequest("SPY", 90, Side.BUY, "opg", "a", "limit", 100.0))
    b.advance(OPEN)
    b.fill_at_open({"SPY": 100.0})
    assert b.order_buying_power() == pytest.approx(10_000 - 45 * 100 - 45 * 100)
    b.advance(datetime.combine(OPEN.date(), time(9, 31), NY))
    assert b.order_buying_power() == pytest.approx(10_000 - 45 * 100)
