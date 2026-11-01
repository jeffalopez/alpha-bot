"""Offline tests for the round-2 confirmation trials (R2-1 STMOM, R2-2 VIX target)."""
import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import longhist as lh
from alpha_bot.data.universe import month_end_sessions
from alpha_bot.strategies.round2 import (
    KAPPA,
    SpyVixTarget,
    StmomTop500Long,
    build_stmom_inputs,
    estimate_kappa,
    formation_windows,
    share_events,
    stmom_signals,
)
from alpha_bot.strategies.signal import check_no_lookahead

FIELDS = ("open", "high", "low", "close", "volume")


def stock_panels(n_sym=40, start="2016-01-04", end="2017-12-29", seed=11):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    cols = [f"S{k:02d}" for k in range(n_sym)]
    close = pd.DataFrame(50 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, (len(idx), n_sym)), axis=0)),
                         index=idx, columns=cols)
    opn = close.shift(1).fillna(close.iloc[0])
    vol = pd.DataFrame(rng.lognormal(13, 0.5, close.shape), index=idx, columns=cols)
    uni = close.notna()
    uni.iloc[:, -3:] = False                       # never in the universe
    spy = pd.DataFrame({f: (close["S00"] if f != "volume" else 1e7) for f in FIELDS})
    p = Panels(open=opn, high=close * 1.01, low=close * 0.99, close=close, volume=vol, universe=uni,
               benchmark=spy, meta={"calendar": idx})
    me = month_end_sessions(idx)
    shares = pd.DataFrame(rng.uniform(5e7, 5e8, (len(me), n_sym)), index=me, columns=cols)
    mcap = shares * close.loc[me]
    nonfin = pd.DataFrame(True, index=me, columns=cols)
    nonfin[["S01", "S02"]] = False                 # financials
    return p, {"shares": shares, "mcap": mcap, "non_financial": nonfin}


def clip_inputs(f, d):
    return {k: v.loc[:d] for k, v in f.items()}


# ---------------------------------------------------------------- R2-1
def test_stmom_no_lookahead():
    p, f = stock_panels()
    strat = StmomTop500Long()
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_inputs, n_dates=6)
    me = month_end_sessions(p.index)
    # month-end itself, the day after, and a session inside the 3-day skip
    d = me[12]
    check_no_lookahead(strat, p, dates=[d, p.index[p.index.get_loc(d) + 1], p.index[p.index.get_loc(me[14]) - 2]],
                       fundamentals=f, truncate_fundamentals=clip_inputs)


def test_formation_window_skips_last_three_sessions():
    idx = pd.bdate_range("2016-01-04", "2016-04-29")
    me = month_end_sessions(idx)
    w = formation_windows(idx, me)
    prev, win = w[me[1]]                             # February 2016
    feb = idx[idx.to_period("M") == pd.Period("2016-02")]
    assert prev == pd.Timestamp("2016-01-29")
    assert list(win) == list(feb[:-3])
    assert me[0] not in w                            # no previous month in the calendar


def test_stmom_return_ignores_last_three_sessions():
    p, f = stock_panels()
    me = month_end_sessions(p.index)
    d = me[5]
    pos = p.index.get_loc(d)
    close = p.close.copy()
    close.iloc[pos - 2: pos + 1, 4] *= 3.0           # huge move in the skipped sessions only
    vol = p.volume.copy()
    vol.iloc[pos - 2: pos + 1, 4] *= 100
    p2 = Panels(open=p.open, high=p.high, low=p.low, close=close, volume=vol, universe=p.universe,
                benchmark=p.benchmark, meta=p.meta)
    r1, t1 = stmom_signals(p, f["shares"], me)
    r2, t2 = stmom_signals(p2, f["shares"], me)
    assert r1.at[d, "S04"] == pytest.approx(r2.at[d, "S04"])
    assert t1.at[d, "S04"] == pytest.approx(t2.at[d, "S04"])
    # hand computation: sessions 1..n-3 of the month vs the previous month-end
    m = p.index[p.index.to_period("M") == d.to_period("M")]
    win = m[:-3]
    assert r1.at[d, "S04"] == pytest.approx(p.close.at[win[-1], "S04"] / p.close.at[me[4], "S04"] - 1)
    assert t1.at[d, "S04"] == pytest.approx(p.volume.loc[win, "S04"].sum() / f["shares"].at[d, "S04"])


