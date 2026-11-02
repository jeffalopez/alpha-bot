"""CORE-LAG1 (research/prereg/core-lag1.md): synthetic panels only."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.round4 import R3_1_FDM, CorePortfolio
from alpha_bot.strategies.rq_core_lag1 import CoreLag1, shift_sessions
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def core_panels():
    return panels(n=1400, seed=3)


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("core_lag1")()
    assert isinstance(s, CoreLag1)
    assert s.params == {"cash_symbol": "CASH", "fdm": R3_1_FDM, "slippage_bps": 5.0, "lag": 1}
    with pytest.raises(ValueError):
        CoreLag1(lag=-1)


def test_lag0_equals_core_exactly():
    p = core_panels()
    ref, s = CorePortfolio(), CoreLag1(lag=0)
    pd.testing.assert_frame_equal(ref.weights(p), s.weights(p))
    assert pd.DatetimeIndex(s.rebalance).equals(pd.DatetimeIndex(ref.rebalance))


def test_lag1_is_the_shifted_frame_and_bounded():
    p = core_panels()
    ref, s = CorePortfolio(), CoreLag1()
    wr, ws = ref.weights(p), s.weights(p)
    pd.testing.assert_frame_equal(ws.iloc[1:], wr.shift(1).iloc[1:])
    assert ws.iloc[0]["CASH"] == 1.0 and ws.iloc[0].drop("CASH").eq(0).all()
    a = ws.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (ws.sum(axis=1) <= 1 + 1e-9).all()
    exp = shift_sessions(pd.DatetimeIndex(ref.rebalance), p.index, 1)
    assert pd.DatetimeIndex(s.rebalance).equals(exp)
    pos = p.index.get_indexer(pd.DatetimeIndex(ref.rebalance))
    assert (p.index.get_indexer(exp) == (pos + 1)[pos + 1 < len(p.index)]).all()


def test_shift_sessions_drops_past_end():
    idx = pd.bdate_range("2020-01-01", periods=5)
    assert list(shift_sessions(idx[[0, 4]], idx, 1)) == [idx[1]]


def test_no_lookahead():
    check_no_lookahead(CoreLag1(), core_panels(), n_dates=2)


def test_future_bar_change_never_moves_earlier_weights():
    p = core_panels()
    w0 = CoreLag1().weights(p)
    cut = p.index[1000]
    bumped = p.clip(end=p.index[-1])
    bumped.close.loc[bumped.index > cut, "SPY"] *= 1.5
    bumped.open.loc[bumped.index > cut, "SPY"] *= 1.5
    w1 = CoreLag1().weights(bumped)
    pd.testing.assert_frame_equal(w0.loc[:cut], w1.loc[:cut])
