import numpy as np
import pandas as pd

from alpha_bot.backtest.bear_episodes import (
    Episode,
    corrections,
    date_episodes,
    episode_metrics,
    equity_exposure,
    window_drawdown,
)


def path(points: list[float], n: int = 10) -> pd.Series:
    """Piecewise-linear level through `points`, n steps per segment, business-day index."""
    v = np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(points[:-1], points[1:], strict=True)]
                       + [np.array([points[-1]])])
    return pd.Series(v, index=pd.bdate_range("2000-01-03", periods=len(v)))


def test_bear_dating_peak_trough_and_threshold():
    s = path([100, 120, 90, 115, 130, 110, 140])     # −25% bear, then a −15.4% dip
    bears = date_episodes(s, 0.20)
    assert len(bears) == 1
    b = bears[0]
    assert s.loc[b.peak] == 120 and s.loc[b.trough] == 90
    assert abs(b.depth + 0.25) < 1e-12 and not b.open
    corr = corrections(s)
    assert len(corr) == 1 and s.loc[corr[0].peak] == 130 and s.loc[corr[0].trough] == 110


def test_open_bear_kept_and_unconfirmed_trough_at_end_dropped():
    assert date_episodes(path([100, 70]), 0.20) == []          # trough is the last day
    e = date_episodes(path([100, 70, 75]), 0.20)
    assert len(e) == 1 and e[0].open


def test_corrections_inside_a_bear_are_excluded():
    s = path([100, 85, 95, 70, 100])                 # 10% legs inside one −30% bear
    assert corrections(s) == []


def test_dating_uses_no_future_beyond_the_rule():
    s = path([100, 120, 90, 115, 130, 110, 140])
    full = date_episodes(s, 0.20)[0]
    cut = date_episodes(s.loc[: full.trough + pd.Timedelta(days=30)], 0.20)[0]
    assert cut.peak == full.peak and cut.trough == full.trough


def test_episode_metrics_ratio_lag_and_recovery():
    mkt = path([100, 120, 90, 120, 130])
    book = path([100, 110, 99, 105, 112])
    ep = Episode(mkt.index[10], mkt.index[20], -0.25)
    expo = pd.Series(1.0, index=mkt.index)
    expo.iloc[14:] = 0.4
    m = episode_metrics(book, mkt, ep, horizon=10, exposure=expo)
    assert abs(m["mkt_dd"] + 0.25) < 1e-12
    assert abs(m["dd_ratio"] - 0.1 / 0.25) < 1e-12
    assert m["lag"] == 4 and m["exposure_at_peak"] == 1.0 and m["min_exposure"] == 0.4
    assert abs(m["recovery_participation"] - (105 / 99 - 1) / (120 / 90 - 1)) < 1e-12


def test_window_drawdown_and_exposure():
    eq = pd.Series([1.0, 1.2, 0.9, 1.3], index=pd.bdate_range("2001-01-01", periods=4))
    assert abs(window_drawdown(eq, eq.index[0], eq.index[-1]) + 0.25) < 1e-12
    w = pd.DataFrame({"SPY": [0.5, 0.2], "UPRO": [0.1, 0.1], "TLT": [0.4, 0.7]})
    assert np.allclose(equity_exposure(w, {"SPY": 1, "UPRO": 3, "EFA": 1}), [0.8, 0.5])
