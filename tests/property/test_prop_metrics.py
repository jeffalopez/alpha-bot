"""Property tests for `reports/metrics.py`, the Sharpe statistics, DEV clipping and the holdout lock
(`backtest/research.py`, `backtest/holdout.py`)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.backtest import holdout, research
from alpha_bot.backtest.research import (
    DEV,
    HoldoutViolation,
    clip_to_dev,
    deflated_sharpe,
    expected_max_sharpe,
    per_year_metrics,
    probabilistic_sharpe,
    sharpe_per_period,
)
from alpha_bot.backtest.vector import Panels
from alpha_bot.reports.metrics import compute_metrics, max_drawdown


@st.composite
def equity_curves(draw, min_len=2, max_len=300):
    n = draw(st.integers(min_len, max_len))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    vol = draw(st.sampled_from([0.0, 1e-4, 0.01, 0.05, 0.3]))
    # vol = 0 means a flat curve (exactly zero returns). A noise-free *constant non-zero* return is
    # degenerate: its std is float noise (~1e-18) and Sharpe explodes; see ISSUES.md (known limits).
    drift = draw(st.floats(-0.01, 0.01)) if vol > 0 else 0.0
    r = np.clip(rng.normal(drift, vol, n - 1), -0.95, 5)
    if draw(st.booleans()):
        r[draw(st.integers(0, n - 2))] = draw(st.sampled_from([-0.99, -0.5, 1.0]))
    eq = draw(st.floats(1.0, 1e7)) * np.cumprod(np.r_[1.0, 1 + r])
    return pd.Series(eq, index=pd.bdate_range("2016-01-04", periods=n))


# ------------------------------------------------------------------ metrics
@given(eq=equity_curves())
def test_max_drawdown_in_unit_interval(eq):
    dd = max_drawdown(eq)
    assert -1.0 <= dd <= 0.0
    m = compute_metrics(eq)
    assert m.max_drawdown == dd
    assert all(math.isfinite(x) for x in (m.total_return, m.sharpe, m.max_drawdown))
    assert math.isfinite(m.volatility) or len(eq) == 2      # one return: volatility undefined (NaN)
    assert not m.volatility < 0 and m.total_return >= -1


@given(eq=equity_curves(min_len=3), c=st.floats(1e-3, 1e6))
def test_metrics_invariant_to_equity_multiplier(eq, c):
    a, b = compute_metrics(eq), compute_metrics(eq * c)
    for x, y in [(a.sharpe, b.sharpe), (a.volatility, b.volatility), (a.total_return, b.total_return),
                 (a.cagr, b.cagr), (a.max_drawdown, b.max_drawdown)]:
        assert y == pytest.approx(x, rel=1e-6, abs=1e-9)


@given(eq=equity_curves(min_len=5))
def test_beta_of_self_is_one_and_alpha_zero(eq):
    assume(eq.pct_change().dropna().var() > 1e-12)
    m = compute_metrics(eq, eq)
    assert m.beta == pytest.approx(1.0, rel=1e-9) and m.alpha == pytest.approx(0.0, abs=1e-9)


@given(eq=equity_curves(min_len=3, max_len=800))
def test_per_year_drawdowns_bounded(eq):
    py = per_year_metrics(eq, eq)
    assert ((py["max_drawdown"] >= -1) & (py["max_drawdown"] <= 0)).all()
    assert py["excess"].abs().max() < 1e-9


# ------------------------------------------------------------------ PSR / DSR
sr_realistic = st.floats(-0.5, 0.5)                 # per-period (daily) Sharpe; |0.5| ≈ 8 annualized
skews = st.floats(-2.0, 2.0)
kurts = st.floats(1.5, 20.0)


@given(sr=st.floats(-5, 5), n=st.integers(-1, 10_000), skew=st.floats(-10, 10), kurt=st.floats(0, 100),
       bench=st.floats(-1, 1))
def test_psr_is_a_probability_or_nan(sr, n, skew, kurt, bench):
    p = probabilistic_sharpe(sr, n, skew, kurt, bench)
    assert math.isnan(p) or 0.0 <= p <= 1.0
    if n < 2:
        assert math.isnan(p)


@given(sr=sr_realistic, d=st.floats(0, 0.5), n=st.integers(2, 5000), skew=skews, kurt=kurts,
       bench=st.floats(-0.2, 0.2))
def test_psr_monotone_in_sr(sr, d, n, skew, kurt, bench):
    """On the realistic domain (|SR| ≤ 0.5 per period, |skew| ≤ 2) PSR is non-decreasing in SR.
    (The Bailey-López de Prado formula itself bends back for extreme SR·skew, e.g. SR = −5 per period;
    such values never come out of a real return series.)"""
    hi = min(sr + d, 0.5)
    a = probabilistic_sharpe(sr, n, skew, kurt, bench)
    b = probabilistic_sharpe(hi, n, skew, kurt, bench)
    assume(not (math.isnan(a) or math.isnan(b)))
    assert b >= a - 1e-12


@given(sr=sr_realistic, n=st.integers(2, 5000), trials=st.integers(0, 10_000), var=st.floats(0, 0.05),
       skew=skews, kurt=kurts)
def test_dsr_never_exceeds_psr(sr, n, trials, var, skew, kurt):
    psr = probabilistic_sharpe(sr, n, skew, kurt)
    dsr = deflated_sharpe(sr, n, trials, var, skew, kurt)
    assume(not math.isnan(psr))
    assert dsr <= psr + 1e-12


@given(n=st.integers(0, 10_000), dn=st.integers(0, 10_000), var=st.floats(0, 1), dv=st.floats(0, 1))
def test_expected_max_sharpe_grows_with_trials_and_variance(n, dn, var, dv):
    e = expected_max_sharpe(n, var)
    assert e >= 0
    assert expected_max_sharpe(n + dn, var) >= e - 1e-12
    assert expected_max_sharpe(n, var + dv) >= e - 1e-12


@given(eq=equity_curves(min_len=4), c=st.floats(1e-3, 1e3))
def test_sharpe_per_period_scale_invariant(eq, c):
    r = eq.pct_change().dropna()
    assume(r.std() > 1e-12)
    assert sharpe_per_period(r * c) == pytest.approx(sharpe_per_period(r), rel=1e-9, abs=1e-12)


# ------------------------------------------------------------------ DEV clipping never leaks the holdout
@st.composite
def date_indexes(draw, max_len=30):
    n = draw(st.integers(1, max_len))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    base = pd.Timestamp("2022-11-15")
    days = np.sort(rng.integers(0, 120, n)) if draw(st.booleans()) else rng.integers(0, 120, n)
    idx = pd.DatetimeIndex(base + pd.to_timedelta(days, unit="D"))
    if draw(st.booleans()):           # make sure the exact DEV-end label is present (worst case for slicing)
        idx = idx.insert(int(rng.integers(0, len(idx) + 1)), DEV[1])
    if draw(st.booleans()):           # intraday stamps
        idx = idx + pd.to_timedelta(rng.integers(0, 24 * 60, len(idx)), unit="min")
    return idx


@st.composite
def fundamentals_objs(draw):
    kind = draw(st.sampled_from(["indexed", "series", "long", "long_tz", "dict"]))
    idx = draw(date_indexes())
    if kind == "indexed":
        return pd.DataFrame({"x": np.arange(len(idx))}, index=idx)
    if kind == "series":
        return pd.Series(np.arange(len(idx)), index=idx)
    col = draw(st.sampled_from(["accepted", "acceptance_datetime", "filed", "filing_date", "available_date", "date"]))
    ts = pd.Series(idx)
    if kind == "long_tz":
        ts = ts.dt.tz_localize("America/New_York", nonexistent="shift_forward", ambiguous="NaT").dt.tz_convert("UTC")
    if draw(st.booleans()):
        ts = ts.astype(str)
    long = pd.DataFrame({col: ts, "v": np.arange(len(idx))})
    if kind == "dict":
        return {"a": long, "b": pd.DataFrame({"x": 1.0}, index=idx)}
    return long


def _max_date(obj) -> pd.Timestamp | None:
    if isinstance(obj, dict):
        ds = [d for d in (_max_date(v) for v in obj.values()) if d is not None]
        return max(ds) if ds else None
    if isinstance(obj.index, pd.DatetimeIndex):
        return obj.index.max() if len(obj) else None
    for col in ("accepted", "acceptance_datetime", "filed", "filing_date", "available_date", "date"):
        if col in obj.columns:
            ts = pd.to_datetime(obj[col])
            if ts.dt.tz is not None:
                ts = ts.dt.tz_convert("America/New_York").dt.tz_localize(None)
            return ts.max() if len(ts) else None
    return None


LAST_DEV_INSTANT = DEV[1] + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)


@given(fund=fundamentals_objs())
def test_dev_clipping_never_leaks_a_holdout_date(fund):
    try:
        _, out = clip_to_dev(_tiny_panels(), fund)
    except (HoldoutViolation, TypeError, KeyError):
        return                             # refusing is fine; leaking is not
    d = _max_date(out)
    assert d is None or pd.isna(d) or d <= LAST_DEV_INSTANT


@given(idx=date_indexes(), end_offset=st.integers(-400, 400))
def test_panel_clipping_never_leaks_and_late_ends_refuse(idx, end_offset):
    p = _panels_on(idx)
    end = DEV[1] + pd.Timedelta(days=end_offset)
    if end > DEV[1]:
        with pytest.raises(HoldoutViolation):
            clip_to_dev(p, None, end)
        return
    try:
        cut, _ = clip_to_dev(p, None, end)
    except (HoldoutViolation, KeyError):
        return
    for frame in (cut.open, cut.close, cut.volume, cut.universe, cut.benchmark):
        assert len(frame) == 0 or frame.index.max() <= end


def _panels_on(idx: pd.DatetimeIndex) -> Panels:
    f = pd.DataFrame({"A": np.arange(len(idx), dtype=float) + 1}, index=idx)
    return Panels(open=f, high=f, low=f, close=f, volume=f, universe=f > 0,
                  benchmark=f.rename(columns={"A": "close"}))


def _tiny_panels() -> Panels:
    return _panels_on(pd.bdate_range("2022-12-01", "2022-12-30"))


# ------------------------------------------------------------------ holdout lock
class _Boom:
    name = "boom"
    params: dict = {}
    rebalance = "monthly"

    def weights(self, *a, **k):
        raise AssertionError("strategy evaluated without confirmation")


@given(slip=st.floats(0, 100), flag=st.just(False))
def test_holdout_runner_refuses_without_flag(tmp_path_factory, slip, flag):
    log = tmp_path_factory.mktemp("h") / "holdout_log.csv"
    with pytest.raises(holdout.HoldoutNotConfirmed):
        holdout.run_holdout(_Boom(), _tiny_panels(), confirm=flag, slippage_bps=slip, log_path=log)
    assert not log.exists()


@pytest.mark.parametrize("argv", [["--strategy", "momentum_12_1"],
                                  ["--strategy", "momentum_12_1", "--params", '{"top_n": 5}', "--band", "0.01"]])
def test_holdout_cli_refuses_without_flag_and_never_loads_data(argv, monkeypatch, tmp_path):
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_DIR", str(tmp_path))

    def no_data(*a, **k):
        raise AssertionError("holdout data loaded without confirmation")
    monkeypatch.setattr(holdout, "load_research_panels", no_data)
    with pytest.raises(SystemExit) as e:
        holdout.main(argv)
    assert e.value.code == 2
    assert not (tmp_path / "holdout_log.csv").exists()


@given(slip=st.floats(-10, 4.999))
def test_dev_and_intraday_runners_refuse_slippage_below_floor(slip):
    from alpha_bot.backtest.intraday import MIN_COST_BPS, MinutePanel, run_intraday
    with pytest.raises(ValueError):
        research.run_dev(_Boom(), _tiny_panels(), slippage_bps=slip, log=False)
    if slip < MIN_COST_BPS:
        with pytest.raises(ValueError):
            run_intraday(MinutePanel.__new__(MinutePanel), pd.DataFrame(), cost_bps=slip)
