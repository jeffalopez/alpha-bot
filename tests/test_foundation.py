from datetime import datetime

import pandas as pd
import pytest

from alpha_bot.config import LiveTradingNotApproved, TradingMode, load_settings
from alpha_bot.core.types import Timeframe
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.base import Strategy, get_strategy, register

# --- config: paper by default, live double-gated ---------------------------------------


def test_defaults_to_paper():
    assert load_settings({}).mode is TradingMode.PAPER


def test_live_blocked_without_approval():
    with pytest.raises(LiveTradingNotApproved):
        load_settings({"TRADING_MODE": "live"})
    with pytest.raises(LiveTradingNotApproved):
        load_settings({"TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "no"})


def test_live_allowed_only_with_explicit_approval():
    s = load_settings({"TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes"})
    assert s.mode is TradingMode.LIVE and not s.paper


def test_bad_mode_rejected():
    with pytest.raises(ValueError):
        load_settings({"TRADING_MODE": "yolo"})


# --- risk manager -----------------------------------------------------------------------


def test_clamps_single_position_and_blocks_shorts():
    rm = RiskManager(RiskLimits(max_position_weight=0.2, allow_short=False))
    assert rm.apply({"AAPL": 0.5, "TSLA": -0.3}) == {"AAPL": 0.2}


def test_scales_down_gross_exposure():
    rm = RiskManager(RiskLimits(max_position_weight=0.5, max_gross_exposure=1.0))
    out = rm.apply({"A": 0.5, "B": 0.5, "C": 0.5, "D": 0.5})
    assert sum(out.values()) == pytest.approx(1.0)


def test_daily_loss_pauses_trading_and_holds_positions():
    rm = RiskManager(RiskLimits(daily_loss_limit=0.03))
    rm.check_daily_loss(day_open_equity=100_000, equity=98_000)
    assert not rm.paused_today
    rm.check_daily_loss(day_open_equity=100_000, equity=96_900)
    assert rm.paused_today
    assert rm.apply({"SPY": 0.1}, current={"SPY": 0.15}) == {"SPY": 0.15}  # hold, no new orders
    rm.new_day()
    assert rm.apply({"SPY": 0.1}) == {"SPY": 0.1}


def test_kill_switch_goes_flat_permanently():
    rm = RiskManager()
    rm.kill()
    rm.new_day()
    assert rm.apply({"SPY": 0.1}, current={"SPY": 0.15}) == {}


# --- strategy registry ------------------------------------------------------------------


def test_strategy_registry():
    @register
    class BuyAndHoldSPY(Strategy):
        name = "test_buy_and_hold_spy"
        timeframe = Timeframe.DAY
        symbols = ["SPY"]

        def target_weights(self, bars: dict[str, pd.DataFrame], now: datetime):
            return {"SPY": 1.0}

    assert get_strategy("test_buy_and_hold_spy") is BuyAndHoldSPY
    with pytest.raises(KeyError):
        get_strategy("nope")
