"""TMB-I (research/prereg/tmb-investable.md): strategy helpers and the run script's pure functions."""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.tmb_investable import (
    VWMomentumDecileVolBrake,
    brake_exposure,
    momentum_score,
    realized_returns,
    vw_decile,
)

_SPEC = importlib.util.spec_from_file_location(
    "tmb_investable_script", Path(__file__).resolve().parents[1] / "scripts" / "tmb_investable.py")
T = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(T)


def _panels(n_days=400, n_names=20, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n_days)
    drift = np.linspace(-0.001, 0.001, n_names)
    r = rng.normal(drift, 0.01, size=(n_days, n_names))
    close = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=[f"S{i}" for i in range(n_names)])
    close["CASH"] = 100.0
    f = {k: close.copy() for k in ("open", "high", "low", "close")}
    f["volume"] = close * 0 + 1e6
    uni = close.notna()
    uni["CASH"] = False
    caps = pd.DataFrame(1e9, index=idx, columns=close.columns).drop(columns=["CASH"])
    return Panels(**f, universe=uni), caps


def test_momentum_score_skip_month():
    c = pd.DataFrame({"a": np.arange(1.0, 301.0)})
    s = momentum_score(c, 252, 21)
    assert s["a"].iloc[251] != s["a"].iloc[251] or math.isnan(s["a"].iloc[251])
    assert s["a"].iloc[260] == pytest.approx(c["a"].iloc[239] / c["a"].iloc[8] - 1)


def test_vw_decile_value_weights_and_count():
    score = pd.Series(np.arange(20.0), index=[f"S{i}" for i in range(20)])
    cap = pd.Series(1.0, index=score.index)
    cap["S19"], cap["S18"] = 3.0, 1.0
    el = pd.Series(True, index=score.index)
    w = vw_decile(score, cap, el, 0.10)
    assert list(w.index) == ["S19", "S18"]
    assert w["S19"] == pytest.approx(0.75) and w.sum() == pytest.approx(1.0)
    el["S19"] = False                                  # ineligible names are never held
    assert "S19" not in vw_decile(score, cap, el, 0.10).index
    cap["S18"] = np.nan                                # no cap → ineligible
    assert "S18" not in vw_decile(score, cap, el, 0.10).index


def test_realized_returns_buy_and_hold_drift():
    idx = pd.bdate_range("2020-01-01", periods=5)
    close = pd.DataFrame({"a": [1, 2, 2, 2, 2.0], "b": [1, 1, 1, 1, 1.0]}, index=idx)
    r = realized_returns(close, {idx[0]: pd.Series({"a": 0.5, "b": 0.5}), idx[2]: pd.Series({"b": 1.0})})
    assert r.loc[idx[1]] == pytest.approx(0.5)        # 0.5×2 + 0.5×1 = 1.5
    assert r.loc[idx[2]] == pytest.approx(0.0)
    assert r.loc[idx[3]] == pytest.approx(0.0)        # new decision holds only b
    assert idx[0] not in r.index


def test_brake_exposure_uses_only_data_up_to_d():
    idx = pd.bdate_range("2020-01-01", periods=200)
    r = pd.Series(np.random.default_rng(1).normal(0, 0.02, 200), index=idx)
    d = idx[150]
    e = brake_exposure(r, d, 0.20, 126)
    r2 = r.copy()
    r2.iloc[151:] = 0.5                                 # wild future returns must not change e at d
    assert brake_exposure(r2, d, 0.20, 126) == e
    assert 0 < e <= 1
    assert math.isnan(brake_exposure(r, idx[50], 0.20, 126))   # warm-up
    assert brake_exposure(r, idx[50], None, 126) == 1.0


def test_strategy_is_causal_and_unlevered():
    panels, caps = _panels()
    st = VWMomentumDecileVolBrake(decile=0.10, vol_window=20)
    w, expo = st.decision_weights(panels, {"mcap": caps})
    held = expo.dropna()
    assert len(held) > 0
    assert (held <= 1.0 + 1e-12).all()
    row = w.loc[held.index[0]]
    assert row.sum() == pytest.approx(1.0) and (row >= 0).all()
    assert row["CASH"] == pytest.approx(1.0 - held.iloc[0])
    # changing prices after a decision leaves that decision's weights unchanged
    d = held.index[0]
    c2 = panels.close.copy()
    c2.loc[c2.index > d, "S0"] *= 5.0
    p2 = Panels(open=c2, high=c2, low=c2, close=c2, volume=panels.volume, universe=panels.universe)
    w2, _ = st.decision_weights(p2, {"mcap": caps})
    pd.testing.assert_series_equal(w.loc[d], w2.loc[d])


