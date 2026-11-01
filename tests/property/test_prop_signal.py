"""Property tests for signal helpers (`strategies/signal.py`), the built-in and smoke strategies,
and the pure universe helpers (`data/universe.py`, `data/bulk.split_segments`)."""
from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest
from _gen import Market, fewer, markets
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.vector import Panels
from alpha_bot.data.bulk import clean_bars, split_segments
from alpha_bot.data.universe import build_membership, membership_mask, month_end_sessions, reconcile_adjusted
from alpha_bot.strategies.builtin import BuyAndHold, TrendSMA
from alpha_bot.strategies.signal import (
    SignalStrategy,
    check_no_lookahead,
    market_trend_filter,
    scores_to_weights,
    trailing_volatility,
)
from alpha_bot.strategies.smoke import Momentum12_1

SPECIAL = [np.nan, np.inf, -np.inf, 0.0, -5.0, 1e300, -1e300, 1e-300]


@st.composite
def panels_2d(draw, max_rows=30, max_cols=8, special=True, positive=False):
    n = draw(st.integers(1, max_rows))
    m = draw(st.integers(1, max_cols))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    X = rng.normal(0, 1, (n, m))
    if positive:
        X = np.abs(X) + 1e-3
    if special and draw(st.booleans()):
        mask = rng.random((n, m)) < draw(st.sampled_from([0.05, 0.3]))
        X[mask] = rng.choice(SPECIAL, mask.sum())
    if draw(st.booleans()):                       # ties
        X = np.round(X, 1)
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame(X, index=idx, columns=[f"S{j}" for j in range(m)])


@st.composite
def s2w_kwargs(draw, scores):
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    kw = {}
    if draw(st.booleans()):
        kw["top_n"] = draw(st.integers(0, scores.shape[1] + 2))
    else:
        kw["top_quantile"] = draw(st.sampled_from([0.01, 0.07, 0.1, 0.14, 0.2, 0.28, 0.33, 0.5, 0.55, 1.0]))
    kw["weighting"] = draw(st.sampled_from(["equal", "score", "inverse_vol"]))
    if kw["weighting"] == "inverse_vol":
        v = np.abs(rng.normal(0.2, 0.1, scores.shape))
        if draw(st.booleans()):
            mask = rng.random(scores.shape) < 0.2
            v[mask] = rng.choice([np.nan, 0.0, -0.1, np.inf, 1e-300], mask.sum())
        kw["vol"] = pd.DataFrame(v, index=scores.index, columns=scores.columns)
    if draw(st.booleans()):
        kw["max_weight"] = draw(st.sampled_from([0.05, 0.1, 0.25, 0.5]))
    if draw(st.booleans()):
        kw["eligible"] = pd.DataFrame(rng.random(scores.shape) < 0.7, index=scores.index, columns=scores.columns)
    if draw(st.booleans()):
        kw["trend_filter"] = pd.Series(rng.random(len(scores)) < 0.6, index=scores.index)
    kw["gross"] = draw(st.sampled_from([1.0, 0.5, 0.95]))
    kw["min_names"] = draw(st.integers(1, 4))
    return kw


def _valid_mask(scores, kw):
    ok = np.isfinite(scores.to_numpy())
    if "eligible" in kw:
        ok &= kw["eligible"].to_numpy()
    if kw["weighting"] == "inverse_vol":
        v = kw["vol"].to_numpy()
        ok &= (v > 0) & np.isfinite(1.0 / np.where(v > 0, v, 1))
    return ok


# ------------------------------------------------------------------ scores_to_weights
@given(data=st.data(), scores=panels_2d())
def test_scores_to_weights_output_is_always_a_valid_long_only_portfolio(data, scores):
    kw = data.draw(s2w_kwargs(scores))
    W = scores_to_weights(scores, **kw)
    assert W.shape == scores.shape and W.index.equals(scores.index)
    X = W.to_numpy()
    assert np.isfinite(X).all() and (X >= 0).all()
    assert (X.sum(axis=1) <= kw["gross"] * (1 + 1e-9)).all()
    if "max_weight" in kw:
        assert (X <= kw["max_weight"] * (1 + 1e-9)).all()
    assert not (X[~np.isfinite(scores.to_numpy())] > 0).any(), "NaN/inf score selected"
    if "eligible" in kw:
        assert not (X[~kw["eligible"].to_numpy()] > 0).any(), "ineligible name selected"
    if "trend_filter" in kw:
        assert (X[~kw["trend_filter"].to_numpy()] == 0).all()
    n_held = (X > 0).sum(axis=1)
    if "top_n" in kw:
        assert (n_held <= kw["top_n"]).all()
    # min_names gates on selected names; with 1e300 next to 1e-300 the small weight underflows to 0
    # after normalization (float range, not a selection bug), so such rows are exempt
    S = np.abs(scores.to_numpy())
    extreme = (np.isfinite(S) & ((S > 1e100) | ((S > 0) & (S < 1e-100)))).any(axis=1)
    assert ((n_held == 0) | (n_held >= kw["min_names"]) | (kw["min_names"] == 1) | extreme).all()


