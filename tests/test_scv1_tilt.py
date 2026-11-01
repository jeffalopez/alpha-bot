"""Offline tests for scripts/explore_scv1_smallvalue_tilt.py (SCV-1 tilt simulator), synthetic data only."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def _mod():
    path = Path(__file__).resolve().parents[1] / "scripts" / "explore_scv1_smallvalue_tilt.py"
    spec = importlib.util.spec_from_file_location("explore_scv1_smallvalue_tilt", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


IDX = pd.date_range("2001-01-31", periods=36, freq="ME")


def test_identical_flat_legs_trail_by_the_cost_gap_only():
    m = _mod()
    r = pd.Series(0.0, index=IDX)
    p = m.simulate(r, r, 0.25)
    # flat legs: only fees/drag move the weights, so trades are tiny and no gain is ever realized
    assert p["turnover"].max() < 0.01 and p["tax"].abs().max() < 1e-12
    drag = m.A.cost_drag(IDX, m.INTERNAL_COSTS, m.INTERNAL_TURNOVER)
    gap = (p["bench"] - p["ret"]).to_numpy()
    expect = (0.25 * ((m.FEE_SLEEVE - m.FEE_MKT) / 12 + drag)).to_numpy()
    assert np.allclose(gap, expect, atol=2e-5)


def test_december_rebalance_resets_weights_and_charges_cost():
    m = _mod()
    s = pd.Series(0.0, index=IDX)
    s.iloc[0] = 1.0                                   # sleeve doubles in January 2001
    mk = pd.Series(0.0, index=IDX)
    p = m.simulate(s, mk, 0.25, reb_bps=10.0)
    dec = p.index[p.index.month == 12]
    assert p.loc[dec[0], "turnover"] > 0.2            # sleeve ~40% of the book before the reset
    assert p.loc[dec[0], "tax"] > 0                   # a realized gain on the sleeve sale
    assert p.loc[dec[1], "turnover"] == pytest.approx(0.0, abs=1e-2)   # stays near target afterwards


def test_bars_need_every_condition():
    m = _mod()
    st = {"sharpe": 0.5, "mkt_sharpe": 0.4, "cagr_excess": 0.01, "max_dd": -0.5, "mkt_max_dd": -0.5}
    rep = {"full": st, "post_pub_1994_2015": dict(st), "decades": {str(i): {"cagr_excess": 0.01} for i in range(9)}}
    assert m.bars(rep, {0.15: rep, 0.35: rep})["VERDICT"] == "PASS"
    bad = {**rep, "post_pub_1994_2015": {**st, "cagr_excess": -0.001}}
    assert m.bars(bad, {0.15: rep, 0.35: rep})["VERDICT"] == "FAIL"
