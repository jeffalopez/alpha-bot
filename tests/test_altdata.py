"""13F best ideas, Wikipedia attention, and the cross-sectional evaluation helpers (no network)."""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.xsection import monthly_ic, quintile_spreads, tranche_weights
from alpha_bot.data import thirteenf as tf
from alpha_bot.data import wikiviews as wv


# ------------------------------------------------------------------ 13F fixtures
def _tsv(rows: list[dict]) -> str:
    df = pd.DataFrame(rows)
    return df.to_csv(sep="\t", index=False)


def make_zip(subs, covers, summs, infos) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("2016q1/SUBMISSION.tsv", _tsv(subs))
        z.writestr("2016q1/COVERPAGE.tsv", _tsv(covers))
        z.writestr("2016q1/SUMMARYPAGE.tsv", _tsv(summs))
        z.writestr("2016q1/INFOTABLE.tsv", _tsv(infos))
    return buf.getvalue()


def _sub(acc, cik, filed, period, typ="13F-HR"):
    return {"ACCESSION_NUMBER": acc, "FILING_DATE": filed, "SUBMISSIONTYPE": typ, "CIK": cik,
            "PERIODOFREPORT": period}


def _cov(acc, name="MGR", rt="13F HOLDINGS REPORT", amend=""):
    return {"ACCESSION_NUMBER": acc, "FILINGMANAGER_NAME": name, "REPORTTYPE": rt, "ISAMENDMENT": amend}


def _info(acc, cusip, value, shares, typ="SH", putcall=""):
    return {"ACCESSION_NUMBER": acc, "NAMEOFISSUER": "X", "CUSIP": cusip, "VALUE": value, "SSHPRNAMT": shares,
            "SSHPRNAMTTYPE": typ, "PUTCALL": putcall}


def test_parse_dataset_units_filters_and_originals():
    subs = [_sub("A1", 1, "15-FEB-2016", "31-DEC-2015"), _sub("A2", 1, "20-MAR-2016", "31-DEC-2015", "13F-HR/A"),
            _sub("B1", 2, "10-FEB-2016", "31-DEC-2015")]
    covers = [_cov("A1"), _cov("A2", amend="Y"), _cov("B1")]
    summs = [{"ACCESSION_NUMBER": a, "OTHERINCLUDEDMANAGERSCOUNT": 0, "TABLEVALUETOTAL": 1} for a in ("A1", "A2", "B1")]
    infos = [_info("A1", "037833100", 100, 1000), _info("A1", "037833100", 50, 500),   # split across rows
             _info("A1", "594918104", 30, 600, putcall="Call"),                      # option: dropped
             _info("A1", "912810RR1", 99, 99, typ="PRN"),                            # bond: dropped
             _info("B1", "037833100", 200, 2000), _info("A2", "037833100", 1, 1)]
    p = tf.parse_dataset(make_zip(subs, covers, summs, infos))
    h = p["holdings"].set_index(["accession", "cusip"])
    assert h.loc[("A1", "037833100"), "value"] == 150_000.0          # $000 → $
    assert h.loc[("A1", "037833100"), "shares"] == 1500
    assert ("A1", "594918104") not in h.index and ("A1", "912810RR1") not in h.index
    orig = tf.originals(p["filings"])
    assert set(orig["accession"]) == {"A1", "B1"}                     # amendment ignored
    agg = p["aggregate"].set_index("cusip")
    assert agg.loc["037833100", "n_filers"] == 2
    assert agg.loc["037833100", "px_median"] == pytest.approx(100.0)


def _hold(acc, w: dict[str, float], total=1e8):
    return pd.DataFrame([{"accession": acc, "cusip": c, "value": x * total, "shares": x * total / 10.0}
                         for c, x in w.items()])


def _quarters(n, start="2014-03-31"):
    return list(pd.date_range(start, periods=n, freq="QE"))


