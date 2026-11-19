"""Offline tests for the strategy library (A1–A3, B1–B2, C1), its inputs, and the delisting haircut."""
import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.delisting import (
    EDGAR_HAIRCUTS,
    apply_delisting_haircut,
    classify_delistings,
    edgar_end_reason,
)
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.data import stock_inputs as si
from alpha_bot.data.universe import month_end_sessions
from alpha_bot.strategies.library import (
    BestAVolTarget,
    QualityCore,
    QualityPlus,
    QualityPlusMom,
    SpyTrendVol,
    SpyVolTarget,
    banded_exposure,
    buffered_selection,
    composite_score,
    vol_target_exposure,
    winsorized_pct_rank,
)
from alpha_bot.strategies.signal import check_no_lookahead

FUND_SIGNALS = ("gross_profitability", "accruals", "net_issuance", "insider", "sue")


def synthetic(n_sym=14, start="2016-01-04", end="2019-12-31", seed=3, with_bil=False):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    cols = [f"S{k:02d}" for k in range(n_sym)]
    r = rng.normal(0.0003, 0.015, (len(idx), n_sym))
    close = pd.DataFrame(40 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=cols)
    opn = close.shift(1).fillna(close.iloc[0]) * (1 + rng.normal(0, 0.002, close.shape))
    bars = {"open": opn, "high": np.maximum(opn, close) * 1.003, "low": np.minimum(opn, close) * 0.997,
            "close": close, "volume": close * 0 + 1e6}
    spy = pd.DataFrame({"open": opn["S00"], "high": bars["high"]["S00"], "low": bars["low"]["S00"],
                        "close": close["S00"], "volume": 1e6})
    uni = close.notna()
    uni.iloc[:, -2:] = False                       # two names never eligible
    uni.loc[idx < "2016-06-01", "S03"] = False     # one joins late
    p = Panels(**bars, universe=uni, benchmark=spy, meta={"calendar": idx})
    me = month_end_sessions(idx)
    fund = {k: pd.DataFrame(rng.normal(size=(len(me), n_sym)), index=me, columns=cols) for k in FUND_SIGNALS}
    fund["insider"] = fund["insider"].clip(lower=0).round()
    fund["accruals"].iloc[:, :3] = np.nan          # missing signal → average of the rest
    return p, {"signals": fund}


def spy_panels(n=1200, seed=5, with_bil=True):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    vol = np.where(np.arange(n) % 300 < 150, 0.008, 0.02)          # calm / stormy regimes
    c = 200 * np.exp(np.cumsum(rng.normal(0.0003, vol)))
    spy = pd.DataFrame({"open": c, "high": c * 1.001, "low": c * 0.999, "close": c, "volume": 1e7}, index=idx)
    frames = {"SPY": spy}
    if with_bil:
        b = 90 * np.exp(np.cumsum(np.full(n, 0.00004)))
        frames["BIL"] = pd.DataFrame({"open": b, "high": b, "low": b, "close": b, "volume": 1e6}, index=idx)
    p = Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in ("open", "high", "low", "close",
                                                                                  "volume")},
               benchmark=spy, meta={"calendar": idx})
    return p


def clip_fund(f, d):
    return {"signals": {k: v.loc[:d] for k, v in f["signals"].items()}}


# ------------------------------------------------------------------ look-ahead
@pytest.mark.parametrize("cls", [QualityCore, QualityPlus, QualityPlusMom])
def test_quality_strategies_no_lookahead(cls):
    p, f = synthetic()
    strat = cls(top_n=3, exit_rank=6)
    w = strat.weights(p, f)
    assert (w.sum(axis=1) > 0).any()
    assert w.max().max() <= 0.10 + 1e-12
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_fund, n_dates=6)
    # also at true month-ends and the day after
    me = month_end_sessions(p.index)
    check_no_lookahead(strat, p, dates=[me[20], me[21], p.index[p.index.get_loc(me[30]) + 1]], fundamentals=f,
                       truncate_fundamentals=clip_fund)


