"""Offline tests for data/delisted.py (EDGAR historical tickers) and its universe hook."""
from __future__ import annotations

import zipfile

import pandas as pd
import pytest

from alpha_bot.data import delisted, universe

HEADER = ["ACCESSION_NUMBER", "FILING_DATE", "PERIOD_OF_REPORT", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERNAME",
          "ISSUERTRADINGSYMBOL", "REMARKS"]
ROWS = [
    ("a1", "05-JAN-2016", "", "4", "0000000101", "DEADCO INC", "DEAD", ""),
    ("a2", "10-MAR-2017", "", "4", "0000000101", "DEADCO INC", "dead", ""),
    ("a3", "02-FEB-2016", "", "3", "0000000101", "DEADCO INC", "NYSE: DEAD", ""),
    ("a4", "03-FEB-2016", "", "4", "0000000101", "DEADCO INC", "N/A", ""),
    ("a5", "04-FEB-2016", "", "4/A", "0000000202", "BERK TEST", "BRK-B, BRK-A", ""),
    ("a6", "05-FEB-2016", "", "5", "0000000202", "BERK TEST", "brk/b", ""),
    ("a7", "06-FEB-2016", "", "D", "0000000303", "FORM D ISSUER", "XYZ", ""),
]


def _write_quarter(tmp_path, rows=ROWS, as_zip=False):
    text = "\t".join(HEADER) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n"
    d = tmp_path / "q"
    d.mkdir(exist_ok=True)
    (d / "SUBMISSION.tsv").write_text(text)
    if not as_zip:
        return d
    z = tmp_path / "q_form345.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("SUBMISSION.tsv", text)
    return z


# ---- symbols ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw,want", [
    ("aapl", "AAPL"), ("BRK-B", "BRK.B"), ("brk/b", "BRK.B"), ("NYSE: XYZ", "XYZ"), ("Nasdaq:ABC", "ABC"),
    ("ABC, ABCW", "ABC"), ("N/A", None), ("NONE", None), ("", None), (None, None), ("TOOLONGXX", None),
])
def test_normalize_symbol(raw, want):
    assert delisted.normalize_symbol(raw) == want


@pytest.mark.parametrize("as_zip", [False, True])
def test_parse_insider_symbols(tmp_path, as_zip):
    df = delisted.parse_insider_symbols(_write_quarter(tmp_path, as_zip=as_zip))
    got = df.set_index(["issuer_cik", "ticker"])
    assert set(got.index) == {(101, "DEAD"), (202, "BRK.B")}       # N/A dropped, Form D ignored
    assert got.loc[(101, "DEAD"), "n"] == 3
    assert got.loc[(101, "DEAD"), "first"] == pd.Timestamp("2016-01-05")
    assert got.loc[(101, "DEAD"), "last"] == pd.Timestamp("2017-03-10")


def test_ticker_history_merges_quarters_and_drops_typos():
    q1 = pd.DataFrame({"issuer_cik": [1, 1, 2], "ticker": ["AAA", "AAX", "BBB"], "issuer_name": ["A", "A", "B"],
                       "first": pd.to_datetime(["2016-01-01", "2016-02-01", "2016-01-01"]),
                       "last": pd.to_datetime(["2016-03-01", "2016-02-01", "2016-03-01"]), "n": [300, 1, 5]})
    q2 = pd.DataFrame({"issuer_cik": [1], "ticker": ["AAA"], "issuer_name": ["A New"],
                       "first": pd.to_datetime(["2016-04-01"]), "last": pd.to_datetime(["2016-06-30"]), "n": [10]})
    h = delisted.ticker_history([q1, q2]).set_index("ticker")
    assert "AAX" not in h.index                                   # one-off typo
    assert h.loc["AAA", "n_filings"] == 310 and h.loc["AAA", "name"] == "A New"
    assert h.loc["AAA", "last_seen"] == pd.Timestamp("2016-06-30")


