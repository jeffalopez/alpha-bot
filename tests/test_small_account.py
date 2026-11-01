"""Small-account simulator (backtest/small_account.py): fees, minimums, whole shares, policy retries."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.small_account import (
    ZERO_FEES,
    FeeSchedule,
    SmallAccountConfig,
    order_fees,
    simulate_small_account,
    small_account_table,
    tracking_stats,
    with_vehicle,
)
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.core.types import Side
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig


def panels(n=60, spy_px=400.0, seed=1):
    idx = pd.bdate_range("2017-01-02", periods=n)
    c = spy_px * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0003, 0.01, n)))
    o = np.r_[c[0], c[:-1]] * (1 + np.random.default_rng(seed + 1).normal(0, 0.002, n))   # open near prior close
    b = 90.0 * 1.00005 ** np.arange(n)
    f = {"open": {"SPY": o, "BIL": b}, "high": {"SPY": np.maximum(o, c) * 1.005, "BIL": b},
         "low": {"SPY": np.minimum(o, c) * 0.995, "BIL": b}, "close": {"SPY": c, "BIL": b},
         "volume": {"SPY": np.full(n, 1e6), "BIL": np.zeros(n)}}
    return Panels(**{k: pd.DataFrame(v, index=idx) for k, v in f.items()})


def weights(p, spy=0.6):
    return pd.DataFrame({"SPY": spy, "BIL": 1 - spy}, index=p.index)


# ------------------------------------------------------------------ fees
def test_fees_sells_only_rounded_up_to_cent_and_taf_capped():
    assert order_fees(Side.BUY, 10, 400.0) == 0.0
    # sale of $4,000, 10 shares: SEC 0.0824 -> 0.09; TAF 0.00195 -> 0.01
    assert order_fees(Side.SELL, 10, 400.0) == pytest.approx(0.10)
    # tiny fractional sale still pays a cent for each fee
    assert order_fees(Side.SELL, 0.01, 50.0) == pytest.approx(0.02)
    # TAF cap: 100k shares * 0.000195 = 19.5 -> capped at 9.79
    f = FeeSchedule(sec_rate=0.0)
    assert order_fees(Side.SELL, 100_000, 1.0, f) == pytest.approx(9.79)
    assert order_fees(Side.SELL, 10, 400.0, ZERO_FEES) == 0.0
    assert order_fees(Side.BUY, 1000, 10.0, FeeSchedule(cat_per_share=0.00005)) == pytest.approx(0.05)


# ------------------------------------------------------------------ simulator
def test_matches_vector_engine_closely_without_frictions():
    p = panels()
    w = weights(p)
    cfg = SmallAccountConfig(rebalance=RebalanceConfig(cash_buffer=0.0, min_notional=0.0, min_fractional_notional=0.0,
                                                       band=0.0), slippage_bps=0.0, fees=ZERO_FEES)
    reb = pd.DatetimeIndex([p.index[0], p.index[20], p.index[40]])
    r = simulate_small_account(w, p, capital=1e6, rebalance=reb, cfg=cfg)
    v = run_vector_backtest(w, p.open, p.close, rebalance=reb, band=0.0, slippage_bps=0.0)
    # differs only by sizing at the prior close vs the open (a few bps at most here)
    assert abs(r.equity.iloc[-1] / r.equity.iloc[0] - v.equity.iloc[-1] / v.equity.iloc[0]) < 2e-3
    assert r.fees == 0.0


def test_cash_never_negative_no_shorts_and_buffer_kept():
    p = panels()
    r = simulate_small_account(weights(p, 1.0), p, capital=2_000.0, rebalance="weekly")
    assert (r.cash >= -1e-9).all()
    filled = r.orders[r.orders["filled"] > 0]
    assert not filled.empty
    assert r.cash.iloc[5] / r.equity.iloc[5] > 0.005           # ~1% cash buffer stays idle


def test_whole_shares_only_leaves_more_cash_at_small_size():
    p = panels(spy_px=450.0)
    frac = simulate_small_account(weights(p, 0.97), p, capital=2_000.0, rebalance="monthly")
    whole = simulate_small_account(weights(p, 0.97), p, capital=2_000.0, rebalance="monthly",
                                   cfg=SmallAccountConfig(rebalance=RebalanceConfig(order_style="opg_whole")))
    assert (whole.cash / whole.equity).mean() > (frac.cash / frac.equity).mean() + 0.05
    legs = whole.orders["leg"].unique().tolist()
    assert legs == ["w"]
    fl = set(frac.orders["leg"])
    assert {"w", "f"} <= fl and set(frac.orders.loc[frac.orders["leg"] == "f", "tif"]) == {"day"}


def test_min_notional_skips_small_rebalances():
    p = panels()
    w = weights(p, 0.5)
    w.iloc[20:, 0] = 0.505                                     # +0.5% of $2k = $10 < $25
    w.iloc[20:, 1] = 0.495
    r = simulate_small_account(w, p, capital=2_000.0, rebalance="daily",
                               cfg=SmallAccountConfig(rebalance=RebalanceConfig(band=0.004)))
    assert r.events["skipped_min_notional"] > 0


def test_collar_skips_flash_crash_and_retries_next_day():
    p = panels(n=30)
    i = 15
    d = p.index[i]
    w = weights(p, 1.0)
    w.iloc[i - 1:, 0] = 0.5                                     # decided at close i-1: sell half at open i
    w.iloc[i - 1:, 1] = 0.5
    p.open.loc[d, "SPY"] = p.close["SPY"].iloc[i - 1] * 0.80    # crashed open, recovers by the close
    p.low.loc[d, "SPY"] = p.open.loc[d, "SPY"]
    reb = pd.DatetimeIndex([p.index[0], p.index[i - 1]])
    m = simulate_small_account(w, p, capital=10_000.0, rebalance=reb)
    c = simulate_small_account(w, p, capital=10_000.0, rebalance=reb, cfg=SmallAccountConfig(
        policy=OrderPolicy("collar", 0.03)))
    sold_m = m.orders[(m.orders["date"] == d) & (m.orders["side"] == "sell")]
    assert (sold_m["filled"] > 0).all() and float(sold_m["price"].iloc[0]) < p.close["SPY"].iloc[i - 1] * 0.81
    whole_c = c.orders[(c.orders["date"] == d) & (c.orders["side"] == "sell") & (c.orders["leg"] == "w")]
    assert (whole_c["filled"] == 0).all()                       # OPG limit skipped the crash
    assert c.events["retries"] >= 1
    nxt = c.orders[(c.orders["date"] == p.index[i + 1]) & (c.orders["side"] == "sell")]
    assert (nxt["filled"] > 0).any()                            # retried and filled next session
    assert c.equity.iloc[-1] > m.equity.iloc[-1]


def test_table_and_tracking_helpers():
    p = panels(n=80)
    t = small_account_table(weights(p), p, rebalance="monthly", capitals=(2_000.0, 25_000.0), label="x")
    assert list(t["capital"]) == [2_000.0, 25_000.0]
    assert (t["fee_bps_yr"] >= 0).all() and t["te_vs_research_bps"].notna().all()
    s = pd.Series([1.0, 1.01, 1.02], index=pd.bdate_range("2020-01-01", periods=3))
    assert tracking_stats(s, s)["drag_bps_yr"] == pytest.approx(0.0)
    w = with_vehicle(pd.DataFrame({"SPY": [0.5], "CASH": [0.3], "BIL": [0.2]}), {"CASH": "BIL"})
    assert w["BIL"].iloc[0] == pytest.approx(0.5) and list(w.columns).count("BIL") == 1


def test_bad_inputs():
    p = panels(n=5)
    with pytest.raises(ValueError):
        simulate_small_account(weights(p), p, capital=1000.0, start=p.index[-1])
