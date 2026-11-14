"""Offline tests for LOT-1 `lottery_veto` (prereg research/prereg/lottery-veto.md)."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_lottery_veto import (
    CapWeightUniverse,
    LotteryVeto,
    salience_at,
    top_k_mean_at,
    veto_sets,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def _panels(closes: pd.DataFrame, universe: pd.DataFrame | None = None) -> Panels:
    o = closes * 1.001
    return Panels(open=o, high=np.maximum(o, closes), low=np.minimum(o, closes), close=closes,
                  volume=closes * 0 + 1e6, universe=universe, meta={"calendar": closes.index})


def world(n=300, k=40, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    vols = np.linspace(0.005, 0.05, k)
    rets = rng.normal(0.0003, 1.0, (n, k)) * vols
    closes = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=[f"S{i}" for i in range(k)])
    closes.iloc[:150, 5] = np.nan                    # late listing
    closes.iloc[200:, 7] = np.nan                    # delisting
    uni = closes.notna()
    uni.iloc[:, 3] = False                           # never a member
    p = _panels(closes, uni)
    dec = month_end_decisions(p)
    mcap = pd.DataFrame(np.linspace(1e9, 4e10, k)[None, :].repeat(len(dec), 0), index=dec, columns=closes.columns)
    mcap.iloc[:, 9] = np.nan                         # no share count
    return p, {"mcap": mcap}


def test_registered():
    assert get_signal_strategy("lottery_veto") is LotteryVeto
    assert get_signal_strategy("capweight_universe") is CapWeightUniverse
    assert CapWeightUniverse().params["veto_frac"] == 0.0


def test_top_k_mean_exact_and_min_obs():
    idx = pd.bdate_range("2020-01-01", periods=30)
    r = np.zeros(30)
    r[[10, 12, 20, 25, 27, 28]] = [0.05, 0.01, 0.04, 0.03, 0.02, -0.10]
    c = pd.DataFrame({"a": 100 * np.cumprod(1 + r)}, index=idx)
    s = top_k_mean_at(c, pd.DatetimeIndex([idx[29], idx[10]]), window=21, k=5, min_obs=15)
    # window ending at row 29 = returns rows 9..29: top 5 = .05 .04 .03 .02 .01
    assert s.iloc[0, 0] == pytest.approx(np.mean([0.05, 0.04, 0.03, 0.02, 0.01]))
    assert np.isnan(s.iloc[1, 0])                    # only 10 returns by row 10


def test_salience_flags_standout_up_day():
    idx = pd.bdate_range("2020-01-01", periods=25)
    rng = np.random.default_rng(1)
    base = rng.normal(0, 0.005, (25, 6))
    base[20, 0] = 0.15                               # one salient up day for a
    base[20, 1] = -0.15                              # one salient down day for b
    c = pd.DataFrame(100 * np.cumprod(1 + base, axis=0), index=idx, columns=list("abcdef"))
    st = salience_at(c, pd.DatetimeIndex([idx[-1]]), window=21, min_obs=15).iloc[0]
    assert st["a"] > 0 and st["b"] < 0
    assert st["a"] == st.max() and st["b"] == st.min()


def test_salience_zero_for_constant_returns():
    idx = pd.bdate_range("2020-01-01", periods=25)
    c = pd.DataFrame({"a": 100 * 1.01 ** np.arange(25), "b": 100 * 1.01 ** np.arange(25)}, index=idx)
    st = salience_at(c, pd.DatetimeIndex([idx[-1]]), window=21, min_obs=15).iloc[0]
    assert abs(st["a"]) < 1e-12 and abs(st["b"]) < 1e-12


def test_veto_sets_count_and_buffer():
    cols = [f"x{i}" for i in range(20)]
    d = pd.DatetimeIndex(["2020-01-31", "2020-02-28", "2020-03-31"])
    s = pd.DataFrame([np.arange(20.0), np.arange(20.0), np.arange(20.0)], index=d, columns=cols)
    s.loc[d[1], "x19"] = 16.5                        # falls to rank 3 of 20: inside the keep band (≤ 4)
    s.loc[d[2], "x19"] = 10.0                        # rank 10: out of the band → returns
    el = pd.DataFrame(True, index=d, columns=cols)
    v = veto_sets(s, el, 0.10, 0.20)
    assert v.loc[d[0]].sum() == 2 and v.loc[d[0], ["x18", "x19"]].all()
    assert v.loc[d[1], "x19"]                        # kept vetoed by the buffer
    assert v.loc[d[1]].sum() == 3                    # x18, x17(new top-2 member) and buffered x19
    assert not v.loc[d[2], "x19"]
    none = veto_sets(s, el, 0.0, 0.20)
    assert not none.to_numpy().any()


def test_weights_cap_weighted_and_veto_redistributes():
    p, f = world()
    w = LotteryVeto().decision_weights(p, f)
    b = CapWeightUniverse().decision_weights(p, f)
    row, brow = w.iloc[-1], b.iloc[-1]
    assert row.sum() == pytest.approx(1.0) and brow.sum() == pytest.approx(1.0)
    assert (row >= 0).all()
    assert row["S3"] == 0 and row["S9"] == 0 and brow["S3"] == 0 and brow["S9"] == 0
    held_b = brow[brow > 0]
    mc = f["mcap"].iloc[-1][held_b.index]
    assert np.allclose(held_b.to_numpy(), (mc / mc.sum()).to_numpy())
    vetoed = (brow > 0) & (row == 0)
    n = int((brow > 0).sum())
    assert vetoed.sum() >= round(0.10 * n)
    kept = row[row > 0]
    assert np.allclose(kept.to_numpy(), (brow[kept.index] / brow[kept.index].sum()).to_numpy())
    sc = LotteryVeto().raw_scores(p).iloc[-1]
    assert sc[vetoed[vetoed].index].min() >= sc[kept.index].max() - 1e-12 or vetoed.sum() > round(0.10 * n)


def test_st_variant_runs_and_needs_mcap():
    p, f = world()
    w = LotteryVeto(signal="st").decision_weights(p, f)
    assert np.allclose(w.sum(axis=1)[w.sum(axis=1) > 0], 1.0)
    with pytest.raises(ValueError):
        LotteryVeto().weights(p, None)


def test_no_lookahead():
    p, f = world()
    for s in (LotteryVeto(), LotteryVeto(signal="st"), CapWeightUniverse()):
        check_no_lookahead(s, p, fundamentals=f, truncate_fundamentals=lambda fu, d: {"mcap": fu["mcap"].loc[:d]})
