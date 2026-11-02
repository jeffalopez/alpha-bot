"""SB "super bot" combinations (pre-registration `research/prereg/superbot_2026-11.md`, committed before any run).

No new signal logic: both strategies compose registered pieces only.

- `SuperbotCore` (`superbot_core`, unlevered): the R4-1 `CorePortfolio` weights; optionally `tilt` × its SPY weight
  moved to a small-cap-value fund (SCV-1's tilt; the core's SPY signals are unchanged, only the vehicle changes);
  optionally a `gold_share` GLD sleeve with C2's mechanics (`drifting_two_sleeve_fraction`: capital fractions drift
  with each sleeve's returns, reset at month-ends and on > `drift_band` drift; base alone before gold has a price).
- `SuperbotGrowth` (`superbot_growth`): R7-1 `CoreGrowth` unchanged (σ* 20%, gross cap 2.5, leveraged funds, no
  borrowing) applied to a `SuperbotCore` base instead of the bare core. The small-value leg has no leveraged fund, so
  it is a 1× leg (like DBC).

Research uses `scv_symbol="SCV"` (the Ken French SMALL HiBM daily sleeve net of fees, built by
`scripts/superbot_2026_11.py`) and `cash_symbol="CASH"`; live would use AVUV (or IJS) and BIL.
Every row uses data ≤ t (tests call `check_no_lookahead` and an end-to-end truncation check).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS, _simulate
from alpha_bot.strategies.round4 import CASH_SYMBOL, R3_1_FDM, CorePortfolio, drifting_two_sleeve_fraction
from alpha_bot.strategies.round7 import CoreGrowth
from alpha_bot.strategies.signal import SignalStrategy, register_signal

SCV_SYMBOL = "SCV"          # research sleeve; AVUV / IJS live
TILT = 0.25                 # SCV-1's registered tilt
GOLD_SHARE = 0.20           # C2's registered gold sleeve (1 − b1_share)
DRIFT_BAND = 0.05           # C2's drift band


def tilt_equity(w: pd.DataFrame, available: pd.Series, tilt: float, spy: str = "SPY",
                scv: str = SCV_SYMBOL) -> pd.DataFrame:
    """Move `tilt` × w[spy] to `scv` on rows where the SCV fund has a price (`available`). Weights stay ≥ 0 and
    their row sums are unchanged."""
    out = w.copy()
    if scv not in out.columns:
        out[scv] = 0.0
    if tilt <= 0 or spy not in out.columns:
        return out
    move = out[spy].clip(lower=0.0) * float(tilt) * available.reindex(out.index).fillna(False).astype(float)
    out[spy] = out[spy] - move
    out[scv] = out[scv] + move
    return out


@register_signal
class SuperbotCore(SignalStrategy):
    """Composed base: R4-1 core, SCV tilt on its SPY leg, C2-style gold sleeve (prereg superbot_2026-11.md).
    Defaults = SB-2 (core + 20% gold, no tilt)."""
    name = "superbot_core"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "slippage_bps": 5.0, "tilt": 0.0,
                      "gold_share": GOLD_SHARE, "scv_symbol": SCV_SYMBOL, "gold_symbol": "GLD",
                      "drift_band": DRIFT_BAND}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        if not (0.0 <= float(p["tilt"]) <= 1.0 and 0.0 <= float(p["gold_share"]) < 1.0):
            raise ValueError(f"{self.name}: tilt must be in [0, 1] and gold_share in [0, 1)")
        self.core = CorePortfolio(cash_symbol=p["cash_symbol"], fdm=p["fdm"], slippage_bps=p["slippage_bps"])
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        cash, scv, gold = p["cash_symbol"], p["scv_symbol"], p["gold_symbol"]
        core_syms = [s for s in [*TREND_ASSETS, cash] if s in data.symbols]
        w = self.core.weights(data.select(core_syms))
        reb = pd.DatetimeIndex(self.core.rebalance)
        has_scv = scv in data.symbols and float(p["tilt"]) > 0
        if has_scv:
            w = tilt_equity(w, data.close[scv].notna(), float(p["tilt"]), scv=scv)
        sub = [*core_syms, scv] if has_scv else core_syms
        w = w.reindex(columns=sub, fill_value=0.0)
        resets = pd.DatetimeIndex([])
        frac = pd.Series(1.0, index=data.index)
        if float(p["gold_share"]) > 0 and gold in data.symbols:
            r_a = _simulate(w, data.select(sub), reb, p["slippage_bps"])
            g = data.close[gold]
            live = g.notna() & (w.sum(axis=1) > 0)
            frac, resets = drifting_two_sleeve_fraction(r_a, g.pct_change(fill_method=None), live,
                                                        1.0 - float(p["gold_share"]), month_end_decisions(data),
                                                        float(p["drift_band"]))
            w = w.mul(frac, axis=0)
            w[gold] = w[gold] + (1.0 - frac)
        self.rebalance = reb.union(resets)
        self.last = {"core_rebalance": reb, "gold_resets": resets, "frac_core": frac}
        return w.reindex(columns=data.symbols, fill_value=0.0)


@register_signal
class SuperbotGrowth(CoreGrowth):
    """R7-1 `CoreGrowth` (unchanged) on a `SuperbotCore` base. Defaults = SB-1 (25% SCV tilt, no gold sleeve);
    SB-3 = `SuperbotGrowth(gold_share=0.2)`."""
    name = "superbot_growth"
    default_params = {**CoreGrowth.default_params, "tilt": TILT, "gold_share": 0.0, "scv_symbol": SCV_SYMBOL,
                      "gold_symbol": "GLD", "drift_band": DRIFT_BAND}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        self.core = SuperbotCore(cash_symbol=p["cash_symbol"], fdm=p["fdm"], slippage_bps=p["slippage_bps"],
                                 tilt=p["tilt"], gold_share=p["gold_share"], scv_symbol=p["scv_symbol"],
                                 gold_symbol=p["gold_symbol"], drift_band=p["drift_band"])
