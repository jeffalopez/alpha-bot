"""FWD-FED-1 AI Fed reader: fetcher (data/fed_docs.py), scores (research/fed_scores.py), the dial strategy
(strategies/fed_dial.py) and their config/routine wiring. No network: every page comes from a fake getter."""
from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.backtest.vector import Panels
from alpha_bot.data import fed_docs as D
from alpha_bot.research import fed_scores as F
from alpha_bot.strategies.fed_dial import SpyVolTargetFed
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.signal import check_no_lookahead

ROOT = Path(__file__).resolve().parents[1]
B = D.BASE
REAL_PDF_TEXT = D.pdf_text   # kept before the autouse fake replaces it, for the opt-in live check


def item(title: str, link: str, pub: str) -> str:
    return (f"<item><title>{title}</title><link><![CDATA[{link}]]></link>"
            f"<pubDate><![CDATA[{pub}]]></pubDate></item>")


FEED = ("﻿<?xml version='1.0' encoding='utf-8' ?><rss version='2.0'><channel><title>FRB</title>"
        + item("Federal Reserve issues FOMC statement", f"{B}/newsevents/pressreleases/monetary20261028a.htm",
               "Wed, 28 Oct 2026 18:00:00 GMT")
        + item("Minutes of the Board&#39;s discount rate meetings on August 17, 2026",
               f"{B}/newsevents/pressreleases/monetary20261013a.htm", "Tue, 13 Oct 2026 18:00:00 GMT")
        + item("Minutes of the Federal Open Market Committee, September 15-16, 2026",
               f"{B}/newsevents/pressreleases/monetary20261007a.htm", "Wed, 7 Oct 2026 18:00:00 GMT")
        + item("Federal Reserve Board and Federal Open Market Committee release economic projections",
               f"{B}/newsevents/pressreleases/monetary20260916b.htm", "Wed, 16 Sep 2026 18:00:00 GMT")
        + item("Federal Reserve issues FOMC statement", f"{B}/newsevents/pressreleases/monetary20260916a.htm",
               "Wed, 16 Sep 2026 18:00:00 GMT")
        + "</channel></rss>").encode("utf-8")


def page(body: str) -> bytes:
    return (f'<html><body><nav>menu junk</nav><div id="content"><div id="article"><p>Share</p>{body}</div>'
            f'<div id="lastUpdate" class="lastUpdate">Last Update: x</div><footer>foot</footer></body></html>'
            ).encode()


WORDS = " ".join(f"word{i}" for i in range(80))
OPENING = ("December 9, 2026 Chairman Warsh's Press Conference PRELIMINARY\nPage 1 of 4\n"
           f"CHAIRMAN WARSH. Good day. {WORDS}")
TRANSCRIPT = (f"{OPENING}\nMICHELLE SMITH. Thank you. Colby.\nCOLBY SMITH. Thank you. What is next?\n"
              "CHAIRMAN WARSH. Not to my knowledge.")
PAGES = {
    D.FEED_URL: FEED,
    f"{B}/newsevents/pressreleases/monetary20261028a.htm": page(f"<p>October statement {WORDS}</p>"),
    f"{B}/newsevents/pressreleases/monetary20260916a.htm": page(f"<p>September statement {WORDS}</p>"),
    f"{B}/newsevents/pressreleases/monetary20261007a.htm": page(
        '<p>The minutes can be viewed <a href="/monetarypolicy/fomcminutes20260916.htm">HTML</a></p>'),
    f"{B}/monetarypolicy/fomcminutes20260916.htm": page(f"<p>Minutes of the meeting {WORDS}</p>"),
    f"{B}/mediacenter/files/FOMCpresconf20261028.pdf": b"%PDF-fake",
}


def getter(pages=PAGES, log=None):
    def get(url):
        if log is not None:
            log.append(url)
        D._check_host(url)
        return pages.get(url)
    return get


@pytest.fixture(autouse=True)
def fake_pdf(monkeypatch):
    # A complete transcript (Chair, moderator, reporter). It was one speaker and 80 words until 2026-12-29, i.e. the
    # opening-statement-only PDF that must not be scored (test_opening_statement_only_is_not_the_transcript).
    monkeypatch.setattr(D, "pdf_text", lambda raw: TRANSCRIPT)


