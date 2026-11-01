"""E1 LightGBM cross-sectional ranker with a purged, embargoed, annual walk-forward.

Pre-registration: research/prereg/explore_e1_lgbm.md (EXPLORATION track, not deployable).

Data layout: `X` is a long frame indexed (era, symbol) with one column per feature (per-era
percentile ranks, NaN allowed); `y` is the per-era percentile rank of the forward one-era
return on the same index (NaN where there is no label). The label of era e is realized at the
next era, `next(e)`.

Walk-forward: for each test year Y, the cutoff D0 is the last era of Y−1. Training eras are
those whose label is realized by D0 (**purge**: next(e) ≤ D0), minus the last `embargo`
remaining eras (**embargo**), optionally keeping only the trailing `window` eras. The model
then scores eras D0 … (the last era before the next cutoff). Nothing dated after D0 enters
training, so a prediction at era d ≥ D0 uses only data ≤ d.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

LGBM_PARAMS: dict[str, Any] = {
    "objective": "regression", "n_estimators": 500, "learning_rate": 0.01, "max_depth": 5, "num_leaves": 31,
    "min_child_samples": 200, "colsample_bytree": 0.5, "subsample": 0.8, "subsample_freq": 1,
    "reg_lambda": 1.0, "deterministic": True, "force_col_wise": True, "n_jobs": 4, "verbose": -1,
}
SEEDS = (0, 1, 2, 3, 4)
WINDOWS: tuple[int | None, ...] = (None, 24, 12)      # expanding, trailing 24 eras, trailing 12 eras


@dataclass
class WalkForwardOutput:
    score: pd.Series                     # final (neutralized) per-era percentile rank, index (era, symbol)
    raw_score: pd.Series                 # ensemble rank before neutralization
    importances: pd.DataFrame            # (test_year, window, seed) × feature, normalized gain
    risky: dict[int, list[str]]          # test year → neutralized features
    train_eras: dict[int, dict[str, Any]] = field(default_factory=dict)


# ------------------------------------------------------------------ purge / embargo
def training_eras(eras: pd.DatetimeIndex, cutoff: pd.Timestamp, embargo: int = 1,
                  window: int | None = None) -> pd.DatetimeIndex:
    """Eras usable for a model trained at `cutoff`.

    Purge: keep era e only if its label end next(e) (the following era in `eras`) is ≤ cutoff.
    Embargo: then drop the last `embargo` of those eras. Window: then keep the trailing `window`.
    """
    eras = pd.DatetimeIndex(sorted(set(eras)))
    cutoff = pd.Timestamp(cutoff)
    nxt = eras[1:]
    keep = eras[:-1][nxt <= cutoff]
    if embargo > 0:
        keep = keep[:-embargo] if len(keep) > embargo else keep[:0]
    if window is not None:
        keep = keep[-window:]
    return keep


def retrain_schedule(eras: pd.DatetimeIndex, first_year: int, last_year: int) -> list[tuple[int, pd.Timestamp,
                                                                                              pd.DatetimeIndex]]:
    """[(test year Y, cutoff D0 = the December era of Y−1, eras scored by that model)]. Eras are month-ends, so
    model Y scores D0 (December of Y−1) and January…November of Y; the December era belongs to the
    next model. The last year's model scores every era from its cutoff onward. The rule only looks
    at each era's own date, so truncating `eras` never moves an era to another model."""
    eras = pd.DatetimeIndex(sorted(set(eras)))
    out = []
    for y in range(first_year, last_year + 1):
        prev = eras[(eras.year == y - 1) & (eras.month == 12)]
        if not len(prev):      # year Y−1 not finished in this data: model Y doesn't exist yet
            continue
        d0 = prev[-1]
        if y < last_year:
            scored = eras[(eras == d0) | ((eras.year == y) & (eras.month < 12))]
        else:
            scored = eras[eras >= d0]
        if len(scored):
            out.append((y, d0, scored))
    return out


# ------------------------------------------------------------------ per-era utilities
def era_rank(s: pd.Series) -> pd.Series:
    return s.groupby(level="era").rank(pct=True)


def era_spearman(a: pd.Series, b: pd.Series, min_obs: int = 20) -> pd.Series:
    """Per-era Spearman correlation of a and b on their common non-NaN rows."""
    df = pd.DataFrame({"a": a, "b": b}).dropna()
    out = {}
    for e, g in df.groupby(level="era"):
        if len(g) >= min_obs and g["a"].nunique() > 1 and g["b"].nunique() > 1:
            out[e] = g["a"].rank().corr(g["b"].rank())
    return pd.Series(out, dtype=float).sort_index()


