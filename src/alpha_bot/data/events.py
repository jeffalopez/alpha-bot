"""EDGAR event table: activist 13Ds and red flags, keyed by **acceptance time** (DEV only).

One row per event: ``cik`` (the issuer the event is about), ``ticker`` (filled by
:func:`map_tickers`), ``accepted_ts`` (tz-naive America/New_York), ``form``, ``items``
(8-K items), ``event_type``, ``accession``, ``fields`` (dict of extras).

Event types (spec: ``research/prereg/explore_events.md``):

* ``activist_13d``: initial ``SC 13D`` (never ``/A``) whose Item 4 shows activist intent
  (:func:`classify_item4`). ``fields`` carries filer CIKs, the 13G flag and the
  repeat-activist count. Source: quarterly ``full-index/master.gz`` + the submission text
  header (``ACCEPTANCE-DATETIME``, SUBJECT COMPANY, FILED BY) + the main document.
* ``auditor_resign``: 8-K Item 4.01 where the auditor resigned or declined to stand.
* ``cfo_exit_no_successor``: 8-K Item 5.02, CFO departs, no successor named.
* ``late_filing``: ``NT 10-K`` / ``NT 10-Q``.
* ``going_concern``: 10-K with going-concern language (EDGAR full-text search hit, then
  verified on the document text).
* ``lockup_expiry``: IPO date (earliest 424B4) + 180 days (see :func:`lockup_events`).
* ``bad_8k`` (E-FRI8K, ``research/prereg/explore_friday_8k.md``): 8-K with ≥ 1 bad-news item
  (1.02, 2.05, 2.06, 4.01, 4.02, 5.02 departure) and no 2.02, timed by the header's
  ACCEPTANCE-DATETIME and grouped "dump" (Friday / holiday eve ≥ 16:00 ET) or "weekday"
  (Mon–Thu market hours) with an NYSE rule calendar (:func:`nyse_holidays`, :func:`timing_group`).

The 8-K / NT / 10-K / 424B4 rows come from each issuer's submissions JSON, whose
``acceptanceDateTime`` is **UTC** (checked against the text header, which is Eastern).

**Holdout lock:** nothing after :data:`INDEX_END` (2022-12-31) is indexed or returned; asking
for a later quarter raises :class:`~alpha_bot.backtest.research.HoldoutViolation`.

Everything downloaded is cached under ``~/alpha-bot/data/cache/edgar/events/`` (raw
documents gzip-compressed). Submissions JSON shares ``~/alpha-bot/data/cache/edgar/``.
"""
from __future__ import annotations

import gzip
import html
import json
import os
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import edgar

EVENTS_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar/events"))
SHARED_EDGAR_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar"))
INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/master.gz"
ARCHIVE_URL = "https://www.sec.gov/Archives/"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/{name}"
FTS_URL = "https://efts.sec.gov/LATEST/search-index"
INDEX_START = pd.Timestamp("2014-01-01")    # 2014–15 only for filer history (repeat activist, 13G)
DEV_START = pd.Timestamp("2016-01-01")
INDEX_END = pd.Timestamp("2022-12-31")      # DEV end: never index or return anything later
ET = "America/New_York"
INDEX_FORMS = {"SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A"}
EVENT_COLUMNS = ["cik", "ticker", "accepted_ts", "form", "items", "event_type", "accession", "fields"]
RED_FLAGS = ("auditor_resign", "cfo_exit_no_successor", "late_filing", "going_concern", "lockup_expiry")

Log = Callable[[str], None]


def _check_dev(ts: pd.Timestamp | str) -> None:
    if pd.Timestamp(ts).normalize() > INDEX_END:
        raise HoldoutViolation(f"{pd.Timestamp(ts).date()} is after {INDEX_END.date()}: EDGAR events are DEV-only")


def empty_events() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c == "accepted_ts" else object)
                         for c in EVENT_COLUMNS})


# ======================================================================== HTTP
def events_client(cache_dir: Path | str = SHARED_EDGAR_CACHE) -> edgar.EdgarClient:
    """Polite SEC client (User-Agent, ≤ 5 req/s) on the shared EDGAR cache."""
    return edgar.EdgarClient(cache_dir=cache_dir, max_rps=5.0)


def _throttle(client: edgar.EdgarClient) -> None:
    wait = client._min_interval - (time.monotonic() - client._last)
    if wait > 0:
        time.sleep(wait)
    client._last = time.monotonic()


def fetch_head(client: edgar.EdgarClient, url: str, path: Path, max_bytes: int = 600_000, retries: int = 4) -> bytes:
    """First ``max_bytes`` of ``url`` (most filings' main document is near the top), cached gzip at ``path``."""
    if path.exists():
        return gzip.decompress(path.read_bytes())
    for attempt in range(retries + 1):
        _throttle(client)
        try:
            with client.session.get(url, timeout=60, stream=True) as r:
                if r.status_code == 200:
                    buf = bytearray()
                    for chunk in r.iter_content(65536):
                        buf.extend(chunk)
                        if len(buf) >= max_bytes:
                            break
                    data = bytes(buf[:max_bytes])
                    path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = path.with_suffix(".part")
                    tmp.write_bytes(gzip.compress(data))
                    tmp.replace(path)
                    return data
                if r.status_code == 404:
                    return b""
                if r.status_code not in (429, 500, 502, 503, 504) or attempt == retries:
                    r.raise_for_status()
        except (OSError, ValueError) as e:  # network resets: back off and retry
            if attempt == retries:
                raise
            _ = e
        time.sleep(2.0 * (attempt + 1))
    return b""


# ======================================================================== text helpers
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def html_to_text(raw: str) -> str:
    """Strip tags/entities and collapse whitespace (good enough for keyword rules)."""
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", " ", raw)
    txt = html.unescape(_TAG.sub(" ", raw)).replace("\xa0", " ")
    return _WS.sub(" ", txt).strip()


def split_documents(sub: str) -> list[dict]:
    """Documents of a full submission .txt: [{type, filename, text}] (text is raw, may be HTML)."""
    out = []
    for m in re.finditer(r"(?s)<DOCUMENT>(.*?)(?:</DOCUMENT>|$)", sub):
        body = m.group(1)
        t = re.search(r"<TYPE>([^\n<]+)", body)
        f = re.search(r"<FILENAME>([^\n<]+)", body)
        x = re.search(r"(?s)<TEXT>(.*?)(?:</TEXT>|$)", body)
        out.append({"type": t.group(1).strip() if t else "", "filename": f.group(1).strip() if f else "",
                    "text": x.group(1) if x else body})
    return out


def _cik_blocks(header: str, label: str) -> list[tuple[int, str]]:
    out = []
    stop = r"(?=\n(?:SUBJECT COMPANY|FILED BY|FILER|REPORTING-OWNER|ISSUER):|</SEC-HEADER>|$)"
    for m in re.finditer(rf"(?s){label}:\s*(.*?){stop}", header):
        blk = m.group(1)
        k = re.search(r"CENTRAL INDEX KEY:\s*(\d+)", blk)
        n = re.search(r"COMPANY CONFORMED NAME:\s*([^\n]+)", blk)
        if k:
            out.append((int(k.group(1)), n.group(1).strip() if n else ""))
    return out


