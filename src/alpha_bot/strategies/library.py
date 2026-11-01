"""Strategy library (pre-registered trials A1–A3, B1–B2, C1). See RESEARCH.md → Our backtest results.

Stock selection (A*): point-in-time top-500 universe, monthly decisions, long-only, 50 names
equal-weight with a **buffer** (`buffered_selection`): a held name stays while its composite
rank is ≤ `exit_rank` (100) and it is still in the universe; empty slots are filled with the
best-ranked names that are in the top `top_n` (50). Composite = equal-weight mean of
cross-sectional percentile ranks of the signals (each winsorized at 1/99 per date among
eligible names); a missing signal is skipped; ≥ `min_signals` (2) must be present.

Fundamental/insider inputs arrive as month-end panels (`data/stock_inputs.py`, already
point-in-time); they are forward-filled to daily rows. Price signals are computed here from
data ≤ t.

Timing (SPY) sleeves (B*) hold SPY with exposure w and the rest in BIL (T-bills) when the
panel has it, else cash. The exposure only changes when it moves more than `band` (0.10)
away from the exposure currently held (`banded_exposure`); those days are the only
rebalance decisions, so the strategy sets `self.rebalance` to that date list in `weights()`.

**σ_target = 16% annualized, fixed up front** (chosen before any run: roughly SPY's long-run
realized volatility, a number known well before 2016). It is not estimated from DEV data.

Decision dates: month-ends come from `data.meta["calendar"]` (the exchange calendar, known in
advance) when present, so truncating the data (look-ahead check) doesn't turn the last row
into a fake month-end. Without it they come from `data.index`.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates, run_vector_backtest
from alpha_bot.strategies.signal import SignalStrategy, register_signal

SIGMA_TARGET = 0.16
TRADING_DAYS = 252
MOM_LOOKBACKS = (21, 63, 126, 189, 252)


# ------------------------------------------------------------------ helpers
def month_end_decisions(data: Panels) -> pd.DatetimeIndex:
    cal = data.meta.get("calendar") if data.meta else None
    cal = pd.DatetimeIndex(cal) if cal is not None else data.index
    return rebalance_dates(cal, "monthly").intersection(data.index)


def winsorized_pct_rank(x: pd.DataFrame, eligible: pd.DataFrame, lower: float = 0.01, upper: float = 0.99
                        ) -> pd.DataFrame:
    """Per row: keep eligible names, clip at the row's 1st/99th percentiles, percentile-rank (0, 1]."""
    v = x.where(eligible).astype(float)
    lo = v.quantile(lower, axis=1)
    hi = v.quantile(upper, axis=1)
    v = v.clip(lower=lo, upper=hi, axis=0)
    return v.rank(axis=1, pct=True)


def composite_score(signals: dict[str, pd.DataFrame], eligible: pd.DataFrame, min_signals: int = 2
                    ) -> pd.DataFrame:
    ranks = [winsorized_pct_rank(s.reindex_like(eligible), eligible) for s in signals.values()]
    stack = np.stack([r.to_numpy() for r in ranks])
    n = np.sum(~np.isnan(stack), axis=0)
    mean = np.where(n >= min_signals, _nanmean(stack), np.nan)
    return pd.DataFrame(mean, index=eligible.index, columns=eligible.columns)


def _nanmean(stack: np.ndarray) -> np.ndarray:
    s = np.nansum(stack, axis=0)
    n = np.sum(~np.isnan(stack), axis=0)
    return np.where(n > 0, s / np.maximum(n, 1), np.nan)


def buffered_selection(scores: pd.DataFrame, decisions: pd.DatetimeIndex, top_n: int = 50,
                       exit_rank: int = 100) -> pd.DataFrame:
    """Holdings (bool, decision dates × symbols) with an entry/exit buffer.

    At each decision: keep held names with a score and rank ≤ `exit_rank`; then add the
    best-ranked unheld names with rank ≤ `top_n` until `top_n` are held. NaN score = not
    eligible = exit. Only past decisions feed the state, so it is point-in-time.
    """
    cols = scores.columns
    out = np.zeros((len(decisions), len(cols)), dtype=bool)
    held = np.zeros(len(cols), dtype=bool)
    S = scores.reindex(decisions).to_numpy(dtype=float)
    for k in range(len(decisions)):
        s = S[k]
        ok = ~np.isnan(s)
        rank = np.full(len(cols), np.inf)
        order = np.argsort(-np.where(ok, s, -np.inf), kind="stable")[: ok.sum()]
        rank[order] = np.arange(1, len(order) + 1)
        keep = held & (rank <= exit_rank)
        need = top_n - int(keep.sum())
        if need > 0:
            cand = [j for j in order[:top_n] if not keep[j]]
            keep[cand[:need]] = True
        held = keep
        out[k] = held
    return pd.DataFrame(out, index=decisions, columns=cols)


