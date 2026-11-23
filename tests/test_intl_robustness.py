"""scripts/intl_robustness.py (INTL-R, prereg intl_robustness_2026-11.md): offline checks of the region carry and
the pre-registered verdict mapping. No network."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import FIELDS, Panels

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture(scope="module")
def ir():
    sys.path.insert(0, str(SCRIPTS))
    try:
        yield importlib.import_module("intl_robustness")
    finally:
        sys.path.remove(str(SCRIPTS))


def _panel(idx: pd.DatetimeIndex) -> Panels:
    c = pd.DataFrame({"SPY": np.linspace(100, 110, len(idx)), "CASH": 100.0}, index=idx)
    return Panels(**{f: (c if f != "volume" else c * 0) for f in FIELDS})


def test_region_carry_is_causal_and_benchmarked(ir):
    us = pd.bdate_range("2000-01-03", periods=6)
    region = pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.DatetimeIndex(
        ["1999-12-31", "2000-01-03", "2000-01-05", "2000-01-12"]), name="X")
    p = ir.with_region(_panel(us), "X", region)
    got = p.close["X"]
    # each US date carries the last regional level on or before it (never a later one)
    assert got.tolist() == [2.0, 2.0, 3.0, 3.0, 3.0, 3.0]
    assert (p.open["X"] == got).all() and p.benchmark["close"].equals(got)
    assert "SPY" in p.symbols and "CASH" in p.symbols


def test_region_before_first_level_is_nan(ir):
    us = pd.bdate_range("2000-01-03", periods=3)
    region = pd.Series([5.0], index=pd.DatetimeIndex(["2000-01-04"]))
    got = ir.with_region(_panel(us), "X", region).close["X"]
    assert np.isnan(got.iloc[0]) and got.iloc[1:].tolist() == [5.0, 5.0]


def _rows(n_sharpe: int, n_dd: int, n: int = 12) -> dict:
    return {f"m{i}": {"win_sharpe": i < n_sharpe, "win_dd": i < n_dd, "win_cagr": False, "goal": False,
                      "too_good": False, "excess_sharpe": 0.3, "bh_excess_sharpe": 0.2, "max_dd": -0.2,
                      "bh_max_dd": -0.5, "cagr": 0.05, "bh_cagr": 0.06} for i in range(n)}


@pytest.mark.parametrize("s,d,label", [(7, 7, "HOLDS UP"), (12, 6, "MIXED"), (6, 7, "MIXED"),
                                        (6, 6, "DOES NOT HOLD")])
def test_verdict_mapping_matches_prereg(ir, s, d, label):
    v = ir.verdict(_rows(s, d))
    assert v["verdict"] == label and v["sharpe_wins"] == s and v["dd_wins"] == d


def test_end_is_before_holdout(ir):
    assert ir.END < pd.Timestamp("2023-01-01")
    assert len(ir.ETFS) + len(ir.REGIONS) == 12