# ====================================================================== fetcher
def test_feed_parse_and_classify():
    items = D.parse_feed(FEED)
    assert len(items) == 5 and items[0].published == datetime(2026, 10, 28, 18, tzinfo=UTC)
    docs, minutes = D.classify(items)
    assert [d.doc_id for d in docs] == ["statement-20261028", "press_conference-20261028",
                                        "statement-20260916", "press_conference-20260916"]
    assert docs[1].url == f"{B}/mediacenter/files/FOMCpresconf20261028.pdf"
    assert docs[1].published == datetime(2026, 10, 28, 18, 30, tzinfo=UTC)     # conference 30 min after
    assert [m.title for m in minutes] == ["Minutes of the Federal Open Market Committee, September 15-16, 2026"]


def test_host_is_enforced():
    with pytest.raises(ValueError):
        D._check_host("https://example.com/feeds/press_monetary.xml")
    with pytest.raises(ValueError):
        D._check_host("http://www.federalreserve.gov/x.htm")
    assert D._check_host(f"{B}/x.htm")


def test_article_text_strips_page_chrome():
    t = D.article_text(page("<p>Hello <b>Committee</b></p><p>Back to Top</p>"))
    assert t == "Hello Committee"


def test_minutes_url():
    assert D.minutes_url(PAGES[f"{B}/newsevents/pressreleases/monetary20261007a.htm"]) == \
        f"{B}/monetarypolicy/fomcminutes20260916.htm"
    assert D.minutes_url(b"<p>nothing</p>") is None


def test_run_writes_packets_with_context_and_waits_for_transcripts(tmp_path):
    log: list[str] = []
    idx = D.run(date(2026, 10, 1), tmp_path / "p", getter(log=log), now=datetime(2026, 10, 29, tzinfo=UTC))
    assert all(u.startswith(B) for u in log)
    ids = [r["doc_id"] for r in idx["docs"]]
    assert ids == ["minutes-20260916", "statement-20261028", "press_conference-20261028"]
    assert idx["counts"]["listed"] == 3 and idx["errors"] == []
    st = json.loads((tmp_path / "p" / "statement-20261028.json").read_text())
    assert st["sections"]["document"]["text"].startswith("Federal") is False
    assert "October statement" in st["sections"]["document"]["text"]
    assert "September statement" in st["sections"]["context"]["text"]           # previous statement (pre-since)
    assert st["published"] == "2026-10-28T18:00:00Z" and len(st["text_sha256"]) == 64
    mn = json.loads((tmp_path / "p" / "minutes-20260916.json").read_text())
    assert "September statement" in mn["sections"]["context"]["text"]           # same meeting's statement
    pc = json.loads((tmp_path / "p" / "press_conference-20261028.json").read_text())
    assert pc["published"] == "2026-10-28T18:30:00Z" and "COLBY SMITH" in pc["sections"]["document"]["text"]
    # transcript not posted yet -> listed as pending, not an error
    pages = {k: v for k, v in PAGES.items() if not k.endswith(".pdf")}
    idx2 = D.run(date(2026, 10, 1), tmp_path / "q", getter(pages))
    assert idx2["not_posted_yet"] == ["press_conference-20261028"] and idx2["counts"]["errors"] == 0


def test_opening_statement_only_is_not_the_transcript(tmp_path, monkeypatch, capsys):
    """2026-12-09: the evening's PDF held only the opening statement and became the meeting's one permanent row."""
    monkeypatch.setattr(D, "pdf_text", lambda raw: OPENING + " word" * 1_800)
    monkeypatch.setattr(D, "FedClient", lambda: getter())
    assert D.main(["--since", "2026-10-28", "--out", str(tmp_path / "p")]) == 0
    idx = json.loads((tmp_path / "p" / "index.json").read_text())
    assert [r["doc_id"] for r in idx["docs"]] == ["statement-20261028"] and idx["errors"] == []
    assert idx["not_posted_yet"] == ["press_conference-20261028"] and idx["counts"]["not_posted_yet"] == 1
    assert [i["doc_id"] for i in idx["incomplete"]] == ["press_conference-20261028"]
    assert "1 speaker" in idx["incomplete"][0]["reason"]
    assert not (tmp_path / "p" / "press_conference-20261028.json").exists()
    assert "NOT WRITTEN, retried next run: press_conference-20261028" in capsys.readouterr().out
    # next run: the statement is scored, the full transcript is up
    monkeypatch.setattr(D, "pdf_text", lambda raw: TRANSCRIPT)
    sd = tmp_path / "scores"
    sd.mkdir()
    (sd / "2026-10-28.jsonl").write_text(json.dumps({"doc_id": "statement-20261028"}) + "\n")
    idx = D.run(date(2026, 10, 28), tmp_path / "q", getter(), skip_path=sd)
    assert [r["doc_id"] for r in idx["docs"]] == ["press_conference-20261028"] and idx["incomplete"] == []


