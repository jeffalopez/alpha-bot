"""scripts/long_history_near_misses.py: the pure helpers, on synthetic data (no network, no cache)."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "long_history_near_misses.py"


@pytest.fixture(scope="module")
def lh():
    spec = importlib.util.spec_from_file_location("lh_near_miss_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    yield mod
    sys.modules.pop(spec.name, None)


def test_clip_end_refuses_holdout(lh):
    s = pd.Series(1.0, index=pd.date_range("2022-12-28", "2023-01-05"))
    assert lh.clip_end(s).index.max() <= pd.Timestamp("2022-12-31")
    assert lh.clip_end(s, "2030-01-01").index.max() <= pd.Timestamp("2022-12-31")


def test_monthly_compounding(lh):
    idx = pd.bdate_range("2000-01-03", "2000-03-31")
    r = pd.Series(0.001, index=idx)
    m = lh.monthly_from_daily(r)
    jan = idx[idx.month == 1]
    assert m.iloc[0] == pytest.approx(1.001 ** len(jan) - 1)
    eq = 100 * (1 + r).cumprod()
    me = lh.monthly_from_equity(eq)
    assert me.iloc[0] == pytest.approx(eq[jan].iloc[-1] / eq.iloc[0] - 1)   # first month from the first value
    assert me.iloc[1] == pytest.approx(m.iloc[1])


def test_era_bps(lh):
    idx = pd.DatetimeIndex(["1950-01-31", "1975-06-30", "1998-01-31", "2010-01-31"])
    assert lh.era_bps(idx).tolist() == [100.0, 75.0, 50.0, 37.0]


def test_tmb_exposure_and_costs(lh):
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("1990-01-01", periods=600)
    hi = pd.Series(rng.normal(0.0005, 0.02, len(idx)), index=idx)      # ≈ 32% vol → e ≈ 0.63 < 1
    rf = pd.Series(0.0001, index=idx)
    net, e = lh.tmb_daily(hi, rf, target_vol=0.20, vol_window=126, bps=0.0, internal_turnover=0.0)
    gross, _ = lh.tmb_daily(hi, rf, target_vol=0.20, vol_window=126, bps=10.0, internal_turnover=7.3)
    held = e.dropna()
    assert 0.4 < held.mean() < 0.9 and held.max() <= 1.0
    # exposure decided at a month-end applies from the next session only (no look-ahead)
    vol = hi.rolling(126, min_periods=101).std() * math.sqrt(252)
    month_ends = hi.groupby(hi.index.to_period("M")).apply(lambda s: s.index[-1]).to_numpy()
    for d in month_ends[6:10]:
        nxt = idx[idx.get_loc(d) + 1]
        assert e.loc[nxt] == pytest.approx(min(1.0, 0.20 / vol.loc[d]))
        assert e.loc[d] != pytest.approx(min(1.0, 0.20 / vol.loc[d])) or e.loc[d] == e.loc[nxt]
    x = (net - gross).loc[held.index[1:]]
    exp = held.diff().abs().fillna(0) * 10e-4 + held * 7.3 / 252 * 10e-4
    assert np.allclose(x.to_numpy(), exp.loc[x.index].to_numpy(), atol=1e-12)
    to = lh.tmb_turnover(e, idx[0], idx[-1], internal_turnover=7.3)
    assert to > 7.3 * 0.4


def test_mstats_basic(lh):
    idx = pd.date_range("1960-01-31", periods=120, freq="ME")
    rng = np.random.default_rng(3)
    b = pd.Series(rng.normal(0.008, 0.04, len(idx)), index=idx)
    r = b + 0.002 + rng.normal(0, 0.01, len(idx))
    rf = pd.Series(0.003, index=idx)
    m = lh.mstats(r, b, rf, turnover=1.0, bps_in=10.0)
    assert m["n_months"] == 120
    assert m["ann_excess"] == pytest.approx(float((r - b).mean() * 12))
    assert m["cagr"] > m["bench_cagr"]
    assert m["max_dd"] <= 0 and m["bench_max_dd"] <= 0
    assert len(m["thirds_excess"]) == 3
    assert m["te"] == pytest.approx(float((r - b).std() * math.sqrt(12)))
    with pytest.raises(ValueError):
        lh.mstats(r, b.iloc[:-1], rf, 1.0, 10.0)