def parse_sec_header(sub: str) -> dict:
    """Fields from the <SEC-HEADER> of a full submission text.

    ``accepted_ts`` comes from ACCEPTANCE-DATETIME, which is Eastern local time (tz-naive).
    """
    end = sub.find("</SEC-HEADER>")
    header = sub[: end + 13] if end >= 0 else sub[:20000]

    def one(pat: str) -> str | None:
        m = re.search(pat, header)
        return m.group(1).strip() if m else None

    acc = one(r"<ACCEPTANCE-DATETIME>\s*(\d{14})")
    filed = one(r"FILED AS OF DATE:\s*(\d{8})")
    subj = _cik_blocks(header, "SUBJECT COMPANY")
    return {
        "accession": one(r"ACCESSION NUMBER:\s*([\d-]+)"),
        "form": one(r"CONFORMED SUBMISSION TYPE:\s*([^\n]+)"),
        "accepted_ts": pd.Timestamp(pd.to_datetime(acc, format="%Y%m%d%H%M%S")) if acc else pd.NaT,
        "filed": pd.Timestamp(pd.to_datetime(filed, format="%Y%m%d")) if filed else pd.NaT,
        "subject": subj[0] if subj else None,
        "filers": _cik_blocks(header, "FILED BY"),
    }


# ======================================================================== master index
def parse_master_index(text: str, forms: set[str] | None = None) -> pd.DataFrame:
    """``master.idx`` → DataFrame[cik, company, form, date_filed, accession, filename]."""
    rows = []
    started = False
    for line in text.splitlines():
        if not started:
            started = line.startswith("-----")
            continue
        parts = line.split("|")
        if len(parts) != 5 or not parts[0].isdigit():
            continue
        if forms is not None and parts[2] not in forms:
            continue
        rows.append((int(parts[0]), parts[1], parts[2], parts[3], parts[4]))
    df = pd.DataFrame(rows, columns=["cik", "company", "form", "date_filed", "filename"])
    df["date_filed"] = pd.to_datetime(df["date_filed"])
    df["accession"] = df["filename"].str.extract(r"(\d{10}-\d{2}-\d{6})", expand=False)
    return df[["cik", "company", "form", "date_filed", "accession", "filename"]]


def quarters(start: pd.Timestamp = INDEX_START, end: pd.Timestamp = INDEX_END) -> list[tuple[int, int]]:
    _check_dev(end)
    qs = pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="Q")
    return [(p.year, p.quarter) for p in qs]


def load_master_index(year: int, q: int, client: edgar.EdgarClient | None = None,
                      cache_dir: Path = EVENTS_CACHE, forms: set[str] = INDEX_FORMS) -> pd.DataFrame:
    """Rows of one quarter's master index for ``forms`` (cached as a small pickle)."""
    _check_dev(pd.Period(year=year, quarter=q, freq="Q").start_time)
    pkl = cache_dir / "index" / f"{year}q{q}.pkl"
    if pkl.exists():
        return pd.read_pickle(pkl)
    c = client or events_client()
    raw = c.get(INDEX_URL.format(y=year, q=q))
    text = gzip.decompress(raw).decode("latin-1")
    df = parse_master_index(text, forms)
    pkl.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(pkl)
    return df


def load_index(start: pd.Timestamp = INDEX_START, end: pd.Timestamp = INDEX_END,
               client: edgar.EdgarClient | None = None, log: Log = print) -> pd.DataFrame:
    frames = []
    for y, q in quarters(start, end):
        frames.append(load_master_index(y, q, client))
    df = pd.concat(frames, ignore_index=True)
    df = df[df["date_filed"] <= INDEX_END]
    log(f"[events] master index {len(df)} rows ({df['form'].value_counts().to_dict()})")
    return df


# ======================================================================== 13D classification
_ITEM4 = re.compile(r"item\s*(?:no\.?\s*)?4\s*[\.\-–—:)]*\s*(?:\(?\s*)?purpose\s+of\s+(?:the\s+)?transactions?", re.I)
_ITEM5 = re.compile(r"item\s*(?:no\.?\s*)?5\s*[\.\-–—:)]*\s*(?:\(?\s*)?interests?\s+in\s+(?:the\s+)?securities", re.I)
_ITEM4_LOOSE = re.compile(r"item\s*4\b", re.I)
_ITEM5_LOOSE = re.compile(r"item\s*5\b", re.I)

ACTIVIST_PATTERNS = {
    "nominate": r"\bnominat(?:e|es|ed|ing|ion|ions)\b",
    "proxy": r"proxy\s+(?:contest|fight|solicitation)|solicit(?:ing|ation\s+of)?\s+proxies|\bsolicitation\b",
    "board_seat": r"board\s+representation|board\s+seats?\b|seats?\s+on\s+the\s+board",
    "strategic_alternatives": r"strategic\s+alternatives",
    "sale_of_company": r"sale\s+of\s+the\s+(?:company|issuer)",
    "maximize_value": r"maximi[sz]e\s+(?:shareholder|stockholder)\s+value",
    "undervalued": r"\bundervalued\b",
    "special_meeting": r"special\s+meeting",
    "agreement": r"(?:cooperation|nomination|settlement|standstill)\s+agreement",
    "letter": r"letter\s+to\s+the\s+(?:board|company|issuer)|(?:sent|delivered)\s+(?:a\s+)?letter",
    "discussions": r"engag(?:e|ed|ing)\s+in\s+(?:discussions|dialogue|a\s+dialogue)\s+with\s+(?:the\s+)?"
                   r"(?:management|board|issuer|company)",
    "board_change": r"changes?\s+(?:to|in)\s+the\s+(?:composition\s+of\s+the\s+)?board",
}
DEAL_PATTERNS = {
    "merger_agreement": r"merger\s+agreement|agreement\s+and\s+plan\s+of\s+merger",
    "tender_offer": r"tender\s+offer",
    "voting_agreement": r"voting\s+agreement|support\s+agreement",
    "exchange_agreement": r"exchange\s+agreement",
}
# Instruction-(d) boilerplate many 13Ds copy; it must not count as board-change intent.
_BOILERPLATE = re.compile(
    r"any\s+change\s+in\s+the\s+present\s+board\s+of\s+directors\s+or\s+management\s+of\s+the\s+issuer[^.;]*", re.I)
_ACT = {k: re.compile(v, re.I) for k, v in ACTIVIST_PATTERNS.items()}
_DEAL = {k: re.compile(v, re.I) for k, v in DEAL_PATTERNS.items()}


def extract_item4(text: str, max_chars: int = 30_000) -> str:
    """Item 4 ("Purpose of Transaction") of a 13D in plain text, up to Item 5. Skips table-of-contents hits."""
    for rx4, rx5 in ((_ITEM4, _ITEM5), (_ITEM4_LOOSE, _ITEM5_LOOSE)):
        for m in rx4.finditer(text):
            m5 = rx5.search(text, m.end())
            seg = text[m.end(): m5.start()] if m5 else text[m.end(): m.end() + 6000]
            if len(seg.strip()) >= 80:
                return seg[:max_chars].strip()
    return ""


def classify_item4(item4: str) -> dict:
    """{activist: bool, deal: bool, keywords: [...], deal_keywords: [...]} for a 13D's Item 4 text."""
    t = _BOILERPLATE.sub(" ", item4)
    kw = [k for k, rx in _ACT.items() if rx.search(t)]
    deal = [k for k, rx in _DEAL.items() if rx.search(t)]
    return {"activist": bool(kw) and not deal, "deal": bool(deal), "keywords": kw, "deal_keywords": deal}


def filing_url(filename: str) -> str:
    return ARCHIVE_URL + filename


def parse_13d_submission(sub: str) -> dict:
    """Header + Item 4 classification of one SC 13D full submission text."""
    h = parse_sec_header(sub)
    docs = split_documents(sub)
    main = next((d for d in docs if d["type"].upper().startswith("SC 13D")), docs[0] if docs else None)
    text = html_to_text(main["text"]) if main else ""
    item4 = extract_item4(text)
    return {**h, "item4_chars": len(item4), **classify_item4(item4)}