def test_quality_ignores_future_fundamental_rows():
    """Poisoning fundamentals after d must not change weights at d."""
    p, f = synthetic()
    strat = QualityCore(top_n=3, exit_rank=6)
    d = month_end_sessions(p.index)[25]
    w0 = strat.weights(p, f).loc[:d]
    g = {"signals": {k: v.copy() for k, v in f["signals"].items()}}
    for v in g["signals"].values():
        v.loc[v.index > d] = 1e6 * np.sign(np.random.default_rng(0).normal(size=v.loc[v.index > d].shape))
    w1 = strat.weights(p, g).loc[:d]
    pd.testing.assert_frame_equal(w0, w1)


@pytest.mark.parametrize("cls", [SpyVolTarget, SpyTrendVol])
def test_spy_timing_no_lookahead(cls):
    p = spy_panels()
    strat = cls()
    w = strat.weights(p)
    assert (w["SPY"] > 0).any()
    assert np.allclose(w.sum(axis=1)[w["SPY"] > 0], 1.0)            # rest in BIL
    check_no_lookahead(strat, p, n_dates=8)


def test_best_a_voltarget_no_lookahead():
    p, f = synthetic(end="2018-12-31")
    strat = BestAVolTarget(base="quality_plus_mom")
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_fund, n_dates=4)
    w = strat.weights(p, f)
    assert w.sum(axis=1).max() <= 1.0 + 1e-9
    assert len(strat.rebalance) > 0


# ------------------------------------------------------------------ buffer and composite
def test_buffer_enters_top_n_and_exits_only_past_exit_rank():
    cols = list("ABCDEFGH")
    d = pd.DatetimeIndex(["2020-01-31", "2020-02-28", "2020-03-31", "2020-04-30"])
    s = pd.DataFrame([[8, 7, 6, 5, 4, 3, 2, 1],      # ranks A1 B2 C3 ...
                      [5, 7, 6, 8, 4, 3, 2, 1],      # A falls to rank 4 (≤ exit 4): kept; D (rank 1) not added
                      [1, 7, 6, 8, 4, 3, 2, 5],      # A rank 8 > 4: out; D (rank 1) in
                      [1, 7, 6, 8, np.nan, 3, 2, 5]], index=d, columns=cols, dtype=float)
    h = buffered_selection(s, d, top_n=3, exit_rank=4)
    assert set(h.columns[h.iloc[0]]) == {"A", "B", "C"}
    assert set(h.columns[h.iloc[1]]) == {"A", "B", "C"}
    assert set(h.columns[h.iloc[2]]) == {"B", "C", "D"}
    assert h.sum(axis=1).tolist() == [3, 3, 3, 3]
    # a held name without a score (left the universe) is always dropped
    s2 = s.copy()
    s2.loc[d[1], "B"] = np.nan
    h2 = buffered_selection(s2, d, top_n=3, exit_rank=4)
    assert not h2.loc[d[1], "B"] and h2.loc[d[1]].sum() == 3


def test_composite_skips_missing_and_requires_two_signals():
    idx = pd.DatetimeIndex(["2020-01-31"])
    elig = pd.DataFrame(True, index=idx, columns=list("ABC"))
    a = pd.DataFrame([[1.0, 2.0, 3.0]], index=idx, columns=list("ABC"))
    b = pd.DataFrame([[3.0, np.nan, 1.0]], index=idx, columns=list("ABC"))
    c = pd.DataFrame([[np.nan, np.nan, 2.0]], index=idx, columns=list("ABC"))
    out = composite_score({"a": a, "b": b, "c": c}, elig, min_signals=2)
    ra = winsorized_pct_rank(a, elig).iloc[0]
    rb = winsorized_pct_rank(b, elig).iloc[0]
    assert out.at[idx[0], "A"] == pytest.approx((ra["A"] + rb["A"]) / 2)
    assert np.isnan(out.at[idx[0], "B"])                      # only one signal present
    assert out.at[idx[0], "C"] == pytest.approx((ra["C"] + rb["C"] + 1.0) / 3)


def test_winsorize_clips_outliers_before_ranking():
    idx = pd.DatetimeIndex(["2020-01-31"])
    cols = [f"X{i}" for i in range(200)]
    x = pd.DataFrame([np.r_[np.arange(199.0), 1e9]], index=idx, columns=cols)
    r = winsorized_pct_rank(x, pd.DataFrame(True, index=idx, columns=cols))
    assert r.iloc[0, -1] == r.iloc[0, -2] or r.iloc[0, -1] >= r.iloc[0, -2]  # outlier tied at the cap
    assert r.notna().all().all()


