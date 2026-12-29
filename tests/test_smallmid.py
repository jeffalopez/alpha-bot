"""Offline tests for SM-1: per-name cost model, engine cost panel, rank band, 13D flag, buffer,
EDGAR-aware delisting haircut, and no look-ahead in the composite."""
import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import costs as K
from alpha_bot.backtest.delisting import classify_delistings
from alpha_bot.backtest.research import average_cost_bps
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.data.universe import build_membership, dollar_volume_ranks, month_end_sessions
from alpha_bot.strategies.library import buffered_selection
from alpha_bot.strategies.signal import check_no_lookahead
from alpha_bot.strategies.smallmid import (
    SmallMidComposite,
    activist_flag_panel,
    momentum_12_1,
    rank_band_mask,
)


# ------------------------------------------------------------------ cost estimator
def _bars(n=60, cols=("A", "B"), rng_frac=(0.02, 0.05)):
    idx = pd.bdate_range("2017-01-02", periods=n)
    c = pd.DataFrame({s: 50.0 for s in cols}, index=idx)
    hi = c * (1 + pd.Series(rng_frac, index=list(cols)) / 2)
    lo = c * (1 - pd.Series(rng_frac, index=list(cols)) / 2)
    return hi, lo, c


def test_range_cost_formula_and_floor():
    hi, lo, c = _bars()
    cost = K.range_cost_bps(hi, lo, c, k=0.10, floor_bps=15.0, window=21)
    # A: range 2% → 0.10 × 200 bps = 20 bps; B: range 5% → 50 bps (after warm-up)
    assert cost["A"].iloc[30] == pytest.approx(20.0)
    assert cost["B"].iloc[30] == pytest.approx(50.0)
    # a tight name gets the floor
    hi2, lo2, c2 = _bars(rng_frac=(0.005, 0.005))
    assert (K.range_cost_bps(hi2, lo2, c2) == 15.0).all().all()
    # first row has no history → floor; 2× stress = max(30, 0.2 × range)
    assert cost.iloc[0].tolist() == [15.0, 15.0]
    assert K.scaled(cost, 2.0)["B"].iloc[30] == pytest.approx(100.0)


def test_range_cost_has_no_lookahead():
    """Row t uses ranges on sessions ≤ t − 1 only: a shock on day t moves costs from t + 1 on."""
    hi, lo, c = _bars(n=80)
    base = K.range_cost_bps(hi, lo, c, window=3, min_periods=1)
    t = 50
    hi2 = hi.copy()
    hi2.iloc[t:, 0] *= 1.5                                    # wider ranges from day t on
    shocked = K.range_cost_bps(hi2, lo, c, window=3, min_periods=1)
    pd.testing.assert_frame_equal(base.iloc[: t + 1], shocked.iloc[: t + 1])
    assert shocked["A"].iloc[t + 2] > base["A"].iloc[t + 2]


def test_corwin_schultz_matches_hand_computation():
    idx = pd.bdate_range("2017-01-02", periods=2)
    h = pd.DataFrame({"X": [101.0, 102.0]}, index=idx)
    lo = pd.DataFrame({"X": [99.0, 100.0]}, index=idx)
    s = K.corwin_schultz_spread(h, lo)["X"].iloc[1]
    beta = math.log(101 / 99) ** 2 + math.log(102 / 100) ** 2
    gamma = math.log(102 / 99) ** 2
    den = 3 - 2 * math.sqrt(2)
    alpha = (math.sqrt(2 * beta) - math.sqrt(beta)) / den - math.sqrt(gamma / den)
    expect = max(0.0, 2 * (math.exp(alpha) - 1) / (1 + math.exp(alpha)))
    assert s == pytest.approx(expect)
    assert math.isnan(K.corwin_schultz_spread(h, lo)["X"].iloc[0])     # needs two days
    # a pure-volatility two-day move (no overlap) gives a negative raw estimate → 0
    h2 = pd.DataFrame({"X": [101.0, 111.0]}, index=idx)
    l2 = pd.DataFrame({"X": [99.0, 109.0]}, index=idx)
    assert K.corwin_schultz_spread(h2, l2)["X"].iloc[1] == 0.0


