"""Hypothesis generators for the property suite: synthetic price panels and weight panels.

Structure (sizes, which symbols list late / delist early / have gaps / splits / bad prints,
which special weight values appear) is drawn by hypothesis so it shrinks well; the bulk of
the numbers comes from a numpy RNG seeded by a hypothesis-drawn integer.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from hypothesis import settings
from hypothesis import strategies as st

SPECIAL_WEIGHTS = [np.nan, np.inf, -np.inf, -0.5, -1e9, 1e12, 1e300, 2.0, 0.0]


@dataclass
class Market:
    opens: pd.DataFrame
    closes: pd.DataFrame

    @property
    def index(self) -> pd.DatetimeIndex:
        return self.closes.index

    @property
    def symbols(self) -> list[str]:
        return list(self.closes.columns)

    def bars(self) -> dict[str, pd.DataFrame]:
        """symbol -> OHLCV frame (the `run_backtest` input shape). Rows where both open and close
        are missing are dropped, like a real feed that simply has no bar that day."""
        out = {}
        for s in self.symbols:
            o, c = self.opens[s], self.closes[s]
            df = pd.DataFrame({"open": o, "high": np.fmax(o, c), "low": np.fmin(o, c), "close": c,
                               "volume": 1e6}, index=self.index)
            out[s] = df[o.notna() | c.notna()]
        return out


@st.composite
def markets(draw, min_days: int = 3, max_days: int = 40, max_syms: int = 4, gaps: bool = True,
            delist: bool = True, early_end: bool = True, splits: bool = True, bad_prices: bool = False,
            intraday_drift: bool = True,
            start: str = "2019-01-01") -> Market:
    """Random daily open/close panels.

    gaps: random missing days mid-series; delist: series may start late / end early (early_end=False:
    late listings only);
    splits: unadjusted ×0.5 / ×3 jumps; bad_prices: zero, negative and inf prints;
    intraday_drift=False makes open == close each day (prices move only overnight).
    """
    n_days = draw(st.integers(min_days, max_days))
    n_sym = draw(st.integers(1, max_syms))
    seed = draw(st.integers(0, 2**32 - 1))
    vol = draw(st.sampled_from([0.0, 0.01, 0.05, 0.2]))
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n_days)
    OP = np.empty((n_days, n_sym))
    C = np.empty((n_days, n_sym))
    for k in range(n_sym):
        p0 = draw(st.floats(0.5, 2000.0))
        r = np.clip(rng.normal(0.0, vol, n_days), -0.6, 0.6)
        if splits and draw(st.booleans()):
            day = draw(st.integers(0, n_days - 1))
            r[day] += np.log(draw(st.sampled_from([0.5, 3.0, 0.1])))
        close = p0 * np.exp(np.cumsum(r))
        gap = np.clip(rng.normal(0.0, vol / 2, n_days), -0.3, 0.3)
        opn = np.r_[p0, close[:-1]] * np.exp(gap)
        if not intraday_drift:
            opn = close.copy()
        if delist and n_days > 2 and draw(st.booleans()):
            first = draw(st.integers(0, n_days - 2))
            last = draw(st.integers(first + 1, n_days - 1)) if early_end else n_days - 1
            close[:first] = np.nan
            opn[:first] = np.nan
            close[last + 1:] = np.nan
            opn[last + 1:] = np.nan
        if gaps and draw(st.booleans()):
            holes = rng.random(n_days) < draw(st.sampled_from([0.05, 0.2, 0.5]))
            which = draw(st.sampled_from(["both", "open", "close"]))
            if which in ("both", "open"):
                opn[holes] = np.nan
            if which in ("both", "close"):
                close[holes] = np.nan
        if bad_prices and draw(st.booleans()):
            for _ in range(draw(st.integers(1, 3))):
                day = draw(st.integers(0, n_days - 1))
                val = draw(st.sampled_from([0.0, -1.0, np.inf, -np.inf]))
                if draw(st.booleans()):
                    close[day] = val
                else:
                    opn[day] = val
        OP[:, k], C[:, k] = opn, close
    syms = [f"S{k}" for k in range(n_sym)]
    return Market(pd.DataFrame(OP, index=idx, columns=syms), pd.DataFrame(C, index=idx, columns=syms))


@st.composite
def weight_panels(draw, index: pd.DatetimeIndex, symbols: list[str], special: bool = True,
                  valid_only: bool = False, max_gross: float = 1.0) -> pd.DataFrame:
    """Random target-weight panels. `special` injects NaN/inf/negative/huge values; `valid_only`
    gives long-only rows with gross ≤ `max_gross` (what a well-behaved strategy emits)."""
    seed = draw(st.integers(0, 2**32 - 1))
    rng = np.random.default_rng(seed)
    n, m = len(index), len(symbols)
    density = draw(st.sampled_from([0.0, 0.3, 1.0]))
    W = rng.random((n, m)) * (rng.random((n, m)) < density)
    if draw(st.booleans()):              # sticky targets: only some rows change
        keep = rng.random(n) < 0.7
        for i in range(1, n):
            if keep[i]:
                W[i] = W[i - 1]
    if valid_only:
        gross = W.sum(axis=1, keepdims=True)
        target = draw(st.sampled_from([0.0, 0.5, 1.0])) * max_gross
        W = np.where(gross > 0, W / np.where(gross > 0, gross, 1) * target, 0.0)
        if draw(st.booleans()):
            W = W * rng.random((n, 1))  # some cash
    elif special and draw(st.booleans()):
        for _ in range(draw(st.integers(1, 6))):
            W[draw(st.integers(0, n - 1)), draw(st.integers(0, m - 1))] = draw(st.sampled_from(SPECIAL_WEIGHTS))
    return pd.DataFrame(W, index=index, columns=symbols)


rebalance_specs = st.one_of(st.sampled_from(["daily", "weekly", "monthly"]),
                            st.integers(0, 2**32 - 1).map(lambda s: ("random", s)))


def resolve_rebalance(spec, index: pd.DatetimeIndex):
    """A rebalance spec as accepted by `run_vector_backtest` (random date subsets map to a DatetimeIndex)."""
    if isinstance(spec, tuple):
        rng = np.random.default_rng(spec[1])
        return index[rng.random(len(index)) < 0.4]
    return spec


cost_floats = st.floats(5.0, 100.0)              # slippage bps, ≥ the §6 floor
commissions = st.sampled_from([0.0, 0.0, 0.01, 1.0, 25.0])


def fewer(div: int):
    """For heavy properties: 1/div of the active profile's examples (at least 10), so the "ci" profile
    stays fast while "thorough" still runs hundreds."""
    return settings(max_examples=max(10, settings().max_examples // div))