def test_check_transcript_accepts_either_sign_of_a_full_one():
    D.check_transcript(TRANSCRIPT)                                     # short, but with questions (an unscheduled one)
    D.check_transcript("Chair Warsh: Good day. " + "word " * 5_000)    # other label style, full length
    with pytest.raises(D.IncompleteTranscript):
        D.check_transcript(OPENING)


def test_run_skips_scored_docs_and_caps(tmp_path):
    sd = tmp_path / "scores"
    sd.mkdir()
    (sd / "2026-10-29.jsonl").write_text(json.dumps({"doc_id": "minutes-20260916"}) + "\nnot json\n")
    idx = D.run(date(2026, 10, 1), tmp_path / "p", getter(), max_docs=1, skip_path=sd)
    assert idx["counts"]["already_scored"] == 1 and [r["doc_id"] for r in idx["docs"]] == ["statement-20261028"]


def test_cli_feed_unreachable(monkeypatch, tmp_path):
    monkeypatch.setattr(D, "FedClient", lambda: (lambda url: None))
    assert D.main(["--since", "2026-10-01", "--out", str(tmp_path)]) == 1


def test_truncation_flag():
    c = D.cap_text("a\n" * 100, 51)
    assert c["truncated"] and c["chars"] <= 51


# ====================================================================== scores
def row(doc_id="statement-20261028", published="2026-10-28T18:00:00Z", scored_at="2026-10-28T22:40:00Z",
        pp=1, inf=1, gr=0, rk=1, conf=1.0, **kw):
    kind, ymd = doc_id.rsplit("-", 1)
    r = {"schema": F.SCHEMA, "rubric_version": "1.0", "model_id": "claude-opus-x", "scored_at": scored_at,
         "doc_id": doc_id, "kind": kind, "meeting": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}", "published": published,
         "text_sha256": "a" * 64, "sections_used": ["document", "context"],
         "scores": {"policy_path": pp, "inflation_concern": inf, "growth_outlook": gr, "risk_concern": rk},
         "stance_level": 1, "confidence": conf, "rationale": "The statement adds a tightening phrase.",
         "citations": ["document"]}
    r.update(kw)
    return r


def test_validate_good_and_bad_rows():
    assert F.validate_row(row()) == []
    assert any("look-ahead" in e for e in F.validate_row(row(scored_at="2026-10-28T17:59:00Z")))
    assert F.validate_row(row(kind="minutes"))                                   # doc_id / kind mismatch
    assert F.validate_row(row(meeting="2026-10-27"))
    assert F.validate_row(row(pp=3))
    assert F.validate_row(row(stance_level=-3))
    assert F.validate_row(row(stance_level=True))
    assert F.validate_row(row(extra=1))
    assert F.validate_row(row(sections_used=["context"], citations=["context"]))  # document must be read
    assert F.validate_row(row(rationale="One. Two. Three."))
    assert F.validate_row(row(confidence=1.5))


def test_composite_sign():
    assert F.composite(row(pp=2, inf=2, gr=-2, rk=2)) == -2.0        # hawkish + gloomy = risk-off
    assert F.composite(row(pp=-2, inf=-2, gr=2, rk=-2)) == 2.0


def test_append_is_strict_and_append_only(tmp_path):
    F.append_rows([row()], date(2026, 10, 28), tmp_path)
    with pytest.raises(ValueError, match="already scored"):
        F.append_rows([row()], date(2026, 10, 28), tmp_path)
    with pytest.raises(ValueError, match="not on"):
        F.append_rows([row(doc_id="minutes-20260916", published="2026-10-07T18:00:00Z")], date(2026, 10, 29), tmp_path)
    with pytest.raises(ValueError):
        F.append_rows([row(doc_id="minutes-20260916", pp=9)], date(2026, 10, 28), tmp_path)
    assert len(F.load_scores(tmp_path).rows) == 1