@given(count=st.one_of(st.integers(1, 1000), st.sampled_from([50, 100, 200, 500])), q=st.integers(1, 100),
       seed=st.integers(0, 2**32 - 1))
def test_top_quantile_selects_ceil_of_exact_fraction(count, q, seed):
    """top_quantile = q/100 selects ceil(count·q/100) names computed in exact decimal arithmetic
    (e.g. 7% of 100 names is 7, not 8 from 100 × 0.07 = 7.000000000000001)."""
    scores = pd.DataFrame(np.random.default_rng(seed).permutation(count)[None, :].astype(float))
    W = scores_to_weights(scores, top_quantile=q / 100)
    expected = max(math.ceil(Decimal(count) * q / Decimal(100)), 1)
    assert int((W.to_numpy() > 0).sum()) == expected


@given(data=st.data(), scores=panels_2d())
def test_scores_to_weights_is_row_local_hence_point_in_time(data, scores):
    """Row t of the output depends only on row t of the inputs: perturbing rows after t never
    changes rows ≤ t."""
    kw = data.draw(s2w_kwargs(scores))
    t = data.draw(st.integers(0, len(scores) - 1))
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    s2 = scores.copy()
    s2.iloc[t + 1:] = rng.normal(0, 1, s2.iloc[t + 1:].shape)
    kw2 = dict(kw)
    for k in ("vol", "eligible"):
        if k in kw:
            x = kw[k].copy()
            x.iloc[t + 1:] = rng.random(x.iloc[t + 1:].shape) < 0.5 if k == "eligible" \
                else rng.random(x.iloc[t + 1:].shape)
            kw2[k] = x
    if "trend_filter" in kw:
        tf = kw["trend_filter"].copy()
        tf.iloc[t + 1:] = ~tf.iloc[t + 1:]
        kw2["trend_filter"] = tf
    a, b = scores_to_weights(scores, **kw), scores_to_weights(s2, **kw2)
    assert np.array_equal(a.iloc[: t + 1].to_numpy(), b.iloc[: t + 1].to_numpy())


@given(scores=panels_2d(special=False, max_cols=12), cap=st.sampled_from([0.05, 0.1, 0.2, 0.3]),
       gross=st.sampled_from([0.5, 1.0]))
def test_weight_cap_redistributes_until_cash_is_forced(scores, cap, gross):
    """Equal-weight top-n with a cap stays fully invested at `gross` unless n × cap < gross."""
    n = scores.shape[1]
    W = scores_to_weights(scores, top_n=n, max_weight=cap, gross=gross, weighting="score")
    pos = (scores.clip(lower=0) > 0).sum(axis=1).to_numpy()
    expect = np.where(pos > 0, np.minimum(gross, pos * cap), np.minimum(gross, n * cap))
    assert W.sum(axis=1).to_numpy() == pytest.approx(expect, rel=1e-9, abs=1e-12)


# ------------------------------------------------------------------ trend filter / volatility
@given(close=panels_2d(special=False, positive=True, max_cols=1, max_rows=60), window=st.integers(1, 30),
       data=st.data())
def test_trend_filter_and_volatility_are_point_in_time(close, window, data):
    s = close.iloc[:, 0]
    s.iloc[data.draw(st.integers(0, len(s) - 1))] = np.nan
    t = data.draw(st.integers(0, len(s) - 1))
    s2 = s.copy()
    s2.iloc[t + 1:] = s2.iloc[t + 1:] * 10 + 1
    a, b = market_trend_filter(s, window), market_trend_filter(s2, window)
    assert a.dtype == bool and a.iloc[: min(window - 1, len(a))].eq(False).all()   # warm-up is False
    assert a.iloc[: t + 1].equals(b.iloc[: t + 1])
    c2 = close.copy()
    c2.iloc[t + 1:] = c2.iloc[t + 1:] * 3 + 1
    va, vb = trailing_volatility(close, window + 1), trailing_volatility(c2, window + 1)
    assert np.array_equal(va.iloc[: t + 1].to_numpy(), vb.iloc[: t + 1].to_numpy(), equal_nan=True)
    assert (va.to_numpy()[np.isfinite(va.to_numpy())] >= 0).all()