def test_manager_stats_streak_turnover_and_eligibility():
    per = _quarters(9)
    orig_rows, holds = [], []
    for i, p in enumerate(per):
        acc = f"M{i}"
        orig_rows.append({"accession": acc, "cik": 7, "manager": "M", "period": p,
                          "filing_date": p + pd.Timedelta(days=40), "other_managers": 0.0})
        w = {"AAA": 0.4, "BBB": 0.2, "CCC": 0.1, "DDD": 0.1, "EEE": 0.1, "FFF": 0.1}
        if i == 8:                       # last quarter: swap 10% from AAA to GGG
            w = {**w, "AAA": 0.3, "GGG": 0.1}
        holds.append(_hold(acc, w))
    orig = pd.DataFrame(orig_rows)
    st = tf.manager_stats(orig, pd.concat(holds, ignore_index=True))
    assert list(st["streak"]) == list(range(1, 10))
    assert st["turn_q"].iloc[0] != st["turn_q"].iloc[0]               # NaN: no previous quarter
    assert st["turn_q"].iloc[8] == pytest.approx(0.1)
    assert st["turnover4"].iloc[8] == pytest.approx(0.025)
    el = tf.eligible(st)
    assert list(el["accession"]) == ["M7", "M8"]                      # streak ≥ 8
    # a gap resets the streak
    gap = orig.drop(index=3)
    st2 = tf.manager_stats(gap, pd.concat(holds, ignore_index=True)[lambda d: d.accession != "M3"])
    assert st2["streak"].max() == 5


def test_eligible_filters_size_and_concentration():
    st = pd.DataFrame({"accession": list("abcd"), "cik": [1, 2, 3, 4], "total_value": [1e8, 3e9, 1e8, 1e8],
                       "streak": 8, "other_managers": [0, 0, 0, 2], "n_pos": [20, 20, 20, 20],
                       "top10_w": [0.6, 0.6, 0.3, 0.6], "turnover4": 0.1, "px_ratio": 1.0})
    assert list(tf.eligible(st)["accession"]) == ["a"]


def test_best_idea_subtracts_previous_quarter_market_weight():
    p = pd.Timestamp("2016-03-31")
    elig = pd.DataFrame({"accession": ["X"], "cik": [1], "period": [p], "filing_date": [pd.Timestamp("2016-05-10")]})
    hold = _hold("X", {"MEGA": 0.30, "SMALL": 0.25, "OTHER": 0.45})
    mw = pd.DataFrame({"period": [pd.Timestamp("2015-12-31")] * 3 + [p],
                       "cusip": ["MEGA", "SMALL", "OTHER", "SMALL"], "mkt_w": [0.10, 0.0001, 0.30, 0.9]})
    bi = tf.best_ideas(elig, hold, mw)
    assert bi.loc[bi.best, "cusip"].item() == "SMALL"                # 0.25 − 0.0001 > 0.30 − 0.10 > 0.45 − 0.30
    assert bi["best"].sum() == 1


def test_active_counts_filing_date_gating_and_staleness():
    sessions = pd.bdate_range("2016-05-02", "2016-12-30")
    ev = pd.DataFrame({"cik": [1, 1, 2], "filing_date": pd.to_datetime(["2016-05-13", "2016-08-12", "2016-05-13"]),
                       "symbol": ["AAA", "BBB", "AAA"]})
    c = tf.active_counts(ev, sessions, stale_days=135)
    # filed Fri 2016-05-13 → usable 2016-05-14 (Sat) → first session Mon 05-16
    assert c.loc["2016-05-13", "AAA"] == 0
    assert c.loc["2016-05-16", "AAA"] == 2
    # manager 1's next filing (08-12) enters on Mon 08-15 and replaces AAA with BBB
    assert c.loc["2016-08-12", "AAA"] == 2 and c.loc["2016-08-15", "AAA"] == 1
    assert c.loc["2016-08-15", "BBB"] == 1
    # manager 2 never files again: dropped 135 days after 05-13 (09-25, Sun → Mon 09-26)
    assert c.loc["2016-09-23", "AAA"] == 1 and c.loc["2016-09-26", "AAA"] == 0
    # truncating the event list at a date never changes counts before it (point-in-time)
    cut = tf.active_counts(ev[ev.filing_date <= "2016-06-30"], sessions, stale_days=135)
    pd.testing.assert_series_equal(cut.loc[:"2016-08-12", "AAA"], c.loc[:"2016-08-12", "AAA"])


