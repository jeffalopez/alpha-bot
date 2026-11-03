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

FWD-AI-2 (`research/prereg/forward_ai_analyst_2026-11-02_v2.md`; FWD-AI-1's classes above are unchanged):

- ``next400_capweight`` / ``ai_tilt_next400``: the same two rules on ``research/universe/next400_us_*.csv`` (ranks
  101-500, disjoint from the top 100), tilted by the earnings-release-only scores in ``research/ai_scores_next400/``.
- ``ai_tilt_top100_h3`` (diagnostic): v1's tilt with s = the mean of the v1 signals at this month-end decision and
  the ``hold_months`` − 1 before it (each computed point-in-time at its own date; absent = 0).
- ``ai_quintile_top100`` (diagnostic, ``leg`` top|bottom): equal weight in the top / bottom ⌈20%⌉ of the top-100
  names with a counted v1 score, ranked by S (ties: lower CIK first); < ``min_scored`` scored names → equal weight
  in the whole universe. Two long-only ledgers; the spread q5 − q1 is computed from their returns.
"""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates
from alpha_bot.strategies.signal import SignalStrategy, _cap_weights, register_signal

SCORES_DIR_NEXT400 = Path(__file__).resolve().parents[3] / "research" / "ai_scores_next400"


def _snapshots(universe_dir: str | None, prefix: str = "top100_us") -> list[tuple[date, pd.DataFrame]]:
    from alpha_bot.data.top100 import UNIVERSE_DIR, read_snapshot, snapshot_date, snapshots

    return [(snapshot_date(p), read_snapshot(p)) for p in snapshots(universe_dir or UNIVERSE_DIR, prefix)]


@register_signal
class Top100CapWeight(SignalStrategy):
    """Cap-weighted top-100 US large caps (≤ 10% per name), monthly: the FWD-AI-1 benchmark."""

    name = "top100_capweight"
    rebalance = "monthly"
    universe_prefix = "top100_us"           # research/universe/<prefix>_<date>.csv
    default_params: dict[str, Any] = {"universe_dir": None, "max_weight": 0.10}

    def _tilt(self, decision: date, ciks: list[int]) -> np.ndarray:
        return np.ones(len(ciks))

    def universe_rows(self, data: Panels, d: pd.Timestamp,
                      snaps: list[tuple[date, pd.DataFrame]]) -> list[tuple[str, int, float]]:
        """(ticker, cik, drifted cap) of the latest snapshot dated ≤ d, names with a positive close at d only."""
        usable = [(sd, df) for sd, df in snaps if sd <= d.date()]
        if not usable:
            return []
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
        return rows

    def decision_row(self, data: Panels, d: pd.Timestamp, snaps: list[tuple[date, pd.DataFrame]]) -> pd.Series:
        usable = [(sd, df) for sd, df in snaps if sd <= d.date()]
        if not usable:
            return pd.Series(dtype=float)
        rows = self.universe_rows(data, d, snaps)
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
        snaps = _snapshots(self.params["universe_dir"], self.universe_prefix)
        cal = data.meta.get("calendar", data.index)
        self._all_decisions = rebalance_dates(pd.DatetimeIndex(cal), "monthly")
        dec = self._all_decisions.intersection(data.index)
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

    score_kinds: tuple[str, ...] | None = None    # None = every filing kind (v1); FWD-AI-2 next-400: earnings only

    def score_rows(self) -> list[dict]:
        if self._rows is None:
            from alpha_bot.research.ai_scores import SCORES_DIR, load_scores

            rows = load_scores(self.params["scores_dir"] or self._default_scores_dir() or SCORES_DIR).rows
            if self.score_kinds is not None:
                rows = [r for r in rows if r["kind"] in self.score_kinds]
            self._rows = rows
        return self._rows

    def _default_scores_dir(self) -> Path | None:
        return None

    def raw_scores(self, decision: date) -> dict[int, float]:
        """CIK → company score S at the close of ``decision`` (only companies with counted scores)."""
        from alpha_bot.research.ai_scores import company_scores

        return company_scores(self.score_rows(), decision, float(self.params["half_life_days"]),
                              int(self.params["max_age_days"]), str(self.params["rubric_version"]))

    def signal(self, decision: date) -> dict[int, float]:
        """CIK → tilt signal s ∈ [−1, 1] at the close of ``decision`` (only companies with counted scores)."""
        k = float(self.params["score_scale"])
        return {c: float(np.clip(v / k, -1.0, 1.0)) for c, v in self.raw_scores(decision).items()}

    def _tilt(self, decision: date, ciks: list[int]) -> np.ndarray:
        s = self.signal(decision)
        return np.array([1.0 + float(self.params["tilt"]) * s.get(c, 0.0) for c in ciks])


# ====================================================================== FWD-AI-2 (forward_ai_analyst_2026-11-02_v2.md)
@register_signal
class Next400CapWeight(Top100CapWeight):
    """Cap-weighted next-400 US stocks (ranks 101-500, disjoint from the top 100), monthly: the V2 control."""

    name = "next400_capweight"
    universe_prefix = "next400_us"


@register_signal
class AiTiltNext400(AiTiltTop100):
    """Next400CapWeight tilted ±50% of cap weight by the next-400 earnings-release scores (FWD-AI-2 V2)."""

    name = "ai_tilt_next400"
    universe_prefix = "next400_us"
    score_kinds = ("earnings_release",)

    def _default_scores_dir(self) -> Path | None:
        return SCORES_DIR_NEXT400


@register_signal
class AiTiltTop100H3(AiTiltTop100):
    """FWD-AI-2 diagnostic D-H: v1's tilt with the signal averaged over the last ``hold_months`` decisions."""

    name = "ai_tilt_top100_h3"
    default_params: dict[str, Any] = {**AiTiltTop100.default_params, "hold_months": 3}

    def decisions_up_to(self, decision: date, n: int) -> list[date]:
        """The last ``n`` month-end decision dates ≤ ``decision`` (fewer if the calendar starts later)."""
        dec = getattr(self, "_all_decisions", pd.DatetimeIndex([]))
        prior = [x.date() for x in dec if x.date() < decision][-(n - 1):] if n > 1 else []
        return prior + [decision]

    def _tilt(self, decision: date, ciks: list[int]) -> np.ndarray:
        n = int(self.params["hold_months"])
        sigs = [self.signal(x) for x in self.decisions_up_to(decision, n)]
        mean = [sum(sg.get(c, 0.0) for sg in sigs) / n for c in ciks]
        return np.array([1.0 + float(self.params["tilt"]) * m for m in mean])


@register_signal
class AiQuintileTop100(AiTiltTop100):
    """FWD-AI-2 diagnostic D-D: equal weight in the top (q5) or bottom (q1) score quintile of the top 100."""

    name = "ai_quintile_top100"
    default_params: dict[str, Any] = {**AiTiltTop100.default_params, "leg": "top", "quantile": 0.2,
                                      "min_scored": 50}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        if self.params["leg"] not in ("top", "bottom"):
            raise ValueError("ai_quintile_top100: leg must be top or bottom")

    def decision_row(self, data: Panels, d: pd.Timestamp, snaps: list[tuple[date, pd.DataFrame]]) -> pd.Series:
        rows = self.universe_rows(data, d, snaps)
        if not rows:
            return pd.Series(dtype=float)
        S = self.raw_scores(d.date())
        scored = [(S[c], c, t) for t, c, _ in rows if c in S]
        if len(scored) < int(self.params["min_scored"]):
            pick = [t for t, _, _ in rows]
        else:
            k = math.ceil(float(self.params["quantile"]) * len(scored))
            sign = -1.0 if self.params["leg"] == "top" else 1.0
            pick = [t for _, _, t in sorted(scored, key=lambda x: (sign * x[0], x[1]))[:k]]
        return pd.Series(1.0 / len(pick), index=pick)
