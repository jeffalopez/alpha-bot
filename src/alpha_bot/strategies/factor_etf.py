"""C1 factor-ETF sleeve (exploration; research/prereg/c1_factor_etf.md).

- `factor_etf_blend`: equal-risk blend of live MSCI factor ETFs (default QUAL, USMV, MTUM). At each month-end
  close, w_i ∝ 1/σ̂_i (trailing `risk_window`-day std of daily returns; all assets need a full window, else
  nothing is held). Correlations are ignored. Filled at the next open by the vector engine.
- `factor_etf_voltarget`: the same blend scaled by B1's rule. Blend return r_b,t = Σ w_i(latest month-end
  ≤ t−1) · r_i,t (constant-mix approximation), exposure e_t = min(1, σ_target / σ̂_b,t) over `vol_window`
  days, held exposure changes only when |Δ| > band (0.10, B1). Exposure is 1 until the first σ̂_b exists.
  The rest goes to `cash_symbol` (CASH = DTB3 T-bill index in research). Decisions = month-ends ∪ exposure
  changes. All inputs use data ≤ t.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import (
    SIGMA_TARGET,
    TRADING_DAYS,
    banded_exposure,
    hold_between,
    month_end_decisions,
    vol_target_exposure,
)
from alpha_bot.strategies.signal import SignalStrategy, register_signal

FACTOR_ETFS = ("QUAL", "USMV", "MTUM")


def equal_risk_weights(close: pd.DataFrame, window: int) -> pd.DataFrame:
    """Daily rows: w_i ∝ 1/σ̂_i over the trailing `window` returns; a row is all-0 unless every asset has a
    full window (so the blend never silently drops a fund)."""
    r = close.pct_change(fill_method=None)
    vol = r.rolling(window, min_periods=window).std() * math.sqrt(TRADING_DAYS)
    ok = (vol > 0).all(axis=1) & vol.notna().all(axis=1)
    inv = 1.0 / vol.where(vol > 0)
    w = inv.div(inv.sum(axis=1), axis=0)
    return w.where(ok, 0.0).fillna(0.0)


class _FactorBase(SignalStrategy):
    rebalance: Any = "monthly"

    def blend_decisions(self, data: Panels) -> pd.DataFrame:
        assets = list(self.params["assets"])
        missing = [a for a in assets if a not in data.symbols]
        if missing:
            raise KeyError(f"{self.name}: panel lacks {missing}")
        w = equal_risk_weights(data.close[assets], int(self.params["risk_window"]))
        return w.loc[month_end_decisions(data)]


@register_signal
class FactorEtfBlend(_FactorBase):
    """Diagnostic (a): equal-risk factor-ETF blend, monthly, fully invested once warm."""
    name = "factor_etf_blend"
    default_params = {"assets": FACTOR_ETFS, "risk_window": 63}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.blend_decisions(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index).reindex(columns=data.symbols, fill_value=0.0)


@register_signal
class FactorEtfVolTarget(_FactorBase):
    """Primary (b): the blend × B1 vol-target exposure, rest in T-bills."""
    name = "factor_etf_voltarget"
    default_params = {"assets": FACTOR_ETFS, "risk_window": 63, "sigma_target": SIGMA_TARGET, "vol_window": 20,
                      "band": 0.10, "cash_symbol": "CASH"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        assets = list(p["assets"])
        dw = self.blend_decisions(data)
        blend = hold_between(dw, data.index)[assets]
        held_any = dw.index[dw.sum(axis=1) > 0]
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        if len(held_any) == 0:
            self.rebalance = dw.index
            return out
        start = held_any[0]
        r = data.close[assets].pct_change(fill_method=None)
        rb = (blend.shift(1) * r).sum(axis=1, min_count=1)
        rb = rb.where(blend.shift(1).sum(axis=1) > 0)          # NaN before the blend is live
        raw = vol_target_exposure(rb, p["sigma_target"], p["vol_window"])
        raw = raw.where(raw.index >= start)
        held, changes = banded_exposure(raw, None, p["band"])
        first = changes[0] if len(changes) else data.index[-1]
        held = held.where(held.index >= first, 1.0).where(held.index >= start, 0.0)
        out[assets] = blend.mul(held, axis=0)
        cash = p["cash_symbol"]
        if cash in out.columns:
            out[cash] = np.where(held.index >= start, 1.0 - out[assets].sum(axis=1), 0.0)
        self.rebalance = dw.index.union(changes)
        return out


@register_signal
class EtfHold(SignalStrategy):
    """Descriptive comparator: 100% in one ETF from its first bar (buy and hold; one decision)."""
    name = "factor_etf_hold"
    default_params = {"symbol": "QUAL"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        s = self.params["symbol"]
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        live = data.close[s].notna()
        out.loc[live, s] = 1.0
        self.rebalance = data.index[live.to_numpy()][:1]
        return out
