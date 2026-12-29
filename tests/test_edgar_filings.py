"""Offline tests for data/edgar_filings.py: filing lists, document choice, section extraction, packets and CLI."""
from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from alpha_bot.data import edgar_filings as ef

FIX = Path(__file__).parent / "fixtures" / "edgar_filings"
NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
UNIVERSE = {"AAPL": 320193, "MSFT": 789019}


class FakeClient:
    """Serves fixtures by URL; records every request. No network."""

    def __init__(self, cache_dir: Path, routes: dict[str, bytes] | None = None) -> None:
        self.cache_dir = cache_dir
        self.routes = dict(routes or {})
        self.calls: list[str] = []

    def get(self, url: str) -> bytes:
        self.calls.append(url)
        if url not in self.routes:
            raise OSError(f"404 {url}")
        return self.routes[url]

    def cached(self, url: str, rel_path: str, max_age_days: float | None = None) -> Path:
        assert max_age_days is not None and max_age_days <= 1, "submissions must be cached briefly"
        path = self.cache_dir / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.get(url))
        return path


def _fx(name: str) -> bytes:
    return (FIX / name).read_bytes()


def _index_page(*rows: tuple[str, str], complete: bool = True) -> bytes:
    """A filing's -index.htm page with (document, type) rows and, like every real one, the complete-submission row."""
    sub = ('<tr><td>&nbsp;</td><td>Complete submission text file</td><td><a href="/Archives/edgar/data/1/2/'
           '0000000001-26-000001.txt">0000000001-26-000001.txt</a></td><td>&nbsp;</td><td>9</td></tr>')
    sub = sub if complete else ""
    return ("<table><tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>" + "".join(
        f'<tr><td>{i}</td><td>x</td><td><a href="/Archives/edgar/data/1/2/{doc}">{doc}</a></td><td>{typ}</td>'
        f"<td>{i}000</td></tr>" for i, (doc, typ) in enumerate(rows, 1)) + sub + "</table>").encode()


MSFT_8K = "https://www.sec.gov/Archives/edgar/data/789019/000119312526436122/"


def _routes() -> dict[str, bytes]:
    a = "https://www.sec.gov/Archives/edgar/data/"
    return {
        "https://data.sec.gov/submissions/CIK0000320193.json": _fx("submissions_CIK0000320193.json"),
        "https://data.sec.gov/submissions/CIK0000789019.json": _fx("submissions_CIK0000789019.json"),
        a + "320193/000032019326000019/index.json": _fx("index_8k.json"),
        a + "320193/000032019326000019/a8-kex991q4202609262026.htm": _fx("ex991.htm"),
        a + "320193/000032019326000020/aapl-20260926.htm": _fx("tenk.htm"),
        a + "789019/000119312526436133/msft-20260930.htm": _fx("tenq.txt"),
        a + "320193/000032019326000016/aapl-20260627.htm": _fx("tenq.txt"),
        # AAPL's 8-K has no index page route (its type comes from the index.json file name); MSFT's has the page only.
        MSFT_8K + "0001193125-26-436122-index.htm": _index_page(("msft-8k.htm", "8-K"), ("msft-q1.htm", "EX-99.1")),
        MSFT_8K + "msft-q1.htm": _fx("ex991.htm"),
        MSFT_8K + "msft-8k.htm": b"<p>Item 2.02 The press release is furnished as Exhibit 99.1.</p>",
    }


@pytest.fixture
def client(tmp_path: Path) -> FakeClient:
    return FakeClient(tmp_path / "cache", _routes())


def _ref(**kw) -> ef.FilingRef:
    base = dict(ticker="AAPL", cik=320193, company="Apple Inc.", form="10-K", accession="0000320193-26-000020",
                filed="2026-10-31", accepted="2026-10-31T10:01:26.000Z", report_date="2026-09-26", items="",
                primary_document="aapl-20260926.htm")
    base.update(kw)
    return ef.FilingRef(**base)


# ------------------------------------------------------------------ universe + submissions


