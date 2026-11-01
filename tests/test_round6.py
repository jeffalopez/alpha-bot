"""R6-1 `spy_crash_only` (research/prereg/round6_crash_only.md)."""
import math

import numpy as np
import pandas as pd
import pytest
from test_strategy_library import spy_panels

from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round6 import V_HI, V_TARGET, SpyCrashOnly, crash_only_exposure
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def _returns_with_vol(vols, n_each=60, seed=0):
    """Daily returns in blocks of exactly-known 20-day vol: alternating ±a gives std a (ddof=1 ≈ a)."""
    out = []
    for v in vols:
        a = v / math.sqrt(252)
        out.append(np.tile([a, -a], n_each // 2))
    r = np.concatenate(out)
    return pd.Series(r, index=pd.bdate_range("2000-01-03", periods=len(r)))


def test_registered_with_frozen_params():
    cls = get_signal_strategy("spy_crash_only")
    assert cls is SpyCrashOnly
    p = SpyCrashOnly().params
    assert (p["v_hi"], p["v_target"], p["vol_window"], p["band"]) == (0.25, 0.20, 20, 0.10)
    assert (V_HI, V_TARGET) == (0.25, 0.20)


def test_regime_switch_logic():
    r = _returns_with_vol([0.15, 0.24, 0.40, 0.26], n_each=60)
    e = crash_only_exposure(r)
    assert e.iloc[:19].isna().all()                       # warm-up
    vol = r.rolling(20).std() * math.sqrt(252)
    # block ends: the 20-day window sits fully inside each block
    for k, v in enumerate([0.15, 0.24, 0.40, 0.26]):
        i = 60 * (k + 1) - 1
        assert vol.iloc[i] == pytest.approx(v, rel=0.03)
    assert e.iloc[59] == 1.0                              # 15% ≤ 25%: fully invested
    assert e.iloc[119] == 1.0                             # 24% ≤ 25%: still fully invested (B1 would be at 0.67)
    assert e.iloc[179] == pytest.approx(0.20 / vol.iloc[179])   # 40%: 0.5
    assert e.iloc[239] == pytest.approx(0.20 / vol.iloc[239])   # 26%: ≈ 0.77
    # exactly the rule, everywhere
    ok = vol.notna()
    expect = np.where(vol <= 0.25, 1.0, np.minimum(1.0, 0.20 / vol))
    assert np.allclose(e[ok], expect[ok.to_numpy()])


def test_threshold_edge_and_custom_params():
    r = _returns_with_vol([0.30], n_each=40)
    vol = (r.rolling(20).std() * math.sqrt(252)).iloc[-1]
    assert crash_only_exposure(r, v_hi=vol + 1e-9).iloc[-1] == 1.0      # σ̂ ≤ v_hi → 1
    assert crash_only_exposure(r, v_hi=vol - 1e-9).iloc[-1] == pytest.approx(0.20 / vol)
    assert crash_only_exposure(r, v_hi=0.10, v_target=0.50).iloc[-1] == 1.0   # target above σ̂: capped at 1
    with pytest.raises(ValueError):
        crash_only_exposure(r, v_hi=0.0)


def test_no_lookahead():
    p = spy_panels()
    check_no_lookahead(SpyCrashOnly(), p, n_dates=6)


def test_exposure_bounds_and_cash_complement():
    p = spy_panels()
    strat = SpyCrashOnly()
    w = strat.weights(p)
    assert set(w.columns) == {"SPY", "BIL"}
    assert (w >= -1e-12).all().all() and (w <= 1 + 1e-12).all().all()
    first = strat.rebalance[0]
    tot = w.loc[first:].sum(axis=1)
    assert np.allclose(tot, 1.0)                          # fully allocated after the first decision
    assert (w.loc[: first - pd.Timedelta(days=1)] == 0).all().all()
    # held exposure moves only on decision dates and by more than the band
    spy = w["SPY"]
    assert spy.loc[strat.rebalance].diff().abs().iloc[1:].min() > 0.10


def test_more_invested_than_b1_and_derisks_in_storms():
    p = spy_panels()
    co, b1 = SpyCrashOnly().weights(p)["SPY"], SpyVolTarget().weights(p)["SPY"]
    calm = (np.arange(len(p.index)) % 300) < 150
    live = np.arange(len(p.index)) >= 40
    # calm regime (~12.7% vol): crash-only is fully in; B1 is too (σ* 16%), both ≈ 1
    assert co[calm & live].mean() > 0.97
    # stormy regime (~31.7% vol): crash-only scales to 20% vol (≈ 0.63), B1 to 16% (≈ 0.5)
    storm = (~calm) & live & ((np.arange(len(p.index)) % 300) >= 175)
    assert 0.5 < co[storm].mean() < 0.75
    assert co[live].mean() > b1[live].mean()              # more invested than B1 on average