# ------------------------------------------------------------------ engine with a cost panel
def _flat_prices(n=10):
    idx = pd.bdate_range("2018-01-01", periods=n)
    px = pd.DataFrame({"A": 100.0, "B": 100.0}, index=idx)
    return idx, px


def test_engine_cost_panel_flat_equals_scalar():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2018-01-01", periods=120)
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (120, 3)), axis=0)), index=idx, columns=list("ABC"))
    w = pd.DataFrame(rng.dirichlet([1, 1, 1], 120) * 0.9, index=idx, columns=list("ABC"))
    a = run_vector_backtest(w, c, c, slippage_bps=25.0, rebalance="weekly")
    b = run_vector_backtest(w, c, c, slippage_bps=5.0, rebalance="weekly",
                            slippage_panel=pd.DataFrame(25.0, index=idx, columns=list("ABC")))
    np.testing.assert_allclose(a.equity.to_numpy(), b.equity.to_numpy(), rtol=1e-12)
    np.testing.assert_allclose(a.costs.to_numpy(), b.costs.to_numpy(), rtol=1e-9, atol=1e-9)
    assert average_cost_bps(b) == pytest.approx(25.0)


def test_engine_cost_panel_per_name_and_per_day():
    idx, px = _flat_prices()
    w = pd.DataFrame({"A": 0.4, "B": 0.4}, index=idx)      # cash left for the costs
    panel = pd.DataFrame({"A": 10.0, "B": 100.0}, index=idx)
    res = run_vector_backtest(w, px, px, slippage_bps=5.0, rebalance=idx[:1], slippage_panel=panel)
    # one buy of $40k each on day 1: costs 40 + 400 dollars
    assert res.costs.iloc[1] == pytest.approx(40_000 * 0.001 + 40_000 * 0.01)
    assert res.equity.iloc[-1] == pytest.approx(100_000 - res.costs.sum(), rel=1e-9)
    # the row of the fill session is charged, not the decision row
    panel2 = panel.copy()
    panel2.iloc[0] = 1000.0
    res2 = run_vector_backtest(w, px, px, slippage_bps=5.0, rebalance=idx[:1], slippage_panel=panel2)
    assert res2.costs.sum() == pytest.approx(res.costs.sum())


# ------------------------------------------------------------------ universe ranks
def test_dollar_volume_ranks_match_membership():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2016-01-04", periods=200)
    cols = [f"S{i}" for i in range(12)]
    close = pd.DataFrame(rng.uniform(3, 60, (200, 12)), index=idx, columns=cols)
    vol = pd.DataFrame(rng.uniform(1e4, 1e6, (200, 12)), index=idx, columns=cols)
    ranks = dollar_volume_ranks(close, vol, n=6)
    mem = build_membership(close, vol, n=6)
    pd.testing.assert_frame_equal(ranks.notna(), mem)
    r = ranks.iloc[-1].dropna()
    assert sorted(r.tolist()) == list(range(1, len(r) + 1))
    dv = (close * vol).rolling(60, min_periods=40).median().loc[ranks.index[-1], r.index]
    assert list(r.sort_values().index) == list(dv.sort_values(ascending=False).index)


def test_rank_band_mask_point_in_time():
    idx = pd.bdate_range("2019-01-01", "2019-03-29")
    me = month_end_sessions(idx)
    ranks = pd.DataFrame({"A": [400.0, 700.0, np.nan], "B": [1500.0, 2500.0, 600.0]}, index=me)
    m = rank_band_mask(ranks, idx, 501, 2000)
    assert not m.loc[:me[0] - pd.Timedelta(days=1)].any().any()     # before the first month-end
    assert not m.at[me[0], "A"] and m.at[me[0], "B"]
    feb = idx[(idx > me[0]) & (idx <= me[1])]
    assert not m.loc[feb[:-1], "A"].any() and m.loc[feb[:-1], "B"].all()   # January's ranks rule February
    assert m.at[me[1], "A"] and not m.at[me[1], "B"]


