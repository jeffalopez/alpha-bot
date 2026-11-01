"""Portfolio allocator: combine sleeve weight panels into one portfolio.

Follows research/topics/practitioner-lessons.md → "How professional quant funds work": risk-based weights only, **no
expected-return estimation** (1/N-style rules beat optimizers out of sample), Ledoit-Wolf
shrinkage for the covariance, infrequent banded rebalancing.

Capital split across sleeves (`AllocatorConfig.method`):
- ``"fixed"``: fixed risk budgets, i.e. capital fractions set in advance (normalized to sum 1;
  equal weight if none are given).
- ``"inverse_vol"``: w_i ∝ 1/σ_i, with σ_i from the Ledoit-Wolf-shrunk covariance of the
  sleeves' daily returns over the trailing `cov_window` (252) sessions. Until `min_obs`
  complete rows exist it falls back to the fixed budgets.
- ``"blend"`` (default): `blend`·fixed + (1 − `blend`)·inverse-vol, 50/50 by default.

Schedule: the target is recomputed at the close of the last session of each calendar quarter
(and once on the first session). It is adopted only if some sleeve's *drifted* fraction is
more than `band` (5%) away from the new target; otherwise the drifted fractions are kept.
Between decisions the fractions drift with each sleeve's own returns.

Portfolio weights at close t = Σ_s a_s(t) · W_s(t), where a_s(t) is the drifted fraction and
W_s the sleeve's own target weights. Using the drifted fraction means a sleeve's own trade
day doesn't silently rebalance the other sleeves back to target.

Optional vol-target overlay: e_t = min(1, σ*/σ̂_t), σ̂ = trailing `overlay_window` realized
vol of the pro-forma (pre-overlay) portfolio returns Σ a_s(t−1)·r_s(t), changed only when it
moves more than `overlay_band`. It scales the non-cash weights; the freed weight goes to
`cash_symbol` if given (else it stays uninvested). Exposure never exceeds 1 (no leverage).

Caps (the RiskManager gate, applied after aggregation across sleeves): weights clipped at 0
(no shorts), each symbol at `limits.max_position_weight`, then the row scaled down if gross >
`limits.max_gross_exposure`. Identical to `RiskManager.apply` on every row (tested). Excess
over a cap stays in cash; it isn't redistributed.

Everything is causal: row t uses sleeve returns and weights dated ≤ t. Quarter-ends come from
`calendar` (pass the exchange calendar, e.g. `Panels.meta["calendar"]`) so a truncated sample
can't turn its last row into a fake quarter-end. Deterministic: no randomness anywhere.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates, run_vector_backtest
from alpha_bot.risk.manager import RiskLimits
from alpha_bot.strategies.signal import SignalStrategy

TRADING_DAYS = 252
METHODS = ("fixed", "inverse_vol", "blend")
MIN_VOL = 0.01 / math.sqrt(TRADING_DAYS)   # daily σ floor (1%/yr) so an all-cash sleeve can't take everything


@dataclass(frozen=True)
class AllocatorConfig:
    method: str = "blend"
    risk_budgets: dict[str, float] | None = None   # sleeve → budget (normalized); None = equal
    blend: float = 0.5                             # weight on fixed budgets in "blend"
    cov_window: int = 252
    min_obs: int = 63
    band: float = 0.05
    vol_target: float | None = None                # portfolio overlay σ* (annualized); None = off
    overlay_window: int = 63
    overlay_band: float = 0.10
    cash_symbol: str | None = None
    limits: RiskLimits = field(default_factory=lambda: RiskLimits(max_position_weight=1.0))

    def __post_init__(self) -> None:
        if self.method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}, got {self.method!r}")
        if not 0.0 <= self.blend <= 1.0:
            raise ValueError("blend must be in [0, 1]")
        if self.band < 0 or self.overlay_band < 0:
            raise ValueError("bands must be ≥ 0")
        if self.risk_budgets is not None and (any(v < 0 for v in self.risk_budgets.values())
                                              or sum(self.risk_budgets.values()) <= 0):
            raise ValueError("risk_budgets must be ≥ 0 with a positive sum")
        if self.vol_target is not None and self.vol_target <= 0:
            raise ValueError("vol_target must be > 0")
        if self.limits.allow_short:
            raise ValueError("the allocator is long-only (limits.allow_short must be False)")

    def as_params(self) -> dict[str, Any]:
        d = asdict(self)
        d["limits"] = asdict(self.limits)
        return d


@dataclass
class Allocation:
    fractions: pd.DataFrame        # dates × sleeves: drifted capital fractions at each close (after any reset)
    targets: pd.DataFrame          # dates × sleeves: target computed at each quarterly evaluation (NaN elsewhere)
    decisions: pd.DatetimeIndex    # dates the fractions were reset to the target
    shrinkage: pd.Series           # Ledoit-Wolf δ at each evaluation (NaN when not estimated)
    exposure: pd.Series            # overlay exposure (1.0 when off)
    overlay_changes: pd.DatetimeIndex
    proforma_returns: pd.Series    # Σ a_s(t−1)·r_s(t), before the overlay


# ===================================================================== estimators
def ledoit_wolf(X: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit-Wolf (2004) shrinkage of the sample covariance toward μ·I.

    X is T × N (rows = observations). Returns (Σ̂, δ) with Σ̂ = δ·μI + (1 − δ)·S, S the
    (1/T) sample covariance of the demeaned data and μ = tr(S)/N. Same estimator as
    scikit-learn's `LedoitWolf` (no new dependency)."""
    X = np.asarray(X, dtype=float)
    T, N = X.shape
    if T < 2:
        raise ValueError("need at least 2 observations")
    Xc = X - X.mean(axis=0)
    S = Xc.T @ Xc / T
    mu = float(np.trace(S)) / N
    F = mu * np.eye(N)
    d2 = float(np.sum((S - F) ** 2))
    if d2 <= 0:
        return S, 1.0 if N > 1 else 0.0
    sq = np.sum(Xc ** 2, axis=1)                       # ‖x_t‖²
    b2_bar = (float(np.sum(sq ** 2)) / T - float(np.sum(S ** 2))) / T
    b2 = min(max(b2_bar, 0.0), d2)
    delta = b2 / d2
    return delta * F + (1 - delta) * S, delta


