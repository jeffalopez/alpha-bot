"""EDGAR event parsing (offline fixtures) and the event-study harness: timing, no look-ahead, CAR math."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import events as BE
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import events as E

# ---------------------------------------------------------------------- fixtures
MASTER = """Description:           Master Index of EDGAR Dissemination Feed
Last Data Received:    June 30, 2018

CIK|Company Name|Form Type|Date Filed|Filename
--------------------------------------------------------------------------------
1000683|BLONDER TONGUE LABORATORIES INC|SC 13D|2018-05-23|edgar/data/1000683/0001307942-18-000016.txt
1007620|PALLE ROBERT J JR|SC 13D|2018-05-23|edgar/data/1007620/0001307942-18-000016.txt
1000045|NICHOLAS FINANCIAL INC|10-K|2018-06-27|edgar/data/1000045/0001193125-18-205637.txt
1000045|NICHOLAS FINANCIAL INC|SC 13G|2018-04-02|edgar/data/1000045/0001736213-18-000001.txt
"""


def submission(item4: str, form: str = "SC 13D", subject=(555, "TARGET CO"), filers=((777, "ACTIVIST LP"),),
               accepted: str = "20180523111930", acc: str = "0000000001-18-000001") -> str:
    fb = "".join(f"""FILED BY:\t\t

\tCOMPANY DATA:\t
\t\tCOMPANY CONFORMED NAME:\t\t\t{n}
\t\tCENTRAL INDEX KEY:\t\t\t{k:010d}

""" for k, n in filers)
    return f"""<SEC-DOCUMENT>{acc}.txt : 20180523
<SEC-HEADER>{acc}.hdr.sgml : 20180523
<ACCEPTANCE-DATETIME>{accepted}
ACCESSION NUMBER:\t\t{acc}
CONFORMED SUBMISSION TYPE:\t{form}
PUBLIC DOCUMENT COUNT:\t\t2
FILED AS OF DATE:\t\t20180523

SUBJECT COMPANY:\t

\tCOMPANY DATA:\t
\t\tCOMPANY CONFORMED NAME:\t\t\t{subject[1]}
\t\tCENTRAL INDEX KEY:\t\t\t{subject[0]:010d}

