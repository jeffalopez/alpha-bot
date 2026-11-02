"""MOM-QQQ (research/prereg/mom-qqq.md): synthetic panels only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import SymbolSwap
from alpha_bot.strategies.rq_mom_qqq import QqqVolTarget
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def qqq_panels():
    return panels(n=900, seed=5, assets=["SPY", "QQQ"])


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("qqq_voltarget")()
    assert isinstance(s, QqqVolTarget)
    assert s.params == {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "cash_symbol": "CASH", "symbol": "QQQ"}


def test_equals_b1_run_on_qqq():
    p = qqq_panels()
    w = QqqVolTarget().weights(p)
    ref = SymbolSwap(SpyVolTarget(cash_symbol="CASH"), "QQQ")
    wr = ref.weights(p)
    pd.testing.assert_frame_equal(w, wr[w.columns])
    assert (w["SPY"] == 0).all()
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()


def test_no_lookahead_and_future_bar():
    p = qqq_panels()
    check_no_lookahead(QqqVolTarget(), p, n_dates=5)
    w0 = QqqVolTarget().weights(p)
    cut = p.index[600]
    q = p.clip(end=p.index[-1])
    q.close.loc[q.index > cut, "QQQ"] *= 0.5
    pd.testing.assert_frame_equal(w0.loc[:cut], QqqVolTarget().weights(q).loc[:cut])
