"""Offline tests for backtest/leverage.py (round-5 exploration: levered core portfolio)."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.leverage import (
    gap_to_call,
    margin_weights,
    simulate_margin,
    sso_weights,
    synthetic_2x,
    vol_match_leverage,
)
from alpha_bot.backtest.vector import run_vector_backtest


def _runner():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "round5_core_levered.py"
    spec = importlib.util.spec_from_file_location("round5_core_levered", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_round5_runner_smoke_on_synthetic_panels():
    """The runner's build/run/summary path on synthetic data (no real data, nothing logged)."""
    from test_round3 import panels

    mod = _runner()
    p = panels(n=1400, seed=3)
    b = mod.build(p, p.index[-1])
    assert (b["wa"].sum(axis=1) <= 2.0 + 1e-9).all() and "CASH" not in b["wa"].columns
    np.testing.assert_allclose(b["wb"].drop(columns="SSO").sum(axis=1) + b["wb"]["SSO"], b["w"].sum(axis=1))
    assert b["L"].between(0, 2.0).all() and set(b["L_changes"]) <= set(b["reb_all"])
    o = mod.run_window(b, p.index[700], 5.0)
    rows = mod.summarize(o)
    assert set(rows) == {"margin", "sso", "core", "spy"}
    assert rows["margin"]["max_gross"] <= 2.0 + 0.2           # cap at trades; drift between trades only
    eq = pd.Series([100.0, 90, 80, 95, 99], index=_idx(5))
    st = mod.episode_stats(eq, str(_idx(5)[1].date()), str(_idx(5)[4].date()))
    assert st["ret"] == pytest.approx(-0.01) and st["max_dd"] == pytest.approx(-0.2)


def _idx(n=10):
    return pd.bdate_range("2020-01-06", periods=n)


def test_vol_match_leverage_ratio_cap_band_and_decisions_only():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2000-01-03", periods=600)
    rb = pd.Series(rng.normal(0, 0.01, 600), index=idx)
    rp = rb * 0.5                                   # exactly half the benchmark's vol → raw L = 2
    me = pd.DatetimeIndex([idx[300], idx[400]])
    L, ch = vol_match_leverage(rp, rb, me, window=252, min_obs=126, band=0.10, cap=2.0)
    assert (L.iloc[:300] == 1.0).all()              # held at 1 until the first decision
    assert L.loc[idx[300]] == pytest.approx(2.0) and list(ch) == [idx[300]]   # 2nd decision inside the band
    L3, _ = vol_match_leverage(rb * 0.25, rb, me, cap=2.0)
    assert L3.max() == pytest.approx(2.0)           # raw 4 capped at 2
    Lb, chb = vol_match_leverage(rb * (1 / 1.05), rb, me, band=0.10)
    assert (Lb == 1.0).all() and len(chb) == 0      # raw 1.05 is within the band of 1


def test_vol_match_leverage_is_causal():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2000-01-03", periods=500)
    rb = pd.Series(rng.normal(0, 0.01, 500), index=idx)
    rp = pd.Series(rng.normal(0, 0.004, 500), index=idx)
    me = pd.DatetimeIndex(idx[200::21])
    full, _ = vol_match_leverage(rp, rb, me)
    cut, _ = vol_match_leverage(rp.iloc[:350], rb.iloc[:350], me[me <= idx[349]])
    pd.testing.assert_series_equal(full.iloc[:350], cut)


def test_margin_weights_drop_cash_scale_and_cap():
    idx = _idx(2)
    w = pd.DataFrame({"SPY": [0.5, 0.9], "IEF": [0.2, 0.1], "CASH": [0.3, 0.0]}, index=idx)
    x = margin_weights(w, pd.Series([2.0, 2.0], index=idx), "CASH", gross_cap=2.0)
    assert list(x.columns) == ["SPY", "IEF"]
    np.testing.assert_allclose(x.iloc[0], [1.0, 0.4])                 # 0.7 × 2 = 1.4 ≤ 2
    np.testing.assert_allclose(x.iloc[1].sum(), 2.0)                  # 1.0 × 2 = 2 (at the cap)
    x2 = margin_weights(w, pd.Series([3.0, 3.0], index=idx), "CASH", gross_cap=2.0)
    np.testing.assert_allclose(x2.sum(axis=1), [2.0, 2.0])
    np.testing.assert_allclose(x2.iloc[0, 0] / x2.iloc[0, 1], 2.5)    # proportions kept


def test_sso_weights_same_capital_levered_equity_leg_only():
    idx = _idx(3)
    w = pd.DataFrame({"SPY": [0.6, 0.6, 0.6], "GLD": [0.1] * 3, "CASH": [0.3] * 3}, index=idx)
    out = sso_weights(w.assign(SSO=0.0), pd.Series([1.0, 1.5, 0.5], index=idx), "SPY", "SSO", "CASH")
    np.testing.assert_allclose(out.sum(axis=1), w.sum(axis=1))         # no borrowing
    exposure = out["SPY"] + 2 * out["SSO"]
    np.testing.assert_allclose(exposure, [0.6, 0.9, 0.3])              # L × w_SPY
    np.testing.assert_allclose(out["GLD"], 0.1)                        # other legs untouched
    np.testing.assert_allclose(out["CASH"], [0.3, 0.3, 0.6])


