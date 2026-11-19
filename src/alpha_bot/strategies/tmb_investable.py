"""TMB-I: an investable version of TM-B (pre-registered in `research/prereg/tmb-investable.md`).

At each month-end decision d, among the eligible names (the caller's point-in-time universe mask, a close on d, a
12-1 score and a point-in-time market cap), hold the best `decile` share by close[d − 21] / close[d − 252] − 1,
value-weighted by market cap at d, positions drifting until the next decision. Exposure e = min(1, `target_vol` /
σ̂), where σ̂ is the annualized std of the *unscaled* portfolio's own realized daily returns over the last
`vol_window` sessions ending at d (≥ round(0.8 × window) of them; else no position). 1 − e goes to `cash_symbol`.
`target_vol=None` switches the brake off (e = 1). Long-only, no leverage.

Market caps come in through `fundamentals["mcap"]` (decision dates × symbols, NaN = ineligible), built point-in-time
by `scripts/tmb_investable.py`. Every value at row d uses data ≤ d only.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

TRADING_DAYS = 252


def momentum_score(close: pd.DataFrame, lookback: int = 252, skip: int = 21) -> pd.DataFrame:
    """close[t − skip] / close[t − lookback] − 1 by session rows (data ≤ t)."""
    return close.shift(skip) / close.shift(lookback) - 1


def vw_decile(score: pd.Series, cap: pd.Series, eligible: pd.Series, decile: float) -> pd.Series:
    """Value weights of the top `decile` share of eligible names by score (N = max(1, round(decile × n)))."""
    ok = eligible.reindex(score.index).fillna(False).astype(bool) & score.notna() & (cap.reindex(score.index) > 0)
    s = score[ok]
    if s.empty:
        return pd.Series(dtype=float)
    n = max(1, int(round(decile * len(s))))
    names = s.sort_values(ascending=False, kind="stable").index[:n]
    c = cap.reindex(names).astype(float)
    return c / c.sum()


def realized_returns(close: pd.DataFrame, decision_weights: dict[pd.Timestamp, pd.Series]) -> pd.Series:
    """Daily close-to-close return of holding each decision's weights from its close to the next decision's close
    (buy and hold in between, missing closes carried forward). Index = sessions after the first decision."""
    dates = sorted(decision_weights)
    out = []
    for k, d in enumerate(dates):
        w = decision_weights[d]
        end = dates[k + 1] if k + 1 < len(dates) else close.index[-1]
        if w.empty:
            continue
        blk = close.loc[d:end, w.index].ffill()
        if len(blk) < 2:
            continue
        val = (blk / blk.iloc[0] * w).sum(axis=1)
        out.append(val.pct_change().iloc[1:])
    if not out:
        return pd.Series(dtype=float)
    r = pd.concat(out)
    return r[~r.index.duplicated(keep="first")]


def brake_exposure(realized: pd.Series, d: pd.Timestamp, target_vol: float | None, vol_window: int) -> float:
    """e = min(1, target_vol / σ̂) with σ̂ over the last `vol_window` realized returns ≤ d; NaN if too few."""
    if target_vol is None:
        return 1.0
    x = realized.loc[:d].iloc[-int(vol_window):]
    if len(x) < int(round(0.8 * vol_window)):
        return float("nan")
    vol = float(x.std() * math.sqrt(TRADING_DAYS))
    return min(1.0, float(target_vol) / vol) if vol > 0 else 1.0


@register_signal
class VWMomentumDecileVolBrake(SignalStrategy):
    """TMB-I: VW top-decile 12-1 momentum of the caller's universe, own-realized-vol brake, rest in T-bills."""
    name = "tmb_investable_vw_top1000"
    rebalance = "monthly"
    default_params = {"decile": 0.10, "target_vol": 0.20, "vol_window": 126, "lookback": 252, "skip": 21,
                      "cash_symbol": "CASH"}

    def _caps(self, fundamentals: Any) -> pd.DataFrame:
        if not isinstance(fundamentals, dict) or "mcap" not in fundamentals:
            raise ValueError("tmb_investable needs fundamentals={'mcap': <decision dates × symbols market caps>}")
        return fundamentals["mcap"]

    def unscaled(self, data: Panels, fundamentals: Any) -> tuple[dict[pd.Timestamp, pd.Series], pd.Series]:
        """(unscaled VW decile weights per decision, their realized daily return series)."""
        p = self.params
        cols = [c for c in data.close.columns if c != p["cash_symbol"]]
        dec = month_end_decisions(data)
        sc = momentum_score(data.close[cols], p["lookback"], p["skip"]).reindex(dec)
        el = data.universe if data.universe is not None else data.close.notna()
        el = (el.reindex(index=dec, columns=cols).fillna(False).astype(bool)
              & data.close[cols].reindex(dec).notna())
        caps = self._caps(fundamentals).reindex(index=dec, columns=cols)
        dw = {d: vw_decile(sc.loc[d], caps.loc[d], el.loc[d], float(p["decile"])) for d in dec}
        dw = {d: w for d, w in dw.items() if not w.empty}
        return dw, realized_returns(data.close[cols], dw)

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> tuple[pd.DataFrame, pd.Series]:
        p = self.params
        dw, real = self.unscaled(data, fundamentals)
        dec = month_end_decisions(data)
        w = pd.DataFrame(0.0, index=dec, columns=data.close.columns)
        expo = pd.Series(np.nan, index=dec)
        for d, wd in dw.items():
            e = brake_exposure(real, d, p["target_vol"], int(p["vol_window"]))
            if not math.isfinite(e):
                continue   # warm-up: not enough realized history for the risk estimate
            w.loc[d, wd.index] = e * wd.to_numpy()
            if p["cash_symbol"] in w.columns:
                w.loc[d, p["cash_symbol"]] = 1.0 - e
            expo[d] = e
        return w, expo

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals)[0], data.index)