def test_classify_status_and_superseded():
    hist = pd.DataFrame({"ticker": ["AAA", "OLD", "NEW", "BRK.B", "GONE"], "cik": [1, 2, 3, 4, 3],
                         "name": "x", "first_seen": pd.Timestamp("2016-01-01"),
                         "last_seen": pd.to_datetime(["2022-01-01", "2018-01-01", "2021-01-01", "2022-01-01",
                                                      "2018-06-01"]), "n_filings": 10})
    cur = pd.DataFrame({"ticker": ["AAA", "NEWER", "BRK-B"], "cik": [1, 2, 4]})
    hist["status"] = delisted.classify_status(hist, cur)
    assert list(hist["status"]) == ["active", "renamed", "gone", "active", "gone"]
    t = delisted.mark_superseded(hist)
    # OLD: CIK alive under another ticker; GONE: same CIK later traded as NEW → both "renamed"
    assert list(t["end_reason"]) == [None, "renamed", None, None, "renamed"]


# ---- end reasons -----------------------------------------------------------------------


def _sub(*filings):
    forms, dates, items = zip(*filings, strict=True) if filings else ((), (), ())
    return {"filings": {"recent": {"form": list(forms), "filingDate": list(dates), "items": list(items)}}}


def test_classify_end_reason_precedence():
    end = "2019-06-30"
    bk = _sub(("DEFM14A", "2018-11-01", ""), ("8-K", "2019-01-10", "1.03,7.01"), ("15-12G", "2019-07-15", ""))
    assert delisted.classify_end_reason(bk, end)[0] == "bankruptcy"
    mg = _sub(("8-K", "2019-07-01", "2.01,3.03,5.01"), ("25-NSE", "2019-07-01", ""))
    reason, ev = delisted.classify_end_reason(mg, end)
    assert reason == "merger" and "5.01" in ev
    assert delisted.classify_end_reason(_sub(("SC 14D9", "2019-02-01", "")), end)[0] == "merger"
    assert delisted.classify_end_reason(_sub(("15-12B", "2019-08-01", "")), end)[0] == "deregistration"
    assert delisted.classify_end_reason(_sub(("10-Q", "2019-05-01", "")), end)[0] == "unknown"
    assert delisted.classify_end_reason({}, end) == ("unknown", "no filings")
    # an old bankruptcy (emerged long before the end) doesn't count
    old = _sub(("8-K", "2012-01-10", "1.03"), ("SC TO-T", "2019-05-01", ""))
    assert delisted.classify_end_reason(old, end)[0] == "merger"


def test_add_end_reasons_uses_submissions(monkeypatch):
    t = pd.DataFrame({"ticker": ["DEAD", "LIVE"], "cik": [101, 202], "name": "x",
                      "first_seen": pd.Timestamp("2016-01-01"), "last_seen": pd.Timestamp("2019-06-30"),
                      "n_filings": 9, "status": ["gone", "active"], "end_reason": [None, None],
                      "end_evidence": "", "last_filing": pd.NaT})
    calls = []

    def fake(cik, client, max_age_days=None):
        calls.append(cik)
        return _sub(("8-K", "2019-03-01", "1.03"))

    monkeypatch.setattr(delisted, "submissions", fake)
    out = delisted.add_end_reasons(t, client=object(), log=lambda _m: None)
    assert calls == [101]
    assert list(out["end_reason"]) == ["bankruptcy", None]
    assert out.at[0, "last_filing"] == pd.Timestamp("2019-03-01")


# ---- bars, candidates, lookup ----------------------------------------------------------


def _table():
    return pd.DataFrame({
        "ticker": ["MON", "MON", "TWTR", "LIVE", "FB", "SPACU"], "cik": [1, 9, 2, 3, 4, 5],
        "name": ["MONSANTO CO", "Some Acquisition Corp", "Twitter, Inc.", "Live Co", "Facebook", "X"],
        "first_seen": pd.to_datetime(["2015-01-01", "2021-01-01", "2015-01-01", "2015-01-01", "2015-01-01",
                                      "2021-01-01"]),
        "last_seen": pd.to_datetime(["2018-06-07", "2023-01-01", "2022-10-27", "2026-09-01", "2022-06-08",
                                     "2021-03-01"]),
        "n_filings": 50, "status": ["gone", "gone", "gone", "active", "renamed", "gone"],
        "end_reason": ["merger", "deregistration", "merger", None, "renamed", "unknown"],
        "end_evidence": "", "last_filing": pd.NaT})


