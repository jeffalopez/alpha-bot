"""10-K text similarity ("Lazy Prices", Cohen, Malloy & Nguyen, JF 2020): signal DATA only.

Firms whose annual report text changes a lot versus the prior year subsequently
underperform. This module builds the point-in-time similarity panel. It does **not**
backtest anything (round-2 trials get pre-registered separately, CLAUDE.md §6).

Pipeline (each stage is cached and resumable, see :func:`main`):

1. **Firms.** Every instrument that was in the top-500 universe on a month-end in the DEV
   window (≤ 2022-12-31) is mapped to SEC CIKs (:func:`universe_ciks`): the Form-4 based
   instrument → CIK map built by ``stock_inputs`` when its cache exists (robust to delisted
   names and reused tickers), else SEC's current ticker map (:func:`edgar.ticker_to_cik`,
   latest ticker segments only), always extended with :func:`edgar.cik_history`
   predecessors.
2. **Filings.** 10-Ks filed 2013-01-01 → 2022-12-31 from the EDGAR ``submissions`` JSON
   (including the older ``-submissions-NNN.json`` pages). 2013+ so that 2016 filings have
   a prior-year comparison.
3. **Holdout guard.** :func:`assert_pre_holdout` refuses any filing filed or accepted on or
   after 2023-01-01, raising :class:`HoldoutViolation`. It runs right before every
   document download and when listing; there is deliberately no parameter to disable it.
4. **Text.** The primary document is downloaded (gzip transfer, ~150 KB), HTML/inline-XBRL
   stripped (:func:`html_to_text`), and Item 1A (Risk Factors) and Item 7 (MD&A) located
   (:func:`extract_sections`). Only the stripped text plus section offsets is stored, as
   gzipped JSON under ``data/cache/edgar/text/<cik>/<accession>.json.gz``. A section that
   can't be found falls back to the full text with ``<sec>_method = "fallback_full"``.
5. **Features.** Per document and section: term counts (lowercase alphabetic tokens,
   ≥ 2 letters, minus a small stop-word list), sentence hashes, and word counts, cached next
   to the text as ``<accession>.feat.json.gz``.
6. **Similarity** (:func:`compute_scores`). Each 10-K is compared with the same CIK
   chain's previous 10-K filed 270-450 days earlier, for the full document, Item 1A, and
   Item 7:

   * ``cos_tf``: cosine similarity of raw term-count vectors;
   * ``cos_tfidf``: cosine of TF-IDF vectors, with IDF fitted **only on documents accepted
     strictly before the current one** (incremental document-frequency counts, smoothed
     ``idf = ln((1 + N) / (1 + df)) + 1``), so there is no look-ahead in the weights;
   * ``jaccard``: |A ∩ B| / |A ∪ B| on the term sets;
   * ``edit``: ``difflib.SequenceMatcher`` ratio on the sequence of sentence hashes, a
     minimum-edit (diff) measure like the paper's "simple similarity";
   * ``len_chg``: log(words_t / words_{t-1}).

7. **Panel** (:func:`lazy_prices_panel`). Scores keyed by acceptance date (New York time)
   + ``lag_days`` (default 1), forward-filled until the firm's next 10-K and dropped when
   older than 456 days (15 months, as ``edgar.MAX_STALE_DAYS``). Index (date, ticker),
   where ticker is the universe instrument name.

Higher similarity = fewer changes ("lazy" = good news in the paper; low similarity
predicts underperformance).
"""
from __future__ import annotations

import argparse
import difflib
import gzip
import html
import json
import math
import os
import re
import threading
import time
import zlib
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.data import edgar
from alpha_bot.data.minute import HoldoutViolation

__all__ = [
    "HoldoutViolation", "HOLDOUT_START", "assert_pre_holdout", "parse_submissions", "list_filings",
    "html_to_text", "extract_sections", "tokenize", "doc_features", "cosine", "jaccard", "edit_similarity",
    "IdfTracker", "compute_scores", "lazy_prices_panel", "universe_ciks", "build_filing_index",
    "fetch_texts", "build_scores", "coverage_report",
]

HOLDOUT_START = pd.Timestamp("2023-01-01")
LIST_START = pd.Timestamp("2013-01-01")
DEV_END = pd.Timestamp("2022-12-31")
SHARED_EDGAR_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar"))
TEXT_DIR = "text"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_PAGE_URL = "https://data.sec.gov/submissions/{name}"
DOC_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{acc}-index.htm"
STOCK_INPUTS_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))
MAX_STALE_DAYS = edgar.MAX_STALE_DAYS
SECTIONS = ("full", "1a", "7")
MEASURES = ("cos_tf", "cos_tfidf", "jaccard", "edit", "len_chg")
PRIOR_WINDOW = (270, 450)  # days between a 10-K and the prior-year 10-K it is compared with
EXTRA_SECTIONS = ("1",)  # extracted and featurized (term counts) but not year-over-year scored
MIN_WORDS = {"1a": 300, "7": 800, "1": 500}  # below this an extracted section counts as a failure
# bump to re-extract from cached text. v6 added Item 1 (Business): docs already at v5 are re-extracted
# locally from their cached text (Exhibit 13 already appended), with no network request.
TEXT_VERSION = 6
LOCAL_REEXTRACT_FROM = 5


