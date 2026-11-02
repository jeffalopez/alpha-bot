"""COUNTRY-MOM (research/prereg/country-mom.md): synthetic panels only."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_country_mom import COUNTRY_MARKETS, CountryMomentum
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def cm_panels():
    return panels(n=1100, seed=8, assets=list(COUNTRY_MARKETS))


def test_defaults_and_registered():
    s = get_signal_strategy("country_mom")()
    assert isinstance(s, CountryMomentum)
    assert s.params == {"markets": list(COUNTRY_MARKETS), "cash_symbol": "CASH", "top_n": 3, "lookback": 252,
                        "skip": 21}
    with pytest.raises(ValueError):
        CountryMomentum(top_n=0).weights(cm_panels())


@pytest.mark.parametrize("n", [2, 3, 4])
def test_rule_matches_hand_computation(n):
    p = cm_panels()
    s = CountryMomentum(top_n=n)
    w = s.weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    dec = pd.DatetimeIndex(s.rebalance)
    assert dec.isin(month_end_decisions(p)).all() and len(dec) > 20
    c = p.close
    for d in dec[::5]:
        i = p.index.get_loc(d)
        sc = {k: c[k].iloc[i - 21] / c[k].iloc[i - 252] - 1 for k in [*COUNTRY_MARKETS, "CASH"]}
        top = sorted(COUNTRY_MARKETS, key=lambda k: -sc[k])[:n]
        exp = pd.Series(0.0, index=w.columns)
        for k in top:
            exp[k if sc[k] > sc["CASH"] else "CASH"] += 1 / n
        np.testing.assert_allclose(w.loc[d].to_numpy(), exp.to_numpy())
        assert np.isclose(w.loc[d].sum(), 1.0)


def test_no_lookahead():
    check_no_lookahead(CountryMomentum(), cm_panels(), n_dates=6)
