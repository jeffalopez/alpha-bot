"""B1-DOWNSIDE-VOL (research round 2026-12-20, prereg `research/prereg/b1-downside-vol.md`): B1 with the trailing
volatility in the denominator estimated from negative daily returns only (Wang & Yan, JBF 131, 2021, eq. 3).

- `downside_vol`: `sqrt(252 × semi_scale × mean(r² · 1[r < 0]))` over the last `window` daily returns, not
  demeaned. When fewer than `min_neg` of them are negative the window is `2 × window` (the paper's rule: fewer than
  three negative days in the month → use two months). `semi_scale` = 2 puts it on the scale of total volatility for
  a symmetric zero-mean distribution (E[r² · 1(r<0)] = σ²/2), so B1's 16% target keeps its meaning.
- `SpyDownsideVolTarget` (`spy_downvol_target`): `w = min(1, σ_target / σ̂⁻)`, evaluated daily, traded only when
  |Δw| > band, the rest in `cash_symbol`. Everything but the estimator is `library._SpyTiming`, i.e. B1's
  (`library.SpyVolTarget`), which this module does not touch. `extra_lag` delays the raw exposure by that many
  sessions (0 in the candidate; 1 only in the look-ahead diagnostic `b1-downside-vol-lag1.md`).

Causal: row t uses closes <= t (the engine fills at the open of t+1). Research only: not in any paper slot.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import SIGMA_TARGET, TRADING_DAYS, _SpyTiming
from alpha_bot.strategies.signal import register_signal


def downside_vol(returns: pd.Series, window: int = 20, semi_scale: float = 2.0, min_neg: int = 3) -> pd.Series:
    """Annualised trailing downside volatility from returns ≤ t; NaN until the window in use is full."""
    neg = returns < 0
    sq = (returns ** 2).where(neg, 0.0).where(returns.notna())
    cnt = neg.astype(float).where(returns.notna())
    short = sq.rolling(window, min_periods=window).mean()
    long = sq.rolling(2 * window, min_periods=2 * window).mean()
    n_short = cnt.rolling(window, min_periods=window).sum()
    semi = short.where(n_short >= min_neg, long).where(n_short.notna())
    return np.sqrt(TRADING_DAYS * semi_scale * semi)


def downside_vol_exposure(returns: pd.Series, sigma_target: float = SIGMA_TARGET, window: int = 20,
                          semi_scale: float = 2.0, min_neg: int = 3, cap: float = 1.0) -> pd.Series:
    """w_t = min(cap, σ_target / σ̂⁻_t); the cap when the window holds no negative return; NaN during warm-up."""
    vol = downside_vol(returns, window, semi_scale, min_neg)
    w = (sigma_target / vol.where(vol > 0)).clip(upper=cap)
    return w.where(~(vol == 0), cap)


@register_signal
class SpyDownsideVolTarget(_SpyTiming):
    """SPY at w = min(1, σ_target/σ̂⁻_20d) with σ̂⁻ the downside volatility; B1's band, cap and cash leg."""
    name = "spy_downvol_target"
    default_params = {"sigma_target": SIGMA_TARGET, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH",
                      "semi_scale": 2.0, "min_neg": 3, "extra_lag": 0}

    def raw_exposure(self, data: Panels):
        p = self.params
        if int(p["extra_lag"]) < 0 or not math.isfinite(p["semi_scale"]) or p["semi_scale"] <= 0:
            raise ValueError("extra_lag must be >= 0 and semi_scale > 0")
        r = data.close["SPY"].pct_change(fill_method=None)
        raw = downside_vol_exposure(r, p["sigma_target"], int(p["vol_window"]), p["semi_scale"], int(p["min_neg"]))
        return raw.shift(int(p["extra_lag"])), None
