"""backtest/tlh.py: each tax rule on hand-computed examples (no network)."""
from __future__ import annotations

import pandas as pd
import pytest

from alpha_bot.backtest.tlh import (
    NO_TLH,
    Market,
    Sleeve,
    TaxRates,
    TLHConfig,
    _Book,
    money_weighted_return,
    simulate,
    term_of,
    year_tax,
)

R = TaxRates()            # 24% ordinary / 15% LT / no state
T = pd.Timestamp


def market(prices: dict[str, list[float]], start="2020-01-02", divs: dict[str, dict[int, float]] | None = None,
           freq="B") -> Market:
    n = len(next(iter(prices.values())))
    idx = pd.date_range(start, periods=n, freq=freq)
    c = pd.DataFrame(prices, index=idx, dtype=float)
    dv = pd.DataFrame(0.0, index=idx, columns=c.columns)
    for t, m in (divs or {}).items():
        for i, a in m.items():
            dv.iloc[i, dv.columns.get_loc(t)] = a
    return Market(open=c.copy(), close=c, div=dv)


def book(m: Market, sleeves, cfg=NO_TLH, law=None, slip=0.0) -> _Book:
    return _Book(sleeves, cfg, law, R, slip, m)


# ------------------------------------------------------------------ pure tax arithmetic
def test_holding_period_more_than_one_year():
    assert term_of("equity", T("2020-01-02"), T("2021-01-02")) == "ST"
    assert term_of("equity", T("2020-01-02"), T("2021-01-03")) == "LT"
    assert term_of("collectible", T("2020-01-02"), T("2021-01-04")) == "COLL"


def test_three_thousand_offset_and_carryforward_with_character():
    y1 = year_tax(-10_000, 0, 0, 0, 0, 0, 0, R)
    assert y1.tax == pytest.approx(-3000 * 0.24)
    assert (y1.carry_st, y1.carry_lt) == (pytest.approx(7000), 0)
    y2 = year_tax(0, 5000, 0, 0, 0, y1.carry_st, y1.carry_lt, R)       # 7k ST carry vs 5k LT gain
    assert y2.tax == pytest.approx(-2000 * 0.24) and y2.carry_st == pytest.approx(0)
    y3 = year_tax(0, -8000, 0, 0, 0, 0, 0, R)                           # LT loss: offset then LT carry
    assert y3.carry_lt == pytest.approx(5000) and y3.carry_st == 0
    y4 = year_tax(-1000, -8000, 0, 0, 0, 0, 0, R)                       # ST used first against the $3k
    assert y4.carry_st == pytest.approx(0) and y4.carry_lt == pytest.approx(6000)


def test_netting_short_against_long():
    assert year_tax(-4000, 10_000, 0, 0, 0, 0, 0, R).tax == pytest.approx(6000 * 0.15)
    assert year_tax(10_000, -4000, 0, 0, 0, 0, 0, R).tax == pytest.approx(6000 * 0.24)
    assert year_tax(5000, 5000, 0, 0, 0, 0, 0, R).tax == pytest.approx(5000 * 0.24 + 5000 * 0.15)


def test_income_state_and_collectibles():
    assert year_tax(0, 0, 0, 100, 1000, 0, 0, R).tax == pytest.approx(24 + 150)
    rs = TaxRates(state=0.05)
    assert year_tax(0, 0, 0, 100, 1000, 0, 0, rs).tax == pytest.approx(24 + 150 + 0.05 * 1100)
    assert year_tax(0, 0, 10_000, 0, 0, 0, 0, R).tax == pytest.approx(2400)          # min(28%, 24%)
    assert year_tax(0, 0, 10_000, 0, 0, 0, 0, TaxRates(ordinary=0.35)).tax == pytest.approx(2800)
    # an LT loss offsets the 28% gain first
    assert year_tax(0, -4000, 10_000, 0, 0, 0, 0, TaxRates(ordinary=0.35)).tax == pytest.approx(6000 * 0.28)


# ------------------------------------------------------------------ wash sales (book level)
def _setup(law=None, tickers=("A",)):
    m = market({t: [100.0] * 400 for t in tickers})
    b = book(m, [Sleeve("S", tuple(tickers))], law=law)
    b.cash = 1e6
    return b, m.close.index