def test_read_universe_skips_comments_and_keeps_order(tmp_path: Path) -> None:
    p = tmp_path / "u.csv"
    p.write_text("# source: test\n# as of 2026-10-30\nrank,ticker,cik,company\n1,MSFT,789019,Microsoft\n"
                 "2,AAPL,0000320193,Apple\n3,BRK.B,1067983,Berkshire\n")
    u = ef.read_universe(p)
    assert u == {"MSFT": 789019, "AAPL": 320193, "BRK.B": 1067983}
    assert list(u) == ["MSFT", "AAPL", "BRK.B"]
    (tmp_path / "bad.csv").write_text("symbol,id\nX,1\n")
    with pytest.raises(ValueError):
        ef.read_universe(tmp_path / "bad.csv")


def test_parse_submissions_keeps_only_wanted_forms() -> None:
    refs = ef.parse_submissions(json.loads(_fx("submissions_CIK0000320193.json")), "AAPL")
    forms = [(r.form, r.items) for r in refs]
    assert ("8-K", "5.02") not in forms  # not an earnings 8-K
    assert all(r.form != "10-K/A" for r in refs)  # amendments skipped
    assert [r.accession for r in refs] == ["0000320193-26-000020", "0000320193-26-000019", "0000320193-26-000016",
                                           "0000320193-26-000015", "0000320193-26-000014"]
    er = refs[1]
    assert (er.kind, er.cik, er.company, er.accepted) == ("earnings_release", 320193, "Apple Inc.",
                                                          "2026-10-30T20:30:28.000Z")
    assert refs[0].kind == "10-K" and refs[2].kind == "10-Q"


def test_list_filings_date_window_priority_and_dedupe(client: FakeClient) -> None:
    refs = ef.list_filings({**UNIVERSE, "AAPL2": 320193}, "2026-10-01", "2026-10-31", client=client)
    # One request per CIK even with two tickers on the same CIK; duplicate accessions dropped.
    assert sorted(client.calls) == ["https://data.sec.gov/submissions/CIK0000320193.json",
                                    "https://data.sec.gov/submissions/CIK0000789019.json"]
    assert [(r.ticker, r.kind, r.accession) for r in refs] == [
        ("MSFT", "earnings_release", "0001193125-26-436122"),  # accepted 20:04 on 10-28
        ("AAPL", "earnings_release", "0000320193-26-000019"),  # accepted 20:30 on 10-30
        ("AAPL", "10-Q", "0000320193-26-000016"),
        ("MSFT", "10-Q", "0001193125-26-436133"),
        ("AAPL", "10-K", "0000320193-26-000020"),
    ]
    # Inclusive bounds; the 2026-09-30 8-K and the July 10-Q are outside the window.
    narrow = ef.list_filings(UNIVERSE, "2026-10-31", "2026-10-31", client=client)
    assert [r.accession for r in narrow] == ["0000320193-26-000020"]
    assert len(ef.list_filings(UNIVERSE, "2026-11-01", client=client)) == 0


def test_list_filings_tolerates_one_bad_cik_but_not_all(client: FakeClient) -> None:
    refs = ef.list_filings({**UNIVERSE, "ZZZ": 1}, "2026-10-01", client=client)
    assert len(refs) == 5
    with pytest.raises(RuntimeError):
        ef.list_filings({"ZZZ": 1, "YYY": 2}, "2026-10-01", client=client)


def test_session_timing() -> None:
    assert ef.session_timing("2026-10-28T20:04:44.000Z") == ("2026-10-28T16:04:44-04:00", "after_close")
    assert ef.session_timing("2026-10-13T10:30:38.000Z")[1] == "pre_open"
    assert ef.session_timing("2026-12-01T15:00:00.000Z")[1] == "intraday"  # EST: 10:00
    assert ef.session_timing("")[1] == "unknown"


# ------------------------------------------------------------------ document choice


def test_choose_document_picks_ex991() -> None:
    items = ef.parse_filing_index(json.loads(_fx("index_8k.json")))
    assert {"name": "aapl-20261030.htm", "size": 23456, "type": "text.gif"} in items
    er = _ref(form="8-K", items="2.02,9.01", primary_document="aapl-20261030.htm")
    assert ef.choose_document(er, items) == "a8-kex991q4202609262026.htm"
    assert ef.choose_document(_ref(), items) == "aapl-20260926.htm"  # 10-K: primary document


