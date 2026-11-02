"""HALLOWEEN-POSTPUB (research/prereg/halloween-postpub.md): synthetic panels only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_halloween_postpub import HalloweenPostPub
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def spy_panels():
    return panels(n=900, seed=4, assets=["SPY"])


def test_defaults_and_registered():
    s = get_signal_strategy("halloween_postpub")()
    assert isinstance(s, HalloweenPostPub) and s.params == {"cash_symbol": "CASH"}


def test_season_rule_and_decisions():
    p = spy_panels()
    s = HalloweenPostPub()
    w = s.weights(p)
    me = month_end_decisions(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= 0).all() and np.allclose(w.sum(axis=1), 1.0)
    assert set(np.unique(w["SPY"])) <= {0.0, 1.0}
    dec = pd.DatetimeIndex(s.rebalance)
    assert set(dec.month) == {4, 10} and dec.isin(me).all()
    for d in dec:
        assert w.at[d, "SPY"] == (1.0 if d.month == 10 else 0.0)
    for d, x in w["SPY"].items():
        if d in dec:
            continue
        assert x == (1.0 if d.month in (11, 12, 1, 2, 3, 4) else 0.0), d
    for a0, a1 in zip(dec[:-1], dec[1:], strict=True):      # held state constant between decisions
        assert w.loc[a0:a1, "SPY"].iloc[:-1].nunique() == 1


def test_no_lookahead():
    check_no_lookahead(HalloweenPostPub(), spy_panels(), n_dates=6)
