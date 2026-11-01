"""backtest/tax.py on hand-computed examples (IRS Pub. 550 rules, 2026 federal law, CA 2025 schedules)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.tax import (
    Buckets,
    Carry,
    ExternalBuy,
    SecurityTax,
    TaxProfile,
    Trade,
    after_tax,
    gain_stats,
    household_tax,
    net_capital,
    run_ledger,
    trades_from_result,
    yearly_buckets,
)
from alpha_bot.backtest.vector import run_vector_backtest

T = pd.Timestamp
SEC = {"SPY": SecurityTax("equity", qualified=1.0), "IVV": SecurityTax("equity", qualified=1.0),
       "GLD": SecurityTax("collectible"), "DBC": SecurityTax("sec1256"), "CASH": SecurityTax("cash", state_exempt=1)}


def gains(led, **flt):
    return [(r["term"], round(r["gain"], 6)) for r in led.realized if all(r[k] == v for k, v in flt.items())]


# ------------------------------------------------------------------ lots and holding period
def test_fifo_vs_hifo_and_terms():
    tr = [Trade(T("2020-01-02"), "SPY", 10, 100.0), Trade(T("2020-06-01"), "SPY", 10, 120.0),
          Trade(T("2021-03-01"), "SPY", -15, 130.0)]
    fifo = run_ledger(tr, securities=SEC, method="FIFO")
    assert gains(fifo) == [("LT", 300.0), ("ST", 50.0)]
    hifo = run_ledger(tr, securities=SEC, method="HIFO")
    assert gains(hifo) == [("ST", 100.0), ("LT", 150.0)]
    assert fifo.holdings()["SPY"] == pytest.approx(5)
    assert fifo.basis()["SPY"] == pytest.approx(600)
    lifo = run_ledger(tr, securities=SEC, method="LIFO")
    assert gains(lifo) == gains(hifo)


def test_mintax_prefers_losses_then_long_term():
    tr = [Trade(T("2020-01-02"), "SPY", 1, 100.0), Trade(T("2021-02-01"), "SPY", 1, 150.0),
          Trade(T("2021-03-01"), "SPY", 1, 125.0), Trade(T("2021-04-01"), "SPY", -2, 130.0)]
    led = run_ledger(tr, securities=SEC, method="MINTAX")
    # lot @150 = −20 ST loss first; then @125 ST gain 5 × 0.40 = 2 vs @100 LT gain 30 × 0.20 = 6 → the ST lot
    assert gains(led) == [("ST", -20.0), ("ST", 5.0)]


def test_holding_period_boundary():
    # bought 2020-01-02: held "more than one year" only if sold after 2021-01-02
    for sold, term in (("2021-01-02", "ST"), ("2021-01-03", "LT")):
        led = run_ledger([Trade(T("2020-01-02"), "SPY", 1, 100.0), Trade(T(sold), "SPY", -1, 110.0)], securities=SEC)
        assert gains(led) == [(term, 10.0)]


def test_oversell_raises():
    with pytest.raises(ValueError):
        run_ledger([Trade(T("2020-01-02"), "SPY", 1, 100.0), Trade(T("2020-02-03"), "SPY", -2, 100.0)],
                   securities=SEC)


# ------------------------------------------------------------------ wash sales
def test_wash_sale_full_replacement_basis_and_tacking():
    tr = [Trade(T("2020-01-02"), "SPY", 10, 100.0), Trade(T("2020-03-02"), "SPY", -10, 80.0),
          Trade(T("2020-03-20"), "SPY", 10, 85.0)]
    led = run_ledger(tr, securities=SEC)
    r = led.realized[0]
    assert r["gain"] == pytest.approx(0.0) and r["disallowed"] == pytest.approx(200.0)
    (lot,) = led.lots["SPY"]
    assert lot.basis == pytest.approx(1050.0)
    assert lot.acquired == T("2020-03-20") - (T("2020-03-02") - T("2020-01-02"))   # 2020-01-20
    led2 = run_ledger(tr + [Trade(T("2020-06-01"), "SPY", -10, 90.0)], securities=SEC)
    assert gains(led2) == [("ST", 0.0), ("ST", -150.0)]   # total = economic −200 + 50


def test_wash_sale_partial_and_window_edges():
    base = [Trade(T("2020-01-02"), "SPY", 10, 100.0), Trade(T("2020-03-02"), "SPY", -10, 80.0)]
    led = run_ledger(base + [Trade(T("2020-04-01"), "SPY", 4, 85.0)], securities=SEC)   # day 30: in window
    assert led.realized[0]["gain"] == pytest.approx(-120.0)
    assert led.realized[0]["disallowed"] == pytest.approx(80.0)
    assert led.lots["SPY"][0].basis == pytest.approx(4 * 85 + 80)
    led = run_ledger(base + [Trade(T("2020-04-02"), "SPY", 4, 85.0)], securities=SEC)   # day 31: outside
    assert led.realized[0]["gain"] == pytest.approx(-200.0)


def test_wash_sale_shares_bought_before_the_sale():
    # bought 10 on Jan 2, 5 more on Feb 20; sell the Jan lot (FIFO) at a loss on Mar 2: the Feb lot replaces 5
    tr = [Trade(T("2020-01-02"), "SPY", 10, 100.0), Trade(T("2020-02-20"), "SPY", 5, 90.0),
          Trade(T("2020-03-02"), "SPY", -10, 80.0)]
    led = run_ledger(tr, securities=SEC)
    assert led.realized[0]["gain"] == pytest.approx(-100.0)
    (lot,) = led.lots["SPY"]
    assert lot.basis == pytest.approx(450 + 100) and lot.used


def test_wash_chain_replacement_used_once():
    tr = [Trade(T("2020-01-02"), "SPY", 1, 100.0), Trade(T("2020-01-10"), "SPY", 1, 100.0),
          Trade(T("2020-02-03"), "SPY", -1, 90.0), Trade(T("2020-02-04"), "SPY", 1, 90.0),
          Trade(T("2020-02-05"), "SPY", -1, 85.0)]
    led = run_ledger(tr, securities=SEC)
    # sale 1 (lot Jan 2, −10) is replaced by the Jan 10 lot (bought ≤ 30 days before, earliest), not the Feb 4 buy.
    # Sale 2 (FIFO: the Jan 10 lot, basis 110, −25) is replaced by the Feb 4 buy, which is still unused.
    assert [round(r["disallowed"], 6) for r in led.realized] == [10.0, 25.0]


def test_substantially_identical_group_and_ira():
    tr = [Trade(T("2020-01-02"), "SPY", 10, 100.0), Trade(T("2020-03-02"), "SPY", -10, 80.0),
          Trade(T("2020-03-03"), "IVV", 20, 40.0)]
    closes = pd.DataFrame({"SPY": [100.0, 80.0, 80.0], "IVV": [50.0, 40.0, 40.0]},
                          index=pd.DatetimeIndex(["2020-01-02", "2020-03-02", "2020-03-03"]))
    alone = run_ledger(tr, closes=closes, securities=SEC)
    assert alone.realized[0]["gain"] == pytest.approx(-200.0)
    grouped = run_ledger(tr, closes=closes, securities=SEC, wash_groups={"SPY": "sp500", "IVV": "sp500"})
    assert grouped.realized[0]["disallowed"] == pytest.approx(200.0)
    assert grouped.lots["IVV"][0].basis == pytest.approx(800 + 200)
    # an IRA buy of $400 of SPY two weeks later replaces 5 of the 10 shares: half the loss is gone for good
    ira = run_ledger(tr[:2], closes=closes, securities=SEC, external_buys=[ExternalBuy(T("2020-03-16"), "SPY", 400.0)])
    assert ira.realized[0]["gain"] == pytest.approx(-100.0)
    assert ira.realized[0]["lost"] == pytest.approx(100.0)


# ------------------------------------------------------------------ special kinds and distributions
def test_section_1256_mark_to_market_60_40():
    idx = pd.DatetimeIndex(["2020-11-02", "2020-12-31", "2021-03-01"])
    closes = pd.DataFrame({"DBC": [100.0, 120.0, 110.0]}, index=idx)
    tr = [Trade(idx[0], "DBC", 10, 100.0), Trade(idx[2], "DBC", -10, 110.0)]
    led = run_ledger(tr, closes=closes, securities=SEC)
    assert gains(led) == [("LT", 120.0), ("ST", 80.0), ("LT", -60.0), ("ST", -40.0)]
    assert not any(r["disallowed"] for r in led.realized)


def test_collectible_term():
    led = run_ledger([Trade(T("2019-01-02"), "GLD", 1, 100.0), Trade(T("2020-06-01"), "GLD", -1, 150.0)],
                     securities=SEC)
    assert gains(led) == [("COLL", 50.0)]
    reg, _ = yearly_buckets(led, SEC)
    assert reg[2020].lt == 50 and reg[2020].coll == 50


def test_distribution_drip_and_cash_accrual():
    idx = pd.DatetimeIndex(["2020-01-02", "2020-03-20", "2020-03-23"])
    closes = pd.DataFrame({"SPY": [100.0, 100.0, 101.0], "CASH": [100.0, 100.1, 100.2]}, index=idx)
    dy = pd.DataFrame({"SPY": [0.0, 0.0, 0.02], "CASH": [0.0, 0.001, 0.0]}, index=idx)
    tr = [Trade(idx[0], "SPY", 10, 100.0), Trade(idx[0], "CASH", 10, 100.0)]
    led = run_ledger(tr, closes=closes, distribution_yields=dy, securities=SEC)
    spy = led.lots["SPY"]
    assert sum(lot.qty for lot in spy) == pytest.approx(10)        # total units unchanged (total-return units)
    assert spy[0].qty == pytest.approx(9.8) and spy[0].basis == pytest.approx(1000)
    assert spy[1].qty == pytest.approx(0.2) and spy[1].basis == pytest.approx(20)   # 2% of 10 × prior close 100
    assert len(led.lots["CASH"]) == 1 and led.lots["CASH"][0].basis == pytest.approx(1001)
    reg, _ = yearly_buckets(led, SEC)
    assert reg[2020].qualified == pytest.approx(20) and reg[2020].ordinary == pytest.approx(1.0)
    assert reg[2020].state_exempt == pytest.approx(1.0)


def test_liquidation():
    idx = pd.DatetimeIndex(["2020-01-02", "2021-06-01"])
    closes = pd.DataFrame({"SPY": [100.0, 150.0]}, index=idx)
    led = run_ledger([Trade(idx[0], "SPY", 2, 100.0)], closes=closes, securities=SEC, liquidate_at=idx[1])
    assert gains(led, liquidation=True) == [("LT", 100.0)]
    _, liq = yearly_buckets(led, SEC)
    assert liq[2021].lt == 100


# ------------------------------------------------------------------ tax law (hand-computed)
def inc_tax(profile, b, carry=None):
    base, _ = household_tax(profile, Buckets())
    w, c = household_tax(profile, b, carry)
    return {k: round(w[k] - base[k], 2) for k in w}, c


def test_federal_ordinary_and_preferential():
    single = TaxProfile("single", 100_000, state="none")
    assert inc_tax(single, Buckets(st=10_000))[0]["federal"] == 2_200.0    # 83.9k → 93.9k, inside 22%
    assert inc_tax(single, Buckets(lt=10_000))[0]["federal"] == 1_500.0
    assert inc_tax(single, Buckets(qualified=10_000))[0]["federal"] == 1_500.0
    zero = TaxProfile("single", 0, state="none")                          # 40k LT − 16.1k std = 23.9k: all at 0%
    assert inc_tax(zero, Buckets(lt=40_000))[0]["federal"] == 0.0
    # straddling the 0% top: wages 50k → ordinary TI 33.9k; 20k LT: 15.55k at 0%, 4.45k at 15%
    assert inc_tax(TaxProfile("single", 50_000, state="none"), Buckets(lt=20_000))[0]["federal"] == 667.5


def test_niit_and_collectibles():
    mfj = TaxProfile("mfj", 300_000, state="none")
    t, _ = inc_tax(mfj, Buckets(lt=10_000))
    assert t["federal"] == 1_500.0 and t["niit"] == 380.0
    hi = TaxProfile("single", 300_000, state="none")                       # 283.9k ordinary TI: 35% bracket
    t, _ = inc_tax(hi, Buckets(lt=10_000, coll=10_000))
    assert t["federal"] == 2_800.0 and t["niit"] == 380.0
    lo = TaxProfile("single", 60_000, state="none")                        # 43.9k TI: 12%/22% < 28%
    t, _ = inc_tax(lo, Buckets(lt=10_000, coll=10_000))
    assert t["federal"] == pytest.approx(0.12 * 6_500 + 0.22 * 3_500)


def test_capital_loss_limit_and_carryover():
    p = TaxProfile("single", 100_000, state="none")
    t, carry = inc_tax(p, Buckets(st=-10_000))
    assert t["federal"] == -660.0 and carry == Carry(st=7_000, lt=0)
    t2, carry2 = inc_tax(p, Buckets(lt=5_000), carry)                      # 7k ST carry > 5k LT: 2k net loss
    assert t2["federal"] == -440.0 and carry2 == Carry()
    t3, carry3 = inc_tax(p, Buckets(lt=9_000), carry)                      # 9k − 7k = 2k LT at 15%
    assert t3["federal"] == 300.0 and carry3 == Carry()


def test_netting_rules():
    assert net_capital(-5_000, 8_000, 0, Carry(), 3_000)[:4] == (0.0, 3_000.0, 0.0, 0.0)
    assert net_capital(8_000, -5_000, 0, Carry(), 3_000)[:4] == (3_000.0, 0.0, 0.0, 0.0)
    st, lt, c28, ded, carry = net_capital(-1_000, -4_000, 0, Carry(), 3_000)
    assert ded == 3_000 and carry == Carry(0, 2_000)                         # ST used first
    assert net_capital(0, 10_000, 6_000, Carry(), 3_000)[2] == 6_000


def test_california():
    p = TaxProfile("single", 100_000, state="CA")                         # CA TI 94,294 → 9.3%
    t, _ = inc_tax(p, Buckets(lt=10_000))
    assert t["state"] == 930.0
    t, _ = inc_tax(p, Buckets(ordinary=10_000, state_exempt=10_000))        # Treasury interest: state-exempt
    assert t["state"] == 0.0 and t["federal"] == 2_200.0
    flat = TaxProfile("single", 100_000, state=0.05)
    assert inc_tax(flat, Buckets(st=1_000))[0]["state"] == 50.0


# ------------------------------------------------------------------ after-tax path
def test_after_tax_scaling_by_hand():
    idx = pd.DatetimeIndex(["2020-01-02", "2020-12-31", "2021-06-01", "2021-12-31"])
    pre = pd.Series([1_000.0, 1_100.0, 1_100.0, 1_210.0], index=idx)
    closes = pd.DataFrame({"SPY": [100.0, 110.0, 110.0, 121.0]}, index=idx)
    tr = [Trade(idx[0], "SPY", 10, 100.0), Trade(idx[1], "SPY", -10, 110.0), Trade(idx[1], "SPY", 10, 110.0)]
    led = run_ledger(tr, closes=closes, securities=SEC, liquidate_at=idx[-1])
    flat = TaxProfile("single", 100_000, state=0.10)      # federal 22% ST + 10% flat state on $100
    at = after_tax(pre, led, flat, SEC)
    assert at.taxes.loc[2020, "total"] == pytest.approx(32.0)
    s1 = 1 - 32 / 1_100
    assert at.equity.loc[idx[1]] == pytest.approx(1_100 * s1)
    assert at.equity.loc[idx[-1]] == pytest.approx(1_210 * s1)
    # 2021: liquidation of a lot bought 2020-12-31 at 110 → ST gain 110 × s1, taxed 32%
    assert at.final_liquidation_tax == pytest.approx(0.32 * 110 * s1)
    assert at.liquidated_value == pytest.approx(1_210 * s1 - 0.32 * 110 * s1)


def test_gradual_liquidation_avoids_bracket_jump():
    idx = pd.DatetimeIndex(["2020-01-02", "2022-06-01"])
    pre = pd.Series([100_000.0, 400_000.0], index=idx)
    closes = pd.DataFrame({"SPY": [100.0, 400.0]}, index=idx)
    led = run_ledger([Trade(idx[0], "SPY", 1_000, 100.0)], closes=closes, securities=SEC, liquidate_at=idx[1])
    p = TaxProfile("single", 0, state="none")
    lump = after_tax(pre, led, p, SEC).final_liquidation_tax
    slices = after_tax(pre, led, p, SEC, liquidation_years=10).final_liquidation_tax
    # $300k LT gain: lump = 0% to 65,550 TI (49,450 + 16,100 std), 15% on the rest, NIIT on 300k − 200k
    assert lump == pytest.approx(0.15 * (300_000 - 65_550) + 0.038 * 100_000)
    assert slices == pytest.approx(0.0)       # ten $30k slices: 13.9k taxable each, all inside the 0% band


def test_engine_reconstruction_matches_shares_and_zero_tax_is_pretax():
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2019-01-01", periods=400)
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (400, 2)), axis=0)), index=idx, columns=["SPY", "GLD"])
    o = c.shift(1).fillna(c) * (1 + rng.normal(0, 0.002, c.shape))
    w = pd.DataFrame({"SPY": rng.uniform(0.2, 0.8, 400)}, index=idx)
    w["GLD"] = 1 - w["SPY"]
    res = run_vector_backtest(w, o, c, slippage_bps=5, rebalance="weekly", band=0.02)
    tr = trades_from_result(res, o, c, 5)
    led = run_ledger(tr, closes=c, securities=SEC)
    shares = res.weights.iloc[-1] * res.equity.iloc[-1] / c.iloc[-1]
    for s in ("SPY", "GLD"):
        assert led.holdings()[s] == pytest.approx(shares[s], rel=1e-6)
    # realized + unrealized gain = engine P&L (costs inside basis/proceeds; no cash yield in this test)
    unreal = sum(led.holdings()[s] * c[s].iloc[-1] - led.basis()[s] for s in ("SPY", "GLD"))
    realized = sum(r["gain"] for r in led.realized)       # washed losses sit in replacement basis
    assert realized + unreal == pytest.approx(res.equity.iloc[-1] - 100_000, rel=1e-6)
    led = run_ledger(tr, closes=c, securities=SEC, liquidate_at=idx[-1])
    stats = gain_stats(led)
    assert 0 <= stats["gross_gain_st_share"] <= 1


def test_unknown_symbol_needs_a_class():
    with pytest.raises(KeyError):
        run_ledger([Trade(T("2020-01-02"), "XYZ", 1, 1.0), Trade(T("2020-02-03"), "XYZ", -1, 1.0)], securities=SEC)
