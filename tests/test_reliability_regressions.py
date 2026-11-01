"""Regression tests for the bugs the property suite (tests/property/) found. One test per bug."""
from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.research import DEV, _clip_obj
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.data import edgar
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.builtin import BuyAndHold
from alpha_bot.strategies.signal import scores_to_weights

IDX = pd.bdate_range("2019-01-01", periods=4)


def frame(vals, cols=("A",)):
    return pd.DataFrame(np.asarray(vals, dtype=float).reshape(len(IDX), len(cols)), index=IDX, columns=list(cols))


def bars(opens, closes):
    return {"A": pd.DataFrame({"open": opens, "high": closes, "low": closes, "close": closes, "volume": 1e6},
                              index=IDX)}


# 1. engine + vector: commissions were left out of the cash-scaling of buys → cash < 0 (leverage)
def test_buys_scaled_for_commission_never_borrow():
    px = frame([100.0] * 4)
    w = frame([1.0] * 4)
    v = run_vector_backtest(w, px, px, slippage_bps=19, commission_per_order=25)
    assert v.weights.sum(axis=1).max() <= 1.0 + 1e-12
    assert v.equity.iloc[-1] == pytest.approx((100_000 - 25) / (1 + 19e-4), rel=1e-12)
    e = run_backtest(BuyAndHold(["A"]), bars([100.0] * 4, [100.0] * 4), 100_000, CostModel(19, 25))
    assert e.weights["A"].max() <= 1.0 + 1e-12
    assert e.equity.iloc[-1] == pytest.approx((100_000 - 25) / (1 + 19e-4), rel=1e-12)


# 2. engine: cash short of the commissions gave a negative scale, i.e. "buys" that sold, and
#    zero-quantity buys were recorded (and would have been charged a commission)
def test_no_buys_when_cash_cannot_cover_fees():
    px = [100.0] * 4
    e = run_backtest(BuyAndHold(["A"]), bars(px, px), 10.0, CostModel(5, 25))      # $10 cash, $25 fee
    assert not e.trades and (e.equity == 10.0).all()
    v = run_vector_backtest(frame([1.0] * 4), frame(px), frame(px), initial_cash=10.0, commission_per_order=25)
    assert v.trades.sum() == 0 and (v.equity == 10.0).all()


# 3. engine: a symbol with no bar on the fill day was traded at its stale last close
def test_engine_does_not_trade_on_days_without_a_bar():
    o = [10.0, np.nan, 10.0, 10.0]
    c = [10.0, np.nan, 10.0, 10.0]
    b = bars(o, c)
    b["A"] = b["A"].dropna()                         # no bar at all on day 1 (halt / feed gap)
    b["B"] = pd.DataFrame({"open": 5.0, "high": 5.0, "low": 5.0, "close": 5.0, "volume": 1e6}, index=IDX)
    r = run_backtest(BuyAndHold(["A", "B"]), b, 1_000, CostModel(5))
    assert all(t.time != IDX[1] or t.symbol != "A" for t in r.trades)
    assert any(t.time == IDX[2] and t.symbol == "A" for t in r.trades)   # fills on its next real bar


# 4. engine + vector: zero / negative / inf price prints corrupted equity to NaN (or traded at 0)
@pytest.mark.parametrize("bad", [0.0, -1.0, np.inf])
def test_bad_price_prints_are_treated_as_missing(bad):
    o = [10.0, 10.0, 10.0, 10.0]
    c = [bad, 10.0, bad, 10.0]
    v = run_vector_backtest(frame([1.0] * 4), frame(o), frame(c), slippage_bps=5)
    assert np.isfinite(v.equity).all() and (v.equity > 0).all()
    e = run_backtest(BuyAndHold(["A"]), bars(o, c), 1_000, CostModel(5))
    assert np.isfinite(e.equity).all() and (e.equity > 0).all()


# 5. vector: a NaN cell inherited the previous row's target (docs: NaN = 0); ±inf zeroed the whole row
def test_vector_nan_and_inf_targets_mean_zero_for_that_symbol_only():
    px = frame([10.0] * 8, ("A", "B"))
    w = frame([[0.5, 0.5], [np.nan, 0.5], [np.inf, 0.5], [0.0, 0.5]], ("A", "B"))
    r = run_vector_backtest(w, px, px, slippage_bps=5, band=0.0)
    assert r.weights["A"].iloc[2] == 0.0            # NaN decided at day 1 → sold at day 2's open
    assert r.weights["B"].iloc[1:].min() > 0.49     # B untouched by A's NaN / inf


# 6. risk: NaN / negative / inf limits silently disabled caps (or forced shorts)
@pytest.mark.parametrize("kw", [{"max_position_weight": math.nan}, {"max_position_weight": -0.1},
                                {"max_gross_exposure": math.nan}, {"max_gross_exposure": math.inf}])
