"""Offline tests for R7-1 `core_growth` and the leveraged-ETF series (prereg round7_growth.md)."""
import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.backtest.vector import run_vector_backtest
from alpha_bot.data.levered import (
    FUNDS,
    SWAP_SPREAD,
    country_fund,
    fund_map,
    splice_fund,
    synthetic_fund,
    tracking_check,
    with_funds,
)
from alpha_bot.strategies.round7 import CoreGrowth, growth_weights, held_leverage
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def _series(vals, start="2020-01-06"):
    idx = pd.bdate_range(start, periods=len(vals))
    return pd.Series(vals, index=idx, dtype=float)


# ------------------------------------------------------------------ synthetic fund math
def test_synthetic_fund_daily_return_fee_and_financing():
    c = _series([100, 101, 99.99, 100.5, 100.5])
    cash = _series([100, 100.01, 100.02, 100.03, 100.04])
    f = synthetic_fund(c, c, cash, multiple=3, fee=0.01, spread=0.005)
    r = f["close"].pct_change().dropna().to_numpy()
    ru = c.pct_change().dropna().to_numpy()
    rc = cash.pct_change().dropna().to_numpy()
    days = c.index.to_series().diff().dt.days.dropna().to_numpy()
    exp = 3 * ru - 2 * rc - (0.01 + 2 * 0.005) * days / 365
    np.testing.assert_allclose(r, exp, rtol=1e-12)
    assert f["close"].iloc[0] == 100


def test_flat_underlying_loses_fee_plus_spread_plus_cash_financing():
    idx = pd.bdate_range("2020-01-01", "2020-12-31")
    c = pd.Series(100.0, index=idx)
    cash = pd.Series(100.0, index=idx)                       # zero T-bill rate
    f = synthetic_fund(c, c, cash, multiple=2, fee=0.0095)
    days = (idx[-1] - idx[0]).days
    np.testing.assert_allclose(f["close"].iloc[-1] / 100, np.prod(1 - (0.0095 + SWAP_SPREAD) * np.diff(
        idx).astype("timedelta64[D]").astype(float) / 365), rtol=1e-12)
    assert f["close"].iloc[-1] / 100 == pytest.approx(1 - (0.0095 + SWAP_SPREAD) * days / 365, abs=2e-4)


def test_daily_reset_decay_is_path_dependent():
    # +10% then −9.0909% leaves the underlying flat; a daily-reset 3x fund ends below its start.
    c = _series([100, 110, 100, 110, 100])
    cash = _series([100] * 5)
    f = synthetic_fund(c, c, cash, multiple=3, fee=0.0, spread=0.0)
    assert c.iloc[-1] == c.iloc[0]
    expected = 100 * ((1 + 0.3) * (1 - 3 / 11)) ** 2
    assert f["close"].iloc[-1] == pytest.approx(expected)
    assert f["close"].iloc[-1] < 100                         # volatility decay


def test_fund_loss_floored_at_total_loss_and_prices_stay_positive():
    c = _series([100, 60, 66])                               # −40% day: a 3x fund would be −120%
    f = synthetic_fund(c, c, _series([100] * 3), multiple=3, fee=0.0, spread=0.0)
    assert 0 < f["close"].iloc[1] < 1e-6
    assert (f[["open", "close"]] > 0).all().all()


def test_synthetic_open_applies_multiple_to_gap_and_handles_calendar_gaps():
    c = _series([100, 100, 102])
    o = _series([100, 101, 101])                             # +1% open gap on day 2
    f = synthetic_fund(o, c, _series([100] * 3), multiple=3, fee=0.0, spread=0.0)
    assert f["open"].iloc[1] == pytest.approx(103.0)
    # NaN row in the panel calendar: the 2-day move compounds on the next valid row
    c2 = _series([100, np.nan, 110])
    f2 = synthetic_fund(c2, c2, _series([100] * 3), multiple=2, fee=0.0, spread=0.0)
    assert np.isnan(f2["close"].iloc[1]) and f2["close"].iloc[2] == pytest.approx(120.0)


