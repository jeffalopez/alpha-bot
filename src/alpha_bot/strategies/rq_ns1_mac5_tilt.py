"""NS-1 (research queue `ns1-mac5-tilt`, preregs `research/prereg/ns1-mac5-tilt.md` and `ns1-mac5-tilt-vix.md`):
an index 5-day reversal tilt, a long-only SPY/cash overlay. Spec: research/topics/news-shocks.md → *Testable
hypotheses (ranked)* → NS-1 (Baltussen-van Bekkum-Da JFE 2019 MAC(5); Nagel RFS 2012 for the VIX condition).

At the close of each session t (daily decision, filled at the next open by the engine):

- r_t = close_t / close_{t-1} - 1 (SPY total return), r_{-1} = r_t the latest known return.
- Contrarian MAC(5) score s_t = -(4 r_{-1} + 3 r_{-2} + 2 r_{-3} + r_{-4}) / 10 (price minus its 5-day mean,
  sign flipped: positive after a 5-day loss).
- sigma_t = std of r over the 60 sessions ending at t; z_t = s_t / sigma_t.
- w_t = clip(base + k z_t, w_min, w_max) = clip(0.9 + k z_t, 0.7, 1.0) in SPY, 1 - w_t in `cash_symbol`.
- VIX-conditioned variant (`vix_condition=True`): the tilt applies only when VIXCLS_t > the median of the 252
  VIX closes ending at t (Nagel: liquidity-provision returns are high when VIX is high); otherwise w_t = base.

Every input is a trailing window ending at t, so row t uses only data <= t (checked by `check_no_lookahead`).
Rows before the 60-session (and, for the VIX variant, 252-observation) warm-up hold nothing. The VIX column is a
signal only (weight 0); a FRED gap is carried forward at most 5 sessions.

k = 0.18 is a scale convention fixed from the spec's band, not estimated on any data: under iid returns
sd(z) = sqrt(4^2+3^2+2^2+1^2)/10 = 0.548, so k = 0.1/0.548 ~ 0.18 moves w by 0.1 (base -> cap) for a 1-sd
signal and reaches the 0.7 floor at -2 sd.
"""
from __future__ import annotations

from typing import Any, ClassVar

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import SignalStrategy, register_signal

MAC_WEIGHTS = (4.0, 3.0, 2.0, 1.0)     # on r_{-1} .. r_{-4}
K_DEFAULT = 0.18
VIX_FFILL_LIMIT = 5


def mac5_contrarian(close: pd.Series) -> pd.Series:
    """s_t = -(4 r_t + 3 r_{t-1} + 2 r_{t-2} + r_{t-3}) / 10, NaN until four returns exist."""
    r = close.pct_change(fill_method=None)
    acc = sum(w * r.shift(i) for i, w in enumerate(MAC_WEIGHTS))
    return -acc / 10.0


def tilt_exposure(close: pd.Series, k: float, base: float, w_min: float, w_max: float, vol_window: int,
                  vix: pd.Series | None = None, vix_window: int = 252) -> pd.Series:
    """SPY weight per row (NaN during warm-up). `vix` given → tilt only when VIX > its trailing median."""
    r = close.pct_change(fill_method=None)
    sigma = r.rolling(vol_window, min_periods=vol_window).std()
    z = mac5_contrarian(close) / sigma.where(sigma > 0)
    w = (base + k * z).clip(lower=w_min, upper=w_max)
    if vix is not None:
        v = vix.reindex(close.index).ffill(limit=VIX_FFILL_LIMIT)
        med = v.rolling(vix_window, min_periods=vix_window).median()
        on = v > med
        valid = v.notna() & med.notna()
        w = w.where(on, base).where(valid & w.notna())
    return w


@register_signal
class Mac5ReversalTilt(SignalStrategy):
    """NS-1 plain: SPY weight clip(0.9 + k * MAC5_contrarian / sigma60, 0.7, 1.0), rest cash, daily."""
    name = "ns1_mac5_tilt"
    rebalance: Any = "daily"
    vix_condition: ClassVar[bool] = False
    default_params: ClassVar[dict[str, Any]] = {"k": K_DEFAULT, "base": 0.9, "w_min": 0.7, "w_max": 1.0,
                                                "vol_window": 60, "cash_symbol": "CASH"}

    def exposure(self, data: Panels) -> pd.Series:
        p = self.params
        vix = data.close[p["vix_symbol"]] if self.vix_condition else None
        return tilt_exposure(data.close["SPY"], p["k"], p["base"], p["w_min"], p["w_max"], p["vol_window"],
                             vix, p.get("vix_window", 252))

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w_spy = self.exposure(data)
        ok = w_spy.notna() & data.close["SPY"].notna()
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = np.where(ok, w_spy, 0.0)
        cash = self.params["cash_symbol"]
        if cash in w.columns:
            w[cash] = np.where(ok, 1.0 - w["SPY"], 0.0)
        return w


@register_signal
class Mac5ReversalTiltVix(Mac5ReversalTilt):
    """NS-1 VIX-conditioned: the plain tilt only when VIXCLS > its trailing 252-observation median, else 0.9."""
    name = "ns1_mac5_tilt_vix"
    vix_condition: ClassVar[bool] = True
    default_params: ClassVar[dict[str, Any]] = {**Mac5ReversalTilt.default_params, "vix_window": 252,
                                                "vix_symbol": "VIX"}
