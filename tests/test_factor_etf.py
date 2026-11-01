"""Offline tests for the C1 factor-ETF sleeve (strategies/factor_etf.py)."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.strategies.factor_etf import EtfHold, FactorEtfBlend, FactorEtfVolTarget, equal_risk_weights
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

ASSETS = ("SPY", "QUAL", "USMV", "MTUM")


def fpanels(n=900, seed=3, late=None):
    return panels(n=n, seed=seed, assets=ASSETS, late=late)


def test_equal_risk_weights_inverse_vol_and_warmup():
    idx = pd.bdate_range("2020-01-01", periods=80)
    rng = np.random.default_rng(0)
    a = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 80)))
    b = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 80)))
    close = pd.DataFrame({"A": a, "B": b}, index=idx)
    w = equal_risk_weights(close, 20)
    assert (w.iloc[:20] == 0).all().all()                      # 20 returns need 21 closes
    row = w.iloc[-1]
    vol = close.pct_change().iloc[-20:].std()
    assert row["A"] / row["B"] == pytest.approx(vol["B"] / vol["A"])
    assert row.sum() == pytest.approx(1.0)


def test_blend_needs_every_asset():
    p = fpanels(late={"MTUM": pd.Timestamp("2001-06-01")})
    w = FactorEtfBlend().weights(p)
    assert (w.loc[:"2001-06-01"].sum(axis=1) == 0).all()       # MTUM not live → nothing held
    assert np.allclose(w.loc["2002-01-01":, ["QUAL", "USMV", "MTUM"]].sum(axis=1), 1.0)
    assert (w["SPY"] == 0).all()


def test_voltarget_bounded_cash_fills_rest_and_registered():
    p = fpanels()
    s = get_signal_strategy("factor_etf_voltarget")()
    assert isinstance(s, FactorEtfVolTarget)
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all()
    live = w.sum(axis=1) > 0
    assert np.allclose(w[live].sum(axis=1), 1.0)
    risky = w[["QUAL", "USMV", "MTUM"]].sum(axis=1)
    assert (risky <= 1 + 1e-12).all() and (risky[live] < 0.999).any()   # synthetic high-vol regimes de-risk
    assert set(s.rebalance) >= set(w.index[live][:1])


def test_voltarget_scales_blend_proportionally():
    p = fpanels()
    wb = FactorEtfBlend().weights(p)[["QUAL", "USMV", "MTUM"]]
    wv = FactorEtfVolTarget().weights(p)[["QUAL", "USMV", "MTUM"]]
    live = wv.sum(axis=1) > 0
    ratio = wv[live].div(wb[live]).dropna(axis=0)
    assert np.allclose(ratio.max(axis=1), ratio.min(axis=1))   # same mix, scaled by one exposure


def test_etf_hold_single_decision():
    p = fpanels(late={"USMV": pd.Timestamp("2001-06-01")})
    s = EtfHold(symbol="USMV")
    w = s.weights(p)
    assert (w.loc[:"2001-05-31", "USMV"] == 0).all() and (w.loc["2001-07-01":, "USMV"] == 1).all()
    assert len(s.rebalance) == 1


@pytest.mark.parametrize("cls", [FactorEtfBlend, FactorEtfVolTarget])
def test_no_lookahead(cls):
    check_no_lookahead(cls(), fpanels(), n_dates=6)
