"""scripts/measure_3fps_expiry.py: the zero-trade 3rd-Friday measurement (draft_20261227_3fps_spy.md §8)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("measure_3fps_expiry", ROOT / "scripts" / "measure_3fps_expiry.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_expiry_sessions_third_friday_or_the_session_before_a_holiday():
    M = _mod()
    s = pd.bdate_range("2019-01-01", "2019-06-30")
    s = s[s != pd.Timestamp("2019-04-19")]                       # Good Friday 2019 = April's 3rd Friday
    ev = M.expiry_sessions(s)
    assert list(ev.strftime("%Y-%m-%d")) == ["2019-01-18", "2019-02-15", "2019-03-15", "2019-04-18", "2019-05-17",
                                             "2019-06-21"]


def test_measure_legs_and_groups_on_planted_returns():
    M = _mod()
    idx = pd.bdate_range("2016-01-04", "2016-12-30")
    ev = M.expiry_sessions(idx)
    close = pd.Series(100.0, index=idx)
    opn = pd.Series(100.0, index=idx)
    opn[ev] = 100.1                                              # +10 bp overnight, −10 bp open→close on E only
    r = M.measure(pd.DataFrame({"open": opn, "close": close}))
    assert r["n_events"] == 12 and r["events"] == []
    assert r["overnight"]["expiry"]["mean_bps"] == pytest.approx(10.0)
    assert r["open_to_close"]["expiry"]["mean_bps"] == pytest.approx(-1e4 * 0.1 / 100.1)
    assert r["open_to_close"]["other_fridays"]["mean_bps"] == 0.0
    fridays = int((idx.day_of_week == 4).sum())
    assert r["overnight"]["other_fridays"]["n"] == fridays - 12
    assert r["open_to_close"]["other_days"]["n"] == len(idx) - fridays
    assert r["open_to_close"]["quarterly"]["n"] == 4 and r["open_to_close"]["off_quarter"]["n"] == 8
    assert np.isfinite(r["open_to_close"]["expiry_minus_other_fridays"]["diff_bps"])


def test_measure_refuses_holdout_rows():
    M = _mod()
    idx = pd.bdate_range("2022-12-01", "2023-01-06")
    with pytest.raises(ValueError, match="holdout"):
        M.measure(pd.DataFrame({"open": 1.0, "close": 1.0}, index=idx))
