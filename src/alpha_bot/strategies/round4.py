"""Round-4 confirmation trials (ETF level). Pre-registrations: `research/prereg/round2_b1_gold.md`
(C2) and `research/prereg/round4_core_portfolio.md` (R4-1).

- **C2 `b1_gold`**: 80% B1 sleeve (unchanged `spy_voltarget`: 16% target, 20-day vol, cap 1, 0.10
  band, remainder in cash) + 20% GLD. The sleeve capital fractions drift with each sleeve's own
  returns and are reset to 80/20 at every month-end close, and at any close where B1's drifted
  fraction is more than `drift_band` (5 pp) from 80%. B1's own exposure-change days are also trade
  days (they move SPY/cash inside the B1 sleeve). Before the gold symbol has a price, the portfolio
  is B1 alone.
- **R4-1 `core_portfolio`** (`core_portfolio()` factory; also registered as the `CorePortfolio` signal
  strategy of the same name, for the paper engine, the virtual runner and the holdout CLI): the allocator
  (`portfolio/allocator.py`, method "blend" = ½ fixed budgets + ½ Ledoit-Wolf inverse-vol, quarterly
  evaluation, 5% band, no portfolio vol overlay) over three sleeves: B1 `spy_voltarget`, R3-1
  `spy_carver` and the R3-2 `etf_trend_sleeve`, with fixed budgets `CORE_BUDGETS` (40/20/40).

All weight rows use data ≤ t only (tests call `check_no_lookahead`). Month-ends come from
`data.meta["calendar"]` when present (see `library.month_end_decisions`).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.portfolio.allocator import AllocatorConfig, PortfolioStrategy
from alpha_bot.strategies.library import SpyVolTarget, month_end_decisions
from alpha_bot.strategies.round3 import EtfTrendSleeve, SpyCarver, _simulate
from alpha_bot.strategies.signal import SignalStrategy, register_signal

CASH_SYMBOL = "CASH"
# R3-1's FDM, estimated once on VFINX before 1993-01-29 (`round3.estimate_fdm`; the value used by the R3-1
# and R4-1 trials, and slot3's `fdm` in config/paper_slots.yml). Frozen: live/holdout data can't reach 1993.
R3_1_FDM = 1.131574531594665


# ------------------------------------------------------------------ C2
def drifting_two_sleeve_fraction(r_a: pd.Series, r_b: pd.Series, live: pd.Series, target: float,
                                 resets: pd.DatetimeIndex, band: float) -> tuple[pd.Series, pd.DatetimeIndex]:
    """Capital fraction of sleeve A at each close (after any reset) for a two-sleeve portfolio.

    The fraction drifts with the sleeves' close-to-close returns (NaN = 0%). On sessions where
    `live` is True it is reset to `target` at every date in `resets` and whenever it has drifted
    more than `band` from `target`; the first live session always resets. While not live (e.g.
    before sleeve B has a price) the fraction is 1.0 (all in A). Causal: row t uses returns ≤ t.
    Returns (fraction, reset dates)."""
    ra = r_a.fillna(0.0).to_numpy(dtype=float)
    rb = r_b.fillna(0.0).to_numpy(dtype=float)
    lv = live.fillna(False).to_numpy(dtype=bool)
    reset_set = set(pd.DatetimeIndex(resets))
    out = np.ones(len(ra))
    changes = []
    a: float | None = None
    for i, d in enumerate(r_a.index):
        if not lv[i]:
            a = None
            continue
        if a is not None:
            ga, gb = a * (1 + ra[i]), (1 - a) * (1 + rb[i])
            a = ga / (ga + gb) if ga + gb > 0 else a
        if a is None or d in reset_set or abs(a - target) > band:
            a = target
            changes.append(d)
        out[i] = a
    return pd.Series(out, index=r_a.index, name="frac_a"), pd.DatetimeIndex(changes)


@register_signal
class B1Gold(SignalStrategy):
    """C2: B1 sleeve at 80% + GLD at 20%, reset monthly or on > 5 pp drift (prereg round2_b1_gold.md)."""
    name = "b1_gold"
    rebalance: Any = "monthly"
    default_params = {"b1_share": 0.8, "gold_symbol": "GLD", "drift_band": 0.05, "cash_symbol": CASH_SYMBOL,
                      "slippage_bps": 5.0}

    def components(self, data: Panels) -> dict[str, Any]:
        p = self.params
        cash, gold = p["cash_symbol"], p["gold_symbol"]
        b1 = SpyVolTarget(cash_symbol=cash)
        b1_w = b1.weights(data.select(["SPY", cash])).reindex(columns=data.symbols, fill_value=0.0)
        r_b1 = _simulate(b1_w, data, b1.rebalance, p["slippage_bps"])
        g = data.close[gold]
        r_g = g.pct_change(fill_method=None)
        live = g.notna() & (b1_w.sum(axis=1) > 0)
        frac, resets = drifting_two_sleeve_fraction(r_b1, r_g, live, p["b1_share"], month_end_decisions(data),
                                                    p["drift_band"])
        return {"b1_w": b1_w, "b1_changes": b1.rebalance, "frac_b1": frac, "resets": resets, "r_b1": r_b1,
                "r_gold": r_g}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        c = self.components(data)
        a = c["frac_b1"]
        w = c["b1_w"].mul(a, axis=0)
        w[self.params["gold_symbol"]] = w[self.params["gold_symbol"]] + (1.0 - a)
        self.rebalance = c["resets"].union(c["b1_changes"])
        return w


# ------------------------------------------------------------------ R4-1
CORE_BUDGETS: dict[str, float] = {"b1": 0.4, "carver": 0.2, "trend": 0.4}
CORE_ALLOCATOR = AllocatorConfig(method="blend", risk_budgets=CORE_BUDGETS, blend=0.5, cov_window=252,
                                 min_obs=63, band=0.05, vol_target=None, cash_symbol=CASH_SYMBOL)


def core_portfolio(fdm: float | None = None, *, slippage_bps: float = 5.0,
                   config: AllocatorConfig = CORE_ALLOCATOR) -> PortfolioStrategy:
    """R4-1 core portfolio: B1 + R3-1 + R3-2 sleeve through the allocator (frozen config).
    `fdm` = R3-1's frozen FDM (None: estimated from the data before 1993-01-29, as in R3-1).
    `slippage_bps` is the cost used for the sleeves' own simulated returns (allocator inputs)."""
    sleeves: dict[str, SignalStrategy] = {
        "b1": SpyVolTarget(cash_symbol=CASH_SYMBOL),
        "carver": SpyCarver(fdm=fdm, cash_symbol=CASH_SYMBOL),
        "trend": EtfTrendSleeve(cash_symbol=CASH_SYMBOL),
    }
    return PortfolioStrategy(sleeves, config, slippage_bps=slippage_bps, name="core_portfolio")


