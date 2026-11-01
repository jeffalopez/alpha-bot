"""Exploration strategies X-CEF, X-MA, X-MM (research/prereg/explore_cef_merger_macro.md).

Not deployable (exploration track). Inputs are injected through `fundamentals` dicts of
DatetimeIndex-ed frames (hard-clipped to DEV by `research.run_dev`) or extra panel columns, so
every rule is a pure function of data dated ≤ t.

- `cef_discount_z` (X-CEF): month-end, hold the `top_n` eligible closed-end funds with the most
  negative discount z-score; z uses discounts up to t−1 (NAV dated t is published after the close).
- `cef_equal_weight`: the X-CEF benchmark, all eligible funds equal weight, month-end.
- `merger_arb_cash` (X-MA): weekly, hold announced all-cash targets whose annualized spread is in
  [T-bill + premium, cap]; equal weight capped at `max_weight`, rest in BIL.
- `b1_macro_modifier` (X-MM): B1 with its raw exposure × `scale` when the month-end bearish count
  (panel column `macro_symbol`, from `data/macro_predictors.py`) is ≥ `threshold`.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import SpyVolTarget, hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

EPOCH = pd.Timestamp("1970-01-01")


def discount_z(discount: pd.DataFrame, lookback: int = 252) -> pd.DataFrame:
    """z_t = (d_{t−1} − mean(d over the `lookback` sessions ending t−1)) / std(same window),
    with at least round(lookback·200/252) valid values."""
    d = discount.shift(1)
    mp = int(round(lookback * 200 / 252))
    mu = d.rolling(lookback, min_periods=mp).mean()
    sd = d.rolling(lookback, min_periods=mp).std()
    return (d - mu) / sd.where(sd > 0)


def cef_eligible(data: Panels, f: dict, lookback: int, adv_min: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    cols = [c for c in data.symbols if c in f["discount"].columns]
    idx = data.index
    z = discount_z(f["discount"].reindex(idx)[cols], lookback)
    adv = f["dollar_volume"].reindex(idx)[cols].rolling(60, min_periods=40).median()
    cand = f["candidate"].reindex(idx)[cols].fillna(0).astype(bool)
    elig = cand & (adv > adv_min) & z.notna() & data.close[cols].notna()
    return z, elig


@register_signal
class CefDiscountZ(SignalStrategy):
    name = "cef_discount_z"
    rebalance: Any = "monthly"
    default_params = {"lookback": 252, "top_n": 10, "adv_min": 1e6}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        z, elig = cef_eligible(data, fundamentals, p["lookback"], p["adv_min"])
        dec = month_end_decisions(data)
        zz = z.where(elig).loc[dec]
        rank = zz.rank(axis=1, method="first")
        pick = rank <= p["top_n"]
        w = pick.astype(float) / float(p["top_n"])
        self.rebalance = dec
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        out[w.columns] = hold_between(w, data.index)
        return out


@register_signal
class CefEqualWeight(SignalStrategy):
    name = "cef_equal_weight"
    rebalance: Any = "monthly"
    default_params = {"lookback": 252, "adv_min": 1e6}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        _, elig = cef_eligible(data, fundamentals, p["lookback"], p["adv_min"])
        dec = month_end_decisions(data)
        e = elig.loc[dec].astype(float)
        n = e.sum(axis=1)
        w = e.div(n.where(n > 0), axis=0).fillna(0.0)
        self.rebalance = dec
        out = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        out[w.columns] = hold_between(w, data.index)
        return out


def annualized_spread(deal_price: pd.DataFrame, raw_close: pd.DataFrame, announce_day: pd.DataFrame,
                      horizon_days: int = 120, min_days: int = 30) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(raw spread deal/close − 1, annualized spread raw × 365 / max(expected_close − t, min_days))."""
    raw = deal_price / raw_close - 1.0
    t = np.asarray((deal_price.index - EPOCH).days, dtype=float)[:, None]
    left = announce_day.to_numpy(dtype=float) + horizon_days - t
    denom = np.maximum(left, min_days)
    ann = raw * 365.0 / denom
    return raw, ann


@register_signal
class MergerArbCash(SignalStrategy):
    name = "merger_arb_cash"
    rebalance: Any = "weekly"
    default_params = {"premium": 0.02, "cap": 0.15, "horizon_days": 120, "max_weight": 0.10, "cash_symbol": "BIL"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p, f = self.params, fundamentals
        idx = data.index
        cols = [c for c in data.symbols if c in f["deal_price"].columns]
        dp = f["deal_price"].reindex(idx)[cols]
        rc = f["raw_close"].reindex(idx)[cols]
        ann_day = f["announce_day"].reindex(idx)[cols]
        tb = f["tbill"].reindex(idx).ffill()
        raw, ann = annualized_spread(dp, rc, ann_day, p["horizon_days"])
        hold = (ann.ge(tb + p["premium"], axis=0) & (ann <= p["cap"]) & (raw > 0) & rc.notna() & dp.notna())
        n = hold.sum(axis=1)
        each = np.minimum(p["max_weight"], 1.0 / n.where(n > 0))
        w = hold.astype(float).mul(each.fillna(0.0), axis=0)
        out = pd.DataFrame(0.0, index=idx, columns=data.symbols)
        out[cols] = w
        if p["cash_symbol"] in out.columns:
            out[p["cash_symbol"]] = (1.0 - w.sum(axis=1)).clip(lower=0.0)
        return out


@register_signal
class SpyVolTargetMacro(SpyVolTarget):
    """B1 × macro multiplier: raw exposure × scale when the bearish count ≥ threshold, then B1's band."""
    name = "b1_macro_modifier"
    default_params = {**SpyVolTarget.default_params, "threshold": 3, "scale": 0.5, "macro_symbol": "MACRO"}

    def raw_exposure(self, data):
        base, _ = super().raw_exposure(data)
        p = self.params
        cnt = data.close[p["macro_symbol"]] if p["macro_symbol"] in data.symbols else pd.Series(np.nan, data.index)
        m = pd.Series(np.where(cnt >= p["threshold"], p["scale"], 1.0), index=data.index)
        return base * m, None
