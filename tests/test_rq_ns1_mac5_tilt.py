"""NS-1 MAC(5) reversal tilt (research/prereg/ns1-mac5-tilt*.md): synthetic panels only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.rq_ns1_mac5_tilt import (
    Mac5ReversalTilt,
    Mac5ReversalTiltVix,
    mac5_contrarian,
    tilt_exposure,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def spy_panels(vix=False):
    return panels(n=900, seed=5, assets=["SPY", "VIX"] if vix else ["SPY"])


def test_registered_and_defaults():
    assert get_signal_strategy("ns1_mac5_tilt") is Mac5ReversalTilt
    assert get_signal_strategy("ns1_mac5_tilt_vix") is Mac5ReversalTiltVix
    assert Mac5ReversalTilt().params == {"k": 0.18, "base": 0.9, "w_min": 0.7, "w_max": 1.0, "vol_window": 60,
                                         "cash_symbol": "CASH"}
    assert Mac5ReversalTiltVix().params["vix_window"] == 252


def test_mac5_formula():
    c = pd.Series([100.0, 101.0, 99.0, 98.0, 100.0, 103.0], index=pd.bdate_range("2020-01-01", periods=6))
    r = c.pct_change()
    s = mac5_contrarian(c)
    assert s.iloc[:4].isna().all()
    exp = -(4 * r.iloc[5] + 3 * r.iloc[4] + 2 * r.iloc[3] + r.iloc[2]) / 10
    assert np.isclose(s.iloc[5], exp)
    down = pd.Series(100 * 0.99 ** np.arange(6), index=c.index)
    assert mac5_contrarian(down).iloc[-1] > 0          # leans in after losses


def test_weights_band_and_budget():
    p = spy_panels()
    w = Mac5ReversalTilt().weights(p)
    on = w["SPY"] > 0
    assert on.iloc[:60].sum() == 0 and on.iloc[70:].all()          # warm-up holds nothing
    x = w.loc[on, "SPY"]
    assert (x >= 0.7 - 1e-12).all() and (x <= 1.0 + 1e-12).all()
    assert np.allclose(w.loc[on].sum(axis=1), 1.0) and np.isfinite(w.to_numpy()).all()
    assert x.nunique() > 50 and (x == 1.0).any() and (x == 0.7).any()


def test_vix_condition_gates_tilt():
    p = spy_panels(vix=True)
    plain = Mac5ReversalTilt().weights(p)["SPY"]
    w = Mac5ReversalTiltVix().weights(p)
    assert (w["VIX"] == 0).all()
    vix = p.close["VIX"]
    hi = vix > vix.rolling(252, min_periods=252).median()
    live = w["SPY"] > 0
    assert live.iloc[:251].sum() == 0 and live.iloc[260:].all()
    assert np.allclose(w.loc[live & ~hi, "SPY"], 0.9)
    assert np.allclose(w.loc[live & hi, "SPY"], plain[live & hi])
    assert 0 < (live & hi).sum() < live.sum()


def test_exposure_helper_matches_class():
    p = spy_panels()
    e = tilt_exposure(p.close["SPY"], 0.18, 0.9, 0.7, 1.0, 60)
    w = Mac5ReversalTilt().weights(p)["SPY"]
    assert np.allclose(e.fillna(0.0), w)


def test_no_lookahead():
    check_no_lookahead(Mac5ReversalTilt(), spy_panels(), n_dates=6)
    check_no_lookahead(Mac5ReversalTiltVix(), spy_panels(vix=True), n_dates=6)
