"""CORE-TRANCHE (research queue, prereg `research/prereg/core-tranche.md`): the frozen R4-1 core with its monthly
ETF trend sleeve split into `n_tranches` staggered tranches (Hoffstein-Sibears-Faber overlapping portfolios).

- `TranchedTrendSleeve`: `n_tranches` copies of the frozen `round3.EtfTrendSleeve` signal. Tranche k (k = 0..n-1)
  decides at the session `k * floor(21 / n)` sessions after each month-end decision session
  (`library.month_end_decisions`) and holds those weights until its next decision; before its first decision it
  holds cash. Sleeve weight = mean of the tranches' held weights. `rebalance` = union of all tranche decisions.
  With n = 1 it is exactly the frozen sleeve.
- `CoreTranche`: exactly `round4.CorePortfolio` (B1 / R3-1 / trend, budgets 40/20/40, `CORE_ALLOCATOR`) with the
  trend sleeve replaced by `TranchedTrendSleeve`.

Causal: every decision uses the frozen sleeve's signal at its own close (data <= t).
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.portfolio.allocator import PortfolioStrategy
from alpha_bot.strategies.library import SpyVolTarget, hold_between, month_end_decisions
from alpha_bot.strategies.round3 import (
    TRADING_DAYS,
    EtfTrendSleeve,
    SpyCarver,
    inverse_vol_weights,
    trend_on,
)
from alpha_bot.strategies.round4 import CASH_SYMBOL, CORE_ALLOCATOR, R3_1_FDM
from alpha_bot.strategies.signal import SignalStrategy, register_signal

MONTH_SESSIONS = 21


def tranche_offsets(n: int) -> list[int]:
    """Session offsets after each month-end: k * floor(21 / n), k = 0..n-1 (n=4: 0/5/10/15)."""
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MONTH_SESSIONS:
        raise ValueError("n_tranches must be an int in [1, 21]")
    step = MONTH_SESSIONS // n
    return [k * step for k in range(n)]


class TranchedTrendSleeve(EtfTrendSleeve):
    """R3-2 sleeve signal, held as `n_tranches` staggered monthly tranches (not registered: a core component)."""
    name = "etf_trend_sleeve_tranched"
    default_params = {**EtfTrendSleeve.default_params, "n_tranches": 4}

    def daily_targets(self, data: Panels) -> pd.DataFrame:
        """The frozen sleeve's target row for every session (EtfTrendSleeve.decision_weights before it keeps only
        the month-ends). Row t uses data <= t."""
        p = self.params
        assets = [a for a in p["assets"] if a in data.symbols]
        close = data.close[assets]
        on = trend_on(close, data.close[p["cash_symbol"]], p["horizons"])
        vol = close.pct_change(fill_method=None).rolling(p["vol_window"], min_periods=p["vol_window"]).std() \
            * math.sqrt(TRADING_DAYS)
        eligible = on.notna() & vol.notna() & (vol > 0) & close.notna()
        w = inverse_vol_weights(vol, eligible) * on.fillna(0.0)
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        out[assets] = w
        out[p["cash_symbol"]] = np.where(eligible.any(axis=1), 1.0 - w.sum(axis=1), 0.0)
        return out

    def tranche_decisions(self, data: Panels) -> list[pd.DatetimeIndex]:
        me = month_end_decisions(data)
        pos = data.index.get_indexer(me)
        pos = pos[pos >= 0]
        out = []
        for off in tranche_offsets(self.params["n_tranches"]):
            q = pos + off
            out.append(pd.DatetimeIndex(data.index[q[q < len(data.index)]]))
        return out

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        full = self.daily_targets(data)
        decs = self.tranche_decisions(data)
        cash = self.params["cash_symbol"]
        held = []
        for k, d in enumerate(decs):
            h = hold_between(full.loc[d], data.index)
            if k > 0 and len(d):                    # before tranche k's first decision: cash
                pre = data.index < d[0]
                h.loc[pre] = 0.0
                h.loc[pre, cash] = 1.0
            elif k > 0:
                h = h * 0.0
                h[cash] = 1.0
            held.append(h)
        w = held[0] if len(held) == 1 else sum(held) / len(held)
        self.rebalance = pd.DatetimeIndex(sorted(set().union(*[set(d) for d in decs])))
        return w


@register_signal
class CoreTranche(SignalStrategy):
    """R4-1 core with the trend sleeve held as `n_tranches` staggered tranches (prereg core-tranche.md)."""
    name = "core_tranche"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "slippage_bps": 5.0, "n_tranches": 4}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        tranche_offsets(p["n_tranches"])            # validate
        cash = p["cash_symbol"]
        sleeves: dict[str, SignalStrategy] = {
            "b1": SpyVolTarget(cash_symbol=cash),
            "carver": SpyCarver(fdm=p["fdm"], cash_symbol=cash),
            "trend": TranchedTrendSleeve(cash_symbol=cash, n_tranches=p["n_tranches"]),
        }
        self.portfolio = PortfolioStrategy(sleeves, replace(CORE_ALLOCATOR, cash_symbol=cash),
                                           slippage_bps=p["slippage_bps"], name=self.name)
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w = self.portfolio.weights(data, fundamentals)
        self.rebalance = self.portfolio.rebalance
        self.last = self.portfolio.last
        return w