def test_end_reason_lookup():
    t = _table()
    assert delisted.end_reason("TWTR", table=t) == "merger"
    assert delisted.end_reason("MON~20180607", table=t) == "merger"         # old Monsanto segment
    assert delisted.end_reason("MON", table=t) == "deregistration"          # latest security under MON
    assert delisted.end_reason("MON", last_date="2018-06-01", table=t) == "merger"
    assert delisted.end_reason("LIVE", table=t) is None                     # still trading
    assert delisted.end_reason("FB", table=t) == "renamed"
    assert delisted.end_reason("NOPE", table=t) is None
    assert delisted.end_reason("TWTR~20100101", table=t) is None            # no security near that date


def test_attach_bars_and_universe_candidates():
    idx = pd.bdate_range("2016-01-04", "2018-06-29")
    mon = pd.DataFrame({"close": 100.0, "volume": 1e6}, index=idx)
    mon.loc[mon.index > "2018-06-07", "volume"] = 0           # filler bars after the delisting
    t = delisted.attach_bars(_table(), {"MON": mon, "SPACU": pd.DataFrame(columns=["close", "volume"])})
    r = t.iloc[0]
    assert r["bars_last"] == pd.Timestamp("2018-06-07") and r["n_bars"] > 500
    assert r["med_dollar_vol"] == pytest.approx(1e8)
    assert t.set_index("ticker").loc["SPACU", "n_bars"] == 0
    c = delisted.universe_candidates(t)
    assert list(c["symbol"]) == ["MON"]          # only non-active tickers with bars; one row per ticker
    c_all = delisted.universe_candidates(_table())  # no bar info → every non-active ticker
    assert set(c_all["symbol"]) == {"MON", "TWTR", "FB", "SPACU"}
    assert "LIVE" not in set(c_all["symbol"])


def test_save_and_load_table(tmp_path):
    delisted.save_table(_table(), tmp_path)
    assert delisted.end_reason("TWTR", table=delisted.load_table(tmp_path)) == "merger"
    assert delisted.load_table(tmp_path / "missing").empty


# ---- universe hook ---------------------------------------------------------------------


ASSETS = {"active": [{"symbol": "AAPL", "exchange": "NASDAQ", "name": "Apple Inc. Common Stock", "status": "active"},
                     {"symbol": "SPYX", "exchange": "ARCA", "name": "Some ETF", "status": "active"}],
          "inactive": []}


def test_candidate_symbols_extra_candidates():
    base = universe.candidate_symbols(ASSETS)
    ec = pd.DataFrame({"symbol": ["CBI", "AAPL", "SPYX", "XFND", "BRK.B"],
                       "name": ["CHICAGO BRIDGE & IRON CO N V", "Apple", "x", "Salient MLP Fund", "Berk"]})
    c = universe.candidate_symbols(ASSETS, extra_candidates=ec).set_index("symbol")
    assert c.loc["CBI", "source"] == "edgar_delisted" and c.loc["CBI", "priority"] == 4
    assert c.loc["AAPL", "source"] == "active"            # existing sources win
    assert "SPYX" not in c.index                          # current record is an ETF
    assert "XFND" not in c.index                          # EDGAR name looks like a fund
    assert "BRK.B" in c.index
    assert len(universe.candidate_symbols(ASSETS, extra_candidates=["CBI"])) == len(base) + 1
    assert universe.candidate_symbols(ASSETS, extra_candidates=None).equals(base)


def test_tagged_universe_cache_is_not_the_default(tmp_path):
    pd.to_pickle("default", tmp_path / "universe_top5_2026-10-30.pkl")
    pd.to_pickle("v2", tmp_path / "universe_top5v2_2026-10-30.pkl")
    assert universe.load_universe(5, cache_dir=tmp_path) == "default"
    assert universe.load_universe(5, cache_dir=tmp_path, tag="v2") == "v2"
    with pytest.raises(FileNotFoundError):
        universe.load_universe(5, cache_dir=tmp_path, tag="v3")


