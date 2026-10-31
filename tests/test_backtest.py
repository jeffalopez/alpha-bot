from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.core.types import Timeframe
from alpha_bot.reports.metrics import compute_metrics, max_drawdown
from alpha_bot.strategies.base import Strategy
from alpha_bot.strategies.builtin import BuyAndHold, TrendSMA


def make_bars(closes, opens=None) -> pd.DataFrame:
    idx = pd.date_range("2020-01-01", periods=len(closes), freq="B", tz="UTC")
    closes = np.asarray(closes, dtype=float)
    opens = closes if opens is None else np.asarray(opens, dtype=float)
    return pd.DataFrame({"open": opens, "high": closes, "low": closes, "close": closes, "volume": 1e6}, index=idx)


def test_buy_and_hold_tracks_price_minus_slippage():
    bars = {"SPY": make_bars(np.linspace(100, 200, 50))}
    no_cost = run_backtest(BuyAndHold(["SPY"]), bars, 10_000, CostModel(slippage_bps=0))
    # decides at bar 0 close, fills at bar 1 open (≈102.04), ends at 200
    entry = bars["SPY"]["open"].iloc[1]
    assert no_cost.equity.iloc[-1] == pytest.approx(10_000 * 200 / entry)
    with_cost = run_backtest(BuyAndHold(["SPY"]), bars, 10_000, CostModel(slippage_bps=10))
    assert with_cost.equity.iloc[-1] < no_cost.equity.iloc[-1]
    assert with_cost.total_costs > 0


def test_no_look_ahead_strategy_only_sees_past_bars():
    seen = []

    class Spy(Strategy):
        name = "spy_probe"
        timeframe = Timeframe.DAY
        symbols = ["A"]
        lookback_bars = 1000

        def target_weights(self, bars, now: datetime):
            assert bars["A"].index.max() <= pd.Timestamp(now)
            seen.append(len(bars["A"]))
            return {"A": 1.0}

    run_backtest(Spy(), {"A": make_bars(range(1, 21))})
    assert seen == list(range(1, 20))  # bar t sees t bars; nothing decided after the last bar


def test_fills_at_next_open_not_same_close():
    # Price jumps at bar 2's open. A decision made at bar 1's close must pay the jumped open.
    closes = [100, 100, 150, 150]
    opens = [100, 100, 150, 150]
    res = run_backtest(BuyAndHold(["A"]), {"A": make_bars(closes, opens)}, 1_000, CostModel(slippage_bps=0))
    assert res.trades[0].price == 100  # decided at bar0 close, filled at bar1 open=100
    assert res.equity.iloc[-1] == pytest.approx(1_500)


def test_trend_sma_goes_to_cash_in_downtrend():
    closes = list(np.linspace(100, 150, 60)) + list(np.linspace(150, 60, 60))
    res = run_backtest(TrendSMA(["A"], window=20), {"A": make_bars(closes)}, 10_000, CostModel(slippage_bps=0))
    assert res.weights["A"].iloc[-1] == 0.0  # out of the market at the end of the crash
    bh = run_backtest(BuyAndHold(["A"]), {"A": make_bars(closes)}, 10_000, CostModel(slippage_bps=0))
    assert res.equity.iloc[-1] > bh.equity.iloc[-1]


def test_metrics_drawdown_and_beta():
    eq = pd.Series([100, 120, 90, 110], dtype=float)
    assert max_drawdown(eq) == pytest.approx(90 / 120 - 1)
    m = compute_metrics(eq, benchmark=eq)
    assert m.beta == pytest.approx(1.0) and m.alpha == pytest.approx(0.0, abs=1e-12)