def test_strategy_requires_caps():
    panels, _ = _panels(n_days=300)
    with pytest.raises(ValueError):
        VWMomentumDecileVolBrake().decision_weights(panels, None)


def test_tracking_stats_bars():
    idx = pd.date_range("2017-01-31", periods=60, freq="ME")
    rng = np.random.default_rng(2)
    mkt = pd.Series(rng.normal(0.01, 0.04, 60), index=idx)
    hi = mkt + pd.Series(rng.normal(0, 0.03, 60), index=idx)
    tr = T.tracking_stats(hi + rng.normal(0, 0.001, 60), hi, mkt)
    assert tr["pass"] and tr["t1_corr"] > 0.99 and tr["t2_corr_mkt_relative"] > 0.9
    tr2 = T.tracking_stats(mkt, hi, mkt)               # holding the market: high T1 but T2 undefined/fails
    assert not tr2["t2_pass"]


def test_latest_fact_point_in_time_and_priority():
    f = pd.DataFrame({"val": [100.0, 200.0, 300.0, 250.0],
                      "end": pd.to_datetime(["2019-12-31", "2020-03-31", "2020-06-30", "2020-03-31"]),
                      "filed": pd.to_datetime(["2020-02-01", "2020-05-01", "2020-08-01", "2020-05-01"]),
                      "days": [365.0, 90.0, 90.0, 90.0], "prio": [0, 0, 0, 1]})
    assert T.latest_fact(f, pd.Timestamp("2020-07-31"))["val"] == 200.0    # 06-30 fact filed after d
    assert T.latest_fact(f, pd.Timestamp("2020-08-02"))["val"] == 300.0
    assert T.latest_fact(f, pd.Timestamp("2020-05-01")) is not None and \
        T.latest_fact(f, pd.Timestamp("2020-05-01"))["val"] == 100.0          # filed ≤ d − 1 only
    assert T.latest_fact(f, pd.Timestamp("2022-01-31")) is None            # stale (> 456 days)


def test_foreign_filer_and_integrity_rules():
    forms = pd.DataFrame({"filed": pd.to_datetime(["2018-03-01", "2019-04-01"]), "form": ["10-K", "20-F"]})
    assert not T.foreign_filer(forms, pd.Timestamp("2019-01-31"))
    assert T.foreign_filer(forms, pd.Timestamp("2019-04-30"))
    assert not T.plausible(5e12) and not T.plausible(1e7) and T.plausible(1e11)
    assert T.turnover_implausible(3.7e8, 1e9) and not T.turnover_implausible(5e11, 1e9)
    assert T.turnover_implausible(3.87e12, 5.6e7)        # VSLR 2020-08: 1,000x share-count error


def test_parse_fallback_facts_tags_and_forms():
    raw = {"facts": {"us-gaap": {
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted": {"units": {"shares": [
            {"val": 5, "end": "2020-03-31", "start": "2020-01-01", "filed": "2020-05-01", "form": "10-Q"}]}},
        "WeightedAverageNumberOfSharesOutstandingBasic": {"units": {"shares": [
            {"val": 7, "end": "2020-03-31", "start": "2020-01-01", "filed": "2020-05-01", "form": "8-K"}]}}},
        "dei": {"EntityPublicFloat": {"units": {"USD": [
            {"val": 1e9, "end": "2019-06-30", "filed": "2020-02-01", "form": "10-K"}]}}}}}
    fb = T.parse_fallback_facts(raw)
    assert list(fb["basic"]["val"]) == [5.0] and list(fb["basic"]["prio"]) == [1]   # 8-K ignored
    assert len(fb["float"]) == 1 and set(fb["forms"]["form"]) == {"10-Q", "10-K"}


def test_monthly_compounding():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-03"])
    m = T.monthly(pd.Series([0.1, 0.1, -0.5], index=idx))
    assert m.iloc[0] == pytest.approx(0.21) and m.iloc[1] == pytest.approx(-0.5)