def test_stmom_needs_fifteen_valid_sessions():
    p, f = stock_panels()
    me = month_end_sessions(p.index)
    d = me[6]
    m = p.index[p.index.to_period("M") == d.to_period("M")][:-3]
    close = p.close.copy()
    close.loc[m[1:len(m) - 13], "S05"] = np.nan        # leaves exactly 14 valid sessions
    close.loc[m[1:len(m) - 14], "S06"] = np.nan        # leaves 15
    p2 = Panels(open=p.open, high=p.high, low=p.low, close=close, volume=p.volume, universe=p.universe,
                benchmark=p.benchmark, meta=p.meta)
    r, _ = stmom_signals(p2, f["shares"], me)
    assert np.isnan(r.at[d, "S05"])
    assert not np.isnan(r.at[d, "S06"])


def test_stmom_median_split_membership():
    p, f = stock_panels()
    strat = StmomTop500Long()
    me = month_end_sessions(p.index)
    dw = strat.decision_weights(p, f)
    r, to = stmom_signals(p, f["shares"], dw.index)
    for d in dw.index[3:8]:
        elig = p.universe.loc[d] & f["non_financial"].loc[d] & r.loc[d].notna() & to.loc[d].notna()
        rr, tt = r.loc[d][elig], to.loc[d][elig]
        want = set(rr.index[(rr > rr.median()) & (tt > tt.median())])
        got = set(dw.columns[dw.loc[d] > 0])
        assert got == want and len(want) > 0
        assert not got & {"S01", "S02", "S37", "S38", "S39"}     # financials / non-members excluded
    assert dw.index.isin(me).all()


def test_stmom_value_weight_and_cap():
    p, f = stock_panels(n_sym=240)                     # ~60 names held, so a 5% cap is feasible
    mcap = f["mcap"].copy()
    mcap["S10"] *= 1000                                # would be > 5% uncapped
    f = {**f, "mcap": mcap}
    dw = StmomTop500Long().decision_weights(p, f)
    rows = dw[dw.sum(axis=1) > 0]
    assert np.allclose(rows.sum(axis=1), 1.0)
    assert rows.max(axis=1).max() <= 0.05 + 1e-12
    d = rows.index[rows["S10"] > 0][0] if (rows["S10"] > 0).any() else None
    if d is not None:
        assert rows.at[d, "S10"] == pytest.approx(0.05)
    # uncapped names keep their market-cap ratios
    for d, w in rows.iterrows():
        held = w[(w > 0) & (w < 0.05 - 1e-9)]
        if len(held) >= 2:
            a, b = held.index[:2]
            assert w[a] / w[b] == pytest.approx(mcap.at[d, a] / mcap.at[d, b])


def _split_panel():
    idx = pd.bdate_range("2020-01-01", "2020-06-30")
    raw_c = pd.Series(100.0, index=idx)
    raw_c[idx >= "2020-02-14"] = 50.0                  # 2:1 split on 2020-02-14
    raw_v = pd.Series(1e6, index=idx)
    raw_v[idx >= "2020-02-14"] = 2e6
    adj_v = pd.Series(2e6, index=idx)                  # panel basis = post-split shares
    adj_c = pd.Series(50.0, index=idx).to_frame("X")
    p = Panels(open=adj_c, high=adj_c, low=adj_c, close=adj_c, volume=adj_v.to_frame("X"))
    return p, raw_c.to_frame("X"), raw_v.to_frame("X"), month_end_sessions(idx)


def _events(rows):
    return pd.DataFrame(rows, columns=["filed", "end", "val", "tag"]).assign(
        filed=lambda d: pd.to_datetime(d["filed"]), end=lambda d: pd.to_datetime(d["end"]))