@pytest.mark.parametrize("name", ["ex99-1.htm", "exhibit991.htm", "d123dex991.htm", "jpm-ex99_1.htm", "EX-99.01.htm"])
def test_choose_document_name_patterns(name: str) -> None:
    er = _ref(form="8-K", items="2.02", primary_document="main.htm")
    items = [{"name": "main.htm", "size": 10, "type": ""}, {"name": "ex99-10.htm", "size": 5, "type": ""},
             {"name": name, "size": 1, "type": ""}]
    assert ef.choose_document(er, items) == name


def test_index_json_without_a_991_name_is_not_guessed() -> None:
    """Changed 2026-12-29: this test used to expect "slides.htm" (the largest other .htm) and, with no listing, the 8-K
    itself. That scored supplements and cover pages as the release (17 of the Q3 2026 rows). Unknown now means no
    packet, so the filing is retried."""
    er = _ref(form="8-K", items="2.02", primary_document="main.htm")
    items = [{"name": "main.htm", "size": 900, "type": ""}, {"name": "pr.htm", "size": 500, "type": ""},
             {"name": "slides.htm", "size": 700, "type": ""}, {"name": "R2.htm", "size": 9999, "type": ""}]
    with pytest.raises(ef.DocumentNotFound):
        ef.choose_document(er, items)
    with pytest.raises(ef.DocumentNotFound):
        ef.choose_document(er, [])
    # Citigroup 2026-10-13: "c-20261013xex99d3.htm" used to win by sorting first.
    citi = [{"name": n, "size": 1, "type": "text.gif"} for n in ("main.htm", "c-20261013xex99d3.htm", "c-ex99d1.htm")]
    with pytest.raises(ef.DocumentNotFound):
        ef.choose_document(er, citi)
    # A full listing with no other document: the 8-K's own text is the disclosure (EOG 2026-10-08).
    assert ef.choose_document(er, [{"name": "main.htm", "size": 1, "type": ""}]) == "main.htm"


def test_filing_index_page_gives_real_types() -> None:
    items = ef.parse_filing_index_page(_fx("index_page_8k.htm"))
    assert items[0] == {"name": "cop-20261105.htm", "size": 25093, "type": "8-K"}
    assert [(it["name"], it["type"]) for it in items[1:3]] == [("cop-20261105x8kexx991.htm", "EX-99.1"),
                                                               ("cop-20261105x8kexx992.htm", "EX-99.2")]
    er = _ref(form="8-K", items="2.02,9.01", primary_document="cop-20261105.htm")
    assert ef.choose_document(er, items) == "cop-20261105x8kexx991.htm"   # was: the EX-99.2 supplement
    with pytest.raises(ValueError, match="no 8-K row"):
        ef.parse_filing_index_page(b"<html><body>Request rate exceeded</body></html>")
    # a page cut after its first rows must not read as "this 8-K has no exhibits" (the cover page would be scored)
    with pytest.raises(ValueError, match="complete-submission"):
        ef.parse_filing_index_page(_index_page(("main.htm", "8-K"), complete=False))
    # the XBRL "Data Files" table is parsed too, and changes nothing
    assert {it["type"] for it in items[5:]} == {"EX-101.SCH", "EX-101.LAB", "XML"}


@pytest.mark.parametrize(("rows", "want"), [
    # real Q3 2026 filings whose supplement was scored instead of the release (names and types from their index pages)
    ([("c-20261013xex99d3.htm", "EX-99.3"), ("c-ex99d1.htm", "EX-99.1"), ("c-ex99d2.htm", "EX-99.2")], "c-ex99d1.htm"),
    ([("earningsrelease3q26.htm", "EX-99.1"), ("financialtables3q26.htm", "EX-99.2")], "earningsrelease3q26.htm"),
    ([("exhibit9913q26.htm", "EX-99.1"), ("exhibit9923q26.htm", "EX-99.2")], "exhibit9913q26.htm"),
    ([("release.txt", "EX-99.1"), ("0000320193-26-000020.txt", "")], "release.txt"),
    ([("ex99.htm", "EX-99")], "ex99.htm"),
    ([("ex-10.htm", "EX-10.1")], "main.htm"),      # no EX-99 at all: results are in the 8-K's own text
    ([], "main.htm"),
    ([("supplement.htm", "EX-99.2")], None),        # exhibits, but no 99.1: don't guess
    ([("release.pdf", "EX-99.1")], None),           # 99.1 isn't readable text
])
def test_choose_document_by_type(rows: list[tuple[str, str]], want: str | None) -> None:
    er = _ref(form="8-K", items="2.02", primary_document="main.htm")
    items = ef.parse_filing_index_page(_index_page(("main.htm", "8-K"), *rows))
    if want is None:
        with pytest.raises(ef.DocumentNotFound):
            ef.choose_document(er, items)
    else:
        assert ef.choose_document(er, items) == want