# ======================================================================== holdout guard
def assert_pre_holdout(filing_date, acceptance=None) -> None:
    """Raise :class:`HoldoutViolation` for anything filed or accepted on/after 2023-01-01.

    Deliberately has no override: fetching holdout-period text needs a code change that goes
    through ``backtest/holdout.py`` review (CLAUDE.md §6).
    """
    for d in (filing_date, acceptance):
        if d is None or (isinstance(d, float) and math.isnan(d)) or d is pd.NaT:
            continue
        t = pd.Timestamp(d)
        t = t.tz_convert("America/New_York").tz_localize(None) if t.tzinfo else t
        if t >= HOLDOUT_START:
            raise HoldoutViolation(f"filing dated {t.date()} is in the locked holdout (≥ {HOLDOUT_START.date()})")


# ======================================================================== filing lists
_SUB_COLS = ["accessionNumber", "filingDate", "acceptanceDateTime", "reportDate", "form", "primaryDocument", "size"]


def _acceptance_ny(s: pd.Series) -> pd.Series:
    """EDGAR ``acceptanceDateTime`` is UTC ("...Z"); return naive America/New_York times."""
    t = pd.to_datetime(s, utc=True, errors="coerce")
    return t.dt.tz_convert("America/New_York").dt.tz_localize(None)


def parse_submissions(block: dict, cik: int) -> pd.DataFrame:
    """One ``filings.recent``-style block (column arrays) → tidy DataFrame of filings."""
    df = pd.DataFrame({c: block.get(c, [None] * len(block.get("accessionNumber", []))) for c in _SUB_COLS})
    out = pd.DataFrame({
        "cik": int(cik),
        "accession": df["accessionNumber"].astype(str),
        "form": df["form"].astype(str),
        "filing_date": pd.to_datetime(df["filingDate"], errors="coerce"),
        "acceptance": _acceptance_ny(df["acceptanceDateTime"]),
        "report_date": pd.to_datetime(df["reportDate"], errors="coerce"),
        "primary_doc": df["primaryDocument"].fillna("").astype(str),
        "size": pd.to_numeric(df["size"], errors="coerce"),
    })
    return out


def list_filings(cik: int, client: edgar.EdgarClient, forms: Sequence[str] = ("10-K",),
                 start=LIST_START, end=DEV_END) -> pd.DataFrame:
    """Filings of ``forms`` for one CIK filed in [start, end], from the submissions JSON.

    ``end`` is clipped to the day before the holdout. Older filings live in extra
    ``-submissions-NNN.json`` pages, fetched only when their range overlaps [start, end].
    """
    start, end = pd.Timestamp(start), min(pd.Timestamp(end), HOLDOUT_START - pd.Timedelta(days=1))
    raw = json.loads(client.cached(SUBMISSIONS_URL.format(cik=int(cik)), f"submissions/CIK{int(cik):010d}.json")
                     .read_text())
    frames = [parse_submissions(raw.get("filings", {}).get("recent", {}), cik)]
    for f in raw.get("filings", {}).get("files", []) or []:
        lo, hi = pd.Timestamp(f.get("filingFrom", "1900-01-01")), pd.Timestamp(f.get("filingTo", "2100-01-01"))
        if hi < start or lo > end:
            continue
        page = json.loads(client.cached(SUBMISSIONS_PAGE_URL.format(name=f["name"]), f"submissions/{f['name']}")
                          .read_text())
        frames.append(parse_submissions(page, cik))
    df = pd.concat(frames, ignore_index=True).drop_duplicates("accession")
    df = df[df["form"].isin(forms) & df["filing_date"].between(start, end)]
    df = df[df["acceptance"].isna() | (df["acceptance"] < HOLDOUT_START)]
    return df.sort_values("acceptance").reset_index(drop=True)


