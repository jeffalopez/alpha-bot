"""Offline tests for round-3 strategies (R3-1 spy_carver, R3-2 etf_trend_sleeve / b1_trend_blend)."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.round3 import (
    CARVER_SCALARS,
    B1TrendBlend,
    EtfTrendSleeve,
    SpyCarver,
    carver_exposure,
    combined_forecast,
    diversification_multiplier,
    estimate_fdm,
    ewmac_forecasts,
    ewmac_raw,
    forecast_weights,
    trend_on,
    uncentered_corr,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

ASSETS = ("SPY", "EFA", "IEF", "TLT", "GLD", "DBC")


def panels(n=1500, seed=7, assets=ASSETS, late=None):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2000-01-03", periods=n)
    frames = {}
    for k, s in enumerate(assets):
        vol = np.where(np.arange(n) % 400 < 200, 0.006, 0.018) * (1 + 0.3 * k)
        drift = 0.0004 * np.sin(np.arange(n) / (90 + 20 * k))           # trending regimes
        c = 100 * np.exp(np.cumsum(rng.normal(drift, vol)))
        o = c * (1 + rng.normal(0, 0.001, n))
        df = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                           "volume": 1e6}, index=idx)
        if late and s in late:
            df.loc[df.index < late[s]] = np.nan
        frames[s] = df
    cash = 100 * np.exp(np.cumsum(np.full(n, 0.0001)))
    frames["CASH"] = pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0},
                                  index=idx)
    p = Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in
                  ("open", "high", "low", "close", "volume")}, benchmark=frames["SPY"], meta={"calendar": idx})
    return p


# ------------------------------------------------------------------ forecast machinery
def test_ewmac_raw_sign_and_warmup():
    idx = pd.bdate_range("2000-01-03", periods=600)
    up = pd.Series(np.linspace(100, 200, 600) + np.sin(np.arange(600)), index=idx)
    r = ewmac_raw(up, 16, 64)
    assert r.iloc[:63].isna().all() and r.iloc[64:].notna().all()
    assert (r.iloc[100:] > 0).all()
    assert (ewmac_raw(up[::-1].set_axis(idx), 16, 64).iloc[100:] < 0).all()


def test_forecast_scaling_and_caps():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("1990-01-01", periods=3000)
    p = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 3000))), index=idx)
    fc = ewmac_forecasts(p)
    assert list(fc.columns) == ["ewmac16_64", "ewmac32_128", "ewmac64_256"]
    assert fc.abs().max().max() <= 20 + 1e-12
    raw = ewmac_raw(p, 32, 128)
    pd.testing.assert_series_equal((raw * CARVER_SCALARS[(32, 128)]).clip(-20, 20), fc["ewmac32_128"],
                                   check_names=False)
    # a straight-line trend saturates at the cap
    line = pd.Series(np.linspace(100, 300, 1000) * (1 + 0.0005 * np.sin(np.arange(1000))), index=idx[:1000])
    assert (ewmac_forecasts(line).iloc[400:] == 20).all().all()
    F = combined_forecast(line, 0.5, fdm=2.5)
    assert F.max() <= 20 and F.iloc[400:].eq(20).all()


def test_uncentered_corr_and_fdm():
    idx = pd.RangeIndex(4)
    f = pd.DataFrame({"c": [10.0] * 4, "a": [1.0, -1, 1, -1], "b": [1.0, -1, 1, -1]}, index=idx)
    h = uncentered_corr(f)
    assert h.loc["c", "a"] == pytest.approx(0.0) and h.loc["a", "b"] == pytest.approx(1.0)
    assert h.loc["c", "c"] == pytest.approx(1.0)
    w = np.array([0.5, 0.25, 0.25])
    # wᵀHw = 0.25 + (0.25+0.25)² = 0.5 → FDM = √2
    assert diversification_multiplier(w, h) == pytest.approx(np.sqrt(2))
    # negative correlations are floored at 0; FDM is capped
    neg = np.array([[1, -0.9], [-0.9, 1]])
    assert diversification_multiplier([0.5, 0.5], neg) == pytest.approx(np.sqrt(2))
    assert diversification_multiplier([0.25] * 4, np.eye(4), cap=1.5) == 1.5
    # perfectly correlated → 1
    assert diversification_multiplier([0.5, 0.5], np.ones((2, 2))) == pytest.approx(1.0)
    assert forecast_weights(0.5, 3).tolist() == pytest.approx([0.5, 1 / 6, 1 / 6, 1 / 6])


def test_estimate_fdm_uses_only_pre_end_rows():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("1985-01-01", periods=3000)
    p = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 3000))), index=idx)
    end = idx[1500]
    a = estimate_fdm(p, 0.5, end)
    p2 = p.copy()
    p2.iloc[1500:] = p2.iloc[1500:] * np.exp(np.cumsum(rng.normal(0.003, 0.05, 1500)))   # change the future
    assert estimate_fdm(p2, 0.5, end) == pytest.approx(a)
    assert 1.0 <= a <= 2.5
    with pytest.raises(ValueError):
        estimate_fdm(p, 0.5, idx[300])


def test_carver_exposure_bounds():
    F = pd.Series([-20, -1, 0, 5, 10, 20, np.nan])
    vol = pd.Series([0.16, 0.16, 0.16, 0.16, 0.16, 0.08, 0.16])
    e = carver_exposure(F, vol)
    assert e.iloc[:3].eq(0).all()
    assert e.iloc[3] == pytest.approx(0.5) and e.iloc[4] == pytest.approx(1.0)
    assert e.iloc[5] == 1.0 and np.isnan(e.iloc[6])
    e2 = carver_exposure(pd.Series(np.linspace(-20, 20, 50)), pd.Series(np.linspace(0.01, 0.9, 50)))
    assert e2.between(0, 1).all()


# ------------------------------------------------------------------ R3-1 strategy
def test_spy_carver_bounds_and_no_lookahead():
    p = panels(assets=("SPY",))
    s = SpyCarver(fdm_end=str(p.index[800].date()))
    w = s.weights(p)
    assert w["SPY"].between(0, 1).all() and w.sum(axis=1).le(1 + 1e-12).all()
    assert w["CASH"].ge(-1e-12).all()
    assert w["SPY"].nunique() > 3
    held = w["SPY"]
    assert (held.diff().abs().dropna().pipe(lambda d: d[d > 0]) > 0.10).all()     # banded
    check_no_lookahead(s, p, dates=p.index[[850, 1000, 1150, 1300, 1490]])
    assert get_signal_strategy("spy_carver") is SpyCarver


def test_spy_carver_fixed_fdm_matches_estimate():
    p = panels(assets=("SPY",))
    end = str(p.index[800].date())
    f = estimate_fdm(p.close["SPY"], 0.5, end)
    a = SpyCarver(fdm_end=end).weights(p)
    b = SpyCarver(fdm=f).weights(p)
    pd.testing.assert_frame_equal(a, b)


# ------------------------------------------------------------------ R3-2
def test_trend_on_signal():
    idx = pd.bdate_range("2000-01-03", periods=400)
    close = pd.DataFrame({"UP": np.linspace(100, 150, 400), "DN": np.linspace(150, 100, 400)}, index=idx)
    cash = pd.Series(np.linspace(100, 101, 400), index=idx)
    on = trend_on(close, cash)
    assert on.iloc[:252].isna().all().all()
    assert (on["UP"].iloc[252:] == 1).all() and (on["DN"].iloc[252:] == 0).all()
    # an asset that barely rises but less than cash is off
    flat = pd.DataFrame({"F": np.linspace(100, 100.2, 400)}, index=idx)
    assert (trend_on(flat, cash)["F"].iloc[252:] == 0).all()


def test_sleeve_weights_bounds_monthly_and_no_lookahead():
    p = panels(late={"GLD": "2001-06-01", "DBC": "2002-06-03"})
    s = EtfTrendSleeve()
    w = s.weights(p)
    assert w.ge(-1e-12).all().all() and w.sum(axis=1).le(1 + 1e-9).all()
    active = w.sum(axis=1) > 0
    assert np.allclose(w[active].sum(axis=1), 1.0)
    assert (w.loc[w.index < "2002-06-03", "DBC"] == 0).all()      # not eligible before its history
    assert (w.drop(columns="CASH").gt(0).sum(axis=1) > 0).any()
    # only changes on month-ends
    chg = w.diff().abs().sum(axis=1) > 1e-12
    assert set(w.index[chg]) <= set(s.rebalance) | {w.index[0]}
    check_no_lookahead(s, p, dates=p.index[[400, 700, 1000, 1300, 1490]])


def test_sleeve_inverse_vol_equal_risk():
    p = panels()
    s = EtfTrendSleeve()
    dw = s.decision_weights(p)
    vol = p.close[list(ASSETS)].pct_change().rolling(63).std()
    d = dw.index[-1]
    on = dw.loc[d, list(ASSETS)] > 0
    risk = (dw.loc[d, list(ASSETS)] * vol.loc[d])[on]
    assert np.allclose(risk, risk.iloc[0])                        # equal risk among assets that are on


def test_blend_bounds_and_no_lookahead():
    p = panels()
    s = B1TrendBlend()
    w = s.weights(p)
    assert w.ge(-1e-12).all().all() and w.sum(axis=1).le(1 + 1e-9).all()
    c = s.components(p)
    a = c["a"]
    assert a.between(0, 1).all() and (a < 1).any()
    # month-end a matches the risk-weight formula
    d = c["months"][-1]
    vb, vs = c["r_b1"].loc[:d].tail(252).std(), c["r_sleeve"].loc[:d].tail(252).std()
    assert a.loc[d] == pytest.approx((0.7 / vb) / (0.7 / vb + 0.3 / vs))
    check_no_lookahead(s, p, dates=p.index[[800, 1000, 1200, 1400, 1490]])
