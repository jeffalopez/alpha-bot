"""Offline tests for the E1 ML stack: point-in-time features, purge/embargo, determinism."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("lightgbm")

from alpha_bot.backtest.vector import Panels  # noqa: E402
from alpha_bot.data.universe import month_end_sessions  # noqa: E402
from alpha_bot.ml import features as F  # noqa: E402
from alpha_bot.ml import ranker as RK  # noqa: E402
from alpha_bot.strategies.ml import LGBMRanker, MLFeatureComposite  # noqa: E402
from alpha_bot.strategies.signal import check_no_lookahead  # noqa: E402

SMALL = {"n_estimators": 15, "min_child_samples": 5, "n_jobs": 1}


def synthetic(n_sym=16, start="2016-01-04", end="2019-12-31", seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    cols = [f"S{k:02d}" for k in range(n_sym)]
    r = rng.normal(0.0003, 0.015, (len(idx), n_sym))
    close = pd.DataFrame(40 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=cols)
    opn = close.shift(1).fillna(close.iloc[0])
    vol = pd.DataFrame(rng.uniform(5e5, 2e6, close.shape), index=idx, columns=cols)
    spy = pd.DataFrame({"open": opn["S00"], "high": close["S00"], "low": close["S00"], "close": close["S00"],
                        "volume": 1e6})
    p = Panels(open=opn, high=np.maximum(opn, close) * 1.002, low=np.minimum(opn, close) * 0.998, close=close,
               volume=vol, universe=close.notna(), benchmark=spy, meta={"calendar": idx})
    me = month_end_sessions(idx)
    sig = {k: pd.DataFrame(rng.normal(size=(len(me), n_sym)), index=me, columns=cols) for k in F.SIGNAL_FEATURES}
    cik_of = {s: 1000 + i for i, s in enumerate(cols)}
    fund_dates = pd.DatetimeIndex(list(pd.date_range("2015-01-30", "2015-12-31", freq="BME")) + list(me))
    rows = []
    for d in fund_dates:
        for k in cik_of.values():
            rows.append({"date": d, "ticker": k, "assets": rng.uniform(1e9, 2e9), "equity": rng.uniform(1e8, 9e8),
                         "net_income_ttm": rng.normal(1e8, 5e7), "operating_cash_flow_ttm": rng.normal(1e8, 5e7),
                         "revenue_ttm": rng.uniform(5e8, 1e9), "rnd_ttm": rng.uniform(0, 1e8),
                         "debt_to_assets": rng.uniform(0, 0.6), "revenue_yoy": rng.normal(0.05, 0.1),
                         "shares_out": rng.uniform(1e7, 5e7)})
    fund = pd.DataFrame(rows).set_index(["date", "ticker"]).sort_index()
    inputs = {"signals": sig, "fund": fund, "cik_of": cik_of, "raw_close": close.copy()}
    return p, inputs


def perturb_after(p: Panels, inputs: dict, d: pd.Timestamp, seed=9):
    """Scramble every price and input dated after d."""
    rng = np.random.default_rng(seed)
    after = p.index > d

    def scr(x):
        x = x.copy()
        x.loc[after] = x.loc[after] * rng.uniform(0.5, 1.5, x.loc[after].shape)
        return x
    q = Panels(open=scr(p.open), high=scr(p.high), low=scr(p.low), close=scr(p.close), volume=scr(p.volume),
               universe=p.universe, benchmark=p.benchmark.assign(close=scr(p.benchmark[["close"]])["close"]),
               meta=dict(p.meta))
    sig = {k: v.where(np.broadcast_to((v.index <= d)[:, None], v.shape), v * -3 + 7)
           for k, v in inputs["signals"].items()}
    fund = inputs["fund"].copy()
    late = fund.index.get_level_values("date") > d
    fund.loc[late] = fund.loc[late] * 2.5 + 1
    rc = inputs["raw_close"].copy()
    rc.loc[rc.index > d] *= 3
    return q, {**inputs, "signals": sig, "fund": fund, "raw_close": rc}


def test_features_have_no_lookahead():
    p, inputs = synthetic()
    eras = month_end_sessions(p.index)
    d = eras[30]
    base = F.build_feature_panels(p, inputs, eras)
    q, inputs2 = perturb_after(p, inputs, d)
    pert = F.build_feature_panels(q, inputs2, eras)
    assert set(base) == set(F.FEATURES) and len(F.FEATURES) == 25
    for k in F.FEATURES:
        a, b = base[k].loc[:d], pert[k].loc[:d]
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-12, obj=k)
        # sanity: the perturbation does reach later eras for price features
    assert not base["ret_1m"].loc[eras[32]].equals(pert["ret_1m"].loc[eras[32]])
    # truncation gives the same rows too
    cut = F.build_feature_panels(p.clip(end=d), F.truncate_inputs(inputs, d), eras[eras <= d])
    for k in F.FEATURES:
        pd.testing.assert_frame_equal(base[k].loc[:d], cut[k], check_exact=False, rtol=1e-12, obj=k)


def test_features_populated_and_signed():
    p, inputs = synthetic()
    eras = month_end_sessions(p.index)
    raw = F.build_feature_panels(p, inputs, eras)
    last = eras[-1]
    for k in F.FEATURES:
        assert raw[k].loc[last].notna().mean() > 0.9, k
    assert set(F.NEGATIVE) <= set(F.FEATURES)
    assert sum(v < 0 for v in F.COMPOSITE_SIGNS.values()) == 10


def test_forward_returns_label_alignment():
    p, _ = synthetic()
    eras = month_end_sessions(p.index)
    fwd = F.forward_returns(p, eras)
    c = p.close
    assert fwd.loc[eras[3], "S01"] == pytest.approx(c.at[eras[4], "S01"] / c.at[eras[3], "S01"] - 1)
    assert fwd.loc[eras[-1]].isna().all()


def test_purge_and_embargo():
    eras = pd.DatetimeIndex(pd.date_range("2016-01-29", "2018-12-31", freq="BME"))
    cutoff = pd.Timestamp("2017-12-29")
    purged = RK.training_eras(eras, cutoff, embargo=0)
    # era Nov-2017's label ends at the cutoff → kept; Dec-2017's ends in Jan-2018 → purged
    assert purged[-1] == pd.Timestamp("2017-11-30")
    assert purged[0] == eras[0]
    emb = RK.training_eras(eras, cutoff, embargo=1)
    assert emb[-1] == pd.Timestamp("2017-10-31") and len(emb) == len(purged) - 1
    w = RK.training_eras(eras, cutoff, embargo=1, window=12)
    assert len(w) == 12 and w[-1] == pd.Timestamp("2017-10-31") and w[0] == pd.Timestamp("2016-11-30")
    # no training era's label window reaches past the cutoff
    nxt = {e: eras[i + 1] for i, e in enumerate(eras[:-1])}
    assert all(nxt[e] <= cutoff for e in emb)
    sched = RK.retrain_schedule(eras, 2017, 2018)
    (y1, d1, s1), (y2, d2, s2) = sched
    assert (y1, d1) == (2017, pd.Timestamp("2016-12-30"))
    assert s1[0] == d1 and s1[-1] == pd.Timestamp("2017-11-30") and len(s1) == 12
    assert d2 == pd.Timestamp("2017-12-29") and s2[0] == d2 and s2[-1] == eras[-1]
    # every scored era is at or after its model's cutoff, and the scored sets don't overlap
    assert all(e >= d1 for e in s1) and not set(s1) & set(s2)


def test_neutralize_reduces_exposure():
    rng = np.random.default_rng(0)
    idx = pd.MultiIndex.from_product([pd.date_range("2020-01-31", periods=3, freq="ME"), range(200)],
                                     names=["era", "symbol"])
    f = pd.DataFrame({"a": rng.uniform(size=len(idx)), "b": rng.uniform(size=len(idx))}, index=idx)
    s = RK.era_rank(f["a"] * 2 + pd.Series(rng.normal(size=len(idx)), index=idx))
    before = RK.era_spearman(s, f["a"]).mean()
    full = RK.neutralize(s, f[["a"]], 1.0)
    half = RK.neutralize(s, f[["a"]], 0.5)
    assert abs(RK.era_spearman(full, f["a"]).mean()) < 0.05
    assert 0.05 < RK.era_spearman(half, f["a"]).mean() < before


def _small_xy(seed=1):
    rng = np.random.default_rng(seed)
    eras = pd.DatetimeIndex(pd.date_range("2016-01-29", "2019-12-31", freq="BME"))
    idx = pd.MultiIndex.from_product([eras, [f"S{k}" for k in range(40)]], names=["era", "symbol"])
    X = pd.DataFrame(rng.uniform(size=(len(idx), 6)), index=idx, columns=[f"f{k}" for k in range(6)])
    X.iloc[::7, 2] = np.nan
    y = RK.era_rank(X["f0"] + 0.5 * X["f1"] + pd.Series(rng.normal(0, 0.5, len(idx)), index=idx))
    y[X.index.get_level_values("era") == eras[-1]] = np.nan
    return X, y


def test_walk_forward_is_deterministic():
    X, y = _small_xy()
    kw = dict(first_year=2018, last_year=2019, seeds=(0, 1), windows=(None, 12), params=SMALL, n_risky=2)
    a = RK.walk_forward_predict(X, y, **kw)
    b = RK.walk_forward_predict(X, y, **kw)
    pd.testing.assert_series_equal(a.score, b.score)
    pd.testing.assert_frame_equal(a.importances, b.importances)
    assert a.risky == b.risky and set(a.risky) == {2018, 2019}
    c = RK.walk_forward_predict(X, y, **{**kw, "seeds": (7, 8)})
    assert not np.allclose(a.raw_score.to_numpy(), c.raw_score.to_numpy())
    # the model learns the planted signal out of sample
    assert RK.era_spearman(a.score, y).mean() > 0.2


def test_walk_forward_ignores_labels_after_cutoff():
    """Scrambling labels that are not realized by a model's cutoff must not change its scores."""
    X, y = _small_xy()
    kw = dict(first_year=2018, last_year=2019, seeds=(0,), windows=(None,), params=SMALL, n_risky=2)
    a = RK.walk_forward_predict(X, y, **kw)
    y2 = y.copy()
    era = y2.index.get_level_values("era")
    # labels of eras ≥ Nov-2017 end after the 2018 model's cutoff (2017-12-29) or are embargoed
    late = era >= pd.Timestamp("2017-11-30")
    y2[late] = np.random.default_rng(3).uniform(size=late.sum())
    b = RK.walk_forward_predict(X, y2, **kw)
    s2018 = a.score.index.get_level_values("era") < pd.Timestamp("2018-12-31")
    pd.testing.assert_series_equal(a.score[s2018], b.score[s2018])


