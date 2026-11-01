"""E-FRI8K helpers: item parsing, NYSE holiday calendar, timing groups (DST), header acceptance time,
5.02 departure rule, event rows, and the no-look-ahead classification/CAR split."""
from __future__ import annotations

import gzip

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import events as BE
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import events as E

HOL = E.nyse_holidays(2015, 2023)

# NYSE full-day closures 2016–2022 (published calendars)
NYSE_2016_2022 = """
2016-01-01 2016-01-18 2016-02-15 2016-03-25 2016-05-30 2016-07-04 2016-09-05 2016-11-24 2016-12-26
2017-01-02 2017-01-16 2017-02-20 2017-04-14 2017-05-29 2017-07-04 2017-09-04 2017-11-23 2017-12-25
2018-01-01 2018-01-15 2018-02-19 2018-03-30 2018-05-28 2018-07-04 2018-09-03 2018-11-22 2018-12-05 2018-12-25
2019-01-01 2019-01-21 2019-02-18 2019-04-19 2019-05-27 2019-07-04 2019-09-02 2019-11-28 2019-12-25
2020-01-01 2020-01-20 2020-02-17 2020-04-10 2020-05-25 2020-07-03 2020-09-07 2020-11-26 2020-12-25
2021-01-01 2021-01-18 2021-02-15 2021-04-02 2021-05-31 2021-07-05 2021-09-06 2021-11-25 2021-12-24
2022-01-17 2022-02-21 2022-04-15 2022-05-30 2022-06-20 2022-07-04 2022-09-05 2022-11-24 2022-12-26
""".split()


def test_parse_items():
    assert E.parse_items("5.02,9.01") == {"5.02", "9.01"}
    assert E.parse_items("Item 2.06; Item 9.01") == {"2.06", "9.01"}
    assert E.parse_items(None) == frozenset()
    assert E.parse_items("") == frozenset()


def test_nyse_holidays_match_published_calendar():
    got = E.nyse_holidays(2016, 2022)
    assert list(got) == list(pd.DatetimeIndex(NYSE_2016_2022))
    assert pd.Timestamp("2021-12-31") not in got           # New Year 2022 on a Saturday: no Friday closure
    assert pd.Timestamp("2021-06-18") not in got           # Juneteenth only from 2022


def test_holiday_eve_and_early_close():
    assert E.is_holiday_eve(pd.Timestamp("2018-11-21"), HOL)   # Wed before Thanksgiving
    assert E.is_holiday_eve(pd.Timestamp("2019-04-18"), HOL)   # Thu before Good Friday
    assert E.is_holiday_eve(pd.Timestamp("2018-12-04"), HOL)   # before the Bush closure
    assert E.is_holiday_eve(pd.Timestamp("2016-01-15"), HOL)   # Friday before MLK Monday
    assert not E.is_holiday_eve(pd.Timestamp("2018-11-20"), HOL)
    assert not E.is_holiday_eve(pd.Timestamp("2018-11-22"), HOL)   # the holiday itself is not a session
    assert E.possible_early_close(pd.Timestamp("2018-11-23"), HOL)
    assert E.possible_early_close(pd.Timestamp("2019-07-03"), HOL)
    assert E.possible_early_close(pd.Timestamp("2018-12-24"), HOL)
    assert not E.possible_early_close(pd.Timestamp("2018-12-26"), HOL)


@pytest.mark.parametrize("utc, group", [
    ("2018-03-09T21:30:00.000Z", "dump"),     # Fri 16:30 EST (before DST starts 03-11)
    ("2018-03-16T20:30:00.000Z", "dump"),     # Fri 16:30 EDT (after DST starts)
    ("2018-03-16T19:59:59.000Z", None),       # Fri 15:59:59 EDT: market hours, Friday → neither group
    ("2018-11-02T20:05:00.000Z", "dump"),     # Fri 16:05 EDT (DST ends 11-04)
    ("2018-11-09T20:05:00.000Z", None),       # Fri 15:05 EST
    ("2018-11-09T21:00:00.000Z", "dump"),     # Fri 16:00:00 EST exactly
    ("2018-11-21T22:00:00.000Z", "dump"),     # Wed 17:00 EST, eve of Thanksgiving
    ("2018-11-20T22:00:00.000Z", None),       # Tue 17:00: ordinary evening
    ("2018-11-20T15:00:00.000Z", "weekday"),  # Tue 10:00 EST
    ("2018-07-11T13:29:59.000Z", None),       # Wed 09:29:59 EDT: pre-open
    ("2018-07-11T13:30:00.000Z", "weekday"),  # Wed 09:30:00 EDT
    ("2019-07-03T14:00:00.000Z", None),       # Wed 10:00 on a possible early-close day
    ("2018-11-23T15:00:00.000Z", None),       # day after Thanksgiving (Friday) 10:00
])
def test_timing_group_from_utc_json_is_dst_aware(utc, group):
    block = {"accessionNumber": ["a"], "form": ["8-K"], "filingDate": [utc[:10]], "acceptanceDateTime": [utc],
             "items": ["5.02"], "primaryDocument": ["d.htm"]}
    ts = E.parse_submissions_block(block, 1)["accepted_ts"].iloc[0]
    assert E.timing_group(ts, HOL) == group