def test_wash_after_sale_defers_loss_into_replacement():
    b, idx = _setup()
    b.buy("A", 1000, 100, idx[0])
    b.sell_sleeve("S", 900, {"A": 90}, idx[5])           # loss 100
    b.buy("A", 920, 92, idx[15])                         # 10 sessions later: inside 30 days
    rec = b.realized[0]
    assert rec.disallowed == pytest.approx(100) and rec.gain == pytest.approx(0)
    lot = b.lots["A"][0]
    assert lot.basis == pytest.approx(1020) and lot.used
    assert lot.acquired == idx[15] - (idx[5] - idx[0])   # holding period tacked


def test_wash_window_edges_and_partial():
    b, idx = _setup()
    b.buy("A", 1000, 100, idx[0])
    b.sell_sleeve("S", 900, {"A": 90}, idx[0])
    b.buy("A", 450, 90, idx[0] + pd.Timedelta(days=30))  # day 30: inside; half the shares
    assert b.realized[0].disallowed == pytest.approx(50)
    b2, idx = _setup()
    b2.buy("A", 1000, 100, idx[0])
    b2.sell_sleeve("S", 900, {"A": 90}, idx[0])
    b2.buy("A", 900, 90, idx[0] + pd.Timedelta(days=31))  # day 31: outside
    assert b2.realized[0].disallowed == 0 and b2.realized[0].gain == pytest.approx(-100)


def test_wash_shares_bought_before_the_sale():
    b, idx = _setup()
    b.buy("A", 1000, 100, idx[0])                        # 10 sh @100
    b.buy("A", 950, 95, idx[30])                         # 10 sh @95, 42 days later
    b.cfg = TLHConfig(lot_method="HIFO")
    b.sell_sleeve("S", 900, {"A": 90}, idx[40])          # HIFO sells the @100 lot: loss 100
    assert b.realized[0].basis == pytest.approx(1000)
    assert b.realized[0].disallowed == pytest.approx(100)
    assert b.lots["A"][0].basis == pytest.approx(1050)


def test_substitute_different_index_vs_substantially_identical():
    b, idx = _setup(tickers=("A", "B"))
    b.buy("A", 1000, 100, idx[0])
    b.sell_sleeve("S", 900, {"A": 90, "B": 100}, idx[5])
    b.buy("B", 900, 100, idx[5])
    assert b.realized[0].gain == pytest.approx(-100)     # different index: loss allowed
    b, idx = _setup(law={"A": "sp500", "B": "sp500"}, tickers=("A", "B"))
    b.buy("A", 1000, 100, idx[0])
    b.sell_sleeve("S", 900, {"A": 90, "B": 100}, idx[5])
    b.buy("B", 1000, 100, idx[5])                        # same index (IRS reading): washed
    assert b.realized[0].disallowed == pytest.approx(100)


def test_hifo_vs_fifo_lot_choice():
    for method, basis in (("HIFO", 1200), ("FIFO", 1000)):
        b, idx = _setup()
        b.cfg = TLHConfig(lot_method=method)
        b.buy("A", 1000, 100, idx[0])
        b.buy("A", 1200, 120, idx[60])
        b.sell_sleeve("S", 1100, {"A": 110}, idx[300])
        assert b.realized[0].basis == pytest.approx(basis)


# ------------------------------------------------------------------ full simulations
def test_buy_and_hold_liquidation_vs_step_up_and_costs():
    m = market({"A": [100.0] * 5 + [150.0] * 300})
    r = simulate(m, [Sleeve("S", ("A",))], initial=100_000, slippage_bps=0)
    assert r.wealth_held == pytest.approx(150_000)
    assert r.wealth_liquidated == pytest.approx(150_000 - 50_000 * 0.15)   # held > 1 year: LT
    r5 = simulate(m, [Sleeve("S", ("A",))], initial=100_000, slippage_bps=5)
    assert r5.wealth_held == pytest.approx(150_000 / 1.0005)
    assert r5.costs > 0


