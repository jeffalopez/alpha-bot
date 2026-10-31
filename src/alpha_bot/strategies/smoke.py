"""Pipeline smoke-test strategy (not a candidate for trading).

`momentum_12_1`: on each month-end, rank universe members by their 12-month return
skipping the most recent month, i.e. close[t-21] / close[t-252] - 1. Hold the top N in
equal weight. This is the textbook Jegadeesh-Titman style momentum, here only to prove
that the universe → signal → vector engine → registry pipeline works end to end.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import SignalStrategy, market_trend_filter, register_signal, scores_to_weights


@register_signal
class Momentum12_1(SignalStrategy):
    name = "momentum_12_1"
    rebalance = "monthly"
    default_params = {"top_n": 50, "lookback": 252, "skip": 21, "trend_filter": False, "max_weight": None}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        close = data.close
        # require a price at both ends of the window (min history = lookback sessions)
        score = close.shift(p["skip"]) / close.shift(p["lookback"]) - 1
        eligible = data.universe if data.universe is not None else close.notna()
        eligible = eligible & close.notna()
        trend = None
        if p["trend_filter"] and data.benchmark is not None:
            trend = market_trend_filter(data.benchmark["close"], 200)
        return scores_to_weights(score, top_n=p["top_n"], eligible=eligible, max_weight=p["max_weight"],
                                 trend_filter=trend)