def test_signal_point_in_time_window_and_weights():
    rows = [row(pp=2, inf=2, gr=-2, rk=2, conf=1.0),                                   # c = -2
            row(doc_id="press_conference-20261028", published="2026-10-28T18:30:00Z", pp=0, inf=0, gr=0, rk=0,
                conf=0.5, scored_at="2026-10-29T22:40:00Z")]                         # c = 0, counts from 10-30
    assert F.signal(rows, date(2026, 10, 28)) == 0.0                 # scored on the decision day: not yet
    assert F.signal(rows, date(2026, 10, 29)) == -1.0                # S = -2 → clipped
    assert F.raw_signal(rows, date(2026, 10, 30)) == pytest.approx(-2 / 1.5)
    assert F.signal(rows, date(2026, 11, 18)) == -1.0                # day 21 still in
    assert F.signal(rows, date(2026, 11, 19)) == 0.0                 # day 22 out
    # a later re-score of the same doc is ignored (first valid row per doc_id)
    rescore = row(pp=-2, inf=-2, gr=2, rk=-2, scored_at="2026-10-29T01:00:00Z")
    assert F.signal(rows + [rescore], date(2026, 10, 29)) == -1.0
    assert F.counted([row(rubric_version="1.1")], date(2026, 11, 1)) == []


def test_events_group_meeting_and_minutes():
    rows = [row(published="2026-11-04T18:00:00Z", scored_at="2026-11-04T22:40:00Z", doc_id="statement-20261104"),
            row(doc_id="press_conference-20261104", published="2026-11-04T18:30:00Z",
                scored_at="2026-11-05T22:40:00Z", pp=0, inf=0, gr=0, rk=0),
            row(doc_id="minutes-20261028", published="2026-11-18T19:00:00Z", scored_at="2026-11-25T22:40:00Z"),
            row(doc_id="minutes-20261104", published="2026-11-25T19:00:00Z", scored_at="2026-11-25T22:40:00Z"),
            row()]                                                                   # before the first event date
    ev = F.events(rows)
    assert [e["event"] for e in ev] == ["meeting-2026-11-04", "minutes-2026-11-04"]   # late minutes dropped (5 bd)
    assert ev[0]["docs"] == ["statement-20261104", "press_conference-20261104"]
    assert ev[0]["E"] == pytest.approx(-0.375) and ev[0]["first_scored"] == "2026-11-04T22:40:00Z"


def test_prior_rows_same_kind_only():
    rows = [row(), row(doc_id="statement-20260916", published="2026-09-16T18:00:00Z",
                       scored_at="2026-10-28T22:00:00Z"),
            row(doc_id="minutes-20260916", published="2026-10-07T18:00:00Z")]
    pr = F.prior_rows(rows, "statement", "2026-12-09T19:00:00Z")
    assert [p["doc_id"] for p in pr] == ["statement-20260916", "statement-20261028"]
    assert "text_sha256" not in pr[0]


# ====================================================================== strategy
def panels(start="2025-09-01", end="2026-12-31", seed=1) -> Panels:
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    spy = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(idx))))
    close = pd.DataFrame({"SPY": spy, "BIL": 100 + np.arange(len(idx)) * 0.01}, index=idx)
    return Panels(open=close, high=close, low=close, close=close, volume=close * 0 + 1e6)