def test_build_inputs_split_basis_and_lag():
    p, rc, rv, me = _split_panel()
    ev = _events([("2019-11-01", "2019-10-25", 1e8, "dei"),       # pre-split count
                  ("2020-03-31", "2020-03-27", 2e8, "dei")])      # filed on the March month-end itself
    out, _ = build_stmom_inputs(p, rc, rv, {"X": ev}, set(), me)
    # pre-split 1e8 → 2e8 in the panel basis; market cap unaffected by the split
    assert out["shares"]["X"].tolist() == pytest.approx([2e8] * 6)
    assert out["mcap"]["X"].tolist() == pytest.approx([1e10] * 6)
    assert out["non_financial"]["X"].all()
    # the March filing is used only from the next month-end (filing date + 1 day)
    ev2 = _events([("2019-11-01", "2019-10-25", 1e8, "dei"), ("2020-03-31", "2020-03-27", 2.2e8, "dei")])
    out, _ = build_stmom_inputs(p, rc, rv, {"X": ev2}, {"X"}, me)
    assert out["shares"]["X"].tolist() == pytest.approx([2e8, 2e8, 2e8, 2.2e8, 2.2e8, 2.2e8])
    assert not out["non_financial"]["X"].any()


def test_build_inputs_restated_count_dated_before_split():
    p, rc, rv, me = _split_panel()
    # a filing just after the split reports the *post-split* count dated before the ex-date
    ev = _events([("2019-11-01", "2019-10-25", 1e8, "dei"), ("2020-02-20", "2020-02-10", 2e8, "dei")])
    out, stats = build_stmom_inputs(p, rc, rv, {"X": ev}, set(), me)
    assert out["shares"]["X"].tolist() == pytest.approx([2e8] * 6)
    assert stats["filing_basis"] >= 1


def test_build_inputs_unit_errors_dropped_and_new_level_confirmed():
    p, rc, rv, me = _split_panel()
    ev = _events([("2019-11-01", "2019-10-25", 1e8, "dei"),
                  ("2020-02-20", "2020-02-15", 2e14, "dei"),     # 10⁶× unit error → dropped
                  ("2020-03-20", "2020-03-15", 2e8, "dei"),
                  ("2020-04-20", "2020-04-15", 3e9, "dei"),      # real 15× issuance, first filing → held back
                  ("2020-05-20", "2020-05-15", 3.1e9, "dei")])   # second filing confirms it
    out, stats = build_stmom_inputs(p, rc, rv, {"X": ev}, set(), me)
    s = out["shares"]["X"]
    assert np.isnan(s.iloc[1]) and s.iloc[2] == pytest.approx(2e8)
    assert np.isnan(s.iloc[3]) and s.iloc[4] == pytest.approx(3.1e9)
    assert len(stats["jump_dropped"]) == 2
    # a market cap outside the plausible range is dropped
    out, stats = build_stmom_inputs(p, rc, rv, {"X": _events([("2019-11-01", "2019-10-25", 1e3, "dei")])},
                                    set(), me)
    assert out["mcap"]["X"].isna().all() and len(stats["mcap_dropped"]) == 6


def test_share_events_picks_largest_fresh_count():
    def fact(val, end, filed, accn, form="10-Q"):
        return {"val": val, "end": end, "filed": filed, "accn": accn, "form": form}
    raw = {"facts": {
        "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
            fact(9e8, "2021-04-20", "2021-05-01", "A2")]}}},
        "us-gaap": {
            "CommonStockSharesOutstanding": {"units": {"shares": [
                fact(3.5e6, "2021-01-31", "2021-03-01", "A1"),          # one share class only
                fact(4e6, "2016-12-31", "2021-05-01", "A2")]}},         # stale (pre-IPO) → ignored
            "WeightedAverageNumberOfSharesOutstandingBasic": {"units": {"shares": [
                fact(1e8, "2021-01-31", "2021-03-01", "A1"),
                fact(1e8, "2021-01-31", "2021-03-01", "A1", form="8-K")]}}}}}
    ev = share_events([raw])
    assert ev["val"].tolist() == [1e8, 9e8]
    assert ev["tag"].tolist() == ["WeightedAverageNumberOfSharesOutstandingBasic", "EntityCommonStockSharesOutstanding"]


