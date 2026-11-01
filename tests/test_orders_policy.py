"""Protective order policy (execution/orders_policy.py): collars, tick rounding, fill model."""
import math

import pytest

from alpha_bot.core.types import Side
from alpha_bot.execution.orders_policy import (
    COLLAR_DEFAULT,
    MARKET,
    OrderPolicy,
    limit_price,
    pre_open_action,
    simulate_fill,
    tick_size,
    to_order_spec,
)


def test_limit_prices_are_collared_and_rounded_inside_the_collar():
    assert limit_price(Side.BUY, 400.0, 0.03) == pytest.approx(412.0)
    assert limit_price(Side.SELL, 400.0, 0.03) == pytest.approx(388.0)
    # 123.457 * 1.02 = 125.92614 -> buy rounds down; 123.457 * 0.98 = 120.98786 -> sell rounds up
    assert limit_price(Side.BUY, 123.457, 0.02) == pytest.approx(125.92)
    assert limit_price(Side.SELL, 123.457, 0.02) == pytest.approx(120.99)
    assert tick_size(0.5) == 0.0001 and tick_size(5.0) == 0.01
    assert limit_price(Side.BUY, 0.5, 0.03) == pytest.approx(0.515)


def test_limit_price_rejects_bad_reference():
    for bad in (0.0, -1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            limit_price(Side.BUY, bad, 0.03)


def test_policy_validation():
    with pytest.raises(ValueError):
        OrderPolicy("stop")
    with pytest.raises(ValueError):
        OrderPolicy("collar", 0.0)
    with pytest.raises(ValueError):
        OrderPolicy("collar", 0.03, max_retries=-1)
    with pytest.raises(ValueError):
        OrderPolicy("collar", 0.03, gap_skip_pct=0.9)


def test_to_order_spec_market_vs_collar():
    m = to_order_spec("SPY", Side.SELL, 10, "opg", 400.0, MARKET)
    assert m.order_type == "market" and m.limit_price is None and m.time_in_force == "opg"
    c = to_order_spec("SPY", Side.SELL, 0.5, "day", 400.0, COLLAR_DEFAULT, leg="f")
    assert c.order_type == "limit" and c.limit_price < 400.0 and c.leg == "f" and c.time_in_force == "day"
    with pytest.raises(ValueError):
        to_order_spec("SPY", Side.BUY, 0, "opg", 400.0, MARKET)


def test_market_fills_at_open_with_slippage_against_us():
    buy = to_order_spec("SPY", Side.BUY, 1, "opg", 100.0, MARKET)
    sell = to_order_spec("SPY", Side.SELL, 1, "opg", 100.0, MARKET)
    assert simulate_fill(buy, 80.0, 101.0, 79.0, 5.0) == pytest.approx(80.0 * 1.0005)
    assert simulate_fill(sell, 80.0, 101.0, 79.0, 5.0) == pytest.approx(80.0 * 0.9995)
    assert simulate_fill(buy, float("nan"), 1, 1) is None


def test_opg_limit_sell_skips_a_crashed_open_but_fills_a_normal_one():
    pol = OrderPolicy("collar", 0.03)
    sell = to_order_spec("SPY", Side.SELL, 3, "opg", 100.0, pol)          # limit 97
    assert simulate_fill(sell, 80.0, 100.0, 80.0) is None                  # flash crash: no fill
    assert simulate_fill(sell, 99.5, 100.0, 99.0) == pytest.approx(99.5 * 0.9995)
    # slippage never pushes a sell below its limit
    near = to_order_spec("SPY", Side.SELL, 3, "opg", 100.0, OrderPolicy("collar", 0.03))
    assert simulate_fill(near, 97.01, 98.0, 96.0, 50.0) == pytest.approx(97.0)


def test_day_limit_fills_at_limit_when_the_session_trades_back():
    pol = OrderPolicy("collar", 0.03)
    sell = to_order_spec("SPY", Side.SELL, 0.4, "day", 100.0, pol, leg="f")
    assert simulate_fill(sell, 80.0, 100.0, 80.0) == pytest.approx(97.0)   # recovered intraday
    assert simulate_fill(sell, 80.0, 90.0, 79.0) is None                    # never got back to 97
    buy = to_order_spec("SPY", Side.BUY, 0.4, "day", 100.0, pol, leg="f")  # limit 103
    assert simulate_fill(buy, 110.0, 112.0, 102.0) == pytest.approx(103.0)
    assert simulate_fill(buy, 110.0, 112.0, 105.0) is None


def test_pre_open_gap_skip():
    pol = OrderPolicy("collar", 0.03, gap_skip_pct=0.05)
    assert pre_open_action(100.0, 94.0, pol) == "skip"
    assert pre_open_action(100.0, 97.0, pol) == "submit"
    assert pre_open_action(100.0, None, pol) == "submit"
    assert pre_open_action(100.0, 50.0, COLLAR_DEFAULT) == "submit"       # no threshold configured
    assert not math.isnan(limit_price(Side.SELL, 100.0, 0.49))
