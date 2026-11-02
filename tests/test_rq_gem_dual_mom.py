"""GEM-DUAL-MOM (research/prereg/gem-dual-mom.md): synthetic panels only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_gem_dual_mom import GemDualMomentum
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def gem_panels():
    return panels(n=1200, seed=6, assets=["SPY", "EFA", "AGG"])


def test_defaults_and_registered():
    s = get_signal_strategy("gem_dual_mom")()
    assert isinstance(s, GemDualMomentum)
    assert s.params == {"us_symbol": "SPY", "intl_symbol": "EFA", "bond_symbol": "AGG", "cash_symbol": "CASH",
                        "lookback": 252}


def test_rule_matches_hand_computation():
    p = gem_panels()
    s = GemDualMomentum()
    w = s.weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= 0).all() and (w.sum(axis=1) <= 1 + 1e-12).all()
    dec = pd.DatetimeIndex(s.rebalance)
    assert dec.isin(month_end_decisions(p)).all() and len(dec) > 20
    c = p.close
    seen = set()
    for d in dec:
        i = p.index.get_loc(d)
        r = {k: c[k].iloc[i] / c[k].iloc[i - 252] - 1 for k in ("SPY", "EFA", "CASH")}
        exp = ("SPY" if r["SPY"] >= r["EFA"] else "EFA") if r["SPY"] > r["CASH"] else "AGG"
        assert w.at[d, exp] == 1.0 and w.loc[d].sum() == 1.0
        seen.add(exp)
    assert len(seen) >= 2
    assert (w.loc[: p.index[251]].sum(axis=1) == 0).all()


def test_no_lookahead():
    check_no_lookahead(GemDualMomentum(), gem_panels(), n_dates=6)