# ------------------------------------------------------------------ check_no_lookahead catches leaks
class _Leaky(SignalStrategy):
    name = "_leaky_probe"
    rebalance = "daily"
    default_params = {"k": 1}

    def weights(self, data, fundamentals=None):
        fut = data.close.shift(-self.params["k"])            # peeks k sessions ahead
        return scores_to_weights(fut / data.close - 1, top_n=1)


class _Clean(SignalStrategy):
    name = "_clean_probe"
    rebalance = "daily"
    default_params = {"k": 1}

    def weights(self, data, fundamentals=None):
        return scores_to_weights(data.close / data.close.shift(self.params["k"]) - 1, top_n=1)


def _panels(m: Market) -> Panels:
    c = m.closes
    return Panels(open=m.opens, high=c, low=c, close=c, volume=c * 0 + 1e6)


@fewer(3)
@given(m=markets(min_days=12, max_days=40, gaps=False, delist=False, splits=False), k=st.integers(1, 3))
def test_check_no_lookahead_flags_every_peek_and_passes_clean_code(m, k):
    assume(len(m.symbols) >= 2 and m.closes.pct_change().abs().sum().sum() > 0)
    p = _panels(m)
    check_no_lookahead(_Clean(k=k), p)
    leaky = _Leaky(k=k)
    full = leaky.weights(p)
    dates = p.index[len(p.index) // 2: -k]
    # it must raise whenever a checked date's weights differ from those computed on truncated data
    changes = [d for d in dates if not np.allclose(full.loc[d].to_numpy(), leaky.weights(p.clip(end=d)).loc[d])]
    if changes:
        with pytest.raises(AssertionError):
            check_no_lookahead(leaky, p, dates=dates)


@given(m=markets(min_days=30, max_days=60, max_syms=5), lookback=st.integers(5, 20), skip=st.integers(1, 4),
       top_n=st.integers(1, 3), data=st.data())
def test_momentum_smoke_strategy_is_point_in_time(m, lookback, skip, top_n, data):
    p = _panels(m)
    strat = Momentum12_1(lookback=lookback, skip=skip, top_n=top_n)
    t = data.draw(st.integers(0, len(p.index) - 1))
    w_full = strat.weights(p)
    w_cut = strat.weights(p.clip(end=p.index[t]))
    a = w_full.iloc[: t + 1].to_numpy()
    assert np.array_equal(a, w_cut.to_numpy())


# ------------------------------------------------------------------ built-in strategies under the engine
@fewer(2)
@given(m=markets(min_days=5, max_days=30, max_syms=3), window=st.integers(1, 10), data=st.data())
def test_trend_sma_decisions_are_point_in_time_and_analytical(m, window, data):
    bars = m.bars()
    assume(all(len(b) for b in bars.values()))
    strat = TrendSMA(m.symbols, window=window)
    t = pd.Timestamp(m.index[data.draw(st.integers(0, len(m.index) - 1))])
    hist = {s: b.loc[:t].tail(window) for s, b in bars.items()}
    out = strat.target_weights(hist, t.to_pydatetime())
    for s in m.symbols:
        c = hist[s]["close"]
        expect = len(c) >= window and c.iloc[-1] > c.mean()
        assert (s in out) == bool(expect)
        if s in out:
            assert out[s] == pytest.approx(1 / len(m.symbols))
    # and in the engine, changing bars after t never changes anything at or before t
    rng = np.random.default_rng(0)
    fut = m.index > t
    o2, c2 = m.opens.copy(), m.closes.copy()
    o2.loc[fut] = rng.uniform(1, 50, o2.loc[fut].shape)
    c2.loc[fut] = rng.uniform(1, 50, c2.loc[fut].shape)
    a = run_backtest(TrendSMA(m.symbols, window=window), bars, 10_000, CostModel(5.0))
    b = run_backtest(TrendSMA(m.symbols, window=window), Market(o2, c2).bars(), 10_000, CostModel(5.0))
    assert np.array_equal(a.equity.loc[:t].to_numpy(), b.equity.loc[:t].to_numpy())


@given(n=st.integers(1, 6))
def test_buy_and_hold_targets_are_equal_and_fully_invested(n):
    syms = [f"S{i}" for i in range(n)]
    w = BuyAndHold(syms).target_weights({}, pd.Timestamp("2020-01-01").to_pydatetime())
    assert set(w) == set(syms) and sum(w.values()) == pytest.approx(1.0)


# ------------------------------------------------------------------ universe helpers
@fewer(3)
@given(m=markets(min_days=30, max_days=90, max_syms=6, start="2019-01-15"), n=st.integers(1, 4),
       min_price=st.sampled_from([0.0, 5.0, 50.0]), data=st.data())
def test_build_membership_is_point_in_time_and_respects_rules(m, n, min_price, data):
    close = m.closes
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    vol = pd.DataFrame(rng.integers(0, 10**6, close.shape).astype(float), index=close.index, columns=close.columns)
    kw = dict(n=n, min_price=min_price, adv_window=10, min_obs=5, max_stale_days=3)
    mem = build_membership(close, vol, **kw)
    assert (mem.sum(axis=1) <= n).all()
    last = close.ffill(limit=3)
    for d in mem.index:
        assert (last.loc[d, mem.loc[d]] > min_price).all()
    t = data.draw(st.integers(0, len(close.index) - 1))
    cut = close.index[t]
    c2, v2 = close.copy(), vol.copy()
    c2.loc[c2.index > cut] = rng.uniform(1, 100, c2.loc[c2.index > cut].shape)
    v2.loc[v2.index > cut] = rng.uniform(0, 1e7, v2.loc[v2.index > cut].shape)
    mem2 = build_membership(c2, v2, dates=mem.index, **kw)
    past = mem.index <= cut
    assert mem.loc[past].equals(mem2.loc[past])
    mask = membership_mask(mem, close.index)
    for s_ in close.index:
        prior = mem.index[mem.index <= s_]
        expect = mem.loc[prior[-1]] if len(prior) else pd.Series(False, index=close.columns)
        assert mask.loc[s_].equals(expect.rename(s_))
    assert set(month_end_sessions(close.index)) <= set(close.index)


@given(m=markets(min_days=5, max_days=60, max_syms=1, gaps=False, delist=False, splits=True), data=st.data())
def test_reconcile_adjusted_partitions_and_only_fixes_flagged_days(m, data):
    """Pieces partition the input dates; rescaling changes returns only on flagged days, where the
    adjusted return becomes the raw return."""
    s = m.symbols[0]
    raw = pd.DataFrame({"open": m.opens[s], "close": m.closes[s]})
    adj = raw.copy()
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    for _ in range(data.draw(st.integers(0, 2))):            # inject a bad adjustment (adj jumps, raw doesn't)
        d = data.draw(st.integers(1, len(adj) - 1))
        adj.iloc[d:] = adj.iloc[d:] * rng.choice([0.2, 4.0])
    pieces, events = reconcile_adjusted(s, adj, raw)
    joined = pd.concat(pieces.values()).sort_index()
    assert joined.index.equals(adj.index)
    assert s in pieces
    flagged = {pd.Timestamp(e[1]) for e in events}
    ar0 = adj["close"].pct_change(fill_method=None)
    rr = raw["close"].pct_change(fill_method=None)
    for piece in pieces.values():
        r = piece["close"].pct_change(fill_method=None).iloc[1:]
        for d, x in r.items():
            if d in flagged:
                if any(e[4] == "rescaled" and pd.Timestamp(e[1]) == d for e in events):
                    assert x == pytest.approx(rr[d], rel=1e-9, abs=1e-12)
            else:
                assert x == pytest.approx(ar0[d], rel=1e-9, abs=1e-12)


@st.composite
def bar_histories(draw):
    n = draw(st.integers(1, 40))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    steps = rng.choice([1, 1, 1, 3, 20, 31, 45, 400], n)
    idx = pd.DatetimeIndex(pd.Timestamp("2016-01-04") + pd.to_timedelta(np.cumsum(steps), unit="D"))
    vol = np.where(rng.random(n) < 0.2, 0.0, 1000.0)
    return pd.DataFrame({"open": 1.0, "close": rng.uniform(1, 10, n), "volume": vol}, index=idx)


@given(df=bar_histories(), gap=st.sampled_from([5, 30, 60]))
def test_split_segments_partitions_traded_bars(df, gap):
    out = split_segments("ABC", df, max_gap_days=gap)
    clean = clean_bars(df)
    assert (clean["volume"] > 0).all()
    if clean.empty:
        assert out == {}
        return
    parts = list(out.values())
    assert pd.concat(parts).index.equals(clean.index)
    assert list(out)[-1] == "ABC" and len(set(out)) == len(out)
    for name, part in out.items():
        assert (part.index.to_series().diff().dt.days.dropna() <= gap).all()
        if name != "ABC":
            assert name == f"ABC~{part.index[-1]:%Y%m%d}"
    for a, b in zip(parts, parts[1:], strict=False):
        assert (b.index[0] - a.index[-1]).days > gap
