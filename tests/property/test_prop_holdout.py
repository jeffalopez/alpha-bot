"""Property tests for the holdout lock (`backtest/research.py` clipping, `backtest/holdout.py` refusals).

Invariants (CLAUDE.md §6):
- whatever the row order, time of day, or timezone, nothing dated after the DEV end survives `clip_to_dev`,
  and a frame that says when each row became public loses every row published after the DEV end, even if
  the row's own index date is inside DEV (a Q4-2022 10-K filed in February 2023);
- every refusal (no confirmation flag, slippage < 5 bps) happens before a look is counted or logged.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.backtest import holdout, research

END = research.DEV[1]
stamps = st.datetimes(pd.Timestamp("2021-06-01").to_pydatetime(), pd.Timestamp("2023-09-30").to_pydatetime())


@given(st.lists(stamps, min_size=1, max_size=30), st.integers(0, 2**31 - 1))
def test_dated_index_never_leaks_past_dev(ts, seed):
    idx = pd.DatetimeIndex(ts)
    order = np.random.default_rng(seed).permutation(len(idx))       # unsorted, possibly duplicated
    s = pd.Series(np.arange(len(idx)), index=idx[order])
    out = research._clip_obj({"x": s, "y": s.to_frame("v")}, END)
    for v in out.values():
        assert (v.index <= END).all()
        assert len(v) == int((idx <= END).sum())


@given(st.lists(st.tuples(stamps, stamps), min_size=1, max_size=30), st.booleans(),
       st.sampled_from(["filed", "accepted", "available_date", "filing_date"]))
def test_rows_published_after_dev_are_removed_even_with_a_dev_index(rows, tz, col):
    period = pd.DatetimeIndex([p for p, _ in rows])
    pub = pd.Series([f for _, f in rows])
    if tz:
        pub = pub.dt.tz_localize("UTC")
    df = pd.DataFrame({col: pub.to_numpy(), "v": 1.0}, index=period)
    out = research._clip_obj(df, END)
    assert (out.index <= END).all()
    avail = research._available(out[col])
    assert (avail < END + pd.Timedelta(days=1)).all(), "a row filed after the DEV end reached DEV research"
    # long (undated-index) frames follow the same rule
    out2 = research._clip_obj(df.reset_index(drop=True), END)
    assert (research._available(out2[col]) < END + pd.Timedelta(days=1)).all()


def test_q4_10k_filed_in_the_holdout_is_hidden():
    df = pd.DataFrame({"filed": pd.to_datetime(["2022-11-01", "2023-02-15"]), "eps": [1.0, 2.0]},
                      index=pd.to_datetime(["2022-09-30", "2022-12-31"]))
    out = research._clip_obj(df, END)
    assert list(out["eps"]) == [1.0]
    # UTC acceptance late on the last DEV day (still 31 Dec in New York) is kept
    df2 = pd.DataFrame({"accepted": pd.to_datetime(["2023-01-01 03:00"]).tz_localize("UTC"), "eps": [1.0]},
                       index=pd.to_datetime(["2022-12-31"]))
    assert len(research._clip_obj(df2, END)) == 1


def test_unclippable_objects_fail_loudly():
    with pytest.raises(TypeError):
        research._clip_obj(pd.DataFrame({"v": [1]}), END)
    with pytest.raises(TypeError):
        research._clip_obj([pd.DataFrame({"v": [1]})], END)
    assert research._clip_obj(["AAPL", 320193], END) == ["AAPL", 320193]


@given(st.floats(-10, 4.999))
def test_low_slippage_holdout_is_refused_before_a_look_is_counted(tmp_path_factory, bps):
    log = tmp_path_factory.mktemp("h") / "holdout_log.csv"
    with pytest.raises(ValueError):
        holdout.run_holdout(object(), None, confirm=True, slippage_bps=bps, log_path=log)
    with pytest.raises(holdout.HoldoutNotConfirmed):
        holdout.run_holdout(object(), None, confirm=False, slippage_bps=5.0, log_path=log)
    assert not log.exists() and holdout.prior_looks(log) == 0
