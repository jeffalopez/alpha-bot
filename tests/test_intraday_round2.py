"""Offline tests for intraday round 2: the auction-only simulator, closing-auction MOC exits,
and the auction strategies (no look-ahead, flat at the end, costs)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from test_intraday import make_panel

from alpha_bot.backtest.intraday import AuctionPrices, run_auction, run_intraday
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.strategies.intraday import (
    late_return,
    month_end_rebalance,
    month_position,
    noise_area_trades,
    overnight_after_selloff,
    overnight_hold,
    selloff_signal,
    turn_of_month,
)


def daily(n: int = 30, seed: int = 0, start: str = "2021-01-04") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    o = c * np.exp(rng.normal(0, 0.005, n))
    return pd.DataFrame({"open": o, "close": c, "volume": 1.0}, index=idx)


# ===================================================================== AuctionPrices / run_auction
def test_auction_prices_refuse_holdout_rows():
    d = daily(5, start="2022-12-27")
    with pytest.raises(HoldoutViolation):
        AuctionPrices.from_daily(d)


def test_overnight_hold_returns_and_costs_by_hand():
    d = daily(10)
    p = AuctionPrices.from_daily(d, "X")
    k = 1.0 / 1e4
    res = run_auction(p, overnight_hold(p.sessions), start=p.sessions[1], cost_bps=1.0)
    o, c = d["open"].to_numpy(), d["close"].to_numpy()
    # window = sessions 1..9; nights 1..8 held (night 9 forced flat); day returns never held
    expected = 1.0
    for s in range(1, 10):
        if s >= 2:                                  # night s−1 → open s, then sell at the open
            expected *= (1 + (o[s] / c[s - 1] - 1)) * (1 - k)
        if s <= 8:                                  # buy at the close of s
            expected *= 1 - k
    assert res.equity.iloc[-1] == pytest.approx(100_000 * expected, rel=1e-12)
    assert res.equity.index[0] == p.sessions[0]     # starting point = session before the window
    assert len(res.trades) == 8 and (res.trades["entry_at"] == "close").all()
    assert (res.trades["exit_at"] == "open").all()
    assert res.time_in_market == pytest.approx(8 / 18)


def test_constant_prices_lose_exactly_the_costs():
    d = daily(12)
    d["open"] = d["close"] = 50.0
    p = AuctionPrices.from_daily(d)
    res = run_auction(p, overnight_hold(p.sessions), start=p.sessions[1], cost_bps=2.5)
    k, trips = 2.5e-4, 10                           # window 1..11, nights 1..10
    assert res.equity.iloc[-1] == pytest.approx(100_000 * (1 - k) ** (2 * trips))
    assert res.total_costs == pytest.approx(100_000 - res.equity.iloc[-1], rel=1e-9)


def test_run_auction_validates_inputs_and_holdout():
    p = AuctionPrices.from_daily(daily(10))
    x = overnight_hold(p.sessions)
    with pytest.raises(ValueError):
        run_auction(p, x, cost_bps=0.5)
    with pytest.raises(ValueError):
        run_auction(p, x.assign(night=-1.0))        # no shorts
    with pytest.raises(ValueError):
        run_auction(p, x.assign(day=1.5))           # no leverage
    with pytest.raises(HoldoutViolation):
        run_auction(p, x, end="2023-01-03")


def test_last_night_forced_flat_and_outside_window_ignored():
    d = daily(10)
    p = AuctionPrices.from_daily(d)
    x = overnight_hold(p.sessions).assign(day=1.0)  # always long
    res = run_auction(p, x, start=p.sessions[3], end=p.sessions[6], cost_bps=1.0)
    k = 1e-4
    # entered at the open of session 3 (not inherited from before the window), exited at close 6
    exp = (1 - k) * d["close"].iloc[6] / d["open"].iloc[3] * (1 - k)
    assert res.equity.iloc[-1] / 100_000 == pytest.approx(exp, rel=1e-12)
    assert len(res.trades) == 1 and res.trades["segments"].iloc[0] == 7


def test_day_only_exposure_matches_open_to_close():
    d = daily(6)
    p = AuctionPrices.from_daily(d)
    x = overnight_hold(p.sessions).assign(night=0.0, day=0.5)
    res = run_auction(p, x, start=p.sessions[1], cost_bps=1.0)
    r = res.returns
    k = 0.5e-4
    for s in p.sessions[1:]:
        assert r.loc[s] == pytest.approx((1 - k) * (1 + 0.5 * (d.loc[s, "close"] / d.loc[s, "open"] - 1))
                                         * (1 - k) - 1)


# ===================================================================== closing-auction MOC exits
def test_run_intraday_moc_at_auction_price_and_cost():
    panel, _ = make_panel(5)
    s = panel.sessions[2]
    trades = pd.DataFrame({"session": [s], "entry_minute": [100], "exit_minute": [np.nan], "weight": [1.0]})
    auction = pd.Series(panel.session_close() * 1.001)
    res = run_intraday(panel, trades, cost_bps=2.0, close_auction=auction, moc_cost_bps=1.0)
    t = res.trades.iloc[0]
    assert t["exit_price"] == pytest.approx(auction.loc[s])
    assert t["exit_fill"] == pytest.approx(auction.loc[s] * (1 - 1e-4))
    assert t["entry_fill"] == pytest.approx(panel.open.at[s, 100] * (1 + 2e-4))
    default = run_intraday(panel, trades, cost_bps=2.0).trades.iloc[0]   # unchanged default path
    assert default["exit_price"] == pytest.approx(panel.close.at[s, int(panel.n_minutes[s]) - 1])
    assert default["exit_fill"] == pytest.approx(default["exit_price"] * (1 - 3e-4))
    with pytest.raises(ValueError):
        run_intraday(panel, trades, moc_cost_bps=0.5)
    with pytest.raises(ValueError):
        run_intraday(panel, trades, close_auction=auction.drop(s))


def test_noise_area_long_only_with_auction_exit_stays_flat_overnight():
    panel, _ = make_panel(40, seed=3)
    tr = noise_area_trades(panel, long_only=True)
    res = run_intraday(panel, tr, cost_bps=2.0, close_auction=panel.session_close(), moc_cost_bps=1.0)
    if len(res.trades):
        assert (res.trades["weight"] > 0).all()
        assert (res.trades["exit_minute"] <= panel.n_minutes.loc[res.trades["session"]].to_numpy()).all()


# ===================================================================== strategies: no look-ahead
def test_late_return_uses_1500_and_1550_and_half_days():
    panel, _ = make_panel(6, half_days=("2021-02-03",))
    r = late_return(panel)
    for s in panel.sessions:
        n = int(panel.n_minutes[s])
        assert r[s] == pytest.approx(panel.close.at[s, n - 11] / panel.close.at[s, n - 61] - 1)
    assert int(panel.n_minutes[pd.Timestamp("2021-02-03")]) == 210


def test_selloff_signal_no_lookahead():
    panel, _ = make_panel(90, seed=5)
    base = selloff_signal(panel, min_periods=20)
    x0 = overnight_after_selloff(panel, min_periods=20)
    d = 70
    # perturb everything after 15:50 on session d and all later sessions
    p2, _ = make_panel(90, seed=5)
    n = int(p2.n_minutes.iloc[d])
    for frame in (p2.close, p2.open, p2.high, p2.low):
        frame.iloc[d, n - 10:] *= 1.05
        frame.iloc[d + 1:] *= 0.9
    sig2 = selloff_signal(p2, min_periods=20)
    pd.testing.assert_series_equal(base["r_late"].iloc[: d + 1], sig2["r_late"].iloc[: d + 1])
    pd.testing.assert_series_equal(base["threshold"].iloc[: d + 1], sig2["threshold"].iloc[: d + 1])
    x2 = overnight_after_selloff(p2, min_periods=20)
    pd.testing.assert_frame_equal(x0.iloc[: d + 1], x2.iloc[: d + 1])
    # today's own r_late never enters today's threshold
    p3, _ = make_panel(90, seed=5)
    p3.close.iloc[d, int(p3.n_minutes.iloc[d]) - 11] *= 1.5
    assert selloff_signal(p3, min_periods=20)["threshold"].iloc[d] == pytest.approx(base["threshold"].iloc[d])
    assert (x0["day"] == 0).all() and set(x0["night"].unique()) <= {0.0, 1.0}


def test_month_position():
    s = pd.bdate_range("2021-01-25", "2021-02-05")
    pos = month_position(s)
    assert pos.loc["2021-01-29", "from_end"] == 0 and pos.loc["2021-01-25", "from_end"] == 4
    assert pos.loc["2021-02-01", "k"] == 1


def test_turn_of_month_pattern():
    s = pd.bdate_range("2021-01-04", "2021-02-26")
    x = turn_of_month(s).loc["2021-01-20":"2021-02-20"]
    held_nights = list(x.index[x["night"] == 1].strftime("%m-%d"))
    held_days = list(x.index[x["day"] == 1].strftime("%m-%d"))
    assert held_nights == ["01-28", "01-29", "02-01", "02-02"]          # buy close T−1 … sell close day 3
    assert held_days == ["01-29", "02-01", "02-02", "02-03"]


def test_month_end_rebalance_signal_and_no_lookahead():
    s = pd.bdate_range("2021-01-01", "2021-03-31")
    stock = pd.Series(100.0, index=s)
    bond = pd.Series(100.0, index=s)
    feb = s[s.month == 2]
    t4 = feb[-5]                                  # T−4 of February
    stock.loc[feb[0]:t4] = 98.0                   # stock lags bonds MTD → buy
    x = month_end_rebalance(s, stock, bond)
    days = x.index[x["day"] == 1]
    nights = x.index[x["night"] == 1]
    assert list(days) == list(feb[-4:]) and list(nights) == list(feb[-4:-1])
    # prices after T−4 can't change February's decision
    stock2 = stock.copy()
    stock2.loc[feb[-4]:] = 150.0
    x2 = month_end_rebalance(s, stock2, bond)
    pd.testing.assert_frame_equal(x.loc[: feb[-1]], x2.loc[: feb[-1]])
    # stock ahead of bonds → no position
    x3 = month_end_rebalance(s, stock.where(stock.index > t4, 101.0).where(stock.index <= t4, 100.0), bond)
    assert x3.loc[feb[0]:feb[-1], "day"].sum() == 0
    # January has no prior month-end in the data → skipped
    assert x.loc["2021-01", "day"].sum() == 0