def fetch_13d_filings(index: pd.DataFrame, client: edgar.EdgarClient | None = None,
                      cache_dir: Path = EVENTS_CACHE, start: pd.Timestamp = DEV_START,
                      end: pd.Timestamp = INDEX_END, log: Log = print) -> pd.DataFrame:
    """Download (cached) and parse every initial SC 13D filed in [start, end]. One row per accession."""
    _check_dev(end)
    c = client or events_client()
    ix = index[(index["form"] == "SC 13D") & (index["date_filed"] >= start) & (index["date_filed"] <= end)]
    ix = ix.drop_duplicates("accession")
    rows = []
    t0 = time.monotonic()
    for i, r in enumerate(ix.itertuples(index=False)):
        raw = fetch_head(c, filing_url(r.filename), cache_dir / "13d" / f"{r.accession}.txt.gz")
        if not raw:
            continue
        p = parse_13d_submission(raw.decode("latin-1"))
        p["index_date"] = r.date_filed
        p["accession"] = p["accession"] or r.accession
        rows.append(p)
        if i % 500 == 0:
            log(f"[13d] {i}/{len(ix)} filings, {time.monotonic() - t0:.0f}s")
    return pd.DataFrame(rows)


def filer_history(index: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(13D participations, 13G participations): one row per (accession, cik) with date_filed.

    Index rows can't tell filer from subject; each filing is listed under every party.
    """
    d = index[index["form"] == "SC 13D"][["accession", "cik", "date_filed"]].drop_duplicates()
    g = index[index["form"].isin({"SC 13G", "SC 13G/A"})][["accession", "cik", "date_filed"]].drop_duplicates()
    return d, g


def activist_13d_events(parsed: pd.DataFrame, index: pd.DataFrame, issuer_ciks: set[int] | None = None,
                        require_activist: bool = True) -> pd.DataFrame:
    """Event rows for initial SC 13Ds (activist-intent only when ``require_activist``).

    ``fields``: filers, keywords, ``filed_13g_before`` (any non-issuer filer CIK on an SC 13G[/A]
    filed before the event; ``issuer_ciks`` = CIKs in SEC's ticker map, treated as probable 13G
    *subjects*), ``prior_13d`` (max over filers of earlier initial SC 13Ds with another subject),
    ``repeat`` (prior_13d ≥ 2), ``activist``, ``deal``.
    """
    if parsed.empty:
        return empty_events()
    d13, g13 = filer_history(index)
    parties = d13.groupby("accession")["cik"].agg(set).to_dict()
    d_by = {k: g.sort_values("date_filed") for k, g in d13.groupby("cik")}
    g_first = g13.groupby("cik")["date_filed"].min()
    issuer_ciks = issuer_ciks or set()
    rows = []
    for r in parsed.itertuples(index=False):
        if r.form is None or r.form.strip() != "SC 13D" or r.subject is None or pd.isna(r.accepted_ts):
            continue
        if require_activist and not r.activist:
            continue
        subj = int(r.subject[0])
        filers = [int(k) for k, _ in r.filers if int(k) != subj]
        day = pd.Timestamp(r.accepted_ts).normalize()
        g13_before = any(k in g_first.index and g_first[k] < day and k not in issuer_ciks for k in filers)
        prior = 0
        for k in filers:
            h = d_by.get(k)
            if h is None:
                continue
            accs = h.loc[(h["date_filed"] < day) & (h["accession"] != r.accession), "accession"].unique()
            # every party of a filing is listed in the index, so "another subject" = subj not a party
            prior = max(prior, sum(1 for a in accs if subj not in parties.get(a, set())))
        rows.append({
            "cik": subj, "ticker": None, "accepted_ts": pd.Timestamp(r.accepted_ts), "form": "SC 13D", "items": "",
            "event_type": "activist_13d" if r.activist else "sc13d_other", "accession": r.accession,
            "fields": {"filers": filers, "filer_names": [n for k, n in r.filers if int(k) != subj],
                       "subject_name": r.subject[1], "keywords": list(r.keywords), "deal": bool(r.deal),
                       "activist": bool(r.activist), "filed_13g_before": bool(g13_before), "prior_13d": int(prior),
                       "repeat": prior >= 2},
        })
    out = pd.DataFrame(rows, columns=EVENT_COLUMNS) if rows else empty_events()
    return out[out["accepted_ts"] <= INDEX_END + pd.Timedelta(days=1)].reset_index(drop=True)


# ======================================================================== submissions JSON
def parse_submissions_block(block: dict, cik: int) -> pd.DataFrame:
    """One ``filings.recent``-style block → DataFrame (accepted_ts converted UTC → Eastern, tz-naive)."""
    if not block or not block.get("accessionNumber"):
        return pd.DataFrame(columns=["cik", "accession", "form", "filing_date", "accepted_ts", "items", "primary_doc"])
    df = pd.DataFrame({
        "accession": block["accessionNumber"], "form": block["form"],
        "filing_date": pd.to_datetime(block["filingDate"]),
        "accepted_ts": pd.to_datetime(block["acceptanceDateTime"], utc=True, errors="coerce"),
        "items": block.get("items", [""] * len(block["accessionNumber"])),
        "primary_doc": block.get("primaryDocument", [""] * len(block["accessionNumber"])),
    })
    df["accepted_ts"] = df["accepted_ts"].dt.tz_convert(ET).dt.tz_localize(None)
    df.insert(0, "cik", int(cik))
    return df


def load_submissions(cik: int, client: edgar.EdgarClient | None = None, start: pd.Timestamp = INDEX_START,
                     end: pd.Timestamp = INDEX_END) -> pd.DataFrame:
    """All filings of ``cik`` with filing_date in [start, end] (recent block + overflow files)."""
    _check_dev(end)
    c = client or events_client()
    name = f"CIK{int(cik):010d}.json"
    try:
        j = json.loads(c.cached(SUBMISSIONS_URL.format(name=name), f"submissions/{name}").read_text())
    except Exception:  # noqa: BLE001 — unknown CIK: no filings
        return parse_submissions_block({}, cik)
    blocks = [parse_submissions_block(j.get("filings", {}).get("recent", {}), cik)]
    for f in j.get("filings", {}).get("files", []):
        if pd.Timestamp(f["filingTo"]) < start or pd.Timestamp(f["filingFrom"]) > end:
            continue
        p = c.cached(SUBMISSIONS_URL.format(name=f["name"]), f"submissions/{f['name']}")
        blocks.append(parse_submissions_block(json.loads(p.read_text()), cik))
    df = pd.concat(blocks, ignore_index=True).drop_duplicates("accession")
    return df[(df["filing_date"] >= start) & (df["filing_date"] <= end)].reset_index(drop=True)


def primary_doc_url(cik: int, accession: str, doc: str) -> str:
    return f"{ARCHIVE_URL}edgar/data/{int(cik)}/{accession.replace('-', '')}/{doc}"


def fetch_primary_text(client: edgar.EdgarClient, cik: int, accession: str, doc: str,
                       cache_dir: Path = EVENTS_CACHE, max_bytes: int = 400_000) -> str:
    """Plain text of a filing document (first ``max_bytes``; the cache path encodes the limit)."""
    if not doc:
        return ""
    sub = "docs" if max_bytes <= 400_000 else "docs_full"
    raw = fetch_head(client, primary_doc_url(cik, accession, doc), cache_dir / sub / f"{accession}.gz", max_bytes)
    return html_to_text(raw.decode("latin-1")) if raw else ""


# ======================================================================== 8-K rules
_AUD_RESIGN = re.compile(
    r"\bresign(?:ed|s|ation)?\b|declin(?:ed|es|e|ing)\s+to\s+stand|will\s+not\s+stand\s+for|not\s+to\s+stand\s+for|"
    r"declin(?:ed|es|e|ing)\s+(?:to\s+seek\s+)?re-?(?:appointment|election|engagement)", re.I)
_DISMISS = re.compile(r"\bdismiss", re.I)
_CFO = r"(?:chief\s+financial\s+officer|\bC\.?F\.?O\.?\b|principal\s+financial\s+officer)"
_DEPART = re.compile(r"\bresign|\bretire|\bretirement\b|step(?:ped|s|ping)?\s+down|\bdepart|\bterminat|"
                     r"\bseparat(?:e|ion|ed)\b|will\s+leave|\bleaving\b", re.I)
_APPOINT = re.compile(r"\bappoint|\bnamed\b|\bname\s|\belect(?:ed|ion)?\b|\bpromot|\belevat|\bhired?\b|\bsucceed|"
                      r"\bsuccessor\b(?!\s+(?:has|is)\s+not)|"
                      r"will\s+(?:serve|become)|\bbec(?:ame|omes)\b|assume\s+the\s+(?:role|position|duties)|"
                      r"to\s+serve\s+as", re.I)
_NO_SUCCESSOR = re.compile(r"search\s+for\s+(?:a|her|his|their)\s+(?:permanent\s+)?(?:successor|replacement)|"
                           r"has\s+(?:commenced|begun|initiated)\s+a\s+search|successor\s+(?:has|is)\s+not|"
                           r"not\s+yet\s+(?:named|appointed|identified)", re.I)
_CFO_RX = re.compile(_CFO, re.I)
# sentence break: ". " / "; " before a capital, but not after an initial or a common abbreviation
_ABBR = ("[A-Z]", "Mr", "Ms", "Dr", "Jr", "Sr", "Mrs", "Inc", "Co", "No", "St", "Ltd", "Corp", "Messrs")
_SENT = re.compile(r"(?<=[.;])" + "".join(rf"(?<!\b{a}\.)" for a in _ABBR) + r"\s+(?=[A-Z(])")
_DIRECTOR = re.compile(r"member\s+of\s+the\s+board|as\s+a\s+director|from\s+the\s+board", re.I)


_NEXT_ITEM = re.compile(r"(?i:\bitem)\s*\d{1,2}\.\d{2}\b|\bSIGNATURES?\b")


def item_section(text: str, item: str, min_chars: int = 60) -> str:
    """Text of 8-K Item ``item`` ("5.02") up to the next item heading or the signatures.

    Uses the first heading occurrence followed by at least ``min_chars`` of text; "" if none.
    """
    rx = re.compile(rf"\bitem\s*{re.escape(item)}\b\.?", re.I)
    for m in rx.finditer(text):
        nxt = _NEXT_ITEM.search(text, m.end() + 5)
        seg = text[m.end(): nxt.start() if nxt else len(text)]
        if len(seg.strip()) >= min_chars:
            return seg.strip()
    return ""


def sentences(text: str) -> list[str]:
    return [s for s in _SENT.split(text) if s.strip()]


def auditor_resigned(text: str) -> bool:
    """Item 4.01: the accountant resigned or declined to stand (auditor-initiated), not a plain dismissal."""
    # sentence level, so the Item 304 heading/boilerplate "resigned ... or was dismissed" doesn't count
    return any(_AUD_RESIGN.search(s) and not _DISMISS.search(s) and not _DIRECTOR.search(s) for s in sentences(text))


def cfo_departure_without_successor(text: str) -> dict:
    """Item 5.02 heuristic: {departure, successor_named, flag}. See module/prereg spec."""
    sents = sentences(text)
    dep = [s for s in sents if _CFO_RX.search(s) and _DEPART.search(s) and not _DIRECTOR.search(s)]
    app = [s for s in sents if _CFO_RX.search(s) and _APPOINT.search(s) and not _NO_SUCCESSOR.search(s)]
    succ = bool(app)
    return {"departure": bool(dep), "successor_named": succ, "flag": bool(dep) and not succ}


# ======================================================================== going concern
_GC_STATE = re.compile(r"raised?s?\s+substantial\s+doubt|substantial\s+doubt\s+(?:exists|existed)|"
                       r"there\s+(?:is|was)\s+substantial\s+doubt|alleviated?s?\s+(?:the\s+)?substantial\s+doubt", re.I)
_GC_CONCERN = re.compile(r"going\s+concern|alleviat", re.I)
# hypothetical / accounting-standard boilerplate (ASU 2014-15 "evaluate whether there is substantial doubt")
_GC_HEDGE = re.compile(r"\b(?:whether|evaluat\w*|assess\w*|if|when|may|might|could|would|should|guidance|ASU|"
                       r"standards?|requires?|required|unless|event\s+that|defin\w*|deemed|subtopic|determin\w*|"
                       r"no\s+substantial|not\s+(?:raise|believe))\b", re.I)


def going_concern_language(text: str) -> bool:
    """True if a sentence *states* substantial doubt about going concern (or that it was alleviated).

    Sentences with hedges or standard-setting language ("whether", "may", "could", "ASU",
    "requires" ...) don't count, so ASU 2014-15 boilerplate and risk-factor hypotheticals are ignored.
    """
    if not _GC_STATE.search(text):
        return False
    return bool(going_concern_sentence(text))


def going_concern_sentence(text: str) -> str:
    """The first sentence that states going-concern doubt ("" if none)."""
    if not _GC_STATE.search(text):
        return ""
    return next((s for s in sentences(text) if _GC_STATE.search(s) and _GC_CONCERN.search(s)
                 and not _GC_HEDGE.search(s)), "")


def verified_going_concern_text(client: edgar.EdgarClient, cik: int, accession: str, doc: str,
                                cache_dir: Path = EVENTS_CACHE) -> str:
    """Fetch a whole 10-K document (not kept) and return its going-concern sentence; caches only the result."""
    path = cache_dir / "gc_verify" / f"{accession}_{re.sub(r'[^A-Za-z0-9._-]', '_', doc)}.json"
    if path.exists():
        return json.loads(path.read_text())["sentence"]
    tmp = cache_dir / "gc_verify" / "_tmp.gz"
    tmp.unlink(missing_ok=True)
    raw = fetch_head(client, primary_doc_url(cik, accession, doc), tmp, max_bytes=40_000_000)
    tmp.unlink(missing_ok=True)
    sent = going_concern_sentence(html_to_text(raw.decode("latin-1"))) if raw else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sentence": sent, "bytes": len(raw)}))
    return sent


def fts_going_concern(ciks: Iterable[int], year: int, client: edgar.EdgarClient | None = None,
                      cache_dir: Path = EVENTS_CACHE, batch: int = 60) -> pd.DataFrame:
    """EDGAR full-text search hits for 10-K "substantial doubt" + "going concern" filed in ``year``.

    Returns DataFrame[accession, cik, file_date, doc]. Cached per (year, batch).
    """
    _check_dev(pd.Timestamp(f"{year}-01-01"))
    c = client or events_client()
    ciks = sorted({int(k) for k in ciks})
    rows = []
    for b in range(0, len(ciks), batch):
        chunk = ciks[b: b + batch]
        path = cache_dir / "fts" / f"gc_{year}_{chunk[0]}_{chunk[-1]}_{len(chunk)}.json"
        if path.exists():
            hits = json.loads(path.read_text())
        else:
            hits, start, fails = [], 0, 0
            while True:
                params = {"q": '"substantial doubt" "going concern"', "forms": "10-K", "dateRange": "custom",
                          "startdt": f"{year}-01-01", "enddt": f"{year}-12-31",
                          "ciks": ",".join(f"{k:010d}" for k in chunk), "from": start}
                _throttle(c)
                r = c.session.get(FTS_URL, params=params, timeout=60)
                if r.status_code in (429, 500, 502, 503):
                    time.sleep(5)
                    continue
                r.raise_for_status()
                body = r.json()
                if "hits" not in body:          # transient search-backend error: back off and retry
                    fails += 1
                    if fails > 6:
                        raise RuntimeError(f"EDGAR full-text search failing: {str(body)[:200]}")
                    time.sleep(5 * fails)
                    continue
                j = body["hits"]
                for h in j["hits"]:
                    s = h["_source"]
                    hits.append({"id": h["_id"], "ciks": s.get("ciks", []), "file_date": s.get("file_date"),
                                 "form": s.get("form"), "root_forms": s.get("root_forms", [])})
                start += len(j["hits"])
                if not j["hits"] or start >= j["total"]["value"]:
                    break
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(hits))
        for h in hits:
            if h.get("form") != "10-K":
                continue
            acc, _, doc = h["id"].partition(":")
            for k in h["ciks"]:
                if int(k) in set(chunk):
                    rows.append({"accession": acc, "cik": int(k), "file_date": pd.Timestamp(h["file_date"]),
                                 "doc": doc})
    return pd.DataFrame(rows, columns=["accession", "cik", "file_date", "doc"]).drop_duplicates(["accession", "cik"])


# ======================================================================== red-flag events
def _row(cik, accepted, form, items, etype, acc, fields) -> dict:
    return {"cik": int(cik), "ticker": None, "accepted_ts": pd.Timestamp(accepted), "form": form, "items": items,
            "event_type": etype, "accession": acc, "fields": fields}


def red_flag_events_for_cik(cik: int, subs: pd.DataFrame, client: edgar.EdgarClient | None,
                            gc_hits: pd.DataFrame | None = None, cache_dir: Path = EVENTS_CACHE,
                            text_fn: Callable[..., str] | None = None) -> list[dict]:
    """Red flags (except lockups) from one issuer's DEV filings.

    ``text_fn(cik, accession, doc, full=False)`` → text (``full``: whole 10-K, not the first 400 KB).
    """
    if text_fn is None:
        c = client or events_client()

        def text_fn(k, a, d, full=False):
            if full:
                return verified_going_concern_text(c, k, a, d, cache_dir)
            return fetch_primary_text(c, k, a, d, cache_dir)
    out: list[dict] = []
    s = subs[(subs["accepted_ts"] >= DEV_START) & (subs["accepted_ts"] <= INDEX_END + pd.Timedelta(days=1))]
    for r in s.itertuples(index=False):
        items = str(r.items or "")
        if r.form in ("NT 10-K", "NT 10-Q"):
            out.append(_row(cik, r.accepted_ts, r.form, items, "late_filing", r.accession, {}))
        elif r.form == "8-K":
            its = {x.strip() for x in items.split(",")}
            if "4.01" in its:
                t = item_section(text_fn(cik, r.accession, r.primary_doc), "4.01")
                if t and auditor_resigned(t):
                    out.append(_row(cik, r.accepted_ts, r.form, items, "auditor_resign", r.accession, {}))
            if "5.02" in its:
                t = item_section(text_fn(cik, r.accession, r.primary_doc), "5.02")
                res = cfo_departure_without_successor(t) if t else {"flag": False}
                if res["flag"]:
                    out.append(_row(cik, r.accepted_ts, r.form, items, "cfo_exit_no_successor", r.accession, res))
    if gc_hits is not None and len(gc_hits):
        acc_ts = s.set_index("accession")["accepted_ts"].to_dict()
        for h in gc_hits[gc_hits["cik"] == cik].itertuples(index=False):
            ts = acc_ts.get(h.accession)
            if ts is None:
                continue
            t = text_fn(cik, h.accession, h.doc, full=True)
            if t and going_concern_language(t):
                out.append(_row(cik, ts, "10-K", "", "going_concern", h.accession,
                                {"doc": h.doc, "sentence": t[:300]}))
    return out


def lockup_events(subs: pd.DataFrame, first_bar: pd.Timestamp | None, cik: int, days: int = 180,
                  window_before: int = 30) -> list[dict]:
    """IPO lockup expiry: earliest 424B4 within −5…+10 days of the ticker's first Alpaca bar.

    The event row's ``accepted_ts`` is the **start of the flag window** (expiry − 30 days, known in
    advance from the prospectus); ``fields`` holds ipo/expiry dates.
    """
    if first_bar is None or pd.isna(first_bar):
        return []
    p = subs[subs["form"] == "424B4"].sort_values("filing_date")
    if p.empty:
        return []
    ipo = p.iloc[0]
    gap = (pd.Timestamp(first_bar) - ipo["filing_date"]).days
    if not -5 <= gap <= 10:
        return []
    expiry = ipo["filing_date"] + pd.Timedelta(days=days)
    start = expiry - pd.Timedelta(days=window_before)
    if start > INDEX_END or start < DEV_START:
        return []
    return [_row(cik, start, "424B4", "", "lockup_expiry", ipo["accession"],
                 {"ipo": ipo["filing_date"], "expiry": expiry})]


# ======================================================================== ticker mapping
@dataclass
class TickerSources:
    """Inputs for CIK → ticker at a date.

    ``universe_map``: instrument → CIK (stock_inputs cik_map) with spans (first/last session).
    ``insider_symbols``: (issuer_cik, ticker, first, last, n) from Forms 3/4/5.
    ``current_map``: SEC current ticker → CIK. ``bars_span``: ticker/instrument → (first, last) Alpaca bar.
    """
    universe_map: pd.DataFrame          # index instrument; columns cik, first, last
    insider_symbols: pd.DataFrame
    current_map: pd.DataFrame
    bars_span: pd.DataFrame             # index instrument; columns first, last
    _by_base: dict | None = None

    def instruments(self, ticker: str) -> list[str]:
        """Instruments (``TK`` and older ``TK~YYYYMMDD`` segments) that traded under ``ticker``."""
        if self._by_base is None:
            d: dict[str, list[str]] = {}
            for n in self.bars_span.index:
                d.setdefault(str(n).split("~")[0], []).append(str(n))
            self._by_base = d
        return self._by_base.get(ticker, [])


def map_ticker(cik: int, when: pd.Timestamp, src: TickerSources, pad_days: int = 180) -> tuple[str | None, str]:
    """(instrument, source) for an issuer CIK at ``when``; the instrument's bars must cover ``when``."""
    when = pd.Timestamp(when).normalize()
    ciks = {int(cik), *edgar.PREDECESSOR_CIKS.get(int(cik), ())}
    succ = [k for k, preds in edgar.PREDECESSOR_CIKS.items() if int(cik) in preds]
    ciks |= set(succ)
    um = src.universe_map
    cand = um[um["cik"].isin(ciks) & (um["first"] <= when + pd.Timedelta(days=5)) & (um["last"] >= when)]
    if len(cand):
        return str(cand.index[0]), "universe"
    def covering(tk: str) -> str | None:
        for n in src.instruments(tk):
            f, last = src.bars_span.at[n, "first"], src.bars_span.at[n, "last"]
            if f <= when + pd.Timedelta(days=5) and last >= when:
                return n
        return None

    ins = src.insider_symbols
    pad = pd.Timedelta(days=pad_days)
    g = ins[ins["issuer_cik"].isin(ciks) & (ins["first"] <= when + pad) & (ins["last"] >= when - pad)]
    for tk in g.groupby("ticker")["n"].sum().sort_values(ascending=False).index:
        n = covering(str(tk))
        if n:
            return n, "insider"
    cm = src.current_map
    for tk in cm.loc[cm["cik"].isin(ciks), "ticker"]:
        n = covering(str(tk).replace("-", "."))
        if n:
            return n, "ticker_map"
    return None, "unmapped"


