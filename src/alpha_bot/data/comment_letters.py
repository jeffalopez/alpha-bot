"""SEC comment letters (EDGAR forms UPLOAD = staff letter, CORRESP = company reply), dated by PUBLIC release (DEV only).

Spec: ``research/prereg/explore_comment_letters.md``; facts: ``research/topics/sec-comment-letters.md``.

**Dating (the look-ahead trap).** The quarterly ``full-index`` and the submissions JSON date an UPLOAD/CORRESP by
its letter / submission date, often months before the SEC releases the conversation (≥ 20 business days after the
review closes). The **daily index** (``daily-index/<y>/QTR<q>/master.<yyyymmdd>.idx``, "Daily Index of EDGAR
Dissemination Feed") lists each one on the day it was disseminated, i.e. made public. That day is the only date used
here (``public_date``); the old "Date Filed" is kept as ``letter_date`` for reference.

**Holdout lock:** no daily index after :data:`DEV_END` (2022-12-31) is fetched; asking for one raises
:class:`~alpha_bot.backtest.research.HoldoutViolation`. A conversation released in 2023 does not exist here.

Downloads go through the repo's polite SEC client (``data/edgar.py``: User-Agent, ≤ 5 req/s) and are cached under
``~/alpha-bot/data/cache/edgar/events/comment_letters/`` (one small pickle per quarter of filtered rows, gzip'd
headers and CORRESP text heads).
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import edgar
from alpha_bot.data import events as E

DAILY_URL = "https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/master.{ymd}.idx"
CACHE = E.EVENTS_CACHE / "comment_letters"
DEV_START = pd.Timestamp("2016-01-01")
DEV_END = pd.Timestamp("2022-12-31")
FORMS = {"UPLOAD", "CORRESP"}
# Filing reviews of periodic / current reports (the Dechow-Lawrence-Ryans 2016 setting).
PERIODIC_FORMS = frozenset({"10-K", "10-K/A", "10-KT", "10-Q", "10-Q/A", "8-K", "8-K/A", "20-F", "20-F/A",
                            "40-F", "40-F/A", "6-K"})
REVREC = re.compile(r"revenue\s+recognition|ASC\s*60[56]|Topic\s*60[56]", re.I)
_REF = re.compile(r"PUBLIC REFERENCE ACCESSION NUMBER:\s*(\d{10}-\d{2}-\d{6})")
_SECDOC = re.compile(r"<SEC-DOCUMENT>[^\n:]*:\s*(\d{8})")
ROW_COLUMNS = ["public_date", "cik", "company", "form", "letter_date", "accession", "filename"]

Log = Callable[[str], None]


def _check(day: pd.Timestamp) -> None:
    if pd.Timestamp(day).normalize() > DEV_END:
        raise HoldoutViolation(f"{pd.Timestamp(day).date()} is after {DEV_END.date()}: comment letters are DEV-only")


def daily_url(day: pd.Timestamp) -> str:
    d = pd.Timestamp(day)
    return DAILY_URL.format(y=d.year, q=(d.month - 1) // 3 + 1, ymd=f"{d:%Y%m%d}")


def parse_daily_index(text: str, day: pd.Timestamp, forms: set[str] = FORMS) -> pd.DataFrame:
    """One daily ``master.<yyyymmdd>.idx`` → rows of ``forms`` with ``public_date`` = that day."""
    df = E.parse_master_index(text, forms)
    out = pd.DataFrame({"public_date": pd.Timestamp(day).normalize(), "cik": df["cik"], "company": df["company"],
                        "form": df["form"], "letter_date": df["date_filed"], "accession": df["accession"],
                        "filename": df["filename"]})
    return out[ROW_COLUMNS].reset_index(drop=True)


def _fetch_text(client: edgar.EdgarClient, url: str, retries: int = 5) -> str | None:
    """GET a daily index. None if EDGAR has no file that day (closed: 403/404 without a rate-limit message)."""
    for attempt in range(retries + 1):
        E._throttle(client)
        try:
            r = client.session.get(url, timeout=60)
        except OSError:
            if attempt == retries:
                raise
            time.sleep(2.0 * (attempt + 1))
            continue
        if r.status_code == 200:
            return r.content.decode("latin-1")
        limited = r.status_code == 429 or b"Request Rate Threshold" in r.content[:4000]
        if r.status_code in (403, 404) and not limited:
            return None
        if attempt == retries:
            r.raise_for_status()
        time.sleep(10.0 if limited else 2.0 * (attempt + 1))
    return None


def load_quarter(year: int, q: int, client: edgar.EdgarClient | None = None, cache_dir: Path = CACHE,
                 log: Log = print) -> pd.DataFrame:
    """UPLOAD/CORRESP rows disseminated in one calendar quarter (every weekday's daily index), cached."""
    first = pd.Period(year=year, quarter=q, freq="Q").start_time
    _check(first)
    pkl = cache_dir / "daily" / f"{year}q{q}.pkl"
    if pkl.exists():
        return pd.read_pickle(pkl)
    c = client or E.events_client()
    days = pd.bdate_range(first, min(pd.Period(year=year, quarter=q, freq="Q").end_time.normalize(), DEV_END))
    frames, missing = [], 0
    for d in days:
        text = _fetch_text(c, daily_url(d))
        if text is None:
            missing += 1
            continue
        frames.append(parse_daily_index(text, d))
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=ROW_COLUMNS)
    pkl.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(pkl)
    log(f"[cl] {year}Q{q}: {len(days) - missing} daily indexes ({missing} closed days), {len(df)} UPLOAD/CORRESP")
    return df


