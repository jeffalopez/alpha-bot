"""Offline tests for the R4-1 robustness-gate code: plateau/country builders (strategies/robustness.py),
country ETF loading (data/longhist.country_panels), deep-history proxies (data/deephist.py), monthly
rule approximations (backtest/monthly_proxy.py) and correlated shocks (backtest/stress.py)."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from test_longhist import FakeDownloader, chart
from test_round3 import panels
from test_stress import flat_panels

from alpha_bot.backtest import monthly_proxy as mp
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.stress import (
    CORRELATION_ONE_DAY,
    HoldSymbol,
    Shock,
    apply_shock,
    per_day_sizes,
    shock_table,
)
from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.data import deephist as dh
from alpha_bot.data import longhist as lh
from alpha_bot.portfolio.allocator import AllocatorConfig
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import (
    PLATEAU_NEIGHBORS,
    SymbolSwap,
    bucket_budgets,
    core_variant,
    country_core,
)
from alpha_bot.strategies.round3 import SpyCarver
from alpha_bot.strategies.round4 import CORE_BUDGETS, core_portfolio
from alpha_bot.strategies.signal import check_no_lookahead

ASSETS6 = ("SPY", "EFA", "IEF", "TLT", "GLD", "DBC")


# ------------------------------------------------------------------ plateau / country builders
def test_bucket_budgets_keep_2_to_1_split():
    assert bucket_budgets(0.6) == pytest.approx(CORE_BUDGETS)
    b = bucket_budgets(0.7)
    assert b == pytest.approx({"b1": 0.7 * 2 / 3, "carver": 0.7 / 3, "trend": 0.3})
    assert bucket_budgets(0.5)["trend"] == pytest.approx(0.5)
    assert b["b1"] / b["carver"] == pytest.approx(2.0)
    with pytest.raises(ValueError):
        bucket_budgets(1.0)


def test_plateau_neighbors_are_plus_minus_25pct():
    assert set(PLATEAU_NEIGHBORS) == {"sigma_target=12%", "sigma_target=20%", "budgets 70/30 (equity bucket/trend)",
                                      "budgets 50/50 (equity bucket/trend)", "vol_window=15", "vol_window=25"}
    for kw in PLATEAU_NEIGHBORS.values():
        assert len(kw) == 1                                  # one parameter moved at a time
    sig = {PLATEAU_NEIGHBORS[k]["sigma_target"] for k in ("sigma_target=12%", "sigma_target=20%")}
    assert sig == {0.16 * 0.75, 0.16 * 1.25}
    assert {PLATEAU_NEIGHBORS["vol_window=15"]["vol_window"], PLATEAU_NEIGHBORS["vol_window=25"]["vol_window"]} \
        == {15, 25}


def test_core_variant_center_equals_registered_core():
    p = panels(n=1100, seed=3)
    a = core_portfolio(fdm=1.13).weights(p)
    b = core_variant(1.13).weights(p)
    pd.testing.assert_frame_equal(a, b)


def test_core_variant_moves_both_equity_sleeves_and_budgets():
    s = core_variant(1.13, sigma_target=0.12, vol_window=15, equity_share=0.7)
    assert s.sleeves["b1"].params["sigma_target"] == 0.12 and s.sleeves["carver"].params["sigma_target"] == 0.12
    assert s.sleeves["b1"].params["vol_window"] == 15 and s.sleeves["carver"].params["vol_window"] == 15
    assert s.sleeves["trend"].params["vol_window"] == 63                 # trend sleeve untouched
    assert s.config.risk_budgets == pytest.approx(bucket_budgets(0.7))
    assert s.config.blend == 0.5 and s.config.band == 0.05 and s.config.vol_target is None


def _relabel(p: Panels, old: str, new: str) -> Panels:
    return replace(p, **{f: getattr(p, f).rename(columns={old: new}) for f in FIELDS})


def test_symbol_swap_matches_sleeve_on_relabelled_data():
    p = panels(n=900, seed=5, assets=("SPY",))
    q = _relabel(p, "SPY", "EWJ")
    for inner in (SpyVolTarget(cash_symbol="CASH"), SpyCarver(fdm=1.13, cash_symbol="CASH")):
        ref = inner.weights(p)
        ref_reb = inner.rebalance
        sw = SymbolSwap(type(inner)(**inner.params), "EWJ")
        w = sw.weights(q)
        assert list(w.columns) == q.symbols
        np.testing.assert_allclose(w["EWJ"], ref["SPY"])
        np.testing.assert_allclose(w["CASH"], ref["CASH"])
        assert sw.rebalance.equals(ref_reb)
        assert sw.params["symbol"] == "EWJ" and sw.name.endswith("@EWJ")


def test_symbol_swap_ignores_real_spy_and_is_causal():
    p = panels(n=900, seed=6, assets=("SPY", "EWJ"))
    sw = SymbolSwap(SpyVolTarget(cash_symbol="CASH"), "EWJ")
    w = sw.weights(p)
    assert (w["SPY"] == 0).all() and (w["EWJ"] > 0).any()
    check_no_lookahead(sw, p, n_dates=3)
    with pytest.raises(KeyError):
        SymbolSwap(SpyVolTarget(cash_symbol="CASH"), "EWG").weights(p)


def test_country_core_trades_country_in_equity_sleeves_only():
    p = panels(n=1100, seed=8, assets=(*ASSETS6, "EWJ"))
    s = country_core(1.13, "EWJ")
    w = s.weights(p)
    assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    assert (w["EWJ"] > 0).any()
    # SPY is held only through the trend sleeve: ≤ the trend sleeve's SPY weight × its capital fraction
    tr = s.sleeves["trend"].weights(p)
    fr = s.last["allocation"].fractions["trend"]
    assert (w["SPY"] <= tr["SPY"] * fr + 1e-12).all()
    check_no_lookahead(country_core(1.13, "EWJ"), p, n_dates=2)


# ------------------------------------------------------------------ country ETF loading
@pytest.fixture
def country_market(tmp_path):
    rng = np.random.default_rng(4)
    d = pd.bdate_range("1996-03-18", "2023-02-28")
    c = 50 * np.cumprod(1 + rng.normal(0.0002, 0.012, len(d)))
    divs = {d[i]: round(float(c[i - 1]) * 0.01, 4) for i in range(120, len(d), 252)}
    charts = {"EWJ": chart(d, c, divs, symbol="EWJ"), "SPY": chart(d, c * 2, symbol="SPY")}
    dl = FakeDownloader(charts, {"DTB3": pd.Series(4.0, index=d, name="DTB3")})
    return tmp_path, dl


@pytest.mark.parametrize("end", ["2023-01-01", "2024-06-30"])
def test_country_panels_refuse_holdout(country_market, end):
    tmp, dl = country_market
    with pytest.raises(HoldoutViolation):
        lh.country_panels("EWJ", ["CASH"], end=end, cache_dir=tmp, downloader=dl)


def test_country_panels_benchmark_is_country_and_clipped(country_market):
    tmp, dl = country_market
    p = lh.country_panels("EWJ", ["SPY", "CASH"], extend=False, cache_dir=tmp, downloader=dl)
    assert p.symbols == ["EWJ", "SPY", "CASH"]
    assert p.index.max() <= pd.Timestamp("2022-12-31") and p.benchmark.index.max() <= pd.Timestamp("2022-12-31")
    np.testing.assert_allclose(p.benchmark["close"], p.close["EWJ"])     # B&H benchmark = the country ETF
    assert p.meta["country"] == "EWJ" and p.meta["country_name"] == "Japan"
    with pytest.raises(ValueError):
        lh.country_panels("XYZ", cache_dir=tmp, downloader=dl)
    assert set(lh.COUNTRY_ETFS) == {"EWJ", "EWG", "EWU", "EWC", "EWA", "EWL", "EWQ"}


# ------------------------------------------------------------------ deep-history proxies
FRENCH_MONTHLY_CSV = """This file was created using the 202212 CRSP database.
,Mkt-RF,SMB,HML,RF
{rows}

 Annual Factors: January-December
