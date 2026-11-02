"""GEM-DUAL-MOM (research queue, prereg `research/prereg/gem-dual-mom.md`): Antonacci's Global Equity Momentum
(Dual Momentum Investing, 2014). 0 free parameters (the book's 12-month lookback).

At each month-end close t (`library.month_end_decisions`): R_x = close_t / close_{t-252} - 1 (total-return closes,
`lookback` = 252 sessions) for SPY, EFA and the T-bill index (`cash_symbol`). If R_SPY > R_cash (absolute
momentum), hold 100% of whichever of SPY / EFA has the higher R (relative momentum); otherwise hold 100% AGG
(`bond_symbol`). Held until the next month-end; the engine fills at the next open. Rows before the first
month-end with all three returns available are 0 (no position). Causal: row t uses closes <= t.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal


@register_signal
class GemDualMomentum(SignalStrategy):
    """Antonacci GEM: SPY vs T-bills (absolute), then SPY vs EFA (relative), else AGG (prereg gem-dual-mom.md)."""
    name = "gem_dual_mom"
    rebalance: Any = "monthly"
    default_params = {"us_symbol": "SPY", "intl_symbol": "EFA", "bond_symbol": "AGG", "cash_symbol": "CASH",
                      "lookback": 252}

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        us, intl, bond, cash = p["us_symbol"], p["intl_symbol"], p["bond_symbol"], p["cash_symbol"]
        c = data.close[[us, intl, cash]]
        ret = c / c.shift(p["lookback"]) - 1.0
        dec = month_end_decisions(data)
        r = ret.loc[dec]
        ok = r.notna().all(axis=1) & data.close[bond].reindex(dec).notna()
        r = r[ok]
        out = pd.DataFrame(0.0, index=r.index, columns=data.symbols)
        risk_on = r[us] > r[cash]
        pick_us = r[us] >= r[intl]
        out.loc[risk_on & pick_us, us] = 1.0
        out.loc[risk_on & ~pick_us, intl] = 1.0
        out.loc[~risk_on, bond] = 1.0
        return out

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index)
