"""E-PEAD8K: d0 timing (pre-open / market hours / after close / weekend / holiday), de-duplication, 2.02
candidates, SUE dated at the 8-K (history only from earlier filings), EAR and drift-CAR windows, and the
no-look-ahead check of the top-quintile portfolio."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import events as E
from alpha_bot.strategies import explore_pead as P
from alpha_bot.strategies.signal import check_no_lookahead

HOL = E.nyse_holidays(2015, 2023)
SESS = pd.bdate_range("2019-01-01", "2019-12-31")
SESS = SESS[~SESS.isin(HOL)]


def T(s: str) -> pd.Timestamp:
    return pd.Timestamp(s)


@pytest.mark.parametrize("ts, d0", [
    ("2019-07-23 06:30:00", "2019-07-23"),   # Tue pre-open → same session
    ("2019-07-23 09:29:59", "2019-07-23"),   # one second before the open
    ("2019-07-23 09:30:00", "2019-07-24"),   # at the open → next session
    ("2019-07-23 12:00:00", "2019-07-24"),   # market hours → next session
    ("2019-07-23 16:05:00", "2019-07-24"),   # after the close → next session
    ("2019-07-26 16:30:00", "2019-07-29"),   # Friday after close → Monday
    ("2019-07-27 08:00:00", "2019-07-29"),   # Saturday → Monday
    ("2019-07-04 07:00:00", "2019-07-05"),   # holiday pre-open → next session
    ("2019-07-03 16:10:00", "2019-07-05"),   # holiday eve after close → after the holiday
])
def test_announcement_session(ts, d0):
    got = E.announcement_sessions(pd.Series([T(ts)]), SESS)
    assert got.iloc[0] == T(d0)


def test_announcement_session_past_end_is_nat():
    assert pd.isna(E.announcement_sessions([T("2019-12-31 17:00")], SESS).iloc[0])


def test_dedupe_announcements_keeps_first_and_gap():
    ev = pd.DataFrame({
        "cik": [1, 1, 1, 1, 2],
        "accepted_ts": [T("2019-01-30 16:05"), T("2019-01-30 16:30"), T("2019-02-10 08:00"),
                        T("2019-04-30 16:05"), T("2019-02-10 08:00")],
    })
    ev["d0"] = E.announcement_sessions(ev["accepted_ts"], SESS)
    out = E.dedupe_announcements(ev)
    got = sorted(zip(out["cik"], out["accepted_ts"], strict=True))
    assert got == [(1, T("2019-01-30 16:05")), (1, T("2019-04-30 16:05")), (2, T("2019-02-10 08:00"))]


def _subs(rows):
    return pd.DataFrame(rows, columns=["cik", "accession", "form", "filing_date", "accepted_ts", "items",
                                       "primary_doc"])


def test_earnings_candidates_and_rows():
    subs = _subs([
        (1, "a1", "8-K", T("2019-01-30"), T("2019-01-30 16:05"), "2.02,9.01", "x.htm"),
        (1, "a2", "8-K/A", T("2019-01-31"), T("2019-01-31 16:05"), "2.02", "x.htm"),
        (1, "a3", "8-K", T("2019-02-05"), T("2019-02-05 10:00"), "5.02", "x.htm"),
        (1, "a4", "8-K", T("2015-11-05"), T("2015-11-05 07:00"), "2.02", "x.htm"),
        (1, "a5", "8-K", T("2019-04-30"), T("2019-04-30 07:00"), "Item 2.02", "x.htm"),
    ])
    assert list(E.earnings_8k_candidates(subs)["accession"]) == ["a1", "a5"]
    hdr = {"a1": T("2019-01-30 16:05:07"), "a5": pd.NaT}
    rows = E.earnings_8k_events_for_cik(1, subs, accept_fn=lambda k, a: hdr[a],
                                        keep_fn=lambda t: True)
    assert [r["fields"]["ts_source"] for r in rows] == ["header", "json"]
    assert rows[0]["accepted_ts"] == T("2019-01-30 16:05:07")
    assert rows[1]["accepted_ts"] == T("2019-04-30 07:00")
    calls = []
    E.earnings_8k_events_for_cik(1, subs, accept_fn=lambda k, a: calls.append(a) or pd.NaT,
                                 keep_fn=lambda t: t.month == 4)
    assert calls == ["a5"]                         # the pre-filter runs before any header fetch


def test_earnings_rows_refuse_holdout():
    subs = _subs([(1, "a1", "8-K", T("2022-12-30"), T("2022-12-30 16:05"), "2.02", "x.htm")])
    with pytest.raises(HoldoutViolation):
        E.earnings_8k_events_for_cik(1, subs, accept_fn=lambda k, a: T("2023-01-03 07:00"))


# ------------------------------------------------------------------ SUE
def _eps_rows():
    """Calendar-year firm: quarterly EPS 2016Q1..2018Q4 = 1.00 + 0.1·k (+ noise), 10-Qs ~35 days after
    quarter end, Q4 only as FY in the 10-K (needs FY − 9M)."""
    rows = []
    rng = np.random.default_rng(0)
    q_ends = pd.date_range("2016-03-31", "2019-03-31", freq="QE")
    vals = {e: 1.0 + 0.1 * i + float(rng.normal(0, 0.05)) for i, e in enumerate(q_ends)}
    for i, e in enumerate(q_ends):
        start = e - pd.offsets.QuarterEnd(1) + pd.Timedelta(days=1)
        filed = e + pd.Timedelta(days=35)
        accn = f"q{i}"
        if e.month != 12:
            rows.append((start, e, vals[e], accn, "10-Q", filed))
            ys = pd.Timestamp(year=e.year, month=1, day=1)
            if e.month == 9:
                rows.append((ys, e, sum(vals[x] for x in q_ends if x.year == e.year and x <= e), accn, "10-Q",
                             filed))
        else:
            ys = pd.Timestamp(year=e.year, month=1, day=1)
            rows.append((ys, e, sum(vals[x] for x in q_ends if x.year == e.year), accn, "10-K",
                         e + pd.Timedelta(days=50)))
    df = pd.DataFrame(rows, columns=["start", "end", "val", "accn", "form", "filed"])
    df["days"] = (df["end"] - df["start"]).dt.days.astype(float)
    return df[E._EPS_COLS], vals


def test_sue_at_announcement_uses_matching_filing_and_prior_history():
    eps, vals = _eps_rows()
    q = T("2018-09-30")
    accepted = T("2018-10-25 16:05")          # 8-K before the 10-Q (filed 2018-11-04)
    s = E.sue_at_announcement(eps, accepted)
    assert s is not None and s["accn"] == "q10" and s["quarter_end"] == q
    assert s["eps_q"] == pytest.approx(vals[q])
    assert s["eps_q4"] == pytest.approx(vals[T("2017-09-30")])
    # history: seasonal changes of quarters before q, from facts filed before the 8-K
    ends = [e for e in vals if T("2017-03-31") <= e < q]
    hist = [vals[e] - vals[e - pd.DateOffset(years=1) + pd.offsets.QuarterEnd(0)] for e in ends][-8:]
    assert s["n_hist"] == len(hist) == 6
    assert s["sue"] == pytest.approx((vals[q] - vals[T("2017-09-30")]) / np.std(hist, ddof=1))


def test_sue_history_ignores_later_restatements():
    eps, _ = _eps_rows()
    accepted = T("2018-10-25 16:05")
    base = E.sue_at_announcement(eps, accepted)
    # a restatement of 2017Q3 filed after the 8-K (in a later filing) must not change the SUE
    late = pd.DataFrame([(T("2017-07-01"), T("2017-09-30"), 99.0, "late", "10-Q", T("2018-12-01"), 91.0)],
                        columns=["start", "end", "val", "accn", "form", "filed", "days"])[E._EPS_COLS]
    s = E.sue_at_announcement(pd.concat([eps, late], ignore_index=True), accepted)
    assert s["sue"] == pytest.approx(base["sue"])


def test_sue_fiscal_q4_from_fy_minus_nine_months():
    eps, vals = _eps_rows()
    s = E.sue_at_announcement(eps, T("2019-01-29 07:00"))       # 10-K filed 2019-02-19
    assert s is not None and s["form"] == "10-K"
    assert s["eps_q"] == pytest.approx(vals[T("2018-12-31")])
    assert s["eps_q4"] == pytest.approx(vals[T("2017-12-31")])


def test_sue_none_without_matching_filing():
    eps, _ = _eps_rows()
    assert E.sue_at_announcement(eps, T("2018-06-01 07:00")) is None      # no 10-Q within 0–120d period / 75d
    assert E.sue_at_announcement(eps.iloc[:0], T("2018-10-25 16:05")) is None


def test_parse_eps_facts_clips_to_dev():
    raw = {"facts": {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": [
        {"start": "2022-07-01", "end": "2022-09-30", "val": 1.0, "accn": "a", "form": "10-Q", "filed": "2022-11-01"},
        {"start": "2022-10-01", "end": "2022-12-31", "val": 1.1, "accn": "b", "form": "10-K", "filed": "2023-02-01"},
        {"end": "2022-12-31", "val": 1.1, "accn": "c", "form": "10-K", "filed": "2022-02-01"},
        {"start": "2022-07-01", "end": "2022-09-30", "val": 1.0, "accn": "d", "form": "8-K", "filed": "2022-10-20"},
    ]}}}}}
    df = E.parse_eps_facts(raw)
    assert list(df["accn"]) == ["a"]


# ------------------------------------------------------------------ EAR / CAR / portfolio
def _panels(n_names: int = 6, seed: int = 1) -> Panels:
    idx = SESS
    rng = np.random.default_rng(seed)
    r = pd.DataFrame(rng.normal(0, 0.01, (len(idx), n_names)), index=idx, columns=[f"S{i}" for i in range(n_names)])
    close = 50 * (1 + r).cumprod()
    open_ = close.shift(1).fillna(close.iloc[0]) * (1 + rng.normal(0, 0.002, close.shape))
    spy = 300 * (1 + pd.Series(rng.normal(0, 0.008, len(idx)), index=idx)).cumprod()
    bench = pd.DataFrame({"open": spy.shift(1).fillna(spy.iloc[0]), "high": spy, "low": spy, "close": spy,
                          "volume": 1.0})
    uni = pd.DataFrame(True, index=idx, columns=close.columns)
    return Panels(open=open_, high=close, low=close, close=close, volume=close * 0 + 1e6, universe=uni,
                  benchmark=bench, meta={"calendar": idx})


def test_ear_window_is_dminus1_to_dplus1():
    p = _panels()
    d0 = SESS[100]
    ev = pd.DataFrame({"instrument": ["S0"], "d0": [d0]})
    e = P.ear_table(ev, p.close, p.benchmark["close"])
    c, b = p.close["S0"], p.benchmark["close"]
    want = (c.iloc[101] / c.iloc[98] - 1) - (b.iloc[101] / b.iloc[98] - 1)
    assert e["ear"].iloc[0] == pytest.approx(want)
    # changing anything from d0+2 on (or before d0−2) leaves EAR unchanged: no look-ahead
    c2 = p.close.copy()
    c2.iloc[102:, 0] *= 3.0
    c2.iloc[:98, 0] *= 0.5
    assert P.ear_table(ev, c2, b)["ear"].iloc[0] == pytest.approx(want)
    # d0+1 missing from the panel → NaN
    assert np.isnan(P.ear_table(ev, p.close.iloc[:101], b.iloc[:101])["ear"].iloc[0])


def test_drift_car_starts_after_dplus1():
    p = _panels()
    d0 = SESS[100]
    ev = pd.DataFrame({"instrument": ["S0"], "d0": [d0], "bench": ["SPY"]})
    bo, bc = pd.DataFrame({"SPY": p.benchmark["open"]}), pd.DataFrame({"SPY": p.benchmark["close"]})
    base = P.drift_cars(ev, p.open, p.close, bo, bc, hold=60)["car"].iloc[0]
    c, b = p.close["S0"], bc["SPY"]
    want = sum((c.iloc[t] / c.iloc[t - 1] - 1) - (b.iloc[t] / b.iloc[t - 1] - 1) for t in range(102, 162))
    assert base == pytest.approx(want)
    # a jump on d0+1 (part of EAR) is not in the drift window; a later one at d0+62 isn't either
    for pos in (101, 162):
        c2 = p.close.copy()
        c2.iloc[pos:, 0] *= 1.2
        assert P.drift_cars(ev, p.open, c2, bo, bc, hold=60)["car"].iloc[0] == pytest.approx(base)
    # a jump on d0+2 is
    c3 = p.close.copy()
    c3.iloc[102:, 0] *= 1.2
    assert P.drift_cars(ev, p.open, c3, bo, bc, hold=60)["car"].iloc[0] == pytest.approx(base + 0.2, abs=0.05)


def test_quintiles_and_prior_quarter_breakpoints():
    d = pd.Series(pd.to_datetime(["2019-01-15"] * 10 + ["2019-04-15"] * 5))
    v = pd.Series(list(range(10)) + [100, 1, 2, 3, 4], dtype=float)
    qn = P.quarter_quintiles(v, d.dt.to_period("Q"))
    assert list(qn.iloc[:10]) == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    bp = P.prior_quarter_breakpoints(v, d)
    assert bp.iloc[:10].isna().all()                              # no prior quarter
    assert (bp.iloc[10:] == pd.Series(range(10), dtype=float).quantile(0.8)).all()   # Q2 uses Q1 only


def test_holding_mask_rows():
    idx = SESS[:100]
    m = P.holding_mask(pd.DataFrame({"instrument": ["A"], "p0": [10]}), idx, ["A", "B"], hold=60)
    on = np.flatnonzero(m["A"].to_numpy())
    assert on[0] == 11 and on[-1] == 70 and len(on) == 60 and not m["B"].any()


def _events(p: Panels) -> pd.DataFrame:
    rows = []
    for k, inst in enumerate(p.symbols):
        for q in range(4):
            rows.append({"instrument": inst, "d0": SESS[5 + 60 * q + 3 * k], "sue": float(k - q)})
    return pd.DataFrame(rows)


@pytest.mark.parametrize("signal", ["ear", "sue"])
def test_portfolio_no_lookahead(signal):
    p = _panels()
    ev = _events(p)
    s = P.PeadTopQuintile(signal=signal)
    w = s.weights(p, {"events": ev})
    assert (w.sum(axis=1) <= 1 + 1e-12).all() and (w >= 0).all().all()
    assert w.sum(axis=1).max() > 0.99                       # something is held after the first quarter
    assert (w.loc[: SESS[64]] == 0).all().all()            # first quarter has no prior-quarter breakpoint
    check_no_lookahead(s, p, fundamentals={"events": ev}, n_dates=6)


def test_scores_month_end_latest_event():
    p = _panels()
    ev = _events(p)
    sc = P.PeadTopQuintile(signal="sue").scores(p, {"events": ev})
    d = sc.index[sc.index > SESS[70]][0]                    # month-end after S0's 2nd event (d0 = SESS[65])
    assert sc.at[d, "S0"] == pytest.approx(-1.0)


def test_sue_split_puts_history_on_new_basis():
    eps, vals = _eps_rows()
    accepted = T("2018-10-25 16:05")
    base = E.sue_at_announcement(eps, accepted)
    # 2:1 split before the 2018Q3 10-Q: its values (and its 2017Q3 comparative) are halved
    e2 = eps.copy()
    m = e2["accn"] == "q10"
    e2.loc[m, "val"] /= 2
    comp = pd.DataFrame([(T("2017-07-01"), T("2017-09-30"), 91.0, vals[T("2017-09-30")] / 2, "q10", "10-Q",
                          T("2018-11-04"))], columns=["start", "end", "days", "val", "accn", "form", "filed"])
    s = E.sue_at_announcement(pd.concat([e2, comp[E._EPS_COLS]], ignore_index=True), accepted)
    assert s["split"] == pytest.approx(2.0)
    assert s["sue"] == pytest.approx(base["sue"])        # SUE is scale-free once both sides share one basis
    assert s["eps_q4"] == pytest.approx(vals[T("2017-09-30")] / 2)


def test_sue_none_when_no_prior_history():
    eps, _ = _eps_rows()
    own = eps[eps["accn"] == "q10"]                    # only the matching filing, nothing filed before the 8-K
    assert E.sue_at_announcement(own, T("2018-10-25 16:05")) is None
    assert isinstance(E.quarterly_eps(eps.iloc[:0]).index, pd.DatetimeIndex)
