"""Round-3 confirmation trials (ETF level). Pre-registrations: `research/prereg/round3_*.md`.

- **R3-1 `spy_carver`** — B1's vol-target weight times a Carver combined forecast:
  a constant long forecast (+10) and three EWMAC trend forecasts (16/64, 32/128, 64/256),
  each scaled with Carver's *published* forecast scalars and capped at ±20, combined with
  handcrafted weights (0.5 constant / 0.5 trend group) and an FDM estimated **once** on data
  before `fdm_end` (1993-01-29: VFINX proxy history only), then capped at ±20.
  Exposure w = min(1, σ_target/σ̂₂₀ × max(F, 0)/10) ∈ [0, 1], traded only when |Δw| > band.
- **R3-2 `etf_trend_sleeve`** — monthly long-only time-series trend on SPY, EFA, IEF, TLT,
  GLD, DBC: inverse-vol (equal-risk) base weights over eligible assets × 1[mean over
  1/3/6/12 months of (asset return − cash return) > 0]; off weight sits in cash.
- **`b1_trend_blend`** — the R3-2 trial: B1 and the sleeve at handcrafted 70/30 *risk*
  weights, converted to capital weights with each sleeve's trailing 252-session vol of its
  own causal simulated returns, updated at month-ends.

All weights rows use data ≤ t only (tests call `check_no_lookahead`). Month-end decisions
use `data.meta["calendar"]` when present (see `library.month_end_decisions`).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.strategies.library import (
    SIGMA_TARGET,
    SpyVolTarget,
    banded_exposure,
    hold_between,
    month_end_decisions,
    realized_vol,
)
from alpha_bot.strategies.signal import SignalStrategy, register_signal

TRADING_DAYS = 252

# Carver, Systematic Trading (Table of EWMAC forecast scalars; also pysystemtrade defaults).
EWMAC_PAIRS: tuple[tuple[int, int], ...] = ((16, 64), (32, 128), (64, 256))
CARVER_SCALARS: dict[tuple[int, int], float] = {(16, 64): 3.75, (32, 128): 2.65, (64, 256): 1.87}
FORECAST_CAP = 20.0
CONSTANT_FORECAST = 10.0
FDM_CAP = 2.5
PRICE_VOL_SPAN = 35
FDM_END = "1993-01-29"           # SPY's first real bar: FDM uses VFINX proxy history before it

TREND_ASSETS = ("SPY", "EFA", "IEF", "TLT", "GLD", "DBC")
TREND_HORIZONS = (21, 63, 126, 252)


# ------------------------------------------------------------------ Carver forecast machinery
def ewmac_raw(price: pd.Series, fast: int, slow: int, vol_span: int = PRICE_VOL_SPAN) -> pd.Series:
    """(EWMA_fast(P) − EWMA_slow(P)) / σ_P, σ_P = EWMA(span) std of daily price differences.
    Trailing only; NaN until `slow` observations exist."""
    p = price.astype(float)
    f = p.ewm(span=fast, min_periods=slow).mean()
    s = p.ewm(span=slow, min_periods=slow).mean()
    sig = p.diff().ewm(span=vol_span, min_periods=vol_span).std()
    return (f - s) / sig.where(sig > 0)


def ewmac_forecasts(price: pd.Series, pairs=EWMAC_PAIRS, scalars=None, cap: float = FORECAST_CAP) -> pd.DataFrame:
    """Scaled (Carver scalars) and capped EWMAC forecasts, one column per pair."""
    scalars = scalars or CARVER_SCALARS
    cols = {f"ewmac{a}_{b}": (ewmac_raw(price, a, b) * scalars[(a, b)]).clip(-cap, cap) for a, b in pairs}
    return pd.DataFrame(cols, index=price.index)


def uncentered_corr(forecasts: pd.DataFrame) -> pd.DataFrame:
    """E[fᵢfⱼ] / sqrt(E[fᵢ²]E[fⱼ²]) on rows where every forecast is defined. Unlike Pearson
    correlation this is defined for a constant forecast."""
    x = forecasts.dropna().to_numpy(dtype=float)
    m = x.T @ x / max(len(x), 1)
    d = np.sqrt(np.diag(m))
    c = m / np.outer(d, d)
    return pd.DataFrame(c, index=forecasts.columns, columns=forecasts.columns)


def diversification_multiplier(weights: np.ndarray | list[float], corr: pd.DataFrame | np.ndarray,
                               cap: float = FDM_CAP) -> float:
    """Carver's FDM = 1/sqrt(wᵀHw), correlations floored at 0, result capped at `cap`."""
    w = np.asarray(weights, dtype=float)
    h = np.clip(np.asarray(corr, dtype=float), 0.0, None)
    return float(min(cap, 1.0 / math.sqrt(float(w @ h @ w))))


