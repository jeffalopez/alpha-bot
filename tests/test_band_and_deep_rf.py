"""Fixes logged 2026-11-02 (ISSUES.md → Known Bugs, now fixed):

1. Whole-universe EW comparators: the harness's 0.002 rebalance band ≈ 1/500, so 1/N entries and re-balances just
   under it were skipped (`ew_universe_v2` on the top 500 read CAGR 8.3% instead of ~10.4%). `resolve_band` caps the
   band at a quarter of the smallest held weight for strategies that opt in (`band_scales_with_weight`).
2. DEEPHIST excess Sharpe: the T-bill series was DTB3 only (from 1954-02); `deephist.tbill_monthly` splices French RF
   before it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import research as R
from alpha_bot.backtest.vector import FIELDS, Panels, backtest_panels
from alpha_bot.data import deephist as dh
from alpha_bot.strategies.explore_geo import EqualWeightUniverse, GeoLeadLag


def _flat_panels(n_first: int = 500, n_second: int = 515) -> Panels:
    """Constant prices (no drift): names 0..499 in Jan 2016; from February 15 leave (their exits free the cash) and
    names 500..514 join, so 500 members again: a joiner's 1/500 entry is exactly the old 0.002 band and fails
    `diff >= band` by float rounding, as on the real top 500."""
    idx = pd.bdate_range("2016-01-04", "2016-04-29")
    cols = [f"S{i:03d}" for i in range(n_second)] + ["SPY"]
    px = pd.DataFrame(100.0, index=idx, columns=cols)
    uni = pd.DataFrame(False, index=idx, columns=cols)
    uni.iloc[:, :n_first] = True
    feb = idx >= pd.Timestamp("2016-02-01")
    uni.loc[feb, cols[15:n_second]] = True
    uni.loc[feb, cols[:15]] = False
    fields = {f: (px if f != "volume" else px * 0 + 1e6) for f in FIELDS}
    bench = pd.DataFrame({f: px["SPY"] for f in FIELDS})
    return Panels(**fields, universe=uni, benchmark=bench, meta={"calendar": idx})


def test_resolve_band_rules():
    w = pd.DataFrame([[1 / 500] * 500 + [0.0]])
    assert R.resolve_band(GeoLeadLag(), w) == R.DEFAULT_BAND == 0.002           # not opted in: unchanged
    assert R.resolve_band(EqualWeightUniverse(), w) == pytest.approx(0.25 / 500)  # 0.0005 on the top 500
    assert R.resolve_band(EqualWeightUniverse(), w, 0.002) == 0.002              # an explicit band always wins
    assert R.resolve_band(EqualWeightUniverse(), pd.DataFrame([[0.0, 0.0]])) == R.DEFAULT_BAND
    few = pd.DataFrame([[0.1] * 10])                                              # 10 names: band stays 0.002
    assert R.resolve_band(EqualWeightUniverse(), few) == R.DEFAULT_BAND


def test_ew_universe_enters_new_members_at_one_over_n():
    p = _flat_panels()
    s = EqualWeightUniverse()
    w = s.weights(p)
    new = [f"S{i:03d}" for i in range(500, 515)]
    np.testing.assert_allclose(w.loc["2016-03-01", new], 1 / 500)
    old = backtest_panels(w, p, slippage_bps=5.0, rebalance="monthly", band=0.002)
    assert (old.weights.loc["2016-03-31", new] == 0).all()        # the bug: never bought
    res = backtest_panels(w, p, slippage_bps=5.0, rebalance="monthly", band=R.resolve_band(s, w))
    np.testing.assert_allclose(res.weights.loc["2016-03-31", new], 1 / 500, rtol=0.02)
    dev = R.run_dev(s, p, slippage_bps=5.0, log=False, rf=None, benchmark_total_return=False)
    np.testing.assert_allclose(dev.result.weights.loc["2016-03-31", new], 1 / 500, rtol=0.02)


def test_runner_evaluate_window_uses_resolved_band():
    from alpha_bot.research.runner import evaluate_window

    p = _flat_panels()
    _, res, _ = evaluate_window(EqualWeightUniverse(), p, pd.Timestamp("2016-01-04"), pd.Timestamp("2016-04-29"), 5.0)
    assert (res.weights.loc["2016-03-31", [f"S{i:03d}" for i in range(500, 515)]] > 0.0015).all()


def test_tbill_monthly_splices_french_rf_before_dtb3():
    months = pd.date_range("1950-01-31", "1956-12-31", freq="ME")
    rf = pd.Series(0.001, index=months)
    cash = pd.Series(np.nan, index=months)
    cash[months >= pd.Timestamp("1954-02-28")] = 0.002
    out = dh.tbill_monthly(cash, rf)
    assert out.notna().all() and len(out) == len(months)
    assert (out[out.index < "1954-02-01"] == 0.001).all()           # French RF before the splice
    assert (out[out.index >= "1954-02-01"] == 0.002).all()          # DTB3 from its first monthly return
    pd.testing.assert_series_equal(dh.tbill_monthly(cash, None), cash)


def test_deep_excess_sharpe_now_covers_pre_1954():
    """The runner's `_excess_sharpe` on a 1928+ window used ~83 of 396 months before the fix."""
    from alpha_bot.research.runner import _excess_sharpe

    months = pd.date_range("1928-01-31", "1960-12-31", freq="ME")
    r = pd.Series(np.random.default_rng(0).normal(0.008, 0.05, len(months)), index=months)
    cash = pd.Series(np.nan, index=months)
    cash[months >= pd.Timestamp("1954-02-28")] = 0.002
    rf = pd.Series(0.001, index=months)
    x_old = (r - cash).dropna()
    assert len(x_old) == 83
    full = _excess_sharpe(r, dh.tbill_monthly(cash, rf), 12)
    rc = dh.tbill_monthly(cash, rf).reindex(r.index)
    x = r - rc
    assert x.notna().all()
    assert full == pytest.approx(x.mean() / x.std() * np.sqrt(12))