def test_synthetic_2x_daily_formula():
    idx = pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-06"])
    c = pd.Series([100.0, 110.0, 99.0], index=idx)
    o = pd.Series([100.0, 105.0, 100.0], index=idx)
    cash = pd.Series([100.0, 100.01, 100.04], index=idx)
    x = synthetic_2x(o, c, cash, fee=0.0089)
    r = x["close"].pct_change()
    assert r.iloc[1] == pytest.approx(2 * 0.10 - 0.0001 - 0.0089 * 1 / 365)
    rc2 = 100.04 / 100.01 - 1
    assert r.iloc[2] == pytest.approx(2 * (99 / 110 - 1) - rc2 - 0.0089 * 3 / 365)
    assert x["open"].iloc[1] == pytest.approx(100 * (1 + 2 * 0.05))


def _flat(n, price=100.0, sym="A"):
    idx = _idx(n)
    p = pd.DataFrame({sym: price}, index=idx)
    return idx, p


def test_margin_financing_accrues_tbill_plus_spread_act360():
    idx, p = _flat(6)
    rc = pd.Series(0.0001, index=idx)
    w = pd.DataFrame({"A": 2.0}, index=idx)
    res = simulate_margin(w, p, p, rc, rebalance=pd.DatetimeIndex([idx[0]]), slippage_bps=0.0, spread=0.026)
    # day 1: the overnight credit (100k × 1bp) accrues, then 2× is bought at the open: loan = equity = 100,010;
    # each later day the loan grows by (r_cash + 2.6%·days/360)
    assert res.cash.iloc[1] == pytest.approx(-100_010.0)
    d = idx.to_series().diff().dt.days.to_numpy()
    loan = 100_010.0
    for i in range(2, 6):
        loan *= 1 + 0.0001 + 0.026 * d[i] / 360
        assert -res.cash.iloc[i] == pytest.approx(loan)
    assert res.interest.iloc[2:].lt(0).all() and res.financing_drag() > 0
    assert res.gross.iloc[1] == pytest.approx(2.0)


def test_margin_credit_balance_earns_tbill():
    idx, p = _flat(4)
    rc = pd.Series(0.001, index=idx)
    w = pd.DataFrame({"A": 0.5}, index=idx)
    res = simulate_margin(w, p, p, rc, rebalance=pd.DatetimeIndex([idx[0]]), slippage_bps=0.0)
    assert res.cash.iloc[1] == pytest.approx(50_000 * 1.001)
    assert res.cash.iloc[3] == pytest.approx(50_000 * 1.001 ** 3)


def test_margin_call_on_gap_forces_deleveraging():
    idx = _idx(6)
    px = pd.DataFrame({"A": [100, 100, 100, 60, 60, 60.0]}, index=idx)
    op = pd.DataFrame({"A": [100, 100, 100, 100, 60, 60.0]}, index=idx)   # falls intraday on day 3
    w = pd.DataFrame({"A": 2.0}, index=idx)
    res = simulate_margin(w, op, px, pd.Series(0.0, index=idx), rebalance=pd.DatetimeIndex([idx[0]]),
                          slippage_bps=0.0, spread=0.0, maintenance=0.30, reset_ratio=0.5)
    # gross 2 then a −40% close: equity = 120k − 100k = 20k, LMV 120k → ratio 0.167 < 0.30
    assert res.ratio.iloc[3] == pytest.approx(20 / 120)
    assert not res.calls.empty and res.calls.iloc[0]["when"] == "close" and res.calls.iloc[0]["date"] == idx[3]
    assert res.gross.iloc[4] == pytest.approx(2.0)                     # sold back to 50% equity next open
    assert res.wiped_out is None
    # a gap at the open is handled at that open: liquidated before the close
    res2 = simulate_margin(w, px, px, pd.Series(0.0, index=idx), rebalance=pd.DatetimeIndex([idx[0]]),
                           slippage_bps=0.0)
    assert res2.calls.iloc[0]["when"] == "open" and res2.gross.iloc[3] == pytest.approx(2.0)


def test_margin_wipeout_stops_the_account():
    idx = _idx(5)
    px = pd.DataFrame({"A": [100, 100, 100, 40, 80.0]}, index=idx)
    w = pd.DataFrame({"A": 2.0}, index=idx)
    res = simulate_margin(w, px, px, pd.Series(0.0, index=idx), rebalance=pd.DatetimeIndex([idx[0]]),
                          slippage_bps=0.0)
    assert res.wiped_out == idx[3] and (res.equity.iloc[3:] == 0).all()


def test_gap_to_call_formula():
    idx = _idx(2)
    x = gap_to_call(pd.Series([-100.0, 50.0], index=idx), pd.Series([200.0, 50.0], index=idx), 0.30)
    assert x.iloc[0] == pytest.approx(1 - 100 / (0.7 * 200))           # 2× gross: a −28.6% day triggers
    assert x.iloc[1] == 1.0                                              # no loan → no call possible


def test_margin_at_unit_leverage_matches_vector_engine():
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2010-01-04", periods=300)
    c = pd.DataFrame({s: 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 300))) for s in "AB"}, index=idx)
    o = c.shift(1).fillna(c) * (1 + rng.normal(0, 0.002, c.shape))
    w = pd.DataFrame({"A": 0.6, "B": 0.4}, index=idx)
    reb = idx[::21]
    v = run_vector_backtest(w, o, c, rebalance=reb, band=0.002, slippage_bps=5.0)
    m = simulate_margin(w, o, c, pd.Series(0.0, index=idx), rebalance=reb, band=0.002, slippage_bps=5.0)
    np.testing.assert_allclose(m.equity.to_numpy(), v.equity.to_numpy(), rtol=1e-3)
    assert m.calls.empty
