"""Offline tests for round-4 strategies (C2 b1_gold, R4-1 core_portfolio)."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.portfolio.allocator import AllocatorConfig, fixed_budgets
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import _simulate
from alpha_bot.strategies.round4 import (
    CORE_ALLOCATOR,
    CORE_BUDGETS,
    B1Gold,
    core_portfolio,
    drifting_two_sleeve_fraction,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

GOLD_START = "2001-06-01"


def gold_panels(n=1500, seed=11):
    return panels(n=n, seed=seed, assets=("SPY", "GLD"), late={"GLD": pd.Timestamp(GOLD_START)})


# ------------------------------------------------------------------ C2 b1_gold
def test_drifting_fraction_resets_and_band():
    idx = pd.bdate_range("2020-01-01", periods=6)
    ra = pd.Series([0.0, 0.10, 0.10, 0.0, 0.0, 0.0], index=idx)
    rb = pd.Series(0.0, index=idx)
    live = pd.Series([False, True, True, True, True, True], index=idx)
    frac, resets = drifting_two_sleeve_fraction(ra, rb, live, 0.8, pd.DatetimeIndex([idx[5]]), 0.05)
    assert frac.iloc[0] == 1.0                       # not live: all in A
    assert frac.iloc[1] == pytest.approx(0.8)        # first live session resets
    # day 2: A +10% → 0.88/(0.88+0.2) = 0.8148 (within band, drifts)
    assert frac.iloc[2] == pytest.approx(0.88 / 1.08)
    assert list(resets) == [idx[1], idx[5]]
    assert frac.iloc[5] == pytest.approx(0.8)


def test_drifting_fraction_band_breach_resets():
    idx = pd.bdate_range("2020-01-01", periods=4)
    ra = pd.Series([0.0, 0.0, 0.5, 0.0], index=idx)
    frac, resets = drifting_two_sleeve_fraction(ra, pd.Series(0.0, index=idx), pd.Series(True, index=idx), 0.8,
                                                pd.DatetimeIndex([]), 0.05)
    assert idx[2] in resets and frac.iloc[2] == pytest.approx(0.8)


def test_b1_gold_registered_bounded_and_budget():
    p = gold_panels()
    s = get_signal_strategy("b1_gold")()
    assert isinstance(s, B1Gold)
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    assert (w.loc[:GOLD_START, "GLD"].iloc[:-1] == 0).all()        # no gold before it trades
    c = s.components(p)
    live = c["frac_b1"].index >= pd.Timestamp(GOLD_START)
    # budget respected: B1 fraction always within the 5 pp band of 80% once gold trades, exactly 80% on resets
    assert (c["frac_b1"][live] - 0.8).abs().max() <= 0.05 + 1e-12
    assert np.allclose(c["frac_b1"].loc[c["resets"]], 0.8)
    assert np.allclose(w.loc[c["resets"], "GLD"], 0.2)
    # month-ends after gold starts are all resets
    me = pd.Series(p.index, index=p.index).groupby(p.index.to_period("M")).max()
    me = pd.DatetimeIndex(me[me >= pd.Timestamp(GOLD_START)].to_numpy())
    assert set(me) <= set(c["resets"])
    # inside the B1 sleeve the weights are B1's, scaled by the fraction
    b1 = SpyVolTarget(cash_symbol="CASH").weights(p.select(["SPY", "CASH"]))
    pd.testing.assert_series_equal(w["SPY"], b1["SPY"] * c["frac_b1"], check_names=False)
    assert set(s.rebalance) >= set(c["resets"])


def test_b1_gold_no_lookahead():
    p = gold_panels()
    check_no_lookahead(B1Gold(), p, n_dates=4)


def test_b1_gold_drift_matches_simulated_sleeves():
    """The drifted fraction uses B1's own simulated returns (causal), not the realized combined portfolio."""
    p = gold_panels(n=900)
    s = B1Gold()
    c = s.components(p)
    b1 = SpyVolTarget(cash_symbol="CASH")
    bw = b1.weights(p.select(["SPY", "CASH"])).reindex(columns=p.symbols, fill_value=0.0)
    pd.testing.assert_series_equal(c["r_b1"], _simulate(bw, p, b1.rebalance, 5.0))


# ------------------------------------------------------------------ R4-1 core portfolio
def test_core_config_frozen():
    assert CORE_BUDGETS == {"b1": 0.4, "carver": 0.2, "trend": 0.4}
    assert CORE_ALLOCATOR.method == "blend" and CORE_ALLOCATOR.blend == 0.5
    assert CORE_ALLOCATOR.band == 0.05 and CORE_ALLOCATOR.vol_target is None
    np.testing.assert_allclose(fixed_budgets(["b1", "carver", "trend"], CORE_BUDGETS), [0.4, 0.2, 0.4])


def core_panels():
    return panels(n=1400, seed=3)


def test_core_portfolio_bounded_and_budgets():
    p = core_panels()
    s = core_portfolio(fdm=1.13)
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    alloc = s.last["allocation"]
    fr = alloc.fractions
    assert list(fr.columns) == ["b1", "carver", "trend"]
    assert np.allclose(fr.sum(axis=1), 1.0)
    # every target = ½ fixed budgets + ½ inverse-vol (≥ 0): each sleeve's target ≥ half its budget
    t = alloc.targets.dropna()
    assert len(t) > 0
    for k, b in CORE_BUDGETS.items():
        assert (t[k] >= 0.5 * b - 1e-12).all() and (t[k] <= 0.5 * b + 0.5 + 1e-12).all()
    # fractions reset to the target on decision dates
    for d in alloc.decisions:
        np.testing.assert_allclose(fr.loc[d].to_numpy(), alloc.targets.loc[d].to_numpy())


def test_core_portfolio_fixed_method_respects_budgets_exactly():
    p = core_panels()
    cfg = AllocatorConfig(method="fixed", risk_budgets=CORE_BUDGETS, band=0.05, cash_symbol="CASH")
    s = core_portfolio(fdm=1.13, config=cfg)
    s.weights(p)
    alloc = s.last["allocation"]
    for d in alloc.decisions:
        np.testing.assert_allclose(alloc.fractions.loc[d].to_numpy(), [0.4, 0.2, 0.4])
    # between resets the drift stays within the band of the budgets at each quarterly evaluation
    t = alloc.targets.dropna()
    assert np.allclose(t.to_numpy(), [0.4, 0.2, 0.4])


def test_core_portfolio_no_lookahead():
    p = core_panels()
    check_no_lookahead(core_portfolio(fdm=1.13), p, n_dates=3)
