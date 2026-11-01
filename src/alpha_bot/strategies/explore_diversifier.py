"""D8 exploration: diversifier-first trend sleeve inside the frozen core.
Pre-registration: `research/prereg/explore_d8_diversifier_trend.md`.

- `select_crash_diversifiers`: the ex-ante asset rule. Monthly returns from month-end closes; SPY's worst
  months = SPY return ≤ its `quantile` (10%); an asset qualifies iff it has ≥ `min_months` of those months
  and its Pearson correlation with SPY over them is ≤ `max_corr` (0).
- `diversifier_sleeve`: the frozen R3-2 trend rule (`EtfTrendSleeve`) on the selected assets.
- `diversifier_core`: the frozen R4-1 allocator over B1 / R3-1 / the D8 sleeve ("swap", primary), or
  B1 / R3-1 / R3-2 sleeve / D8 sleeve at 40/20/20/20 ("add", secondary).

Nothing here is estimated from returns except the trailing vols / covariances of the inherited rules; the
selection rule is applied once by the runner on data ≤ 2015-12-31.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

import numpy as np
import pandas as pd

from alpha_bot.portfolio.allocator import PortfolioStrategy
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import EtfTrendSleeve, SpyCarver
from alpha_bot.strategies.round4 import CASH_SYMBOL, CORE_ALLOCATOR, R3_1_FDM

# Non-equity groups of the R5-1 universe (treasuries, credit, commodities, usd); equity-like groups excluded.
CANDIDATE_POOL: tuple[str, ...] = ("SHY", "IEF", "TLT", "TIP", "LQD", "HYG", "GLD", "SLV", "DBC", "UUP")
LIVE_ONLY_UNTESTED: tuple[str, ...] = ("DBMF", "KMLM")   # no 1993–2015 data: cannot qualify
ADD_BUDGETS: dict[str, float] = {"b1": 0.4, "carver": 0.2, "trend": 0.2, "diversifier": 0.2}


def monthly_returns(close: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month returns from the last close ≤ each month end (NaN where either end is missing)."""
    me = close.resample("ME").last()
    return me / me.shift(1) - 1


def select_crash_diversifiers(close: pd.DataFrame, candidates: Iterable[str], *, benchmark: str = "SPY",
                              quantile: float = 0.10, max_corr: float = 0.0,
                              min_months: int = 8) -> tuple[list[str], pd.DataFrame]:
    """Apply the D8 rule. Returns (selected assets in candidate order, diagnostics table)."""
    m = monthly_returns(close)
    b = m[benchmark].dropna()
    thr = float(np.quantile(b.to_numpy(), quantile))
    worst = b.index[b.to_numpy() <= thr]
    rows = {}
    for a in candidates:
        if a not in m.columns:
            rows[a] = {"n_worst": 0, "corr": np.nan, "mean_worst": np.nan, "selected": False}
            continue
        j = pd.concat([m.loc[worst, a], b.loc[worst]], axis=1).dropna()
        n = len(j)
        c = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if n >= 3 else np.nan
        sel = bool(n >= min_months and np.isfinite(c) and c <= max_corr)
        rows[a] = {"n_worst": n, "corr": c, "mean_worst": float(j.iloc[:, 0].mean()) if n else np.nan,
                   "selected": sel}
    diag = pd.DataFrame(rows).T
    diag.attrs.update({"threshold": thr, "n_worst_months": len(worst), "first_month": str(b.index[0].date()),
                       "last_month": str(b.index[-1].date())})
    return [a for a in candidates if rows[a]["selected"]], diag


def diversifier_sleeve(assets: Iterable[str], cash_symbol: str = CASH_SYMBOL) -> EtfTrendSleeve:
    return EtfTrendSleeve(assets=tuple(assets), cash_symbol=cash_symbol)


def diversifier_core(assets: Iterable[str], mode: str = "swap", *, fdm: float = R3_1_FDM,
                     slippage_bps: float = 5.0, cash_symbol: str = CASH_SYMBOL) -> PortfolioStrategy:
    """D8-A (`mode="swap"`): core with the R3-2 sleeve replaced by the D8 sleeve, budgets 40/20/40.
    D8-B (`mode="add"`): four sleeves at 40/20/20/20. Allocator otherwise `CORE_ALLOCATOR`."""
    sleeves = {"b1": SpyVolTarget(cash_symbol=cash_symbol), "carver": SpyCarver(fdm=fdm, cash_symbol=cash_symbol)}
    if mode == "swap":
        sleeves["trend"] = diversifier_sleeve(assets, cash_symbol)
        cfg = replace(CORE_ALLOCATOR, cash_symbol=cash_symbol)
        name = "diversifier_core"
    elif mode == "add":
        sleeves["trend"] = EtfTrendSleeve(cash_symbol=cash_symbol)
        sleeves["diversifier"] = diversifier_sleeve(assets, cash_symbol)
        cfg = replace(CORE_ALLOCATOR, cash_symbol=cash_symbol, risk_budgets=ADD_BUDGETS)
        name = "diversifier_core_add"
    else:
        raise ValueError(f"mode must be 'swap' or 'add', not {mode!r}")
    return PortfolioStrategy(sleeves, cfg, slippage_bps=slippage_bps, name=name)