def map_tickers(events: pd.DataFrame, src: TickerSources) -> pd.DataFrame:
    ev = events.copy()
    res = [map_ticker(k, t, src) for k, t in zip(ev["cik"], ev["accepted_ts"], strict=True)]
    ev["ticker"] = [r[0] for r in res]
    ev["ticker_source"] = [r[1] for r in res]
    return ev


def bars_spans(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = {k: (f.index[0], f.index[-1]) for k, f in frames.items() if len(f)}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["first", "last"])


def load_insider_symbols(cache_dir: Path = SHARED_EDGAR_CACHE, start_year: int = 2015) -> pd.DataFrame:
    """Per-quarter (issuer_cik, ticker, first, last, n) tables from Forms 3/4/5 (built by the
    delisted-names work into ``insider_symbols/``); falls back to P/S trades' issuer tickers."""
    frames = []
    for y in range(start_year, INDEX_END.year + 1):
        for q in range(1, 5):
            p = cache_dir / "insider_symbols" / f"{y}q{q}.pkl"
            if p.exists():
                frames.append(pd.read_pickle(p))
    if frames:
        df = pd.concat(frames, ignore_index=True)
        return df.groupby(["issuer_cik", "ticker"], as_index=False).agg(first=("first", "min"), last=("last", "max"),
                                                                          n=("n", "sum"))
    t = edgar.load_insider_trades(start_year=start_year, end_year=INDEX_END.year,
                                  client=edgar.EdgarClient(cache_dir=cache_dir))
    t = t.dropna(subset=["issuer_cik", "issuer_ticker"])
    t = t.assign(ticker=t["issuer_ticker"].astype(str).str.upper().str.replace("-", ".", regex=False))
    return t.groupby(["issuer_cik", "ticker"], as_index=False).agg(first=("filing_date", "min"),
                                                                     last=("filing_date", "max"),
                                                                     n=("filing_date", "size"))