def test_bankruptcy_window_and_renamed_override(monkeypatch):
    # emerged from Chapter 11 in 2020, acquired 2022 → the 2022 end is a merger, not a bankruptcy
    wll = _sub(("8-K", "2020-04-01", "1.03"), ("8-K", "2022-07-01", "2.01,5.01"))
    assert delisted.classify_end_reason(wll, "2022-07-01")[0] == "merger"
    # a "renamed" row (same CIK relisted under a new ticker) becomes bankruptcy if one is found
    t = pd.DataFrame({"ticker": ["FTR", "YHOO"], "cik": [1, 2], "name": "x",
                      "first_seen": pd.Timestamp("2015-01-01"),
                      "last_seen": pd.to_datetime(["2020-06-08", "2017-06-15"]),
                      "n_filings": 9, "status": "renamed", "end_reason": "renamed", "end_evidence": "",
                      "last_filing": pd.NaT})
    subs = {1: _sub(("8-K", "2020-04-15", "1.03")), 2: _sub(("8-K", "2017-06-16", "5.01"))}
    monkeypatch.setattr(delisted, "submissions", lambda cik, client, max_age_days=None: subs[cik])
    out = delisted.add_end_reasons(t, client=object(), log=lambda _m: None)
    assert list(out["end_reason"]) == ["bankruptcy", "renamed"]


def test_mis_ticked_bankruptcy_item_overridden_by_merger_proxy():
    ping = _sub(("8-K", "2022-07-19", "1.03,5.02"), ("PREM14A", "2022-09-06", ""), ("DEFM14A", "2022-09-16", ""),
                ("8-K", "2022-10-18", "2.01,3.03,5.01"))
    assert delisted.classify_end_reason(ping, "2022-10-20")[0] == "merger"
    # a proxy filed *before* the bankruptcy (failed deal) doesn't rescue it
    bk = _sub(("DEFM14A", "2019-01-10", ""), ("8-K", "2019-03-01", "1.03"))
    assert delisted.classify_end_reason(bk, "2019-06-30")[0] == "bankruptcy"


def test_drop_shadows():
    hist = pd.DataFrame({"ticker": ["TMUS", "TMUS", "MON", "MON"], "cik": [1, 2, 3, 4], "name": "x",
                         "first_seen": pd.to_datetime(["2015-01-01", "2015-01-01", "2015-01-01", "2021-01-01"]),
                         "last_seen": pd.to_datetime(["2026-01-01", "2018-02-16", "2018-06-07", "2026-01-01"]),
                         "n_filings": 10, "status": ["active", "gone", "gone", "active"]})
    out = delisted.drop_shadows(hist)
    # the subsidiary filing as TMUS while T-Mobile US used it goes; Monsanto (before the reuse) stays
    assert list(zip(out["ticker"], out["cik"], strict=True)) == [("TMUS", 1), ("MON", 3), ("MON", 4)]


def test_q_symbol_fallback():
    assert delisted.q_symbol("SIVB") == "SIVBQ" and delisted.q_symbol("BRK.B") == "BRKBQ"
    assert delisted.q_symbol("TOOLONG") is None
    t = _table().iloc[[2]].assign(ticker="SIVB")
    idx = pd.bdate_range("2016-01-04", "2022-10-27")
    bars = {"SIVB": pd.DataFrame(columns=["close", "volume"]),
            "SIVBQ": pd.DataFrame({"close": 50.0, "volume": 1e5}, index=idx)}
    out = delisted.attach_bars(t, bars)
    assert out.iloc[0]["bar_symbol"] == "SIVBQ" and out.iloc[0]["n_bars"] > 1000
    assert list(delisted.universe_candidates(out)["symbol"]) == ["SIVBQ"]
    assert delisted.end_reason("SIVBQ", table=out) == "merger"
