"""Offline tests for LV-1 `lowvol_top500` and SRS-1 `sector_rs_rotation` (explorations, 2026-11)."""
import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.explore_lowvol import LowVolTop500, min_obs_for, trailing_vol_score
from alpha_bot.strategies.explore_sector_rs import SECTORS, SectorRSRotation
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

FIELDS = ("open", "high", "low", "close", "volume")


def _panels(closes: pd.DataFrame, universe: pd.DataFrame | None = None, bench: str | None = None) -> Panels:
    o = closes * 1.001
    fr = {"open": o, "high": np.maximum(o, closes), "low": np.minimum(o, closes), "close": closes,
          "volume": closes * 0 + 1e6}
    b = None
    if bench:
        b = pd.DataFrame({f: fr[f][bench] for f in FIELDS})
    return Panels(**fr, universe=universe, benchmark=b, meta={"calendar": closes.index})


def stock_panels(n=700, k=40, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-02", periods=n)
    vols = np.linspace(0.005, 0.04, k)
    rets = rng.normal(0.0003, 1.0, (n, k)) * vols
    closes = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=[f"S{i}" for i in range(k)])
    closes.iloc[:300, 5] = np.nan                       # late listing
    closes.iloc[500:, 7] = np.nan                       # delisting
    uni = closes.notna()
    uni.iloc[:, 3] = False                              # never a member
    return _panels(closes, uni)


def test_lowvol_registered_and_min_obs():
    assert get_signal_strategy("lowvol_top500") is LowVolTop500
    assert (min_obs_for(252), min_obs_for(189), min_obs_for(315)) == (200, 150, 250)


def test_trailing_vol_score_needs_min_obs_and_is_negative_std():
    idx = pd.bdate_range("2020-01-01", periods=30)
    c = pd.DataFrame({"a": 100 * np.cumprod(np.r_[1, np.full(29, 1.01)])}, index=idx)
    s = trailing_vol_score(c, 10, 8)
    assert s["a"].iloc[:8].isna().all() and np.isfinite(s["a"].iloc[8])
    assert abs(s["a"].iloc[-1]) < 1e-12                 # constant return → zero vol


def test_lowvol_picks_calmest_members_with_buffer():
    p = stock_panels()
    w = LowVolTop500(lookback=252, top_n=10, exit_rank=15).weights(p)
    held = w.iloc[-1][w.iloc[-1] > 0]
    assert len(held) == 10 and np.allclose(held, 0.1)
    assert "S3" not in held.index                       # non-member never held
    calm = {f"S{i}" for i in range(0, 16)}
    assert set(held.index) <= calm                      # lowest-vol names (buffer allows ranks ≤ 15)
    assert (w.sum(axis=1).iloc[-50:] - 1).abs().max() < 1e-12
    assert (w.iloc[:200].abs().sum(axis=1) == 0).all()  # no signal before 200 returns


def test_lowvol_no_lookahead():
    p = stock_panels()
    check_no_lookahead(LowVolTop500(lookback=189, top_n=8, exit_rank=12), p)


def sector_panels(n=600, seed=5, xlk_drift=0.002, spy_crash_at=None):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-04", periods=n)
    cols = {}
    for j, s in enumerate(SECTORS):
        drift = 0.0001 * j + (xlk_drift if s == "XLK" else 0.0)
        cols[s] = 100 * np.exp(np.cumsum(rng.normal(drift, 0.005, n)))
    spy = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.005, n)))
    if spy_crash_at is not None:
        spy[spy_crash_at:] *= 0.5
    cols["SPY"] = spy
    cols["CASH"] = 100 * np.exp(np.cumsum(np.full(n, 0.00005)))
    closes = pd.DataFrame(cols, index=idx)
    return _panels(closes, bench="SPY")


def test_sector_registered_and_top_k_selection():
    assert get_signal_strategy("sector_rs_rotation") is SectorRSRotation
    p = sector_panels()
    w = SectorRSRotation().weights(p)
    last = w.iloc[-1]
    assert np.isclose(last.sum(), 1.0) and np.isclose(last["XLK"], 1 / 3)
    assert (last > 0).sum() == 3 and last["CASH"] == 0 and last["SPY"] == 0
    assert (w.iloc[:209].abs().sum(axis=1) == 0).all()   # filter warm-up: nothing held


def test_sector_filter_goes_to_cash_and_ex_xlk():
    p = sector_panels(spy_crash_at=550)
    w = SectorRSRotation().weights(p)
    assert np.isclose(w.iloc[-1]["CASH"], 1.0) and w.iloc[-1].drop("CASH").abs().sum() == 0
    ex = SectorRSRotation(sectors=tuple(s for s in SECTORS if s != "XLK")).weights(sector_panels())
    assert ex["XLK"].abs().sum() == 0 and np.isclose(ex.iloc[-1].sum(), 1.0)


def test_sector_no_lookahead():
    check_no_lookahead(SectorRSRotation(lookback=95, top_k=2, filter_window=158), sector_panels(spy_crash_at=450))
