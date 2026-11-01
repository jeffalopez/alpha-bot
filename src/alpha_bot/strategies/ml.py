"""E1 exploration strategies: `lgbm_ranker` and its baseline `ml_feature_composite`.

Pre-registration: research/prereg/explore_e1_lgbm.md. EXPLORATION track, not deployable.

Both use the same 25 point-in-time features (`ml/features.py`), the same eligible set, and the
same portfolio rule as the A trials: top-50 long-only, equal weight, enter in the top 50 / exit
outside the top 100 (`library.buffered_selection`), 10% cap, monthly. Both start from a fresh
buffer at the first test decision (the December era before `first_test_year`), so they are
evaluated over the same window.

`fundamentals` is the inputs dict described in `ml/features.py`. After `weights()` the strategy
keeps `self.last` (scores, features, labels, walk-forward diagnostics) for reporting.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.ml import features as F
from alpha_bot.ml import ranker as RK
from alpha_bot.strategies.library import (
    buffered_selection,
    composite_score,
    equal_weights,
    hold_between,
    month_end_decisions,
)
from alpha_bot.strategies.signal import SignalStrategy, register_signal

_PORTFOLIO = {"top_n": 50, "exit_rank": 100, "max_weight": 0.10, "first_test_year": 2018, "last_test_year": 2022}


class _E1Base(SignalStrategy):
    rebalance = "monthly"

    def prepare(self, data: Panels, fundamentals: Any | None) -> dict[str, Any]:
        eras = month_end_decisions(data)
        elig = F.eligible_mask(data, eras)
        raw = F.build_feature_panels(data, fundamentals, eras)
        ranks = F.rank_features(raw, elig)
        signed = {k: v * F.COMPOSITE_SIGNS[k] for k, v in raw.items()}
        comp = composite_score(signed, elig, min_signals=2)
        return {"eras": eras, "eligible": elig, "ranks": ranks, "composite": comp}

    def first_decision(self, eras: pd.DatetimeIndex) -> pd.Timestamp | None:
        prev = eras[(eras.year == self.params["first_test_year"] - 1) & (eras.month == 12)]
        return prev[-1] if len(prev) else None

    def to_weights(self, data: Panels, scores: pd.DataFrame, eras: pd.DatetimeIndex) -> pd.DataFrame:
        p = self.params
        d0 = self.first_decision(eras)
        dec = eras[eras >= d0] if d0 is not None else eras[:0]
        hold = buffered_selection(scores.reindex(index=dec, columns=data.symbols), dec, p["top_n"], p["exit_rank"])
        dw = equal_weights(hold, p["max_weight"])
        return hold_between(dw, data.index).reindex(columns=data.symbols, fill_value=0.0)


@register_signal
class MLFeatureComposite(_E1Base):
    """E1 baseline: equal-weight mean of the 25 signed, winsorized feature percentile ranks."""
    name = "ml_feature_composite"
    default_params = dict(_PORTFOLIO)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        prep = self.prepare(data, fundamentals)
        self.last = prep
        return self.to_weights(data, prep["composite"], prep["eras"])


@register_signal
class LGBMRanker(_E1Base):
    """E1: LightGBM on the 25 feature ranks, 5 seeds × 3 windows, 50% neutralization of the top-5
    riskiest features, purged + embargoed annual walk-forward. Scores exist only where the
    composite does (same eligible set)."""
    name = "lgbm_ranker"
    default_params = {**_PORTFOLIO, "seeds": RK.SEEDS, "windows": RK.WINDOWS, "embargo": 1,
                      "neutralize": 0.5, "n_risky": 5, "lgbm": {}}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        prep = self.prepare(data, fundamentals)
        elig = prep["eligible"] & prep["composite"].notna()
        X = F.to_long(prep["ranks"], elig)
        fwd = F.forward_returns(data, prep["eras"])
        y_raw = fwd.stack(future_stack=True).reindex(X.index)
        y = RK.era_rank(y_raw)
        wf = RK.walk_forward_predict(X, y, first_year=p["first_test_year"], last_year=p["last_test_year"],
                                     seeds=tuple(p["seeds"]), windows=tuple(p["windows"]), embargo=p["embargo"],
                                     neutralize_prop=p["neutralize"], n_risky=p["n_risky"], params=p["lgbm"])
        scores = wf.score.unstack("symbol").reindex(index=prep["eras"], columns=data.symbols)
        self.last = {**prep, "X": X, "y_raw": y_raw, "wf": wf, "scores": scores}
        return self.to_weights(data, scores, prep["eras"])