def dedupe_events(events: pd.DataFrame) -> pd.DataFrame:
    """One event per (cik, event_type, accepted day): keeps the earliest."""
    ev = events.sort_values("accepted_ts")
    key = ev["accepted_ts"].dt.normalize()
    return ev[~pd.DataFrame({"c": ev["cik"], "t": ev["event_type"], "d": key}).duplicated()].reset_index(drop=True)


def clip_events(events: pd.DataFrame) -> pd.DataFrame:
    """Drop anything accepted after the DEV end (belt and braces)."""
    return events[events["accepted_ts"] < INDEX_END + pd.Timedelta(days=1)].reset_index(drop=True)


# ======================================================================== E-FRI8K: after-hours bad-news 8-Ks
# Spec: research/prereg/explore_friday_8k.md. Event type ``bad_8k``; ``fields['group']`` is "dump"
# (Friday / holiday-eve after 16:00 ET), "weekday" (Mon–Thu market hours) or None (neither).
BAD_NEWS_ITEMS = ("1.02", "2.05", "2.06", "4.01", "4.02", "5.02")
EARNINGS_ITEM = "2.02"
_ITEM_CODE = re.compile(r"\b(\d{1,2}\.\d{2})\b")


def parse_items(items: str | None) -> frozenset[str]:
    """8-K ``items`` string ("5.02,9.01" / "Item 5.02; 9.01") → frozenset of ``N.NN`` codes."""
    return frozenset(_ITEM_CODE.findall(str(items or "")))


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> pd.Timestamp:
    """n-th (1-based; −1 = last) ``weekday`` (Mon = 0) of a month."""
    if n > 0:
        d = pd.Timestamp(year=year, month=month, day=1)
        d += pd.Timedelta(days=(weekday - d.weekday()) % 7)
        return d + pd.Timedelta(weeks=n - 1)
    d = pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
    return d - pd.Timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year: int) -> pd.Timestamp:
    """Gregorian Easter Sunday (anonymous / Meeus algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return pd.Timestamp(year=year, month=month, day=day)


def _observed(d: pd.Timestamp) -> pd.Timestamp:
    """NYSE weekend rule: Saturday → Friday, Sunday → Monday."""
    return d - pd.Timedelta(days=1) if d.weekday() == 5 else d + pd.Timedelta(days=1) if d.weekday() == 6 else d


NYSE_SPECIAL_CLOSURES = (pd.Timestamp("2018-12-05"),)   # national day of mourning (G.H.W. Bush); DEV only


def nyse_holidays(start_year: int = 2015, end_year: int = INDEX_END.year + 1) -> pd.DatetimeIndex:
    """NYSE full-day weekday closures by rule (plus special closures), ``start_year``–``end_year``.

    New Year's Day: Sunday → Monday; Saturday → no closure (NYSE doesn't close the prior Friday).
    """
    out = []
    for y in range(start_year, end_year + 1):
        ny = pd.Timestamp(year=y, month=1, day=1)
        if ny.weekday() != 5:
            out.append(_observed(ny))
        out += [_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), _easter(y) - pd.Timedelta(days=2),
                _nth_weekday(y, 5, 0, -1), _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4)]
        if y >= 2022:
            out.append(_observed(pd.Timestamp(year=y, month=6, day=19)))
        out += [_observed(pd.Timestamp(year=y, month=7, day=4)), _observed(pd.Timestamp(year=y, month=12, day=25))]
    out += [d for d in NYSE_SPECIAL_CLOSURES if start_year <= d.year <= end_year]
    return pd.DatetimeIndex(sorted(set(out)))


def is_session(d: pd.Timestamp, holidays: pd.DatetimeIndex) -> bool:
    d = pd.Timestamp(d).normalize()
    return d.weekday() < 5 and d not in holidays


def is_holiday_eve(d: pd.Timestamp, holidays: pd.DatetimeIndex) -> bool:
    """Session ``d`` whose next weekday is an exchange holiday."""
    d = pd.Timestamp(d).normalize()
    if not is_session(d, holidays):
        return False
    return d + pd.Timedelta(days=3 if d.weekday() == 4 else 1) in holidays


def possible_early_close(d: pd.Timestamp, holidays: pd.DatetimeIndex) -> bool:
    """July 3, the day after Thanksgiving, or December 24 on a session (where NYSE 13:00 closes happen)."""
    d = pd.Timestamp(d).normalize()
    if not is_session(d, holidays):
        return False
    return (d.month, d.day) in ((7, 3), (12, 24)) or d == _nth_weekday(d.year, 11, 3, 4) + pd.Timedelta(days=1)


def timing_group(ts: pd.Timestamp, holidays: pd.DatetimeIndex) -> str | None:
    """"dump" (≥ 16:00 ET on a Friday or a holiday eve), "weekday" (Mon–Thu session, 09:30 ≤ t < 16:00,
    not a possible early close), else None. ``ts`` is tz-naive Eastern."""
    if ts is None or pd.isna(ts):
        return None
    ts = pd.Timestamp(ts)
    d = ts.normalize()
    tod = ts - d
    if tod >= pd.Timedelta(hours=16) and (d.weekday() == 4 or is_holiday_eve(d, holidays)):
        return "dump"
    if (d.weekday() <= 3 and is_session(d, holidays) and not possible_early_close(d, holidays)
            and pd.Timedelta(hours=9, minutes=30) <= tod < pd.Timedelta(hours=16)):
        return "weekday"
    return None


def submission_txt_url(cik: int, accession: str) -> str:
    return f"{ARCHIVE_URL}edgar/data/{int(cik)}/{accession}.txt"


def fetch_acceptance(client: edgar.EdgarClient, cik: int, accession: str, cache_dir: Path = EVENTS_CACHE
                     ) -> pd.Timestamp:
    """ACCEPTANCE-DATETIME (Eastern, to the second) from the submission header (first 8 KB, cached); NaT if none."""
    raw = fetch_head(client, submission_txt_url(cik, accession), cache_dir / "hdr8k" / f"{accession}.gz", 8_000)
    if not raw:
        return pd.NaT
    return parse_sec_header(raw.decode("latin-1"))["accepted_ts"]


_DEPARTURE = re.compile(
    r"\bresign(?:ed|s|ation|ing)?\b|\bretire(?:d|s|ment)?\b|\bretiring\b|step(?:ped|s|ping)?\s+down|"
    r"will\s+(?:leave|depart)|\bdeparted\b|\bdeparture\s+of\s+(?:mr|ms|mrs|dr)\b|"
    r"terminated\s+(?:his|her|the)?\s*employment|\bwas\s+terminated\b|"
    r"not\s+to\s+stand\s+for\s+re-?election|will\s+not\s+stand\s+for\s+re-?election", re.I)
# contractual hypotheticals in compensation 5.02s ("in the event of a resignation for good reason")
_DEPARTURE_HYPO = re.compile(r"good\s+reason|without\s+cause|for\s+cause|in\s+the\s+event", re.I)


def departure_502(section: str) -> bool:
    """Item 5.02 section text announces a departure (not just an appointment or a pay change)."""
    return any(_DEPARTURE.search(s) and not _DEPARTURE_HYPO.search(s) for s in sentences(section))


def bad_news_items(items: frozenset[str], text_502: Callable[[], str] | None = None) -> list[str]:
    """Bad-news items of one 8-K ([] if it has Item 2.02). 5.02 counts only if ``text_502()`` shows a departure."""
    if EARNINGS_ITEM in items:
        return []
    out = [i for i in BAD_NEWS_ITEMS if i in items and i != "5.02"]
    if "5.02" in items and text_502 is not None:
        sec = item_section(text_502(), "5.02")
        if sec and departure_502(sec):
            out.append("5.02")
    return sorted(out)


def bad_8k_events_for_cik(cik: int, subs: pd.DataFrame, holidays: pd.DatetimeIndex,
                          text_fn: Callable[[int, str, str], str],
                          accept_fn: Callable[[int, str], pd.Timestamp] | None = None) -> list[dict]:
    """``bad_8k`` rows for one issuer's DEV 8-Ks with ≥ 1 bad-news item and no Item 2.02.

    ``accept_fn(cik, accession)`` → header ACCEPTANCE-DATETIME (NaT → fall back to the submissions
    JSON time, UTC converted to Eastern). ``fields``: bad_items, group, ts_source, json_ts.
    """
    out: list[dict] = []
    s = subs[(subs["form"] == "8-K") & (subs["accepted_ts"] >= DEV_START)
             & (subs["accepted_ts"] < INDEX_END + pd.Timedelta(days=1))]
    for r in s.itertuples(index=False):
        its = parse_items(r.items)
        if EARNINGS_ITEM in its or not its & set(BAD_NEWS_ITEMS):
            continue
        bad = bad_news_items(its, lambda r=r: text_fn(cik, r.accession, r.primary_doc))
        if not bad:
            continue
        ts = accept_fn(cik, r.accession) if accept_fn is not None else pd.NaT
        src = "header"
        if ts is None or pd.isna(ts):
            ts, src = pd.Timestamp(r.accepted_ts), "json"
        _check_dev(ts)
        out.append(_row(cik, ts, "8-K", str(r.items or ""), "bad_8k", r.accession,
                        {"bad_items": bad, "group": timing_group(ts, holidays), "ts_source": src,
                         "json_ts": pd.Timestamp(r.accepted_ts)}))
    return out


# ======================================================================== E-PEAD8K: earnings 8-Ks (Item 2.02)
# Spec: research/prereg/explore_pead_8k.md. Event type ``earnings_8k``: one row per 8-K carrying Item 2.02,
# timed by the header ACCEPTANCE-DATETIME; ``fields``: ts_source, json_ts. The announcement session d0
# (:func:`announcement_sessions`) and SUE dated at the 8-K (:func:`sue_at_announcement`) live here too.
EPS_TAG = ("us-gaap", "EarningsPerShareDiluted")
EPS_UNIT = "USD/shares"
EPS_FORMS = {"10-Q", "10-K"}          # matching filing: originals only
PRE_OPEN = pd.Timedelta(hours=9, minutes=30)
_EPS_COLS = ["start", "end", "days", "val", "accn", "form", "filed"]


def earnings_8k_candidates(subs: pd.DataFrame) -> pd.DataFrame:
    """DEV 8-Ks (not 8-K/A) of one issuer's submissions table whose items include 2.02."""
    s = subs[(subs["form"] == "8-K") & (subs["accepted_ts"] >= DEV_START)
             & (subs["accepted_ts"] < INDEX_END + pd.Timedelta(days=1))]
    return s[s["items"].map(lambda x: EARNINGS_ITEM in parse_items(x)).astype(bool)].reset_index(drop=True)