# ------------------------------------------------------------------ text + sections


def test_document_to_text_drops_hidden_xbrl_and_keeps_lines() -> None:
    text = ef.document_to_text(_fx("tenk.htm"))
    assert "HIDDENXBRL" not in text and "<" not in text and "p{margin" not in text
    assert "Management's Discussion" in text  # &#8217; unescaped, curly quote normalised
    assert "\nItem 7A.\nQuantitative" not in text and "Item 7A. Quantitative" in text  # table cells share a line


def test_extract_10k_skips_toc_and_bounds_sections() -> None:
    sec = ef.extract_sections(ef.document_to_text(_fx("tenk.htm")), "10-K")
    assert set(sec) == {"risk_factors", "mdna", "market_risk"}
    rf, md = sec["risk_factors"]["text"], sec["mdna"]["text"]
    assert rf.startswith("ITEM 1A. RISK FACTORS") and "RISKMARKER-ONE" in rf and "RISKMARKER-TWO" in rf
    assert "UNRESOLVED" not in rf and "Cupertino" not in rf
    assert "Table of Contents" not in rf and "\n5\n" not in rf  # page noise removed
    assert md.startswith("Item 7 ") and "MDNAMARKER-START" in md and md.endswith("MDNAMARKER-END.")
    assert "Item 7A" not in md and "Item 1A" not in md  # not the TOC row, and stops at 7A
    assert "100 basis point" in sec["market_risk"]["text"]
    assert all(not v["truncated"] and v["chars_original"] == len(v["text"]) for v in sec.values())


def test_extract_10q_sections() -> None:
    sec = ef.extract_sections(_fx("tenq.txt").decode(), "10-Q")
    md, rf = sec["mdna"]["text"], sec["risk_factors"]["text"]
    assert "QMDNA-START" in md and "QMDNA-END" in md and "market risk" not in md
    assert md.startswith("Item 2. Management's")
    assert "QRISK-START" in rf and "QRISK-END" in rf and "repurchased" not in rf
    assert "Legal Proceedings" not in rf


def test_extract_10q_run_in_mdna_heading_with_cross_reference_index() -> None:
    """GE 10-Q 0000040545-26-000064 (excerpt): Item numbers only in a back-of-report cross-reference index, MD&A
    under a run-in capitals heading ("MANAGEMENT'S DISCUSSION ... (MD&A). The consolidated ..."). It used to
    extract nothing; risk factors are "Not applicable" there, so they stay missing."""
    text = _fx("ge_10q_2026q3_excerpt.txt").decode()
    sec = ef.extract_sections(text, "10-Q")
    md = sec["mdna"]["text"]
    assert md.startswith("MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION")
    assert "GE Aerospace" in md and len(md) > 3_000
    assert "CONTROLS AND PROCEDURES" not in md and "STATEMENT OF OPERATIONS" not in md   # stops at Item 4
    assert "FORWARD-LOOKING STATEMENTS" not in md and "TABLE OF CONTENTS" not in md
    assert "risk_factors" not in sec


def test_prose_mention_of_mdna_is_not_a_run_in_heading() -> None:
    text = ("Item 2. Management's Discussion and Analysis\nSee pages 4-14.\nItem 3. Quantitative and Qualitative\n"
            + "Management's Discussion and Analysis should be read with the notes. " * 80 + "\n"
            + "Controls and Procedures\nEnd.\n")
    assert "mdna" not in ef.extract_sections(text, "10-Q")


def test_extract_earnings_release() -> None:
    sec = ef.extract_sections(ef.document_to_text(_fx("ex991.htm")), "8-K")
    assert "RESULTSMARKER" in sec["results"]["text"]
    g = sec["guidance"]["text"]
    assert g.startswith("Business Outlook") and "GUIDANCEMARKER" in g
    assert "SAFEHARBORMARKER" not in g  # safe-harbor boilerplate is not guidance