@register_signal
class CorePortfolio(SignalStrategy):
    """R4-1 `core_portfolio` as a registered `SignalStrategy`, loadable by name (paper engine, virtual
    forward runner, holdout CLI). Same frozen spec as `core_portfolio()`: sleeves B1 / R3-1 / trend
    sleeve, budgets `CORE_BUDGETS`, `CORE_ALLOCATOR` (blend 0.5, quarterly, 5% band, no overlay).
    Params bind only the cash asset (`CASH` in research, `BIL` live), R3-1's FDM (frozen at `R3_1_FDM`;
    None re-estimates it, which needs pre-1993 data) and the cost of the sleeves' own simulations.
    Parity with `core_portfolio()` is tested on synthetic data and on PRE_DEV/DEV longhist data."""
    name = "core_portfolio"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "slippage_bps": 5.0}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        cash = p["cash_symbol"]
        sleeves: dict[str, SignalStrategy] = {
            "b1": SpyVolTarget(cash_symbol=cash),
            "carver": SpyCarver(fdm=p["fdm"], cash_symbol=cash),
            "trend": EtfTrendSleeve(cash_symbol=cash),
        }
        self.portfolio = PortfolioStrategy(sleeves, replace(CORE_ALLOCATOR, cash_symbol=cash),
                                           slippage_bps=p["slippage_bps"], name=self.name)
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w = self.portfolio.weights(data, fundamentals)
        self.rebalance = self.portfolio.rebalance
        self.last = self.portfolio.last
        return w