def earnings_8k_events_for_cik(cik: int, subs: pd.DataFrame,
                               accept_fn: Callable[[int, str], pd.Timestamp] | None = None,
                               keep_fn: Callable[[pd.Timestamp], bool] | None = None) -> list[dict]:
    """``earnings_8k`` rows for one issuer. ``keep_fn(json_ts)`` pre-filters before any header fetch
    (e.g. "issuer in the universe near this date"); ``accept_fn`` as in :func:`bad_8k_events_for_cik`
    (NaT → the submissions-JSON time, UTC → Eastern)."""
    out: list[dict] = []
    for r in earnings_8k_candidates(subs).itertuples(index=False):
        if keep_fn is not None and not keep_fn(pd.Timestamp(r.accepted_ts)):
            continue
        ts = accept_fn(cik, r.accession) if accept_fn is not None else pd.NaT
        src = "header"
        if ts is None or pd.isna(ts):
            ts, src = pd.Timestamp(r.accepted_ts), "json"
        _check_dev(ts)
        out.append(_row(cik, ts, "8-K", str(r.items or ""), "earnings_8k", r.accession,
                        {"ts_source": src, "json_ts": pd.Timestamp(r.accepted_ts)}))
    return out


def announcement_sessions(accepted_ts: pd.Series | Iterable, sessions: pd.DatetimeIndex) -> pd.Series:
    """d0 per acceptance time (tz-naive Eastern): the acceptance day if it is a session and the time is
    strictly before 09:30:00, else the next session (NaT past the last session)."""
    ts = pd.to_datetime(accepted_ts if isinstance(accepted_ts, pd.Series) else pd.Series(list(accepted_ts)))
    sess = pd.DatetimeIndex(sessions).sort_values()
    # first session s with s + 09:30 > t  ⇔  s > t − 09:30
    pos = sess.searchsorted((ts - PRE_OPEN).to_numpy(), side="right")
    return pd.Series(pd.to_datetime([sess[p] if p < len(sess) else pd.NaT for p in pos]), index=ts.index)