def forecast_weights(trend_weight: float, n_trend: int) -> np.ndarray:
    """[constant, trend_1..n] handcrafted weights: (1 − tw), then tw split equally."""
    return np.array([1.0 - trend_weight] + [trend_weight / n_trend] * n_trend)


def forecast_panel(price: pd.Series) -> pd.DataFrame:
    """Constant forecast + EWMAC forecasts (columns in `forecast_weights` order)."""
    ew = ewmac_forecasts(price)
    return pd.concat([pd.Series(CONSTANT_FORECAST, index=price.index, name="constant"), ew], axis=1)


def estimate_fdm(price: pd.Series, trend_weight: float, end: Any = FDM_END, min_obs: int = 500) -> float:
    """FDM from uncentered forecast correlations on rows strictly before `end`."""
    fc = forecast_panel(price)
    fc = fc[fc.index < pd.Timestamp(end)].dropna()
    if len(fc) < min_obs:
        raise ValueError(f"only {len(fc)} complete forecast rows before {end}; need {min_obs} to estimate FDM")
    return diversification_multiplier(forecast_weights(trend_weight, fc.shape[1] - 1), uncentered_corr(fc))


def combined_forecast(price: pd.Series, trend_weight: float, fdm: float, cap: float = FORECAST_CAP) -> pd.Series:
    fc = forecast_panel(price)
    w = forecast_weights(trend_weight, fc.shape[1] - 1)
    raw = fc.to_numpy() @ w
    out = pd.Series(raw, index=price.index).where(fc.notna().all(axis=1))
    return (out * fdm).clip(-cap, cap)


def carver_exposure(forecast: pd.Series, vol: pd.Series, sigma_target: float = SIGMA_TARGET) -> pd.Series:
    """w = min(1, σ_target/σ̂ × max(F, 0)/10): long-only, no leverage, NaN in warm-up."""
    scalar = sigma_target / vol.where(vol > 0)
    return (scalar * forecast.clip(lower=0) / CONSTANT_FORECAST).clip(lower=0.0, upper=1.0)


# ------------------------------------------------------------------ R3-1
@register_signal
class SpyCarver(SignalStrategy):
    """R3-1: SPY exposure = min(1, 16%/σ̂₂₀ × max(F, 0)/10), F = Carver combined forecast; the rest
    in `cash_symbol`. Evaluated daily, traded when |Δw| > band. `fdm=None` estimates it on rows
    before `fdm_end` (the data must reach back that far)."""
    name = "spy_carver"
    rebalance: Any = "daily"
    default_params = {"sigma_target": SIGMA_TARGET, "vol_window": 20, "trend_weight": 0.5, "band": 0.10,
                      "cash_symbol": "CASH", "fdm": None, "fdm_end": FDM_END}

    def fdm(self, data: Panels) -> float:
        p = self.params
        if p["fdm"] is not None:
            return float(p["fdm"])
        return estimate_fdm(data.close["SPY"], p["trend_weight"], p["fdm_end"])

    def raw_exposure(self, data: Panels) -> pd.Series:
        p = self.params
        c = data.close["SPY"]
        F = combined_forecast(c, p["trend_weight"], self.fdm(data))
        vol = realized_vol(c.pct_change(fill_method=None), p["vol_window"])
        return carver_exposure(F, vol, p["sigma_target"])

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        held, changes = banded_exposure(self.raw_exposure(data), None, p["band"])
        self.rebalance = changes
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = held
        if p["cash_symbol"] in w.columns:
            first = changes[0] if len(changes) else held.index[-1]
            w[p["cash_symbol"]] = np.where(held.index >= first, 1.0 - held, 0.0)
        return w


# ------------------------------------------------------------------ R3-2
def trend_on(close: pd.DataFrame, cash: pd.Series, horizons=TREND_HORIZONS) -> pd.DataFrame:
    """1.0 if mean_h(asset return over h − cash return over h) > 0, 0.0 if not, NaN if any horizon
    is missing."""
    parts = [close / close.shift(h) - 1 - (cash / cash.shift(h) - 1).to_numpy()[:, None] for h in horizons]
    stack = np.stack([x.to_numpy(dtype=float) for x in parts])
    mean = stack.mean(axis=0)                       # NaN if any horizon NaN
    on = np.where(np.isnan(mean), np.nan, (mean > 0).astype(float))
    return pd.DataFrame(on, index=close.index, columns=close.columns)


def inverse_vol_weights(vol: pd.DataFrame, eligible: pd.DataFrame) -> pd.DataFrame:
    inv = (1.0 / vol.where(vol > 0)).where(eligible)
    return inv.div(inv.sum(axis=1).where(inv.sum(axis=1) > 0), axis=0).fillna(0.0)


