"""Offline tests for the D8 diversifier-first core (prereg explore_d8_diversifier_trend.md)."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.explore_diversifier import (
    ADD_BUDGETS,
    diversifier_core,
    monthly_returns,
    select_crash_diversifiers,
)
from alpha_bot.strategies.signal import check_no_lookahead


def _month_closes(spy_m, other_m):
    idx = pd.date_range("2000-01-31", periods=len(spy_m) + 1, freq="ME")
    spy = 100 * np.cumprod(np.r_[1.0, 1 + np.asarray(spy_m)])
    return pd.DataFrame({"SPY": spy, **{k: 100 * np.cumprod(np.r_[1.0, 1 + np.asarray(v)])
                                        for k, v in other_m.items()}}, index=idx)


def test_selection_rule_uses_worst_decile_correlation_and_data_floor():
    rng = np.random.default_rng(0)
    spy = rng.normal(0.01, 0.04, 200)
    hedge = -0.5 * spy + rng.normal(0, 0.01, 200)        # negative everywhere
    beta = 0.8 * spy + rng.normal(0, 0.01, 200)          # positive everywhere
    late = hedge.copy()
    close = _month_closes(spy, {"HEDGE": hedge, "BETA": beta, "LATE": late})
    close.loc[close.index[:195], "LATE"] = np.nan        # too few worst months
    sel, diag = select_crash_diversifiers(close, ["HEDGE", "BETA", "LATE", "MISSING"])
    assert sel == ["HEDGE"]
    assert diag.attrs["n_worst_months"] == 20
    assert diag.loc["BETA", "corr"] > 0 and diag.loc["HEDGE", "corr"] < 0
    assert diag.loc["LATE", "n_worst"] < 8 and not diag.loc["MISSING", "selected"]


def test_monthly_returns_last_close_of_month():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    m = monthly_returns(pd.DataFrame({"A": [1.0, 2.0, 3.0, 3.0]}, index=idx))
    assert m["A"].iloc[1] == pytest.approx(0.5)


def test_diversifier_core_modes_bounded_and_causal():
    p = panels(n=1300, assets=("SPY", "SHY", "UUP", "EFA", "IEF", "TLT", "GLD", "DBC"))
    for mode in ("swap", "add"):
        s = diversifier_core(["SHY", "UUP"], mode, fdm=1.13)
        w = s.weights(p)
        assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
        assert set(s.sleeves) == ({"b1", "carver", "trend"} if mode == "swap" else set(ADD_BUDGETS))
    check_no_lookahead(diversifier_core(["SHY", "UUP"], "swap", fdm=1.13), p, n_dates=3)
    with pytest.raises(ValueError):
        diversifier_core(["SHY"], "other")