{fb}</SEC-HEADER>
<DOCUMENT>
<TYPE>{form}
<SEQUENCE>1
<FILENAME>d13.htm
<TEXT>
<html><body><p>SCHEDULE 13D</p><p><b>Item 3. Source of Funds.</b> Working capital.</p>
<p><b>Item 4. Purpose of Transaction.</b></p><p>{item4}</p>
<p><b>Item 5. Interest in Securities of the Issuer.</b> 9.9% of the shares.</p></body></html>
</TEXT>
</DOCUMENT>
<DOCUMENT>
<TYPE>EX-99.1
<TEXT>We intend to nominate directors.</TEXT>
</DOCUMENT>
"""


ACTIVIST_ITEM4 = ("The Reporting Persons believe the Issuer's shares are undervalued and intend to engage in "
                  "discussions with management and the Board regarding board representation and strategic "
                  "alternatives, including a sale of the Company.")
PASSIVE_ITEM4 = ("The Reporting Persons acquired the shares for investment purposes. Except as set forth herein, "
                 "they have no plans relating to (d) any change in the present board of directors or management "
                 "of the issuer, including any plans to change the number of directors.")
DEAL_ITEM4 = ("The Reporting Person entered into a Voting Agreement in connection with the Agreement and Plan of "
              "Merger and may seek board representation.")


# ---------------------------------------------------------------------- master index and header
def test_parse_master_index_filters_forms_and_extracts_accession():
    df = E.parse_master_index(MASTER, {"SC 13D", "SC 13G"})
    assert list(df["form"]) == ["SC 13D", "SC 13D", "SC 13G"]
    assert df["accession"].iloc[0] == "0001307942-18-000016"
    assert df["date_filed"].iloc[0] == pd.Timestamp("2018-05-23")


def test_parse_sec_header_eastern_acceptance_and_parties():
    h = E.parse_sec_header(submission(ACTIVIST_ITEM4, filers=((777, "A LP"), (778, "A GP"))))
    assert h["accepted_ts"] == pd.Timestamp("2018-05-23 11:19:30")
    assert h["form"] == "SC 13D"
    assert h["subject"] == (555, "TARGET CO")
    assert [k for k, _ in h["filers"]] == [777, 778]


def test_13d_activist_filter_scans_item4_only():
    a = E.parse_13d_submission(submission(ACTIVIST_ITEM4))
    assert a["activist"] and not a["deal"]
    want = {"undervalued", "discussions", "board_seat", "strategic_alternatives", "sale_of_company"}
    assert want <= set(a["keywords"])
    # boilerplate clause (d) is not board-change intent; the exhibit's "nominate" is outside Item 4
    p = E.parse_13d_submission(submission(PASSIVE_ITEM4))
    assert not p["activist"] and p["keywords"] == []
    d = E.parse_13d_submission(submission(DEAL_ITEM4))
    assert d["deal"] and not d["activist"]


def test_extract_item4_skips_table_of_contents():
    text = ("Table of contents Item 4. Purpose of Transaction Item 5. Interest in Securities "
            "Item 4. Purpose of Transaction " + "x " * 60 + "We are undervalued. Item 5. Interest in Securities 5%")
    assert "undervalued" in E.extract_item4(text)


def _index_rows(rows):
    df = pd.DataFrame(rows, columns=["cik", "form", "date_filed", "accession"])
    df["date_filed"] = pd.to_datetime(df["date_filed"])
    df["company"], df["filename"] = "", ""
    return df


def test_activist_events_13g_exclusion_and_repeat_count_are_point_in_time():
    index = _index_rows([
        (777, "SC 13G", "2015-03-01", "g1"), (900, "SC 13G", "2015-03-01", "g1"),      # 777 filed a 13G before
        (777, "SC 13D", "2015-01-01", "d1"), (901, "SC 13D", "2015-01-01", "d1"),      # prior 13D, other subject
        (777, "SC 13D", "2015-06-01", "d2"), (902, "SC 13D", "2015-06-01", "d2"),
        (777, "SC 13D", "2016-01-01", "d3"), (555, "SC 13D", "2016-01-01", "d3"),      # same subject: not counted
        (777, "SC 13D", "2019-01-01", "d9"), (903, "SC 13D", "2019-01-01", "d9"),      # later: not counted
        (888, "SC 13G", "2019-01-01", "g9"), (904, "SC 13G", "2019-01-01", "g9"),      # 888's 13G is AFTER
    ])
    p1 = E.parse_13d_submission(submission(ACTIVIST_ITEM4, accepted="20180523111930", acc="0000000001-18-000001"))
    p2 = E.parse_13d_submission(submission(ACTIVIST_ITEM4, filers=((888, "NEW LP"),), subject=(556, "T2"),
                                           accepted="20180601170000", acc="0000000001-18-000002"))
    p3 = E.parse_13d_submission(submission(PASSIVE_ITEM4, subject=(557, "T3"), acc="0000000001-18-000003"))
    parsed = pd.DataFrame([p1, p2, p3])
    ev = E.activist_13d_events(parsed, index, issuer_ciks=set())
    assert list(ev["accession"]) == ["0000000001-18-000001", "0000000001-18-000002"]          # passive one dropped
    f1, f2 = ev["fields"].iloc[0], ev["fields"].iloc[1]
    assert f1["filed_13g_before"] and f1["prior_13d"] == 2 and f1["repeat"]
    assert not f2["filed_13g_before"] and f2["prior_13d"] == 0 and not f2["repeat"]
    # a filer CIK that is itself an issuer is treated as a probable 13G subject
    ev2 = E.activist_13d_events(parsed, index, issuer_ciks={777})
    assert not ev2["fields"].iloc[0]["filed_13g_before"]
    allv = E.activist_13d_events(parsed, index, require_activist=False)
    assert set(allv["event_type"]) == {"activist_13d", "sc13d_other"}


def test_holdout_lock_on_index_and_events():
    with pytest.raises(HoldoutViolation):
        E.quarters(end=pd.Timestamp("2023-03-31"))
    with pytest.raises(HoldoutViolation):
        E.load_master_index(2023, 1)
    ev = pd.DataFrame({"accepted_ts": pd.to_datetime(["2022-12-30 10:00", "2023-01-03 08:00"])})
    assert len(E.clip_events(ev)) == 1


# ---------------------------------------------------------------------- submissions and 8-K rules
def test_submissions_acceptance_is_utc_converted_to_eastern():
    block = {"accessionNumber": ["0001307942-18-000016", "x-2"], "form": ["SC 13D", "8-K"],
             "filingDate": ["2018-05-23", "2018-12-03"],
             "acceptanceDateTime": ["2018-05-23T15:19:30.000Z", "2018-12-03T21:05:00.000Z"],
             "items": ["", "5.02,9.01"], "primaryDocument": ["a.htm", "b.htm"]}
    df = E.parse_submissions_block(block, 1000683)
    assert df["accepted_ts"].iloc[0] == pd.Timestamp("2018-05-23 11:19:30")   # EDT = UTC−4
    assert df["accepted_ts"].iloc[1] == pd.Timestamp("2018-12-03 16:05:00")   # EST = UTC−5


AUD_RESIGN = ("Item 4.01 Changes in Registrant's Certifying Accountant. (a) Resignation / Dismissal of "
              "independent registered public accounting firm. On March 3, 2019, BDO USA, LLP informed the "
              "Company that it resigned as the Company's independent registered public accounting firm. "
              "Item 9.01 Exhibits. Mr. Smith resigned as a director.")
AUD_DISMISS = ("Item 4.01 Changes in Registrant's Certifying Accountant. (a) Resignation / Dismissal of "
               "independent registered public accounting firm. On March 3, 2019, the Audit Committee approved "
               "the dismissal of KPMG LLP. Item 9.01 Exhibits.")
CFO_NO_SUCC = ("Item 5.02 Departure of Directors or Certain Officers. On May 1, 2019, Jane B. Doe notified the "
               "Company of her resignation as Chief Financial Officer, effective May 31, 2019. The Company has "
               "commenced a search for a successor. Item 9.01 Exhibits. SIGNATURES John Roe, Chief Financial "
               "Officer, was appointed.")
CFO_SUCC = ("Item 5.02 Departure of Directors or Certain Officers. On January 3, 2020, Brian B. Yoor, Executive "
            "Vice President and Chief Financial Officer, informed the Company that he will retire. On January 7, "
            "2020, the Board appointed Robert E. Funck, Jr., 58, as Chief Financial Officer.")


def test_item_section_and_auditor_rule():
    assert E.auditor_resigned(E.item_section(AUD_RESIGN, "4.01"))
    assert not E.auditor_resigned(E.item_section(AUD_DISMISS, "4.01"))   # heading boilerplate alone
    assert "director" not in E.item_section(AUD_RESIGN, "4.01")
    assert E.auditor_resigned("Grant Thornton declined to stand for re-appointment for fiscal 2020.")


def test_cfo_departure_without_successor():
    assert E.cfo_departure_without_successor(E.item_section(CFO_NO_SUCC, "5.02"))["flag"]
    r = E.cfo_departure_without_successor(E.item_section(CFO_SUCC, "5.02"))
    assert r["departure"] and r["successor_named"] and not r["flag"]
    # sentence splitter keeps initials / Jr. inside the sentence
    assert len(E.sentences("Brian B. Yoor will retire. Robert E. Funck, Jr. was appointed.")) == 2


def test_going_concern_language_ignores_boilerplate_and_hypotheticals():
    asu = ("ASU 2014-15 requires management to evaluate whether there is substantial doubt about an entity's "
           "ability to continue as a going concern.")
    risk = "Continued losses could raise substantial doubt about our ability to continue as a going concern."
    real = ("These conditions raise substantial doubt about the Company's ability to continue as a going concern. "
            "The financial statements do not include any adjustments.")
    assert not E.going_concern_language(asu)
    assert not E.going_concern_language(risk)
    assert E.going_concern_language(real)
    assert E.going_concern_language("Management's plans alleviated the substantial doubt about going concern.")


def test_red_flag_events_for_cik_with_fake_text():
    subs = pd.DataFrame({
        "cik": 1, "accession": ["a", "b", "c", "d", "e", "f"],
        "form": ["8-K", "8-K", "NT 10-K", "10-K", "8-K", "NT 10-Q"],
        "filing_date": pd.to_datetime(["2018-01-02", "2018-02-02", "2018-03-02", "2019-03-01", "2018-05-01",
                                       "2015-05-01"]),
        "accepted_ts": pd.to_datetime(["2018-01-02 17:00", "2018-02-02 08:00", "2018-03-02 16:30",
                                       "2019-03-01 07:00", "2018-05-01 12:00", "2015-05-01 12:00"]),
        "items": ["4.01,9.01", "5.02", "", "", "5.02", ""],
        "primary_doc": ["a.htm", "b.htm", "", "k.htm", "e.htm", ""]})
    texts = {"a": AUD_RESIGN, "b": CFO_NO_SUCC, "e": CFO_SUCC, "d": "These conditions raise substantial doubt "
             "about the Company's ability to continue as a going concern."}
    gc = pd.DataFrame({"accession": ["d"], "cik": [1], "file_date": [pd.Timestamp("2019-03-01")], "doc": ["k.htm"]})
    ev = E.red_flag_events_for_cik(1, subs, None, gc, text_fn=lambda k, a, d, full=False: texts.get(a, ""))
    types = sorted(r["event_type"] for r in ev)
    assert types == ["auditor_resign", "cfo_exit_no_successor", "going_concern", "late_filing"]  # 2015 NT ignored
    assert all(r["accepted_ts"] >= pd.Timestamp("2016-01-01") for r in ev)


def test_lockup_events():
    subs = pd.DataFrame({"form": ["424B4", "424B4"], "accession": ["ipo", "follow"],
                         "filing_date": pd.to_datetime(["2019-05-09", "2019-11-01"])})
    ev = E.lockup_events(subs, pd.Timestamp("2019-05-10"), 9)
    assert len(ev) == 1 and ev[0]["fields"]["expiry"] == pd.Timestamp("2019-11-05")
    assert ev[0]["accepted_ts"] == pd.Timestamp("2019-10-06")
    assert E.lockup_events(subs, pd.Timestamp("2016-01-04"), 9) == []   # first bar far from the 424B4: no IPO


def test_map_ticker_prefers_universe_then_insider_then_current_map():
    um = pd.DataFrame({"cik": [10], "first": [pd.Timestamp("2016-01-04")], "last": [pd.Timestamp("2022-12-30")]},
                      index=["AAA"])
    ins = pd.DataFrame({"issuer_cik": [20, 20], "ticker": ["OLD", "BBB"],
                        "first": pd.to_datetime(["2016-01-01", "2019-01-01"]),
                        "last": pd.to_datetime(["2018-12-31", "2022-12-31"]), "n": [5, 9]})
    cm = pd.DataFrame({"ticker": ["CCC"], "cik": [30]})
    spans = pd.DataFrame({"first": pd.to_datetime(["2016-01-04", "2016-01-04", "2016-01-04", "2016-01-04"]),
                          "last": pd.to_datetime(["2018-12-31", "2022-12-30", "2017-06-30", "2022-12-30"])},
                         index=["OLD", "BBB", "CCC~20170630", "CCC"])
    src = E.TickerSources(um, ins, cm, spans)
    assert E.map_ticker(10, pd.Timestamp("2018-05-01"), src) == ("AAA", "universe")
    assert E.map_ticker(20, pd.Timestamp("2017-05-01"), src) == ("OLD", "insider")
    assert E.map_ticker(20, pd.Timestamp("2020-05-01"), src) == ("BBB", "insider")
    assert E.map_ticker(30, pd.Timestamp("2017-01-10"), src) == ("CCC~20170630", "ticker_map")  # older segment
    assert E.map_ticker(99, pd.Timestamp("2017-01-10"), src) == (None, "unmapped")


# ---------------------------------------------------------------------- harness: timing
SESS = pd.bdate_range("2018-01-01", "2018-03-30")


def test_entry_session_next_open_after_acceptance():
    ts = pd.to_datetime(["2018-01-03 08:59", "2018-01-03 09:00", "2018-01-03 09:01", "2018-01-03 16:30",
                         "2018-01-05 20:00", "2018-01-06 11:00"])
    e = BE.entry_sessions(ts, SESS)
    assert list(e) == list(pd.to_datetime(["2018-01-03", "2018-01-03", "2018-01-04", "2018-01-04",
                                           "2018-01-08", "2018-01-08"]))
    assert BE.entry_sessions(pd.to_datetime(["2018-03-30 12:00"]), SESS).isna().all()


def test_known_session_is_first_close_after_acceptance():
    ts = pd.to_datetime(["2018-01-03 15:59", "2018-01-03 16:00", "2018-01-05 18:00"])
    assert list(BE.known_sessions(ts, SESS)) == list(pd.to_datetime(["2018-01-03", "2018-01-04", "2018-01-08"]))


# ---------------------------------------------------------------------- harness: CAR math
def _panel(n=60, start="2018-01-01"):
    idx = pd.bdate_range(start, periods=n)
    return idx


def test_car_math_simple_paths():
    idx = _panel()
    stock_c = pd.Series(100 * 1.01 ** np.arange(1, len(idx) + 1), index=idx)
    stock_o = stock_c / 1.01          # each day opens at the prior close: day-1 open→close = +1%
    bench_c = pd.Series(100.0, index=idx)
    bench_o = bench_c.copy()
    opens, closes = pd.DataFrame({"X": stock_o}), pd.DataFrame({"X": stock_c})
    ev = pd.DataFrame({"instrument": ["X"], "entry": [idx[25]], "bench": ["SPY"]})
    out = BE.event_cars(ev, opens, closes, pd.DataFrame({"SPY": bench_o}), pd.DataFrame({"SPY": bench_c}),
                        horizons=(5, 20, 60))
    assert out["ok"].iloc[0]
    assert out["car_5"].iloc[0] == pytest.approx(0.05)
    assert out["car_20"].iloc[0] == pytest.approx(0.20)
    assert np.isnan(out["car_60"].iloc[0])        # needs sessions past the panel end
    # benchmark moving the same way → zero abnormal return
    out2 = BE.event_cars(ev, opens, closes, pd.DataFrame({"SPY": stock_o}), pd.DataFrame({"SPY": stock_c}),
                         horizons=(5,))
    assert out2["car_5"].iloc[0] == pytest.approx(0.0)


def test_no_lookahead_and_entry_at_open():
    idx = _panel()
    c = pd.Series(100.0, index=idx)
    o = c.copy()
    ev = pd.DataFrame({"instrument": ["X"], "entry": [idx[30]], "bench": ["SPY"]})
    b = pd.DataFrame({"SPY": pd.Series(50.0, index=idx)})

    def car(op, cl):
        return BE.event_cars(ev, pd.DataFrame({"X": op}), pd.DataFrame({"X": cl}), b, b, horizons=(5,))["car_5"].iloc[0]
    base = car(o, c)
    assert base == pytest.approx(0.0)
    # anything before the entry open is irrelevant (e.g. the announcement-day jump)
    c2 = c.copy()
    c2.iloc[:30] = 80.0
    assert car(o, c2) == pytest.approx(base)
    # a gap at the entry open is NOT captured: we buy at that open
    o3, c3 = o.copy(), c.copy()
    o3.iloc[30:] = 110.0
    c3.iloc[30:] = 110.0
    assert car(o3, c3) == pytest.approx(0.0)
    # the entry-day move from open to close IS captured
    o4 = o.copy()
    o4.iloc[30] = 95.0
    assert car(o4, c) == pytest.approx(100 / 95 - 1)


def test_delisted_stock_abnormal_zero_after_last_bar_and_filters():
    idx = _panel()
    c = pd.Series(100.0, index=idx)
    c.iloc[33:] = np.nan
    c.iloc[32] = 90.0
    o = c.copy()
    o.iloc[32] = 100.0
    b = pd.DataFrame({"SPY": pd.Series(100 * 1.001 ** np.arange(len(idx)), index=idx)})
    ev = pd.DataFrame({"instrument": ["X", "X", "X"], "entry": [idx[30], idx[5], idx[40]], "bench": ["SPY"] * 3})
    out = BE.event_cars(ev, pd.DataFrame({"X": o}), pd.DataFrame({"X": c}), b, b.copy(), horizons=(5, 10))
    first = out.iloc[0]
    # stock: day1 0, day2 0, day3 −10%; bench +0.1%/day for 3 days (day1 open→close is 0 since open=close)
    assert first["ok"] and first["car_10"] == pytest.approx(first["car_5"])
    assert first["car_5"] == pytest.approx(-0.10 - 2 * 0.001, abs=1e-4)
    assert not out["ok"].iloc[1] and out["reason"].iloc[1] == "filter"         # < 20 sessions of history
    assert not out["ok"].iloc[2] and out["reason"].iloc[2] == "no_entry_bar"   # already delisted


def test_delisting_haircut_is_opt_in_and_booked_once_after_the_last_bar():
    from alpha_bot.backtest.delisting import EDGAR_HAIRCUTS, delisting_haircuts
    idx = _panel()
    c = pd.Series(100.0, index=idx)
    c.iloc[33:] = np.nan
    c.iloc[32] = 3.0                                                       # a sub-$5 failure
    o = c.copy()
    alive = pd.Series(100.0, index=idx)
    closes = pd.DataFrame({"X": c, "Y": alive})
    opens = pd.DataFrame({"X": o, "Y": alive})
    b = pd.DataFrame({"SPY": pd.Series(100.0, index=idx)})
    ev = pd.DataFrame({"instrument": ["X", "Y", "X"], "entry": [idx[30], idx[30], idx[25]], "bench": ["SPY"] * 3})
    base = BE.event_cars(ev, opens, closes, b, b, horizons=(5, 10))
    cuts = delisting_haircuts(closes, closes, end_reason=lambda s, d: "bankruptcy" if s == "X" else None,
                              haircut_by_reason=EDGAR_HAIRCUTS)
    assert cuts.to_dict() == {"X": 0.55}                                   # Y never ends: not in the table
    cut = BE.event_cars(ev, opens, closes, b, b, horizons=(5, 10), delist_haircut=cuts)
    # X: −97% on day 3 (100 → 3), then −55% on the session after its last bar; Y unchanged
    assert base["car_5"].iloc[0] == pytest.approx(-0.97)
    assert cut["car_5"].iloc[0] == pytest.approx(-0.97 - 0.55)
    assert cut["car_10"].iloc[0] == pytest.approx(cut["car_5"].iloc[0])     # booked once
    assert cut["car_5"].iloc[1] == base["car_5"].iloc[1] == 0.0
    # an entry whose 5-day window ends before the cash-out session only sees it at the longer horizon
    assert cut["car_5"].iloc[2] == pytest.approx(base["car_5"].iloc[2])
    assert cut["car_10"].iloc[2] == pytest.approx(base["car_10"].iloc[2] - 0.55)
    # default (no table) = the logged behavior, bit for bit
    p0, _ = BE.abnormal_paths(ev, opens, closes, b, b, 10)
    p1, _ = BE.abnormal_paths(ev, opens, closes, b, b, 10, delist_haircut=None)
    assert np.array_equal(p0, p1, equal_nan=True)
    # a name whose last bar is the panel's last session is not a delisting, whatever the table says
    p2, _ = BE.abnormal_paths(ev.iloc[[1]], opens, closes, b, b, 10, delist_haircut={"Y": 0.5})
    assert np.nansum(p2) == 0.0
    with pytest.raises(ValueError):
        BE.abnormal_paths(ev.iloc[[0]], opens, closes, b, b, 10, delist_haircut={"X": 1.5})


def test_panels_past_dev_are_refused():
    idx = pd.bdate_range("2022-12-01", "2023-01-10")
    p = pd.DataFrame({"X": 1.0}, index=idx)
    ev = pd.DataFrame({"instrument": ["X"], "entry": [idx[0]], "bench": ["X"]})
    with pytest.raises(HoldoutViolation):
        BE.abnormal_paths(ev, p, p, p, p)


def test_clustered_t_matches_manual_cr1():
    x = np.array([0.1, 0.3, -0.2, 0.5, 0.0, 0.2])
    g = ["a", "a", "b", "b", "c", "c"]
    mu, t, G = BE.clustered_t(x, g)
    u = np.array([0.1 + 0.3, -0.2 + 0.5, 0.0 + 0.2]) - 2 * x.mean()
    var = 3 / 2 * (u ** 2).sum() / 36
    assert G == 3 and mu == pytest.approx(x.mean()) and t == pytest.approx(x.mean() / np.sqrt(var))


def test_car_table_and_per_year_apply_costs():
    df = pd.DataFrame({"car_5": [0.011, 0.021, -0.009], "entry": pd.to_datetime(["2018-01-02", "2018-02-01",
                                                                                 "2019-01-02"]),
                       "month": ["2018-01", "2018-02", "2019-01"]})
    t = BE.car_table(df, horizons=(5,))
    assert t.loc[5, "n"] == 3 and t.loc[5, "mean"] == pytest.approx(0.023 / 3 - 0.001)
    py = BE.per_year(df, h=5)
    assert py.loc[2018, "events"] == 2 and py.loc[2019, "mean_car5"] == pytest.approx(-0.010)


def test_size_benchmark_and_rank_uses_prior_month_end():
    assert [BE.size_benchmark(r) for r in (1, 500, 501, 1500, 1501, np.nan, None)] == \
        ["SPY", "SPY", "IJH", "IJH", "IWM", "IWM", "IWM"]
    ranks = pd.DataFrame({"X": [10.0, 900.0]}, index=pd.to_datetime(["2018-01-31", "2018-02-28"]))
    assert BE.rank_at(ranks, "X", pd.Timestamp("2018-02-28")) == 10.0       # strictly before entry
    assert BE.rank_at(ranks, "X", pd.Timestamp("2018-03-01")) == 900.0
    assert np.isnan(BE.rank_at(ranks, "X", pd.Timestamp("2018-01-15")))


def test_veto_windows_and_mask():
    sess = pd.bdate_range("2018-01-01", "2018-06-29")
    uni = pd.DataFrame(True, index=sess, columns=["A", "B"])
    flags = pd.DataFrame({"instrument": ["A", "B"], "accepted_ts": pd.to_datetime(["2018-01-31 17:00",
                                                                                     "2018-03-01 10:00"]),
                          "event_type": ["late_filing", "lockup_expiry"],
                          "fields": [{}, {"expiry": pd.Timestamp("2018-03-31")}]})
    w = BE.veto_windows(flags, sess, days=60)
    assert w["known"].iloc[0] == pd.Timestamp("2018-02-01")       # after-close filing → next session's close
    assert w["until"].iloc[0] == pd.Timestamp("2018-04-02")
    assert w["until"].iloc[1] == pd.Timestamp("2018-04-30")       # lockup: expiry + 30d
    m, cells = BE.veto_mask(uni, w)
    assert m.at[pd.Timestamp("2018-01-31"), "A"] and not m.at[pd.Timestamp("2018-01-31") + pd.Timedelta(days=1), "A"]
    assert m.at[pd.Timestamp("2018-04-03"), "A"] and not m.at[pd.Timestamp("2018-04-30"), "B"]
    assert cells == int((~m).sum().sum())