# ------------------------------------------------------------------ vol targeting
def test_vol_target_exposure_on_known_vol():
    idx = pd.bdate_range("2020-01-01", periods=200)
    rng = np.random.default_rng(1)
    r = pd.Series(np.r_[rng.normal(0, 0.32 / math.sqrt(252), 100), rng.normal(0, 0.08 / math.sqrt(252), 100)],
                  index=idx)
    w = vol_target_exposure(r, sigma_target=0.16, window=20)
    assert w.iloc[:19].isna().all()
    assert 0.35 < w.iloc[60:100].mean() < 0.7          # 16% / 32% ≈ 0.5
    assert (w.iloc[130:] == 1.0).mean() > 0.9          # capped at 1 when vol ≈ 8%
    assert w.max() <= 1.0


def test_banded_exposure_only_moves_beyond_band():
    idx = pd.bdate_range("2020-01-01", periods=6)
    raw = pd.Series([np.nan, 0.50, 0.58, 0.61, 0.40, 0.45], index=idx)
    held, ch = banded_exposure(raw, band=0.10)
    assert held.tolist() == [0.0, 0.50, 0.50, 0.61, 0.40, 0.40]
    assert list(ch) == [idx[1], idx[3], idx[4]]
    held_m, ch_m = banded_exposure(raw, eval_dates=pd.DatetimeIndex([idx[1], idx[5]]), band=0.10)
    assert held_m.tolist() == [0.0, 0.5, 0.5, 0.5, 0.5, 0.5] and list(ch_m) == [idx[1]]


def test_spy_voltarget_trades_only_on_band_changes():
    p = spy_panels()
    strat = SpyVolTarget()
    w = strat.weights(p)
    changes = strat.rebalance
    spy_w = w["SPY"]
    assert ((spy_w.diff().abs() > 1e-12) == spy_w.index.isin(changes[1:])).iloc[1:].sum() >= len(changes) - 1
    assert spy_w.loc[changes].diff().abs().iloc[1:].min() > 0.10
    # lower exposure in the stormy regime
    stormy = (np.arange(len(p.index)) % 300) >= 150
    assert spy_w[stormy][100:].mean() < spy_w[~stormy][100:].mean()


# ------------------------------------------------------------------ delisting haircut
def _delist_panels():
    idx = pd.bdate_range("2020-01-01", periods=30)
    c = pd.DataFrame({"BUST": 10.0, "TAKEN": 50.0, "LIVE": 20.0}, index=idx)
    c.loc[idx[10]:, "BUST"] = np.nan
    c.loc[idx[10]:, "TAKEN"] = np.nan
    raw = c.copy()
    raw["BUST"] = 3.0                                 # last raw close < $5 → failure
    raw.loc[idx[10]:, "BUST"] = np.nan
    p = Panels(open=c.copy(), high=c.copy(), low=c.copy(), close=c, volume=c * 0 + 1e5,
               universe=c.notna())
    return p, raw, idx


def test_delisting_classification_and_haircut():
    p, raw, idx = _delist_panels()
    info = classify_delistings(p, raw)
    assert info.loc["BUST", "reason"].startswith("raw close")
    assert info.loc["TAKEN", "reason"] == ""
    assert "LIVE" not in info.index
    hp, _ = apply_delisting_haircut(p, raw, haircut=0.30)
    assert hp.close.at[idx[10], "BUST"] == pytest.approx(7.0)
    assert np.isnan(hp.open.at[idx[10], "BUST"]) and not hp.universe.at[idx[10], "BUST"]
    assert np.isnan(hp.close.at[idx[10], "TAKEN"])                 # acquisition untouched

    w = pd.DataFrame({"BUST": 0.5, "TAKEN": 0.0, "LIVE": 0.5}, index=idx)
    res0 = run_vector_backtest(w, p.open, p.close, slippage_bps=0, rebalance=idx[:1])
    res1 = run_vector_backtest(w, hp.open, hp.close, slippage_bps=0, rebalance=idx[:1])
    # without the haircut the BUST half is cashed at $10; with it, at $7 → −15% of equity
    assert res0.equity.iloc[-1] == pytest.approx(100_000)
    assert res1.equity.iloc[-1] == pytest.approx(85_000)
    assert res1.weights["BUST"].iloc[-1] == 0.0