def test_dividend_tax_paid_in_april():
    m = market({"A": [100.0] * 400}, divs={"A": {50: 1.0}})
    r = simulate(m, [Sleeve("S", ("A",), qualified=1.0)], initial=100_000, slippage_bps=0)
    tax = 1000 * 0.15
    assert r.years[0].tax == pytest.approx(tax)
    eq = r.equity
    day = eq.index[eq.index >= T("2021-04-15")][0]
    assert eq.loc[day] - eq.shift(1).loc[day] == pytest.approx(-tax)


def test_harvest_triggers_swaps_and_beats_no_harvest():
    a = [100.0] * 5 + [88.0] * 60 + [110.0] * 400
    b = [100.0] * 5 + [88.5] * 60 + [110.0] * 400
    m = market({"A": a, "B": b})
    sl = [Sleeve("S", ("A", "B"))]
    base = simulate(m, sl, initial=100_000, slippage_bps=5)
    tlh = simulate(m, sl, cfg=TLHConfig(threshold=0.05), initial=100_000, slippage_bps=5)
    assert base.harvests == 0 and tlh.harvests == 1
    assert tlh.harvested_loss == pytest.approx(100_000 / 1.0005 * 0.12, rel=0.01)
    assert tlh.holdings_end["B"] > 0.99 * sum(tlh.holdings_end.values())   # (the April refund went into A)
    assert tlh.disallowed == 0
    assert tlh.wealth_held > base.wealth_held                    # step-up: the harvested tax saving is kept
    none = simulate(m, sl, cfg=TLHConfig(threshold=0.15), initial=100_000, slippage_bps=5)
    assert none.harvests == 0


def test_harvest_with_identical_law_group_is_washed():
    a = [100.0] * 5 + [88.0] * 60 + [110.0] * 400
    m = market({"A": a, "B": a})
    sl = [Sleeve("S", ("A", "B"))]
    law = {"A": "x", "B": "x"}
    # the bot believes A and B differ, the IRS doesn't: the loss is disallowed into B's basis
    bad = simulate(m, sl, cfg=TLHConfig(policy_groups={}), law_groups=law, initial=100_000, slippage_bps=0)
    # (each harvest washes, so the "loss" reappears in the replacement and is harvested again: ping-pong)
    assert bad.harvests >= 1 and bad.disallowed == pytest.approx(bad.harvested_loss)
    assert bad.wealth_held == pytest.approx(110_000)          # nothing gained: no deduction ever allowed
    # the bot respects the IRS grouping: there's no substitute, so no harvest
    ok = simulate(m, sl, cfg=TLHConfig(), law_groups=law, initial=100_000, slippage_bps=0)
    assert ok.harvests == 0


def test_contributions_go_to_unblocked_ticker_and_irr():
    a = [100.0] * 5 + [88.0] * 40 + [90.0] * 200
    m = market({"A": a, "B": a})
    r = simulate(m, [Sleeve("S", ("A", "B"))], cfg=TLHConfig(), initial=10_000, monthly=1000, slippage_bps=0)
    assert r.disallowed == 0                        # new money never bought back A inside 30 days
    flat = simulate(market({"A": [100.0] * 300}), [Sleeve("S", ("A",))], initial=10_000, monthly=1000,
                    slippage_bps=0)
    assert len(flat.contributions) > 10
    assert money_weighted_return(flat.contributions, flat.wealth_held, flat.equity.index[-1]) == pytest.approx(
        0.0, abs=1e-6)


def test_section_1256_marked_60_40_at_year_end():
    m = market({"D": [100.0] * 3 + [120.0] * 300})
    r = simulate(m, [Sleeve("S", ("D",), kind="sec1256")], initial=100_000, slippage_bps=0)
    y0 = [x for x in r.realized if x.date.year == 2020]
    assert sum(x.gain for x in y0 if x.term == "LT") == pytest.approx(20_000 * 0.6)
    assert sum(x.gain for x in y0 if x.term == "ST") == pytest.approx(20_000 * 0.4)


def test_cash_accrual_is_ordinary_income():
    m = market({"C": [100.0 + 0.01 * i for i in range(300)]})
    r = simulate(m, [Sleeve("S", ("C",), kind="cash")], initial=100_000, slippage_bps=0)
    y = r.years[0]
    assert y.income_ordinary > 0 and y.income_qualified == 0 and abs(y.st) < 1e-6 and abs(y.lt) < 1e-6
