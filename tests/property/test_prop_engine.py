"""Property tests for the bar-by-bar reference engine (`backtest/engine.py`) and its equivalence
with the vector engine."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest
from _gen import Market, commissions, cost_floats, fewer, markets, weight_panels
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.vector import run_vector_backtest
from alpha_bot.core.types import Timeframe
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.base import Strategy

EPS = 1e-9
CASH = 100_000.0


class PanelStrategy(Strategy):
    """Replays a precomputed weights panel: at the close of t it returns row t (NaNs included)."""

    name = "_panel_replay"
    timeframe = Timeframe.DAY
    lookback_bars = 5

    def __init__(self, weights: pd.DataFrame) -> None:
        self.w = weights
        self.symbols = list(weights.columns)
        self.seen_max: list[pd.Timestamp] = []

    def target_weights(self, bars, now: datetime):
        self.seen_max.append(max(b.index.max() for b in bars.values() if len(b)))
        row = self.w.loc[pd.Timestamp(now)]
        return {s: float(x) for s, x in row.items()}


def run_ref(m: Market, w: pd.DataFrame, slip=5.0, commission=0.0, cap=1.0, max_gross=1.0, threshold=0.01):
    risk = RiskManager(RiskLimits(max_position_weight=cap, max_gross_exposure=max_gross))
    return run_backtest(PanelStrategy(w), m.bars(), CASH, CostModel(slip, commission), risk=risk,
                        rebalance_threshold=threshold)


def dense_weights(res, symbols, index=None) -> np.ndarray:
    w = res.weights.reindex(columns=symbols)
    if index is not None:          # the engine's clock only has dates on which some symbol has a bar
        w = w.reindex(index)
    return w.fillna(0.0).to_numpy()


common = dict(slip=cost_floats, commission=commissions, cap=st.sampled_from([0.05, 0.1, 0.3, 1.0]),
              max_gross=st.sampled_from([0.5, 1.0]), threshold=st.sampled_from([0.0, 0.002, 0.01, 0.05]))


def _has_bars(m: Market) -> bool:
    return any(len(b) for b in m.bars().values())


@fewer(2)
@given(data=st.data(), m=markets(max_days=25), **common)
def test_core_invariants(data, m, slip, commission, cap, max_gross, threshold):
    """Equity finite and positive, no shorts, gross ≤ 1 (cash ≥ 0), costs ≥ 0, and the strategy never
    sees a bar after its decision time. (The engines are long-only, CLAUDE.md §4; shorts are refused,
    see test_engines_refuse_shorts.)"""
    if not _has_bars(m):
        return
    w = data.draw(weight_panels(m.index, m.symbols))
    strat = PanelStrategy(w)
    risk = RiskManager(RiskLimits(max_position_weight=cap, max_gross_exposure=max_gross))
    res = run_backtest(strat, m.bars(), CASH, CostModel(slip, commission), risk=risk, rebalance_threshold=threshold)
    eq = res.equity.to_numpy()
    assert np.isfinite(eq).all() and (eq > 0).all()
    W = dense_weights(res, m.symbols)
    assert np.isfinite(W).all()
    assert (W >= -EPS).all()
    # Σ ≤ 1 ⇔ cash ≥ 0; only exception: selling a position worth less than its commission
    assert (W.sum(axis=1) <= 1 + EPS + commission * len(m.symbols) / eq).all(), "cash went negative / leverage"
    assert all(t.cost >= 0 and np.isfinite(t.cost) and np.isfinite(t.qty) for t in res.trades)
    assert all(seen <= t for seen, t in zip(strat.seen_max, res.equity.index, strict=False))


@fewer(2)
@given(data=st.data(), m=markets(max_days=25, intraday_drift=False), **common)
def test_caps_hold_right_after_each_rebalance(data, m, slip, commission, cap, max_gross, threshold):
    """open == close, so day-t close weights are the post-fill weights. Every name that traded today
    is ≤ cap + threshold (untraded names sit within the threshold), up to that day's costs.

    Untraded names may also sit up to one commission above the cap: the engine deliberately skips an order worth
    no more than its own commission (backtest/engine.py, "orders worth no more than their own commission"), so a
    capped name that drifts up as other trades' costs shrink equity over several days is left alone until the
    correction is worth more than the fee (Hypothesis case 2026-11-02: cap 0.05, $25 commission, flat prices;
    S1 untouched for 4 days reached 0.050094 > the one-day bound 0.050088)."""
    if not _has_bars(m):
        return
    w = data.draw(weight_panels(m.index, m.symbols))
    res = run_ref(m, w, slip, commission, cap, max_gross, threshold)
    W = dense_weights(res, m.symbols, m.index)
    eff_cap = min(cap, max_gross)
    s = slip / 1e4
    eq = res.equity.reindex(m.index).ffill().fillna(CASH).to_numpy()
    eq_prev = np.r_[CASH, eq[:-1]]
    comm_frac = commission * len(m.symbols) / eq_prev
    skip = commission / eq_prev                 # a sub-commission correction is skipped (see the docstring)
    bound = (eff_cap + threshold + skip) / (1 - 2 * s - comm_frac) + EPS
    tradable = (m.opens.notna() & m.closes.notna()).to_numpy().copy()
    tradable[0] = False                       # nothing fills on the first bar
    # a name filled at today's open with no close today is marked at its last close, so other names'
    # close-time weights aren't post-fill weights that day: skip such days
    clean = ~(m.opens.notna() & m.closes.isna()).to_numpy().any(axis=1)
    assert not (clean[:, None] & tradable & (W > bound[:, None])).any()


@given(m=markets(max_days=25), slip=cost_floats, commission=commissions, how=st.sampled_from(["zero", "nan", "neg"]))
def test_zero_weights_keep_equity_constant(m, slip, commission, how):
    if not _has_bars(m):
        return
    w = pd.DataFrame({"zero": 0.0, "nan": np.nan, "neg": -0.3}[how], index=m.index, columns=m.symbols)
    res = run_ref(m, w, slip, commission)
    assert (res.equity == CASH).all() and not res.trades


@fewer(3)
@given(data=st.data(), m=markets(max_days=25), slip=cost_floats, commission=commissions)
def test_deterministic_bit_identical(data, m, slip, commission):
    if not _has_bars(m):
        return
    w = data.draw(weight_panels(m.index, m.symbols))
    a, b = run_ref(m, w, slip, commission), run_ref(Market(m.opens.copy(), m.closes.copy()), w.copy(), slip, commission)
    assert np.array_equal(a.equity.to_numpy(), b.equity.to_numpy())
    assert a.weights.equals(b.weights)
    assert [(t.time, t.symbol, t.qty, t.price, t.cost) for t in a.trades] == \
           [(t.time, t.symbol, t.qty, t.price, t.cost) for t in b.trades]


@fewer(2)
@given(data=st.data(), m=markets(max_days=25, min_days=4), slip=cost_floats, commission=commissions)
def test_no_lookahead_future_bars_dont_change_the_past(data, m, slip, commission):
    """Any change to bars or targets dated after t leaves equity, weights and trades ≤ t identical."""
    if not _has_bars(m):
        return
    t = data.draw(st.integers(0, len(m.index) - 2))
    w = data.draw(weight_panels(m.index, m.symbols))
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    o2, c2, w2 = m.opens.copy(), m.closes.copy(), w.copy()
    fut = slice(t + 1, None)
    o2.iloc[fut] = rng.uniform(1, 100, o2.iloc[fut].shape)       # incl. filling previously missing bars
    c2.iloc[fut] = rng.uniform(1, 100, c2.iloc[fut].shape)
    w2.iloc[fut] = rng.uniform(0, 1, w2.iloc[fut].shape)
    a, b = run_ref(m, w, slip, commission), run_ref(Market(o2, c2), w2, slip, commission)
    cut = m.index[t]
    assert np.array_equal(a.equity.loc[:cut].to_numpy(), b.equity.loc[:cut].to_numpy())
    wa = a.weights.reindex(columns=m.symbols).fillna(0).loc[:cut]
    wb = b.weights.reindex(columns=m.symbols).fillna(0).loc[:cut]
    assert np.array_equal(wa.to_numpy(), wb.to_numpy())
    ta = [(x.time, x.symbol, x.qty, x.price) for x in a.trades if x.time <= cut]
    tb = [(x.time, x.symbol, x.qty, x.price) for x in b.trades if x.time <= cut]
    assert ta == tb


@fewer(2)
@given(data=st.data(), m=markets(max_days=25, gaps=True, delist=True, early_end=False, splits=True), slip=cost_floats,
       commission=commissions, threshold=st.sampled_from([0.0, 0.002, 0.01]))
def test_vector_engine_matches_reference_engine(data, m, slip, commission, threshold):
    """On the feature overlap (daily rebalancing, long-only targets within caps, gaps, late listings,
    splits; no delistings, which only the vector engine liquidates) both engines agree."""
    assume(not m.closes.iloc[-1].isna().any() and (m.opens.notna() | m.closes.notna()).any(axis=1).all())
    #          a series that never prints again is a delisting to the vector engine, and the reference
        #          engine's clock skips dates on which no symbol has a bar
    w = data.draw(weight_panels(m.index, m.symbols, special=False, valid_only=True))
    ref = run_ref(m, w, slip, commission, cap=1.0, threshold=threshold)
    vec = run_vector_backtest(w, m.opens, m.closes, initial_cash=CASH, slippage_bps=slip,
                              commission_per_order=commission, band=threshold, rebalance="daily")
    assert vec.equity.to_numpy() == pytest.approx(ref.equity.reindex(m.index).to_numpy(), rel=1e-9, abs=1e-6)
    assert vec.weights.to_numpy() == pytest.approx(dense_weights(ref, m.symbols), abs=1e-9)
    assert vec.total_costs == pytest.approx(ref.total_costs, rel=1e-9, abs=1e-6)
    assert int(vec.trades.sum()) == len(ref.trades)


@given(m=markets(max_days=25, max_syms=1, gaps=False, delist=False), slip=cost_floats, commission=commissions)
def test_buy_and_hold_matches_analytical(m, slip, commission):
    s = slip / 1e4
    w = pd.DataFrame(1.0, index=m.index, columns=m.symbols)
    res = run_ref(m, w, slip, commission)
    sym = m.symbols[0]
    expected = (CASH - commission) * m.closes[sym].iloc[-1] / (m.opens[sym].iloc[1] * (1 + s))
    assert res.equity.iloc[-1] == pytest.approx(expected, rel=1e-9)
    assert len(res.trades) == 1
    assert res.total_costs == pytest.approx((CASH - commission) * s / (1 + s) + commission, rel=1e-9)


# --- regression: shorts (thorough-profile counterexample, 2026-11-01) --------------------------------
# A 0.5 short whose price triples lost 1.0 × equity and drove equity negative: the engines have no margin,
# borrow or buy-in model, and the bot is long-only (CLAUDE.md §4), so both engines now refuse shorts.

def _tripling_market() -> Market:
    idx = pd.date_range("2020-01-01", periods=4, freq="B")
    px = pd.DataFrame({"A": [10.0, 10.0, 30.0, 30.0]}, index=idx)
    return Market(px.copy(), px.copy())


class _LeakyGate(RiskManager):
    """A buggy custom gate that emits shorts although its limits say long-only (the vector engine clips
    raw targets at 0 before the gate, so the bug has to be in the gate itself to reach the fill loop)."""

    def apply(self, targets):
        return {s: -abs(float(w)) for s, w in targets.items()}


def test_engines_refuse_shorts():
    m = _tripling_market()
    w = pd.DataFrame({"A": -0.5}, index=m.index)
    short_ok = RiskManager(RiskLimits(max_position_weight=1.0, allow_short=True))
    with pytest.raises(ValueError, match="long-only"):
        run_backtest(PanelStrategy(w), m.bars(), CASH, risk=short_ok)
    with pytest.raises(ValueError, match="long-only"):
        run_vector_backtest(w, m.opens, m.closes, risk=short_ok)
    with pytest.raises(ValueError, match="long-only"):
        run_vector_backtest(w, m.opens, m.closes, long_only=False)
    leaky = _LeakyGate(RiskLimits(max_position_weight=1.0))
    with pytest.raises(ValueError, match="short targets"):
        run_backtest(PanelStrategy(w), m.bars(), CASH, risk=leaky)
    with pytest.raises(ValueError, match="short targets"):
        run_vector_backtest(w.abs(), m.opens, m.closes, risk=leaky)


def test_negative_targets_are_flat_not_short_in_both_engines():
    """With the default long-only gate a -0.5 target is clipped to 0: no trade, equity stays positive."""
    m = _tripling_market()
    w = pd.DataFrame({"A": -0.5}, index=m.index)
    ref = run_ref(m, w)
    vec = run_vector_backtest(w, m.opens, m.closes, initial_cash=CASH)
    assert (ref.equity == CASH).all() and not ref.trades
    assert (vec.equity == CASH).all() and int(vec.trades.sum()) == 0
