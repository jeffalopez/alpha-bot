"""Round-5 confirmation trial (ETF level): does more breadth help the trend sleeve?
Pre-registration: `research/prereg/round5_broad_trend.md`.

- **R5-1 `broad_trend_sleeve`**: the R3-2 trend rule (`round3.trend_on`: mean over 1/3/6/12 months
  of ETF return − cash return > 0 → on) on 33 US-listed ETFs in 9 asset groups (`TREND_GROUPS`).
  Base weights are Carver-style handcrafted on vol-normalized assets, without a correlation
  adjustment: risk weight 1/G × 1/n_g for each eligible ETF (G groups with ≥ 1 eligible ETF, n_g
  eligible ETFs in its group), capital ∝ risk weight / σ₆₃ (`group_risk_weights`). So within a group
  the ETFs are inverse-vol weighted and every group carries the same standalone risk
  Σ_{i∈g} bᵢσᵢ. Sleeve weight = base × on; "off" weight sits in cash. Monthly, long-only, gross ≤ 1.
  With one ETF per group this is exactly R3-2's `etf_trend_sleeve`.
- **`b1_broad_blend`** (secondary): R3-2's `b1_trend_blend` (B1 + sleeve at 70/30 risk) with the
  broad sleeve in place of the six-ETF one.

Inception handling: an ETF is eligible only once its trend signal (≥ 252 sessions of its own
history) and its 63-session vol exist and it has a close on the decision day. Until then it has
zero weight and doesn't count in its group; a group with no eligible ETF gets no budget.

All weight rows use data ≤ t only (tests call `check_no_lookahead`). Month-end decisions use
`data.meta["calendar"]` when present (see `library.month_end_decisions`).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.round3 import TRADING_DAYS, TREND_HORIZONS, B1TrendBlend, trend_on
from alpha_bot.strategies.signal import SignalStrategy, register_signal

# Fixed in the pre-registration (inceptions verified 2026-10-31; all ≤ 2007-06).
TREND_GROUPS: dict[str, tuple[str, ...]] = {
    "us_equity": ("SPY", "QQQ", "IWM", "MDY"),
    "intl_developed": ("EFA", "EWJ", "EWG", "EWU", "EWC", "EWA"),
    "emerging": ("EEM", "EWZ", "FXI"),
    "us_sectors": ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"),
    "real_estate": ("VNQ",),
    "treasuries": ("SHY", "IEF", "TLT", "TIP"),
    "credit": ("LQD", "HYG"),
    "commodities": ("GLD", "SLV", "DBC"),
    "usd": ("UUP",),
}
BROAD_ASSETS: tuple[str, ...] = tuple(a for g in TREND_GROUPS.values() for a in g)
EQUITY_GROUPS = ("us_equity", "intl_developed", "emerging", "us_sectors", "real_estate")


def asset_group(groups: dict[str, tuple[str, ...]]) -> dict[str, str]:
    """ETF → group name (each ETF in exactly one group)."""
    out: dict[str, str] = {}
    for g, members in groups.items():
        for a in members:
            if a in out:
                raise ValueError(f"{a} is in two groups ({out[a]}, {g})")
            out[a] = g
    return out


def group_risk_weights(vol: pd.DataFrame, eligible: pd.DataFrame, groups: dict[str, tuple[str, ...]]
                       ) -> pd.DataFrame:
    """Handcrafted capital base weights (rows sum to 1 where any ETF is eligible, else 0).

    Risk weight rᵢ = 1/G × 1/n_g for eligible ETF i in group g (G = groups with ≥ 1 eligible ETF,
    n_g = eligible ETFs in g); capital bᵢ = (rᵢ/σᵢ) / Σⱼ(rⱼ/σⱼ). Columns of `vol` not in any group get 0.
    Each row uses the same row of `vol`/`eligible` only."""
    cols = list(vol.columns)
    elig = eligible.reindex(index=vol.index, columns=cols).fillna(False).astype(bool) & vol.notna() & (vol > 0)
    risk = pd.DataFrame(0.0, index=vol.index, columns=cols)
    n_groups = pd.Series(0.0, index=vol.index)
    for members in groups.values():
        m = [a for a in members if a in cols]
        if not m:
            continue
        n = elig[m].sum(axis=1)
        n_groups += (n > 0).astype(float)
        risk[m] = elig[m].astype(float).div(n.where(n > 0), axis=0).fillna(0.0)
    risk = risk.div(n_groups.where(n_groups > 0), axis=0).fillna(0.0)
    k = (risk / vol.where(elig)).fillna(0.0)
    tot = k.sum(axis=1)
    return k.div(tot.where(tot > 0), axis=0).fillna(0.0)


@register_signal
class BroadTrendSleeve(SignalStrategy):
    """R5-1 sleeve: month-end weights = handcrafted group-risk base (eligible ETFs) × trend-on; rest in cash."""
    name = "broad_trend_sleeve"
    rebalance: Any = "monthly"
    default_params = {"groups": TREND_GROUPS, "cash_symbol": "CASH", "horizons": TREND_HORIZONS,
                      "vol_window": 63}

    def components(self, data: Panels) -> dict[str, pd.DataFrame]:
        """Daily panels (every session; decisions use month-end rows): close-based trend `on`,
        annualized `vol`, `eligible`, handcrafted `base` weights, sleeve `w` (base × on)."""
        p = self.params
        groups = {g: tuple(a for a in m if a in data.symbols) for g, m in p["groups"].items()}
        assets = [a for m in groups.values() for a in m]
        close = data.close[assets]
        on = trend_on(close, data.close[p["cash_symbol"]], p["horizons"])
        vol = close.pct_change(fill_method=None).rolling(p["vol_window"], min_periods=p["vol_window"]).std() \
            * math.sqrt(TRADING_DAYS)
        eligible = on.notna() & vol.notna() & (vol > 0) & close.notna()
        base = group_risk_weights(vol, eligible, groups)
        return {"on": on, "vol": vol, "eligible": eligible, "base": base, "w": base * on.fillna(0.0),
                "groups": groups}

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        c = self.components(data)
        w = c["w"]
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        out[list(w.columns)] = w
        cash = self.params["cash_symbol"]
        out[cash] = np.where(c["eligible"].any(axis=1), 1.0 - w.sum(axis=1), 0.0)
        return out.loc[month_end_decisions(data)]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index)


@register_signal
class B1BroadBlend(B1TrendBlend):
    """R5-1 secondary: B1 + `broad_trend_sleeve` at the R3-2 blend's 70/30 risk weights (same machinery)."""
    name = "b1_broad_blend"
    rebalance: Any = "monthly"
    default_params = {**B1TrendBlend.default_params, "groups": TREND_GROUPS}

    def make_sleeve(self) -> SignalStrategy:
        p = self.params
        return BroadTrendSleeve(cash_symbol=p["cash_symbol"], vol_window=p["sleeve_vol_window"], groups=p["groups"])