# ---------------------------------------------------------------- R2-2
def vix_panels(n=900, seed=4):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    vix = pd.Series(np.where(np.arange(n) % 250 < 125, 12.0, 35.0) * np.exp(rng.normal(0, 0.05, n)), index=idx)
    c = 200 * np.exp(np.cumsum(rng.normal(0.0003, vix / 100 / math.sqrt(252))))
    b = 90 * np.exp(np.cumsum(np.full(n, 0.00004)))
    frames = {"SPY": pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e7}, index=idx),
              "BIL": pd.DataFrame({"open": b, "high": b, "low": b, "close": b, "volume": 1e6}, index=idx),
              "VIX": pd.DataFrame({"open": vix, "high": vix, "low": vix, "close": vix, "volume": 0.0}, index=idx)}
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in FIELDS},
                  benchmark=frames["SPY"], meta={"calendar": idx})


def test_vixtarget_no_lookahead():
    check_no_lookahead(SpyVixTarget(), vix_panels(), n_dates=8)


def test_vixtarget_weight_formula_and_band():
    p = vix_panels()
    strat = SpyVixTarget()
    w = strat.weights(p)
    vix = p.close["VIX"]
    raw = (0.16 / (KAPPA * vix.rolling(21).mean() / 100)).clip(upper=1.0)
    assert np.isnan(raw.iloc[19]) and not np.isnan(raw.iloc[20])
    changes = strat.rebalance
    assert changes[0] == p.index[20]
    held = w["SPY"]
    for d in changes:
        assert held[d] == pytest.approx(raw[d])
    # between changes the held exposure is within the band of the raw target
    after = held.index >= changes[0]
    assert ((held[after] - raw[after]).abs() <= 0.10 + 1e-12).all()
    for a, b in zip(changes[:-1], changes[1:], strict=True):
        assert abs(raw[b] - held[a]) > 0.10
    assert np.allclose(w.loc[after, "SPY"] + w.loc[after, "BIL"], 1.0)
    assert (w["VIX"] == 0).all() and (w["SPY"] <= 1.0).all()
    # calm regime: VIX 12 → σ̂ ≈ 0.09 → fully invested; stormy: VIX 35 → w ≈ 0.16 / (κ·0.35)
    assert held.iloc[100] == 1.0
    assert held.iloc[240] == pytest.approx(0.16 / (KAPPA * 0.35), abs=0.12)


def test_kappa_uses_only_estimation_window():
    idx = pd.bdate_range("2014-01-01", "2016-06-30")
    rng = np.random.default_rng(0)
    px = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx)
    vix = pd.Series(20.0, index=idx)
    k, n = estimate_kappa(px, vix, "2014-01-01", "2015-12-31")
    px2 = px.copy()
    px2[px2.index > "2015-12-31"] *= np.exp(np.cumsum(rng.normal(0, 0.05, (px2.index > "2015-12-31").sum())))
    assert estimate_kappa(px2, vix, "2014-01-01", "2015-12-31") == (k, n)
    sessions = idx[(idx >= "2014-01-01") & (idx <= "2015-12-31")]
    assert n == len(sessions) - 21                    # the last 21 dates lack a full forward window
    assert 0.5 < k < 1.0                              # 16% realized vs 20% implied → about 0.8
    assert KAPPA == pytest.approx(0.7464)


class _FakeFred:
    def __init__(self, s):
        self.s = s

    def fred(self, series):
        assert series == "VIXCLS"
        return self.s

    def yahoo(self, symbol):  # pragma: no cover - not used
        raise AssertionError


def test_vix_loader_holdout_guard_and_no_ffill(tmp_path):
    idx = pd.bdate_range("2022-12-01", "2023-02-28")
    s = pd.Series(np.linspace(20, 30, len(idx)), index=idx).drop(pd.Timestamp("2022-12-15"))
    v = lh.load_long_history(["VIX"], cache_dir=tmp_path, downloader=_FakeFred(s))["VIX"]
    assert v.index.max() <= pd.Timestamp("2022-12-31")
    assert pd.Timestamp("2022-12-15") not in v.index
    with pytest.raises(HoldoutViolation):
        lh.load_long_history(["VIX"], end="2023-01-03", cache_dir=tmp_path, downloader=_FakeFred(s))