def test_figi_candidates_prefer_us_composite():
    data = [{"ticker": "TWTR", "exchCode": "SW", "marketSector": "Equity"},
            {"ticker": "TWTRUSD", "exchCode": "XS", "marketSector": "Equity"},
            {"ticker": "TWTR", "exchCode": "SE", "marketSector": "Equity"}]
    assert tf.figi_candidates(data) == ["TWTR"]
    assert tf.figi_candidates([{"ticker": "BRK/B", "exchCode": "US"}, *data]) == ["BRK.B"]
    assert tf.figi_candidates([]) == []
    assert tf.figi_candidates([{"ticker": "COHRUSD", "exchCode": "XS", "marketSector": "Equity"},
                               {"ticker": "COHREUR", "exchCode": "XS", "marketSector": "Equity"}]) == ["COHR"]
    assert tf.figi_candidates([{"ticker": "CBS/AEUR", "exchCode": "XS", "marketSector": "Equity"}]) == ["CBS.A"]


def test_verify_mappings_keeps_only_price_matched_periods():
    days = pd.bdate_range("2016-01-01", "2019-12-31")
    reused = pd.Series(np.where(days < "2018-01-01", 50.0, 10.0), index=days)   # ticker reused in 2018
    obs = pd.DataFrame({"cusip": ["C1"] * 4, "period": pd.to_datetime(["2016-12-31", "2017-06-30", "2018-06-30",
                                                                       "2019-06-30"]),
                        "px_median": [50.5, 49.0, 50.0, 50.0]})
    out = tf.verify_mappings(obs, {"C1": ["NOPE", "TKR"]}, lambda t: reused if t == "TKR" else None)
    assert list(out["period"].dt.year) == [2016, 2017]
    assert set(out["symbol"]) == {"TKR"}


# ------------------------------------------------------------------ Wikipedia
def test_abnormal_attention_uses_only_past_days():
    days = pd.date_range("2015-07-01", "2016-12-31", freq="D")
    rng = np.random.default_rng(0)
    v = pd.DataFrame({"A": rng.poisson(100, len(days)).astype(float)}, index=days)
    sessions = pd.bdate_range("2016-06-01", "2016-12-30")
    full = wv.abnormal_attention(v, sessions)
    t = pd.Timestamp("2016-09-15")
    shocked = v.copy()
    shocked.loc[t:, "A"] = 1e6                                # day t and later: must not matter at t
    s2 = wv.abnormal_attention(shocked, sessions)
    assert s2.loc[t, "A"] == pytest.approx(full.loc[t, "A"])
    assert s2.loc[t + pd.Timedelta(days=1), "A"] > full.loc[t + pd.Timedelta(days=1), "A"] + 5
    # exact value at t: last 5 days t−5…t−1 vs t−260…t−20
    rec = v.loc[t - pd.Timedelta(days=5):t - pd.Timedelta(days=1), "A"].mean()
    base = v.loc[t - pd.Timedelta(days=260):t - pd.Timedelta(days=20), "A"].mean()
    assert full.loc[t, "A"] == pytest.approx(np.log1p(rec) - np.log1p(base))


def test_abnormal_attention_requires_history_and_level():
    days = pd.date_range("2015-07-01", "2016-12-31", freq="D")
    v = pd.DataFrame({"new": 0.0, "tiny": 2.0}, index=days)
    v.loc["2016-06-01":, "new"] = 500.0                       # article appears mid-2016
    a = wv.abnormal_attention(v, pd.bdate_range("2016-07-01", "2016-12-30"))
    assert a["new"].isna().all()                              # < 200 baseline days
    assert a["tiny"].isna().all()                             # baseline mean < 10 views/day


