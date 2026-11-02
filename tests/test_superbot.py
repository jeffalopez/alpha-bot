"""Offline tests for the SB super-bot combinations (prereg research/prereg/superbot_2026-11.md)."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import ASSETS, panels

from alpha_bot.backtest.vector import run_vector_backtest
from alpha_bot.data.levered import FUNDS, with_funds
from alpha_bot.strategies.round4 import CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy
from alpha_bot.strategies.superbot import SuperbotCore, SuperbotGrowth, tilt_equity


def sb_panels(n=1400, seed=5, scv_late=None):
    late = {"SCV": scv_late} if scv_late else None
    p = panels(n=n, seed=seed, assets=[*ASSETS, "SCV"], late=late)
    return p


def growth_sb_panels(n=1400, seed=5):
    return with_funds(sb_panels(n, seed), FUNDS, "CASH")


def test_registered_with_prereg_defaults():
    c = get_signal_strategy("superbot_core")()
    assert isinstance(c, SuperbotCore)
    assert (c.params["tilt"], c.params["gold_share"], c.params["drift_band"]) == (0.0, 0.20, 0.05)
    g = get_signal_strategy("superbot_growth")()
    assert isinstance(g, SuperbotGrowth) and isinstance(g, CoreGrowth)
    assert (g.params["tilt"], g.params["gold_share"]) == (0.25, 0.0)
    assert (g.params["sigma_target"], g.params["gross_cap"], g.params["vol_window"]) == (0.20, 2.5, 63)
    assert isinstance(g.core, SuperbotCore) and g.core.params["tilt"] == 0.25
    with pytest.raises(TypeError):
        SuperbotCore(leverage=2)
    with pytest.raises(ValueError):
        SuperbotCore(gold_share=1.0)


def test_tilt_moves_share_of_spy_only_where_available():
    idx = pd.bdate_range("2020-01-01", periods=3)
    w = pd.DataFrame({"SPY": [0.4, 0.4, 0.4], "TLT": [0.3, 0.3, 0.3], "CASH": [0.3, 0.3, 0.3]}, index=idx)
    out = tilt_equity(w, pd.Series([False, True, True], index=idx), 0.25)
    assert out["SCV"].tolist() == pytest.approx([0.0, 0.1, 0.1])
    assert out["SPY"].tolist() == pytest.approx([0.4, 0.3, 0.3])
    np.testing.assert_allclose(out.sum(axis=1), w.sum(axis=1))


def test_no_tilt_no_gold_equals_the_core():
    p = sb_panels()
    a = SuperbotCore(tilt=0.0, gold_share=0.0).weights(p)
    b = CorePortfolio().weights(p.select([*ASSETS, "CASH"])).reindex(columns=p.symbols, fill_value=0.0)
    np.testing.assert_allclose(a.to_numpy(), b.to_numpy(), atol=1e-12)


def test_core_gold_fraction_and_bounds():
    p = sb_panels()
    s = SuperbotCore(tilt=0.25, gold_share=0.2)
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    frac = s.last["frac_core"]
    live = frac[frac < 1.0]
    assert len(live) and (live.between(0.8 - 0.05 - 1e-9, 0.8 + 0.05 + 1e-9)).all()
    assert set(s.last["gold_resets"]) <= set(s.rebalance)
    assert (w["SCV"] > 0).any()


def test_scv_missing_early_means_no_tilt_then():
    p = sb_panels(scv_late="2002-01-01")
    w = SuperbotCore(tilt=0.25, gold_share=0.0).weights(p)
    assert (w.loc[w.index < "2002-01-01", "SCV"] == 0).all()
    assert (w.loc[w.index >= "2002-06-01", "SCV"] > 0).any()


def test_superbot_core_no_lookahead():
    check_no_lookahead(SuperbotCore(tilt=0.25, gold_share=0.2), sb_panels(), n_dates=3)


def test_superbot_growth_bounded_and_levered():
    p = growth_sb_panels()
    s = SuperbotGrowth(gold_share=0.2)
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all()
    assert (w.sum(axis=1) <= 1 + 1e-9).all()               # no borrowing
    assert (s.last["diag"]["gross"] <= 2.5 + 1e-9).all()
    assert (w[["UPRO", "TMF"]].sum(axis=1) > 0).any()
    assert (w["SCV"] > 0).any()                             # 1x small-value leg, no fund
    assert "SCV" not in {f for f, _ in s.params["funds"].values()}


def test_superbot_growth_no_lookahead():
    check_no_lookahead(SuperbotGrowth(gold_share=0.2), growth_sb_panels(), n_dates=3)


def test_superbot_growth_end_to_end_truncation_invariance():
    """Weights + change-date schedule + engine: equity up to D is unchanged when data after D is removed."""
    p = growth_sb_panels()

    def equity(d):
        s = SuperbotGrowth(gold_share=0.2)
        w = s.weights(d)
        return run_vector_backtest(w, d.open, d.close, rebalance=pd.DatetimeIndex(s.rebalance),
                                   slippage_bps=10, band=0.002).equity

    full = equity(p)
    for D in p.index[[900, 1200]]:
        cut = equity(p.clip(end=D))
        np.testing.assert_allclose(full.loc[:D].to_numpy(), cut.to_numpy(), rtol=0, atol=1e-10)