# ------------------------------------------------------------------ 13D flag
def test_activist_flag_known_time_and_window():
    d = pd.Timestamp("2020-06-30")
    ev = pd.DataFrame({"cik": [1, 2, 3, 4, 5], "event_type": ["activist_13d"] * 4 + ["sc13d_other"],
                       "accepted_ts": [d + pd.Timedelta(hours=15, minutes=59),     # before 16:00 → known
                                       d + pd.Timedelta(hours=16, minutes=1),      # after the close
                                       d - pd.Timedelta(days=59),                  # inside 60 days
                                       d - pd.Timedelta(days=61),                  # too old
                                       d - pd.Timedelta(days=1)]})                 # not activist
    hist = {"A": [1], "B": [2], "C": [9, 3], "D": [4], "E": [5]}
    f = activist_flag_panel(ev, hist, pd.DatetimeIndex([d, d + pd.Timedelta(days=1)]))
    assert f.loc[d].to_dict() == {"A": 1.0, "B": 0.0, "C": 1.0, "D": 0.0, "E": 0.0}
    assert f.iloc[1]["B"] == 1.0                                  # known the next day


# ------------------------------------------------------------------ buffer
def test_buffer_enter_top_exit_outside():
    dec = pd.DatetimeIndex(["2019-01-31", "2019-02-28", "2019-03-29"])
    cols = [f"S{i}" for i in range(10)]
    s0 = pd.Series(np.arange(10, 0, -1, dtype=float), index=cols)      # S0 best
    s1 = s0.copy()
    s1[["S0", "S1"]] = [4.5, 0.5]                    # S0 drops to rank 6 (≤ exit 6), S1 to rank 10 (> 6)
    sc = pd.DataFrame([s0, s1, s1], index=dec)
    h = buffered_selection(sc, dec, top_n=3, exit_rank=6)
    assert h.iloc[0][h.iloc[0]].index.tolist() == ["S0", "S1", "S2"]
    assert h.iloc[1]["S0"] and not h.iloc[1]["S1"] and h.iloc[1]["S2"] and h.iloc[1]["S3"]
    assert h.iloc[1].sum() == 3


# ------------------------------------------------------------------ EDGAR-aware haircut
def test_delisting_edgar_end_reason_overrides():
    idx = pd.bdate_range("2020-01-01", periods=20)
    c = pd.DataFrame({"CHEAPBUY": 3.0, "BKRPT": 20.0, "PLAIN": 3.0, "LIVE": 9.0}, index=idx)
    c.iloc[8:, :3] = np.nan
    p = Panels(open=c, high=c, low=c, close=c, volume=c)
    reasons = {"CHEAPBUY": "merger", "BKRPT": "bankruptcy"}
    info = classify_delistings(p, c, end_reason=lambda s, d: reasons.get(s))
    assert info.loc["CHEAPBUY", "reason"] == ""                       # bought out: no haircut despite $3
    assert info.loc["BKRPT", "reason"].startswith("EDGAR bankruptcy")  # $20 last close but bankrupt
    assert info.loc["PLAIN", "reason"].startswith("raw close")
    assert info.loc["CHEAPBUY", "end_reason"] == "merger"
    assert classify_delistings(p, c).loc["CHEAPBUY", "reason"].startswith("raw close")   # old rule unchanged


# ------------------------------------------------------------------ composite: no look-ahead
def _synthetic(n_sym=16, seed=4):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", "2018-12-31")
    cols = [f"S{k:02d}" for k in range(n_sym)]
    close = pd.DataFrame(30 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, (len(idx), n_sym)), axis=0)),
                         index=idx, columns=cols)
    opn = close.shift(1).fillna(close.iloc[0])
    p = Panels(open=opn, high=np.maximum(opn, close) * 1.01, low=np.minimum(opn, close) * 0.99, close=close,
               volume=close * 0 + 1e5, universe=close.notna(), meta={"calendar": idx})
    p.universe.iloc[:, :2] = False                       # two names outside the band
    me = month_end_sessions(idx)
    sig = {k: pd.DataFrame(rng.normal(size=(len(me), n_sym)), index=me, columns=cols)
           for k in ("gross_profitability", "accruals", "net_issuance")}
    sig["insider_opp"] = pd.DataFrame(rng.poisson(0.3, (len(me), n_sym)).astype(float), index=me, columns=cols)
    sig["activist_13d"] = pd.DataFrame((rng.random((len(me), n_sym)) < 0.05).astype(float), index=me, columns=cols)
    return p, {"signals": sig}


