"""LOT-1 `lottery-veto` (research queue, prereg `research/prereg/lottery-veto.md`): a cap-weighted universe
minus its most lottery-like names.

Spec source: `research/topics/behavioral-psychology.md → Testable hypotheses (ranked) → H2`.

- `top_k_mean_at()`: MAX5 = mean of the `k` largest daily close-to-close returns over the last `window` sessions
  up to and including each decision (Bali-Cakici-Whitelaw 2011's robust variant). NaN unless ≥ `min_obs` returns.
- `salience_at()`: Cosemans-Frehen (2021) ST over the same `window` sessions. Salience of day s for stock i:
  σ_is = |r_is − r̄_s| / (|r_is| + |r̄_s| + θ), r̄_s = equal-weight mean return of the universe members on day s.
  Days are ranked by σ within the stock's window (k = 1 most salient, ties by date order); weight
  ω_is = δ^k / mean_s(δ^k); ST_i = mean_s(ω_is · r_is) − mean_s(r_is) (salience-weighted minus equal-weighted
  mean return). θ = 0.1, δ = 0.7 (the paper's defaults). High ST = overvalued, like high MAX5.
- `LotteryVeto` (`lottery_veto`): at each month-end decision d, eligible = universe member on d with a close, a
  positive market cap (`fundamentals["mcap"]`, month-end × instrument: XBRL shares × raw close, filings known by
  d − 1, `round2.build_stmom_inputs`) and a score. The `veto_frac` share of eligible names with the highest
  score is vetoed (count = round(veto_frac · N)); a name vetoed at the previous decision stays vetoed while its
  descending rank ≤ round(keep_frac · N) (it returns only once it falls below the 80th percentile). The rest are
  held at weights ∝ market cap on d (the vetoed weight is redistributed pro rata), no name cap, fully invested,
  held to the next decision (fill at the next open). `veto_frac = 0` is the unvetoed cap-weighted comparator.
- `CapWeightUniverse` (`capweight_universe`): that comparator as its own registry name (same eligibility, so the
  pair differs only by the veto).

Deterministic; no network; each decision uses closes ≤ d and the mcap row for d only.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

THETA, DELTA = 0.1, 0.7


def _returns(close: pd.DataFrame) -> pd.DataFrame:
    return close.pct_change(fill_method=None)


def top_k_mean_at(close: pd.DataFrame, decisions: pd.DatetimeIndex, window: int = 21, k: int = 5,
                  min_obs: int = 15) -> pd.DataFrame:
    """Decisions × instruments: mean of the `k` largest of the last `window` daily returns ending at d."""
    r = _returns(close)
    pos = r.index.get_indexer(pd.DatetimeIndex(decisions))
    out = np.full((len(decisions), r.shape[1]), np.nan)
    R = r.to_numpy(dtype=float)
    for j, p in enumerate(pos):
        if p < 0:
            continue
        x = R[max(p - window + 1, 0): p + 1]
        n = np.isfinite(x).sum(axis=0)
        srt = -np.sort(-np.where(np.isfinite(x), x, -np.inf), axis=0)[:k]
        ok = n >= max(min_obs, k)
        out[j, ok] = srt[:, ok].mean(axis=0)
    return pd.DataFrame(out, index=pd.DatetimeIndex(decisions), columns=close.columns)


def salience_at(close: pd.DataFrame, decisions: pd.DatetimeIndex, members: pd.DataFrame | None = None,
                window: int = 21, min_obs: int = 15, theta: float = THETA, delta: float = DELTA) -> pd.DataFrame:
    """Decisions × instruments: Cosemans-Frehen ST over the last `window` sessions ending at d (see module doc).
    r̄_s = equal-weight mean over `members` on day s (all instruments with a return if None)."""
    r = _returns(close)
    m = r.notna() if members is None else (members.reindex_like(r).fillna(False).astype(bool) & r.notna())
    rbar = r.where(m).mean(axis=1)
    sal = (r.sub(rbar, axis=0).abs()).div(r.abs().add(rbar.abs(), axis=0) + theta)
    pos = r.index.get_indexer(pd.DatetimeIndex(decisions))
    out = np.full((len(decisions), r.shape[1]), np.nan)
    R, S = r.to_numpy(dtype=float), sal.to_numpy(dtype=float)
    for j, p in enumerate(pos):
        if p < 0:
            continue
        x, s = R[max(p - window + 1, 0): p + 1], S[max(p - window + 1, 0): p + 1]
        ok = np.isfinite(x) & np.isfinite(s)
        n = ok.sum(axis=0)
        # rank within column: most salient = 1; ties keep date order (stable sort on −σ)
        key = np.where(ok, -s, np.inf)
        order = np.argsort(key, axis=0, kind="stable")
        rank = np.empty_like(order)
        np.put_along_axis(rank, order, np.arange(1, x.shape[0] + 1)[:, None].repeat(x.shape[1], axis=1), axis=0)
        w = np.where(ok, delta ** rank.astype(float), 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            w = w / (w.sum(axis=0) / np.where(n > 0, n, 1))          # mean weight over valid days = 1
            xv = np.where(ok, x, 0.0)
            st = (w * xv).sum(axis=0) / n - xv.sum(axis=0) / n
        good = n >= min_obs
        out[j, good] = st[good]
    return pd.DataFrame(out, index=pd.DatetimeIndex(decisions), columns=close.columns)


def veto_sets(scores: pd.DataFrame, eligible: pd.DataFrame, veto_frac: float, keep_frac: float) -> pd.DataFrame:
    """Decisions × instruments bool: vetoed names (highest scores), with the keep-band buffer. Point-in-time:
    only the previous decision's veto set feeds the state."""
    cols = scores.columns
    S = scores.to_numpy(dtype=float)
    E = eligible.reindex_like(scores).fillna(False).astype(bool).to_numpy()
    out = np.zeros(S.shape, dtype=bool)
    prev = np.zeros(S.shape[1], dtype=bool)
    for t in range(S.shape[0]):
        ok = E[t] & np.isfinite(S[t])
        n = int(ok.sum())
        n_veto, n_keep = int(round(veto_frac * n)), int(round(keep_frac * n))
        if n == 0 or n_veto == 0:
            prev = np.zeros_like(prev)
            continue
        idx = np.flatnonzero(ok)
        order = idx[np.argsort(-S[t, idx], kind="stable")]        # descending score; ties by column order
        rank = np.full(S.shape[1], np.inf)
        rank[order] = np.arange(1, n + 1)
        cur = (rank <= n_veto) | (prev & (rank <= n_keep))
        out[t] = cur & ok
        prev = out[t]
    return pd.DataFrame(out, index=scores.index, columns=cols)


