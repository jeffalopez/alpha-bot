"""FWD-FED-1 virtual forward test: B1 (`spy_voltarget`) with its exposure dialled by the AI Fed-reader score.

Spec frozen by `research/prereg/forward_fed_reader_2026-11.md` §4.3 (forward-only; no backtest exists or may be run):
raw exposure e_t = clip(w_B1,t × (1 + dial × s_t), 0, 1), w_B1 = min(1, σ*/σ̂_20d) (B1's own rule), s_t = the
Fed-reader signal at the close of t from `research/fed_scores.py` (only rows scored and published strictly before t,
documents of the last ``window_days``). Then B1's own band (0.10) and cash leg. With s = 0 it is exactly B1.

Score files are read once per instance from ``scores_dir`` (default: the repo's ``research/fed_scores/``, i.e. what
the verified release checkout contains); bad lines are skipped, never fatal.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.strategies.library import SpyVolTarget, vol_target_exposure
from alpha_bot.strategies.signal import register_signal


@register_signal
class SpyVolTargetFed(SpyVolTarget):
    """B1 × (1 + dial × Fed-reader signal), capped to [0, 1] (FWD-FED-1)."""

    name = "spy_voltarget_fed"
    default_params: dict[str, Any] = {**SpyVolTarget.default_params, "scores_dir": None, "dial": 0.5,
                                      "window_days": 21, "score_scale": 1.0, "rubric_version": "1.0"}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self._rows: list[dict] | None = None

    def score_rows(self) -> list[dict]:
        if self._rows is None:
            from alpha_bot.research.fed_scores import SCORES_DIR, load_scores

            self._rows = load_scores(self.params["scores_dir"] or SCORES_DIR).rows
        return self._rows

    def fed_signal(self, index: pd.DatetimeIndex) -> pd.Series:
        """s_t ∈ [−1, 1] at each close (0 where no counted document is in the window)."""
        from alpha_bot.research.fed_scores import signal

        p, rows = self.params, self.score_rows()
        if not rows:
            return pd.Series(0.0, index=index)
        return pd.Series([signal(rows, d.date(), int(p["window_days"]), float(p["score_scale"]),
                                 str(p["rubric_version"])) for d in index], index=index)

    def raw_exposure(self, data):
        r = data.close["SPY"].pct_change(fill_method=None)
        base = vol_target_exposure(r, self.params["sigma_target"], self.params["vol_window"])
        s = self.fed_signal(base.index)
        return (base * (1.0 + float(self.params["dial"]) * s)).clip(lower=0.0, upper=1.0), None