def test_strategies_no_lookahead_and_same_start():
    p, inputs = synthetic()
    strat = LGBMRanker(seeds=(0,), windows=(None, 12), lgbm=SMALL, n_risky=2, top_n=4, exit_rank=8, max_weight=0.5,
                       first_test_year=2018, last_test_year=2019)
    me = month_end_sessions(p.index)
    dates = [me[20], me[26], me[33], me[40], p.index[p.index.get_loc(me[44]) + 1]]
    check_no_lookahead(strat, p, dates=dates, fundamentals=inputs, truncate_fundamentals=F.truncate_inputs)
    comp = MLFeatureComposite(top_n=4, exit_rank=8, max_weight=0.5, first_test_year=2018, last_test_year=2019)
    check_no_lookahead(comp, p, dates=dates, fundamentals=inputs, truncate_fundamentals=F.truncate_inputs)
    w1, w2 = strat.weights(p, inputs), comp.weights(p, inputs)
    first = pd.Timestamp("2017-12-29")
    assert (w1.loc[:first - pd.Timedelta(days=1)].sum(axis=1) == 0).all()
    assert (w2.loc[:first - pd.Timedelta(days=1)].sum(axis=1) == 0).all()
    assert w1.loc[first].sum() == pytest.approx(1.0) and w2.loc[first].sum() == pytest.approx(1.0)
    pd.testing.assert_frame_equal(w1, strat.weights(p, inputs))     # deterministic end to end