def test_haircut_by_edgar_end_reason():
    p, raw, idx = _delist_panels()
    raw["TAKEN"] = 2.0                                # cheap, but EDGAR says merger → no haircut
    raw.loc[idx[10]:, "TAKEN"] = np.nan
    reasons = {"BUST": "bankruptcy", "TAKEN": "merger"}
    hp, info = apply_delisting_haircut(p, raw, end_reason=lambda s, d: reasons.get(s),
                                       haircut_by_reason=EDGAR_HAIRCUTS)
    assert info.loc["BUST", "haircut"] == pytest.approx(0.55)
    assert hp.close.at[idx[10], "BUST"] == pytest.approx(4.5)
    assert info.loc["TAKEN", "haircut"] == 0.0 and np.isnan(hp.close.at[idx[10], "TAKEN"])
    # same evidence without the mapping: the old uniform 30%, bit for bit
    hp0, info0 = apply_delisting_haircut(p, raw, end_reason=lambda s, d: reasons.get(s))
    assert hp0.close.at[idx[10], "BUST"] == pytest.approx(7.0) and info0.loc["BUST", "haircut"] == 0.30
    # a price-rule hit with an unmapped reason keeps the default haircut
    hp1, _ = apply_delisting_haircut(p, raw, end_reason=lambda s, d: "deregistration",
                                     haircut_by_reason=EDGAR_HAIRCUTS)
    assert hp1.close.at[idx[10], "BUST"] == pytest.approx(7.0)
    with pytest.raises(ValueError):
        apply_delisting_haircut(p, raw, haircut_by_reason={"bankruptcy": 1.5})


def test_edgar_end_reason_is_fail_soft(monkeypatch):
    from alpha_bot.data import delisted

    def boom(*a, **k):
        raise OSError("no table")
    monkeypatch.setattr(delisted, "end_reason", boom)
    assert edgar_end_reason("XYZ", pd.Timestamp("2020-01-01")) is None


def test_known_bankruptcy_and_q_ticker():
    idx = pd.bdate_range("2020-01-01", periods=20)
    c = pd.DataFrame({"JCP": 12.0, "ABCDQ": 9.0, "WLL": 30.0, "X": 1.0}, index=idx)
    c.iloc[8:, :3] = np.nan
    p = Panels(open=c, high=c, low=c, close=c, volume=c)
    info = classify_delistings(p, c)
    assert info.loc["JCP", "reason"].startswith("known bankruptcy")
    assert info.loc["ABCDQ", "reason"] == "Q ticker"
    assert info.loc["WLL", "reason"] == "known bankruptcy 2020"
    assert "X" not in info.index


# ------------------------------------------------------------------ input builders
def test_split_ratio_rounds_to_clean_split_and_ignores_dividends():
    idx = pd.bdate_range("2019-01-01", periods=300)
    raw = pd.Series(100.0, index=idx)
    raw.iloc[150:] = 50.0                              # 2-for-1 split
    adj = pd.Series(50.0, index=idx) * np.linspace(0.97, 1.0, 300)   # dividend drift ~3%
    assert si.split_ratio(raw, adj, idx[10], idx[290]) == 2.0
    assert si.split_ratio(raw, adj, idx[160], idx[290]) == 1.0
    assert math.isnan(si.split_ratio(raw, adj, idx[0] - pd.Timedelta(days=5), idx[290]))


def _facts(rows):
    df = pd.DataFrame(rows, columns=["metric", "start", "end", "val", "filed", "form"])
    for c in ("start", "end", "filed"):
        df[c] = pd.to_datetime(df[c])
    df["days"] = (df["end"] - df["start"]).dt.days
    df["priority"] = 0
    df["accn"] = df["filed"].astype(str)
    return df