def dedupe_announcements(ev: pd.DataFrame, min_gap_days: int = 30, key: str = "cik") -> pd.DataFrame:
    """One event per (key, d0) (earliest acceptance), then drop any event whose d0 is < ``min_gap_days``
    calendar days after the previously *kept* event of the same key. Needs columns key, d0, accepted_ts."""
    ev = ev.sort_values("accepted_ts").drop_duplicates([key, "d0"]).sort_values([key, "d0"])
    keep, last = [], {}
    for k, d in zip(ev[key], ev["d0"], strict=True):
        prev = last.get(k)
        ok = prev is None or (pd.Timestamp(d) - prev).days >= min_gap_days
        keep.append(ok)
        if ok:
            last[k] = pd.Timestamp(d)
    return ev[keep].sort_values("accepted_ts").reset_index(drop=True)


def _empty_eps() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c in ("start", "end", "filed") else
                                      float if c in ("val", "days") else object) for c in _EPS_COLS})


def parse_eps_facts(raw: dict, filed_max: pd.Timestamp = INDEX_END) -> pd.DataFrame:
    """Diluted EPS duration facts (USD/shares, 10-Q/10-K family) of a companyfacts JSON filed ≤ ``filed_max``
    (default: the DEV end, so no 2023+ document is ever read). One row per (accn, start, end)."""
    tax, tag = EPS_TAG
    e = raw.get("facts", {}).get(tax, {}).get(tag, {}).get("units", {}).get(EPS_UNIT, [])
    rows = [{"start": x["start"], "end": x["end"], "val": x["val"], "accn": x["accn"], "form": x["form"],
             "filed": x["filed"]} for x in e if x.get("form") in edgar.PERIODIC_FORMS and x.get("start")]
    if not rows:
        return _empty_eps()
    df = pd.DataFrame(rows)
    for c in ("start", "end", "filed"):
        df[c] = pd.to_datetime(df[c])
    df["val"] = df["val"].astype(float)
    df["days"] = (df["end"] - df["start"]).dt.days.astype(float)
    df = df[df["filed"] <= pd.Timestamp(filed_max)]
    return df.drop_duplicates(["accn", "start", "end"]).sort_values(["filed", "end"]).reset_index(drop=True)[_EPS_COLS]


