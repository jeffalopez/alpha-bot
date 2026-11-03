"""Signal-based (cross-sectional) strategies for the vector engine.

A `SignalStrategy` computes a whole weights panel (dates × symbols) in one shot from price
panels and, optionally, a fundamentals object. Row t may use only data dated ≤ t: use
`.shift()`, `.rolling()` and similar trailing operations, never `.shift(-k)`, centered
windows, or full-sample statistics. The engine fills row t at the open of t+1.

`check_no_lookahead()` verifies this mechanically. It recomputes the strategy on data
truncated at several dates and checks that those rows don't change. Every new strategy
should have a test that calls it.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Any, ClassVar

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels


class SignalStrategy(ABC):
    """Base class. Subclasses set `name`, `default_params`, optionally `rebalance`, and implement
    `weights()`. Instantiate with keyword overrides: `MyStrat(top_n=30)`; `self.params` is the
    merged dict (logged to the trial registry)."""

    name: ClassVar[str]
    rebalance: ClassVar[str] = "monthly"            # "daily" | "weekly" | "monthly"
    default_params: ClassVar[dict[str, Any]] = {}
    # True for portfolios that hold (nearly) the whole universe at ~1/N (e.g. the EW-universe comparator): the
    # research harness then caps the rebalance band at a fraction of the smallest held weight
    # (`backtest.research.resolve_band`), so a 0.002 band can't skip entries/rebalances of 1/500 positions.
    band_scales_with_weight: ClassVar[bool] = False

    def __init__(self, **params: Any) -> None:
        unknown = set(params) - set(self.default_params)
        if unknown:
            raise TypeError(f"{self.name}: unknown params {sorted(unknown)}; allowed {sorted(self.default_params)}")
        self.params: dict[str, Any] = {**self.default_params, **params}

    @abstractmethod
    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Target weights, dates × symbols, indexed like `data.close`. Row t uses data ≤ t only."""

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Optional: the cross-sectional score panel (dates × symbols, higher = better, row t uses
        data ≤ t) behind `weights()`. Stock-selection strategies should implement it so
        `backtest.validation.cross_sectional_ic` can screen the signal over the whole universe."""
        raise NotImplementedError(f"{self.name} does not expose scores()")

    def __repr__(self) -> str:
        return f"{self.name}({self.params})"


_SIGNAL_REGISTRY: dict[str, type[SignalStrategy]] = {}


def register_signal(cls: type[SignalStrategy]) -> type[SignalStrategy]:
    if cls.name in _SIGNAL_REGISTRY and _SIGNAL_REGISTRY[cls.name] is not cls:
        raise ValueError(f"Signal strategy {cls.name!r} already registered")
    _SIGNAL_REGISTRY[cls.name] = cls
    return cls


def get_signal_strategy(name: str) -> type[SignalStrategy]:
    try:
        return _SIGNAL_REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown signal strategy {name!r}. Registered: {sorted(_SIGNAL_REGISTRY)}") from None


def signal_strategies() -> list[str]:
    return sorted(_SIGNAL_REGISTRY)


# ------------------------------------------------------------------ helpers
def market_trend_filter(close: pd.Series, window: int = 200) -> pd.Series:
    """True when `close` (e.g. SPY) is above its trailing `window`-session mean. False during warm-up."""
    sma = close.rolling(window, min_periods=window).mean()
    return (close > sma).fillna(False).astype(bool)


def trailing_volatility(close: pd.DataFrame, window: int = 60, min_periods: int | None = None) -> pd.DataFrame:
    """Annualized trailing std of daily returns, using data ≤ t."""
    rets = close.pct_change(fill_method=None)
    return rets.rolling(window, min_periods=min_periods or max(2, window // 2)).std() * math.sqrt(252)


def _cap_weights(W: np.ndarray, cap: float, iters: int = 50) -> np.ndarray:
    """Cap each weight at `cap` and redistribute the excess pro rata to the uncapped names in the
    same row. Rows where n × cap < row sum keep the leftover in cash."""
    W = W.copy()
    for _ in range(iters):
        excess = np.clip(W - cap, 0, None).sum(axis=1, keepdims=True)
        if excess.max() < 1e-12:
            break
        W = np.minimum(W, cap)
        room = (W > 0) & (W < cap - 1e-12)
        base = np.where(room, W, 0.0)
        tot = base.sum(axis=1, keepdims=True)
        W = W + np.where(tot > 0, excess * base / np.where(tot > 0, tot, 1), 0.0)
    return np.minimum(W, cap)


def scores_to_weights(
    scores: pd.DataFrame,
    *,
    top_n: int | None = None,
    top_quantile: float | None = None,
    weighting: str = "equal",
    vol: pd.DataFrame | None = None,
    max_weight: float | None = None,
    eligible: pd.DataFrame | None = None,
    trend_filter: pd.Series | None = None,
    gross: float = 1.0,
    min_names: int = 1,
) -> pd.DataFrame:
    """Turn a cross-sectional score panel (higher = better) into long-only weights, row by row.

    - Selection: `top_n` highest scores, or the top `top_quantile` fraction (e.g. 0.1 = top decile,
      at least one name). Exactly one of the two must be given. NaN scores and names where
      `eligible` is False are never selected.
    - weighting: "equal"; "score" (∝ max(score, 0), falling back to equal if all ≤ 0);
      "inverse_vol" (∝ 1/vol, `vol` panel required; names with NaN/≤0 vol are dropped).
    - Weights in a row sum to `gross`, then are capped at `max_weight` (excess redistributed,
      any remainder stays in cash).
    - `trend_filter`: bool Series by date; rows where it is False (or missing) go to all cash.
    - Rows with fewer than `min_names` selected names go to all cash.
    Each row depends only on the same row of the inputs, so the output is point-in-time if the
    inputs are.
    """
    if (top_n is None) == (top_quantile is None):
        raise ValueError("Give exactly one of top_n or top_quantile")
    s = scores.astype(float)
    if eligible is not None:
        s = s.where(eligible.reindex_like(s).fillna(False).astype(bool))
    if weighting == "inverse_vol":
        if vol is None:
            raise ValueError("weighting='inverse_vol' needs `vol`")
        v = vol.reindex_like(s)
        s = s.where(v > 0)
    s = s.replace([np.inf, -np.inf], np.nan)

    rank = s.rank(axis=1, ascending=False, method="first")
    if top_n is not None:
        selected = rank <= top_n
    else:
        count = s.notna().sum(axis=1)
        # − 1e-9: 100 × 0.07 = 7.000000000000001 in floats must still select 7 names, not 8
        k = np.maximum(np.ceil(count * top_quantile - 1e-9), 1).where(count > 0, 0)
        selected = rank.le(k, axis=0)

    if weighting == "equal":
        raw = selected.astype(float)
    elif weighting == "score":
        sc = s.clip(lower=0).where(selected, 0.0).fillna(0.0)
        all_nonpos = sc.sum(axis=1) <= 0
        raw = sc.where(~all_nonpos, selected.astype(float), axis=0)
    elif weighting == "inverse_vol":
        raw = (1.0 / vol.reindex_like(s)).where(selected, 0.0).fillna(0.0)
    else:
        raise ValueError(f"Unknown weighting {weighting!r}")

    raw = raw.fillna(0.0)
    n_sel = (raw > 0).sum(axis=1)
    tot = raw.sum(axis=1)
    W = raw.div(tot.where(tot > 0), axis=0).fillna(0.0) * gross
    if max_weight is not None:
        W = pd.DataFrame(_cap_weights(W.to_numpy(), max_weight), index=W.index, columns=W.columns)
    W = W.where(n_sel >= min_names, 0.0, axis=0) if min_names > 1 else W
    if trend_filter is not None:
        on = trend_filter.reindex(W.index).astype("boolean").fillna(False).astype(bool)
        W = W.mul(on.astype(float), axis=0)
    return W


def check_no_lookahead(strategy: SignalStrategy, data: Panels, dates: list | pd.DatetimeIndex | None = None,
                       fundamentals: Any | None = None, atol: float = 1e-10, n_dates: int = 5,
                       truncate_fundamentals=None) -> None:
    """Raise AssertionError if any weight row at date d changes when data after d is removed.

    By default it checks `n_dates` evenly spaced dates in the second half of the sample. If the
    strategy uses fundamentals, pass `truncate_fundamentals(fund, d)` so they are cut too.
    """
    full = strategy.weights(data, fundamentals)
    idx = data.index
    if dates is None:
        pos = np.linspace(len(idx) // 2, len(idx) - 2, n_dates).astype(int)
        dates = idx[pos]
    for d in pd.DatetimeIndex(dates):
        cut = data.clip(end=d)
        f = truncate_fundamentals(fundamentals, d) if truncate_fundamentals and fundamentals is not None \
            else fundamentals
        part = strategy.weights(cut, f)
        a = full.loc[d].reindex(part.columns).fillna(0.0).to_numpy()
        b = part.loc[d].fillna(0.0).to_numpy()
        if not np.allclose(a, b, atol=atol):
            bad = part.columns[~np.isclose(a, b, atol=atol)][:5].tolist()
            raise AssertionError(f"{strategy.name}: weights on {d.date()} depend on future data (e.g. {bad})")
