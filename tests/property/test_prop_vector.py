"""Property tests for the vector engine (`backtest/vector.py`)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from _gen import commissions, cost_floats, markets, rebalance_specs, resolve_rebalance, weight_panels
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.backtest.vector import rebalance_dates, run_vector_backtest

GROSS_TOL = 1e-6
EPS = 1e-9
CASH = 100_000.0


def run(m, w, **kw):
    return run_vector_backtest(w, m.opens, m.closes, initial_cash=CASH, **kw)


def fill_days(index: pd.DatetimeIndex, rebalance) -> np.ndarray:
    """Positions i whose open executes a rebalance decided at the close of i − 1."""
    is_rebal = np.zeros(len(index), dtype=bool)
    is_rebal[index.get_indexer(rebalance_dates(index, rebalance))] = True
    out = np.zeros(len(index), dtype=bool)
    out[1:] = is_rebal[:-1]
    return out


common = dict(
    slip=cost_floats, commission=commissions, band=st.sampled_from([0.0, 0.002, 0.01, 0.05]),
    max_weight=st.sampled_from([None, 0.05, 0.1, 0.25, 1.0]), max_gross=st.sampled_from([0.5, 1.0]),
    reb=rebalance_specs,
)


@given(data=st.data(), m=markets(), **common)
def test_core_invariants(data, m, slip, commission, band, max_weight, max_gross, reb):
    """Equity finite and positive, never short, cash never negative (Σ weights ≤ 1), costs ≥ 0."""
    w = data.draw(weight_panels(m.index, m.symbols))
    res = run(m, w, slippage_bps=slip, commission_per_order=commission, band=band, max_weight=max_weight,
              max_gross=max_gross, rebalance=resolve_rebalance(reb, m.index))
    eq = res.equity.to_numpy()
    assert np.isfinite(eq).all() and (eq > 0).all()
    W = res.weights.to_numpy()
    assert np.isfinite(W).all()
    assert (W >= -EPS).all(), "short position in a long-only backtest"
    # long-only: Σ weights = 1 − cash/equity, so Σ ≤ 1 ⇔ cash ≥ 0 (no leverage, no borrowing). The only
    # allowed exception: selling a position worth less than its commission (the fee is still owed).
    assert (W.sum(axis=1) <= 1 + EPS + commission * len(m.symbols) / eq).all(), "cash went negative / leverage"
    assert (res.costs.to_numpy() >= 0).all() and np.isfinite(res.costs.to_numpy()).all()
    assert (res.turnover.to_numpy() >= 0).all() and (res.trades.to_numpy() >= 0).all()


@given(data=st.data(), m=markets(intraday_drift=False, gaps=True, delist=True), **common)
def test_caps_hold_right_after_each_rebalance(data, m, slip, commission, band, max_weight, max_gross, reb):
    """With open == close (so the fill-day close shows post-trade weights), every tradable name is
    within its cap after a rebalance: ≤ cap + band (an untraded name sits within the band), inflated
    only by that day's costs shrinking equity.

    A name may also sit up to one commission above the cap: the engine deliberately skips an order worth no
    more than its own commission (vector.py, "An order worth no more than its commission is not placed"), so a
    capped name that drifted up OVERNIGHT (prices move between yesterday's close and today's open even with
    open == close each day) by less than the fee is not trimmed. Same allowance as the reference engine's
    property (test_prop_engine.py). Thorough-profile case 2026-11-03: cap 0.05, $25 commission, band 0; S1 rose
    0.46% overnight, the $21 trim was skipped, close weight 0.050210 (see the deterministic regression test
    below). The bound was wrong, not the engine: paying $25 to trim $21 of overweight is the worse trade."""
    w = data.draw(weight_panels(m.index, m.symbols))
    rb = resolve_rebalance(reb, m.index)
    res = run(m, w, slippage_bps=slip, commission_per_order=commission, band=band, max_weight=max_weight,
              max_gross=max_gross, rebalance=rb)
    cap = max_gross if max_weight is None else min(max_weight, max_gross)
    s = slip / 1e4
    fd = fill_days(m.index, rb)
    tradable = m.opens.notna().to_numpy() & m.closes.notna().to_numpy()
    W = res.weights.to_numpy()
    eq_prev = np.r_[CASH, res.equity.to_numpy()[:-1]]
    comm_frac = commission * len(m.symbols) / eq_prev
    skip = commission / eq_prev                 # a sub-commission correction is skipped (see the docstring)
    bound = (cap + band + skip[:, None]) / (1 - 2 * s - comm_frac[:, None]) + EPS
    # a name that fills at today's open but has no close today is marked at its last close, so the
    # close-time weights of the *other* names aren't the post-fill weights that day: skip such days
    clean = ~(m.opens.notna() & m.closes.isna()).to_numpy().any(axis=1)
    viol = (fd & clean)[:, None] & tradable & (W > bound)
    assert not viol.any(), f"cap broken after rebalance: {W[viol]} > {bound[np.where(viol)[0]]}"
    if band == 0:
        gross_bound = (max_gross + comm_frac) / (1 - 2 * s - comm_frac) + EPS   # ≤ one skipped trim per name
        full = fd & clean & tradable.all(axis=1)
        assert (W.sum(axis=1)[full] <= gross_bound[full]).all()


@given(m=markets(), slip=cost_floats, commission=commissions, reb=rebalance_specs,
       zeros=st.sampled_from(["zero", "nan", "empty"]))
def test_zero_weights_keep_equity_constant(m, slip, commission, reb, zeros):
    if zeros == "empty":
        w = pd.DataFrame(index=m.index[:0], columns=m.symbols, dtype=float)
    else:
        w = pd.DataFrame(0.0 if zeros == "zero" else np.nan, index=m.index, columns=m.symbols)
    res = run(m, w, slippage_bps=slip, commission_per_order=commission, rebalance=resolve_rebalance(reb, m.index))
    assert (res.equity == CASH).all()
    assert res.total_costs == 0 and res.trades.sum() == 0 and (res.weights == 0).all().all()


@given(m=markets(max_syms=1, gaps=False, delist=False, splits=True), slip=cost_floats, commission=commissions,
       band=st.sampled_from([0.002, 0.01]))
def test_buy_and_hold_matches_analytical(m, slip, commission, band):
    """Weight 1.0 in one symbol: buy at the first fill (open of day 1) with slippage and one
    commission, then hold. Final equity = (cash − commission) × P_last / (open₁ × (1 + s))."""
    s = slip / 1e4
    w = pd.DataFrame(1.0, index=m.index, columns=m.symbols)
    res = run(m, w, slippage_bps=slip, commission_per_order=commission, band=band)
    sym = m.symbols[0]
    o1, c_last = m.opens[sym].iloc[1], m.closes[sym].iloc[-1]
    expected = (CASH - commission) * c_last / (o1 * (1 + s))
    assert res.equity.iloc[-1] == pytest.approx(expected, rel=1e-9)
    assert res.equity.iloc[0] == CASH
    assert res.trades.sum() == 1


@given(m=markets(max_syms=1, gaps=False, delist=False, min_days=4), slip=cost_floats, commission=commissions,
       data=st.data())
def test_buy_and_hold_then_delisting_pays_exit_cost(m, slip, commission, data):
    """Delisted mid-series: the position is sold at its last close with slippage + commission."""
    s = slip / 1e4
    sym = m.symbols[0]
    last = data.draw(st.integers(1, len(m.index) - 2))
    opens, closes = m.opens.copy(), m.closes.copy()
    opens.iloc[last + 1:] = np.nan
    closes.iloc[last + 1:] = np.nan
    w = pd.DataFrame(1.0, index=m.index, columns=m.symbols)
    res = run_vector_backtest(w, opens, closes, initial_cash=CASH, slippage_bps=slip, commission_per_order=commission)
    shares = (CASH - commission) / (opens[sym].iloc[1] * (1 + s))
    expected = shares * closes[sym].iloc[last] * (1 - s) - commission
    assert res.equity.iloc[-1] == pytest.approx(expected, rel=1e-9)
    assert res.weights[sym].iloc[last + 1:].eq(0).all()


@given(data=st.data(), m=markets(), slip=cost_floats, commission=commissions, reb=rebalance_specs,
       max_weight=st.sampled_from([None, 0.2]))
def test_deterministic_bit_identical(data, m, slip, commission, reb, max_weight):
    w = data.draw(weight_panels(m.index, m.symbols))
    kw = dict(slippage_bps=slip, commission_per_order=commission, rebalance=resolve_rebalance(reb, m.index),
              max_weight=max_weight)
    a, b = run(m, w, **kw), run(m.__class__(m.opens.copy(), m.closes.copy()), w.copy(), **kw)
    for x, y in [(a.equity, b.equity), (a.weights, b.weights), (a.costs, b.costs), (a.turnover, b.turnover),
                 (a.trades, b.trades)]:
        assert np.array_equal(x.to_numpy(), y.to_numpy(), equal_nan=True)


@given(data=st.data(), m=markets(min_days=4), slip=cost_floats, commission=commissions, reb=rebalance_specs)
def test_no_lookahead_future_values_dont_change_the_past(data, m, slip, commission, reb):
    """Changing any price or weight dated after t (keeping which cells are missing, see note) leaves
    every output at or before t bit-identical.

    Note: the delisting rule (`liquidate_delisted`) knows on day t+1 whether a name *ever* trades
    again, which is information from the future by design (a delisting is announced in advance, and
    the position is cashed out at the last close). So this property perturbs values, not the
    missing-data pattern."""
    t = data.draw(st.integers(0, len(m.index) - 2))
    w = data.draw(weight_panels(m.index, m.symbols))
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    o2, c2, w2 = m.opens.copy(), m.closes.copy(), w.copy()
    fut = slice(t + 1, None)
    o2.iloc[fut] = o2.iloc[fut] * rng.uniform(0.2, 5, o2.iloc[fut].shape)
    c2.iloc[fut] = c2.iloc[fut] * rng.uniform(0.2, 5, c2.iloc[fut].shape)
    w2.iloc[fut] = rng.uniform(0, 1, w2.iloc[fut].shape)
    rb = resolve_rebalance(reb, m.index)
    kw = dict(initial_cash=CASH, slippage_bps=slip, commission_per_order=commission, rebalance=rb)
    a = run_vector_backtest(w, m.opens, m.closes, **kw)
    b = run_vector_backtest(w2, o2, c2, **kw)
    sl = slice(0, t + 1)
    for x, y in [(a.equity, b.equity), (a.weights, b.weights), (a.costs, b.costs), (a.trades, b.trades)]:
        assert np.array_equal(x.iloc[sl].to_numpy(), y.iloc[sl].to_numpy(), equal_nan=True)


@given(data=st.data(), m=markets(bad_prices=True), slip=cost_floats, commission=commissions, reb=rebalance_specs)
def test_bad_prices_never_corrupt_equity(data, m, slip, commission, reb):
    """Zero, negative and infinite price prints are treated as missing data: equity stays finite,
    positive, unlevered."""
    w = data.draw(weight_panels(m.index, m.symbols))
    res = run(m, w, slippage_bps=slip, commission_per_order=commission, rebalance=resolve_rebalance(reb, m.index))
    eq = res.equity.to_numpy()
    assert np.isfinite(eq).all() and (eq > 0).all()
    W = res.weights.to_numpy()
    # gross ≤ 1 up to float rounding: with zero / tiny / infinite price prints the held weights are ratios of
    # nearly-equal large numbers; the thorough profile found 1.0000001 (2026-12-28), i.e. a 1e-7 rounding residue,
    # not leverage. The live engine's own no-borrow checks are separate and exact (execution/safeguards.py).
    assert np.isfinite(W).all() and (W >= -EPS).all() and (W.sum(axis=1) <= 1 + GROSS_TOL).all()
    assert np.isfinite(res.costs.to_numpy()).all() and (res.costs.to_numpy() >= 0).all()


@given(data=st.data(), m=markets(gaps=False, delist=False), commission=st.just(0.0),
       s1=cost_floats, ds=st.floats(0.0, 50.0), band=st.sampled_from([0.0, 0.01]))
def test_more_slippage_never_helps_with_fixed_decisions(data, m, commission, s1, ds, band):
    """Single rebalance then hold (weights decided once): more slippage ⇒ lower final equity and
    ≥ the costs. (With repeated rebalancing, total $ costs aren't monotone in general: higher costs
    shrink equity and so later trade sizes. Final equity is what matters and is checked here.)"""
    w0 = data.draw(weight_panels(m.index[:1], m.symbols, special=False, valid_only=True))
    w = pd.DataFrame(np.repeat(w0.to_numpy(), len(m.index), axis=0), index=m.index, columns=m.symbols)
    rb = pd.DatetimeIndex([m.index[0]])
    a = run(m, w, slippage_bps=s1, commission_per_order=commission, rebalance=rb, band=band)
    b = run(m, w, slippage_bps=s1 + ds, commission_per_order=commission, rebalance=rb, band=band)
    assert b.equity.iloc[-1] <= a.equity.iloc[-1] * (1 + 1e-12)
    assert b.total_costs >= a.total_costs * (1 - 1e-12)


@given(data=st.data(), m=markets(), slip=cost_floats, reb=rebalance_specs,
       bad=st.sampled_from([np.nan, np.inf, -np.inf]))
def test_invalid_weight_only_affects_its_own_symbol(data, m, slip, reb, bad):
    """A NaN/±inf target is treated as 0 for that symbol; the rest of the row is untouched."""
    w = data.draw(weight_panels(m.index, m.symbols, special=False))
    i = data.draw(st.integers(0, len(m.index) - 1))
    j = data.draw(st.integers(0, len(m.symbols) - 1))
    w_bad, w_zero = w.copy(), w.copy()
    w_bad.iloc[i, j], w_zero.iloc[i, j] = bad, 0.0
    kw = dict(slippage_bps=slip, rebalance=resolve_rebalance(reb, m.index))
    a, b = run(m, w_bad, **kw), run(m, w_zero, **kw)
    assert np.array_equal(a.equity.to_numpy(), b.equity.to_numpy())
    assert np.array_equal(a.weights.to_numpy(), b.weights.to_numpy())


def test_no_fee_bleed_orders_worth_less_than_their_commission():
    """Thorough-profile counterexample (2026-11-01): fully invested, band 0, $1 commission. Each day the fees
    shrank equity, so both names were trimmed by ~$0.50 for $1 each and cash drifted below −$2. Orders worth no
    more than their commission are now skipped (both engines), so cash stays ≥ 0."""
    idx = pd.bdate_range("2019-01-01", periods=9)
    px = pd.DataFrame(1.0, index=idx, columns=["S0", "S1"])
    w = pd.DataFrame([[0.636962, 0.269787], [0.040974, 0.016528]] + [[0.813270, 0.912756]] * 7, index=idx,
                     columns=["S0", "S1"])
    res = run_vector_backtest(w, px, px, initial_cash=CASH, slippage_bps=5.0, commission_per_order=1.0, band=0.0)
    cash = res.equity.to_numpy() * (1 - res.weights.sum(axis=1).to_numpy())
    assert (cash >= -EPS).all()
    assert int(res.trades.iloc[-3:].sum()) == 0          # no daily fee-bleeding trims once fully invested


def test_sub_commission_trim_after_overnight_drift_is_skipped_within_one_commission():
    """Thorough-profile counterexample (2026-11-03) of test_caps_hold_right_after_each_rebalance: cap 0.05,
    band 0, $25 commission, open == close. S1 sat at the cap, rose 0.46% overnight into 2019-01-07; the ~$21
    trim is worth less than its $25 commission, so it is skipped by design and S1 closes at 0.050210 (> the old
    bound 0.050075). The overage is bounded by one commission over equity."""
    idx = pd.bdate_range("2019-01-01", periods=5)
    px = pd.DataFrame({"S0": [1.001892, 0.996669, 0.992560, 0.968621, 0.986211],
                       "S1": [1.009824, 1.006692, 1.003388, 0.995471, 1.000010]}, index=idx)
    w = pd.DataFrame({"S0": [0.636962, 0.040974, 0.813270, 0.606636, 0.543625],
                      "S1": [0.269787, 0.016528, 0.912756, 0.729497, 0.935072]}, index=idx)
    res = run_vector_backtest(w, px, px, initial_cash=CASH, slippage_bps=5.0, commission_per_order=25.0, band=0.0,
                              max_weight=0.05, max_gross=0.5)
    last = res.weights.iloc[-1]
    assert int(res.trades.iloc[-1]) == 1                  # S0 trimmed (worth > $25), S1 skipped (worth < $25)
    assert last["S1"] > 0.0502                            # above the cap ...
    eq_prev = res.equity.iloc[-2]
    assert last["S1"] <= (0.05 + 25.0 / eq_prev) / (1 - 2 * 5e-4 - 2 * 25.0 / eq_prev)   # ... by ≤ one commission