@register_signal
class EtfTrendSleeve(SignalStrategy):
    """R3-2 sleeve: month-end weights = inverse-vol base (eligible assets) × trend-on; rest in cash."""
    name = "etf_trend_sleeve"
    rebalance: Any = "monthly"
    default_params = {"assets": TREND_ASSETS, "cash_symbol": "CASH", "horizons": TREND_HORIZONS,
                      "vol_window": 63}

    def trend_position(self, close: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
        """Per-asset position in [0, 1] (NaN = not evaluable) at every row; row t uses data <= t. The frozen R3-2
        rule is `trend_on` (0/1). Subclasses may swap the rule (FWD-TURN `rq_core_turn.DynamicTrendSleeve`);
        everything else in the sleeve stays this class's."""
        return trend_on(close, cash, self.params["horizons"])

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        assets = [a for a in p["assets"] if a in data.symbols]
        close = data.close[assets]
        on = self.trend_position(close, data.close[p["cash_symbol"]])
        vol = close.pct_change(fill_method=None).rolling(p["vol_window"], min_periods=p["vol_window"]).std() \
            * math.sqrt(TRADING_DAYS)
        eligible = on.notna() & vol.notna() & (vol > 0) & close.notna()
        w = inverse_vol_weights(vol, eligible) * on.fillna(0.0)
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        out[assets] = w
        any_elig = eligible.any(axis=1)
        out[p["cash_symbol"]] = np.where(any_elig, 1.0 - w.sum(axis=1), 0.0)
        decisions = month_end_decisions(data)
        return out.loc[decisions]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index)


def _simulate(w: pd.DataFrame, data: Panels, rebalance, slippage_bps: float) -> pd.Series:
    """Daily returns of a causal simulation of `w` (NaN before its first active decision)."""
    dec = pd.DatetimeIndex(rebalance)
    active = dec[(w.reindex(dec).fillna(0).abs().sum(axis=1) > 0).to_numpy()]
    if len(active) == 0 or active[0] >= data.index[-1]:
        return pd.Series(np.nan, index=data.index)
    res = run_vector_backtest(w, data.open, data.close, rebalance=dec, start=active[0],
                              slippage_bps=slippage_bps, band=0.002)
    return res.equity.pct_change().reindex(data.index)


@register_signal
class B1TrendBlend(SignalStrategy):
    """R3-2 trial: B1 + ETF trend sleeve at fixed risk weights (`risk_b1` to B1).

    Capital share of B1 a = (r/σ_B1) / (r/σ_B1 + (1−r)/σ_S), σ = trailing `blend_vol_window`
    realized vol of each sleeve's own simulated returns (≥ `blend_min_obs`), set at month-ends;
    a = 1 until both vols exist. Decisions = month-ends ∪ B1's exposure-change days."""
    name = "b1_trend_blend"
    rebalance: Any = "monthly"
    default_params = {"risk_b1": 0.7, "blend_vol_window": 252, "blend_min_obs": 126, "cash_symbol": "CASH",
                      "slippage_bps": 5.0, "sleeve_vol_window": 63}

    def make_sleeve(self) -> SignalStrategy:
        """The diversifying sleeve (R3-2: `etf_trend_sleeve`). Subclasses swap it (round 5)."""
        p = self.params
        return EtfTrendSleeve(cash_symbol=p["cash_symbol"], vol_window=p["sleeve_vol_window"])

    def components(self, data: Panels) -> dict[str, Any]:
        p = self.params
        cash = p["cash_symbol"]
        b1 = SpyVolTarget(cash_symbol=cash)
        b1_w = b1.weights(data.select(["SPY", cash])).reindex(columns=data.symbols, fill_value=0.0)
        sl = self.make_sleeve()
        sl_w = sl.weights(data).reindex(columns=data.symbols, fill_value=0.0)
        r_b1 = _simulate(b1_w, data, b1.rebalance, p["slippage_bps"])
        r_sl = _simulate(sl_w, data, sl.rebalance, p["slippage_bps"])
        win, mo = p["blend_vol_window"], p["blend_min_obs"]
        v_b1 = r_b1.rolling(win, min_periods=mo).std()
        v_sl = r_sl.rolling(win, min_periods=mo).std()
        r = p["risk_b1"]
        a = (r / v_b1) / (r / v_b1 + (1 - r) / v_sl)
        months = month_end_decisions(data)
        a_held = hold_between(a.reindex(months).to_frame("a"), data.index)["a"]
        a_held = a_held.where(a_held > 0, 1.0)          # 0 = before the first month-end or NaN → B1 only
        return {"b1_w": b1_w, "sleeve_w": sl_w, "a": a_held, "b1_changes": b1.rebalance, "months": months,
                "r_b1": r_b1, "r_sleeve": r_sl}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        c = self.components(data)
        a = c["a"]
        w = c["b1_w"].mul(a, axis=0) + c["sleeve_w"].reindex(columns=data.symbols, fill_value=0.0).mul(1 - a, axis=0)
        self.rebalance = c["months"].union(c["b1_changes"])
        return w
