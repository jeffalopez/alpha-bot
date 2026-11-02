"""FWD-AI-1 virtual forward test: cap-weighted top-100 US large caps, and the same book tilted by AI-analyst scores.

Spec frozen by `research/prereg/forward_ai_analyst_2026-11.md` §4.3 (forward-only; no backtest exists or may be run):

- ``top100_capweight``: on each month-end decision close d, weight ∝ snapshot market cap × close_d / close at the
  snapshot date (split-safe cap drift on total-return closes), capped at ``max_weight`` (excess redistributed pro rata),
  fully invested. Universe = the latest ``research/universe/top100_us_<date>.csv`` dated ≤ d (`data/top100.py`).
- ``ai_tilt_top100``: the pre-cap cap weight × (1 + tilt × s), s = clip(S / score_scale, −1, 1), S = the company
  score from `research/ai_scores.py` using only rows scored and accepted strictly before d; renormalized, then the
  same cap. No counted score → exactly the benchmark.

Rows between decision dates repeat the last decision row (the paper/virtual adapter trades only on month-ends).
Score files are read once per instance from ``scores_dir`` (default: the repo's ``research/ai_scores/``, i.e. what
the verified release checkout contains); bad lines are skipped, never fatal.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates
from alpha_bot.strategies.signal import SignalStrategy, _cap_weights, register_signal


def _snapshots(universe_dir: str | None) -> list[tuple[date, pd.DataFrame]]:
    from alpha_bot.data.top100 import UNIVERSE_DIR, read_snapshot, snapshot_date, snapshots

    return [(snapshot_date(p), read_snapshot(p)) for p in snapshots(universe_dir or UNIVERSE_DIR)]


@register_signal
class Top100CapWeight(SignalStrategy):
    """Cap-weighted top-100 US large caps (≤ 10% per name), monthly: the FWD-AI-1 benchmark."""

    name = "top100_capweight"
    rebalance = "monthly"
    default_params: dict[str, Any] = {"universe_dir": None, "max_weight": 0.10}

    def _tilt(self, decision: date, ciks: list[int]) -> np.ndarray:
        return np.ones(len(ciks))

    def decision_row(self, data: Panels, d: pd.Timestamp, snaps: list[tuple[date, pd.DataFrame]]) -> pd.Series:
        usable = [(sd, df) for sd, df in snaps if sd <= d.date()]
        if not usable:
            return pd.Series(dtype=float)
        sd, snap = usable[-1]
        close = data.close.loc[:d]
        ts = pd.Timestamp(sd)
        rows = []
        for t, cik, mcap in zip(snap["ticker"], snap["cik"], snap["market_cap"], strict=True):
            if t not in close.columns or not np.isfinite(close.at[d, t]) or close.at[d, t] <= 0:
                continue
            ref = close.at[ts, t] if ts in close.index else np.nan
            drift = close.at[d, t] / ref if np.isfinite(ref) and ref > 0 else 1.0
            rows.append((t, int(cik), float(mcap) * float(drift)))
        if not rows:
            return pd.Series(dtype=float)
        tick = [r[0] for r in rows]
        base = np.array([r[2] for r in rows])
        w = base * self._tilt(d.date(), [r[1] for r in rows])
        w = np.clip(w, 0, None)
        w = w / w.sum()
        w = _cap_weights(w[None, :], float(self.params["max_weight"]))[0]
        return pd.Series(w, index=tick)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        snaps = _snapshots(self.params["universe_dir"])
        cal = data.meta.get("calendar", data.index)
        dec = rebalance_dates(pd.DatetimeIndex(cal), "monthly").intersection(data.index)
        W = pd.DataFrame(np.nan, index=data.index, columns=data.close.columns)
        for d in dec:
            row = self.decision_row(data, d, snaps)
            W.loc[d] = 0.0
            if len(row):
                W.loc[d, row.index] = row.values
        return W.ffill().fillna(0.0)


@register_signal
class AiTiltTop100(Top100CapWeight):
    """Top100CapWeight tilted ±`tilt` of cap weight by the AI-analyst company score (FWD-AI-1)."""

    name = "ai_tilt_top100"
    default_params: dict[str, Any] = {**Top100CapWeight.default_params, "scores_dir": None, "tilt": 0.5,
                                      "half_life_days": 91.0, "score_scale": 1.0, "max_age_days": 365,
                                      "rubric_version": "1.0"}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self._rows: list[dict] | None = None

    def score_rows(self) -> list[dict]:
        if self._rows is None:
            from alpha_bot.research.ai_scores import SCORES_DIR, load_scores

            self._rows = load_scores(self.params["scores_dir"] or SCORES_DIR).rows
        return self._rows

    def signal(self, decision: date) -> dict[int, float]:
        """CIK → tilt signal s ∈ [−1, 1] at the close of ``decision`` (only companies with counted scores)."""
        from alpha_bot.research.ai_scores import company_scores

        S = company_scores(self.score_rows(), decision, float(self.params["half_life_days"]),
                           int(self.params["max_age_days"]), str(self.params["rubric_version"]))
        k = float(self.params["score_scale"])
        return {c: float(np.clip(v / k, -1.0, 1.0)) for c, v in S.items()}

    def _tilt(self, decision: date, ciks: list[int]) -> np.ndarray:
        s = self.signal(decision)
        return np.array([1.0 + float(self.params["tilt"]) * s.get(c, 0.0) for c in ciks])
