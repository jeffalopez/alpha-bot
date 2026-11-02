"""R31-IWM (research/prereg/r31-iwm.md): synthetic panels only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.robustness import SymbolSwap
from alpha_bot.strategies.round3 import SpyCarver
from alpha_bot.strategies.round4 import R3_1_FDM
from alpha_bot.strategies.rq_r31_iwm import R31Iwm, SymbolBuyHold
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def iwm_panels():
    return panels(n=900, seed=9, assets=["SPY", "IWM"], late={"IWM": pd.Timestamp("2000-06-01")})


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("r31_iwm")()
    assert isinstance(s, R31Iwm)
    assert s.params == {"sigma_target": 0.16, "vol_window": 20, "trend_weight": 0.5, "band": 0.10,
                        "cash_symbol": "CASH", "fdm": R3_1_FDM, "fdm_end": "1993-01-29", "symbol": "IWM"}
    assert get_signal_strategy("symbol_buy_hold")().params == {"symbol": "IWM"}


def test_equals_frozen_r31_swapped_onto_iwm_and_bounded():
    p = iwm_panels()
    s = R31Iwm()
    w = s.weights(p)
    inner = {k: v for k, v in s.params.items() if k != "symbol"}
    ref = SymbolSwap(SpyCarver(**inner), "IWM")
    pd.testing.assert_frame_equal(w, ref.weights(p))
    assert (w["SPY"] == 0).all() and (w["IWM"] > 0).any()
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()


def test_buy_hold_comparator():
    p = iwm_panels()
    b = SymbolBuyHold()
    w = b.weights(p)
    first = p.close["IWM"].first_valid_index()
    assert list(b.rebalance) == [first]
    assert (w.loc[first:, "IWM"] == 1.0).all() and (w.loc[w.index < first, "IWM"] == 0).all()
    assert (w.drop(columns="IWM") == 0).all().all()


def test_no_lookahead():
    p = iwm_panels()
    check_no_lookahead(R31Iwm(), p, n_dates=4)
    check_no_lookahead(SymbolBuyHold(), p, n_dates=3)
