"""Robustness-gate builders for the R4-1 core portfolio (ISSUES.md → Decisions, "Extra robustness gates
before holdout look #2"). Nothing here is a new strategy: every function rebuilds the frozen
`round4.core_portfolio()` with one input moved, for the pre-committed gates only.

- `core_variant(...)`: the core with σ_target / vol window / budgets moved (G-plateau neighbors).
  σ_target and the vol window are applied to **both** equity-timing sleeves (B1 `spy_voltarget` and
  R3-1 `spy_carver`, whose frozen values are both 16% / 20 days); the trend sleeve has neither.
- `bucket_budgets(equity_share)`: fixed budgets with the equity-timing bucket at `equity_share`, split
  2:1 between B1 and R3-1 as in the registration (0.6 → 40/20/40).
- `SymbolSwap(inner, symbol)`: run a sleeve that hard-codes "SPY" (B1, R3-1) on another symbol: the
  sleeve sees `symbol`'s bars under the name "SPY", and its "SPY" weight is mapped back to `symbol`.
  Used by `country_core()` (G-international: a country ETF in place of SPY in the B1 and R3-1 sleeves,
  trend sleeve unchanged).

All weights stay causal (each wrapped sleeve is causal; tests call `check_no_lookahead`).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.portfolio.allocator import AllocatorConfig, PortfolioStrategy
from alpha_bot.strategies.library import SIGMA_TARGET, SpyVolTarget
from alpha_bot.strategies.round3 import EtfTrendSleeve, SpyCarver
from alpha_bot.strategies.round4 import CASH_SYMBOL, CORE_ALLOCATOR, CORE_BUDGETS
from alpha_bot.strategies.signal import SignalStrategy

CORE_EQUITY_SHARE = CORE_BUDGETS["b1"] + CORE_BUDGETS["carver"]      # 0.6
CORE_VOL_WINDOW = 20


def bucket_budgets(equity_share: float) -> dict[str, float]:
    """{"b1", "carver", "trend"} budgets: equity-timing bucket = `equity_share`, split B1:R3-1 = 2:1."""
    if not 0.0 < equity_share < 1.0:
        raise ValueError("equity_share must be in (0, 1)")
    return {"b1": equity_share * 2 / 3, "carver": equity_share / 3, "trend": 1.0 - equity_share}


class SymbolSwap(SignalStrategy):
    """Run `inner` (a sleeve that trades "SPY" and `cash_symbol`) on `symbol` instead of SPY.

    The inner sleeve gets a two-column view [symbol → "SPY", cash]; its output "SPY" column becomes
    `symbol`, all other columns of `data` get 0. `rebalance` mirrors the inner sleeve's decision dates
    after each `weights()` call. Not registered (built from a sleeve object)."""

    name = "symbol_swap"
    rebalance: Any = "daily"

    def __init__(self, inner: SignalStrategy, symbol: str) -> None:
        self.inner = inner
        self.symbol = symbol
        self.cash_symbol = inner.params.get("cash_symbol", CASH_SYMBOL)
        self.name = f"{inner.name}@{symbol}"
        self.params = {**inner.params, "symbol": symbol}
        self.rebalance = inner.rebalance

    def view(self, data: Panels) -> Panels:
        """[symbol, cash] bars with `symbol` renamed to "SPY" (meta, benchmark and calendar kept)."""
        cols = [self.symbol] + ([self.cash_symbol] if self.cash_symbol in data.symbols else [])
        sub = data.select(cols)
        ren = {self.symbol: "SPY"}
        return replace(sub, **{f: getattr(sub, f).rename(columns=ren) for f in FIELDS},
                       universe=None if sub.universe is None else sub.universe.rename(columns=ren))

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        if self.symbol not in data.symbols:
            raise KeyError(f"{self.name}: {self.symbol!r} not in the panel")
        w = self.inner.weights(self.view(data), fundamentals)
        self.rebalance = self.inner.rebalance
        return w.rename(columns={"SPY": self.symbol}).reindex(columns=data.symbols, fill_value=0.0)


def core_sleeves(fdm: float, *, sigma_target: float = SIGMA_TARGET, vol_window: int = CORE_VOL_WINDOW,
                 equity_symbol: str = "SPY") -> dict[str, SignalStrategy]:
    """The three core sleeves (frozen except for the arguments). `equity_symbol` ≠ SPY swaps the
    equity-timing sleeves onto that symbol; the trend sleeve is always the frozen SPY/EFA/IEF/TLT/GLD/DBC."""
    b1: SignalStrategy = SpyVolTarget(cash_symbol=CASH_SYMBOL, sigma_target=sigma_target, vol_window=vol_window)
    carver: SignalStrategy = SpyCarver(fdm=fdm, cash_symbol=CASH_SYMBOL, sigma_target=sigma_target,
                                       vol_window=vol_window)
    if equity_symbol != "SPY":
        b1, carver = SymbolSwap(b1, equity_symbol), SymbolSwap(carver, equity_symbol)
    return {"b1": b1, "carver": carver, "trend": EtfTrendSleeve(cash_symbol=CASH_SYMBOL)}


def core_variant(fdm: float, *, sigma_target: float = SIGMA_TARGET, vol_window: int = CORE_VOL_WINDOW,
                 equity_share: float = CORE_EQUITY_SHARE, equity_symbol: str = "SPY",
                 slippage_bps: float = 5.0, name: str = "core_portfolio") -> PortfolioStrategy:
    """`core_portfolio(fdm)` with one or more pre-committed inputs moved. With every default it is the
    registered core (same sleeves, `CORE_ALLOCATOR`, 5-bps sleeve simulations)."""
    budgets = bucket_budgets(equity_share)
    config: AllocatorConfig = (CORE_ALLOCATOR if abs(equity_share - CORE_EQUITY_SHARE) < 1e-12
                               else replace(CORE_ALLOCATOR, risk_budgets=budgets))
    sleeves = core_sleeves(fdm, sigma_target=sigma_target, vol_window=vol_window, equity_symbol=equity_symbol)
    return PortfolioStrategy(sleeves, config, slippage_bps=slippage_bps, name=name)


def country_core(fdm: float, country: str, *, slippage_bps: float = 5.0) -> PortfolioStrategy:
    """G-international: the frozen core with `country` in place of SPY in the B1 and R3-1 sleeves."""
    return core_variant(fdm, equity_symbol=country, slippage_bps=slippage_bps, name="core_portfolio_intl")


# Pre-committed G-plateau neighbors (ISSUES.md): each moves one free parameter by ±25% from the center.
PLATEAU_NEIGHBORS: dict[str, dict[str, Any]] = {
    "sigma_target=12%": {"sigma_target": 0.12},
    "sigma_target=20%": {"sigma_target": 0.20},
    "budgets 70/30 (equity bucket/trend)": {"equity_share": 0.7},
    "budgets 50/50 (equity bucket/trend)": {"equity_share": 0.5},
    "vol_window=15": {"vol_window": 15},
    "vol_window=25": {"vol_window": 25},
}
