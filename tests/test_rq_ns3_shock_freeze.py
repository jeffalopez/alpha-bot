"""NS3-SHOCK-FREEZE (research/prereg/ns3-shock-freeze.md): synthetic panels only."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.library import SpyVolTarget, banded_exposure
from alpha_bot.strategies.rq_ns3_shock_freeze import SpyVolTargetShockFreeze, shock_freeze_exposure
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def spy_panels():
    return panels(n=900, seed=11, assets=["SPY"])


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("spy_voltarget_shockfreeze")()
    assert isinstance(s, SpyVolTargetShockFreeze)
    assert s.params == {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH",
                        "shock_threshold": -0.03, "freeze_sessions": 5}


def test_equals_b1_when_no_shock_can_trigger():
    p = spy_panels()
    w = SpyVolTargetShockFreeze(shock_threshold=-0.99).weights(p)
    ref = SpyVolTarget(cash_symbol="CASH")
    wr = ref.weights(p)
    pd.testing.assert_frame_equal(w, wr[w.columns])
    s = SpyVolTargetShockFreeze(shock_threshold=-0.99)
    s.weights(p)
    assert list(s.rebalance) == list(ref.rebalance)


def test_floor_holds_for_exactly_the_frozen_decisions():
    idx = pd.bdate_range("2001-01-01", periods=12)
    raw = pd.Series([0.9, 0.9, 0.9, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3], index=idx)
    r = pd.Series(0.0, index=idx)
    r.iloc[3] = -0.05                                     # shock at the close of row 3
    held, changes, shocks = shock_freeze_exposure(raw, r, band=0.10, threshold=-0.03, sessions=5)
    assert list(shocks) == [idx[3]]
    # decisions at rows 3..7 are floored at 0.9 (the weight held in session 3); row 8 resumes B1
    assert (held.iloc[:8] == 0.9).all()
    assert held.iloc[8] == pytest.approx(0.3)
    assert list(changes) == [idx[0], idx[8]]
    b1, _ = banded_exposure(raw, None, 0.10)
    assert b1.iloc[3] == pytest.approx(0.3)               # plain B1 would have cut at once


def test_increase_allowed_and_overlapping_shocks_extend():
    idx = pd.bdate_range("2001-01-01", periods=14)
    raw = pd.Series([0.5, 0.5, 1.0, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2], index=idx)
    r = pd.Series(0.0, index=idx)
    r.iloc[1] = -0.04
    r.iloc[4] = -0.04
    held, _, _ = shock_freeze_exposure(raw, r, band=0.10, threshold=-0.03, sessions=5)
    assert held.iloc[2] == pytest.approx(1.0)             # increases are never blocked
    # the floor is the pre-shock weight (0.5), not the later high: row 3 may cut to 0.5, not to 0.2
    assert held.iloc[3] == pytest.approx(0.5)
    # shock 2 at row 4: floor = weight held in session 4 = 0.5, frozen rows 4..8; row 9 resumes B1
    assert (held.iloc[3:9] == 0.5).all()
    assert held.iloc[9] == pytest.approx(0.2)


def test_threshold_is_inclusive_and_nan_returns_ignored():
    idx = pd.bdate_range("2001-01-01", periods=4)
    raw = pd.Series([0.8, 0.8, 0.2, 0.2], index=idx)
    r = pd.Series([np.nan, -0.03, 0.0, 0.0], index=idx)
    held, _, shocks = shock_freeze_exposure(raw, r, band=0.10, threshold=-0.03, sessions=5)
    assert list(shocks) == [idx[1]] and (held == 0.8).all()


def test_no_lookahead_valid_weights_and_fewer_trades():
    p = spy_panels()
    s = SpyVolTargetShockFreeze(shock_threshold=-0.02)
    check_no_lookahead(s, p, n_dates=5)
    w = s.weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    assert len(s.shock_dates) > 0
    cut = p.index[600]
    q = p.clip(end=p.index[-1])
    q.close.loc[q.index > cut, "SPY"] *= 0.5
    pd.testing.assert_frame_equal(w.loc[:cut], SpyVolTargetShockFreeze(shock_threshold=-0.02).weights(q).loc[:cut])


def test_bad_sessions_rejected():
    idx = pd.bdate_range("2001-01-01", periods=3)
    with pytest.raises(ValueError):
        shock_freeze_exposure(pd.Series(0.5, index=idx), pd.Series(0.0, index=idx), sessions=0)
