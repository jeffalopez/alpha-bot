"""Offline tests for RONI-1 `roni_method` (Investing 101 method exploration, 2026-11)."""
import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.stock_inputs import insider_net_panel, roni_fundamental_panels
from alpha_bot.strategies.explore_roni import FUND_KEYS, RoniMethod, above_sma, scaled_selection, screen_pass
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def _panels(n=420, k=12, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    trend = np.linspace(0.002, -0.002, k)            # S0 trends up, S11 down
    rets = rng.normal(0, 0.01, (n, k)) + trend
    cols = [f"S{i}" for i in range(k)]
    c = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=cols)
    c["BIL"] = 100.0
    o = c * 1.0
    uni = c.notna()
    uni["BIL"] = False
    p = Panels(open=o, high=c, low=c, close=c, volume=c * 0 + 1e6, universe=uni, meta={"calendar": idx})
    return p


def _fund(p: Panels, gp_order=None):
    dates = month_end_decisions(p)
    cols = [c for c in p.close.columns if c != "BIL"]
    k = len(cols)
    gp = pd.DataFrame(np.tile(np.linspace(0.5, 0.1, k), (len(dates), 1)), index=dates, columns=cols)
    one = pd.DataFrame(1.0, index=dates, columns=cols)
    f = {"gross_profitability": gp, "debt_to_assets": one * 0.2, "assets": one * 100, "revenue_ttm": one * 10,
         "revenue_yoy": one * 0.05, "net_income_ttm": one, "net_income_yoy": one * 0.1, "insider_net": one * 0}
    return f


def test_registered_and_keys():
    assert get_signal_strategy("roni_method") is RoniMethod
    assert set(FUND_KEYS) == {"gross_profitability", "debt_to_assets", "assets", "revenue_ttm", "revenue_yoy",
                              "net_income_ttm", "net_income_yoy", "insider_net"}


def test_screen_pass_rules():
    d = pd.DatetimeIndex(["2020-01-31"])
    def f(**kw):
        base = {"assets": 100.0, "debt_to_assets": 0.2, "revenue_ttm": 10.0, "revenue_yoy": 0.1,
                "net_income_ttm": 1.0, "net_income_yoy": 0.1, "gross_profitability": 0.3}
        base.update(kw)
        return {k: pd.DataFrame({"x": [v]}, index=d) for k, v in base.items()}
    assert screen_pass(f(), 0.5).iat[0, 0]
    assert not screen_pass(f(debt_to_assets=0.6), 0.5).iat[0, 0]
    assert screen_pass(f(debt_to_assets=np.nan), 0.5).iat[0, 0]           # no debt tag, assets known
    assert not screen_pass(f(debt_to_assets=np.nan, assets=np.nan), 0.5).iat[0, 0]
    assert not screen_pass(f(revenue_yoy=-0.01), 0.5).iat[0, 0]
    assert not screen_pass(f(net_income_ttm=-1.0), 0.5).iat[0, 0]
    assert not screen_pass(f(net_income_yoy=np.nan), 0.5).iat[0, 0]
    assert not screen_pass(f(gross_profitability=np.nan), 0.5).iat[0, 0]  # financials


def test_scaled_selection_tranches_and_buffer():
    idx = pd.date_range("2020-01-31", periods=5, freq="ME")
    s = pd.DataFrame([[3, 2, 1, np.nan]] * 2 + [[1, 2, 3, np.nan], [np.nan, 2, 3, 4], [np.nan, 2, 3, 4]],
                     index=idx, columns=list("abcd"), dtype=float)
    w, m = scaled_selection(s, n_names=2, exit_rank=3, tranches=3)
    assert np.allclose(w.iloc[0], [1 / 6, 1 / 6, 0, 0])
    assert np.allclose(w.iloc[1], [2 / 6, 2 / 6, 0, 0])
    assert np.allclose(w.iloc[2], [3 / 6, 3 / 6, 0, 0])                    # a is rank 3: kept by the buffer
    assert np.allclose(w.iloc[3], [0, 0.5, 0, 1 / 6])                      # a ineligible → out; d (top) at 1/3
    assert m.iloc[4].tolist() == [0, 5, 0, 2]


def test_strategy_weights_trend_gate_cash_and_no_lookahead():
    p = _panels()
    f = _fund(p)
    s = RoniMethod(n_names=4, begin="2016-11-30")
    w = s.weights(p, f)
    assert (w.loc[: "2016-11-29"].abs().sum(axis=1) == 0).all()           # nothing before begin
    first = w.loc["2016-12-01"]
    assert np.isclose(first.drop("BIL").sum(), 4 * (1 / 3) / 4)           # first tranche only
    assert np.isclose(first.sum(), 1.0)                                    # rest in BIL
    assert (w.drop(columns="BIL") <= 0.10 + 1e-12).all().all()            # RiskManager cap (1/4 > 10%)
    last = w.iloc[-1].drop("BIL")
    up = above_sma(p.close).iloc[-1]
    assert (last[last > 0].index.map(lambda c: up[c])).all()               # only names above their SMA
    nt = RoniMethod(n_names=4, begin="2016-11-30", use_trend=False).weights(p, f).iloc[-1].drop("BIL")
    assert set(nt[nt > 0].index) == {"S0", "S1", "S2", "S3"}               # pure GP order without the gate

    def cut(fund, d):
        return {k: v.loc[:d] for k, v in fund.items()}
    check_no_lookahead(s, p, fundamentals=f, truncate_fundamentals=cut)


def test_insider_boost_moves_rank():
    p = _panels()
    f = _fund(p)
    f["insider_net"].loc[:, "S6"] = 1.0
    nt = dict(n_names=3, begin="2016-11-30", use_trend=False)
    w0 = RoniMethod(**nt, use_insider=False).weights(p, f).iloc[-1]
    w1 = RoniMethod(**nt, insider_boost=0.5).weights(p, f).iloc[-1]
    assert w0["S6"] == 0 and w1["S6"] > 0


def test_insider_net_panel_counts_buyers_minus_sellers():
    t = pd.DataFrame({
        "issuer_cik": [1, 1, 1, 1, 1],
        "owner_cik": [10, 11, 12, 12, 13],
        "code": ["P", "P", "S", "S", "S"],
        "plan_10b5_1": [False, False, False, False, True],
        "filing_date": pd.to_datetime(["2020-01-10", "2020-01-20", "2020-01-15", "2020-01-16", "2020-01-17"]),
    })
    dates = pd.DatetimeIndex(["2020-01-15", "2020-01-31", "2020-06-30"])
    out = insider_net_panel(t, {"X": [1], "Y": [2]}, dates)
    assert out["X"].tolist() == [1.0, 1.0, 0.0]                            # lag 1 day; plan sale ignored
    assert (out["Y"] == 0).all()


def test_roni_fundamental_panels_maps_ciks():
    dates = pd.DatetimeIndex(["2020-01-31", "2020-02-28"])
    idx = pd.MultiIndex.from_product([dates, [7]], names=["date", "ticker"])
    fund = pd.DataFrame({"debt_to_assets": [0.1, 0.2], "assets": [1.0, 1.0], "revenue_ttm": [1, 2],
                         "revenue_yoy": [0.1, 0.1], "net_income_ttm": [1, 1], "net_income_yoy": [0.0, 0.1]},
                        index=idx)
    out = roni_fundamental_panels(fund, dates, {"A": 7, "B": 8})
    assert out["debt_to_assets"]["A"].tolist() == [0.1, 0.2]
    assert out["revenue_ttm"]["B"].isna().all()