# ======================================================================== HTML → text
_DROP_BLOCKS = re.compile(r"<(script|style|head|title|ix:header|xbrl)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_HIDDEN = re.compile(r"<div[^>]*display:\s*none[^>]*>.*?</div\s*>", re.IGNORECASE | re.DOTALL)
_BLOCK_TAGS = re.compile(r"<\s*/?\s*(p|div|br|tr|li|ul|ol|h[1-6]|table|center|page|hr|title|dt|dd|blockquote)\b[^>]*>",
                         re.IGNORECASE)
_CELL_TAGS = re.compile(r"<\s*/?\s*(td|th)\b[^>]*>", re.IGNORECASE)
_ANY_TAG = re.compile(r"<[^>]{0,10000}>", re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_SPACES = re.compile(r"[ \t\r\f\v\u00a0\u2000-\u200b\u202f\u205f\u3000]+")
_BLANKS = re.compile(r"\n\s*\n+")


def html_to_text(raw: bytes | str) -> str:
    """Strip HTML / inline XBRL to plain text, one block element per line.

    Table cells become spaces (so a header split over two cells stays on one line), block
    tags become newlines, the hidden ``ix:header`` facts block and ``display:none`` divs are
    dropped, entities are unescaped, and whitespace is normalized.
    """
    s = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    s = _COMMENT.sub(" ", s)
    s = _DROP_BLOCKS.sub(" ", s)
    s = _HIDDEN.sub(" ", s)
    s = _BLOCK_TAGS.sub("\n", s)
    s = _CELL_TAGS.sub(" ", s)
    s = _ANY_TAG.sub("", s)
    s = html.unescape(s)
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = _SPACES.sub(" ", s)
    s = "\n".join(line.strip() for line in s.split("\n"))
    return _BLANKS.sub("\n", s).strip()


# ======================================================================== section extraction
_SEP = r"[\s\.\:\-\u2013\u2014\|]*"
# "ITEM" may sit alone on its line, with the number on the next one
_ITEM = r"^[ \t]*(?:part[ \t]+i+[ \t]*[,\.\-\u2013\u2014]?[ \t]*)?item" + r"[ \t\u00a0]*(?:\n[ \t]*)?"
_FLAGS = re.IGNORECASE | re.MULTILINE
EXHIBIT_MARK = "[[EXHIBIT 13]]"  # line separating the 10-K from appended Exhibit 13 text; ends any section
_EXHIBIT_END = re.compile(r"^\[\[EXHIBIT 13\]\]$", re.MULTILINE)
_SECTION_RULES: dict[str, dict[str, list[re.Pattern]]] = {
    "1": {  # Item 1. Business (not 1A/1B/10..: "1\b" fails before a letter or digit)
        "start": [re.compile(_ITEM + r"1\b(?!\s*[abc]\b)" + _SEP + r"(?:business|$)", _FLAGS)],
        "end": [re.compile(_ITEM + r"(?:1\s*a\b|1\s*b\b|2\b)", _FLAGS), _EXHIBIT_END],
        "head_start": [re.compile(r"^[ \t]*business[ \t]*$", _FLAGS)],
        "head_end": [re.compile(r"^[ \t]*(?:risk\s+factors|unresolved\s+staff\s+comments|properties)[ \t]*$", _FLAGS),
                     _EXHIBIT_END],
    },
    "1a": {
        "start": [re.compile(_ITEM + r"1\s*a\b" + _SEP + r"(?:risk\s+factors)?", _FLAGS)],
        "end": [re.compile(_ITEM + r"(?:1\s*b|1\s*c|2|3)\b", _FLAGS), _EXHIBIT_END],
        "head_start": [re.compile(r"^[ \t]*risk\s+factors[ \t]*$", _FLAGS)],
        "head_end": [re.compile(r"^[ \t]*(?:unresolved\s+staff\s+comments|properties|legal\s+proceedings)[ \t]*$",
                                _FLAGS), _EXHIBIT_END, re.compile(r"\Z")],  # banks put it last in Exhibit 13
    },
    "7": {
        "start": [re.compile(_ITEM + r"7\b(?!\s*\(?a\b)" + _SEP + r"(?:management|$)", _FLAGS)],
        "end": [re.compile(_ITEM + r"(?:7\s*a\b|8\b)", _FLAGS), _EXHIBIT_END],
        # a short heading line starting "Management's Discussion and Analysis" (Exhibit 13 style too)
        "head_start": [re.compile(r"^[ \t]*management'?s\s+discussion\s+and\s+analysis\b[^\n]{0,80}$", _FLAGS)],
        "head_end": [re.compile(r"^[ \t]*(?:quantitative\s+and\s+qualitative\s+disclosures?\s+about\s+market\s+risk"
                                r"|financial\s+statements\s+and\s+supplementa\w*\s+data"
                                r"|report\s+of\s+independent\s+registered\s+public\s+accounting\s+firm"
                                r"|(?:management'?s\s+)?report\s+(?:of|on)\s+(?:management|internal\s+control)"
                                r"|consolidated\s+(?:financial\s+statements|statements?\s+of\s+income"
                                r"|balance\s+sheets?))\b[^\n]{0,40}$", _FLAGS), _EXHIBIT_END],
    },
}
_CONTINUED = re.compile(r"\(\s*continued\s*\)|\bcontinued\s*$", re.IGNORECASE)
_INCORPORATED = re.compile(r"incorporated\s+(?:herein\s+)?by\s+reference", re.IGNORECASE)
_WORD = re.compile(r"[A-Za-z]+")


def _n_words(s: str) -> int:
    return len(_WORD.findall(s))


def _best_span(text: str, starts: list[re.Pattern], ends: list[re.Pattern]) -> tuple[int, int] | None:
    """Longest span from a start header to the next end header (or next start header).

    Item headers also appear in the table of contents and in cross-references; taking the
    longest start → end span picks the body section, because a TOC entry is followed by the
    next TOC entry within a few lines. Running page headers ("Item 1A. RISK FACTORS
    (Continued)") are ignored as both starts and ends.
    """
    def heads(pats: list[re.Pattern]) -> list[int]:
        out = set()
        for p in pats:
            for m in p.finditer(text):
                eol = text.find("\n", m.start())
                if not _CONTINUED.search(text[m.start():eol if eol >= 0 else len(text)]):
                    out.add(m.start())
        return sorted(out)

    s_pos = heads(starts)
    if not s_pos:
        return None
    e_pos = heads(ends)
    best: tuple[int, int] | None = None
    for i, s in enumerate(s_pos):
        nxt_end = next((e for e in e_pos if e > s), None)
        nxt_start = s_pos[i + 1] if i + 1 < len(s_pos) else None
        cands = [x for x in (nxt_end, nxt_start) if x is not None]
        if nxt_end is None:
            continue  # no terminating header: unreliable
        e = min(cands)
        if best is None or (e - s) > (best[1] - best[0]):
            best = (s, e)
    return best


def extract_sections(text: str, min_words: dict[str, int] | None = None) -> dict:
    """Locate Item 1 (Business), Item 1A and Item 7 in stripped 10-K text.

    Returns ``{"1": {...}, "1a": {...}, "7": {...}}`` with ``start``/``end`` character offsets into
    ``text``, ``method`` (``item`` = "Item 1A"/"Item 7" headers, ``heading`` = bare
    "Risk Factors" / "Management's Discussion and Analysis..." headings, ``fallback_full`` =
    not found, use the whole document), ``words``, and ``incorporated`` (the found section
    is short and says "incorporated by reference", typically MD&A in Exhibit 13).
    """
    min_words = MIN_WORDS if min_words is None else min_words
    out = {}
    n_total = len(text)
    for sec, rules in _SECTION_RULES.items():
        res = {"start": 0, "end": n_total, "method": "fallback_full", "words": 0, "incorporated": False}
        for method, (sk, ek) in (("item", ("start", "end")), ("heading", ("head_start", "head_end"))):
            span = _best_span(text, rules[sk], rules[ek])
            if span is None:
                continue
            body = text[span[0]:span[1]]
            w = _n_words(body)
            if w >= min_words.get(sec, MIN_WORDS[sec]) and (span[1] - span[0]) < 0.8 * n_total:
                res.update(start=span[0], end=span[1], method=method, words=w, incorporated=False)
                break
            if _INCORPORATED.search(body[:3000]):
                res["incorporated"] = True
        if res["method"] == "fallback_full":
            res["words"] = _n_words(text)
        out[sec] = res
    return out


def section_text(text: str, sections: dict, sec: str) -> str:
    if sec == "full":
        return text
    s = sections[sec]
    return text[s["start"]:s["end"]]


# ======================================================================== features
STOP_WORDS = frozenset("""
a about above after again against all am an and any are as at be because been before being below between both but
by can could did do does doing down during each few for from further had has have having he her here hers herself him
himself his how i if in into is it its itself just me more most my myself no nor not now of off on once only or other
our ours ourselves out over own same she should so some such than that the their theirs them themselves then there
these they this those through to too under until up very was we were what when where which while who whom why will
with would you your yours yourself yourselves also may us
""".split())
_TOKEN = re.compile(r"[a-z]{2,}")
_SENT_SPLIT = re.compile(r"(?<=[\.\?\!;])\s+|\n+")


def tokenize(text: str) -> list[str]:
    """Lowercase alphabetic tokens of ≥ 2 letters, stop words removed (numbers ignored, so
    restated table figures don't count as text changes)."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOP_WORDS]


def sentence_hashes(text: str) -> list[int]:
    """CRC32 of each normalized sentence with ≥ 3 tokens (numbers dropped)."""
    out = []
    for s in _SENT_SPLIT.split(text):
        toks = tokenize(s)
        if len(toks) >= 3:
            out.append(zlib.crc32(" ".join(toks).encode()))
    return out


def doc_features(text: str, sections: dict) -> dict:
    """Per section: term counts, sentence hashes, word count, extraction method. Extra sections
    (Item 1) are included when ``sections`` has them; scoring uses :data:`SECTIONS` only."""
    feats = {}
    for sec in (*SECTIONS, *(s for s in EXTRA_SECTIONS if s in sections)):
        body = section_text(text, sections, sec)
        toks = tokenize(body)
        feats[sec] = {
            "tf": dict(Counter(toks)),
            "sent": sentence_hashes(body),
            "words": _n_words(body),
            "method": "full" if sec == "full" else sections[sec]["method"],
        }
    return feats


# ======================================================================== similarity math
def cosine(a: dict[str, float], b: dict[str, float], weights: Callable[[str], float] | None = None) -> float:
    """Cosine similarity of two sparse term vectors; ``weights(term)`` multiplies each
    coordinate (e.g. IDF). NaN if either vector is empty."""
    if not a or not b:
        return float("nan")
    if weights is None:
        wa, wb = a, b
    else:
        wa = {t: v * weights(t) for t, v in a.items()}
        wb = {t: v * weights(t) for t, v in b.items()}
    small, big = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    dot = sum(v * big.get(t, 0.0) for t, v in small.items())
    na = math.sqrt(sum(v * v for v in wa.values()))
    nb = math.sqrt(sum(v * v for v in wb.values()))
    return float(dot / (na * nb)) if na > 0 and nb > 0 else float("nan")


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return float("nan")
    return len(sa & sb) / len(sa | sb)


def edit_similarity(a: Sequence[int], b: Sequence[int]) -> float:
    """``SequenceMatcher`` ratio 2·M / (|a| + |b|) on sentence sequences (1 = identical)."""
    if not a or not b:
        return float("nan")
    return float(difflib.SequenceMatcher(None, a, b, autojunk=False).ratio())


def length_change(words_now: int, words_prior: int) -> float:
    if not words_now or not words_prior:
        return float("nan")
    return float(math.log(words_now / words_prior))


class IdfTracker:
    """Document frequencies of terms over documents added so far (one tracker per section).

    The caller adds documents in acceptance-time order and reads :meth:`idf` *before*
    adding the current document's batch, so IDF never sees the current or later text.
    """

    def __init__(self) -> None:
        self.df: Counter = Counter()
        self.n_docs = 0

    def add(self, terms: Iterable[str]) -> None:
        self.df.update(set(terms))
        self.n_docs += 1

    def idf(self, term: str) -> float:
        return math.log((1 + self.n_docs) / (1 + self.df.get(term, 0))) + 1.0


def _pair_scores(cur: dict, prior: dict, trackers: dict[str, IdfTracker]) -> dict:
    row = {}
    for sec in SECTIONS:
        c, p = cur[sec], prior[sec]
        row[f"cos_tf_{sec}"] = cosine(c["tf"], p["tf"])
        row[f"cos_tfidf_{sec}"] = cosine(c["tf"], p["tf"], trackers[sec].idf)
        row[f"jaccard_{sec}"] = jaccard(c["tf"], p["tf"])
        row[f"edit_{sec}"] = edit_similarity(c["sent"], p["sent"])
        row[f"len_chg_{sec}"] = length_change(c["words"], p["words"])
        row[f"words_{sec}"] = c["words"]
        if sec != "full":
            row[f"ok_{sec}"] = c["method"] != "fallback_full" and p["method"] != "fallback_full"
    return row


def match_priors(filings: pd.DataFrame, window: tuple[int, int] = PRIOR_WINDOW) -> pd.Series:
    """For each filing, the accession of the same ``chain``'s filing accepted
    ``window`` days earlier (closest to 365 days), else None."""
    prior: dict = {idx: None for idx in filings.index}
    for _, g in filings.groupby("chain"):
        g = g.sort_values("acceptance")
        t = g["acceptance"].to_numpy()
        for i, idx in enumerate(g.index):
            gaps = (t[i] - t[:i]) / np.timedelta64(1, "D")
            ok = np.where((gaps >= window[0]) & (gaps <= window[1]))[0]
            if len(ok):
                j = ok[np.argmin(np.abs(gaps[ok] - 365))]
                prior[idx] = g["accession"].iloc[j]
    return pd.Series(list(prior.values()), index=list(prior.keys()), dtype=object)


def compute_scores(filings: pd.DataFrame, load_features: Callable[[str], dict | None],
                   log: Callable[[str], None] = print) -> pd.DataFrame:
    """Year-over-year similarity scores for every filing with a prior-year filing.

    ``filings`` needs columns ``accession, chain, acceptance`` (plus any metadata to carry);
    ``load_features(accession)`` returns :func:`doc_features` output or None if missing.
    Documents are processed in acceptance order; each batch of documents accepted at the
    same instant is scored with IDF trackers holding only strictly earlier documents and
    only then added to them.
    """
    f = filings.sort_values(["acceptance", "accession"]).reset_index(drop=True)
    f["prior_accession"] = match_priors(f).tolist()
    acc_time = dict(zip(f["accession"], f["acceptance"], strict=True))
    trackers = {sec: IdfTracker() for sec in SECTIONS}
    feat_cache: dict[str, dict | None] = {}
    needed_as_prior = Counter(a for a in f["prior_accession"] if isinstance(a, str))
    rows = []
    t0 = time.time()
    for _, batch in f.groupby("acceptance", sort=True):
        loaded = []
        for _, r in batch.iterrows():
            feats = load_features(r["accession"])
            loaded.append((r, feats))
            pa = r["prior_accession"]
            if feats is None or not isinstance(pa, str):
                continue
            pf = feat_cache.get(pa)
            if pf is None:
                continue
            assert acc_time[pa] < r["acceptance"]
            rows.append({**r.to_dict(), **_pair_scores(feats, pf, trackers),
                         "idf_n_docs": trackers["full"].n_docs})
            needed_as_prior[pa] -= 1
            if needed_as_prior[pa] <= 0:
                feat_cache.pop(pa, None)
        for r, feats in loaded:  # only now does this batch enter the IDF corpus
            if feats is None:
                continue
            for sec in SECTIONS:
                trackers[sec].add(feats[sec]["tf"])
            if needed_as_prior.get(r["accession"], 0) > 0:
                feat_cache[r["accession"]] = feats
        if len(rows) and len(rows) % 1000 == 0:
            log(f"[score] {len(rows)} pairs, {time.time() - t0:.0f}s")
    return pd.DataFrame(rows)


# ======================================================================== point-in-time panel
SCORE_COLUMNS = [f"{m}_{s}" for s in SECTIONS for m in MEASURES]


def available_date(acceptance: pd.Series, filing_date: pd.Series, lag_days: int = 1) -> pd.Series:
    """First calendar date a filing may be used: acceptance date (New York) + ``lag_days``,
    falling back to the filing date when the acceptance time is missing."""
    base = acceptance.dt.normalize().fillna(filing_date)
    return base + pd.Timedelta(days=lag_days)


def lazy_prices_panel(dates: Iterable, tickers: Sequence[str] | None = None, *, scores: pd.DataFrame | None = None,
                      cik_map: dict[str, Sequence[int]] | None = None, lag_days: int = 1,
                      max_stale_days: int = MAX_STALE_DAYS, cache_dir: Path | str = SHARED_EDGAR_CACHE) -> pd.DataFrame:
    """Point-in-time similarity panel indexed (date, ticker).

    On each date, a ticker carries the scores of its CIK chain's latest 10-K whose
    acceptance date + ``lag_days`` ≤ date, if that is at most ``max_stale_days`` old. The
    latest 10-K wins even when it has no prior-year comparison (its scores are then NaN):
    an older score never shows through a newer filing. ``scores`` must include *all* 10-Ks
    (rows without a prior have NaN scores); default: the cached build output.
    ``cik_map``: ticker → CIK chain (default: :func:`universe_ciks` cache).
    """
    dates = pd.DatetimeIndex(sorted({pd.Timestamp(d).normalize() for d in dates}))
    if scores is None:
        scores = load_scores(cache_dir)
    if cik_map is None:
        cik_map = load_cik_map(cache_dir)
    tickers = list(cik_map) if tickers is None else list(tickers)
    s = scores.copy()
    s["available"] = available_date(s["acceptance"], s["filing_date"], lag_days)
    s = s.sort_values(["available", "acceptance"])
    by_cik = {int(k): g for k, g in s.groupby("cik")}
    cols = [c for c in s.columns if c not in ("cik",)]
    frames = []
    dvals = dates.to_numpy()
    for t in tickers:
        chain = [int(k) for k in cik_map.get(t, [])]
        parts = [by_cik[k] for k in chain if k in by_cik]
        if not parts:
            continue
        g = pd.concat(parts).sort_values(["available", "acceptance"]).drop_duplicates("accession")
        av = g["available"].to_numpy()
        idx = np.searchsorted(av, dvals, side="right") - 1
        keep = idx >= 0
        if not keep.any():
            continue
        sub = g.iloc[idx[keep]][cols].reset_index(drop=True)
        sub.insert(0, "date", dates[keep])
        sub.insert(1, "ticker", t)
        sub["age_days"] = (sub["date"] - sub["available"]).dt.days
        frames.append(sub[sub["age_days"] <= max_stale_days])
    if not frames:
        return pd.DataFrame(columns=["date", "ticker", *cols]).set_index(["date", "ticker"])
    return pd.concat(frames, ignore_index=True).set_index(["date", "ticker"]).sort_index()


# ======================================================================== universe → CIKs
def universe_ciks(ud=None, *, dev_end=DEV_END, stock_inputs_path: Path = STOCK_INPUTS_CACHE,
                  client: edgar.EdgarClient | None = None) -> pd.DataFrame:
    """Instruments ever in the top-500 universe up to ``dev_end`` → CIK chain.

    Returns DataFrame[instrument, cik, chain (list, predecessors first), source]. Source
    order: the Form-4 based map from the ``stock_inputs`` cache (if present), then SEC's
    current ticker map for the latest ticker segment (instrument without "~").
    """
    if ud is None:
        from alpha_bot.data.universe import load_universe
        ud = load_universe(n=500)
    m = ud.membership.loc[: pd.Timestamp(dev_end)]
    members = sorted(m.columns[m.any(axis=0)])
    pre: dict[str, int] = {}
    if Path(stock_inputs_path).exists():
        cm = pd.read_pickle(stock_inputs_path)["meta"]["cik_map"]
        pre = {i: int(r["cik"]) for i, r in cm.iterrows() if pd.notna(r["cik"])}
        src_of = {i: str(r["source"]) for i, r in cm.iterrows()}
    else:
        src_of = {}
    need = [i for i in members if i not in pre and "~" not in i]
    tm = edgar.ticker_to_cik(need, client) if need else {}
    rows = []
    for inst in members:
        if inst in pre:
            cik, src = pre[inst], f"stock_inputs:{src_of.get(inst, '?')}"
        elif inst in tm:
            cik, src = tm[inst], "ticker_map"
        else:
            rows.append({"instrument": inst, "cik": pd.NA, "chain": [], "source": "unresolved"})
            continue
        rows.append({"instrument": inst, "cik": cik, "chain": edgar.cik_history(cik), "source": src})
    return pd.DataFrame(rows).set_index("instrument")


# ======================================================================== build pipeline (network)
class _ThreadSafeClient(edgar.EdgarClient):
    """EdgarClient whose throttle is shared safely across worker threads."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self._lock = threading.Lock()

    def get(self, url: str, retries: int = 4) -> bytes:
        for attempt in range(retries + 1):
            with self._lock:
                wait = self._min_interval - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
            resp = self.session.get(url, timeout=120)
            if resp.status_code == 200:
                return resp.content
            if resp.status_code in (403, 429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(5.0 * (attempt + 1))
                continue
            resp.raise_for_status()
        raise RuntimeError(f"unreachable: {url}")


def text_path(cache_dir: Path, cik: int, accession: str, kind: str = "json") -> Path:
    ext = {"json": ".json.gz", "feat": ".feat.json.gz", "err": ".err"}[kind]
    return Path(cache_dir) / TEXT_DIR / str(int(cik)) / f"{accession}{ext}"


def _write_gz_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
        json.dump(obj, fh, separators=(",", ":"))
    tmp.replace(path)


def _read_gz_json(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


_TR = re.compile(r"<tr\b.*?</tr>", re.IGNORECASE | re.DOTALL)
_TD = re.compile(r"<td\b[^>]*>(.*?)</td>", re.IGNORECASE | re.DOTALL)
_HREF = re.compile(r'href="(?:/ix\?doc=)?(/Archives/[^"]+)"', re.IGNORECASE)


def exhibit13_urls(index_html: bytes | str) -> list[str]:
    """Document URLs of type EX-13 (annual report to shareholders) in a filing's ``-index.htm``.

    Many banks and some industrials put MD&A and risk factors in Exhibit 13 and only
    incorporate them by reference in the 10-K itself.
    """
    s = index_html.decode("utf-8", "replace") if isinstance(index_html, bytes) else index_html
    out = []
    for tr in _TR.findall(s):
        cells = _TD.findall(tr)
        if len(cells) < 4 or not re.fullmatch(r"\s*EX-13(?:\.\d+)?\s*", _ANY_TAG.sub("", cells[3])):
            continue
        m = _HREF.search(tr)
        if m and m.group(1).lower().endswith((".htm", ".html", ".txt")):
            out.append("https://www.sec.gov" + m.group(1))
    return out


def process_filing(row: dict, client: edgar.EdgarClient, cache_dir: Path) -> dict:
    """Download (if not cached), strip, extract, featurize one filing. Returns extraction meta."""
    cik, acc = int(row["cik"]), str(row["accession"])
    assert_pre_holdout(row["filing_date"], row.get("acceptance"))
    tp, fp = text_path(cache_dir, cik, acc), text_path(cache_dir, cik, acc, "feat")
    if tp.exists():
        doc = _read_gz_json(tp)
        stale = doc.get("version") != TEXT_VERSION
    else:
        if not row["primary_doc"]:
            raise ValueError("no primary document")
        url = DOC_URL.format(cik=cik, acc=acc.replace("-", ""), doc=row["primary_doc"])
        text = html_to_text(client.get(url))
        doc = {"cik": cik, "accession": acc, "url": url, "text": text, "primary_chars": len(text)}
        stale = True
    if stale and doc.get("version", 0) >= LOCAL_REEXTRACT_FROM:
        # Exhibit 13 handling is unchanged since v5: re-run section extraction on the cached text only
        doc["sections"] = extract_sections(doc["text"])
        doc["version"] = TEXT_VERSION
        _write_gz_json(fp, doc_features(doc["text"], doc["sections"]))
        _write_gz_json(tp, doc)
    elif stale:
        # re-derive from the primary document's text (appended exhibits are rebuilt below)
        doc["text"] = doc["text"][: doc.get("primary_chars", len(doc["text"]))]
        doc["primary_chars"] = len(doc["text"])
        doc.pop("ex13", None)
        sec = extract_sections(doc["text"])
        if any(sec[k]["method"] == "fallback_full" for k in ("1a", "7")):
            urls = exhibit13_urls(client.get(INDEX_URL.format(cik=cik, acc_nd=acc.replace("-", ""), acc=acc)))
            if urls:
                parts = [html_to_text(client.get(u)) for u in urls]
                doc["text"] = "\n".join([doc["text"], *(f"{EXHIBIT_MARK}\n{p}" for p in parts)])
                doc["ex13"] = urls
        doc["sections"] = extract_sections(doc["text"])
        doc["version"] = TEXT_VERSION
        _write_gz_json(tp, doc)
        fp.unlink(missing_ok=True)
    if not fp.exists():
        _write_gz_json(fp, doc_features(doc["text"], doc["sections"]))
    sec = doc["sections"]
    return {"accession": acc, "chars": len(doc["text"]), "ex13": bool(doc.get("ex13")),
            **{f"method_{k}": sec[k]["method"] for k in ("1", "1a", "7") if k in sec},
            **{f"words_sec_{k}": sec[k]["words"] for k in ("1", "1a", "7") if k in sec},
            **{f"incorporated_{k}": sec[k]["incorporated"] for k in ("1a", "7")}}


def build_filing_index(ciks: pd.DataFrame, client: edgar.EdgarClient, forms: Sequence[str] = ("10-K",),
                       log: Callable[[str], None] = print) -> pd.DataFrame:
    """List filings for every CIK in the chains of ``ciks`` (output of :func:`universe_ciks`)."""
    all_ciks = sorted({int(k) for chain in ciks["chain"] for k in chain})
    chain_of = {}
    for chain in ciks["chain"]:
        for k in chain:
            chain_of.setdefault(int(k), int(chain[-1]))  # chain id = successor CIK
    frames = []
    for i, k in enumerate(all_ciks):
        try:
            frames.append(list_filings(k, client, forms))
        except Exception as e:  # noqa: BLE001 - one bad CIK must not kill the build
            log(f"[list] CIK {k}: {e}")
        if i % 200 == 0:
            log(f"[list] {i}/{len(all_ciks)} CIKs")
    f = pd.concat(frames, ignore_index=True)
    f["chain"] = f["cik"].map(chain_of)
    return f


def fetch_texts(index: pd.DataFrame, client: edgar.EdgarClient, cache_dir: Path, workers: int = 4,
                limit: int | None = None, retry_errors: bool = False,
                log: Callable[[str], None] = print) -> pd.DataFrame:
    """Process every filing in ``index`` (resumable: cached ones are only re-read).
    Returns extraction meta per accession; failures are recorded in ``.err`` files."""
    todo = index.to_dict("records")
    if limit is not None:
        todo = todo[:limit]
    metas, n_err = [], 0
    t0 = time.time()

    def one(r):
        ep = text_path(cache_dir, r["cik"], r["accession"], "err")
        if ep.exists() and not retry_errors:
            return {"accession": r["accession"], "error": ep.read_text()[:200]}
        try:
            return process_filing(r, client, cache_dir)
        except HoldoutViolation:
            raise
        except Exception as e:  # noqa: BLE001
            ep.parent.mkdir(parents=True, exist_ok=True)
            ep.write_text(f"{type(e).__name__}: {e}")
            return {"accession": r["accession"], "error": f"{type(e).__name__}: {e}"[:200]}

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(one, r) for r in todo]
        for i, fu in enumerate(as_completed(futs), 1):
            m = fu.result()
            n_err += "error" in m
            metas.append(m)
            if i % 200 == 0 or i == len(futs):
                rate = i / max(time.time() - t0, 1e-9)
                log(f"[fetch] {i}/{len(futs)} done, {n_err} errors, {rate:.2f}/s, "
                    f"ETA {(len(futs) - i) / max(rate, 1e-9) / 60:.0f} min")
    return pd.DataFrame(metas)


def build_scores(index: pd.DataFrame, cache_dir: Path, log: Callable[[str], None] = print) -> pd.DataFrame:
    """Score all filings whose features are cached; rows for every filing (NaN if no prior)."""
    def load(acc: str):
        r = by_acc[acc]
        p = text_path(cache_dir, r["cik"], acc, "feat")
        return _read_gz_json(p) if p.exists() else None

    by_acc = {r["accession"]: r for r in index.to_dict("records")}
    pairs = compute_scores(index, load, log)
    base = index.copy()
    if len(pairs):
        keep = ["accession", "prior_accession", "idf_n_docs",
                *[c for c in pairs.columns if c.startswith(("cos_", "jaccard_", "edit_", "len_chg_", "words_", "ok_"))]]
        base = base.merge(pairs[keep], on="accession", how="left")
    return base.sort_values(["cik", "acceptance"]).reset_index(drop=True)


def _out(cache_dir: Path, name: str) -> Path:
    return Path(cache_dir) / TEXT_DIR / name


def load_scores(cache_dir: Path | str = SHARED_EDGAR_CACHE) -> pd.DataFrame:
    return pd.read_pickle(_out(Path(cache_dir), "lazy_prices_scores.pkl"))


def load_cik_map(cache_dir: Path | str = SHARED_EDGAR_CACHE) -> dict[str, list[int]]:
    u = pd.read_pickle(_out(Path(cache_dir), "universe_ciks.pkl"))
    return {i: list(c) for i, c in u["chain"].items() if len(c)}


# ======================================================================== reporting
def coverage_report(panel: pd.DataFrame, membership: pd.DataFrame, col: str) -> pd.DataFrame:
    """Per year: average share of month-end universe members with a non-NaN ``col``."""
    have = panel[col].dropna()
    have_set = set(have.index)
    rows = []
    for d in membership.index:
        mem = membership.columns[membership.loc[d]]
        if len(mem) == 0:
            continue
        n = sum((d, t) in have_set for t in mem)
        rows.append({"date": d, "members": len(mem), "covered": n})
    df = pd.DataFrame(rows)
    df["year"] = df["date"].dt.year
    g = df.groupby("year")[["members", "covered"]].sum()
    g["coverage"] = g["covered"] / g["members"]
    return g


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the Lazy Prices 10-K similarity data (DEV only, ≤ 2022).")
    ap.add_argument("stage", choices=["ciks", "list", "fetch", "score", "all"])
    ap.add_argument("--cache-dir", default=str(SHARED_EDGAR_CACHE))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None, help="process only the first N filings (subset build)")
    ap.add_argument("--sample-ciks", type=int, default=None, help="restrict to a random sample of N CIK chains")
    ap.add_argument("--retry-errors", action="store_true")
    args = ap.parse_args(argv)
    cache = Path(os.path.expanduser(args.cache_dir))
    client = _ThreadSafeClient(cache_dir=cache, max_rps=5.0)

    def log(msg: str) -> None:
        print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)

    out = _out(cache, "")
    out.mkdir(parents=True, exist_ok=True)
    if args.stage in ("ciks", "all") or not (out / "universe_ciks.pkl").exists():
        u = universe_ciks(client=client)
        pd.to_pickle(u, out / "universe_ciks.pkl")
        log(f"[ciks] {len(u)} instruments, sources {u['source'].value_counts().to_dict()}")
    u = pd.read_pickle(out / "universe_ciks.pkl")
    if args.stage in ("list", "all") or not (out / "filing_index.pkl").exists():
        idx = build_filing_index(u[u["chain"].map(len) > 0], client, log=log)
        pd.to_pickle(idx, out / "filing_index.pkl")
        log(f"[list] {len(idx)} 10-K filings, {idx['cik'].nunique()} CIKs")
    idx = pd.read_pickle(out / "filing_index.pkl")
    for r in idx.itertuples():  # belt and braces: nothing in the index may be holdout
        assert_pre_holdout(r.filing_date, r.acceptance)
    if args.sample_ciks:
        chains = pd.Series(sorted(idx["chain"].unique())).sample(args.sample_ciks, random_state=0)
        idx = idx[idx["chain"].isin(set(chains))]
    if args.stage in ("fetch", "all"):
        t0 = time.time()
        meta = fetch_texts(idx.sort_values("acceptance"), client, cache, workers=args.workers, limit=args.limit,
                           retry_errors=args.retry_errors, log=log)
        prev = out / "extraction_meta.pkl"
        if prev.exists():
            meta = pd.concat([pd.read_pickle(prev), meta]).drop_duplicates("accession", keep="last")
        pd.to_pickle(meta, prev)
        log(f"[fetch] {len(meta)} filings in meta, {time.time() - t0:.0f}s this run")
    if args.stage in ("score", "all"):
        t0 = time.time()
        scores = build_scores(idx, cache, log=log)
        pd.to_pickle(scores, out / "lazy_prices_scores.pkl")
        n = scores["cos_tf_full"].notna().sum() if "cos_tf_full" in scores else 0
        log(f"[score] {len(scores)} filings, {n} scored pairs, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
