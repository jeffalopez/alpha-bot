"""Per-name transaction-cost model from daily bars (spread proxy), for small/mid-cap research.

The flat 5 bps used for large caps is far too cheap below the top 500. This module turns daily
high/low/close bars into a per-name, per-session cost in bps per side, using only data known at
the decision close, aligned to the fill session for `run_vector_backtest(slippage_panel=...)`:

* `range_cost_bps`: **c_{i,t} = max(floor, k × median over the `window` sessions ≤ t of
  (high − low) / close)**, then shifted one session so the cost estimated at decision close t is
  charged on the fill at open t + 1. This is the pre-registered SM-1 cost
  (`research/prereg/explore_smallmid.md`: k = 0.10, floor 15 bps, window 21). The daily range is
  the input of range-based spread estimators; k scales it to a conservative half-spread + impact.
* `corwin_schultz_spread`: the Corwin-Schultz (2012) two-day high-low *full* spread estimator
  (negative estimates set to 0), reported alongside as a sanity check, not charged.

Prices may be split/dividend adjusted: both estimators use ratios of same-day prices only (CS
uses adjacent days' highs and lows, where an adjustment factor change on an ex-date can bias one
two-day window; the rolling median makes that negligible).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

DEFAULT_K = 0.10
DEFAULT_FLOOR_BPS = 15.0
DEFAULT_WINDOW = 21
_CS_DEN = 3.0 - 2.0 * math.sqrt(2.0)


def relative_range(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """(high − low) / close per session; NaN where a price is missing or non-positive, or high < low."""
    ok = (high > 0) & (low > 0) & (close > 0) & (high >= low)
    return ((high - low) / close).where(ok)


def range_cost_bps(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, *, k: float = DEFAULT_K,
                   floor_bps: float = DEFAULT_FLOOR_BPS, window: int = DEFAULT_WINDOW,
                   min_periods: int | None = None, shift: int = 1) -> pd.DataFrame:
    """Cost panel (bps per side), row t = the cost of a fill during session t.

    The estimate uses ranges on sessions ≤ t − `shift` (default: the decision close before the
    fill), so nothing from the fill day or later leaks in. Names without enough history get the
    floor. Use `shift=0` only to inspect the estimate as of each close."""
    rr = relative_range(high, low, close)
    mp = max(1, window // 2) if min_periods is None else min_periods
    med = rr.rolling(window, min_periods=mp).median()
    est = (k * med * 1e4).clip(lower=floor_bps)
    est = est.where(med.notna(), floor_bps)
    return est.shift(shift).fillna(floor_bps) if shift else est


def corwin_schultz_spread(high: pd.DataFrame, low: pd.DataFrame) -> pd.DataFrame:
    """Corwin-Schultz (2012) full bid-ask spread estimate (fraction of price) for each two-day window
    ending on row t (uses rows t − 1 and t). Negative estimates are set to 0, as in the paper."""
    hl = np.log(high / low).where((high > 0) & (low > 0) & (high >= low))
    beta = hl ** 2 + hl.shift(1) ** 2
    h2 = pd.DataFrame(np.fmax(high.to_numpy(dtype=float), high.shift(1).to_numpy(dtype=float)),
                      index=high.index, columns=high.columns)
    l2 = pd.DataFrame(np.fmin(low.to_numpy(dtype=float), low.shift(1).to_numpy(dtype=float)),
                      index=low.index, columns=low.columns)
    gamma = np.log(h2 / l2) ** 2
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / _CS_DEN - np.sqrt(gamma / _CS_DEN)
    s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    return s.clip(lower=0.0).where(beta.notna() & gamma.notna())


def scaled(costs_bps: pd.DataFrame, factor: float) -> pd.DataFrame:
    """A cost stress: every cell × `factor` (e.g. 2× costs = max(2 × floor, 2k × range))."""
    return costs_bps * factor
