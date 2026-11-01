"""Tracking-measurement helpers in `data/levered.py` (slot5 risk study) and the new `synthetic_fund` options."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.data.levered import (
    abdi_ranaldo_spread,
    drag_by_period,
    noise_stats,
    synthetic_fund,
    tracking_residuals,
)


def _series(vals, start="2020-01-01"):
    return pd.Series(vals, index=pd.bdate_range(start, periods=len(vals)), dtype=float)


def _under(n=600, seed=0):
    r = np.random.default_rng(seed).normal(0.0004, 0.01, n)
    return _series(100 * np.cumprod(1 + r))


def test_residuals_recover_the_synthetic_cost():
    u = _under()
    cash = _series(100 * np.cumprod(np.full(len(u), 1 + 0.02 / 252)))
    f = synthetic_fund(u, u, cash, multiple=3, fee=0.01, spread=0.005)
    res = tracking_residuals(f["close"], u, cash, 3)
    d = drag_by_period(res, 3, fee=0.01, freq=None).iloc[0]
    assert d["drag"] == pytest.approx(0.01 + 2 * 0.005, rel=1e-6)
    assert d["spread_tbill"] == pytest.approx(0.005, rel=1e-6)


def test_drag_spread_adds_back_the_underlying_etf_fee_and_basis():
    u = _under()
    cash = _series(np.full(len(u), 100.0))
    f = synthetic_fund(u, u, cash, multiple=2, fee=0.01, spread=0.0)
    res = tracking_residuals(f["close"], u, cash, 2)
    basis = {"ff": pd.Series(0.002, index=u.index)}
    d = drag_by_period(res, 2, fee=0.01, etf_fee=0.004, basis=basis, freq=None).iloc[0]
    assert d["spread_tbill"] == pytest.approx(0.008, rel=1e-6)          # (0.01 − 0.01 + 2·0.004) / 1
    assert d["spread_ff"] == pytest.approx(0.008 - 0.002, rel=1e-3)


def test_extra_rate_and_noise_defaults_leave_the_series_unchanged():
    u = _under(100)
    cash = _series(np.full(len(u), 100.0))
    a = synthetic_fund(u, u, cash, 3, 0.01)
    b = synthetic_fund(u, u, cash, 3, 0.01, extra_rate=pd.Series(0.0, index=u.index),
                       noise=pd.Series(0.0, index=u.index))
    pd.testing.assert_frame_equal(a, b)


def test_extra_rate_is_charged_on_the_borrowed_part_at_the_previous_close():
    u = _series(np.full(11, 100.0))
    cash = _series(np.full(11, 100.0))
    rate = _series([0.10] * 5 + [0.0] * 6)
    f = synthetic_fund(u, u, cash, 3, 0.0, spread=0.0, extra_rate=rate)
    r = f["close"].pct_change().dropna()
    days = u.index.to_series().diff().dt.days.dropna()
    expected = -2 * rate.shift(1).dropna() * days / 365
    np.testing.assert_allclose(r.to_numpy(), expected.to_numpy(), atol=1e-12)


def test_price_noise_shows_as_negative_autocorrelation():
    u = _under(2000, 1)
    cash = _series(np.full(len(u), 100.0))
    f = synthetic_fund(u, u, cash, 2, 0.0, spread=0.0)["close"]
    p = np.random.default_rng(2).normal(0, 0.005, len(f))       # transient premium/discount, 0.5% sd
    noisy = f * (1 + p)
    ns = noise_stats(tracking_residuals(noisy, u, cash, 2))
    assert ns["ac1"] < -0.4
    assert ns["price_noise_sd"] == pytest.approx(0.005, rel=0.15)


def test_abdi_ranaldo_is_zero_without_a_spread_and_positive_with_one():
    idx = pd.bdate_range("2020-01-01", periods=200)
    mid = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.01, 200))), index=idx)
    flat = pd.DataFrame({"open": mid, "high": mid, "low": mid, "close": mid})
    assert float(abdi_ranaldo_spread(flat).max()) == pytest.approx(0.0, abs=1e-12)
    bounce = np.where(np.random.default_rng(4).random(200) > 0.5, 1.005, 0.995)   # close at bid or ask (1% spread)
    wide = pd.DataFrame({"open": mid, "high": mid * 1.005, "low": mid * 0.995, "close": mid * bounce})
    assert 0.003 < float(abdi_ranaldo_spread(wide).median()) < 0.03
