"""Offline tests for data/longhist.py (long pre-2016 history) and backtest/periods.py (PRE_DEV).

Synthetic Yahoo-chart / FRED payloads stand in for the network (no real vendor data in the repo)."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import periods
from alpha_bot.backtest.research import HoldoutViolation, load_trials
from alpha_bot.data import longhist as lh
from alpha_bot.strategies.signal import check_no_lookahead

NY = "America/New_York"


def chart(dates, close, divs=None, nav=False, symbol="X"):
    """A Yahoo `chart.result[0]` payload: bars stamped 09:30 New York, dividends at the ex-date open."""
    dates = pd.DatetimeIndex(dates)
    ts = [int(t.timestamp()) for t in (dates + pd.Timedelta(hours=9, minutes=30)).tz_localize(NY)]
    close = np.asarray(close, float)
    opn = close if nav else close * 0.999
    q = {"open": list(opn), "high": list(np.maximum(opn, close) * (1 if nav else 1.002)),
         "low": list(np.minimum(opn, close) * (1 if nav else 0.998)), "close": list(close),
         "volume": [0 if nav else 1_000_000] * len(close)}
    ev = {}
    for d, amt in (divs or {}).items():
        t = int((pd.Timestamp(d) + pd.Timedelta(hours=9, minutes=30)).tz_localize(NY).timestamp())
        ev[str(t)] = {"amount": amt, "date": t}
    return {"meta": {"symbol": symbol, "exchangeTimezoneName": NY}, "timestamp": ts,
            "events": {"dividends": ev} if ev else {}, "indicators": {"quote": [q], "adjclose": [{}]}}


class FakeDownloader:
    def __init__(self, charts: dict, fred: dict | None = None):
        self.charts, self.fred_data = charts, fred or {}
        self.calls: list[str] = []

    def yahoo(self, symbol):
        self.calls.append(symbol)
        return self.charts[symbol]

    def fred(self, series):
        self.calls.append(f"fred:{series}")
        return self.fred_data[series]


@pytest.fixture
def market():
    """SPY-like ETF 2010-06 → 2023-03 (crosses into the holdout), a NAV proxy from 2005, a T-bill series."""
    rng = np.random.default_rng(1)
    etf_d = pd.bdate_range("2010-06-01", "2023-03-31")
    etf_c = 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(etf_d)))
    divs = {etf_d[i]: round(float(etf_c[i - 1]) * 0.005, 4) for i in range(60, len(etf_d), 63)}
    prx_d = pd.bdate_range("2005-01-03", "2023-03-31")
    prx_c = 20 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(prx_d)))
    tb_d = pd.bdate_range("1990-01-01", "2023-03-31")
    dtb3 = pd.Series(5.0, index=tb_d, name="DTB3")
    return {"SPY": chart(etf_d, etf_c, divs, symbol="SPY"), "VFINX": chart(prx_d, prx_c, nav=True, symbol="VFINX"),
            "AGG": chart(etf_d[100:], etf_c[100:] / 3, symbol="AGG")}, {"DTB3": dtb3}, divs


@pytest.fixture
def load(tmp_path, market):
    charts, fred, _ = market
    dl = FakeDownloader(charts, fred)

    def _load(syms, start=None, end=None, **kw):
        return lh.load_long_history(syms, start, end, cache_dir=tmp_path, downloader=dl, **kw)
    _load.dl = dl
    _load.tmp = tmp_path
    return _load


# ------------------------------------------------------------------ holdout lock
@pytest.mark.parametrize("end", ["2023-01-01", "2023-06-30", pd.Timestamp("2024-01-02")])
def test_refuses_holdout_end(load, end):
    with pytest.raises(HoldoutViolation):
        load(["SPY"], end=end)
    with pytest.raises(HoldoutViolation):
        lh.long_panels(["SPY"], end=end, cache_dir=load.tmp, downloader=load.dl)


def test_default_end_strips_holdout_rows(load):
    out = load(["SPY", "CASH"])            # raw payloads run to 2023-03
    for df in out.values():
        assert df.index.max() <= pd.Timestamp("2022-12-31")
    p = lh.long_panels(["SPY", "CASH"], cache_dir=load.tmp, downloader=load.dl)
    assert p.index.max() <= pd.Timestamp("2022-12-31")
    assert p.benchmark.index.max() <= pd.Timestamp("2022-12-31")


def test_allow_holdout_is_explicit(load):
    out = load(["SPY"], end="2023-03-31", allow_holdout=True)
    assert out["SPY"].index.max() > pd.Timestamp("2023-01-01")


def test_holdout_violation_is_the_research_class():
    assert lh.HoldoutViolation is HoldoutViolation


# ------------------------------------------------------------------ adjustment
def test_total_return_adjustment(load, market):
    _, _, divs = market
    raw, _ = lh.parse_yahoo(market[0]["SPY"])
    adj = load(["SPY"], end="2019-12-31")["SPY"]
    assert list(adj.columns) == ["open", "high", "low", "close", "volume"]
    # last close equals the actual price, and nothing after `end` leaks in
    assert adj["close"].iloc[-1] == pytest.approx(raw["close"].loc[:"2019-12-31"].iloc[-1])
    # multiplicative (Yahoo/CRSP-factor) method: ex-date return = P_ex / (P_prev − D) − 1
    ex, amt = next((d, a) for d, a in divs.items() if d.year == 2015)
    rc = raw["close"]
    prev = rc.loc[:ex - pd.Timedelta(days=1)].iloc[-1]
    assert adj["close"].pct_change().loc[ex] == pytest.approx(rc.loc[ex] / (prev - amt) - 1, rel=1e-9)
    # non-ex-date returns unchanged; OHLC scaled by the same factor
    day = rc.index[rc.index.get_loc(ex) + 5]
    assert adj["close"].pct_change().loc[day] == pytest.approx(rc.pct_change().loc[day], rel=1e-9)
    assert (adj["open"] / adj["close"]).loc[day] == pytest.approx((raw["open"] / raw["close"]).loc[day])
    assert (adj["volume"] == raw["volume"].loc[adj.index]).all()


def test_returns_independent_of_end(load):
    """Truncating at an earlier end changes the series only by a constant scale (point-in-time)."""
    a = load(["SPY"], end="2016-06-30")["SPY"]["close"]
    b = load(["SPY"], end="2022-12-31")["SPY"]["close"].loc[a.index]
    ratio = b / a
    assert ratio.max() / ratio.min() - 1 < 1e-12
    pd.testing.assert_series_equal(a.pct_change(), b.pct_change(), check_names=False)


def test_start_slices(load):
    df = load(["SPY"], start="2014-01-01", end="2014-12-31")["SPY"]
    assert df.index.min() >= pd.Timestamp("2014-01-01") and df.index.max() <= pd.Timestamp("2014-12-31")


def test_clean_ohlc_bounds():
    b = pd.DataFrame({"open": [10, np.nan, 11], "high": [9, 12, 11], "low": [11, 10, 0], "close": [10.5, 11, 11],
                      "volume": [1, np.nan, 3]}, index=pd.bdate_range("2000-01-03", periods=3), dtype=float)
    c = lh.clean_ohlc(b)
    assert (c["high"] >= c[["open", "close"]].max(axis=1)).all()
    assert (c["low"] <= c[["open", "close"]].min(axis=1)).all()
    assert c.loc[c.index[1], "open"] == 11 and c["volume"].iloc[1] == 0


def test_repair_misdated_distribution():
    d = pd.bdate_range("1992-11-02", "1993-01-29")
    c = pd.Series(10.0 + 0.001 * np.arange(len(d)), index=d)
    true_ex, rec = pd.Timestamp("1992-12-11"), pd.Timestamp("1992-12-31")
    c[c.index >= true_ex] -= 0.6                      # 6% NAV drop on the real ex-date
    divs = pd.Series({rec: 0.6})
    fixed, moved = lh.repair_dividend_dates(c, divs)
    assert list(fixed.index) == [true_ex] and moved[0][:2] == ("1992-12-31", "1992-12-11")
    # a correctly dated one is left alone; so is a small one
    assert lh.repair_dividend_dates(c, pd.Series({true_ex: 0.6}))[1] == []
    assert lh.repair_dividend_dates(c, pd.Series({rec: 0.05}))[1] == []
    adj = c * lh.dividend_factors(c, fixed)
    assert adj.pct_change().abs().max() < 0.01


def test_repair_skips_volatile_windows():
    rng = np.random.default_rng(3)
    d = pd.bdate_range("2008-10-01", "2009-01-30")
    c = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.03, len(d))), index=d)
    assert lh.repair_dividend_dates(c, pd.Series({pd.Timestamp("2008-12-30"): 0.03 * c.loc["2008-12-29"]}))[1] == []


# ------------------------------------------------------------------ cash, splice, cache, panels
def test_cash_index_accrues_previous_yield():
    d = pd.DatetimeIndex(["2000-01-03", "2000-01-04", "2000-01-07"])
    cash = lh.cash_index(pd.Series([5.0, 6.0, 7.0], index=d), pd.Timestamp("2000-12-31"))
    bey = lambda y: 365 * y / (360 - 91 * y)  # noqa: E731
    assert cash["close"].iloc[0] == 100
    assert cash["close"].iloc[1] == pytest.approx(100 * (1 + bey(0.05) / 365))
    assert cash["close"].iloc[2] / cash["close"].iloc[1] == pytest.approx(1 + bey(0.06) * 3 / 365)
    assert (cash["open"] == cash["close"]).all() and (cash["volume"] == 0).all()


def test_cash_index_annual_growth(load):
    c = load(["CASH"], start="2000-01-01", end="2000-12-31")["CASH"]["close"]
    growth = c.iloc[-1] / c.iloc[0] - 1
    assert 0.049 < growth < 0.053   # 5% discount ≈ 5.1% bond-equivalent


def test_splice_with_proxy(load, market):
    out = load(["SPY"], end="2015-12-31", extend=True)["SPY"]
    plain = load(["SPY"], end="2015-12-31")["SPY"]
    assert out.index[0] == pd.Timestamp("2005-01-03")
    assert out.attrs["spliced"] == {"proxy": "VFINX", "etf_start": "2010-06-01"}
    pd.testing.assert_frame_equal(out.loc[plain.index], plain, check_freq=False)
    proxy = lh.total_return_bars(*lh.parse_yahoo(market[0]["VFINX"]), pd.Timestamp("2015-12-31"))
    pre = out.loc[:"2010-05-28"]
    assert (pre["open"] == pre["close"]).all()
    joined = pd.concat([out["close"], proxy["close"]], axis=1).loc[:"2010-06-01"].pct_change().dropna()
    np.testing.assert_allclose(joined.iloc[:, 0], joined.iloc[:, 1], rtol=1e-9)


def test_cache_avoids_second_download(load):
    load(["SPY", "CASH"])
    n = len(load.dl.calls)
    load(["SPY", "CASH"], end="2015-12-31")
    assert len(load.dl.calls) == n
    assert any(p.name == "yahoo_SPY.pkl" for p in Path(load.tmp).iterdir())


def test_long_panels_alignment(load):
    p = lh.long_panels(["SPY", "AGG", "CASH"], start="2010-01-01", end="2015-12-31",
                       cache_dir=load.tmp, downloader=load.dl)
    assert p.symbols == ["SPY", "AGG", "CASH"]
    assert p.close["SPY"].notna().all()                       # SPY defines the calendar here
    assert p.close["AGG"].iloc[:100].isna().all() and p.close["AGG"].iloc[100:].notna().all()
    assert p.close["CASH"].notna().all()
    assert p.benchmark is not None and p.benchmark.index.equals(p.index)
    assert p.meta["first_bar"]["AGG"] == str(p.close["AGG"].first_valid_index().date())


# ------------------------------------------------------------------ PRE_DEV
def test_predev_constant():
    assert periods.PRE_DEV[1] == pd.Timestamp("2015-12-31")
    assert periods.PRE_DEV[0] < pd.Timestamp("2000-01-01")
    assert periods.PREDEV_KIND == "robustness_predev"


def _checks_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "longhist_checks.py"
    spec = importlib.util.spec_from_file_location("longhist_checks", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_predev_logs_and_clips(load, tmp_path):
    p = lh.long_panels(["SPY", "CASH"], end="2022-12-31", cache_dir=load.tmp, downloader=load.dl)
    mod = _checks_module()
    reg = tmp_path / "trials.csv"
    run = periods.run_predev(mod.FaberSMA(), p, registry=reg, notes="test")
    assert run.equity.index.max() <= periods.PRE_DEV[1]
    t = load_trials(reg)
    assert list(t["kind"]) == ["robustness_predev"] and t["strategy"].iloc[0] == "faber_sma_10m"
    assert math.isfinite(run.metrics.sharpe)
    with pytest.raises(ValueError):
        periods.run_predev(mod.FaberSMA(), p, registry=reg, slippage_bps=1.0)


def test_faber_point_in_time(load):
    p = lh.long_panels(["SPY", "CASH"], end="2015-12-31", cache_dir=load.tmp, downloader=load.dl)
    mod = _checks_module()
    check_no_lookahead(mod.FaberSMA(), p)
    w = mod.FaberSMA().weights(p)
    dec = w.index[w.abs().sum(axis=1) > 0]
    assert np.allclose(w.loc[dec].sum(axis=1), 1.0)
