"""Excess-of-T-bill Sharpe: risk-free helper, metrics, registry column + byte-preserving migration,
backfill, holdout/report/digest plumbing."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import research
from alpha_bot.backtest import validation as V
from alpha_bot.data import riskfree
from alpha_bot.execution.report import risk_adjusted_line
from alpha_bot.monitor.digest import risk_section
from alpha_bot.reports.metrics import compute_metrics, format_report, risk_adjusted_summary, sharpe_ratio


def _equity(rets, start="2016-01-04"):
    idx = pd.bdate_range(start, periods=len(rets) + 1)
    return pd.Series(100.0 * np.cumprod(np.r_[1.0, 1 + np.asarray(rets)]), index=idx)


# ------------------------------------------------------------------ metrics
def test_known_answer_excess_sharpe():
    # r = [1%, -0.5%, 2%, 0%], rf = [2, 1, 2, 1] bp → r − rf = [.0098, −.0051, .0198, −.0001]
    # mean .0061, sample std .011034189…, × √252 → 8.77585977…  (rf = 0 Sharpe: 8.94900809…)
    eq = _equity([0.01, -0.005, 0.02, 0.0])
    rf = pd.Series([0.0002, 0.0001, 0.0002, 0.0001], index=eq.index[1:])
    m = compute_metrics(eq, rf=rf)
    assert m.sharpe_excess == pytest.approx(8.775859777438873, rel=1e-9)
    assert m.sharpe == pytest.approx(8.949008088202394, rel=1e-9)
    assert sharpe_ratio(eq.pct_change().dropna(), rf) == pytest.approx(m.sharpe_excess)
    # a constant per-period rf only shifts the mean
    r = eq.pct_change().dropna()
    assert compute_metrics(eq, rf=0.0001).sharpe_excess == pytest.approx(
        (r.mean() - 0.0001) / r.std() * math.sqrt(252))


def test_rf_none_leaves_existing_fields_unchanged():
    rng = np.random.default_rng(1)
    eq, b = _equity(rng.normal(4e-4, 0.01, 300)), _equity(rng.normal(3e-4, 0.012, 300))
    rf = pd.Series(1.5e-4, index=eq.index[1:])
    m0, m1 = compute_metrics(eq, b), compute_metrics(eq, b, rf=rf)
    assert m0.sharpe_excess is None and m0.alpha_excess is None
    for f in ("total_return", "cagr", "volatility", "sharpe", "max_drawdown", "alpha", "beta"):
        assert getattr(m0, f) == getattr(m1, f)
    assert m1.sharpe_excess < m1.sharpe


def test_alpha_excess_is_zero_for_beta_plus_cash_book():
    # half SPY, half T-bills: rf = 0 alpha credits the T-bill interest, excess alpha doesn't
    rng = np.random.default_rng(2)
    rf_d = 2e-4
    br = rng.normal(5e-4, 0.01, 500)
    b, eq = _equity(br), _equity(0.5 * br + 0.5 * rf_d)
    m = compute_metrics(eq, b, rf=rf_d)
    assert m.alpha == pytest.approx(0.5 * rf_d * 252, rel=1e-6)
    assert m.alpha_excess == pytest.approx(0.0, abs=1e-10)
    assert m.beta == pytest.approx(0.5)


def test_rf_alignment_rejects_wrong_window():
    eq = _equity([0.01] * 50)
    with pytest.raises(ValueError, match="misses"):
        compute_metrics(eq, rf=pd.Series(1e-4, index=pd.bdate_range("2000-01-03", periods=50)))


def test_format_report_shows_both_conventions():
    eq, b = _equity([0.01, -0.005, 0.02, 0.0]), _equity([0.0, 0.01, -0.01, 0.005])
    rf = pd.Series(1e-4, index=eq.index[1:])
    txt = format_report("s", compute_metrics(eq, b, rf=rf), "SPY", compute_metrics(b, rf=rf))
    assert "Sharpe xT-bill" in txt and "after counting the interest cash earns" in txt
    assert "n/a (no T-bill" in format_report("s", compute_metrics(eq), "SPY", compute_metrics(b))


# ------------------------------------------------------------------ risk-free series
def test_rf_from_levels_alignment():
    lv = pd.Series([100.0, 101.0, 102.01, 103.0301], index=pd.to_datetime(
        ["2020-01-01", "2020-01-02", "2020-01-06", "2020-01-07"]))
    idx = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-08"])
    out = riskfree.rf_from_levels(lv, idx)
    assert out.iloc[0] == pytest.approx(0.01)        # accrual since the previous level
    assert out.iloc[1] == pytest.approx(0.0)         # no new level: forward-filled
    assert out.iloc[2] == pytest.approx(0.01)
    assert math.isnan(out.iloc[3])                   # past the last level: not extrapolated


class _FakeFred:
    def __init__(self, s):
        self.s = s

    def fred(self, series):
        return self.s

    def yahoo(self, symbol):   # pragma: no cover - not used
        raise AssertionError


def test_tbill_returns_from_dtb3(tmp_path):
    idx = pd.bdate_range("2015-01-01", "2015-03-31")
    dtb3 = pd.Series(5.0, index=pd.bdate_range("2014-12-01", "2015-03-31"))
    rf = riskfree.tbill_returns(idx[5:], cache_dir=tmp_path, downloader=_FakeFred(dtb3))
    bey = 365 * 0.05 / (360 - 91 * 0.05)
    assert rf.loc["2015-01-12"] == pytest.approx(bey * 3 / 365)       # Fri → Mon: 3 calendar days
    assert rf.loc["2015-01-13"] == pytest.approx(bey / 365)
    assert riskfree.tbill_returns(idx, cache_dir=tmp_path / "empty") is None   # cache only, no download


def test_recent_tbill_returns_sources(tmp_path):
    idx = pd.bdate_range("2024-01-02", periods=30)
    dtb3 = pd.Series(4.0, index=pd.bdate_range("2023-12-01", idx[-3]))   # 2-day publication lag
    rf, src = riskfree.recent_tbill_returns(idx, dtb3=dtb3)
    assert src == "FRED DTB3" and rf.notna().all() and rf.iloc[-1] > 0
    bil = pd.Series(np.linspace(90, 91, 40), index=pd.bdate_range("2023-12-20", periods=40))
    rf2, src2 = riskfree.recent_tbill_returns(idx, dtb3=pd.Series(dtype=float), bil_close=bil)
    assert src2 == "BIL total return" and rf2.notna().all()
    assert riskfree.recent_tbill_returns(idx, dtb3=pd.Series(dtype=float)) == (None, "none")


def test_load_recent_dtb3_uses_fetchers_and_cache(tmp_path):
    s = pd.Series([4.0, 4.1], index=pd.to_datetime(["2024-01-02", "2024-01-03"]))

    def boom():
        raise RuntimeError("down")
    got = riskfree.load_recent_dtb3(cache_dir=tmp_path, fetchers=[boom, lambda: s])
    pd.testing.assert_series_equal(got, s)
    again = riskfree.load_recent_dtb3(cache_dir=tmp_path, fetchers=[boom])   # fresh cache
    pd.testing.assert_series_equal(again, s)


# ------------------------------------------------------------------ registry
def _row(strategy, sharpe):
    return {"strategy": strategy, "kind": "dev", "params": {"a": 1, "b": "x,y"}, "sharpe": sharpe,
            "period_start": "2016-01-04", "period_end": "2016-03-14", "n_obs": 50, "slippage_bps": 5.0,
            "notes": 'comma, "quoted" note'}


def test_registry_migration_preserves_old_rows_byte_identical(tmp_path):
    reg = tmp_path / "trials.csv"
    old_fields = research.TRIAL_FIELDS[:research.TRIAL_FIELDS.index("sharpe_excess")]
    for i in range(3):
        research.log_trial({**_row(f"s{i}", 0.1 * i), "cagr": 0.12345, "alpha": None}, reg)
    # rewrite the file as the old schema would have (header without the new column)
    recs = research._read_records(reg)
    research._write_records(reg, [old_fields] + [x[:len(old_fields)] for x in recs[1:]])
    before = reg.read_bytes()
    research.log_trial(_row("new", 0.9), reg)
    after = reg.read_bytes()
    old_lines, new_lines = before.split(b"\r\n"), after.split(b"\r\n")
    assert new_lines[0] == old_lines[0] + b",sharpe_excess"
    for o, n in zip(old_lines[1:-1], new_lines[1:4], strict=True):
        assert n == o + b","                   # only an empty trailing cell added
    t = research.load_trials(reg)
    assert list(t.columns) == research.TRIAL_FIELDS and len(t) == 4


def test_backfill_fills_only_rows_with_saved_returns(tmp_path):
    reg = tmp_path / "trials.csv"
    idx = pd.bdate_range("2016-01-04", periods=60)
    rng = np.random.default_rng(3)
    rets = pd.DataFrame({"ret": rng.normal(5e-4, 0.01, 60), "bench": rng.normal(4e-4, 0.01, 60)}, index=idx)
    research.log_trial(_row("no_returns", 0.3), reg)
    row = research.log_trial(_row("with_returns", 0.5), reg, returns=rets)
    before = research._read_records(reg)
    stats = V.backfill_sharpe_excess(reg, rf_for=lambda ix: pd.Series(1e-4, index=ix))
    assert stats["filled"] == 1 and stats["with_returns"] == 1
    after = research._read_records(reg)
    j = after[0].index("sharpe_excess")
    assert after[1] == before[1] and after[2][j] == str(round(sharpe_ratio(rets["ret"], 1e-4), 4))
    assert [c for k, c in enumerate(after[2]) if k != j] == [c for k, c in enumerate(before[2]) if k != j]
    assert row["returns_hash"] in after[2]
    assert V.backfill_sharpe_excess(reg, rf_for=lambda ix: pd.Series(1e-4, index=ix))["filled"] == 0


def test_summarize_reports_tbill_sharpe_separately_from_spy_excess():
    idx = pd.bdate_range("2016-01-04", periods=100)
    rng = np.random.default_rng(4)
    r, b = pd.Series(rng.normal(5e-4, 0.01, 100), index=idx), pd.Series(rng.normal(4e-4, 0.01, 100), index=idx)
    rf = pd.Series(1e-4, index=idx)
    s = V.summarize({"strategy": "x", "sharpe": 0.5, "n_obs": 100}, returns=r, bench=b, rf=rf)
    assert s["sharpe_excess_tbill"] == pytest.approx(sharpe_ratio(r, rf))
    assert s["bench_sharpe_excess_tbill"] == pytest.approx(sharpe_ratio(b, rf))
    assert s["sharpe_excess"] == pytest.approx(sharpe_ratio(r - b))       # vs SPY, unchanged meaning
    assert "after counting the interest cash earns" in V.format_summary(
        {"strategy": "x", "sharpe": 0.5, "n_obs": 100}, returns=r, bench=b, rf=rf)


def test_resolve_rf_prefers_panel_cash():
    idx = pd.bdate_range("2016-01-04", periods=10)
    from alpha_bot.backtest.vector import FIELDS, Panels
    cash = pd.Series(100 * 1.0001 ** np.arange(10), index=idx)
    fr = {f: pd.DataFrame({"CASH": cash if f != "volume" else 0.0}, index=idx) for f in FIELDS}
    rf = research.resolve_rf("auto", Panels(**fr), idx[1:])
    assert rf.to_numpy() == pytest.approx(np.full(9, 1e-4))
    assert research.resolve_rf(None, None, idx) is None


def test_resolve_rf_ignores_a_stock_named_cash(monkeypatch):
    """Audit 2026-11 bug: the top-2000 v2 universe holds a real stock with ticker CASH (Pathward /
    Meta Financial). `resolve_rf("auto")` took it for the longhist T-bill index, so the "risk-free"
    rate became the stock's ~26%/yr return (SM-1 rerun row: sharpe_excess −0.28 instead of 0.59).
    Only a T-bill index (volume 0, open = close every day) may be used as rf; otherwise fall back."""
    from alpha_bot.backtest.vector import FIELDS, Panels
    idx = pd.bdate_range("2016-01-04", periods=60)
    rng = np.random.default_rng(0)
    close = pd.Series(20 * np.cumprod(1 + rng.normal(0.002, 0.02, 60)), index=idx)
    stock = {"open": close.shift(1).fillna(20.0), "high": close * 1.01, "low": close * 0.99, "close": close,
             "volume": pd.Series(1e6, index=idx)}
    fr = {f: pd.DataFrame({"CASH": stock[f], "AAA": close}) for f in FIELDS}
    dtb3 = pd.Series(1e-4, index=idx)
    monkeypatch.setattr(riskfree, "tbill_returns", lambda index, download=False: dtb3.reindex(index))
    rf = research.resolve_rf("auto", Panels(**fr), idx[1:])
    assert rf.to_numpy() == pytest.approx(np.full(59, 1e-4))     # the T-bill path, not the stock's returns


# ------------------------------------------------------------------ reports
def test_paper_report_and_digest_plain_english():
    eq = _equity(np.r_[[0.002, -0.001] * 15], start="2024-01-02")
    spy = _equity(np.r_[[0.003, -0.002] * 15], start="2024-01-02")
    rf = pd.Series(1.6e-4, index=eq.index)
    ra = risk_adjusted_summary(eq, spy, rf, rf_source="FRED DTB3")
    assert ra["days"] == 30 and ra["sharpe_excess"] < ra["sharpe"]
    line = risk_adjusted_line(ra)
    assert "after T-bills" in line and "FRED DTB3" in line
    assert "n/a" in risk_adjusted_line(risk_adjusted_summary(eq.iloc[:5], spy))
    txt = "\n".join(risk_section(eq, spy, rf))
    assert "return per unit of risk, after counting the interest cash earns" in txt
    assert "about 4.0% a year" in txt
    assert "Not enough history" in "\n".join(risk_section(eq.iloc[:5], spy, rf))
    assert "Not available" in "\n".join(risk_section(eq, spy, None))