def test_header_acceptance_to_the_second(tmp_path):
    hdr = ("<SEC-DOCUMENT>0000000001-18-000001.txt : 20180312\n<SEC-HEADER>0000000001-18-000001.hdr.sgml\n"
           "<ACCEPTANCE-DATETIME>20180309163005\nACCESSION NUMBER:\t\t0000000001-18-000001\n"
           "CONFORMED SUBMISSION TYPE:\t8-K\n</SEC-HEADER>\n")
    p = tmp_path / "hdr8k" / "0000000001-18-000001.gz"
    p.parent.mkdir(parents=True)
    p.write_bytes(gzip.compress(hdr.encode()))
    ts = E.fetch_acceptance(None, 1, "0000000001-18-000001", cache_dir=tmp_path)   # cache hit: no client used
    assert ts == pd.Timestamp("2018-03-09 16:30:05")
    assert E.timing_group(ts, HOL) == "dump"
    assert pd.isna(E.parse_sec_header("no header")["accepted_ts"])


DEPART = ("Item 5.02 Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain "
          "Officers; Compensatory Arrangements of Certain Officers. On March 9, 2018, John Q. Smith informed the "
          "Board that he will resign as President and Chief Operating Officer, effective March 31, 2018. "
          "Item 9.01 Financial Statements and Exhibits.")
APPOINT = ("Item 5.02 Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain "
           "Officers; Compensatory Arrangements of Certain Officers. On March 9, 2018, the Board appointed Jane "
           "Roe as a director, effective immediately. Item 9.01 Financial Statements and Exhibits.")
PAY = ("Item 5.02 Departure of Directors or Certain Officers; Compensatory Arrangements. The Company entered into "
       "an amended employment agreement with the CEO. In the event of his resignation for good reason, he will "
       "receive 12 months of salary. Item 9.01 Exhibits.")


def test_departure_502_rule():
    assert E.departure_502(E.item_section(DEPART, "5.02"))
    assert not E.departure_502(E.item_section(APPOINT, "5.02"))   # heading words don't count
    assert not E.departure_502(E.item_section(PAY, "5.02"))       # contractual hypothetical
    assert E.bad_news_items(frozenset({"5.02", "9.01"}), lambda: DEPART) == ["5.02"]
    assert E.bad_news_items(frozenset({"5.02", "9.01"}), lambda: APPOINT) == []
    assert E.bad_news_items(frozenset({"2.06", "5.02"}), lambda: APPOINT) == ["2.06"]
    assert E.bad_news_items(frozenset({"2.02", "2.06"}), lambda: DEPART) == []   # earnings 8-Ks excluded


