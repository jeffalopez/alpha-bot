"""B1-DOWNSIDE-VOL (research/prereg/b1-downside-vol.md): synthetic panels only."""
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.research import prereg as P
from alpha_bot.strategies.library import SpyVolTarget, realized_vol
from alpha_bot.strategies.rq_b1_downside_vol import SpyDownsideVolTarget, downside_vol, downside_vol_exposure
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

PREREG = Path(__file__).resolve().parents[1] / "research" / "prereg"
FROZEN = {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH", "semi_scale": 2.0,
          "min_neg": 3, "extra_lag": 0}


def spy_panels(n=900, seed=11):
    return panels(n=n, seed=seed, assets=["SPY"])


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("spy_downvol_target")()
    assert isinstance(s, SpyDownsideVolTarget) and s.params == FROZEN
    pr = P.parse(PREREG / "b1-downside-vol.md")
    assert pr.params == FROZEN and pr.free_params == ("vol_window",) and pr.plateau
    lag = P.parse(PREREG / "b1-downside-vol-lag1.md")
    assert lag.params == {**FROZEN, "extra_lag": 1} and lag.family == pr.family == "b1_downside_vol"
    # the running B1 class is untouched: same defaults as before
    assert SpyVolTarget().params == {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "cash_symbol": "BIL"}


def test_downside_vol_formula_by_hand():
    r = pd.Series([0.01, -0.02, 0.03, -0.01, -0.03, 0.02])
    v = downside_vol(r, window=6, semi_scale=2.0, min_neg=3)
    want = math.sqrt(252 * 2.0 * (0.02 ** 2 + 0.01 ** 2 + 0.03 ** 2) / 6)
    assert v.iloc[:5].isna().all() and v.iloc[5] == pytest.approx(want)
    assert downside_vol(r, 6, 1.0, 3).iloc[5] == pytest.approx(want / math.sqrt(2))


def test_few_negative_days_use_the_double_window():
    r = pd.Series([-0.02, -0.01, 0.01, -0.03, 0.01, 0.02, 0.01, -0.01])
    v = downside_vol(r, window=4, semi_scale=2.0, min_neg=3)
    # last 4 returns hold one negative day (< 3) -> all 8 days, divided by 8
    assert v.iloc[7] == pytest.approx(math.sqrt(252 * 2.0 * (0.02 ** 2 + 0.01 ** 2 + 0.03 ** 2 + 0.01 ** 2) / 8))
    # row 3 has 3 negatives in its own 4 days; rows 4..6 have fewer and the double window is not full yet -> NaN
    assert v.iloc[3] == pytest.approx(math.sqrt(252 * 2.0 * (0.02 ** 2 + 0.01 ** 2 + 0.03 ** 2) / 4))
    assert v.iloc[:3].isna().all() and v.iloc[4:7].isna().all()
    up = pd.Series([0.01] * 12)
    assert (downside_vol(up, 4).iloc[7:] == 0).all()
    assert (downside_vol_exposure(up, 0.16, 4).iloc[7:] == 1.0).all()       # no downside at all -> the cap


def test_scale_matches_total_vol_for_symmetric_returns():
    rng = np.random.default_rng(3)
    r = pd.Series(rng.normal(0.0, 0.01, 60_000))
    dv = downside_vol(r, 20).dropna()
    tv = realized_vol(r, 20).dropna()
    assert np.sqrt((dv ** 2).mean()) == pytest.approx(np.sqrt((tv ** 2).mean()), rel=0.02)


def test_weights_bounded_and_only_the_estimator_differs_from_b1():
    p = spy_panels()
    s = SpyDownsideVolTarget()
    w = s.weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= 0).all() and (w.sum(axis=1) <= 1 + 1e-12).all()
    assert (w["SPY"] <= 1.0).all() and (w["SPY"] > 0).any() and (w["SPY"] < 1).any()
    started = w.index >= s.rebalance[0]
    assert np.allclose(w.loc[started].sum(axis=1), 1.0)                      # SPY + CASH = 100% once it starts
    held = w["SPY"]
    moves = held.diff().abs()
    assert (moves[moves > 0].iloc[1:] > 0.10).all()                          # B1's band: no small trades
    b1 = SpyVolTarget(cash_symbol="CASH").weights(p)
    assert not np.allclose(b1["SPY"].to_numpy(), held.to_numpy())            # a different book than B1


def test_upside_volatility_does_not_cut_exposure_but_downside_does():
    idx = pd.bdate_range("2001-01-01", periods=120)
    up = np.where(np.arange(120) % 2 == 0, 0.03, -0.001)                    # big up days, tiny down days
    down = -up
    for rets, full in ((up, True), (down, False)):
        c = pd.Series(100 * np.cumprod(1 + rets), index=idx)
        raw = downside_vol_exposure(c.pct_change(fill_method=None), 0.16, 20).dropna()
        assert (raw == 1.0).all() if full else (raw < 0.5).all()


def test_no_lookahead_and_lag_knob():
    p = spy_panels()
    check_no_lookahead(SpyDownsideVolTarget(), p, n_dates=6)
    check_no_lookahead(SpyDownsideVolTarget(extra_lag=1), p, n_dates=6)
    s0, s1 = SpyDownsideVolTarget(), SpyDownsideVolTarget(extra_lag=1)
    r0, _ = s0.raw_exposure(p)
    r1, _ = s1.raw_exposure(p)
    pd.testing.assert_series_equal(r1, r0.shift(1))
    # changing a future bar never changes an earlier raw exposure
    q = spy_panels()
    k = 600
    q.close.iloc[k:, q.close.columns.get_loc("SPY")] *= 0.5
    r0b, _ = SpyDownsideVolTarget().raw_exposure(q)
    pd.testing.assert_series_equal(r0.iloc[:k], r0b.iloc[:k])
    with pytest.raises(ValueError):
        SpyDownsideVolTarget(extra_lag=-1).weights(p)