def inverse_vol_weights(cov: np.ndarray, min_vol: float = MIN_VOL) -> np.ndarray:
    """w_i ∝ 1/σ_i from the covariance diagonal (σ floored at `min_vol`), summing to 1."""
    sig = np.maximum(np.sqrt(np.clip(np.diag(np.asarray(cov, dtype=float)), 0, None)), min_vol)
    inv = 1.0 / sig
    return inv / inv.sum()


def fixed_budgets(sleeves: list[str], budgets: dict[str, float] | None) -> np.ndarray:
    if budgets is None:
        return np.full(len(sleeves), 1.0 / len(sleeves))
    unknown = set(budgets) - set(sleeves)
    if unknown:
        raise ValueError(f"risk_budgets for unknown sleeves {sorted(unknown)}")
    b = np.array([float(budgets.get(s, 0.0)) for s in sleeves])
    if b.sum() <= 0:
        raise ValueError("risk_budgets sum to 0 over the given sleeves")
    return b / b.sum()


def quarter_end_dates(index: pd.DatetimeIndex, calendar: pd.DatetimeIndex | None = None) -> pd.DatetimeIndex:
    """Last session of each calendar quarter, taken from `calendar` (default `index`), within `index`."""
    cal = pd.DatetimeIndex(calendar) if calendar is not None else pd.DatetimeIndex(index)
    if len(cal) == 0:
        return pd.DatetimeIndex([])
    naive = cal.tz_convert(None) if cal.tz is not None else cal
    s = pd.Series(np.arange(len(cal)), index=cal)
    last = s.groupby(naive.to_period("Q")).max().to_numpy()
    return cal[last].intersection(pd.DatetimeIndex(index))