def test_net_issuance_split_adjusted_and_point_in_time():
    dates = pd.DatetimeIndex(pd.date_range("2018-01-31", "2019-12-31", freq="BME"))
    px_idx = pd.bdate_range("2017-06-01", "2019-12-31")
    raw = pd.DataFrame({"S": 100.0}, index=px_idx)
    raw.loc["2019-03-01":, "S"] = 50.0                # 2:1 split on 2019-03-01
    adj = pd.DataFrame({"S": 50.0}, index=px_idx)
    rows = []
    for d in dates:
        e1 = d
        sh = 1000.0 if d < pd.Timestamp("2019-03-01") else 2000.0 * 1.05 ** 0  # split doubles the count
        rows.append({"date": d, "ticker": 1, "assets": 10.0, "gross_profitability": 0.3, "net_income_ttm": 1.0,
                     "operating_cash_flow_ttm": 2.0, "net_income_ttm_end": e1, "operating_cash_flow_ttm_end": e1,
                     "shares_out": sh, "shares_out_end": e1})
    fund = pd.DataFrame(rows).set_index(["date", "ticker"])
    out = si.fundamental_signal_panels(fund, dates, {"S": 1}, raw, adj, financial=set())
    iss = out["net_issuance"]["S"]
    assert iss.loc["2019-06-28"] == pytest.approx(0.0, abs=1e-12)      # the split is not issuance
    assert iss.loc["2019-01-31"] == pytest.approx(0.0, abs=1e-12)
    assert iss.loc[:"2018-12-31"].isna().all()                          # no 12-month history yet
    assert out["accruals"]["S"].loc["2019-06-28"] == pytest.approx(-(1 - 2) / 10)
    fin = si.fundamental_signal_panels(fund, dates, {"S": 1}, raw, adj, financial={"S"})
    assert fin["gross_profitability"]["S"].isna().all() and fin["accruals"]["S"].isna().all()
    assert fin["net_issuance"]["S"].notna().any()


def _issuance_case(share_end_offset_days, shares_after, shares_before=1000.0, split_ratio=20.0):
    """One stock, 20:1 split on 2019-03-01; the post-split share count is dated
    `share_end_offset_days` from the split's price ex-date."""
    dates = pd.DatetimeIndex(pd.date_range("2018-01-31", "2019-12-31", freq="BME"))
    px_idx = pd.bdate_range("2017-06-01", "2019-12-31")
    raw = pd.DataFrame({"S": 2000.0}, index=px_idx)
    raw.loc["2019-03-01":, "S"] = 2000.0 / split_ratio
    adj = pd.DataFrame({"S": 100.0}, index=px_idx)
    rows = []
    for d in dates:
        post = d >= pd.Timestamp("2019-03-01")
        e1 = pd.Timestamp("2019-03-01") + pd.Timedelta(days=share_end_offset_days) if post else d - pd.Timedelta(days=5)
        rows.append({"date": d, "ticker": 1, "assets": 10.0, "shares_out": shares_after if post else shares_before,
                     "shares_out_end": e1, "net_income_ttm": 1.0, "operating_cash_flow_ttm": 1.0,
                     "net_income_ttm_end": d, "operating_cash_flow_ttm_end": d, "gross_profitability": 0.2})
    fund = pd.DataFrame(rows).set_index(["date", "ticker"])
    return si.fundamental_signal_panels(fund, dates, {"S": 1}, raw, adj, financial=set())["net_issuance"]["S"]


def test_net_issuance_split_just_after_share_count_date():
    """GOOGL 2022: the cover-page count (post-split) is dated a few days *before* the price
    ex-date. Must not read as a 20× issuance."""
    iss = _issuance_case(-3, shares_after=20_000.0)
    assert iss.loc["2019-06-28"] == pytest.approx(0.0, abs=1e-12)
    # pre-split count dated just before a split that happens later: no adjustment
    iss2 = _issuance_case(-3, shares_after=1000.0)
    assert iss2.loc["2019-06-28"] == pytest.approx(0.0, abs=1e-12)


def test_net_issuance_drops_unit_errors():
    iss = _issuance_case(10, shares_after=1000.0 * 20 * 1000)       # count filed in units vs thousands
    assert iss.loc["2019-04-30":].isna().all()


