"""Offline tests for data/form4_live.py (daily Form 4 feed). Fixtures in tests/fixtures/form4_live:

* ``filings/``: five real Form 4/4-A XMLs filed 2026-09-30, one real full-submission .txt
  (code A only), and one synthetic multi-owner filing;
* ``bulk_20260930/``: SEC's 2026q3 bulk-data-set rows for the five real filings;
* ``master.*.idx``: small daily indexes (dates are fictional: they place the fixtures after
  a pretend bulk end of 2026-09-30).
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import requests

from alpha_bot.data import edgar, form4_live

FIX = Path(__file__).parent / "fixtures" / "form4_live"
REAL = ["0001072627-26-000056", "0001072627-26-000055", "0001093557-26-000181", "0001347444-26-000006",
        "0001225208-26-008020"]
SYN = "0009999999-26-000001"


def _xml(acc: str) -> bytes:
    return (FIX / "filings" / f"{acc}.xml").read_bytes()


def _bulk_day_tables() -> dict[str, list[dict]]:
    """XML fixtures -> bulk-table rows, filed 2026-09-30 like the bulk rows."""
    return form4_live.merge_tables(form4_live.parse_form4_xml(_xml(a), a, "2026-09-30") for a in REAL)


class FakeClient:
    """Serves fixture files by URL and records every request."""

    def __init__(self, cache_dir: Path, days: list[str]):
        self.cache_dir = cache_dir
        self.days = list(days)  # published index days (YYYYMMDD)
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.gone: set[str] = set()     # 404: listed in the index, removed from the archive
        amend = _xml("0001072627-26-000056").replace(b"<documentType>4</documentType>",
                                                     b"<documentType>4/A</documentType>")
        later = _xml("0001072627-26-000055").replace(b"<value>2026-09-30</value>", b"<value>2026-10-05</value>")
        self.docs = {a: _xml(a) for a in [*REAL, SYN]}
        self.docs["0001072627-26-900056"] = amend
        self.docs["0001072627-26-000057"] = later
        self.docs["0001223260-26-000011"] = (FIX / "filings" / "0001223260-26-000011.txt").read_bytes()

    def get(self, url: str) -> bytes:
        self.calls.append(url)
        if url.endswith("/index.json"):
            items = [{"name": f"master.{d}.idx"} for d in self.days] + [{"name": "company.20261001.idx"}]
            return json.dumps({"directory": {"item": items}}).encode()
        m = re.search(r"master\.(\d{8})\.idx$", url)
        if m:
            return (FIX / f"master.{m.group(1)}.idx").read_bytes()
        acc = re.search(r"(\d{10}-\d{2}-\d{6})\.txt$", url).group(1)
        if acc in self.fail or acc in self.gone:
            resp = requests.Response()
            resp.status_code = 404 if acc in self.gone else 503
            raise requests.HTTPError(str(resp.status_code), response=resp)
        return self.docs[acc]

    def filing_calls(self) -> list[str]:
        return [u for u in self.calls if u.endswith(".txt")]


@pytest.fixture
def client(tmp_path) -> FakeClient:
    return FakeClient(tmp_path, ["20261001", "20261002"])


def recent(client, **kw):
    kw.setdefault("since", "2026-10-01")
    kw.setdefault("until", "2026-10-31")
    return form4_live.load_recent_insider_trades(client=client, **kw)


# ---- XML parsing reproduces the bulk data set -----------------------------------------------


def test_xml_reproduces_bulk_rows_exactly():
    live = form4_live.tables_to_trades(_bulk_day_tables())
    bulk = edgar.parse_form345(FIX / "bulk_20260930")
    key = ["accession", "trans_date", "code", "shares", "price"]
    live, bulk = (d.sort_values(key).reset_index(drop=True) for d in (live, bulk))
    assert len(bulk) == 10
    pd.testing.assert_frame_equal(live, bulk)  # same columns, dtypes and values


def test_raw_tables_match_bulk_conventions():
    t = _bulk_day_tables()
    kw = dict(sep="\t", dtype=str, quoting=3, keep_default_na=False, na_values=[""])
    for name, cols in [("SUBMISSION", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "AFF10B5ONE"]),
                       ("REPORTINGOWNER", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"]),
                       ("NONDERIV_TRANS", ["ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES_FN",
                                           "TRANS_PRICEPERSHARE_FN", "EQUITY_SWAP_TRANS_CD_FN"])]:
        bulk = pd.read_csv(FIX / "bulk_20260930" / f"{name}.tsv", **kw)[cols].fillna("")
        live = pd.DataFrame(t[name])[cols]
        live, bulk = (d.sort_values(cols).reset_index(drop=True) for d in (live, bulk))
        pd.testing.assert_frame_equal(live, bulk)


def test_full_submission_txt_is_unwrapped_and_non_ps_codes_dropped():
    raw = (FIX / "filings" / "0001223260-26-000011.txt").read_bytes()
    xml = form4_live.extract_ownership_xml(raw)
    assert xml.startswith(b"<?xml")
    rows = form4_live.parse_form4_xml(xml, "0001223260-26-000011", "2026-10-30")
    assert rows["NONDERIV_TRANS"][0]["TRANS_CODE"] == "A"
    assert rows["REPORTINGOWNER"][0]["RPTOWNER_RELATIONSHIP"] == "Director,Officer"
    assert form4_live.tables_to_trades(rows).empty
    assert form4_live.extract_ownership_xml(b"<SEC-DOCUMENT>no xml here") is None


def test_synthetic_roles_footnotes_rounding():
    tr = form4_live.tables_to_trades(form4_live.parse_form4_xml(_xml(SYN), SYN, "2026-10-02"))
    assert list(tr.columns) == edgar.INSIDER_COLUMNS
    assert sorted(tr["code"]) == ["P", "S"]  # code M dropped
    # Primary owner: the officer/director, even though the 10% holder is listed first.
    assert set(tr["owner_cik"]) == {9999992} and set(tr["n_owners"]) == {2}
    assert tr["is_cfo"].all() and not tr["is_ceo"].any() and tr["is_director"].all()
    assert set(tr["issuer_ticker"]) == {"SWGT"}
    s, p = tr[tr.code == "S"].iloc[0], tr[tr.code == "P"].iloc[0]
    assert s["plan_10b5_1"] and not p["plan_10b5_1"]  # footnote on S only; F2 is a "not 10b5-1" note
    assert s["price"] == 20.13 and s["value"] == pytest.approx(20130.0)  # bulk stores 2 decimals
    assert p["trans_date"] == pd.Timestamp("2026-09-29")  # tz suffix stripped
    assert s["filing_date"] == pd.Timestamp("2026-10-02")


def test_master_index_one_entry_per_accession():
    idx = form4_live.parse_master_index((FIX / "master.20261002.idx").read_text())
    assert [e["accession"] for e in idx] == ["0001072627-26-900056", "0001347444-26-000006",
                                              "0001225208-26-008020", SYN]
    assert idx[-1]["ciks"] == [9999990, 9999991, 9999992]
    assert idx[0]["form"] == "4/A"


# ---- incremental cache ---------------------------------------------------------------------


def test_schema_equals_bulk_loader(client):
    df = recent(client)
    bulk = edgar.parse_form345(FIX / "bulk_20260930")
    assert list(df.columns) == list(bulk.columns) == edgar.INSIDER_COLUMNS
    assert dict(df.dtypes) == dict(bulk.dtypes)


def test_amendment_deduped_and_idempotent_reruns(client):
    df = recent(client)
    # KWY CEO buy re-reported in a 4/A next day: kept once, with the original filing.
    kwy = df[(df.issuer_cik == 1072627) & (df.owner_cik == 1584349)]
    assert len(kwy) == 1 and kwy.iloc[0]["form"] == "4" and kwy.iloc[0]["filing_date"] == pd.Timestamp("2026-10-01")
    # APT's 4/A has no original in range, so it stays.
    assert (df.accession == "0001347444-26-000006").sum() == 5
    n_fetch = len(client.filing_calls())
    assert n_fetch == 8  # 4 + 4 unique Form 4 filings; 8-K / SC 13G never fetched
    again = recent(client)
    pd.testing.assert_frame_equal(df, again)
    assert len(client.filing_calls()) == n_fetch  # nothing re-fetched
    offline = recent(client, refresh=False)
    pd.testing.assert_frame_equal(df, offline)


def test_incremental_new_day_fetches_only_new_filings(client):
    recent(client)
    before = len(client.filing_calls())
    client.days.append("20261005")
    (client.cache_dir / "insider_live" / "listings" / "2026QTR4.json").unlink()  # listing refresh
    df = recent(client)
    assert len(client.filing_calls()) == before + 1
    assert "0001072627-26-000057" in set(df.accession)


def test_failed_fetch_retried_next_run(client):
    client.fail.add("0001093557-26-000181")
    df = recent(client)
    assert "0001093557-26-000181" not in set(df.accession)
    rec = json.loads((client.cache_dir / "insider_live/days/20261001.json").read_text())
    assert "0001093557-26-000181" in rec["failed"]
    st = form4_live.feed_status(client)
    assert st["latest_day"] == date(2026, 10, 2) and st["incomplete_days"] == [date(2026, 10, 1)]
    client.fail.clear()
    df2 = recent(client)
    assert form4_live.feed_status(client)["incomplete_days"] == []
    assert "0001093557-26-000181" in set(df2.accession)
    assert client.filing_calls().count(
        "https://www.sec.gov/Archives/edgar/data/1093557/0001093557-26-000181.txt") == 2


def test_gone_filing_is_skipped_for_good_without_a_warning(client, caplog):
    """2026-12-01: a 404 (0001999371-26-023092, removed from EDGAR) was a warning and a retry on every run. A 404 is
    permanent: recorded as gone, the day counts as complete, never refetched; a 503 still retries (test above)."""
    acc = "0001093557-26-000181"
    client.gone.add(acc)
    with caplog.at_level("WARNING", logger="alpha_bot.data.form4_live"):
        df = recent(client)
    assert acc not in set(df.accession) and not [r for r in caplog.records if r.levelname == "WARNING"]
    rec = json.loads((client.cache_dir / "insider_live/days/20261001.json").read_text())
    assert acc in rec["gone"] and acc not in rec["failed"]
    assert form4_live.feed_status(client)["incomplete_days"] == []
    n = len(client.filing_calls())
    recent(client)
    assert len(client.filing_calls()) == n            # never refetched


def test_issuer_filter_then_full_run(client):
    df = recent(client, issuer_ciks={1072627})
    assert set(df.issuer_cik) == {1072627}
    n = len(client.filing_calls())
    assert n == 3  # KWY 55, 56 and the 4/A
    full = recent(client)
    assert len(client.filing_calls()) == 8 and full.issuer_cik.nunique() > 1


# ---- no look-ahead -------------------------------------------------------------------------


def test_as_of_never_returns_or_fetches_later_filings(client):
    df = recent(client, as_of="2026-10-01")
    assert df["filing_date"].max() <= pd.Timestamp("2026-10-01")
    assert not any("20261002" in u for u in client.calls)
    assert not any("900056" in u or SYN in u for u in client.filing_calls())


def test_live_loader_combines_bulk_and_feed(client):
    bulk = edgar.flag_routine(edgar.parse_form345(FIX / "bulk_20260930"))
    out = form4_live.load_insider_trades_live(2026, client=client, bulk=bulk, bulk_end="2026-09-30")
    assert list(out.columns) == [*edgar.INSIDER_COLUMNS, "routine"] == list(bulk.columns)
    assert dict(out.dtypes) == dict(bulk.dtypes)
    # Bulk accessions kept once each; the feed's copies of the same filings (re-listed on
    # 2026-10-01 in the fixture index) are dropped as already-known accessions.
    assert out.accession.value_counts().max() <= 5
    assert not out.duplicated(form4_live.DEDUPE_KEY).any()
    assert (out.filing_date > pd.Timestamp("2026-09-30")).any()
    # The feed's re-listing of the KWY CEO buy (and its 4/A) dedupes to the bulk original.
    kwy = out[(out.issuer_cik == 1072627) & (out.owner_cik == 1584349)]
    assert len(kwy) == 1 and kwy.iloc[0]["filing_date"] == pd.Timestamp("2026-09-30")
    # as_of cut-off.
    cut = form4_live.load_insider_trades_live(2026, client=client, bulk=bulk, bulk_end="2026-09-30",
                                              as_of="2026-10-01", refresh=False)
    assert cut.filing_date.max() <= pd.Timestamp("2026-10-01")
    assert SYN not in set(cut.accession) and SYN in set(out.accession)


def test_signal_functions_work_unchanged_on_combined_data(client):
    bulk = edgar.flag_routine(edgar.parse_form345(FIX / "bulk_20260930"))
    out = form4_live.load_insider_trades_live(2026, client=client, bulk=bulk, bulk_end="2026-09-30")
    p = edgar.insider_purchases(["KWY", "SWGT"], "2026-09-01", "2026-10-31", trades=out)
    assert {"KWY", "SWGT"} <= set(p.ticker) and "routine" in p.columns
    sig = edgar.insider_buy_signal(p, ["2026-10-01", "2026-10-03"], ["KWY", "SWGT"])
    assert sig.loc[(pd.Timestamp("2026-10-01"), "KWY"), "n_insiders"] == 2  # CEO + officer, filed 9/30
    assert bool(sig.loc[(pd.Timestamp("2026-10-01"), "KWY"), "ceo_cfo_buy"])
    assert sig.loc[(pd.Timestamp("2026-10-01"), "SWGT"), "n_insiders"] == 0  # filed 10/02: not yet known
    assert sig.loc[(pd.Timestamp("2026-10-03"), "SWGT"), "n_insiders"] == 1


def test_quarter_helpers():
    assert form4_live.quarter_end("2026q3") == date(2026, 9, 30)
    assert form4_live.quarter_end("2026q4") == date(2026, 12, 31)
    assert form4_live.quarter_of(date(2026, 10, 31)) == (2026, 4)


def test_a_refused_quarter_listing_is_no_filings_only_while_the_quarter_is_new(tmp_path):
    """SEC answers 403 both for a directory that doesn't exist yet and when it refuses us (2026-12-29): only the first
    week of a quarter may read it as "nothing filed yet"."""
    class Refused:
        cache_dir = tmp_path

        def get(self, url):
            r = requests.Response()
            r.status_code = 403
            raise requests.HTTPError("403", response=r)
    assert form4_live.index_days(2027, 1, Refused(), today=date(2027, 1, 4)) == []
    for year, qtr, today in ((2026, 4, date(2027, 1, 4)), (2027, 1, date(2027, 1, 9))):
        with pytest.raises(requests.HTTPError):
            form4_live.index_days(year, qtr, Refused(), today=today)


@pytest.mark.network
def test_network_one_day(tmp_path):
    c = edgar.EdgarClient(cache_dir=tmp_path)
    days = form4_live.available_days("2026-10-30", "2026-10-30", c)
    assert days == [date(2026, 10, 30)]
    rec = form4_live.sync_day(days[0], c, issuer_ciks={1001838})
    assert rec["index"] and not rec["failed"]
