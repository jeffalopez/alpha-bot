"""Round-6 confirmation candidate R6-1 `spy_crash_only` (pre-registration:
`research/prereg/round6_crash_only.md`, committed before any run).

A "crash-only" volatility overlay on SPY: stay 100% invested unless SPY's trailing 20-day realized vol is
above `v_hi` (25%, ≈ the 95th percentile of 1980–1992 VFINX 20-day vol), then scale to a `v_target`
(20%) vol target. The rest sits in the cash asset (T-bills). Same estimator, window, band and daily
evaluation as B1 `spy_voltarget` (`library._SpyTiming`), so the only difference from B1 is the raw
exposure rule:

    e_t = 1                          if σ̂_20(t) ≤ v_hi
    e_t = min(1, v_target / σ̂_20(t)) if σ̂_20(t) > v_hi           (NaN during warm-up)

`banded_exposure` (band 0.10) turns e_t into the held exposure; decision at close t, fill at open t+1.
Every row uses returns ≤ t only (tests call `check_no_lookahead`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import _SpyTiming, realized_vol
from alpha_bot.strategies.signal import register_signal

V_HI = 0.25
V_TARGET = 0.20


def crash_only_exposure(returns: pd.Series, v_hi: float = V_HI, v_target: float = V_TARGET, window: int = 20
                        ) -> pd.Series:
    """Raw crash-only exposure from daily returns ≤ t: 1 when σ̂ ≤ v_hi, else min(1, v_target / σ̂).
    NaN while σ̂ is undefined (warm-up)."""
    if v_hi <= 0 or v_target <= 0:
        raise ValueError("v_hi and v_target must be positive")
    vol = realized_vol(returns, window)
    scaled = (v_target / vol.where(vol > 0)).clip(upper=1.0)
    out = pd.Series(np.where(vol <= v_hi, 1.0, scaled), index=returns.index)
    return out.where(vol.notna())


@register_signal
class SpyCrashOnly(_SpyTiming):
    """R6-1: SPY at 100% unless 20-day vol > v_hi, then min(1, v_target/σ̂); daily, traded when |Δw| > band."""
    name = "spy_crash_only"
    default_params = {"v_hi": V_HI, "v_target": V_TARGET, "vol_window": 20, "band": 0.10, "cash_symbol": "BIL"}

    def raw_exposure(self, data: Panels):
        p = self.params
        r = data.close["SPY"].pct_change(fill_method=None)
        return crash_only_exposure(r, p["v_hi"], p["v_target"], p["vol_window"]), None