def test_missing_sections_are_omitted() -> None:
    sec = ef.extract_sections("Item 9. Nothing here\nJust words.", "10-K")
    assert sec == {}
    assert "guidance" not in ef.extract_sections("Revenue rose 5%.", "earnings_release")
    with pytest.raises(ValueError):
        ef.extract_sections("x", "S-1")


def test_cross_reference_only_item_is_not_a_section() -> None:
    text = "Item 7. Management's Discussion and Analysis\nItem 7A. Market risk\nItem 8. Financial Statements"
    assert "mdna" not in ef.extract_sections(text, "10-K")


def test_truncate_text_keeps_head_and_tail() -> None:
    s = "H" * 600 + "M" * 1000 + "T" * 400
    out = ef.truncate_text(s, 500)
    assert len(out) <= 500 and out.startswith("H") and out.endswith("T")
    head, marker, tail = out.split("\n")
    cut = int(re.fullmatch(r"\[\.\.\. truncated (\d+) chars \.\.\.\]", marker).group(1))
    assert len(head) + cut + len(tail) == len(s) and len(head) > len(tail) > 0
    assert ef.truncate_text("short", 500) == "short"


def test_caps_per_section_and_total() -> None:
    body = "Revenue grew strongly this year in every segment and region. " * 40  # ~2.5k chars
    text = ("Item 1A. Risk Factors\n" + body + "\nItem 1B. None\nItem 7. Management's Discussion and Analysis\n"
            + body * 2 + "\nItem 7A. Quantitative and Qualitative\n" + body[:300] + "\nItem 8. Financials\n")
    sec = ef.extract_sections(text, "10-K", caps={"mdna": 3000})
    assert len(sec["mdna"]["text"]) <= 3000 and sec["mdna"]["truncated"]
    assert sec["mdna"]["chars_original"] > 4000
    assert not sec["risk_factors"]["truncated"]
    tight = ef.extract_sections(text, "10-K", caps={"total": 2000})
    total = sum(len(v["text"]) for v in tight.values())
    assert total <= 2000
    assert tight["mdna"]["truncated"] and tight["risk_factors"]["truncated"]
    assert not tight["market_risk"]["truncated"]  # the smallest section survives whole: largest cut first
    assert len(tight["mdna"]["text"]) == len(tight["risk_factors"]["text"])


# ------------------------------------------------------------------ packets + CLI


def test_fetch_packet_earnings(client: FakeClient) -> None:
    ref = _ref(form="8-K", accession="0000320193-26-000019", items="2.02,9.01", filed="2026-10-30",
               accepted="2026-10-30T20:30:28.000Z", primary_document="aapl-20261030.htm")
    p = ef.fetch_packet(ref, client=client, now=NOW)
    assert p["kind"] == "earnings_release" and p["document"] == "a8-kex991q4202609262026.htm"
    assert p["source_url"] == ("https://www.sec.gov/Archives/edgar/data/320193/000032019326000019/"
                               "a8-kex991q4202609262026.htm")
    assert p["filing_index_url"].endswith("/000032019326000019/0000320193-26-000019-index.htm")
    assert p["missing"] == [] and set(p["sections"]) == {"results", "guidance"}
    assert p["session_timing"] == "after_close" and p["fetched_at"] == "2026-11-01T12:00:00Z"
    assert len(p["text_sha256"]) == 64 and "untrusted" in p["content_note"].lower()
    for k in ("ticker", "cik", "company", "form", "accession", "filed", "accepted", "report_date", "items",
              "primary_document"):
        assert k in p
    json.dumps(p)  # serialisable


def test_fetch_packet_uses_the_index_page_first(client: FakeClient) -> None:
    ref = _ref(ticker="MSFT", cik=789019, form="8-K", accession="0001193125-26-436122", items="2.02",
               primary_document="msft-8k.htm")
    p = ef.fetch_packet(ref, client=client, now=NOW)
    assert p["document"] == "msft-q1.htm" and "results" in p["sections"]
    assert p["source_urls"] == [ref.filing_index_url, MSFT_8K + "msft-q1.htm"]
    assert not any(u.endswith("index.json") for u in client.calls)