def write_scores(tmp_path: Path, rows: list[dict]) -> Path:
    d = tmp_path / "fed_scores"
    d.mkdir()
    (d / "x.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows) + "garbage\n")
    return d


def test_no_scores_is_exactly_b1(tmp_path):
    p = panels()
    a = SpyVolTarget(cash_symbol="BIL").weights(p)
    b = SpyVolTargetFed(cash_symbol="BIL", scores_dir=str(tmp_path / "none")).weights(p)
    pd.testing.assert_frame_equal(a, b)


def test_hawkish_score_cuts_exposure_for_the_window(tmp_path):
    p = panels()
    d = write_scores(tmp_path, [row(pp=2, inf=2, gr=-2, rk=2)])        # s = -1 from the 10-29 close
    s = SpyVolTargetFed(cash_symbol="BIL", scores_dir=str(d))
    W, B1 = s.weights(p), SpyVolTarget(cash_symbol="BIL").weights(p)
    sig = s.fed_signal(p.index)
    assert sig.loc["2026-10-28"] == 0.0 and sig.loc["2026-10-29"] == -1.0 and sig.loc["2026-11-19"] == 0.0
    pd.testing.assert_frame_equal(W.loc[:"2026-10-28"], B1.loc[:"2026-10-28"])
    assert W.loc["2026-10-29", "SPY"] < B1.loc["2026-10-29", "SPY"]            # half the exposure (band 0.10)
    assert W.loc["2026-10-29", "SPY"] == pytest.approx(0.5 * min(1.0, float(
        SpyVolTarget().raw_exposure(p)[0].loc["2026-10-29"])))
    assert (W["SPY"] <= 1.0 + 1e-12).all() and (W["SPY"] >= 0).all()
    assert np.allclose(W.sum(axis=1).loc["2025-11-01":], 1.0)
    check_no_lookahead(s, p, dates=pd.DatetimeIndex(["2026-10-28", "2026-10-29", "2026-11-20"]))


def test_dovish_cannot_lever_up(tmp_path):
    p = panels()
    d = write_scores(tmp_path, [row(pp=-2, inf=-2, gr=2, rk=-2)])
    W = SpyVolTargetFed(cash_symbol="BIL", scores_dir=str(d)).weights(p)
    assert W["SPY"].max() <= 1.0 + 1e-12 and (W["BIL"] >= -1e-12).all()


# ====================================================================== wiring
def test_config_routine_and_rubric_wiring():
    cfg = yaml.safe_load((ROOT / "config/paper_slots.yml").read_text())["virtual"]["strategies"]
    assert cfg["fed_dial_b1"]["strategy"] == "spy_voltarget_fed"
    assert cfg["fed_b1_control"]["strategy"] == "spy_voltarget"
    for k in ("fed_dial_b1", "fed_b1_control"):
        assert cfg[k]["symbols"] == ["SPY", "BIL"] and cfg[k]["params"] == {"cash_symbol": "BIL"}
        assert cfg[k]["start"] == "next_session"
    assert SpyVolTargetFed.default_params["dial"] == 0.5 and SpyVolTargetFed.default_params["window_days"] == 21
    rub = (ROOT / "ops/routines/fed_reader_rubric.md").read_text()
    assert f"version {F.RUBRIC_VERSION}" in rub and "RUBRIC START" in rub and "RUBRIC END" in rub
    for k in F.DIMENSIONS + ("stance_level", F.SCHEMA):
        assert k in rub
    prompt = (ROOT / "ops/routines/fed_reader.md").read_text().split("\nPROMPT START\n")[1].split("\nPROMPT END")[0]
    assert "research/fed-scores-<today>" in prompt and "Never push to `main`" in prompt
    assert "www.federalreserve.gov" in prompt and "No web search" in prompt
    assert "research/fed_scores/<today>.jsonl" in prompt and "tests/test_fed_reader.py" in prompt
    assert (ROOT / "research/prereg/forward_fed_reader_2026-11.md").exists()


# ====================================================================== live check (opt-in: pytest -m network)
@pytest.mark.network
def test_live_presconf_transcripts_pass_the_completeness_check():
    """Real Fed PDFs (read-only, 2 requests, fed_docs.FedClient): both 2026 press conferences the review named are full
    transcripts now, so check_transcript must accept them, and by speakers, the test that decides first."""
    pytest.importorskip("pypdf", reason="needs the pdf extra: .venv/bin/pip install -e '.[pdf]'")
    get = D.FedClient()
    for ymd in ("20261028", "20261209"):
        raw = get(f"{B}/mediacenter/files/FOMCpresconf{ymd}.pdf")
        assert raw is not None, f"FOMCpresconf{ymd}.pdf not posted"
        text = REAL_PDF_TEXT(raw)
        speakers = sorted(set(D.SPEAKER_RE.findall(text)))
        print(f"FOMCpresconf{ymd}.pdf: {len(text.split())} words, {len(speakers)} speakers: {speakers[:8]}")
        D.check_transcript(text)
        assert len(speakers) >= D.PRESCONF_MIN_SPEAKERS, speakers
