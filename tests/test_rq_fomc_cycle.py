"""FOMC-CYCLE (research/prereg/fomc-cycle.md): synthetic panels only (a 2016-2017 business-day calendar)."""
import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.fomc_dates import cycle_week, even_week
from alpha_bot.strategies.rq_fomc_cycle import FomcCycleEvenWeeks
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def spy_panels(start="2016-01-04", n=480, seed=3, calendar=True):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
    cash = 100 * np.exp(np.cumsum(np.full(n, 0.0001)))
    frames = {}
    for s, x in (("SPY", c), ("CASH", cash)):
        frames[s] = pd.DataFrame({"open": x, "high": x, "low": x, "close": x, "volume": 1e6}, index=idx)
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in
                     ("open", "high", "low", "close", "volume")}, benchmark=frames["SPY"],
                  meta={"calendar": idx} if calendar else {})


def test_defaults_and_registered():
    s = get_signal_strategy("fomc_cycle_even")()
    assert isinstance(s, FomcCycleEvenWeeks) and s.params == {"cash_symbol": "CASH"}
    assert s.rebalance == "daily"


def test_targets_follow_next_session_week():
    p = spy_panels()
    w = FomcCycleEvenWeeks().weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= 0).all() and np.allclose(w.sum(axis=1), 1.0)
    assert set(np.unique(w["SPY"])) <= {0.0, 1.0}
    ev = even_week(p.index)
    for i in range(len(p.index) - 1):
        assert w["SPY"].iloc[i] == float(ev.iloc[i + 1]), p.index[i]
    assert w["SPY"].iloc[-1] == float(ev.iloc[-1])           # no t+1: keeps its own week
    # switches happen exactly one row before a week boundary
    wk = cycle_week(p.index)
    flips = np.flatnonzero(np.diff(w["SPY"].to_numpy()) != 0) + 1
    for f in flips:
        assert wk.iloc[f + 1] != wk.iloc[f] or np.isnan(wk.iloc[f]), p.index[f]


def test_2016_has_eight_week0_blocks():
    p = spy_panels(start="2015-12-01", n=300)               # calendar starts before the 2015-12-16 meeting
    wk = cycle_week(p.index)
    w0 = ((wk == 0) & (p.index.year == 2016)).to_numpy()
    starts = np.flatnonzero(w0 & ~np.r_[False, w0[:-1]])
    assert len(starts) == 8
    first = p.index[starts[0]]
    assert first == pd.Timestamp("2016-01-26")              # session before the 2016-01-27 meeting
    assert all(np.sum(w0[s:s + 6]) == 5 for s in starts)    # days -1..+3


def test_calendar_fallback_matches_index():
    a = FomcCycleEvenWeeks().weights(spy_panels())
    b = FomcCycleEvenWeeks().weights(spy_panels(calendar=False))
    pd.testing.assert_frame_equal(a, b)


def test_no_lookahead():
    check_no_lookahead(FomcCycleEvenWeeks(), spy_panels(), n_dates=8)


def test_future_bar_never_changes_earlier_weight():
    p = spy_panels()
    base = FomcCycleEvenWeeks().weights(p)
    q = spy_panels()
    for f in ("open", "high", "low", "close"):
        getattr(q, f).iloc[-50:, 0] *= 3.0
    alt = FomcCycleEvenWeeks().weights(q)
    pd.testing.assert_frame_equal(base.iloc[:-50], alt.iloc[:-50])