def load_rows(start: pd.Timestamp = DEV_START, end: pd.Timestamp = DEV_END, client: edgar.EdgarClient | None = None,
              cik_filter: Iterable[int] | None = None, log: Log = print) -> pd.DataFrame:
    _check(end)
    qs = pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="Q")
    df = pd.concat([load_quarter(p.year, p.quarter, client, log=log) for p in qs], ignore_index=True)
    df = df[(df["public_date"] >= pd.Timestamp(start)) & (df["public_date"] <= pd.Timestamp(end))]
    if cik_filter is not None:
        df = df[df["cik"].isin(set(int(k) for k in cik_filter))]
    return df.drop_duplicates("accession").reset_index(drop=True)


def conversations(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per (cik, public_date) bundle with ≥ 1 UPLOAD: accession lists by form and counts."""
    cols = ["cik", "public_date", "uploads", "corresps", "n_upload", "n_corresp", "first_letter", "last_letter"]
    if rows.empty:
        return pd.DataFrame(columns=cols)
    out = []
    for (k, d), g in rows.groupby(["cik", "public_date"], sort=True):
        up = sorted(g.loc[g["form"] == "UPLOAD", "accession"])
        co = sorted(g.loc[g["form"] == "CORRESP", "accession"])
        if not up:
            continue
        out.append({"cik": int(k), "public_date": pd.Timestamp(d), "uploads": up, "corresps": co,
                    "n_upload": len(up), "n_corresp": len(co), "first_letter": g["letter_date"].min(),
                    "last_letter": g["letter_date"].max()})
    return pd.DataFrame(out, columns=cols)


def parse_upload_header(text: str) -> dict:
    """SGML header of an UPLOAD: the reviewed filing's accession and the dissemination date stamp."""
    m = _REF.search(text)
    s = _SECDOC.search(text)
    return {"reference": m.group(1) if m else None,
            "sec_document_date": pd.Timestamp(s.group(1)) if s else None,
            "private_to_public": "<PRIVATE-TO-PUBLIC>" in text[:5000]}


def upload_header(client: edgar.EdgarClient, cik: int, accession: str, cache_dir: Path = CACHE) -> dict:
    url = f"{E.ARCHIVE_URL}edgar/data/{int(cik)}/{accession}.txt"
    raw = E.fetch_head(client, url, cache_dir / "hdr" / f"{accession}.gz", max_bytes=8_000)
    return parse_upload_header(raw.decode("latin-1", errors="replace"))


def is_revrec(text: str) -> bool:
    return bool(REVREC.search(text or ""))


def corresp_text(client: edgar.EdgarClient, cik: int, accession: str, primary_doc: str | None,
                 cache_dir: Path = CACHE) -> str:
    """Plain text of a CORRESP (its primary document, else the whole submission), first 600 kB."""
    if primary_doc:
        url = E.primary_doc_url(cik, accession, primary_doc)
    else:
        url = f"{E.ARCHIVE_URL}edgar/data/{int(cik)}/{accession}.txt"
    raw = E.fetch_head(client, url, cache_dir / "corresp" / f"{accession}.gz", max_bytes=600_000)
    return E.html_to_text(raw.decode("latin-1", errors="replace"))


def classify(conv: pd.DataFrame, subs_by_cik: dict[int, pd.DataFrame], client: edgar.EdgarClient | None = None,
             fetch_revrec: bool = True, log: Log = print) -> pd.DataFrame:
    """Add ``ref_forms`` (forms of the filings the UPLOADs review), ``periodic`` and ``revrec`` to conversations."""
    c = client or E.events_client()
    ref_forms, periodic, revrec, hdr_date = [], [], [], []
    for n, r in enumerate(conv.itertuples(index=False)):
        subs = subs_by_cik.get(int(r.cik))
        form_of = dict(zip(subs["accession"], subs["form"], strict=True)) if subs is not None and len(subs) else {}
        forms, dates = [], []
        for a in r.uploads:
            h = upload_header(c, r.cik, a)
            dates.append(h["sec_document_date"])
            if h["reference"]:
                forms.append(form_of.get(h["reference"], "?"))
        ref_forms.append(forms)
        is_per = any(f in PERIODIC_FORMS for f in forms)
        periodic.append(is_per)
        hdr_date.append(max((d for d in dates if d is not None), default=None))
        rr = False
        if fetch_revrec and is_per:
            prim = dict(zip(subs["accession"], subs["primary_doc"], strict=True)) if form_of else {}
            for a in r.corresps:
                if is_revrec(corresp_text(c, r.cik, a, prim.get(a))):
                    rr = True
                    break
        revrec.append(rr)
        if n % 250 == 0:
            log(f"[cl] classified {n}/{len(conv)}")
    out = conv.copy()
    out["ref_forms"], out["periodic"], out["revrec"], out["hdr_date"] = ref_forms, periodic, revrec, hdr_date
    return out
