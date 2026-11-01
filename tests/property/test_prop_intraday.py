"""Property tests for the intraday backtester (`backtest/intraday.py`) and intraday strategies."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from _gen import fewer
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.backtest.intraday import MinutePanel, run_intraday
from alpha_bot.strategies.intraday import gao_trades, noise_area_trades

NY = "America/New_York"
CASH = 100_000.0


def make_panel(OP, C, V, n_minutes, sessions) -> MinutePanel:
    cols = range(OP.shape[1])
    df = lambda X: pd.DataFrame(X, index=sessions, columns=cols)  # noqa: E731
    H, L = np.fmax(OP, C), np.fmin(OP, C)
    vwap = (OP + C) / 2
    opens_at = pd.Series([pd.Timestamp(f"{s.date()} 09:30", tz=NY) for s in sessions], index=sessions)
    return MinutePanel("T", df(OP), df(H), df(L), df(C), df(V), df(vwap), opens_at,
                       pd.Series(n_minutes, index=sessions).astype(int))


@st.composite
def minute_panels(draw, max_sessions=6, flat=False):
    n_s = draw(st.integers(2, max_sessions))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    sessions = pd.bdate_range("2021-03-01", periods=n_s)
    nmin = np.array([draw(st.sampled_from([390, 390, 210])) for _ in range(n_s)])
    vol = 0.0 if flat else draw(st.sampled_from([1e-4, 1e-3, 5e-3]))
    OP = np.full((n_s, 390), np.nan)
    C = np.full((n_s, 390), np.nan)
    px = draw(st.floats(5, 500))
    for i in range(n_s):
        px *= float(np.exp(rng.normal(0, 0.02))) if not flat else 1.0      # overnight gap
        r = rng.normal(0, vol, nmin[i])
        c = px * np.exp(np.cumsum(r))
        o = np.r_[px, c[:-1]]
        OP[i, :nmin[i]], C[i, :nmin[i]] = o, c
        px = c[-1]
    V = np.where(np.isnan(C), np.nan, rng.integers(1, 1000, C.shape).astype(float))
    return make_panel(OP, C, V, nmin, sessions)


@st.composite
def trade_lists(draw, panel: MinutePanel, long_only=False):
    """Random valid trades on every session but the first (the base session of the equity curve)."""
    rows = []
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    for s, n in panel.n_minutes.iloc[1:].items():
        k = draw(st.integers(0, 3))
        cuts = np.sort(rng.choice(np.arange(0, n + 1), size=2 * k, replace=False)) if k else []
        for j in range(k):
            e, x = int(cuts[2 * j]), int(cuts[2 * j + 1])
            if e >= n:
                continue
            w = draw(st.floats(0 if long_only else -1, 1))
            rows.append({"session": s, "entry_minute": e, "exit_minute": np.nan if x == n else x, "weight": w})
    return pd.DataFrame(rows, columns=["session", "entry_minute", "exit_minute", "weight"])


costs = st.floats(2.0, 20.0)


@given(data=st.data(), panel=minute_panels(), c=costs, moc=st.floats(0.0, 5.0))
def test_equity_finite_costs_nonnegative_and_per_trade_returns(data, panel, c, moc):
    trades = data.draw(trade_lists(panel))
    res = run_intraday(panel, trades, cost_bps=c, moc_extra_bps=moc, initial_cash=CASH)
    assert np.isfinite(res.equity.to_numpy()).all() and (res.equity > 0).all()
    assert res.total_costs >= 0
    assert res.equity.iloc[0] == CASH and len(res.equity) == len(panel.sessions)
    if len(res.trades):
        t = res.trades
        assert (t["gross_return"] - t["net_return"] >= -1e-15).all(), "a trade was cheaper than free"
        assert (t["exit_minute"] > t["entry_minute"]).all() and (t["exit_minute"] <= panel.n_minutes.max()).all()


@given(data=st.data(), panel=minute_panels())
def test_flat_overnight_gaps_never_change_equity(data, panel):
    """Every position is closed by the session's end, so rescaling a whole session's prices (an
    arbitrary overnight gap) leaves the equity curve unchanged."""
    trades = data.draw(trade_lists(panel))
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    f = rng.uniform(0.3, 3.0, len(panel.sessions))[:, None]
    p2 = make_panel(panel.open.to_numpy() * f, panel.close.to_numpy() * f, panel.volume.to_numpy(),
                    panel.n_minutes.to_numpy(), panel.sessions)
    a = run_intraday(panel, trades, initial_cash=CASH)
    b = run_intraday(p2, trades, initial_cash=CASH)
    assert b.equity.to_numpy() == pytest.approx(a.equity.to_numpy(), rel=1e-9)


@given(data=st.data(), panel=minute_panels(flat=True), c=costs, moc=st.floats(0.0, 5.0))
def test_costs_charged_on_both_sides(data, panel, c, moc):
    """Constant prices: each trade loses exactly entry + exit costs (MOC exits pay the extra), and
    the reported $ costs equal the equity lost."""
    trades = data.draw(trade_lists(panel))
    res = run_intraday(panel, trades, cost_bps=c, moc_extra_bps=moc, initial_cash=CASH)
    cs, cm = c / 1e4, (c + moc) / 1e4
    for r in res.trades.itertuples():
        cx = cm if r.moc else cs
        w = abs(r.weight)
        expect = w * ((1 - cx) / (1 + cs) - 1) if r.weight > 0 else w * (1 - (1 + cx) / (1 - cs))
        assert r.net_return == pytest.approx(expect, rel=1e-12)
        assert r.gross_return == pytest.approx(0.0, abs=1e-15)
    assert res.total_costs == pytest.approx(CASH - res.equity.iloc[-1], rel=1e-9, abs=1e-6)


@given(data=st.data(), panel=minute_panels(), c1=costs, dc=st.floats(0.0, 20.0))
def test_more_cost_never_helps(data, panel, c1, dc):
    trades = data.draw(trade_lists(panel))
    a = run_intraday(panel, trades, cost_bps=c1)
    b = run_intraday(panel, trades, cost_bps=c1 + dc)
    if len(a.trades):
        assert (b.trades["net_return"].to_numpy() <= a.trades["net_return"].to_numpy() + 1e-15).all()
    assert b.equity.iloc[-1] <= a.equity.iloc[-1] * (1 + 1e-12)


@given(data=st.data(), panel=minute_panels(max_sessions=3))
def test_invalid_trades_are_refused(data, panel):
    s = panel.sessions[1]
    n = int(panel.n_minutes.iloc[1])
    kind = data.draw(st.sampled_from(["overlap", "leverage", "nan", "late", "backwards"]))
    rows = {"overlap": [(s, 10, 50, 0.5), (s, 40, 60, 0.5)], "leverage": [(s, 10, 20, 1.5)],
            "nan": [(s, 10, 20, np.nan)], "late": [(s, n, np.nan, 0.5)], "backwards": [(s, 30, 20, 0.5)]}[kind]
    with pytest.raises(ValueError):
        run_intraday(panel, pd.DataFrame(rows, columns=["session", "entry_minute", "exit_minute", "weight"]))


# ------------------------------------------------------------------ strategies
@st.composite
def strategy_panels(draw):
    """Enough sessions for the 14/20-session warm-ups, with trending intraday moves so signals fire."""
    n_s = draw(st.integers(16, 26))
    seed = draw(st.integers(0, 2**32 - 1))
    return _strategy_panel(seed, [draw(st.sampled_from([390] * 5 + [210])) for _ in range(n_s)])


def _strategy_panel(seed: int, n_minutes: list[int]) -> MinutePanel:
    rng = np.random.default_rng(seed)
    n_s = len(n_minutes)
    sessions = pd.bdate_range("2021-03-01", periods=n_s)
    nmin = np.array(n_minutes)
    OP = np.full((n_s, 390), np.nan)
    C = np.full((n_s, 390), np.nan)
    px = 100.0
    for i in range(n_s):
        px *= float(np.exp(rng.normal(0, 0.01)))
        drift = rng.normal(0, 2e-4)
        c = px * np.exp(np.cumsum(rng.normal(drift, 6e-4, nmin[i])))
        OP[i, :nmin[i]], C[i, :nmin[i]] = np.r_[px, c[:-1]], c
        px = c[-1]
    V = np.where(np.isnan(C), np.nan, rng.integers(1, 1000, C.shape).astype(float))
    return make_panel(OP, C, V, nmin, sessions)


RULES = {
    "gao": lambda p, lo: gao_trades(p, long_only=lo),
    "gao_filtered": lambda p, lo: gao_trades(p, filtered=True, long_only=lo),
    "noise_area": lambda p, lo: noise_area_trades(p, long_only=lo),
}


@fewer(2)
@given(panel=strategy_panels(), rule=st.sampled_from(sorted(RULES)), long_only=st.booleans())
def test_strategy_trades_are_flat_by_close_non_overlapping_and_runnable(panel, rule, long_only):
    t = RULES[rule](panel, long_only)
    if len(t):
        n = panel.n_minutes.reindex(pd.DatetimeIndex(t["session"])).to_numpy()
        x = t["exit_minute"].to_numpy(dtype=float)
        x = np.where(np.isnan(x), n, x)
        assert (t["entry_minute"].to_numpy() < x).all() and (x <= n).all(), "position held past the close"
        assert set(np.abs(t["weight"])) <= {1.0}
        if long_only:
            assert (t["weight"] > 0).all()
        for _, g in t.groupby("session"):
            g = g.sort_values("entry_minute")
            ex = np.where(g["exit_minute"].isna(), np.inf, g["exit_minute"])
            assert (g["entry_minute"].to_numpy()[1:] >= ex[:-1]).all(), "two positions open at once"
        if rule.startswith("gao"):
            assert t.groupby("session").size().max() == 1, "more than one round trip per day"
            assert (t["entry_minute"].to_numpy() == n - 30).all() and t["exit_minute"].isna().all()
    res = run_intraday(panel, t)                      # every generated trade list is accepted
    assert np.isfinite(res.equity.to_numpy()).all()


def _events(t: pd.DataFrame, session, k: int) -> set:
    g = t[pd.DatetimeIndex(t["session"]) == session] if len(t) else t
    out = set()
    for r in g.itertuples():
        if r.entry_minute <= k:
            out.add(("in", int(r.entry_minute), float(r.weight)))
        if not pd.isna(r.exit_minute) and r.exit_minute <= k:
            out.add(("out", int(r.exit_minute)))
    return out


@fewer(2)
@given(panel=strategy_panels(), rule=st.sampled_from(sorted(RULES)), long_only=st.booleans(), data=st.data())
def test_intraday_strategies_have_no_lookahead(panel, rule, long_only, data):
    """Perturb every bar from minute k of session d onward (and all later sessions). Every decision
    up to minute k of session d (entries and exits filled at bar opens ≤ k) and every trade on
    earlier sessions is unchanged."""
    d_i = data.draw(st.integers(0, len(panel.sessions) - 1))
    n = int(panel.n_minutes.iloc[d_i])
    k = data.draw(st.integers(1, n - 1))
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    OP, C, V = panel.open.to_numpy().copy(), panel.close.to_numpy().copy(), panel.volume.to_numpy().copy()
    mask = np.zeros_like(OP, dtype=bool)
    mask[d_i, k:] = True
    mask[d_i + 1:, :] = True
    mask &= ~np.isnan(C)
    f = rng.uniform(0.9, 1.1, OP.shape)
    # bar k's open is the first trade at/after k: it may change too (it is not known before k)
    OP[mask], C[mask], V[mask] = OP[mask] * f[mask], C[mask] * f[mask], rng.integers(1, 5000, mask.sum())
    p2 = make_panel(OP, C, V, panel.n_minutes.to_numpy(), panel.sessions)
    a, b = RULES[rule](panel, long_only), RULES[rule](p2, long_only)
    sess = panel.sessions[d_i]
    before = lambda t: t[pd.DatetimeIndex(t["session"]) < sess].reset_index(drop=True) if len(t) else t  # noqa: E731
    pa, pb = before(a), before(b)
    assert len(pa) == len(pb)
    if len(pa):
        pd.testing.assert_frame_equal(pa.astype(float, errors="ignore"), pb.astype(float, errors="ignore"))
    assert _events(a, sess, k) == _events(b, sess, k)


def test_strategy_generator_is_not_vacuous():
    """The panels used above do make every rule trade (so the properties aren't vacuously true)."""
    p = _strategy_panel(0, [390] * 25 + [210])
    for name, f in RULES.items():
        assert len(f(p, False)) > 0, name