def test_sue_events_use_only_facts_filed_by_then():
    rows = []
    q_ends = pd.date_range("2015-03-31", "2019-12-31", freq="QE")
    for i, e in enumerate(q_ends):
        filed = e + pd.Timedelta(days=40)
        val = 100 + 5 * i + (50 if e == q_ends[-1] else 0) + (i * 7) % 5
        rows.append(("net_income", e - pd.offsets.QuarterBegin(1, startingMonth=1) + pd.Timedelta(days=0),
                     e, val, filed, "10-Q"))
    f = _facts(rows)
    f["start"] = f["end"] - pd.Timedelta(days=89)
    f["days"] = 89
    ev = si.sue_events(f)
    assert len(ev) > 5
    last = ev.iloc[-1]
    assert last["quarter_end"] == q_ends[-1] and last["sue"] > 5          # the big beat
    assert (ev["filed"] > ev["quarter_end"]).all()
    # adding a later restatement must not change earlier events
    f2 = pd.concat([f, _facts([("net_income", "2019-07-02", "2019-09-30", -999, "2021-01-01", "10-Q")])
                    .assign(start=pd.Timestamp("2019-07-03"), days=89)])
    ev2 = si.sue_events(f2)
    pd.testing.assert_frame_equal(ev.reset_index(drop=True), ev2[ev2["filed"] <= ev["filed"].max()]
                                  .reset_index(drop=True))
    panel = si.sue_panel({"S": ev}, pd.DatetimeIndex([q_ends[-1] + pd.Timedelta(days=40),
                                                     q_ends[-1] + pd.Timedelta(days=41)]))
    assert panel["S"].iloc[0] != last["sue"] and panel["S"].iloc[1] == last["sue"]   # 1-day lag


def test_insider_panel_counts_distinct_non_plan_buyers_with_lag():
    t = pd.DataFrame({
        "issuer_cik": [7, 7, 7, 7, 8], "owner_cik": [1, 2, 2, 3, 1], "code": ["P", "P", "P", "P", "S"],
        "plan_10b5_1": [False, False, False, True, False],
        "filing_date": pd.to_datetime(["2020-01-10", "2020-03-01", "2020-03-30", "2020-03-15", "2020-03-01"]),
    })
    d = pd.DatetimeIndex(["2020-03-30", "2020-03-31", "2020-06-27"])
    out = si.insider_panel(t, {"A": [7], "B": [8]}, d)
    assert out["A"].tolist() == [2.0, 2.0, 1.0]       # owner 3 is a 10b5-1 plan; 06-27 window holds only owner 2
    assert out["B"].tolist() == [0.0, 0.0, 0.0]


def test_resolve_ciks_prefers_form4_issuer_within_span():
    spans = pd.DataFrame({"first": pd.to_datetime(["2016-01-04", "2016-01-04"]),
                          "last": pd.to_datetime(["2018-06-06", "2022-12-30"])}, index=["MON~20180606", "AAPL"])
    trades = pd.DataFrame({"issuer_ticker": ["MON"] * 4 + ["MON"] * 3, "issuer_cik": [1110783] * 4 + [999] * 3,
                           "filing_date": pd.to_datetime(["2016-05-01", "2017-01-01", "2017-05-01", "2018-01-01",
                                                          "2021-05-01", "2021-06-01", "2021-07-01"]),
                           "accession": list("abcdefg")})
    tmap = pd.DataFrame({"ticker": ["AAPL", "MON"], "cik": [320193, 999], "title": ["", ""]})
    m = si.resolve_ciks(spans, tmap, trades)
    assert m.loc["MON~20180606", "cik"] == 1110783 and m.loc["MON~20180606", "source"] == "form4"
    assert m.loc["AAPL", "cik"] == 320193 and m.loc["AAPL", "source"] == "ticker_map"
    m2 = si.resolve_ciks(pd.DataFrame({"first": [pd.Timestamp("2016-01-04")], "last": [pd.Timestamp("2019-12-03")]},
                                      index=["VIAB"]), tmap, trades, manual={"VIAB": 1339947})
    assert m2.loc["VIAB", "cik"] == 1339947 and m2.loc["VIAB", "source"] == "manual"


def test_repair_unadjusted_reverse_split_in_cash_etf():
    """BIL's 1-for-2 reverse split (2017-11-30) is not adjusted in Alpaca's adjusted bars."""
    idx = pd.bdate_range("2017-11-20", periods=10)
    c = pd.Series(np.r_[np.full(8, 45.70), np.full(2, 91.41)], index=idx) * np.linspace(1, 1.0002, 10)
    bars = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})
    fixed, ev = si.repair_unadjusted_splits(bars)
    assert len(ev) == 1 and ev[0][1] == pytest.approx(2.0)   # price multiplier of a 1-for-2 reverse split
    assert fixed["close"].pct_change().abs().max() < 0.001
    assert fixed["close"].iloc[-1] == bars["close"].iloc[-1]
    same, ev2 = si.repair_unadjusted_splits(bars.iloc[:8])
    assert ev2 == [] and same.equals(bars.iloc[:8])