def test_splice_chains_synthetic_onto_actual_first_close():
    idx = pd.bdate_range("2020-01-01", periods=6)
    syn = pd.DataFrame({"open": [10, 11, 12, 13, 14, 15.0], "high": 0, "low": 0, "close": [10, 11, 12, 13, 14, 15.0],
                        "volume": 0.0}, index=idx)
    act = pd.DataFrame({"open": [60, 61, 62.0], "high": 0, "low": 0, "close": [60, 62, 63.0], "volume": 5.0},
                       index=idx[3:])
    s = splice_fund(act, syn)
    assert list(s.index) == list(idx)
    np.testing.assert_allclose(s["close"].iloc[:3], np.array([10, 11, 12]) * 60 / 13)
    pd.testing.assert_frame_equal(s.iloc[3:], act[s.columns], check_dtype=False)
    assert splice_fund(None, syn)["close"].equals(syn["close"])


def test_tracking_check_identical_series_has_zero_gap():
    idx = pd.bdate_range("2020-01-01", periods=60)
    df = pd.DataFrame({"close": 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.01, 60)))}, index=idx)
    t = tracking_check(df, df)
    assert t["gap_per_year"] == pytest.approx(0.0) and t["tracking_error"] == pytest.approx(0.0)


def test_fund_table_matches_prereg():
    assert {u: (f.symbol, f.multiple) for u, f in FUNDS.items()} == {
        "SPY": ("UPRO", 3), "EFA": ("EFO", 2), "IEF": ("TYD", 3), "TLT": ("TMF", 3), "GLD": ("UGL", 2)}
    assert "DBC" not in FUNDS
    assert all(0.009 <= f.fee <= 0.013 for f in FUNDS.values())
    assert country_fund("EWJ").multiple == 2 and SWAP_SPREAD == 0.005


# ------------------------------------------------------------------ leverage and the fund split
def test_held_leverage_band_and_warmup():
    s = _series([np.nan, 0.10, 0.105, 0.08, 0.079])
    L, ch = held_leverage(s, 0.20, 0.10)
    assert L.iloc[0] == 1.0
    assert L.iloc[1] == pytest.approx(2.0)
    assert L.iloc[2] == pytest.approx(2.0)                 # raw 1.905 within 10% of 2.0
    assert L.iloc[3] == pytest.approx(2.5)                 # raw 2.5 breaks the band
    assert list(ch) == [s.index[1], s.index[3]]


def _x(rows):
    return pd.DataFrame(rows, index=pd.bdate_range("2020-01-01", periods=len(rows)), columns=["SPY", "TLT", "DBC"])


FUNDS3 = {"SPY": ("UPRO", 3.0), "TLT": ("TMF", 3.0)}


def test_growth_weights_below_one_uses_no_funds():
    w, d = growth_weights(_x([[0.3, 0.2, 0.1]]), pd.Series([1.5], index=pd.bdate_range("2020-01-01", periods=1)),
                          FUNDS3, 2.5)
    assert w.loc[:, ["UPRO", "TMF"]].to_numpy().sum() == 0
    np.testing.assert_allclose(w[["SPY", "TLT", "DBC"]].to_numpy(), [[0.45, 0.30, 0.15]])
    assert d["gross"].iloc[0] == pytest.approx(0.9)


def test_growth_weights_exposure_is_exact_and_capital_is_one():
    x = _x([[0.5, 0.2, 0.1]])
    L = pd.Series([2.5], index=x.index)
    w, d = growth_weights(x, L, FUNDS3, 2.5)
    expo = {"SPY": w["SPY"] + 3 * w["UPRO"], "TLT": w["TLT"] + 3 * w["TMF"], "DBC": w["DBC"]}
    np.testing.assert_allclose([expo[k].iloc[0] for k in ("SPY", "TLT", "DBC")], [1.25, 0.5, 0.25])
    assert w.sum(axis=1).iloc[0] == pytest.approx(1.0)
    assert (w.to_numpy() >= 0).all()
    assert d["gross"].iloc[0] == pytest.approx(2.0)
    # uniform fraction f: each fund carries the same share of its leg's exposure
    assert 3 * w["UPRO"].iloc[0] / 1.25 == pytest.approx(3 * w["TMF"].iloc[0] / 0.5)