def equal_weights(holdings: pd.DataFrame, max_weight: float | None = 0.10) -> pd.DataFrame:
    n = holdings.sum(axis=1)
    w = holdings.astype(float).div(n.where(n > 0), axis=0).fillna(0.0)
    return w.clip(upper=max_weight) if max_weight is not None else w


def hold_between(decision_weights: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily rows = the weights decided at the latest decision ≤ t (0 before the first)."""
    return decision_weights.reindex(index.union(decision_weights.index)).ffill().reindex(index).fillna(0.0)


def realized_vol(returns: pd.Series, window: int = 20) -> pd.Series:
    return returns.rolling(window, min_periods=window).std() * math.sqrt(TRADING_DAYS)


def vol_target_exposure(returns: pd.Series, sigma_target: float = SIGMA_TARGET, window: int = 20,
                        cap: float = 1.0) -> pd.Series:
    """w_t = min(cap, σ_target / σ̂_window(t)); NaN during warm-up. Uses returns ≤ t."""
    vol = realized_vol(returns, window)
    return (sigma_target / vol.where(vol > 0)).clip(upper=cap)


def banded_exposure(raw: pd.Series, eval_dates: pd.DatetimeIndex | None = None, band: float = 0.10
                    ) -> tuple[pd.Series, pd.DatetimeIndex]:
    """Hysteresis: the held exposure changes to `raw` only on evaluation dates where
    |raw − held| > band (the first valid evaluation always sets it). Returns (held exposure on
    every row, ffilled, 0 before the first decision; decision dates)."""
    eval_set = set(raw.index if eval_dates is None else eval_dates)
    held = np.nan
    vals, changes = [], []
    for d, x in raw.items():
        if d in eval_set and not np.isnan(x) and (np.isnan(held) or abs(x - held) > band):
            held = float(x)
            changes.append(d)
        vals.append(held)
    return pd.Series(vals, index=raw.index).fillna(0.0), pd.DatetimeIndex(changes)


# ------------------------------------------------------------------ signals
def gross_signal_inputs(fundamentals: Any) -> dict[str, pd.DataFrame]:
    if fundamentals is None:
        return {}
    return fundamentals.get("signals", fundamentals) if isinstance(fundamentals, dict) else {}


def high_52w_proximity(data: Panels, window: int = 252) -> pd.DataFrame:
    return data.close / data.high.rolling(window, min_periods=window).max()


def vol_scaled_momentum(data: Panels, lookback: int = 252, skip: int = 21) -> pd.DataFrame:
    c = data.close
    mom = c.shift(skip) / c.shift(lookback) - 1
    vol = c.pct_change(fill_method=None).rolling(lookback, min_periods=lookback - 10).std() * math.sqrt(TRADING_DAYS)
    return mom / vol.where(vol > 0)


# ------------------------------------------------------------------ A: stock selection
class _QualityComposite(SignalStrategy):
    """Shared machinery for A1–A3. Subclasses list their signals in `SIGNALS`."""
    rebalance = "monthly"
    SIGNALS: tuple[str, ...] = ()
    default_params = {"top_n": 50, "exit_rank": 100, "max_weight": 0.10, "min_signals": 2}

    def signal_panels(self, data: Panels, fundamentals: Any | None) -> dict[str, pd.DataFrame]:
        f = gross_signal_inputs(fundamentals)
        idx = data.index
        out: dict[str, pd.DataFrame] = {}
        for name in self.SIGNALS:
            if name == "high_52w":
                out[name] = high_52w_proximity(data)
            elif name == "momentum":
                out[name] = vol_scaled_momentum(data)
            else:
                if name not in f:
                    raise KeyError(f"{self.name}: fundamentals input {name!r} missing")
                m = f[name].reindex(columns=data.symbols)
                m = m[m.index <= idx[-1]]
                out[name] = m.reindex(idx.union(m.index)).ffill().reindex(idx)
        return out

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        eligible = data.universe if data.universe is not None else data.close.notna()
        eligible = eligible.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()
        return composite_score(self.signal_panels(data, fundamentals), eligible, self.params["min_signals"])

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        decisions = month_end_decisions(data)
        sc = self.scores(data, fundamentals)
        hold = buffered_selection(sc, decisions, p["top_n"], p["exit_rank"])
        return equal_weights(hold, p["max_weight"])

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals), data.index)


@register_signal
class QualityCore(_QualityComposite):
    """A1: gross profitability, cash-based accruals, net issuance."""
    name = "quality_core"
    SIGNALS = ("gross_profitability", "accruals", "net_issuance")


@register_signal
class QualityPlus(_QualityComposite):
    """A2: A1 + insider cluster-buy count + SUE + 52-week-high proximity."""
    name = "quality_plus"
    SIGNALS = ("gross_profitability", "accruals", "net_issuance", "insider", "sue", "high_52w")


@register_signal
class QualityPlusMom(_QualityComposite):
    """A3: A2 + volatility-scaled 12-1 momentum."""
    name = "quality_plus_mom"
    SIGNALS = ("gross_profitability", "accruals", "net_issuance", "insider", "sue", "high_52w", "momentum")


# ------------------------------------------------------------------ B: SPY timing
class _SpyTiming(SignalStrategy):
    rebalance: Any = "daily"
    default_params = {"sigma_target": SIGMA_TARGET, "vol_window": 20, "band": 0.10, "cash_symbol": "BIL"}

    def raw_exposure(self, data: Panels) -> tuple[pd.Series, pd.DatetimeIndex | None]:
        raise NotImplementedError

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        raw, eval_dates = self.raw_exposure(data)
        held, changes = banded_exposure(raw, eval_dates, p["band"])
        self.rebalance = changes
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = held
        if p["cash_symbol"] in w.columns:
            w[p["cash_symbol"]] = np.where(held.index >= (changes[0] if len(changes) else held.index[-1]),
                                           1.0 - held, 0.0)
        return w


@register_signal
class SpyVolTarget(_SpyTiming):
    """B1: SPY at w = min(1, σ_target/σ̂_20d), evaluated daily, traded only when |Δw| > band."""
    name = "spy_voltarget"

    def raw_exposure(self, data):
        r = data.close["SPY"].pct_change(fill_method=None)
        return vol_target_exposure(r, self.params["sigma_target"], self.params["vol_window"]), None


@register_signal
class SpyTrendVol(_SpyTiming):
    """B2: w = mean_n 1[close > SMA_n] × min(1, σ_target/σ̂_20d), n ∈ {21,63,126,189,252},
    evaluated at month-ends, traded only when |Δw| > band."""
    name = "spy_trend_vol"

    def raw_exposure(self, data):
        c = data.close["SPY"]
        trend = pd.concat([(c > c.rolling(n, min_periods=n).mean()).where(c.rolling(n, min_periods=n).count() == n)
                           for n in MOM_LOOKBACKS], axis=1).astype(float)
        trend_score = trend.mean(axis=1).where(trend.notna().all(axis=1))
        vt = vol_target_exposure(c.pct_change(fill_method=None), self.params["sigma_target"],
                                 self.params["vol_window"])
        return trend_score * vt, month_end_decisions(data)


# ------------------------------------------------------------------ C: A × vol targeting
@register_signal
class BestAVolTarget(SignalStrategy):
    """C1: an A portfolio scaled by the B1 rule applied to its own trailing 20-day volatility.

    The unscaled sleeve is simulated with the vector engine on data ≤ t (causal), so its
    trailing volatility at t is known at t. The remainder goes to BIL when the panel has it.
    Decisions = the sleeve's month-ends ∪ exposure changes (|Δw| > band).
    """
    name = "best_A_voltarget"
    rebalance: Any = "monthly"
    default_params = {"base": "quality_core", "sigma_target": SIGMA_TARGET, "vol_window": 20, "band": 0.10,
                      "cash_symbol": "BIL", "slippage_bps": 5.0}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        from alpha_bot.strategies.signal import get_signal_strategy
        p = self.params
        base = get_signal_strategy(p["base"])()
        cash = p["cash_symbol"]
        stock_data = data.select([s for s in data.symbols if s != cash]) if cash in data.symbols else data
        dw = base.decision_weights(stock_data, fundamentals)
        sleeve_w = hold_between(dw, data.index)
        held_any = dw.index[dw.sum(axis=1) > 0]
        if len(held_any) == 0:
            self.rebalance = dw.index
            return sleeve_w.reindex(columns=data.symbols, fill_value=0.0)
        start = held_any[0]
        sleeve = run_vector_backtest(sleeve_w[stock_data.symbols], stock_data.open, stock_data.close,
                                     rebalance=dw.index, start=start, slippage_bps=p["slippage_bps"],
                                     band=0.002, max_weight=base.params["max_weight"])
        r = sleeve.equity.pct_change().reindex(data.index)
        raw = vol_target_exposure(r, p["sigma_target"], p["vol_window"])
        held, changes = banded_exposure(raw, None, p["band"])
        held = held.where(held.index >= start, 0.0)
        # before the first vol estimate exists, hold the unscaled sleeve
        first = changes[0] if len(changes) else data.index[-1]
        held = held.where(held.index >= first, 1.0).where(held.index >= start, 0.0)
        w = sleeve_w.mul(held, axis=0).reindex(columns=data.symbols, fill_value=0.0)
        if cash in w.columns:
            w[cash] = np.where(held.index >= start, 1.0 - held, 0.0)
        self.rebalance = dw.index.union(changes)
        return w