def test_map_instruments_cik_first_ticker_fallback():
    inst = pd.DataFrame({"base": ["AAA", "BBB", "CCC", "CCC"], "cik": [11, pd.NA, pd.NA, pd.NA]},
                        index=["AAA", "BBB", "CCC~20170101", "CCC"])
    by_cik = pd.DataFrame({"cik": [11, 11], "item": ["Q2", "Q1"], "title": ["Zeta Corp", "Alpha Corp"]})
    by_tk = pd.DataFrame({"ticker": ["AAA", "BBB", "CCC"], "exchange": "NYSE", "item": ["Q2", "Q5", "Q6"],
                          "title": ["Zeta Corp", "Bravo Inc", "Charlie plc"]})
    m = wv.map_instruments(inst, by_cik, by_tk)
    assert m.loc["AAA", "title"] == "Zeta Corp" and m.loc["AAA", "source"] == "cik"   # item with matching ticker
    assert m.loc["BBB", "title"] == "Bravo Inc" and m.loc["BBB", "source"] == "ticker"
    assert m.loc["CCC~20170101", "source"] == "unmapped"      # old segment: ticker may be reused
    assert m.loc["CCC", "title"] == "Charlie plc"


def test_parse_wikidata_rows():
    rows = [{"item": "http://www.wikidata.org/entity/Q312", "cik": "0000320193",
             "article": "https://en.wikipedia.org/wiki/Apple_Inc."}]
    df = wv.parse_cik_rows(rows)
    assert df.iloc[0]["cik"] == 320193 and df.iloc[0]["title"] == "Apple Inc."
    tr = wv.parse_ticker_rows([{"item": "Q1", "ticker": "brk-b", "ex": "http://www.wikidata.org/entity/Q13677",
                                "article": "https://en.wikipedia.org/wiki/Berkshire_Hathaway"}])
    assert tr.iloc[0]["ticker"] == "BRK.B" and tr.iloc[0]["exchange"] == "NYSE"


# ------------------------------------------------------------------ evaluation helpers
def _panel(days, n=60, seed=1):
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 0.01, (len(days), n))
    return pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=days, columns=[f"S{i}" for i in range(n)])


def test_monthly_ic_perfect_signal_and_dev_guard():
    days = pd.bdate_range("2016-01-01", "2016-12-30")
    close = _panel(days)
    me = close.resample("ME").last().index
    me_sessions = close.groupby(close.index.to_period("M")).tail(1).index
    fwd = close.loc[me_sessions].shift(-1) / close.loc[me_sessions] - 1
    signal = fwd.reindex(days)                                   # cheating signal = future return
    members = pd.DataFrame(True, index=days, columns=close.columns)
    ic = monthly_ic(signal, close, members)
    assert ic["summary"]["mean"] == pytest.approx(1.0)
    assert ic["summary"]["n_months"] == len(me) - 1              # last month has no forward return
    late = _panel(pd.bdate_range("2022-06-01", "2023-02-28"))
    with pytest.raises(HoldoutViolation):
        monthly_ic(late, late, pd.DataFrame(True, index=late.index, columns=late.columns))


def test_tranche_weights_and_spreads():
    d = pd.bdate_range("2016-01-01", periods=6, freq="W-FRI")
    w = pd.DataFrame({"A": [1, 0, 0, 0, 0, 0], "B": [0, 1, 1, 1, 1, 1]}, index=d, dtype=float)
    t = tranche_weights(w, 4)
    assert t.iloc[0].tolist() == [0.25, 0.0] and t.iloc[3].tolist() == [0.25, 0.75] and t.iloc[4]["A"] == 0
    days = pd.bdate_range("2016-01-01", "2016-12-30")
    close = _panel(days)
    weekly = close.groupby(close.index.to_period("W-FRI")).tail(1).index
    sig = (close.loc[weekly].shift(-1) / close.loc[weekly])          # future → positive spread
    sp = quintile_spreads(sig, close, weekly, {"1w": 1})
    assert sp["1w"]["mean_bps"] > 0 and sp["1w"]["t"] > 5
