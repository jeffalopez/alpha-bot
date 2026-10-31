"""Offline tests for minute data handling, the intraday backtester and intraday strategies."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.intraday import MinutePanel, bench_equity, evaluate, run_intraday
from alpha_bot.backtest.research import HoldoutViolation as ResearchHoldout
from alpha_bot.data.minute import HoldoutViolation, MinuteBars, calendar_frame, regular_session, session_grid
from alpha_bot.strategies.intraday import gao_signal, gao_trades, noise_area_trades, noise_bands, noise_sigma

NY = "America/New_York"


def make_calendar(days: list[str], half_days: tuple[str, ...] = ()) -> pd.DataFrame:
    return calendar_frame([{"date": d, "open": "09:30", "close": "13:00" if d in half_days else "16:00"}
                           for d in days])


def utc_bars(days: list[str], seed: int = 0, start="04:00", end="20:00") -> pd.DataFrame:
    """Extended-hours minute bars (04:00–20:00 New York) with UTC timestamps, like Alpaca returns."""
    rng = np.random.default_rng(seed)
    idx = pd.DatetimeIndex([])
    for d in days:
        idx = idx.append(pd.date_range(f"{d} {start}", f"{d} {end}", freq="1min", inclusive="left", tz=NY))
    idx = idx.tz_convert("UTC")
    px = 100 * np.exp(np.cumsum(rng.normal(0, 4e-4, len(idx))))
    o = np.r_[px[0], px[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, px) * 1.0001, "low": np.minimum(o, px) * 0.9999,
                         "close": px, "volume": rng.integers(100, 1000, len(idx)).astype(float),
                         "trade_count": 10.0, "vwap": (o + px) / 2}, index=idx)


def make_panel(n_days: int = 40, seed: int = 0, half_days: tuple[str, ...] = ()) -> tuple[MinutePanel, pd.DataFrame]:
    days = [str(d.date()) for d in pd.bdate_range("2021-02-01", periods=n_days)]
    cal = make_calendar(days, half_days)
    grid = session_grid(utc_bars(days, seed, start="09:30", end="16:00"), cal)
    return MinutePanel.from_grid(grid, "TEST"), cal


def flat_panel(prices_by_day: dict[str, tuple[float, float]], half_days=()) -> MinutePanel:
    """Each session: constant price `p_open` until minute 359, then `p_late` (normal day)."""
    days = list(prices_by_day)
    cal = make_calendar(days, half_days)
    rows = []
    for d in days:
        o, c = cal.loc[d, "open"], cal.loc[d, "close"]
        ts = pd.date_range(o, c - pd.Timedelta(minutes=1), freq="1min")
        p_open, p_late = prices_by_day[d]
        px = np.where(np.arange(len(ts)) < len(ts) - 30, p_open, p_late)
        rows.append(pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": 100.0,
                                  "trade_count": 1.0, "vwap": px}, index=ts))
    return MinutePanel.from_grid(session_grid(pd.concat(rows), cal), "FLAT")


# ===================================================================== data: sessions, DST, half-days
def test_regular_session_handles_dst_and_half_days():
    days = ["2021-03-12", "2021-03-15", "2021-11-26"]   # EST, EDT (DST began 03-14), half-day
    cal = make_calendar(days, half_days=("2021-11-26",))
    reg = regular_session(utc_bars(days), cal)
    counts = reg.groupby("session").size()
    assert counts.to_dict() == {pd.Timestamp("2021-03-12"): 390, pd.Timestamp("2021-03-15"): 390,
                                pd.Timestamp("2021-11-26"): 210}
    first = reg.groupby("session").apply(lambda g: g.index.min())
    last = reg.groupby("session").apply(lambda g: g.index.max())
    assert all(t.strftime("%H:%M") == "09:30" for t in first)
    assert [t.strftime("%H:%M") for t in last] == ["15:59", "15:59", "12:59"]
    # 09:30 New York is 14:30 UTC before the DST switch and 13:30 UTC after it
    assert first.iloc[0].tz_convert("UTC").hour == 14 and first.iloc[1].tz_convert("UTC").hour == 13


def test_session_grid_fills_missing_minutes():
    days = ["2021-03-15"]
    cal = make_calendar(days)
    bars = regular_session(utc_bars(days), cal)
    holed = bars.drop(bars.index[[10, 11, 200]])
    g = session_grid(holed, cal)
    assert len(g) == 390 and list(g["minute"]) == list(range(390))
    assert g["volume"].iloc[10] == 0 and g["close"].iloc[10] == holed["close"].iloc[9]


def test_minute_downloader_refuses_holdout(tmp_path):
    from alpha_bot.config import Settings, TradingMode
    mb = MinuteBars(Settings("k", "s", TradingMode.PAPER), cache_dir=tmp_path, log=None)
    with pytest.raises(HoldoutViolation):
        mb.fetch("SPY", pd.Timestamp("2022-12-01").date(), pd.Timestamp("2023-01-31").date())


def test_panel_refuses_holdout_sessions():
    cal = make_calendar(["2023-01-03"])
    grid = session_grid(utc_bars(["2023-01-03"], start="09:30", end="16:00"), cal)
    with pytest.raises(ResearchHoldout):
        MinutePanel.from_grid(grid)


# ===================================================================== backtester: costs, flat overnight
def test_cost_accounting_long_short_moc_and_intraday_exit():
    p = flat_panel({"2021-03-15": (100.0, 100.0), "2021-03-16": (100.0, 100.0)})
    trades = pd.DataFrame({"session": pd.to_datetime(["2021-03-15", "2021-03-16"]), "entry_minute": [360, 30],
                           "exit_minute": [np.nan, 100], "weight": [1.0, -0.5]})
    res = run_intraday(p, trades, cost_bps=2.0, moc_extra_bps=1.0)
    c, cm = 2e-4, 3e-4
    long_moc = (1 - cm) / (1 + c) - 1
    short_half = 0.5 * (1 - (1 + c) / (1 - c))
    assert res.trades["net_return"].tolist() == pytest.approx([long_moc, short_half])
    assert res.trades["gross_return"].tolist() == pytest.approx([0.0, 0.0])
    assert res.equity.iloc[-1] == pytest.approx(100_000 * (1 + long_moc) * (1 + short_half))
    assert res.total_costs == pytest.approx(100_000 - res.equity.iloc[-1], rel=1e-9)
    stressed = run_intraday(p, trades, cost_bps=4.0)
    assert stressed.trades["net_return"].iloc[0] == pytest.approx((1 - 5e-4) / (1 + 4e-4) - 1)


def test_fills_at_bar_open_not_signal_price():
    p = flat_panel({"2021-03-15": (100.0, 110.0)})    # jumps to 110 at minute 360
    # entering at minute 360 fills at 110 (that bar's open), so the jump isn't captured
    res = run_intraday(p, pd.DataFrame({"session": [pd.Timestamp("2021-03-15")], "entry_minute": [360],
                                        "exit_minute": [np.nan], "weight": [1.0]}))
    assert res.trades["entry_price"].iloc[0] == 110.0 and res.trades["gross_return"].iloc[0] == 0.0


def test_flat_overnight_gap_not_earned():
    # +10% overnight gap each day, flat intraday: a strategy that's always in during the day earns only costs
    p = flat_panel({"2021-03-15": (100.0, 100.0), "2021-03-16": (110.0, 110.0), "2021-03-17": (121.0, 121.0)})
    trades = pd.DataFrame({"session": p.sessions, "entry_minute": 0, "exit_minute": np.nan, "weight": 1.0})
    res = run_intraday(p, trades)
    per_trade = (1 - 3e-4) / (1 + 2e-4) - 1
    assert res.returns.tolist() == pytest.approx([per_trade] * 2)   # first session is the base
    assert len(res.trades) == 3
    assert (res.trades["exit_minute"] == p.n_minutes.to_numpy()).all()   # every trade closed by the end of day
    assert res.equity.iloc[-1] == pytest.approx(100_000 * (1 + per_trade) ** 3)
    # no trades → equity constant despite the gaps
    none = run_intraday(p, trades.iloc[0:0])
    assert (none.equity == 100_000).all()


def test_rejects_leverage_low_costs_and_overlaps():
    p = flat_panel({"2021-03-15": (100.0, 100.0)})
    s = pd.Timestamp("2021-03-15")
    with pytest.raises(ValueError):
        run_intraday(p, pd.DataFrame({"session": [s], "entry_minute": [0], "exit_minute": [np.nan], "weight": [1.5]}))
    with pytest.raises(ValueError):
        run_intraday(p, pd.DataFrame(columns=["session", "entry_minute", "exit_minute", "weight"]), cost_bps=1.0)
    with pytest.raises(ValueError):
        run_intraday(p, pd.DataFrame({"session": [s, s], "entry_minute": [0, 50], "exit_minute": [100, 200],
                                      "weight": [1.0, 1.0]}))
    with pytest.raises(ValueError):   # exit after the session's last bar
        run_intraday(p, pd.DataFrame({"session": [s], "entry_minute": [0], "exit_minute": [391], "weight": [1.0]}))


# ===================================================================== Gao momentum
def test_gao_half_day_entry_and_moc():
    days = {"2021-11-24": (100.0, 100.0), "2021-11-26": (101.0, 102.0)}
    p = flat_panel(days, half_days=("2021-11-26",))
    sig = gao_signal(p)
    assert sig["entry_minute"].tolist() == [360, 180]        # 15:30 and 12:30
    assert sig["r1"].iloc[1] == pytest.approx(0.01)
    tr = gao_trades(p)
    res = run_intraday(p, tr)
    t = res.trades.iloc[0]
    assert t["entry_minute"] == 180 and t["exit_minute"] == 210 and t["exit_price"] == 102.0 and t["moc"]


def test_gao_no_lookahead():
    p, _ = make_panel(45, seed=1)
    base = gao_trades(p, filtered=True).set_index("session")
    k = 30
    for first_min in (30, 360):   # perturb everything from 10:00 (or from 15:30) on day k and every later day
        q = MinutePanel(**{f: getattr(p, f) for f in p.__dataclass_fields__})
        for name in ("open", "high", "low", "close", "vwap"):
            df = getattr(p, name).copy()
            df.iloc[k:, first_min:] *= np.random.default_rng(2).uniform(0.9, 1.1, df.iloc[k:, first_min:].shape)
            setattr(q, name, df)
        if first_min == 30:
            df = q.close.copy()
            df.iloc[k + 1:, :] *= 1.05   # later days are irrelevant for day k
            q.close = df
        alt = gao_trades(q, filtered=True).set_index("session")
        day = p.sessions[k]
        assert (day in base.index) == (day in alt.index)
        if day in base.index:
            assert base.loc[day, "weight"] == alt.loc[day, "weight"]
        earlier = base.index[base.index < day]
        assert alt.loc[earlier, "weight"].equals(base.loc[earlier, "weight"])


# ===================================================================== noise area
def test_noise_sigma_uses_only_prior_days():
    p, _ = make_panel(30, seed=3)
    sig = noise_sigma(p, 14)
    k = 20
    q = MinutePanel(**{f: getattr(p, f) for f in p.__dataclass_fields__})
    q.close = p.close.copy()
    q.close.iloc[k:] *= 1.2
    q.open = p.open.copy()
    q.open.iloc[k:] *= 0.8
    sig2 = noise_sigma(q, 14)
    pd.testing.assert_frame_equal(sig.iloc[: k + 1], sig2.iloc[: k + 1])   # row k = days k-14..k-1 only
    assert not sig.iloc[k + 1].equals(sig2.iloc[k + 1])
    # σ at row k equals the hand-computed mean of the previous 14 sessions
    move = (p.close.div(p.open[0], axis=0) - 1).abs()
    assert sig.iloc[k, 100] == pytest.approx(move.iloc[k - 14:k, 100].mean())
    assert sig.iloc[:10].isna().all().all()   # min_periods: no band until enough history


def test_noise_bands_gap_adjusted():
    p, _ = make_panel(20, seed=4)
    ub, lb = noise_bands(p, 14)
    sig = noise_sigma(p, 14)
    k, m = 16, 61
    o, pc = p.open.iloc[k, 0], p.session_close().iloc[k - 1]
    assert ub.iloc[k, m] == pytest.approx(max(o, pc) * (1 + sig.iloc[k, m - 1]))
    assert lb.iloc[k, m] == pytest.approx(min(o, pc) * (1 - sig.iloc[k, m - 1]))


def test_noise_area_no_lookahead_and_long_only():
    p, _ = make_panel(60, seed=5)
    base = noise_area_trades(p)
    assert len(base) > 0 and (noise_area_trades(p, long_only=True)["weight"] > 0).all()
    k, cut = 45, 240     # perturb day k from 13:30 on, and all later days
    q = MinutePanel(**{f: getattr(p, f) for f in p.__dataclass_fields__})
    rng = np.random.default_rng(6)
    for name in ("open", "high", "low", "close", "vwap", "volume"):
        df = getattr(p, name).copy()
        df.iloc[k, cut:] *= rng.uniform(0.95, 1.05, df.iloc[k, cut:].shape)
        df.iloc[k + 1:] *= rng.uniform(0.95, 1.05, df.iloc[k + 1:].shape)
        setattr(q, name, df)
    alt = noise_area_trades(q)
    day = p.sessions[k]

    def known(t):   # decisions made by `cut` on day k, plus everything before day k
        t = t[(t["session"] < day) | ((t["session"] == day) & (t["entry_minute"] <= cut))].copy()
        late = (t["session"] == day) & ~(t["exit_minute"] <= cut)
        t.loc[late, "exit_minute"] = -1     # exits after `cut` may legitimately differ
        return t.reset_index(drop=True)
    pd.testing.assert_frame_equal(known(base), known(alt))


def test_noise_entries_only_at_check_times_and_flat_by_close():
    p, _ = make_panel(60, seed=7)
    tr = noise_area_trades(p)
    assert set(tr["entry_minute"]) <= set(range(30, 390, 30))
    res = run_intraday(p, tr)
    assert (res.trades["exit_minute"] <= p.n_minutes.loc[res.trades["session"]].to_numpy()).all()


def test_evaluate_logs_to_given_registry(tmp_path):
    p, _ = make_panel(40, seed=8)
    res = run_intraday(p, gao_trades(p), start=p.sessions[21])
    rep = evaluate("intraday_momentum_gao", {"cost_bps": 2.0}, res, bench_equity(p, res.equity.index),
                   registry=tmp_path / "t.csv")
    reg = pd.read_csv(tmp_path / "t.csv")
    assert len(reg) == 1 and reg["kind"].iloc[0] == "dev" and reg["n_obs"].iloc[0] == len(res.returns)
    assert math.isfinite(rep.metrics.sharpe) and -1 <= rep.corr_spy <= 1


def test_vwap_and_price_before_use_only_closed_bars():
    p, _ = make_panel(3, seed=9)
    m = 120
    vw = p.vwap_before()
    exp = (p.vwap.iloc[1, :m] * p.volume.iloc[1, :m]).sum() / p.volume.iloc[1, :m].sum()
    assert vw.iloc[1, m] == pytest.approx(exp)
    assert np.isnan(vw.iloc[1, 0])                    # nothing known before the first bar closes
    assert p.price_before(m).iloc[1] == p.close.iloc[1, m - 1]
    q = MinutePanel(**{f: getattr(p, f) for f in p.__dataclass_fields__})
    for name in ("close", "vwap", "volume", "open"):
        df = getattr(p, name).copy()
        df.iloc[:, m:] *= 3.0                         # bar m and later: not yet known at the start of bar m
        setattr(q, name, df)
    assert q.vwap_before().iloc[1, m] == pytest.approx(vw.iloc[1, m])
    assert q.price_before(m).iloc[1] == p.price_before(m).iloc[1]
