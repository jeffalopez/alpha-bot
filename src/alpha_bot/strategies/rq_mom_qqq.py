"""MOM-QQQ (research queue, prereg `research/prereg/mom-qqq.md`): the frozen B1 vol-target rule applied to QQQ.

`QqqVolTarget` = `library.SpyVolTarget` (B1: w = min(1, sigma_target / sigma_hat_20d), evaluated daily, traded only
when |dw| > band, the rest in `cash_symbol`) with the exposure and the volatility estimate both on `symbol` (QQQ;
the ^NDX price index before QQQ's 1999-03 inception, `data/longhist.PROXIES`) instead of SPY. B1's frozen values,
no new parameter. Causal: row t uses closes <= t (the engine fills at the open of t+1).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import SIGMA_TARGET, _SpyTiming, banded_exposure, vol_target_exposure
from alpha_bot.strategies.signal import register_signal


@register_signal
class QqqVolTarget(_SpyTiming):
    """B1 on QQQ (prereg mom-qqq.md)."""
    name = "qqq_voltarget"
    default_params = {"sigma_target": SIGMA_TARGET, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH",
                      "symbol": "QQQ"}

    def raw_exposure(self, data: Panels):
        r = data.close[self.params["symbol"]].pct_change(fill_method=None)
        return vol_target_exposure(r, self.params["sigma_target"], self.params["vol_window"]), None

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        raw, eval_dates = self.raw_exposure(data)
        held, changes = banded_exposure(raw, eval_dates, p["band"])
        self.rebalance = changes
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w[p["symbol"]] = held
        if p["cash_symbol"] in w.columns:
            w[p["cash_symbol"]] = np.where(held.index >= (changes[0] if len(changes) else held.index[-1]),
                                           1.0 - held, 0.0)
        return w