def test_fetch_packet_without_any_listing_is_not_the_cover_page(client: FakeClient) -> None:
    """Changed 2026-12-29: expected the 8-K itself when index.json failed. On 2026-11-24 that 404 made four permanent
    all-zero rows from cover pages (ZM, A, J, HPE)."""
    ref = _ref(ticker="MSFT", cik=789019, form="8-K", accession="0001193125-26-436122", items="2.02",
               primary_document="msft-8k.htm")
    del client.routes[ref.filing_index_url]
    with pytest.raises(ef.DocumentNotFound, match="no filing listing readable"):
        ef.fetch_packet(ref, client=client, now=NOW)
    assert MSFT_8K + "msft-8k.htm" not in client.calls


def test_fetch_packet_reports_missing_sections(client: FakeClient) -> None:
    q = _ref(ticker="MSFT", cik=789019, form="10-Q", accession="0001193125-26-436133",
             primary_document="msft-20260930.htm")
    client.routes[q.archive_base + "msft-20260930.htm"] = b"Item 2. Management's Discussion\nnothing much"
    assert ef.fetch_packet(q, client=client, now=NOW)["missing"] == ["mdna", "risk_factors"]


def test_fetch_packet_is_deterministic(client: FakeClient) -> None:
    a = ef.fetch_packet(_ref(), client=client, now=NOW)
    b = ef.fetch_packet(_ref(), client=client, now=NOW)
    assert json.dumps(a) == json.dumps(b)
    assert a["text_sha256"] == b["text_sha256"]


def test_read_skip_accessions(tmp_path: Path) -> None:
    (tmp_path / "list.txt").write_text("# scored\n0000320193-26-000019\n\n0001193125-26-436122  extra\n")
    assert ef.read_skip_accessions(tmp_path / "list.txt") == {"0000320193-26-000019", "0001193125-26-436122"}
    d = tmp_path / "ai_scores"
    d.mkdir()
    (d / "2026-10-30.jsonl").write_text('{"accession": "A-1", "score": 3}\nnot json\n{"ticker": "X"}\n')
    (d / "2026-10-31.jsonl").write_text('{"accession": "A-2"}\n')
    assert ef.read_skip_accessions(d) == {"A-1", "A-2"}
    assert ef.read_skip_accessions(tmp_path / "nope") == set()
    assert ef.read_skip_accessions(None) == set()


def _universe_csv(tmp_path: Path) -> Path:
    p = tmp_path / "top.csv"
    p.write_text("# test universe\nrank,ticker,cik,company\n1,MSFT,789019,Microsoft\n2,AAPL,320193,Apple\n")
    return p


def test_cli_end_to_end(tmp_path: Path, client: FakeClient, monkeypatch: pytest.MonkeyPatch,
                        capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: client)
    skip = tmp_path / "scored"
    skip.mkdir()
    (skip / "2026-10-29.jsonl").write_text('{"accession": "0001193125-26-436122"}\n')
    out = tmp_path / "out"
    rc = ef.main(["--universe", str(_universe_csv(tmp_path)), "--since", "2026-10-01", "--until", "2026-10-31",
                  "--max", "3", "--skip-accessions", str(skip), "--out", str(out)])
    assert rc == 0
    index = json.loads((out / "index.json").read_text())
    assert index["counts"] == {"listed": 5, "skipped_already_scored": 1, "over_cap": 1, "written": 3, "errors": 0}
    assert [(r["ticker"], r["kind"]) for r in index["filings"]] == [
        ("AAPL", "earnings_release"), ("AAPL", "10-Q"), ("MSFT", "10-Q")]
    assert index["over_cap"] == ["0000320193-26-000020"]
    for row in index["filings"]:
        packet = json.loads((out / row["path"]).read_text())
        assert packet["accession"] == row["accession"]
    assert "5 filings" in capsys.readouterr().out


