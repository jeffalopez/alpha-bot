"""TM-1 theme-momentum exploration: FF-49 mapping, industry momentum and vol-scaled 12-1 momentum."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.ff49 import FF49, ff49_industry
from alpha_bot.strategies.explore_theme_mom import (
    IndustryMomentumTop500,
    VolScaledMomentumTop500,
    formation_return,
    industry_panel,
)


def _panels(close: pd.DataFrame) -> Panels:
    return Panels(open=close, high=close, low=close, close=close, volume=close * 0 + 1e6,
                  universe=close.notna())


def test_ff49_mapping():
    assert len(FF49) == 49
    assert ff49_industry(3674) == "Chips"      # semiconductors
    assert ff49_industry(7372) == "Softw"
    assert ff49_industry(3571) == "Hardw"
    assert ff49_industry(6022) == "Banks"
    assert ff49_industry(9999) == "Other"     # unmatched → Other (French's convention)
    assert ff49_industry(None) is None
    assert ff49_industry("x") is None


def test_formation_return_skips_last_month():
    idx = pd.bdate_range("2020-01-01", periods=10)
    c = pd.DataFrame({"A": np.arange(1.0, 11.0)}, index=idx)
    fr = formation_return(c, lookback=5, skip=2)
    assert fr["A"].iloc[9] == pytest.approx(8.0 / 5.0 - 1)
    assert fr["A"].iloc[:5].isna().all()


def _industry_setup():
    idx = pd.bdate_range("2019-01-01", "2020-06-30")
    n = len(idx)
    t = np.arange(n)
    close = pd.DataFrame({
        "A1": 100 * 1.002 ** t, "A2": 100 * 1.0021 ** t, "A3": 100 * 1.0019 ** t,   # industry X: winners
        "B1": 100 * 0.999 ** t, "B2": 100 * 0.9991 ** t, "B3": 100 * 0.9989 ** t,   # industry Y: losers
        "C1": 100 * 1.01 ** t, "C2": 100 * 1.01 ** t,                              # Z: only 2 members → skipped
        "D1": 100 * 1.02 ** t, "D2": 100 * 1.02 ** t, "D3": 100 * 1.02 ** t,        # Other → excluded
    }, index=idx)
    p = _panels(close)
    lab = {"A1": "X", "A2": "X", "A3": "X", "B1": "Y", "B2": "Y", "B3": "Y", "C1": "Z", "C2": "Z",
           "D1": "Other", "D2": "Other", "D3": "Other"}
    from alpha_bot.strategies.library import month_end_decisions
    dec = month_end_decisions(p)
    ind = pd.DataFrame([lab] * len(dec), index=dec)
    return p, {"industry": ind}


def test_industry_momentum_picks_best_eligible_industry():
    p, f = _industry_setup()
    s = IndustryMomentumTop500(lookback=126, top_k=1)
    w = s.industry_weights(p, f)
    last = w.iloc[-1]
    assert last[["A1", "A2", "A3"]].tolist() == pytest.approx([1 / 3] * 3)
    assert last.drop(["A1", "A2", "A3"]).abs().sum() == 0      # Z (2 members) and Other are never held
    assert w.sum(axis=1).max() == pytest.approx(1.0)
    sc = s.scores(p, f).iloc[-1]
    assert np.isnan(sc["C1"]) and np.isnan(sc["D1"]) and sc["A1"] > sc["B1"]


def test_industry_momentum_two_industries_split_equally():
    p, f = _industry_setup()
    w = IndustryMomentumTop500(lookback=126, top_k=2).industry_weights(p, f).iloc[-1]
    assert w[["A1", "B1"]].tolist() == pytest.approx([1 / 6, 1 / 6])


def test_industry_momentum_no_lookahead():
    p, f = _industry_setup()
    s = IndustryMomentumTop500(lookback=126, top_k=1)
    w0 = s.industry_weights(p, f)
    c = p.close.copy()
    cut = w0.index[-3]
    c.loc[c.index > cut, ["B1", "B2", "B3"]] *= 50     # the future changes violently
    w1 = s.industry_weights(_panels(c), f)
    pd.testing.assert_frame_equal(w0.loc[:cut], w1.loc[:cut])


def test_industry_panel_prefers_point_in_time_sic():
    dates = pd.to_datetime(["2018-01-31", "2019-01-31"])
    pit = pd.DataFrame({"sic": ["3674"]}, index=pd.MultiIndex.from_tuples([(dates[1], "AAA")],
                                                                          names=["date", "ticker"]))
    ind, stats = industry_panel(dates, ["AAA", "BBB", "CCC"], pit_sic=pit,
                                current_sic={"AAA": 7372, "BBB": 6022, "CCC": None})
    assert ind.loc[dates[0], "AAA"] == "Softw" and ind.loc[dates[1], "AAA"] == "Chips"
    assert ind.loc[dates[1], "BBB"] == "Banks" and ind.loc[dates[1], "CCC"] is None
    assert stats["pit_differs_from_current_share"] == pytest.approx(1.0)


def _mom_setup(vol_hi: float):
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2018-01-01", "2020-12-31")
    n = len(idx)
    cols = {}
    for k in range(10):
        drift = 0.0002 * k
        cols[f"S{k}"] = 100 * np.exp(np.cumsum(drift + vol_hi * rng.standard_normal(n)))
    close = pd.DataFrame(cols, index=idx)
    close["CASH"] = 100.0
    p = _panels(close)
    p.universe["CASH"] = False
    return p


def test_vol_scaled_momentum_caps_exposure_and_parks_rest_in_cash():
    p = _mom_setup(0.03)       # ≈ 48% annual vol per name → exposure well below 1
    s = VolScaledMomentumTop500(top_n=3, target_vol=0.20)
    w, expo = s.decision_weights(p)
    e = expo.dropna()
    assert len(e) and (e < 1).all() and (e > 0).all()
    last = w.iloc[-1]
    assert last.sum() == pytest.approx(1.0)
    assert last["CASH"] == pytest.approx(1 - e.iloc[-1])
    assert (last.drop("CASH") > 0).sum() == 3


def test_vol_scaled_momentum_unscaled_and_low_vol():
    p = _mom_setup(0.002)      # calm names → exposure capped at 1, no leverage
    _, expo = VolScaledMomentumTop500(top_n=3, target_vol=0.20).decision_weights(p)
    assert expo.dropna().max() == pytest.approx(1.0)
    w, expo0 = VolScaledMomentumTop500(top_n=3, target_vol=None).decision_weights(_mom_setup(0.03))
    assert expo0.dropna().eq(1.0).all() and w["CASH"].abs().sum() == 0


def test_vol_scaled_momentum_no_lookahead():
    p = _mom_setup(0.02)
    s = VolScaledMomentumTop500(top_n=3, target_vol=0.20)
    w0, _ = s.decision_weights(p)
    c = p.close.copy()
    cut = w0.index[-4]
    c.loc[c.index > cut, "S0"] *= 10
    p2 = _panels(c)
    p2.universe["CASH"] = False
    w1, _ = s.decision_weights(p2)
    pd.testing.assert_frame_equal(w0.loc[:cut], w1.loc[:cut])
