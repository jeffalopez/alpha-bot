"""NS3-SHOCK-FREEZE (research queue; preregs `research/prereg/ns3-shock-freeze.md` and `ns3-shock-freeze-2p5.md`).

B1 (`library.SpyVolTarget`: w = min(1, sigma_target / sigma_hat_20d), evaluated daily, traded only when |dw| > band,
the rest in `cash_symbol`) with one extra rule: after a session t whose SPY close-to-close return is
<= `shock_threshold`, the target decided at the closes of t .. t+freeze_sessions-1 may not fall below the weight held
in session t (decided at the close of t-1). Several active shocks: the highest floor applies. Increases are never
blocked; B1's band applies unchanged to the floored target. With no shock it is exactly B1.

Causal: row t uses closes <= t only (the engine fills at the open of t+1). Source: research/topics/news-shocks.md ->
Testable hypotheses (ranked) -> NS-3.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.signal import register_signal


def shock_freeze_exposure(raw: pd.Series, returns: pd.Series, band: float = 0.10, threshold: float = -0.03,
                          sessions: int = 5) -> tuple[pd.Series, pd.DatetimeIndex, pd.DatetimeIndex]:
    """`library.banded_exposure` (daily evaluation) with the shock floor. Returns (held exposure on every row,
    0 before the first decision; decision dates; shock dates)."""
    if sessions < 1:
        raise ValueError("freeze_sessions must be >= 1")
    r = returns.reindex(raw.index).to_numpy(dtype=float)
    x = raw.to_numpy(dtype=float)
    held = np.nan
    prev_held = np.nan                       # weight held during the current session (decided at the prior close)
    floors: list[tuple[int, float]] = []     # (last frozen decision row, floor)
    vals, changes, shocks = [], [], []
    for i, d in enumerate(raw.index):
        prev_held = held
        if np.isfinite(r[i]) and r[i] <= threshold:
            shocks.append(d)
            if np.isfinite(prev_held):
                floors.append((i + sessions - 1, prev_held))
        floors = [f for f in floors if f[0] >= i]
        target = x[i]
        if floors and np.isfinite(target):
            target = max(target, max(f[1] for f in floors))
        if np.isfinite(target) and (np.isnan(held) or abs(target - held) > band):
            held = float(target)
            changes.append(d)
        vals.append(held)
    return (pd.Series(vals, index=raw.index).fillna(0.0), pd.DatetimeIndex(changes), pd.DatetimeIndex(shocks))


@register_signal
class SpyVolTargetShockFreeze(SpyVolTarget):
    """B1 with a no-de-risk freeze after a SPY shock day (NS-3)."""
    name = "spy_voltarget_shockfreeze"
    default_params: dict[str, Any] = {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH",
                                      "shock_threshold": -0.03, "freeze_sessions": 5}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        raw, _ = self.raw_exposure(data)
        r = data.close["SPY"].pct_change(fill_method=None)
        held, changes, shocks = shock_freeze_exposure(raw, r, p["band"], float(p["shock_threshold"]),
                                                      int(p["freeze_sessions"]))
        self.rebalance = changes
        self.shock_dates = shocks
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = held
        if p["cash_symbol"] in w.columns:
            w[p["cash_symbol"]] = np.where(held.index >= (changes[0] if len(changes) else held.index[-1]),
                                           1.0 - held, 0.0)
        return w
