"""Offline tests for LAB-TME `tlt_month_end` (research/prereg/lab_tme_tlt_month_end.md): the exposure
schedule, CLS→CLS returns and costs through `run_auction`, the VUSTX accrued-income fix, and a synthetic
smoke run of the runner (no real data, nothing logged)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.intraday import AuctionPrices, run_auction
from alpha_bot.data import longhist
from alpha_bot.strategies.intraday import AUCTION_STRATEGIES, month_position, tlt_month_end


def daily(start: str = "2021-01-04", end: str = "2021-06-30", seed: int = 0) -> pd.DataFrame:
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx))))
    o = c * np.exp(rng.normal(0, 0.004, len(idx)))
    return pd.DataFrame({"open": o, "close": c, "volume": 1.0}, index=idx)


def test_registered_and_schedule_is_last_k_sessions():
    assert AUCTION_STRATEGIES["tlt_month_end"] is tlt_month_end
    s = daily().index
    x = tlt_month_end(s, hold_sessions=3)
    pos = month_position(s)
    assert (x.loc[pos["from_end"] == 3, "day"] == 0).all() and (x.loc[pos["from_end"] == 3, "night"] == 1).all()
    assert (x.loc[pos["from_end"] == 0, "day"] == 1).all() and (x.loc[pos["from_end"] == 0, "night"] == 0).all()
    assert (x.loc[pos["from_end"] > 3].to_numpy() == 0).all()
    assert x["night"].sum() == 3 * 6 and x["day"].sum() == 3 * 6


def test_returns_are_close_to_close_with_one_cost_per_side():
    d = daily()
    px = AuctionPrices.from_daily(d)
    res = run_auction(px, tlt_month_end(d.index, hold_sessions=3), cost_bps=2.5)
    pos = month_position(d.index)
    t = res.trades
    assert len(t) == 6 and set(t["entry_at"]) == {"close"} and set(t["exit_at"]) == {"close"}
    for r in t.itertuples():
        assert pos.loc[r.session, "from_end"] == 3 and pos.loc[r.exit_session, "from_end"] == 0
        gross = d["close"].loc[r.exit_session] / d["close"].loc[r.session] - 1
        assert r.gross_return == pytest.approx(gross, rel=1e-10)
        assert r.net_return == pytest.approx((1 + gross) * (1 - 2.5e-4) ** 2 - 1, rel=1e-10)
    # equity compounds exactly the trade nets (flat otherwise, idle cash at 0)
    assert res.equity.iloc[-1] / res.equity.iloc[0] == pytest.approx(float(np.prod(1 + t["net_return"])), rel=1e-10)


def test_schedule_uses_no_prices_and_skips_short_months():
    s = pd.bdate_range("2021-01-27", "2021-03-31")      # January has 3 sessions here: skipped at k = 3
    x = tlt_month_end(s, hold_sessions=3)
    assert (x.loc[:"2021-01-31"].to_numpy() == 0).all() and x.loc["2021-02"].to_numpy().sum() == 6
    with pytest.raises(ValueError):
        tlt_month_end(s, hold_sessions=0)


def _fund(n_months: int = 6, income: float = 0.005, gains_on: str | None = None):
    idx = pd.bdate_range("2001-01-02", periods=21 * n_months + 5)
    nav = pd.Series(10.0, index=idx)
    divs = {}
    for _m, g in pd.Series(idx, index=idx).groupby(idx.to_period("M")):
        divs[g.index[-1]] = income * 10.0                 # paid on the month's last session, NAV doesn't drop
    if gains_on is not None:
        d = pd.Timestamp(gains_on)
        nav.loc[nav.index >= d] -= 0.5                     # 5% capital-gains distribution: NAV drops
        divs[d] = divs.get(d, 0.0) + 0.5
    bars = pd.DataFrame({"open": nav, "high": nav, "low": nav, "close": nav, "volume": 0.0})
    return bars, pd.Series(divs).sort_index()


def test_accrued_income_has_no_month_end_jump():
    bars, divs = _fund()
    std = longhist.total_return_bars(bars, divs, bars.index[-1])["close"].pct_change().dropna()
    fixed = longhist.accrued_income_close(bars, divs, bars.index[-1]).pct_change().dropna()
    last = pd.Series(bars.index, index=bars.index).groupby(bars.index.to_period("M")).max().to_numpy()
    assert std.loc[std.index.isin(last[:-1])].min() > 0.004               # the bug: a month of income on day T
    assert fixed.max() < 0.001                                            # the fix: income spread daily
    assert fixed.loc[fixed.index.isin(last[1:-1])].max() < 0.001
    # total income is preserved except the first month (no prior rate yet) and the partial last month
    tot_std, tot_fix = (1 + std).prod() - 1, (1 + fixed).prod() - 1
    assert tot_std - 0.011 < tot_fix < tot_std - 0.004


def test_accrued_income_uses_only_the_previous_distribution():
    bars, divs = _fund(income=0.004)
    cut = bars.index[60]
    full = longhist.accrued_income_close(bars, divs, bars.index[-1]).pct_change()
    part = longhist.accrued_income_close(bars, divs.loc[:cut], cut).pct_change()
    pd.testing.assert_series_equal(full.loc[:cut], part, check_names=False)


def test_capital_gains_still_use_the_ex_date_factor():
    bars, divs = _fund(gains_on="2001-03-15")
    fixed = longhist.accrued_income_close(bars, divs, bars.index[-1]).pct_change().dropna()
    assert abs(fixed.loc["2001-03-15"]) < 0.001       # NAV drop offset by the distribution


def _runner():
    path = Path(__file__).resolve().parents[1] / "scripts" / "explore_tlt_month_end.py"
    spec = importlib.util.spec_from_file_location("explore_tlt_month_end", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_runner_smoke_on_synthetic_data(monkeypatch, tmp_path):
    mod = _runner()
    dev = {s: daily("2016-01-04", "2022-12-30", seed=i) for i, s in enumerate(("TLT", "SPY"))}
    longh = {s: daily("1993-01-04", "2015-12-31", seed=i + 5) for i, s in enumerate(("TLT", "SPY"))}

    class FakeCache:
        def __init__(self, *a, **k):
            pass

        def yahoo(self, sym):
            b = daily("1992-06-01", "2015-12-31", seed=9)
            return b.assign(high=b["close"], low=b["close"]), pd.Series(dtype=float)

    logged = []
    monkeypatch.setattr(mod, "load_daily_auction_bars", lambda s: dev[s])
    monkeypatch.setattr(mod.longhist, "load_long_history", lambda syms, end=None: {s: longh[s] for s in syms})
    monkeypatch.setattr(mod.longhist, "_Cache", FakeCache)
    monkeypatch.setattr(mod.riskfree, "tbill_returns", lambda idx, download=False: pd.Series(1e-4, index=idx))
    monkeypatch.setattr(mod, "trial_stats", lambda *a, **k: (10, 1e-3))
    monkeypatch.setattr(mod, "log_trial", lambda row, returns=None: logged.append(row) or {"returns_hash": "x"})
    out = tmp_path / "o.json"
    monkeypatch.setattr(sys, "argv", ["x", "--out", str(out)])
    mod.main()
    j = json.loads(out.read_text())
    assert j["rows"] == 9 and not logged                      # 9 rows prepared (§10), none logged without --log
    ids = [r["id"] for r in j["dev"]] + [r["id"] for r in j["predev"]]
    assert len(set(ids)) == 9
    k3 = j["dev"][0]
    assert k3["n_trades"] == 84 and k3["start"] == "2016-01-04"
    tb = next(r for r in j["dev"] if r["id"] == "TME-k3-tbill")
    assert tb["cagr"] > k3["cagr"]                             # T-bill accrual on flat days only adds
    monkeypatch.setattr(sys, "argv", ["x", "--log"])
    mod.main()
    assert len(logged) == 9 and {r["kind"] for r in logged} == {"exploration", "stress", "robustness_predev"}
