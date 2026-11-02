"""CORE-TRANCHE (research/prereg/core-tranche.md): synthetic panels only."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import EtfTrendSleeve
from alpha_bot.strategies.round4 import R3_1_FDM, CorePortfolio
from alpha_bot.strategies.rq_core_tranche import CoreTranche, TranchedTrendSleeve, tranche_offsets
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def core_panels():
    return panels(n=1400, seed=3)


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("core_tranche")()
    assert isinstance(s, CoreTranche)
    assert s.params == {"cash_symbol": "CASH", "fdm": R3_1_FDM, "slippage_bps": 5.0, "n_tranches": 4}
    t = s.portfolio.sleeves["trend"]
    assert isinstance(t, TranchedTrendSleeve) and t.params["n_tranches"] == 4
    frozen = EtfTrendSleeve().params
    assert {k: v for k, v in t.params.items() if k != "n_tranches"} == frozen
    with pytest.raises(ValueError):
        CoreTranche(n_tranches=0)


def test_offsets():
    assert tranche_offsets(4) == [0, 5, 10, 15]
    assert tranche_offsets(3) == [0, 7, 14]
    assert tranche_offsets(5) == [0, 4, 8, 12, 16]
    assert tranche_offsets(1) == [0]


def test_n1_sleeve_equals_frozen_sleeve():
    p = core_panels()
    ref, s = EtfTrendSleeve(), TranchedTrendSleeve(n_tranches=1)
    pd.testing.assert_frame_equal(ref.weights(p), s.weights(p))
    assert pd.DatetimeIndex(s.rebalance).equals(pd.DatetimeIndex(ref.rebalance))


def test_n1_core_equals_core_portfolio_exactly():
    p = core_panels()
    ref, s = CorePortfolio(), CoreTranche(n_tranches=1)
    pd.testing.assert_frame_equal(ref.weights(p), s.weights(p))
    assert pd.DatetimeIndex(s.rebalance).equals(pd.DatetimeIndex(ref.rebalance))


def test_n4_decision_offsets_and_mean_of_tranches():
    p = core_panels()
    s = TranchedTrendSleeve(n_tranches=4)
    w = s.weights(p)
    me = month_end_decisions(p)
    decs = s.tranche_decisions(p)
    pos0 = p.index.get_indexer(me)
    for k, off in enumerate([0, 5, 10, 15]):
        assert (p.index.get_indexer(decs[k]) == (pos0 + off)[pos0 + off < len(p.index)]).all()
    assert pd.DatetimeIndex(s.rebalance).equals(decs[0].union(decs[1]).union(decs[2]).union(decs[3]))
    # late in the sample: the sleeve row = mean of the 4 tranches' latest decisions of the frozen signal
    full = s.daily_targets(p)
    t = p.index[-3]
    rows = [full.loc[d[d <= t][-1]] for d in decs]
    np.testing.assert_allclose(w.loc[t].to_numpy(), (sum(rows) / 4).to_numpy())


def test_core_bounded():
    w = CoreTranche().weights(core_panels())
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()


def test_no_lookahead():
    p = core_panels()
    check_no_lookahead(TranchedTrendSleeve(), p, n_dates=4)
    check_no_lookahead(CoreTranche(), p, n_dates=2)