def test_cli_kinds_filter_keeps_only_earnings_releases(tmp_path: Path, client: FakeClient,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    """FWD-AI-2 next-400 scope: --kinds earnings_release lists and writes only earnings 8-Ks."""
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: client)
    out = tmp_path / "out"
    rc = ef.main(["--universe", str(_universe_csv(tmp_path)), "--since", "2026-10-01", "--until", "2026-10-31",
                  "--kinds", "earnings_release", "--out", str(out)])
    assert rc == 0
    index = json.loads((out / "index.json").read_text())
    assert index["filings"] and {r["kind"] for r in index["filings"]} == {"earnings_release"}
    assert index["counts"]["listed"] == len(index["filings"]) < 5
    with pytest.raises(SystemExit):
        ef.main(["--universe", "x", "--since", "2026-10-01", "--kinds", "8-K", "--out", str(out)])


def test_cli_records_fetch_errors(tmp_path: Path, client: FakeClient, monkeypatch: pytest.MonkeyPatch) -> None:
    del client.routes["https://www.sec.gov/Archives/edgar/data/789019/000119312526436133/msft-20260930.htm"]
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: client)
    out = tmp_path / "out"
    assert ef.main(["--universe", str(_universe_csv(tmp_path)), "--since", "2026-10-28", "--until", "2026-10-28",
                    "--out", str(out)]) == 0
    index = json.loads((out / "index.json").read_text())
    assert index["counts"]["written"] == 1 and index["counts"]["errors"] == 1
    assert index["errors"][0]["accession"] == "0001193125-26-436133"
    assert sorted(p.name for p in out.iterdir()) == ["0001193125-26-436122.json", "index.json"]


def test_skipped_release_is_logged_and_retried_and_takes_no_place(
        tmp_path: Path, client: FakeClient, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: client)
    page = client.routes.pop(MSFT_8K + "0001193125-26-436122-index.htm")
    scored = tmp_path / "scored"
    scored.mkdir()
    args = ["--universe", str(_universe_csv(tmp_path)), "--since", "2026-10-01", "--until", "2026-10-31", "--max", "2",
            "--skip-accessions", str(scored), "--out"]
    assert ef.main([*args, str(tmp_path / "day1")]) == 0
    index = json.loads((tmp_path / "day1" / "index.json").read_text())
    assert [e["accession"] for e in index["errors"]] == ["0001193125-26-436122"]   # first in priority, not written
    # the next two still fill the cap
    assert [r["accession"] for r in index["filings"]] == ["0000320193-26-000019", "0000320193-26-000016"]
    assert index["counts"]["over_cap"] == 2 and index["filings"][0]["document"] == "a8-kex991q4202609262026.htm"
    assert "NOT WRITTEN, retried next run: MSFT 0001193125-26-436122 DocumentNotFound" in capsys.readouterr().out
    # next day: AAPL's two have rows, MSFT has none, and SEC's listing is up
    (scored / "2026-10-31.jsonl").write_text("".join(json.dumps({"accession": r["accession"]}) + "\n"
                                                     for r in index["filings"]))
    client.routes[MSFT_8K + "0001193125-26-436122-index.htm"] = page
    assert ef.main([*args, str(tmp_path / "day2")]) == 0
    index = json.loads((tmp_path / "day2" / "index.json").read_text())
    first = index["filings"][0]
    assert (first["accession"], first["document"]) == ("0001193125-26-436122", "msft-q1.htm")
    assert index["errors"] == []


def test_cli_nothing_new(tmp_path: Path, client: FakeClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: client)
    out = tmp_path / "out"
    assert ef.main(["--universe", str(_universe_csv(tmp_path)), "--since", "2026-11-01", "--out", str(out)]) == 0
    index = json.loads((out / "index.json").read_text())
    assert index["filings"] == [] and index["counts"]["listed"] == 0


def test_cli_fails_when_sec_unreachable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dead = FakeClient(tmp_path / "cache", {})
    monkeypatch.setattr(ef, "_default_client", lambda cache_dir=ef.DEFAULT_CACHE_DIR: dead)
    assert ef.main(["--universe", str(_universe_csv(tmp_path)), "--since", "2026-10-01",
                    "--out", str(tmp_path / "out")]) == 1


# ------------------------------------------------------------------ live check (opt-in: pytest -m network)