def test_gross_cap_binds():
    x = _x([[0.6, 0.3, 0.1]])
    w, d = growth_weights(x, pd.Series([4.0], index=x.index), FUNDS3, 2.5)
    assert d["gross"].iloc[0] == pytest.approx(2.5)
    assert w.sum(axis=1).iloc[0] <= 1 + 1e-12


def test_feasibility_cap_scales_down_when_funds_cannot_carry_it():
    # 1x-only DBC eats capital: 0.5*3 = 1.5 exposure of DBC can't fit in capital 1
    x = _x([[0.2, 0.0, 0.5]])
    w, d = growth_weights(x, pd.Series([3.0], index=x.index), FUNDS3, 2.5)
    assert w.sum(axis=1).iloc[0] == pytest.approx(1.0)
    assert d["f"].iloc[0] == pytest.approx(1.0)
    assert w["SPY"].iloc[0] == pytest.approx(0.0)          # all of SPY's leg in UPRO
    expo_spy = 3 * w["UPRO"].iloc[0]
    assert expo_spy / w["DBC"].iloc[0] == pytest.approx(0.2 / 0.5)   # the mix is kept


def test_unavailable_fund_is_not_used():
    x = _x([[0.5, 0.3, 0.0]])
    avail = pd.DataFrame({"UPRO": [False], "TMF": [True]}, index=x.index)
    w, _ = growth_weights(x, pd.Series([2.0], index=x.index), FUNDS3, 2.5, available=avail)
    assert w["UPRO"].iloc[0] == 0 and w["TMF"].iloc[0] > 0
    assert w.sum(axis=1).iloc[0] == pytest.approx(1.0)


# ------------------------------------------------------------------ the registered strategy
def growth_panels(n=1400, seed=3):
    p = panels(n=n, seed=seed)
    return with_funds(p, FUNDS, "CASH")


def test_core_growth_registered_with_prereg_defaults():
    s = get_signal_strategy("core_growth")()
    assert isinstance(s, CoreGrowth)
    p = s.params
    assert (p["sigma_target"], p["gross_cap"], p["vol_window"], p["band"]) == (0.20, 2.5, 63, 0.10)
    assert p["funds"] == fund_map() and p["fdm"] == pytest.approx(1.131574531594665)
    with pytest.raises(TypeError):
        CoreGrowth(leverage=3)


def test_core_growth_bounded_no_borrowing_and_gross_cap():
    p = growth_panels()
    s = CoreGrowth()
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all()
    assert (w.sum(axis=1) <= 1 + 1e-9).all()               # no borrowing: capital weights sum ≤ 1
    gross = s.last["diag"]["gross"]
    assert (gross <= 2.5 + 1e-9).all()
    assert gross.max() > 1.0                               # it does lever on this panel
    fund_cols = ["UPRO", "EFO", "TYD", "TMF", "UGL"]
    assert (w[fund_cols].sum(axis=1) > 0).any()
    assert set(s.last["L_changes"]) <= set(pd.DatetimeIndex(s.rebalance))
    res = run_vector_backtest(w, p.open, p.close, rebalance=s.rebalance, slippage_bps=10, band=0.002)
    assert res.equity.iloc[-1] > 0


def test_core_growth_no_lookahead():
    check_no_lookahead(CoreGrowth(), growth_panels(), n_dates=3)