@register_signal
class LotteryVeto(SignalStrategy):
    """LOT-1: cap-weighted universe minus the top `veto_frac` by MAX5 (or ST), monthly, buffered."""
    name = "lottery_veto"
    rebalance = "monthly"
    default_params = {"signal": "max5", "veto_frac": 0.10, "keep_frac": 0.20, "window": 21, "k": 5, "min_obs": 15}

    def raw_scores(self, data: Panels) -> pd.DataFrame:
        """Decisions × instruments lottery score (higher = more lottery-like) for universe members."""
        p = self.params
        dec = month_end_decisions(data)
        if p["signal"] == "max5":
            s = top_k_mean_at(data.close, dec, p["window"], p["k"], p["min_obs"])
        elif p["signal"] == "st":
            s = salience_at(data.close, dec, data.universe, p["window"], p["min_obs"])
        else:
            raise ValueError(f"unknown signal {p['signal']!r}")
        return s

    def eligible(self, data: Panels, fundamentals: Any | None, dec: pd.DatetimeIndex) -> pd.DataFrame:
        if fundamentals is None or "mcap" not in fundamentals:
            raise ValueError(f"{self.name} needs fundamentals={{'mcap': month-end market caps}}")
        mcap = fundamentals["mcap"].reindex(index=dec, columns=data.close.columns)
        uni = data.universe if data.universe is not None else data.close.notna()
        e = uni.reindex(index=dec, columns=data.close.columns).fillna(False).astype(bool)
        return e & data.close.reindex(dec).notna() & (mcap > 0)

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """−(lottery score) on universe members (higher = better), for the cross-sectional IC."""
        s = self.raw_scores(data)
        uni = data.universe if data.universe is not None else data.close.notna()
        return -s.where(uni.reindex(index=s.index, columns=s.columns).fillna(False).astype(bool))

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        dec = month_end_decisions(data)
        s = self.raw_scores(data)
        el = self.eligible(data, fundamentals, dec) & s.notna()
        veto = veto_sets(s, el, float(p["veto_frac"]), float(p["keep_frac"]))
        keep = el & ~veto
        mcap = fundamentals["mcap"].reindex(index=dec, columns=data.close.columns)
        raw = mcap.where(keep, 0.0).fillna(0.0)
        tot = raw.sum(axis=1)
        return raw.div(tot.where(tot > 0), axis=0).fillna(0.0)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals), data.index)


@register_signal
class CapWeightUniverse(LotteryVeto):
    """The unvetoed comparator: same eligibility (needs a score too), cap-weighted, monthly."""
    name = "capweight_universe"
    default_params = {**LotteryVeto.default_params, "veto_frac": 0.0}