def test_invalid_risk_limits_raise(kw):
    with pytest.raises(ValueError):
        RiskLimits(**kw)


# 7. risk: numpy float32/int64 targets were rejected as "invalid" (strategy silently flat); huge ints crashed
def test_risk_accepts_numpy_scalars_and_rejects_unrepresentable_ints():
    rm = RiskManager(RiskLimits(max_position_weight=0.5))
    assert rm.apply({"A": np.float32(0.25), "B": np.int64(1)}) == pytest.approx({"A": 0.25, "B": 0.5})
    assert rm.apply({"C": 10**400}) == {} and rm.rejected[-1][0] == "C"
    assert RiskManager(RiskLimits(max_gross_exposure=0.0)).apply({"A": 0.3}) == {}   # no 0.0 entries


# 8. signal: top_quantile overselected (100 × 0.07 = 7.000000000000001 → 8 names)
def test_top_quantile_exact_counts():
    n = 400
    X = np.tile(np.arange(n, dtype=float), (n, 1))
    X[np.triu_indices(n, 1)] = np.nan                # row i has i + 1 names
    s = pd.DataFrame(X)
    for q in range(1, 100):
        got = (scores_to_weights(s, top_quantile=q / 100).to_numpy() > 0).sum(axis=1)
        exp = [max(math.ceil(Decimal(c) * q / Decimal(100)), 1) for c in range(1, n + 1)]
        assert got.tolist() == exp, q


# 9. research: .loc[:end] on an unsorted DatetimeIndex leaked holdout rows through clip_to_dev
def test_dev_clip_on_unsorted_index_does_not_leak_holdout():
    idx = pd.DatetimeIndex(["2023-02-25", "2022-12-31", "2022-06-30"])
    out = _clip_obj(pd.DataFrame({"x": [1, 2, 3]}, index=idx), DEV[1])
    assert out.index.max() <= DEV[1] and len(out) == 2
    f = pd.DataFrame({"A": [1.0, 2.0, 3.0]}, index=idx)
    p = Panels(open=f, high=f, low=f, close=f, volume=f).clip(end=DEV[1])
    assert p.close.index.max() <= DEV[1] and len(p.close) == 2


# 10. edgar: fundamentals_panel kept values that fundamentals_as_of drops as stale (> 15 months old)
def test_fundamentals_panel_applies_staleness_like_as_of():
    facts = pd.DataFrame([{"metric": "assets", "taxonomy": "us-gaap", "tag": "Assets", "priority": 0.0,
                           "unit": "USD", "start": pd.NaT, "end": pd.Timestamp("2016-12-31"), "days": np.nan,
                           "val": 100.0, "accn": "a", "fy": 2016, "fp": "FY", "form": "10-K",
                           "filed": pd.Timestamp("2017-02-15")}])[edgar.FACT_COLUMNS]
    d = pd.Timestamp("2019-01-31")                    # filing stopped: 2016 balance sheet is stale by then
    one = edgar.fundamentals_as_of(["X"], d, facts={"X": facts}).loc["X"]
    panel = edgar.fundamentals_panel(["X"], [pd.Timestamp("2017-03-31"), d], facts={"X": facts})
    assert pd.isna(one["assets"]) and pd.isna(panel.loc[(d, "X"), "assets"])
    assert panel.loc[(pd.Timestamp("2017-03-31"), "X"), "assets"] == 100.0


# 11. engine + vector: float noise produced dust "orders" (~1e-12 shares), each charged a full commission
def test_no_dust_orders_from_float_noise():
    px = frame([9.0] * 4)
    v = run_vector_backtest(frame([1.0] * 4), px, px, slippage_bps=5, band=0.0, commission_per_order=1.0)
    assert v.trades.sum() == 1
    e = run_backtest(BuyAndHold(["A"]), bars([9.0] * 4, [9.0] * 4), 100_000, CostModel(5, 1.0),
                     rebalance_threshold=0.0)
    assert len(e.trades) == 1


# 12. vector: a name with opens but no close yet (or ever) was bought, then marked/liquidated at a
#     NaN close → equity NaN; engine marked such a fill at nothing (equity understated, caps broken)
def test_no_fill_without_a_close_to_mark_at():
    o = frame([[1.0, 1.0]] * 4, ("A", "B"))
    c = frame([[np.nan, 1.0]] * 4, ("A", "B"))
    w = frame([[0.5, 0.5]] * 4, ("A", "B"))
    v = run_vector_backtest(w, o, c, slippage_bps=5)
    assert np.isfinite(v.equity).all() and v.weights["A"].eq(0).all()
    b = {s: pd.DataFrame({"open": o[s], "high": 1.0, "low": 1.0, "close": c[s], "volume": 1e6}) for s in "AB"}
    e = run_backtest(BuyAndHold(["A", "B"]), b, 1_000, CostModel(5))
    assert all(t.symbol == "B" for t in e.trades)