def load_eps_facts(cik: int, cache_dir: Path = SHARED_EDGAR_CACHE) -> pd.DataFrame:
    """Cached companyfacts diluted EPS of one CIK (empty if not cached; never downloads)."""
    p = cache_dir / f"companyfacts/CIK{int(cik):010d}.json"
    return parse_eps_facts(json.loads(p.read_text())) if p.exists() else _empty_eps()


def latest_known(eps: pd.DataFrame) -> pd.DataFrame:
    """Latest filed value per (start, end) among the given facts."""
    return eps.sort_values("filed").drop_duplicates(["start", "end"], keep="last")


def quarterly_eps(known: pd.DataFrame) -> pd.Series:
    """Quarter end → quarterly diluted EPS (3-month facts; a missing fiscal Q4 = FY − 9-month YTD, same start)."""
    k = latest_known(known)
    q = k[k["days"].between(75, 105)].drop_duplicates("end", keep="last")
    vals = dict(zip(q["end"], q["val"], strict=True))
    nine = k[k["days"].between(255, 290)]
    for a in k[k["days"].between(340, 390)].itertuples(index=False):
        if any(abs((e - a.end).days) <= 10 for e in vals):
            continue
        m = nine[(nine["start"] - a.start).abs() <= pd.Timedelta(days=10)]
        if len(m):
            vals[a.end] = a.val - m.iloc[-1]["val"]
    return pd.Series(list(vals.values()), index=pd.DatetimeIndex(list(vals.keys())), dtype=float).sort_index()


def matching_filing(eps: pd.DataFrame, accepted: pd.Timestamp, max_lag_days: int = 75,
                    max_age_days: int = 120) -> tuple[str, pd.Timestamp, str] | None:
    """(accn, period end, form) of the earliest original 10-Q/10-K filed in [acceptance date, +max_lag_days]
    whose period end (latest duration end in it) is 0–``max_age_days`` days before the acceptance date."""
    d = pd.Timestamp(accepted).normalize()
    f = eps[eps["form"].isin(EPS_FORMS) & (eps["filed"] >= d) & (eps["filed"] <= d + pd.Timedelta(days=max_lag_days))]
    if f.empty:
        return None
    g = f.groupby("accn").agg(filed=("filed", "min"), end=("end", "max"), form=("form", "first")).sort_values("filed")
    for accn, r in g.iterrows():
        if 0 <= (d - r["end"]).days <= max_age_days:
            return str(accn), pd.Timestamp(r["end"]), str(r["form"])
    return None


SPLIT_TOL = 0.2


def split_factor(prior: pd.DataFrame, own: pd.DataFrame, tol: float = SPLIT_TOL) -> float:
    """Old-basis / new-basis EPS ratio when a stock split happened between the earlier filings and the matching
    one (1.0 otherwise). Compares the most recent period reported both before the 8-K and as a comparative in
    the matching filing (same start/end); only a ratio outside 1 ± ``tol`` with both values of the same sign
    counts as a split, so ordinary small restatements never change the pre-8-K history."""
    p = latest_known(prior)
    m = p.merge(own[["start", "end", "val"]], on=["start", "end"], suffixes=("_old", "_new"))
    m = m[(m["val_new"].abs() > 0.02) & (m["val_old"] * m["val_new"] > 0)].sort_values("end")
    if m.empty:
        return 1.0
    r = float(m.iloc[-1]["val_old"] / m.iloc[-1]["val_new"])
    return r if abs(r - 1) > tol else 1.0


def sue_at_announcement(eps: pd.DataFrame, accepted: pd.Timestamp, n_hist: int = 8, min_hist: int = 6,
                        max_lag_days: int = 75) -> dict | None:
    """SUE dated at the 8-K: EPS_q from the matching 10-Q/10-K (:func:`matching_filing`); EPS_{q−4} and the
    ``n_hist`` earlier seasonal changes only from facts filed **before** the acceptance date.

    Pre-8-K values are put on the matching filing's per-share basis when a stock split happened in between
    (:func:`split_factor`). Returns {sue, eps_q, eps_q4, quarter_end, accn, form, n_hist, split} or None."""
    m = matching_filing(eps, accepted, max_lag_days)
    if m is None:
        return None
    accn, end, form = m
    prior = eps[eps["filed"] < pd.Timestamp(accepted).normalize()]
    own = eps[eps["accn"] == accn]
    split = split_factor(prior, own)          # old-basis / new-basis (stock split between filings), else 1
    near = (own["end"] - end).abs() <= pd.Timedelta(days=3)
    cur = own[own["days"].between(75, 105) & near]
    if len(cur):
        eps_q = float(cur.iloc[-1]["val"])
    else:     # fiscal Q4 in a 10-K: FY − the 9-month YTD known before the 8-K
        fy = own[own["days"].between(340, 390) & near]
        if fy.empty:
            return None
        n9 = prior[prior["days"].between(255, 290) & ((prior["start"] - fy.iloc[-1]["start"]).abs()
                                                       <= pd.Timedelta(days=10))]
        if n9.empty:
            return None
        eps_q = float(fy.iloc[-1]["val"]) - float(n9.sort_values("filed").iloc[-1]["val"]) / split
    qv = quarterly_eps(prior) / split
    qv = qv[qv.index < end - pd.Timedelta(days=20)]
    ends = list(qv.index)

    def prior_year(e: pd.Timestamp) -> pd.Timestamp | None:
        c = [x for x in ends if abs((e - x).days - 364) <= 12]
        return c[0] if c else None

    p4 = prior_year(end)
    if p4 is None:
        return None
    hist = [qv[e] - qv[p] for e in ends if (p := prior_year(e)) is not None][-n_hist:]
    if len(hist) < min_hist:
        return None
    sd = float(pd.Series(hist).std(ddof=1))
    if not sd > 0:
        return None
    return {"sue": (eps_q - float(qv[p4])) / sd, "eps_q": eps_q, "eps_q4": float(qv[p4]), "quarter_end": end,
            "accn": accn, "form": form, "n_hist": len(hist), "split": split}