def target_allocation(window: pd.DataFrame, config: AllocatorConfig) -> tuple[np.ndarray, float]:
    """Target capital fractions from a trailing return window (rows = sessions ≤ t). (weights, δ)."""
    sleeves = list(window.columns)
    fixed = fixed_budgets(sleeves, config.risk_budgets)
    if config.method == "fixed":
        return fixed, float("nan")
    X = window.dropna(how="any").to_numpy(dtype=float)[-config.cov_window:]
    if len(X) < max(config.min_obs, 2):
        return fixed, float("nan")
    cov, delta = ledoit_wolf(X)
    iv = inverse_vol_weights(cov)
    if config.method == "inverse_vol":
        return iv, delta
    return config.blend * fixed + (1 - config.blend) * iv, delta


# ===================================================================== allocation over time
def _banded_overlay(raw: pd.Series, band: float) -> tuple[pd.Series, pd.DatetimeIndex]:
    held, vals, changes = 1.0, [], []
    for d, x in raw.items():
        if not np.isnan(x) and abs(x - held) > band:
            held = float(x)
            changes.append(d)
        vals.append(held)
    return pd.Series(vals, index=raw.index, name="exposure"), pd.DatetimeIndex(changes)


def allocate(sleeve_returns: pd.DataFrame, config: AllocatorConfig | None = None,
             calendar: pd.DatetimeIndex | None = None) -> Allocation:
    """Sleeve capital fractions over time from daily sleeve returns (dates × sleeves, return close
    t−1 → t, NaN = sleeve not running yet, treated as a 0% return)."""
    config = config or AllocatorConfig()
    R = sleeve_returns.sort_index().astype(float)
    if R.shape[1] == 0 or len(R) == 0:
        raise ValueError("need at least one sleeve and one date")
    idx, sleeves = R.index, list(R.columns)
    evals = set(quarter_end_dates(idx, calendar)) | {idx[0]}
    Rn = R.fillna(0.0).to_numpy()
    n = len(sleeves)
    frac = np.zeros((len(idx), n))
    tgts = np.full((len(idx), n), np.nan)
    shrink = np.full(len(idx), np.nan)
    proforma = np.zeros(len(idx))
    decisions = []
    a: np.ndarray | None = None
    for i, d in enumerate(idx):
        if a is not None:
            proforma[i] = float(np.dot(a, Rn[i]))
            grown = a * (1 + Rn[i])
            tot = grown.sum()
            a = grown / tot if tot > 0 else a
        if d in evals:
            lo = max(0, i + 1 - config.cov_window)
            tgt, delta = target_allocation(R.iloc[lo:i + 1], config)
            tgts[i], shrink[i] = tgt, delta
            if a is None or np.max(np.abs(tgt - a)) > config.band:
                a = tgt.copy()
                decisions.append(d)
        frac[i] = a
    pf = pd.Series(proforma, index=idx, name="proforma")
    if config.vol_target is not None:
        vol = pf.rolling(config.overlay_window, min_periods=config.overlay_window).std() * math.sqrt(TRADING_DAYS)
        raw = (config.vol_target / vol.where(vol > 0)).clip(upper=1.0)
        exposure, changes = _banded_overlay(raw, config.overlay_band)
    else:
        exposure, changes = pd.Series(1.0, index=idx, name="exposure"), pd.DatetimeIndex([])
    return Allocation(
        fractions=pd.DataFrame(frac, index=idx, columns=sleeves),
        targets=pd.DataFrame(tgts, index=idx, columns=sleeves),
        decisions=pd.DatetimeIndex(decisions), shrinkage=pd.Series(shrink, index=idx, name="shrinkage"),
        exposure=exposure, overlay_changes=changes, proforma_returns=pf)


def apply_caps(weights: pd.DataFrame, limits: RiskLimits) -> pd.DataFrame:
    """Vectorized `RiskManager.apply` for long-only rows: NaN/inf → 0, clip to [0, cap], scale gross."""
    W = weights.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(lower=0.0, upper=limits.max_position_weight)
    gross = W.abs().sum(axis=1)
    scale = (limits.max_gross_exposure / gross.where(gross > limits.max_gross_exposure)).fillna(1.0)
    return W.mul(scale, axis=0)