def test_bad_8k_events_for_cik_header_first_then_json_fallback():
    subs = pd.DataFrame({
        "cik": 1, "accession": ["a1", "a2", "a3", "a4", "a5", "a6"],
        "form": ["8-K", "8-K", "8-K", "8-K/A", "10-Q", "8-K"],
        "filing_date": pd.to_datetime(["2018-03-12"] * 6),
        "accepted_ts": pd.to_datetime(["2018-03-09 16:30:00", "2018-03-13 11:00:00", "2018-03-14 11:00:00",
                                       "2018-03-09 17:00:00", "2018-03-09 17:00:00", "2018-03-15 12:00:00"]),
        "items": ["2.06,9.01", "5.02", "2.02,2.06", "2.06", "", "5.02,9.01"],
        "primary_doc": ["d1.htm", "d2.htm", "d3.htm", "d4.htm", "d5.htm", "d6.htm"],
    })
    texts = {"a2": DEPART, "a6": APPOINT}
    calls = []

    def text_fn(cik, acc, doc):
        calls.append(acc)
        return texts.get(acc, "")

    def accept_fn(cik, acc):
        return pd.Timestamp("2018-03-09 16:30:07") if acc == "a1" else pd.NaT

    rows = E.bad_8k_events_for_cik(1, subs, HOL, text_fn, accept_fn)
    by = {r["accession"]: r for r in rows}
    assert set(by) == {"a1", "a2"}                     # 2.02 dropped, 8-K/A and 10-Q ignored, appointment-only 5.02
    assert by["a1"]["accepted_ts"] == pd.Timestamp("2018-03-09 16:30:07")
    assert by["a1"]["fields"]["ts_source"] == "header" and by["a1"]["fields"]["group"] == "dump"
    assert by["a2"]["fields"]["ts_source"] == "json" and by["a2"]["fields"]["group"] == "weekday"
    assert by["a2"]["fields"]["bad_items"] == ["5.02"]
    assert "a1" not in calls                           # documents fetched only for 5.02s
    late = subs.iloc[[0]].assign(accepted_ts=pd.Timestamp("2022-12-30 17:00:00"))
    with pytest.raises(HoldoutViolation):
        E.bad_8k_events_for_cik(1, late, HOL, text_fn, lambda c, a: pd.Timestamp("2023-01-03 08:00:00"))


def test_classification_uses_only_next_session_and_car_starts_after_it():
    idx = pd.bdate_range("2018-01-01", periods=60)
    c = pd.Series(100.0, index=idx)
    o = c.copy()
    entry = 30
    # Friday-night news: the Monday gap is NOT in the reaction (bought at Monday open)
    o.iloc[entry:] = 90.0
    c.iloc[entry:] = 90.0
    c.iloc[entry:] = 85.5            # Monday open→close −5%, then flat
    o.iloc[entry + 1:] = 85.5
    for k in range(entry + 6, len(idx)):   # drift starting 6 sessions after
        c.iloc[k] = 85.5 * 0.99 ** (k - entry - 5)
        o.iloc[k] = c.iloc[k - 1]
    b = pd.DataFrame({"SPY": pd.Series(100.0, index=idx)})
    ev = pd.DataFrame({"instrument": ["X"], "entry": [idx[entry]], "bench": ["SPY"]})
    paths, st = BE.abnormal_paths(ev, pd.DataFrame({"X": o}), pd.DataFrame({"X": c}), b, b, max_h=16)
    assert st["ok"].iloc[0]
    assert paths[0, 0] == pytest.approx(-0.05)                      # reaction = day 1 open→close only
    w = BE.window_cars(paths, 1, (5, 15))
    assert w["car_5"].iloc[0] == pytest.approx(0.0)                 # day-1 move not double counted
    assert w["car_15"].iloc[0] == pytest.approx(np.sum([0.99 ** k / 0.99 ** (k - 1) - 1 for k in range(1, 11)]))
    # changing prices after the classification close leaves the reaction unchanged
    c2 = c.copy()
    c2.iloc[entry + 1:] *= 1.5
    p2, _ = BE.abnormal_paths(ev, pd.DataFrame({"X": o}), pd.DataFrame({"X": c2}), b, b, max_h=16)
    assert p2[0, 0] == pytest.approx(paths[0, 0])
    # a window that runs past the panel is NaN, not truncated
    ev_late = ev.assign(entry=[idx[50]])
    p3, _ = BE.abnormal_paths(ev_late, pd.DataFrame({"X": o}), pd.DataFrame({"X": c}), b, b, max_h=16)
    assert np.isnan(BE.window_cars(p3, 1, (15,))["car_15"].iloc[0])


def test_clustered_diff_t_is_difference_in_means():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 0.05, 400)
    d = np.r_[np.ones(100, bool), np.zeros(300, bool)]
    x[d] -= 0.03
    g = np.repeat(np.arange(40), 10)
    diff, t, G = BE.clustered_diff_t(x, d, g)
    assert diff == pytest.approx(x[d].mean() - x[~d].mean())
    assert G == 40 and t < -2
    # one group only → NaN
    assert np.isnan(BE.clustered_diff_t(x[:50], d[:50], g[:50])[1])
