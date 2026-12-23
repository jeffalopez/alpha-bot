"""FWD-MF (forward-only virtual twin, prereg `research/prereg/fwd_mf_2026-12.md`, committed before this code): SB-3
with a managed-futures fund sleeve inside its unlevered base, levered by the unchanged R7-1 growth engine.

- `SuperbotCoreMF` (`superbot_core_mf`): the `SuperbotCore` base (core + SCV tilt + gold sleeve, unchanged) as sleeve
  A and a managed-futures fund (`mf_symbol`, DBMF live) as sleeve B at `mf_share` of capital, with C2's two-sleeve
  mechanics (`round4.drifting_two_sleeve_fraction`: fractions drift with each sleeve's close-to-close returns, reset
  at month-end decisions and on > `drift_band` drift; all in the base while the fund has no price).
- `SuperbotGrowthMF` (`superbot_growth_mf`): `SuperbotGrowth` (= R7-1 `CoreGrowth`, σ* 20%, gross cap 2.5, leveraged
  funds, no borrowing) on a `SuperbotCoreMF` base. The fund has no leveraged version, so it is a 1× leg (as DBC/AVUV).

With `mf_share = 0` or no fund price, every weight equals SB-3's (tests). Causal: row t uses closes ≤ t.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import _simulate
from alpha_bot.strategies.round4 import drifting_two_sleeve_fraction
from alpha_bot.strategies.signal import register_signal
from alpha_bot.strategies.superbot import SuperbotCore, SuperbotGrowth

MF_SYMBOL = "DBMF"          # iMGP DBi Managed Futures Strategy ETF (SG CTA index replication)
MF_SHARE = 0.20             # Hurst-Ooi-Pedersen (JPM 2017) Exhibit 7: 20% of capital to trend


@register_signal
class SuperbotCoreMF(SuperbotCore):
    """`SuperbotCore` + a drifting managed-futures sleeve (prereg fwd_mf_2026-12.md). Defaults = SB-3's base
    (tilt 0.25, gold 0.20) + 20% DBMF."""
    name = "superbot_core_mf"
    default_params = {**SuperbotCore.default_params, "tilt": 0.25, "mf_symbol": MF_SYMBOL, "mf_share": MF_SHARE}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        if not 0.0 <= float(self.params["mf_share"]) < 1.0:
            raise ValueError(f"{self.name}: mf_share must be in [0, 1)")

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        mf = p["mf_symbol"]
        base_syms = [s for s in data.symbols if s != mf]
        d_base = data.select(base_syms)
        w = super().weights(d_base)                       # SB base; sets self.rebalance / self.last
        base_reb = pd.DatetimeIndex(self.rebalance)
        base_last = dict(self.last)
        frac = pd.Series(1.0, index=data.index)
        resets = pd.DatetimeIndex([])
        w = w.reindex(columns=data.symbols, fill_value=0.0)
        if float(p["mf_share"]) > 0 and mf in data.symbols:
            r_a = _simulate(w[base_syms], d_base, base_reb, p["slippage_bps"])
            f = data.close[mf]
            live = f.notna() & (w.sum(axis=1) > 0)
            frac, resets = drifting_two_sleeve_fraction(r_a, f.pct_change(fill_method=None), live,
                                                        1.0 - float(p["mf_share"]), month_end_decisions(data),
                                                        float(p["drift_band"]))
            w = w.mul(frac, axis=0)
            w[mf] = w[mf] + (1.0 - frac)
        self.rebalance = base_reb.union(resets)
        self.last = {**base_last, "mf_resets": resets, "frac_base": frac}
        return w


@register_signal
class SuperbotGrowthMF(SuperbotGrowth):
    """SB-3 (`SuperbotGrowth(gold_share=0.2)`) on a `SuperbotCoreMF` base: FWD-MF's `fwd_mf_sb3` twin."""
    name = "superbot_growth_mf"
    default_params = {**SuperbotGrowth.default_params, "gold_share": 0.2, "mf_symbol": MF_SYMBOL,
                      "mf_share": MF_SHARE}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        self.core = SuperbotCoreMF(cash_symbol=p["cash_symbol"], fdm=p["fdm"], slippage_bps=p["slippage_bps"],
                                   tilt=p["tilt"], gold_share=p["gold_share"], scv_symbol=p["scv_symbol"],
                                   gold_symbol=p["gold_symbol"], drift_band=p["drift_band"],
                                   mf_symbol=p["mf_symbol"], mf_share=p["mf_share"])
