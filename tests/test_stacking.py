"""Offline tests for P7 return stacking (`strategies/stacking.py`)."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy
from alpha_bot.strategies.stacking import ConstantLeverageSpy, ReturnStack, equity_leg, inverse_vol_shares

ASSETS = ("SPY", "SSO", "EFA", "IEF", "TLT", "GLD", "DBC")


def panels(n=1200, seed=7, assets=ASSETS, late=None):
    """Synthetic trending OHLCV panels plus a CASH index (same generator as tests/test_round3.py)."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2000-01-03", periods=n)
    frames = {}
    for k, s in enumerate(assets):
        vol = np.where(np.arange(n) % 400 < 200, 0.006, 0.018) * (1 + 0.3 * k)
        drift = 0.0004 * np.sin(np.arange(n) / (90 + 20 * k))
        c = 100 * np.exp(np.cumsum(rng.normal(drift, vol)))
        o = c * (1 + rng.normal(0, 0.001, n))
        df = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                           "volume": 1e6}, index=idx)
        if late and s in late:
            df.loc[df.index < late[s]] = np.nan
        frames[s] = df
    cash = 100 * np.exp(np.cumsum(np.full(n, 0.0001)))
    frames["CASH"] = pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0},
                                  index=idx)
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in
                     ("open", "high", "low", "close", "volume")}, benchmark=frames["SPY"], meta={"calendar": idx})


def data(late=None):
    return panels(late=late)


def test_equity_leg_feasibility():
    assert equity_leg(0.5, 2) == (0.5, 0.0)
    f, s = equity_leg(0.375, 2)
    assert f == pytest.approx(0.375) and s == pytest.approx(0.25)
    assert 2 * f + s == pytest.approx(1.0)               # 1.0x equity exposure
    with pytest.raises(ValueError):
        equity_leg(0.625, 2)
    assert equity_leg(0.5, 3)[1] == pytest.approx(0.25)


def test_inverse_vol_shares():
    v = pd.DataFrame({"a": [0.1, np.nan, np.nan], "b": [0.2, 0.2, np.nan]})
    s = inverse_vol_shares(v)
    assert s.iloc[0].tolist() == pytest.approx([2 / 3, 1 / 3])
    assert s.iloc[1].tolist() == pytest.approx([0.0, 1.0])
    assert s.iloc[2].sum() == 0.0


@pytest.mark.parametrize("overlay", ["trend", "gold", "bonds", "mix", "none"])
def test_weights_sum_to_one_and_leg(overlay):
    d = data()
    s = ReturnStack(overlay=overlay)
    w = s.weights(d)
    dw = s.decision_weights(d)
    assert np.allclose(dw.sum(axis=1), 1.0)
    assert (dw >= -1e-12).all().all()
    assert np.allclose(dw["SSO"], 0.5)
    assert len(s.rebalance) == len(dw)
    assert w.index.equals(d.index)
    if overlay == "gold":
        assert np.allclose(dw["GLD"], 0.5)
    if overlay == "bonds":
        assert np.allclose(dw["IEF"], 0.5)


def test_gold_without_price_is_cash():
    d = data(late={"GLD": pd.Timestamp("2002-06-01")})
    dw = ReturnStack(overlay="gold").decision_weights(d)
    early = dw[dw.index < "2002-05-01"]
    assert (early["GLD"] == 0).all() and np.allclose(early["CASH"], 0.5)
    assert np.allclose(dw[dw.index > "2002-07-01"]["GLD"], 0.5)


def test_mix_uses_available_components():
    d = data(late={"GLD": pd.Timestamp("2002-06-01")})
    s = ReturnStack(overlay="mix")
    sh = s.mix_shares(d, s.decision_weights(d).index)
    assert (sh.loc[:"2002-08-01", "gold"] == 0).all()     # < 63 GLD returns
    late = sh.loc["2003-06-01":]
    assert np.allclose(late.sum(axis=1), 1.0) and (late > 0).all().all()


def test_overlay_0375():
    dw = ReturnStack(overlay="bonds", overlay_weight=0.375).decision_weights(data())
    assert np.allclose(dw["SSO"], 0.375) and np.allclose(dw["SPY"], 0.25) and np.allclose(dw["IEF"], 0.375)


def test_lev0():
    d = data()
    for L, f in ((1.25, 0.25), (1.5, 0.5)):
        dw = ConstantLeverageSpy(leverage=L).decision_weights(d)
        assert np.allclose(dw["SSO"], f) and np.allclose(dw["SPY"], 1 - f)
    with pytest.raises(ValueError):
        ConstantLeverageSpy(leverage=2.5).decision_weights(d)


def test_registered_and_no_lookahead():
    assert get_signal_strategy("return_stack") is ReturnStack
    assert get_signal_strategy("lev0_constant_spy") is ConstantLeverageSpy
    d = data()
    for ov in ("trend", "mix"):
        check_no_lookahead(ReturnStack(overlay=ov), d, n_dates=3)


def test_bad_overlay():
    with pytest.raises(ValueError):
        ReturnStack(overlay="crypto")