# Six companies whose Q3 2026 earnings 8-Ks cover every case of the 2026-12 review (handoff r5_r5ai §1, §5): an EX-99.1
# named so no pattern catches it (COP), an EX-99.3 that sorts first (C), names the old code missed (PNC, TRV), an 8-K
# with no exhibit (EOG, 2026-10-08) and one whose index.json gave 404 (ZM).
LIVE_UNIVERSE = {"C": 831001, "COP": 1163165, "EOG": 821189, "PNC": 713676, "TRV": 86312, "ZM": 1585521}
LIVE_KNOWN = {"0001104659-26-115323": "c-ex99d1.htm", "0001163165-26-000043": "cop-20261105x8kexx991.htm"}
_SGML_DOC = re.compile(r"<TYPE>([^\r\n<]*)\s*<SEQUENCE>[^\r\n]*\s*<FILENAME>([^\r\n<]*)")


def _release_from_headers(docs: list[tuple[str, str]], primary: str) -> str | None:
    """What the rule should pick, read from the submission file's own <TYPE>/<FILENAME> headers, not the page."""
    ex99 = [(n, t.upper()) for n, t in docs if t.upper().startswith("EX-99")]
    text = [(n, t) for n, t in ex99 if n.lower().endswith((".htm", ".html", ".txt"))]
    pick = [n for n, t in text if t in ("EX-99.1", "EX-99.01")] or [n for n, t in text if t == "EX-99"]
    return pick[0] if pick else None if ex99 else primary


@pytest.mark.network
def test_live_index_pages_match_the_submission_headers(tmp_path: Path) -> None:
    """Real SEC pages (read-only, ~50 requests at <= 5/s, User-Agent from SEC_USER_AGENT via edgar.USER_AGENT).

    For every earnings 8-K the six companies filed 2026-10-08..11-30: the -index.htm parses (no index.json fallback),
    its 8-K and EX-99* rows equal the complete submission file's <TYPE>/<FILENAME> headers, the file chosen is that
    file's first EX-99.1 (else EX-99; the 8-K itself only with no EX-99 at all), and index.json alone never picks a
    different file (it may only give up). Prints one line per filing."""
    from alpha_bot.data.edgar import EdgarClient

    c = EdgarClient(cache_dir=tmp_path, max_rps=ef.MAX_RPS)
    refs = [r for r in ef.list_filings(LIVE_UNIVERSE, "2026-10-08", "2026-11-30", client=c)
            if r.kind == "earnings_release"]
    problems = [f"named filing not listed: {a}" for a in sorted(set(LIVE_KNOWN) - {r.accession for r in refs})]
    problems += [f"no earnings 8-K listed for {t}" for t in sorted(set(LIVE_UNIVERSE) - {r.ticker for r in refs})]
    for ref in refs:
        headers = [(n.strip(), t.strip()) for t, n in _SGML_DOC.findall(
            c.get(ref.archive_base + f"{ref.accession}.txt").decode("utf-8", "replace"))]
        want = _release_from_headers(headers, ref.primary_document)
        try:
            page = ef.parse_filing_index_page(c.get(ref.filing_index_url))
            got, urls = ef.find_document(ref, c)
        except (ValueError, ef.DocumentNotFound) as e:
            page, got, urls = [], None, [f"{type(e).__name__}: {e}"]
        key = {(n, t.upper()) for n, t in headers if t.upper() == "8-K" or t.upper().startswith("EX-99")}
        on_page = {(it["name"], it["type"].upper()) for it in page
                   if it["type"].upper() == "8-K" or it["type"].upper().startswith("EX-99")}
        try:
            by_json = ef.choose_document(ref, ef.parse_filing_index(json.loads(c.get(ref.index_json_url))))
        except Exception as e:  # noqa: BLE001 - only reported
            by_json = f"({type(e).__name__})"
        print(f"{ref.ticker:<4} {ref.accession} filed {ref.filed}: {got}  [headers: {want}; index.json: {by_json}]")
        if on_page != key:
            problems.append(f"{ref.accession}: page rows {sorted(on_page)} != headers {sorted(key)}")
        if want is not None and urls != [ref.filing_index_url]:
            problems.append(f"{ref.accession}: did not use the -index.htm page: {urls}")
        if got != want or got != LIVE_KNOWN.get(ref.accession, got):
            problems.append(f"{ref.accession}: chose {got}, headers say {want}")
        if not by_json.startswith("(") and by_json != want:
            problems.append(f"{ref.accession}: index.json fallback would pick {by_json}, not {want}")
    assert refs and not problems, "\n".join(problems)