def riskiest_features(X: pd.DataFrame, y: pd.Series, k: int = 5) -> list[str]:
    """Top-k features by |mean per-era corr(feature, label) in the first half of the eras −
    in the second half|. Call it on training rows only."""
    eras = pd.DatetimeIndex(sorted(X.index.get_level_values("era").unique()))
    half = eras[len(eras) // 2] if len(eras) > 1 else eras[0]
    risk = {}
    for f in X.columns:
        ic = era_spearman(X[f], y, min_obs=10)
        a, b = ic[ic.index < half], ic[ic.index >= half]
        risk[f] = abs(a.mean() - b.mean()) if len(a) and len(b) else 0.0
    return sorted(risk, key=lambda f: (-np.nan_to_num(risk[f]), f))[:k]


def neutralize(score: pd.Series, exposures: pd.DataFrame, proportion: float = 0.5) -> pd.Series:
    """Per era: subtract `proportion` × the least-squares projection of the centered score on the
    centered exposures (NaN → 0) plus an intercept, then re-rank to (0, 1]."""
    out = []
    for _e, s in score.groupby(level="era"):
        v = s.to_numpy(dtype=float) - 0.5
        X = exposures.loc[s.index].to_numpy(dtype=float) - 0.5
        X = np.nan_to_num(X, nan=0.0)
        X = np.column_stack([np.ones(len(v)), X])
        beta, *_ = np.linalg.lstsq(X, v, rcond=None)
        out.append(pd.Series(v - proportion * (X @ beta), index=s.index))
    res = pd.concat(out) if out else score.astype(float)
    return era_rank(res)


# ------------------------------------------------------------------ fit / predict
def fit_model(X: pd.DataFrame, y: pd.Series, seed: int, params: dict | None = None):
    """Native LightGBM booster (no scikit-learn needed); the sklearn-style names in LGBM_PARAMS are
    LightGBM's own parameter aliases."""
    import lightgbm as lgb
    p = {**LGBM_PARAMS, **(params or {}), "seed": seed}
    rounds = int(p.pop("n_estimators"))
    ds = lgb.Dataset(X.to_numpy(dtype=np.float64), label=y.to_numpy(dtype=np.float64), free_raw_data=True)
    return lgb.train(p, ds, num_boost_round=rounds)


def walk_forward_predict(X: pd.DataFrame, y: pd.Series, *, first_year: int = 2018, last_year: int = 2022,
                         seeds: tuple[int, ...] = SEEDS, windows: tuple[int | None, ...] = WINDOWS,
                         embargo: int = 1, neutralize_prop: float = 0.5, n_risky: int = 5,
                         params: dict | None = None, log=None) -> WalkForwardOutput:
    eras = pd.DatetimeIndex(sorted(X.index.get_level_values("era").unique()))
    era_of = X.index.get_level_values("era")
    scores, raws, imps, risky, tinfo = [], [], [], {}, {}
    for year, d0, scored in retrain_schedule(eras, first_year, last_year):
        test = X[era_of.isin(scored)]
        preds = []
        for w in windows:
            tr_eras = training_eras(eras, d0, embargo, w)
            tr = era_of.isin(tr_eras) & y.notna().to_numpy()
            Xt, yt = X[tr], y[tr]
            if w is None:
                risky[year] = riskiest_features(Xt, yt, n_risky) if len(Xt) else []
                tinfo[year] = {"cutoff": d0, "first": tr_eras.min() if len(tr_eras) else None,
                               "last": tr_eras.max() if len(tr_eras) else None, "n_rows": int(len(Xt)),
                               "scored": (scored.min(), scored.max())}
            if len(Xt) < 100:
                continue
            for seed in seeds:
                m = fit_model(Xt, yt, seed, params)
                p = pd.Series(m.predict(test.to_numpy(dtype=np.float64)), index=test.index)
                preds.append(era_rank(p))
                g = m.feature_importance(importance_type="gain")
                imps.append(pd.Series(g / g.sum() if g.sum() > 0 else g, index=X.columns,
                                      name=(year, "expanding" if w is None else f"trail{w}", seed)))
            if log:
                log(f"[lgbm] {year}: window={w} rows={len(Xt)} eras={len(tr_eras)}")
        if not preds:
            continue
        raw = era_rank(pd.concat(preds, axis=1).mean(axis=1))
        raws.append(raw)
        r = risky.get(year, [])
        scores.append(neutralize(raw, test[r], neutralize_prop) if (r and neutralize_prop > 0) else raw)
    empty = pd.Series(dtype=float, index=pd.MultiIndex.from_arrays([[], []], names=["era", "symbol"]))
    imp = pd.DataFrame(imps) if imps else pd.DataFrame(columns=X.columns)
    return WalkForwardOutput(pd.concat(scores).sort_index() if scores else empty,
                             pd.concat(raws).sort_index() if raws else empty, imp, risky, tinfo)