,Mkt-RF,SMB,HML,RF
  1970,   -6.0,   -1.0,    2.0,    6.5
"""
FRENCH_DAILY_CSV = """This file was created using the 202212 CRSP database.
,Mkt-RF,SMB,HML,RF
{rows}
"""


class FakeDeepDownloader:
    def __init__(self, months: pd.DatetimeIndex, days: pd.DatetimeIndex):
        self.months, self.days = months, days
        self.calls: list[str] = []

    def french(self, name):
        self.calls.append(name)
        if name.endswith("daily"):
            rows = "\n".join(f"{d:%Y%m%d},  0.05,  0.00,  0.00,  0.02" for d in self.days)
            return FRENCH_DAILY_CSV.format(rows=rows)
        rows = "\n".join(f"{d:%Y%m},   1.00,   0.00,   0.00,   0.50" for d in self.months)
        return FRENCH_MONTHLY_CSV.format(rows=rows)

    def fred(self, series):
        self.calls.append(series)
        if series == "CPIAUCSL":
            return pd.Series(100 * 1.003 ** np.arange(len(self.months)), index=self.months.to_period("M")
                             .to_timestamp(), name=series)
        val = 6.0 if series == "DGS10" else 5.0
        return pd.Series(val, index=self.days, name=series)

    def gold(self):
        self.calls.append("gold")
        return pd.Series(35.0 * 1.01 ** np.arange(len(self.months)), index=self.months, name="GOLD")


@pytest.fixture
def deep(tmp_path):
    months = pd.date_range("1960-01-31", "2023-06-30", freq="ME")
    days = pd.bdate_range("1960-01-04", "2023-06-30")
    dl = FakeDeepDownloader(months, days)

    def _load(end=None):
        return dh.load_deep_history(end, cache_dir=tmp_path, downloader=dl)
    _load.dl = dl
    return _load


@pytest.mark.parametrize("end", ["2023-01-01", "2025-01-31", pd.Timestamp("2023-06-30")])
def test_deephist_refuses_holdout(deep, end):
    with pytest.raises(HoldoutViolation):
        deep(end)
    with pytest.raises(HoldoutViolation):
        dh.equity_panels(pd.Series(dtype=float), pd.Series(dtype=float), end=end)


def test_deephist_strips_holdout_rows_and_parses(deep):
    out = deep()                                            # raw fakes run to 2023-06
    for k, v in out.items():
        assert v.index.max() <= pd.Timestamp("2022-12-31"), k
    m = out["monthly"]
    np.testing.assert_allclose(m["EQUITY"].dropna(), 0.015)                 # Mkt-RF + RF
    np.testing.assert_allclose(out["daily_equity"].dropna(), 0.0007)
    np.testing.assert_allclose(m["GOLD"].dropna(), 0.01)
    # flat 6% yield: a par bond earns its coupon accrual, (1.03)^(1/6) − 1 per month
    np.testing.assert_allclose(m["BOND10"].dropna(), 1.03 ** (1 / 6) - 1, rtol=1e-9)
    assert 0.003 < m["CASH"].dropna().median() < 0.005                      # ~5% T-bills
    assert out["rf_french"].notna().all() and out["rf_french"].index.equals(m["EQUITY"].dropna().index)
    n = len(deep.dl.calls)
    deep("1992-12-31")                                       # second load: cache only
    assert len(deep.dl.calls) == n


def test_par_bond_returns_vs_duration_approximation():
    y = pd.Series([6.0, 6.0, 6.5, 6.4, 8.0], index=pd.date_range("1980-01-31", periods=5, freq="ME"))
    exact, approx = dh.par_bond_returns(y), dh.duration_approx_returns(y)
    assert np.isnan(exact.iloc[0])
    assert exact.iloc[2] < 0 < exact.iloc[3]                 # yields up → loss; down → gain
    dmod = (1 - 1.03 ** -20) / 0.06                          # ≈ 7.44 for a 10y par bond at 6%
    assert exact.iloc[2] == pytest.approx(0.06 / 12 - dmod * 0.005, abs=0.0015)
    np.testing.assert_allclose(exact.iloc[1:4], approx.iloc[1:4], atol=0.002)    # small moves: close
    assert exact.iloc[4] > approx.iloc[4]                    # big move: convexity helps the exact price


def test_equity_panels_shape():
    d = pd.bdate_range("1970-01-02", periods=50)
    r = pd.Series(0.001, index=d)
    cash = pd.Series(100 * 1.0001 ** np.arange(50), index=d)
    p = dh.equity_panels(r, cash, end="1992-12-31")
    assert p.symbols == ["SPY", "CASH"]
    np.testing.assert_allclose(p.close["SPY"].pct_change().dropna(), 0.001)
    assert (p.open["SPY"] == p.close["SPY"]).all()
    np.testing.assert_allclose(p.benchmark["close"], p.close["SPY"])


# ------------------------------------------------------------------ monthly rule approximations
def _months(n, start="1960-01-31"):
    return pd.date_range(start, periods=n, freq="ME")


def test_monthly_vol_target_banded_and_causal():
    idx = _months(48)
    r = pd.Series(np.where(np.arange(48) < 24, 0.02, 0.08) * np.where(np.arange(48) % 2, 1, -1), index=idx)
    e = mp.monthly_vol_target(r, 0.16, 12)
    assert e.iloc[:11].isna().all() and e.iloc[11] == pytest.approx(1.0)
    raw = 0.16 / (r.iloc[-12:].std() * np.sqrt(12))
    assert e.iloc[-1] < 0.7 and abs(e.iloc[-1] - raw) <= 0.10      # high vol → de-risked, within the band
    e2 = mp.monthly_vol_target(r.iloc[:30], 0.16, 12)
    pd.testing.assert_series_equal(e.iloc[:30], e2)              # truncation doesn't change the past


def test_monthly_trend_weights_on_off_and_lag():
    idx = _months(40)
    R = pd.DataFrame({"EQUITY": np.r_[np.full(20, 0.02), np.full(20, -0.03)] + 0.001 * np.sin(np.arange(40)),
                      "GOLD": 0.01 + 0.002 * np.cos(np.arange(40))}, index=idx)
    cash = pd.Series(0.004, index=idx)
    w = mp.monthly_trend_weights(R, cash, vol_window=6)
    assert w.iloc[:11].isna().all().all()
    ok = w.dropna()
    np.testing.assert_allclose(ok.sum(axis=1), 1.0)
    assert ok.loc[idx[15], "EQUITY"] > 0 and ok.loc[idx[-1], "EQUITY"] == 0          # trend turned off
    assert ok["GOLD"].min() > 0
    wl = mp.monthly_trend_weights(R, cash, vol_window=6, signal_lag={"EQUITY": 1})
    # lagged signal: the off-switch happens one month later than without the lag
    first_off = ok.index[(ok["EQUITY"] == 0) & (ok.index > idx[20])][0]
    first_off_l = wl.dropna().index[(wl.dropna()["EQUITY"] == 0) & (wl.dropna().index > idx[20])][0]
    assert first_off_l == first_off + pd.offsets.MonthEnd(1)
    w_trunc = mp.monthly_trend_weights(R.iloc[:30], cash.iloc[:30], vol_window=6)
    pd.testing.assert_frame_equal(w.iloc[:30], w_trunc)


def test_simulate_drift_and_costs():
    idx = _months(4)
    R = pd.DataFrame({"A": [0.0, 0.10, 0.0, 0.0], "CASH": 0.0}, index=idx)
    T = pd.DataFrame({"A": [0.5, np.nan, 0.5, np.nan], "CASH": [0.5, np.nan, 0.5, np.nan]}, index=idx)
    r, turn = mp.simulate(T, R, cost_bps=10)
    assert np.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(0.05 - 0.001)              # half in A +10%, minus the entry cost (turnover 1)
    drifted = 0.55 / 1.05
    assert turn.iloc[2] == pytest.approx(2 * abs(0.5 - drifted))
    assert r.iloc[2] == pytest.approx(-0.001 * turn.iloc[2])


def test_blend_sleeves_uses_allocator_budgets():
    idx = _months(60)
    rng = np.random.default_rng(0)
    S = pd.DataFrame({"b1": rng.normal(0.008, 0.04, 60), "carver": rng.normal(0.007, 0.035, 60),
                      "trend": rng.normal(0.005, 0.015, 60)}, index=idx)
    cfg = AllocatorConfig(method="fixed", risk_budgets=CORE_BUDGETS, band=0.0)
    net, fr = mp.blend_sleeves(S, cfg, cov_window=36, min_obs=12, cost_bps=0.0)
    q_ends = [d for d in idx if d.month in (3, 6, 9, 12)]
    np.testing.assert_allclose(fr.loc[q_ends].to_numpy(), np.tile([0.4, 0.2, 0.4], (len(q_ends), 1)))
    assert np.isnan(net.iloc[0])
    np.testing.assert_allclose(net.iloc[1], (fr.iloc[0] * S.iloc[1]).sum())


def test_stats_and_real_cagr():
    idx = _months(24)
    r = pd.Series(0.01, index=idx)
    s = mp.stats(r)
    assert s["cagr"] == pytest.approx(1.01 ** 12 - 1) and s["max_dd"] == 0.0
    assert mp.real_cagr(r, pd.Series(0.01, index=idx), idx[0], idx[-1]) == pytest.approx(0.0, abs=1e-12)
    assert mp.period_return(r, idx[0], idx[1]) == pytest.approx(1.01 ** 2 - 1)


# ------------------------------------------------------------------ correlated shocks
def multi_panels(n=300):
    p = flat_panels(n)
    syms = ["SPY", "EFA", "TLT", "IEF", "GLD", "DBC", "CASH"]
    fields = {}
    for f in FIELDS:
        base = getattr(p, f)
        fields[f] = pd.DataFrame({s: base["CASH" if s == "CASH" else "SPY"] for s in syms})
    return Panels(**fields, benchmark=p.benchmark.copy(), meta=dict(p.meta))


def test_correlated_one_day_shock_sizes_per_symbol():
    assert CORRELATION_ONE_DAY == {"SPY": -0.08, "EFA": -0.08, "TLT": -0.05, "IEF": -0.03, "GLD": -0.05,
                                   "DBC": -0.06}
    p = multi_panels()
    d = p.index[100]
    s = apply_shock(p, Shock("corr-1 day", "selloff", -0.01, 1), d, CORRELATION_ONE_DAY)
    for sym, size in CORRELATION_ONE_DAY.items():
        r = s.close[sym].pct_change()
        assert r.iloc[100] == pytest.approx(size)               # each symbol gets its own size, not -1%
        np.testing.assert_allclose(r.iloc[101:], 0.0, atol=1e-12)    # permanent level shift, no rebound
        np.testing.assert_allclose(s.close[sym].iloc[:100], p.close[sym].iloc[:100])
    pd.testing.assert_series_equal(s.close["CASH"], p.close["CASH"])
    assert s.benchmark["close"].pct_change().iloc[100] == pytest.approx(-0.08)    # SPY benchmark: SPY's size
    assert s.meta["shock"]["sizes"] == CORRELATION_ONE_DAY
    assert (s.low <= s.open).all().all() and (s.high >= s.close).all().all()


def test_month_of_joint_declines_compounds_to_totals():
    totals = {"SPY": -0.09, "TLT": -0.08, "GLD": -0.03}
    per = per_day_sizes(totals, 21)
    p = multi_panels()
    s = apply_shock(p, Shock("2022-style month", "selloff", -0.01, 21), p.index[50], per)
    for sym, tot in totals.items():
        assert s.close[sym].iloc[70] / p.close[sym].iloc[49] - 1 == pytest.approx(tot)
    np.testing.assert_allclose(s.close["EFA"], p.close["EFA"])            # not listed → untouched
    with pytest.raises(ValueError):
        per_day_sizes(totals, 0)
    with pytest.raises(KeyError):
        apply_shock(p, Shock("x", "gap", -0.1), p.index[50], {"QQQ": -0.1})
    with pytest.raises(ValueError):
        apply_shock(p, Shock("x", "gap", -0.1), p.index[50], {"SPY": -1.5})


def test_shock_table_reports_shock_end_impact():
    p = multi_panels(400)
    t = shock_table(HoldSymbol(symbol="SPY"), p.select(["SPY", "CASH"]), shocks=(Shock("d", "selloff", -0.08, 1),),
                    dates=(str(p.index[250].date()),), shock_symbols={"SPY": -0.08})
    row = t.iloc[0]
    assert row["spy_impact_shock_end"] == pytest.approx(-0.08)
    # buy-and-hold is fully invested going in, so it loses 8% on the shock day
    assert row["exposure_in"] == pytest.approx(1.0, abs=1e-3)
    assert row["impact_shock_end"] == pytest.approx(-0.08, abs=1e-3)
    # a 21-day selloff: impact measured on its last session
    t2 = shock_table(HoldSymbol(symbol="SPY"), p.select(["SPY", "CASH"]),
                     shocks=(Shock("m", "selloff", -0.01, 21),), dates=(str(p.index[250].date()),),
                     shock_symbols=per_day_sizes({"SPY": -0.09}, 21))
    assert t2.iloc[0]["spy_impact_shock_end"] == pytest.approx(-0.09)
