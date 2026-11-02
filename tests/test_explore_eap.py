"""EAP-1: predicted announcement sessions (prior year + 364 days), window rows on the rule calendar, weights
(floor, SPY fill, universe at entry) and the no-look-ahead check."""
from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.explore_eap import EapWindow, predict_sessions, rule_sessions, window_rows
from alpha_bot.strategies.signal import check_no_lookahead

SESS = rule_sessions("2018-12-01", "2020-12-31")


def T(s: str) -> pd.Timestamp:
    return pd.Timestamp(s)


def test_predict_same_weekday_next_year_and_holiday_roll():
    got = predict_sessions(pd.Series([T("2019-07-23"), T("2019-07-03"), T("2018-12-26")]), SESS)
    assert got.iloc[0] == T("2020-07-21")          # Tue → Tue, 52 weeks later
    assert got.iloc[1] == T("2020-07-01")          # 2019-07-03 + 364 = 2020-07-01 (Wed), a session
    assert got.iloc[2] == T("2019-12-26")


def test_predict_holiday_rolls_forward():
    # 2019-07-05 (Fri) + 364 = 2020-07-03 (Fri): Independence Day observed → next session Mon 2020-07-06
    got = predict_sessions(pd.Series([T("2019-07-05")]), SESS)
    assert got.iloc[0] == T("2020-07-06")


def test_window_rows_positions():
    w = window_rows(pd.DataFrame({"instrument": ["A"], "P": [T("2020-07-21")]}), SESS, pre=10, post=1)
    p = SESS.get_loc(T("2020-07-21"))
    assert w["entry"].iloc[0] == SESS[p - 11] and w["last"].iloc[0] == SESS[p + 1]


def _panels(n_names: int = 40) -> Panels:
    idx = SESS[(SESS >= T("2019-06-03")) & (SESS <= T("2019-12-31"))]
    rng = np.random.default_rng(0)
    names = [f"S{i}" for i in range(n_names)] + ["SPY"]
    px = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (len(idx), len(names))), axis=0)),
                      index=idx, columns=names)
    uni = pd.DataFrame(True, index=idx, columns=names)
    uni["SPY"] = False
    uni.loc[: T("2019-08-15"), "S1"] = False          # S1 joins the universe mid-August
    bench = pd.DataFrame({k: px["SPY"] for k in ("open", "high", "low", "close")}).assign(volume=1e6)
    return Panels(open=px, high=px, low=px, close=px, volume=px * 0 + 1e6, universe=uni, benchmark=bench)


def _pred(n: int = 40) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    days = SESS[(SESS >= T("2019-07-01")) & (SESS <= T("2020-01-31"))]
    return pd.DataFrame({"instrument": [f"S{i % n}" for i in range(120)],
                         "P": [days[j] for j in rng.integers(0, len(days), 120)]})


def test_weights_floor_fill_and_entry_universe():
    data = _panels()
    pred = pd.DataFrame({"instrument": ["S0", "S1", "S2"], "P": [T("2019-08-20"), T("2019-08-20"), T("2020-01-06")]})
    w = EapWindow(pre=10, post=1, min_names=30).weights(data, {"pred": pred})
    p = data.index.get_loc(T("2019-08-20"))
    on = data.index[p - 11: p + 2]
    assert (w.loc[on, "S0"] == 1 / 30).all()
    assert (w.drop(on)["S0"] == 0).all()
    assert (w["S1"] == 0).all()                       # not in the universe at its entry decision row
    np.testing.assert_allclose(w.sum(axis=1), 1.0)
    assert (w["SPY"] >= 0).all()
    # S2's window starts inside the data even though P + post runs past it: entry rows are on
    p2 = data.index.get_loc(T("2019-12-18"))   # P = 2020-01-06 is past the data end; entry = P − 11 sessions
    assert (w.iloc[p2:]["S2"] > 0).all() and (w.iloc[: p2]["S2"] == 0).all()


def test_weights_above_floor_are_equal_and_fully_invested():
    data = _panels(60)
    pred = pd.DataFrame({"instrument": [f"S{i}" for i in range(2, 60)], "P": [T("2019-10-15")] * 58})
    w = EapWindow().weights(data, {"pred": pred})
    d = T("2019-10-15")
    assert abs(w.loc[d, "SPY"]) < 1e-12 and np.isclose(w.loc[d, "S5"], 1 / 58)


def test_no_lookahead():
    data = _panels()
    check_no_lookahead(EapWindow(), data, fundamentals={"pred": _pred()}, n_dates=8)
