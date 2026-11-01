"""Offline tests for data/filing_text.py (Lazy Prices signal data). Fixtures: tests/fixtures/filings/."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from alpha_bot.data import filing_text as ft

FIX = Path(__file__).parent / "fixtures" / "filings"
SMALL = {"1a": 20, "7": 20}


def _text(name: str) -> str:
    return ft.html_to_text((FIX / name).read_bytes())


# ---- HTML stripping and section extraction ---------------------------------------------


def test_html_to_text_drops_hidden_xbrl_scripts_and_joins_cells():
    t = _text("tiny_10k_2016.htm")
    assert "hiddenxbrlword" not in t and "scriptword" not in t and "font-size" not in t
    assert "Item 1A. Risk Factors 5" in t  # TOC row: cells joined on one line
    assert "Management's Discussion" in t  # &#8217; unescaped and normalized
    assert "December 31, 2015" in t  # &#160; → space


def test_extract_sections_picks_body_not_table_of_contents():
    t = _text("tiny_10k_2016.htm")
    s = ft.extract_sections(t, SMALL)
    a, m = ft.section_text(t, s, "1a"), ft.section_text(t, s, "7")
    assert s["1a"]["method"] == "item" and s["7"]["method"] == "item"
    assert a.startswith("Item 1A. Risk Factors") and "single supplier" in a and "tax law" in a
    assert "Unresolved" not in a and "Ohio factory" not in a
    assert m.startswith("Item 7. Management") and "Cash from operations" in m
    assert "market risk exposure" not in m and "Revenue grew" in m


def test_extract_sections_dash_headers_and_item8_terminator():
    t = _text("tiny_10k_2017.htm")
    s = ft.extract_sections(t, SMALL)
    a, m = ft.section_text(t, s, "1a"), ft.section_text(t, s, "7")
    assert s["1a"]["method"] == "item" and "patent dispute" in a and "None." not in a
    assert s["7"]["method"] == "item" and "impairment charge" in m and "Net income 12" not in m


def test_extract_sections_ignores_continued_page_headers_and_split_item_lines():
    risk = ["Demand for our products is cyclical and depends on crop prices."] * 5
    t = "\n".join(["Item 1A. RISK FACTORS", *risk, "Item 1A. RISK FACTORS (Continued)", *risk,
                   "Item 1B. UNRESOLVED STAFF COMMENTS", "None.",
                   "ITEM", "7. MANAGEMENT'S DISCUSSION AND ANALYSIS", *(["Sales rose on higher volumes."] * 8),
                   "ITEM", "8. FINANCIAL STATEMENTS", "Numbers."])
    s = ft.extract_sections(t, SMALL)
    a = ft.section_text(t, s, "1a")
    assert a.count("crop prices") == 10 and "(Continued)" in a and "None." not in a
    assert s["7"]["method"] == "item" and ft.section_text(t, s, "7").count("higher volumes") == 8


def test_extract_sections_heading_fallback_and_full_fallback():
    body = "\n".join(["Annual report", "Risk Factors", *(["We face many risks in our markets."] * 10),
                      "Properties", "One building.",
                      "Management's Discussion and Analysis of Financial Condition and Results of Operations",
                      *(["Sales were flat this year overall."] * 10),
                      "Financial Statements and Supplementary Data", "Numbers."])
    s = ft.extract_sections(body, SMALL)
    assert s["1a"]["method"] == "heading" and "One building" not in ft.section_text(body, s, "1a")
    assert s["7"]["method"] == "heading" and "Numbers" not in ft.section_text(body, s, "7")
    cover = "Just a cover page with no items at all."
    none = ft.extract_sections(cover, SMALL)
    assert none["1a"]["method"] == "fallback_full" and none["1a"]["end"] == len(cover)


def test_extract_sections_flags_incorporated_by_reference():
    t = "\n".join(["Item 7. Management's Discussion and Analysis",
                   "The information is incorporated herein by reference to Exhibit 13.",
                   "Item 8. Financial Statements", "See Exhibit 13."])
    s = ft.extract_sections(t)
    assert s["7"]["method"] == "fallback_full" and s["7"]["incorporated"]


# ---- similarity math ------------------------------------------------------------------


def test_cosine_jaccard_edit_length():
    a, b = {"x": 1, "y": 1}, {"x": 1, "z": 1}
    assert ft.cosine(a, a) == pytest.approx(1.0)
    assert ft.cosine(a, b) == pytest.approx(0.5)
    assert ft.cosine({"x": 3}, {"y": 2}) == 0.0
    assert math.isnan(ft.cosine({}, a))
    # weighting: idf x=1, y=z=2 → a=(1,2,0), b=(1,0,2) → 1/5
    assert ft.cosine(a, b, {"x": 1.0, "y": 2.0, "z": 2.0}.get) == pytest.approx(1 / 5)
    assert ft.jaccard(a, b) == pytest.approx(1 / 3)
    assert ft.edit_similarity([1, 2, 3, 4], [1, 2, 3, 4]) == 1.0
    assert ft.edit_similarity([1, 2, 3, 4], [1, 2, 9, 4]) == pytest.approx(0.75)
    assert ft.length_change(200, 100) == pytest.approx(math.log(2))


def test_tokenize_drops_numbers_and_stop_words():
    assert ft.tokenize("The Revenue was $1,234 in 2016, and margins rose.") == ["revenue", "margins", "rose"]


def test_fixture_pair_scores_are_sensible():
    t16, t17 = _text("tiny_10k_2016.htm"), _text("tiny_10k_2017.htm")
    f16 = ft.doc_features(t16, ft.extract_sections(t16, SMALL))
    f17 = ft.doc_features(t17, ft.extract_sections(t17, SMALL))
    r = ft._pair_scores(f17, f16, {s: ft.IdfTracker() for s in ft.SECTIONS})
    for sec in ft.SECTIONS:
        assert 0 < r[f"cos_tf_{sec}"] < 1 and 0 < r[f"jaccard_{sec}"] < 1 and 0 <= r[f"edit_{sec}"] < 1
    assert r["ok_1a"] and r["ok_7"]
    same = ft._pair_scores(f16, f16, {s: ft.IdfTracker() for s in ft.SECTIONS})
    assert same["cos_tf_1a"] == pytest.approx(1) and same["edit_7"] == 1 and same["len_chg_full"] == 0


# ---- IDF has no look-ahead ------------------------------------------------------------


def _feat(words: str) -> dict:
    toks = ft.tokenize(words)
    f = {"tf": dict(pd.Series(toks).value_counts()), "sent": [hash(words)], "words": len(toks), "method": "item"}
    return {sec: dict(f) for sec in ft.SECTIONS}


def _filings(rows):
    return pd.DataFrame([{"accession": a, "chain": c, "cik": c, "acceptance": pd.Timestamp(t),
                          "filing_date": pd.Timestamp(t).normalize()} for a, c, t in rows])


def test_idf_uses_only_documents_accepted_before():
    docs = {"p": _feat("alpha beta gamma"), "c": _feat("alpha beta delta"),
            "o1": _feat("alpha omega"), "same": _feat("beta zeta"), "fut": _feat("gamma delta delta epsilon")}
    rows = [("p", 1, "2016-02-01 16:00"), ("o1", 2, "2016-06-01 09:00"),
            ("c", 1, "2017-02-01 16:00"), ("same", 3, "2017-02-01 16:00"), ("fut", 4, "2017-03-01 10:00")]
    s = ft.compute_scores(_filings(rows), docs.get, log=lambda m: None)
    got = s.set_index("accession").loc["c"]
    assert got["idf_n_docs"] == 2  # p and o1 only: not c itself, not the same-instant doc, not the future one
    tr = ft.IdfTracker()
    tr.add(docs["p"]["full"]["tf"])
    tr.add(docs["o1"]["full"]["tf"])
    assert got["cos_tfidf_full"] == pytest.approx(ft.cosine(docs["c"]["full"]["tf"], docs["p"]["full"]["tf"], tr.idf))
    # dropping future documents leaves the score unchanged
    s2 = ft.compute_scores(_filings(rows[:3]), docs.get, log=lambda m: None)
    assert s2.set_index("accession").loc["c", "cos_tfidf_full"] == pytest.approx(got["cos_tfidf_full"])


def test_idf_tracker_smoothing():
    tr = ft.IdfTracker()
    tr.add(["a", "b"])
    tr.add(["a", "a"])
    assert tr.idf("a") == pytest.approx(math.log(3 / 3) + 1)
    assert tr.idf("b") == pytest.approx(math.log(3 / 2) + 1)
    assert tr.idf("unseen") == pytest.approx(math.log(3) + 1)


def test_match_priors_window():
    f = _filings([("a", 1, "2015-03-01"), ("b", 1, "2016-02-25"), ("bA", 1, "2016-05-01"),
                  ("c", 1, "2018-03-01"), ("x", 2, "2016-02-25")])
    p = ft.match_priors(f).set_axis(f["accession"])
    assert p["b"] == "a" and p["bA"] == "a"  # 427 days still within 270-450
    assert p["a"] is None and p["c"] is None and p["x"] is None


# ---- holdout guard --------------------------------------------------------------------


def test_assert_pre_holdout():
    ft.assert_pre_holdout("2022-12-30", pd.Timestamp("2022-12-30 17:00"))
    with pytest.raises(ft.HoldoutViolation):
        ft.assert_pre_holdout("2023-01-03")
    with pytest.raises(ft.HoldoutViolation):
        ft.assert_pre_holdout("2022-12-31", pd.Timestamp("2023-01-01 01:00"))
    with pytest.raises(ft.HoldoutViolation):  # tz-aware UTC instant that is 2023 in New York
        ft.assert_pre_holdout("2022-12-31", pd.Timestamp("2023-01-01 06:00", tz="UTC"))


class FakeClient:
    def __init__(self, tmp: Path, payloads: dict[str, dict]):
        self.tmp, self.payloads, self.gets = tmp, payloads, []

    def cached(self, url, rel_path, max_age_days=None):
        p = self.tmp / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.payloads[url.rsplit("/", 1)[1]]))
        return p

    def get(self, url, retries=4):
        self.gets.append(url)
        if url.endswith("-index.htm"):
            return INDEX_HTML.encode()
        if "ex13" in url:
            return ("<p>Management's Discussion and Analysis of Financial Condition and Results of Operations</p>"
                    + "<p>Loans grew and deposits were stable through the year.</p>" * 200
                    + "<p>Financial Statements and Supplementary Data</p>"
                    + "<p>Note 1. Loans are carried at amortized cost net of the allowance.</p>" * 300).encode()
        return (FIX / "tiny_10k_2016.htm").read_bytes()


INDEX_HTML = """<table><tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
<tr><td scope="row">1</td><td scope="row">10-K</td>
<td scope="row"><a href="/ix?doc=/Archives/edgar/data/7/000116000009/k.htm">k.htm</a></td>
<td scope="row">10-K</td><td>1</td></tr>
<tr><td scope="row">5</td><td scope="row">EX-13</td>
<td scope="row"><a href="/ix?doc=/Archives/edgar/data/7/000116000009/ex13.htm">ex13.htm</a> <span>iXBRL</span></td>
<td scope="row">EX-13</td><td>2</td></tr>
<tr><td scope="row">6</td><td scope="row">EX-21</td>
<td scope="row"><a href="/Archives/edgar/data/7/000116000009/ex21.htm">ex21.htm</a></td>
<td scope="row">EX-21</td><td>3</td></tr></table>"""


def test_exhibit13_urls():
    assert ft.exhibit13_urls(INDEX_HTML) == ["https://www.sec.gov/Archives/edgar/data/7/000116000009/ex13.htm"]


def _sub_block(rows):
    keys = ["accessionNumber", "filingDate", "acceptanceDateTime", "reportDate", "form", "primaryDocument", "size"]
    return {k: [r[i] for r in rows] for i, k in enumerate(keys)}


def test_list_filings_excludes_holdout_and_reads_older_pages(tmp_path):
    recent = _sub_block([
        ("0001-23-000001", "2023-02-01", "2023-02-01T21:00:00.000Z", "2022-12-31", "10-K", "k23.htm", 1),
        ("0001-22-000001", "2022-02-01", "2022-02-01T21:00:00.000Z", "2021-12-31", "10-K", "k22.htm", 1),
        ("0001-22-000002", "2022-05-01", "2022-05-01T21:00:00.000Z", "2022-03-31", "10-Q", "q22.htm", 1),
        ("0001-22-000003", "2022-12-30", "2023-01-01T06:00:00.000Z", "2022-09-30", "10-K", "late.htm", 1),
    ])
    older = _sub_block([
        ("0001-13-000001", "2013-02-01", "2013-02-01T21:00:00.000Z", "2012-12-31", "10-K", "k13.htm", 1),
        ("0001-12-000001", "2012-02-01", "2012-02-01T21:00:00.000Z", "2011-12-31", "10-K", "k12.htm", 1),
    ])
    payloads = {"CIK0000000007.json": {"filings": {"recent": recent, "files": [
        {"name": "CIK0000000007-submissions-001.json", "filingFrom": "2010-01-01", "filingTo": "2014-12-31"}]}},
        "CIK0000000007-submissions-001.json": older}
    f = ft.list_filings(7, FakeClient(tmp_path, payloads))
    assert list(f["accession"]) == ["0001-13-000001", "0001-22-000001"]
    # acceptance converted from UTC to New York time
    assert f["acceptance"].iloc[1] == pd.Timestamp("2022-02-01 16:00")


def test_process_filing_refuses_holdout_before_any_download(tmp_path):
    c = FakeClient(tmp_path, {})
    row = {"cik": 7, "accession": "0001-23-000009", "filing_date": pd.Timestamp("2023-03-01"),
           "acceptance": pd.Timestamp("2023-03-01 16:00"), "primary_doc": "k.htm"}
    with pytest.raises(ft.HoldoutViolation):
        ft.process_filing(row, c, tmp_path)
    assert c.gets == []
    ok = {**row, "accession": "0001-16-000009", "filing_date": pd.Timestamp("2016-03-01"),
          "acceptance": pd.Timestamp("2016-03-01 16:00")}
    meta = ft.process_filing(ok, c, tmp_path)
    # tiny sections fail the default word minimum → filing index + Exhibit 13 fetched and appended
    assert [u.rsplit("/", 1)[1] for u in c.gets] == ["k.htm", "0001-16-000009-index.htm", "ex13.htm"]
    assert meta["ex13"] and meta["method_7"] == "heading" and meta["method_1a"] == "fallback_full"
    assert ft.text_path(tmp_path, 7, "0001-16-000009").exists()
    ft.process_filing(ok, c, tmp_path)  # cached: no further downloads
    assert len(c.gets) == 3


# ---- point-in-time panel --------------------------------------------------------------


def _scores():
    return pd.DataFrame([
        {"cik": 1, "accession": "a15", "filing_date": pd.Timestamp("2015-02-20"),
         "acceptance": pd.Timestamp("2015-02-20 16:30"), "cos_tf_1a": 0.9},
        {"cik": 1, "accession": "a16", "filing_date": pd.Timestamp("2016-02-19"),
         "acceptance": pd.Timestamp("2016-02-19 18:00"), "cos_tf_1a": 0.5},
        {"cik": 9, "accession": "b17", "filing_date": pd.Timestamp("2017-03-01"),  # successor CIK, no prior
         "acceptance": pd.Timestamp("2017-03-01 08:00"), "cos_tf_1a": float("nan")},
        {"cik": 2, "accession": "c15", "filing_date": pd.Timestamp("2015-03-02"),
         "acceptance": pd.Timestamp("2015-03-02 08:00"), "cos_tf_1a": 0.7},
    ])


def test_panel_point_in_time_ffill_and_staleness():
    dates = ["2015-02-20", "2015-02-21", "2016-01-29", "2016-02-19", "2016-02-20", "2017-02-28", "2017-03-02",
             "2016-06-01", "2016-06-03"]
    p = ft.lazy_prices_panel(dates, scores=_scores(), cik_map={"OLD": [1, 9], "C": [2]})
    v = p["cos_tf_1a"]
    assert ("2015-02-20", "OLD") not in p.index  # accepted that day: usable only from the next day
    assert v[("2015-02-21", "OLD")] == 0.9 and v[("2016-01-29", "OLD")] == 0.9  # forward-filled
    assert v[("2016-02-19", "OLD")] == 0.9 and v[("2016-02-20", "OLD")] == 0.5  # new filing + 1 day
    assert v[("2017-02-28", "OLD")] == 0.5
    assert math.isnan(v[("2017-03-02", "OLD")])  # successor's newer filing (no prior) hides the old score
    assert v[("2016-06-01", "C")] == 0.7  # 2015-03-03 + 456 days = 2016-06-02
    assert ("2016-06-03", "C") not in p.index  # stale after 15 months
    assert p.loc[("2016-02-20", "OLD"), "accession"] == "a16"


def test_panel_rows_do_not_change_when_future_filings_are_added():
    s = _scores()
    dates = pd.date_range("2015-01-31", "2017-12-31", freq="ME")
    full = ft.lazy_prices_panel(dates, scores=s, cik_map={"OLD": [1, 9], "C": [2]})
    cut = pd.Timestamp("2016-06-30")
    trunc = ft.lazy_prices_panel(dates, scores=s[s["acceptance"] < cut], cik_map={"OLD": [1, 9], "C": [2]})
    a = full[full.index.get_level_values("date") <= cut]
    b = trunc[trunc.index.get_level_values("date") <= cut]
    pd.testing.assert_frame_equal(a, b)