def _clip(f, d):
    return {"signals": {k: v[v.index <= d] for k, v in f["signals"].items()}}


def test_smallmid_composite_weights_and_no_lookahead():
    p, f = _synthetic()
    strat = SmallMidComposite(top_n=4, exit_rank=8)
    w = strat.weights(p, f)
    held = (w > 0).sum(axis=1)
    assert held.max() == 4 and w.max().max() <= 0.25 + 1e-12
    assert (w[["S00", "S01"]] == 0).all().all()                  # never outside the universe
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=_clip, n_dates=5)
    me = month_end_sessions(p.index)
    check_no_lookahead(strat, p, dates=[me[20], me[21], p.index[p.index.get_loc(me[25]) + 1]], fundamentals=f,
                       truncate_fundamentals=_clip)


def test_momentum_12_1_uses_past_prices_only():
    idx = pd.bdate_range("2016-01-04", periods=300)
    c = pd.DataFrame({"A": np.linspace(10, 40, 300)}, index=idx)
    m = momentum_12_1(c)
    t = 280
    assert m["A"].iloc[t] == pytest.approx(c["A"].iloc[t - 21] / c["A"].iloc[t - 252] - 1)
    assert m["A"].iloc[:252].isna().all()


# ------------------------------------------------------------------ mutation run 2026-12-29
def _px(n, **closes):
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame({s: pd.Series(c, index=idx, dtype=float) for s, c in closes.items()}, index=idx)


def test_vector_engine_exits_small_positions_keeps_an_earlier_target_and_never_buys_a_dead_name():
    # bugs: a position smaller than the band is held forever; a target decided before the window opens is lost (the
    # window sits in cash); a name with a stray open after its last close is bought
    px = _px(6, A=[10.0] * 6, B=[10.0] * 6)
    w = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    w.iloc[0, 0] = 0.06
    opens = _px(6, A=[10.0, 10.0, 5.0, 5.0, 5.0, 5.0], B=[10.0] * 6)                      # bought at 10, then halved
    closes = _px(6, A=[10.0, 5.0, 5.0, 5.0, 5.0, 5.0], B=[10.0] * 6)
    held = run_vector_backtest(w, opens, closes, band=0.05, slippage_bps=0).weights["A"]
    assert 0 < held.iloc[1] < 0.05 and (held.iloc[2:] == 0).all()

    early = pd.DataFrame({"A": [1.0], "B": [0.0]}, index=px.index[:1])                     # one row, before `start`
    r = run_vector_backtest(early, px, px, start=px.index[3], slippage_bps=0, band=0.0)
    assert r.weights["A"].iloc[-1] == pytest.approx(1.0)

    close = _px(6, A=[10.0, 10.0, 10.0, None, None, None], B=[10.0] * 6)
    both = pd.DataFrame(0.5, index=px.index, columns=px.columns)
    r = run_vector_backtest(both, px, close, slippage_bps=0)
    assert (r.weights["A"].iloc[3:] == 0).all() and r.equity.iloc[-1] == pytest.approx(100_000.0)


def test_range_cost_of_a_fill_never_uses_the_fill_days_own_range():
    # bug: the one-day shift dropped. (test_smallmid's look-ahead test can't see it: with a 3-day median one shocked
    # day doesn't move the estimate; a 1-day window does)
    c = _px(6, A=[100.0] * 6)
    hi, lo = c + 1.0, c - 1.0
    hi.iloc[3, 0] = 120.0
    cost = K.range_cost_bps(hi, lo, c, window=1, min_periods=1)["A"]
    assert cost.iloc[3] == pytest.approx(20.0) and cost.iloc[4] == pytest.approx(210.0)