def combine(sleeve_weights: dict[str, pd.DataFrame], allocation: Allocation,
            config: AllocatorConfig | None = None) -> pd.DataFrame:
    """Portfolio target weights (dates × union of symbols) = Σ_s a_s(t)·W_s(t), overlay, caps."""
    config = config or AllocatorConfig()
    fr = allocation.fractions
    missing = set(fr.columns) - set(sleeve_weights)
    if missing:
        raise ValueError(f"no weights for sleeves {sorted(missing)}")
    cols = sorted(set().union(*(w.columns for w in sleeve_weights.values())))
    if config.cash_symbol is not None and config.cash_symbol not in cols and config.vol_target is not None:
        cols.append(config.cash_symbol)
    out = pd.DataFrame(0.0, index=fr.index, columns=cols)
    for s in fr.columns:
        w = sleeve_weights[s].reindex(index=fr.index, columns=cols).astype(float)
        w = w.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(lower=0.0)
        out = out + w.mul(fr[s], axis=0)
    if config.vol_target is not None:
        e = allocation.exposure.reindex(fr.index).fillna(1.0)
        cash = config.cash_symbol
        risky = [c for c in cols if c != cash]
        freed = out[risky].sum(axis=1) * (1 - e)
        out[risky] = out[risky].mul(e, axis=0)
        if cash is not None:
            out[cash] = out[cash] + freed
    return apply_caps(out, config.limits)


# ===================================================================== as a SignalStrategy
class PortfolioStrategy(SignalStrategy):
    """A combined portfolio of `SignalStrategy` sleeves, usable anywhere a SignalStrategy is
    (vector engine, `backtest/stress.py`). Not registered: it's built from sleeve objects.

    Each sleeve is simulated on its own with the vector engine (causal: its return at t is
    known at close t), then `allocate` + `combine`. `rebalance` = union of every sleeve's
    decision dates, the allocator's reset dates, and overlay changes. `self.last` holds the
    `Allocation` and sleeve returns from the most recent `weights()` call."""

    name = "portfolio"
    rebalance: Any = "daily"

    def __init__(self, sleeves: dict[str, SignalStrategy], config: AllocatorConfig | None = None, *,
                 slippage_bps: float = 5.0, sleeve_band: float = 0.002, name: str | None = None) -> None:
        if not sleeves:
            raise ValueError("need at least one sleeve")
        self.sleeves = dict(sleeves)
        self.config = config or AllocatorConfig()
        self.slippage_bps = slippage_bps
        self.sleeve_band = sleeve_band
        if name:
            self.name = name
        self.params = {"sleeves": {k: {"strategy": v.name, **v.params} for k, v in self.sleeves.items()},
                       "allocator": self.config.as_params(), "slippage_bps": slippage_bps}
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        sw, rets, dates = {}, {}, [pd.DatetimeIndex([])]
        for key, strat in self.sleeves.items():
            w = strat.weights(data, fundamentals)
            reb = rebalance_dates(w.index, strat.rebalance)
            held = w.loc[reb].fillna(0).abs().sum(axis=1) > 0
            active = reb[held.to_numpy()]
            sw[key] = w
            dates.append(reb)
            if len(active) == 0 or active[0] >= data.index[-1]:
                rets[key] = pd.Series(np.nan, index=data.index)
                continue
            res = run_vector_backtest(w, data.open, data.close, rebalance=strat.rebalance, start=active[0],
                                      slippage_bps=self.slippage_bps, band=self.sleeve_band)
            rets[key] = res.equity.pct_change().reindex(data.index)
        R = pd.DataFrame(rets, index=data.index)
        cal = data.meta.get("calendar") if data.meta else None
        alloc = allocate(R, self.config, calendar=pd.DatetimeIndex(cal) if cal is not None else None)
        W = combine(sw, alloc, self.config)
        self.rebalance = pd.DatetimeIndex(sorted(set().union(*dates) | set(alloc.decisions)
                                                 | set(alloc.overlay_changes)))
        self.last = {"allocation": alloc, "sleeve_returns": R}
        return W.reindex(columns=data.symbols, fill_value=0.0)