def test_core_growth_end_to_end_truncation_invariance():
    """Audit 2026-11: `check_no_lookahead` compares weight rows only. A change-date strategy can also leak
    through its *schedule* (`self.rebalance`, e.g. L-change dates found with later data). The whole path,
    weights + schedule + engine, must give the same equity up to D when data after D is removed (the same
    check run on the real 1993–2015 panel for B1, R4-1 and R7-1 gave exact zeros)."""
    p = growth_panels()

    def equity(d):
        s = CoreGrowth()
        w = s.weights(d)
        return run_vector_backtest(w, d.open, d.close, rebalance=pd.DatetimeIndex(s.rebalance),
                                   slippage_bps=10, band=0.002).equity, pd.DatetimeIndex(s.rebalance)

    full, reb_full = equity(p)
    for D in p.index[[len(p.index) // 2, 3 * len(p.index) // 4]]:
        cut, reb_cut = equity(p.clip(end=D))
        pd.testing.assert_series_equal(full.loc[:D], cut.loc[:D], rtol=0, atol=1e-9)
        assert reb_full[reb_full <= D].equals(reb_cut[reb_cut <= D])


def test_core_growth_scales_core_exposure_by_leverage():
    p = growth_panels()
    s = CoreGrowth(gross_cap=10.0)
    w = s.weights(p)
    x = s.last["core_weights"].drop(columns=["CASH"])
    L = s.last["leverage"]
    expo = w["SPY"] + 3 * w["UPRO"]
    d = s.last["diag"]
    ok = d["f"] < 1                                        # wherever the feasibility cap doesn't bind
    np.testing.assert_allclose(expo[ok], (x["SPY"] * L)[ok], atol=1e-9)


def test_with_funds_rejects_actual_prints_that_dont_track_the_underlying():
    p = panels(n=400, seed=2)
    syn = synthetic_fund(p.open["SPY"], p.close["SPY"], p.close["CASH"], 3, FUNDS["SPY"].fee)
    late = syn.iloc[200:].copy()
    noisy = late.copy()
    rng = np.random.default_rng(1)
    noisy[["open", "close"]] = noisy[["open", "close"]].mul(np.exp(rng.normal(0, 0.2, len(noisy))), axis=0)
    ok = with_funds(p, {"SPY": FUNDS["SPY"]}, "CASH", actual={"UPRO": late * 2})
    assert ok.meta["fund_actual_start"] == {"UPRO": str(late.index[0].date())}
    assert ok.close["UPRO"].iloc[-1] == pytest.approx(2 * late["close"].iloc[-1])
    bad = with_funds(p, {"SPY": FUNDS["SPY"]}, "CASH", actual={"UPRO": noisy})
    assert "UPRO" in bad.meta["fund_actual_rejected_corr"] and bad.meta["fund_actual_start"] == {}
    np.testing.assert_allclose(bad.close["UPRO"].to_numpy(), syn["close"].to_numpy())


def test_core_growth_falls_back_to_1x_when_a_3x_fund_stops_trading():
    """slot5 fund-closure contingency (weekly scout 2026-11-15): UPRO/TMF/TYD are grandfathered 3x funds, so a closed
    one can't be replaced. After a fund's bars stop (NaN close), the book must hold that leg at 1x through the
    underlying instead: the fund gets no weight, the book stays fully invested without borrowing."""
    p = growth_panels()
    s = CoreGrowth()
    base = s.weights(p)
    gone = p.index[-120]
    for f in ("open", "high", "low", "close", "volume"):
        getattr(p, f).loc[gone:, "UPRO"] = np.nan
    w = s.weights(p)
    after = w.loc[gone:]
    assert (after["UPRO"] == 0).all()
    assert (after.sum(axis=1) <= 1 + 1e-9).all() and (after.to_numpy() >= -1e-12).all()
    used = base.loc[gone:, "UPRO"].to_numpy() > 0              # days the intact book used UPRO
    assert used.any(), "panel should lever SPY in the closing window"
    spy_after = after["SPY"].to_numpy()[used]
    spy_base = base.loc[gone:, "SPY"].to_numpy()[used]
    assert (spy_after > spy_base).all()                         # the SPY leg moved into 1x SPY
    pd.testing.assert_frame_equal(w.loc[:p.index[-121]], base.loc[:p.index[-121]])   # history unchanged
