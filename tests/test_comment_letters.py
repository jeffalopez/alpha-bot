"""CL-1 comment-letter loader (dissemination dating, holdout lock) and the exit/avoid overlay."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import comment_letters as CL
from alpha_bot.strategies.rq_comment_letters import apply_exit, drifted_weights, event_exit_mask

DAILY = """Description:           Daily Index of EDGAR Dissemination Feed
Last Data Received:    Oct  5, 2015
Comments:              webmaster@sec.gov
Anonymous FTP:         ftp://ftp.sec.gov/edgar/

CIK|Company Name|Form Type|Date Filed|File Name
--------------------------------------------------------------------------------
320193|APPLE INC|CORRESP|20150401|edgar/data/320193/0001193125-15-115893.txt
320193|APPLE INC|UPLOAD|20150304|edgar/data/320193/0000000000-15-013496.txt
320193|APPLE INC|8-K|20151005|edgar/data/320193/0001193125-15-111111.txt
1050825|STEELCASE INC|CORRESP|20150903|edgar/data/1050825/0001050825-15-000129.txt
"""

HEADER = """<SEC-DOCUMENT>0000000000-15-013496.txt : 20151005
<SEC-HEADER>0000000000-15-013496.hdr.sgml : 20151005
<ACCEPTANCE-DATETIME>20150304170354
<PRIVATE-TO-PUBLIC>
ACCESSION NUMBER:		0000000000-15-013496
CONFORMED SUBMISSION TYPE:	UPLOAD
PUBLIC REFERENCE ACCESSION NUMBER:		0001193125-14-383437
</SEC-HEADER>
"""


def test_daily_index_dates_rows_by_dissemination_day():
    df = CL.parse_daily_index(DAILY, pd.Timestamp("2015-10-05"))
    assert set(df["form"]) == {"UPLOAD", "CORRESP"}
    assert (df["public_date"] == pd.Timestamp("2015-10-05")).all()
    assert df.loc[df["form"] == "UPLOAD", "letter_date"].iloc[0] == pd.Timestamp("2015-03-04")


def test_conversations_need_an_upload():
    df = CL.parse_daily_index(DAILY, pd.Timestamp("2015-10-05"))
    conv = CL.conversations(df)
    assert list(conv["cik"]) == [320193]          # Steelcase has a CORRESP only (e.g. acceleration request)
    r = conv.iloc[0]
    assert r["n_upload"] == 1 and r["n_corresp"] == 1 and r["public_date"] == pd.Timestamp("2015-10-05")


def test_upload_header_and_revrec():
    h = CL.parse_upload_header(HEADER)
    assert h["reference"] == "0001193125-14-383437"
    assert h["sec_document_date"] == pd.Timestamp("2015-10-05") and h["private_to_public"]
    assert CL.is_revrec("Please tell us how your revenue  recognition policy ...")
    assert CL.is_revrec("under ASC 606, Revenue from Contracts")
    assert not CL.is_revrec("Segment reporting under ASC 280")


def test_holdout_locked():
    with pytest.raises(HoldoutViolation):
        CL.load_quarter(2023, 1)
    with pytest.raises(HoldoutViolation):
        CL.load_rows(end=pd.Timestamp("2023-01-03"))
    assert CL.daily_url(pd.Timestamp("2015-10-05")).endswith("/2015/QTR4/master.20151005.idx")


def _frame():
    idx = pd.bdate_range("2020-01-01", periods=10)
    w = pd.DataFrame(0.25, index=idx, columns=list("ABCD"))
    return idx, w


def test_exit_mask_window_and_reentry():
    idx, w = _frame()
    ev = pd.DataFrame({"instrument": ["B", "Z"]}, index=pd.DatetimeIndex([idx[2], idx[3]]))
    m, re_ = event_exit_mask(idx, w.columns, ev, 3)
    assert m["B"].tolist() == [False, False, True, True, True, False, False, False, False, False]
    assert not m[["A", "C", "D"]].any().any()
    assert list(re_) == [idx[5]]
    with pytest.raises(ValueError):
        event_exit_mask(idx, w.columns, ev, 0)


def test_apply_exit_keeps_row_total_and_long_only():
    idx, w = _frame()
    ev = pd.DataFrame({"instrument": ["B"]}, index=pd.DatetimeIndex([idx[2]]))
    m, _ = event_exit_mask(idx, w.columns, ev, 3)
    out = apply_exit(w, m)
    assert np.allclose(out.sum(axis=1), 1.0)
    assert (out >= 0).all().all()
    assert out.loc[idx[3], "B"] == 0 and np.isclose(out.loc[idx[3], "A"], 1 / 3)
    assert out.loc[idx[0]].equals(w.loc[idx[0]])


def test_drifted_weights_follow_prices_since_last_decision():
    idx, w = _frame()
    px = pd.DataFrame(100.0, index=idx, columns=w.columns)
    px.loc[idx[1]:, "A"] = 200.0                 # A doubles after the decision on idx[0]
    d = drifted_weights(w, px, pd.DatetimeIndex([idx[0]]))
    assert np.isclose(d.loc[idx[0], "A"], 0.25)
    assert np.isclose(d.loc[idx[4], "A"], 0.5 / 1.25)
    assert np.allclose(d.sum(axis=1), 1.0)
    d2 = drifted_weights(w, px, pd.DatetimeIndex([idx[0], idx[6]]))   # re-anchored at the next decision
    assert np.isclose(d2.loc[idx[7], "A"], 0.25)
