"""Monthly approximations of the core portfolio's rules, for the report-only 1970–1992 deep-history check
(`data/deephist.py`; ISSUES.md robustness gates item 3a). Not a trading engine: the live rules are daily
(`strategies/library.py`, `round3.py`, `portfolio/allocator.py`). Approximations, each documented:

- `monthly_vol_target`: B1 on monthly data. w(t) = min(1, σ*/σ̂(t)), σ̂ = std of the last `window` (12)
  monthly returns × √12 (B1 uses 20 *daily* returns; with monthly data the shortest stable window is a
  year), changed only when |Δw| > `band`. Decided at month-end t, earns month t+1.
- `monthly_trend_weights`: the R3-2 trend sleeve on monthly data. Asset on if the mean over 1/3/6/12
  months of (asset return − cash return) > 0; inverse-vol base weights from the last `vol_window` (12)
  monthly returns (the sleeve uses 63 *days* ≈ 3 months: too few monthly observations); off weight in
  cash. `signal_lag` delays an asset's signal and vol (gold: +1 month, see `data/deephist.py`).
- `simulate`: holdings drift with returns between decisions; trading to a new target costs
  `cost_bps` × Σ|target − drifted|.
- `blend_sleeves`: the allocator's `allocate()` (same code as the live core) on monthly sleeve returns,
  with a monthly covariance window; reallocation between sleeves costs `cost_bps` on the traded fraction.

Everything is causal: a row decided at t uses returns ≤ t and earns from t+1.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pandas as pd

from alpha_bot.portfolio.allocator import AllocatorConfig, allocate

MONTHS = 12


def monthly_vol_target(r: pd.Series, sigma_target: float = 0.16, window: int = 12, cap: float = 1.0,
                       band: float = 0.10) -> pd.Series:
    """Held exposure decided at each month-end (NaN during warm-up), banded like `library.banded_exposure`."""
    vol = r.rolling(window, min_periods=window).std() * math.sqrt(MONTHS)
    raw = (sigma_target / vol.where(vol > 0)).clip(upper=cap)
    held, out = np.nan, []
    for x in raw.to_numpy():
        if not np.isnan(x) and (np.isnan(held) or abs(x - held) > band):
            held = float(x)
        out.append(held)
    return pd.Series(out, index=r.index, name="exposure")


def monthly_trend_weights(R: pd.DataFrame, cash: pd.Series, horizons: tuple[int, ...] = (1, 3, 6, 12),
                          vol_window: int = 12, signal_lag: dict[str, int] | None = None) -> pd.DataFrame:
    """Target weights decided at each month-end (rows), columns = assets + "CASH". Row t uses returns ≤ t
    (≤ t − lag for lagged assets). Rows where no asset is eligible are all-NaN (not running yet)."""
    lag = signal_lag or {}
    lvl = (1 + R.fillna(0)).cumprod().where(R.notna().cummax())     # NaN before an asset's first return
    clvl = (1 + cash.fillna(0)).cumprod()
    on, vol = {}, {}
    for a in R.columns:
        k = int(lag.get(a, 0))
        p = lvl[a].shift(k)
        ex = [p / p.shift(h) - 1 - (clvl.shift(k) / clvl.shift(k + h) - 1) for h in horizons]
        m = pd.concat(ex, axis=1).mean(axis=1, skipna=False)
        on[a] = (m > 0).astype(float).where(m.notna())
        vol[a] = R[a].shift(k).rolling(vol_window, min_periods=vol_window).std() * math.sqrt(MONTHS)
    on_df, vol_df = pd.DataFrame(on), pd.DataFrame(vol)
    elig = on_df.notna() & vol_df.notna() & (vol_df > 0)
    inv = (1.0 / vol_df.where(vol_df > 0)).where(elig)
    base = inv.div(inv.sum(axis=1), axis=0)
    w = (base * on_df).where(elig, 0.0)
    w["CASH"] = 1.0 - w.sum(axis=1)
    w.loc[~elig.any(axis=1)] = np.nan
    return w


def simulate(targets: pd.DataFrame, R: pd.DataFrame, cost_bps: float = 10.0) -> tuple[pd.Series, pd.Series]:
    """Monthly portfolio returns of `targets` (decided at month-end t; NaN rows = no decision, keep the
    drifted holdings) on asset returns `R` (same columns). Returns (net returns, turnover). The first
    return is the month after the first decision."""
    cols = list(targets.columns)
    T = targets.reindex(R.index).to_numpy(dtype=float)
    X = R.reindex(columns=cols).fillna(0.0).to_numpy(dtype=float)
    c = cost_bps / 1e4
    w: np.ndarray | None = None
    ret = np.full(len(R), np.nan)
    turn = np.zeros(len(R))
    carry = 0.0                                   # cost of the first purchase, charged to the first return
    for i in range(len(R)):
        r_i = np.nan
        if w is not None:
            g = w * (1 + X[i])
            r_i = float(g.sum() - 1.0) - carry
            carry = 0.0
            w = g / g.sum() if g.sum() > 0 else w
        if not np.isnan(T[i]).all():
            tgt = np.nan_to_num(T[i])
            turn[i] = float(np.abs(tgt - (w if w is not None else 0.0)).sum())
            if np.isnan(r_i):
                carry = c * turn[i]
            else:
                r_i -= c * turn[i]                # traded at the close of month i
            w = tgt
        ret[i] = r_i
    return pd.Series(ret, index=R.index, name="ret"), pd.Series(turn, index=R.index, name="turnover")


def exposure_targets(exposure: pd.Series, asset: str = "EQUITY", cash: str = "CASH") -> pd.DataFrame:
    """Two-asset targets from a held-exposure series: a decision row only where the exposure changes."""
    chg = exposure.notna() & (exposure.diff().abs().fillna(1.0) > 0)
    t = pd.DataFrame({asset: exposure, cash: 1.0 - exposure})
    return t.where(chg)


def blend_sleeves(sleeve_returns: pd.DataFrame, config: AllocatorConfig, cov_window: int = 36, min_obs: int = 12,
                  cost_bps: float = 10.0) -> tuple[pd.Series, pd.DataFrame]:
    """Allocator (`allocate`, quarterly, banded) on monthly sleeve returns with a `cov_window`-month
    covariance window. Returns (net monthly portfolio returns from the first month all sleeves run,
    capital fractions). Reallocation cost: `cost_bps` × Σ|new − drifted| fractions at each reset."""
    R = sleeve_returns.dropna(how="any")
    cfg = replace(config, cov_window=cov_window, min_obs=min_obs, vol_target=None)
    alloc = allocate(R, cfg)
    fr = alloc.fractions
    gross = alloc.proforma_returns.copy()
    prev = fr.shift(1)
    drifted = prev * (1 + R)
    drifted = drifted.div(drifted.sum(axis=1), axis=0)
    traded = (fr - drifted).abs().sum(axis=1).where(fr.index.isin(alloc.decisions), 0.0).fillna(0.0)
    net = gross - cost_bps / 1e4 * traded
    net.iloc[0] = np.nan                                  # no return before the first allocation
    return net.rename("ret"), fr


def stats(r: pd.Series, start=None, end=None) -> dict[str, float]:
    """CAGR, vol, Sharpe (rf = 0, house convention), max DD of a monthly return series on [start, end]."""
    x = r.loc[start:end].dropna()
    if len(x) < 2:
        return {"cagr": np.nan, "vol": np.nan, "sharpe": np.nan, "max_dd": np.nan, "total": np.nan, "n": len(x)}
    eq = (1 + x).cumprod()
    eq0 = pd.concat([pd.Series([1.0]), eq.reset_index(drop=True)])
    yrs = len(x) / MONTHS
    sd = x.std()
    return {"cagr": float(eq.iloc[-1] ** (1 / yrs) - 1), "vol": float(sd * math.sqrt(MONTHS)),
            "sharpe": float(x.mean() / sd * math.sqrt(MONTHS)) if sd > 0 else np.nan,
            "max_dd": float((eq0 / eq0.cummax() - 1).min()), "total": float(eq.iloc[-1] - 1), "n": len(x)}


def period_return(r: pd.Series, start, end) -> float:
    x = r.loc[start:end].dropna()
    return float((1 + x).prod() - 1) if len(x) else np.nan


def real_cagr(r: pd.Series, cpi: pd.Series, start, end) -> float:
    """CAGR of (1 + r)/(1 + inflation) over [start, end] (CPI inflation, reporting only)."""
    j = pd.concat([r, cpi], axis=1).loc[start:end].dropna()
    if len(j) < 2:
        return np.nan
    g = float(((1 + j.iloc[:, 0]) / (1 + j.iloc[:, 1])).prod())
    return g ** (MONTHS / len(j)) - 1
