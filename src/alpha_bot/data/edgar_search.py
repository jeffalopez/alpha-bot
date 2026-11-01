"""EDGAR quarterly form index, full-text search (FTS) and filing-document text, for event studies.

Free SEC endpoints, same fair-access rules as `data/edgar.py` (declared User-Agent, ≤ 5 req/s,
throttled by `EdgarClient`). Downloads are cached under `~/alpha-bot/data/cache/edgar/explore/`.

* :func:`form_index`: one quarter of ``full-index/{yyyy}/QTR{q}/master.idx`` → DataFrame
  (cik, name, form, filed, path). Cached as a pickle filtered to the forms asked for.
* :func:`fts_search`: ``efts.sec.gov/LATEST/search-index`` (phrase search over filings from
  2001 on). Each hit is one *document* (main form or exhibit) with its filing's ``adsh``,
  ``ciks`` (all filer/subject CIKs), ``file_date``, ``form``, ``file_type`` and, for 8-Ks, ``items``.
* :func:`document_text`: one filing document (HTML or text) as plain text (tags stripped,
  entities unescaped, whitespace collapsed), cached gzipped.

Point-in-time: every record carries its SEC filing date; downstream code must use a filing
from the session after that date (filings land after the close too).
"""
from __future__ import annotations

import gzip
import html
import io
import json
import os
import re
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from alpha_bot.data.edgar import EdgarClient

CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar/explore"))
INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{q}/master.idx"
FTS_URL = "https://efts.sec.gov/LATEST/search-index"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{adsh_nodash}/{filename}"
FTS_PAGE = 100

_client: EdgarClient | None = None


def client() -> EdgarClient:
    global _client
    if _client is None:
        _client = EdgarClient(cache_dir=CACHE_DIR, max_rps=5.0)
    return _client


# ------------------------------------------------------------------ quarterly index
def parse_master_idx(raw: bytes | str) -> pd.DataFrame:
    """``CIK|Company Name|Form Type|Date Filed|Filename`` lines after the dashed header."""
    text = raw.decode("latin-1") if isinstance(raw, bytes) else raw
    lines = text.splitlines()
    start = next((i + 1 for i, ln in enumerate(lines) if ln.startswith("-----")), 0)
    rows = [ln.split("|") for ln in lines[start:] if ln.count("|") == 4]
    df = pd.DataFrame(rows, columns=["cik", "name", "form", "filed", "path"])
    df["cik"] = pd.to_numeric(df["cik"], errors="coerce").astype("Int64")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce")
    return df.dropna(subset=["cik", "filed"]).reset_index(drop=True)


def form_index(year: int, q: int, forms: Iterable[str], c: EdgarClient | None = None) -> pd.DataFrame:
    forms = sorted(set(forms))
    tag = re.sub(r"[^A-Za-z0-9]+", "_", "-".join(forms))[:80]
    path = CACHE_DIR / "index" / f"{year}q{q}_{tag}.pkl"
    if path.exists():
        return pd.read_pickle(path)
    c = c or client()
    raw = c.get(INDEX_URL.format(year=year, q=q))
    df = parse_master_idx(raw)
    df = df[df["form"].isin(forms)].reset_index(drop=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(path)
    return df


def form_index_range(start_year: int, end_year: int, forms: Iterable[str], last: str = "2022q4") -> pd.DataFrame:
    ly, lq = int(last[:4]), int(last[-1])
    parts = [form_index(y, q, forms) for y in range(start_year, end_year + 1) for q in (1, 2, 3, 4)
             if (y, q) <= (ly, lq)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# ------------------------------------------------------------------ full-text search
def parse_fts(payload: dict) -> tuple[pd.DataFrame, int]:
    hits = payload.get("hits", {})
    total = int(hits.get("total", {}).get("value", 0))
    rows = []
    for h in hits.get("hits", []):
        s = h.get("_source", {})
        adsh, _, filename = h.get("_id", "").partition(":")
        rows.append({"adsh": s.get("adsh") or adsh, "filename": filename, "form": s.get("form"),
                     "root_form": (s.get("root_forms") or [None])[0], "file_type": s.get("file_type"),
                     "file_date": pd.Timestamp(s.get("file_date")) if s.get("file_date") else pd.NaT,
                     "ciks": [int(x) for x in s.get("ciks") or []],
                     "names": list(s.get("display_names") or []), "items": list(s.get("items") or [])})
    return pd.DataFrame(rows), total


def fts_search(query: str, forms: str, start: str, end: str, c: EdgarClient | None = None) -> pd.DataFrame:
    """All hits for one phrase query and date window (paged, cached as JSON per page)."""
    c = c or client()
    key = re.sub(r"[^A-Za-z0-9]+", "_", f"{query}_{forms}")[:120]
    frames, offset = [], 0
    while True:
        rel = f"fts/{key}/{start}_{end}_{offset}.json"
        params = {"q": query, "forms": forms, "dateRange": "custom", "startdt": start, "enddt": end}
        url = FTS_URL + "?" + "&".join(f"{k}={requests_quote(v)}" for k, v in params.items()) + (
            f"&from={offset}" if offset else "")
        path = c.cached(url, rel)
        df, total = parse_fts(json.loads(path.read_text()))
        frames.append(df)
        offset += FTS_PAGE
        if df.empty or offset >= min(total, 10_000):
            break
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return out.drop_duplicates(subset=["adsh", "filename"]).reset_index(drop=True) if len(out) else out


def requests_quote(v: str) -> str:
    from urllib.parse import quote

    return quote(str(v), safe="")


def monthly_windows(start: str, end: str) -> list[tuple[str, str]]:
    months = pd.period_range(start, end, freq="M")
    return [(str(m.start_time.date()), str(min(m.end_time.normalize(), pd.Timestamp(end)).date())) for m in months]


# ------------------------------------------------------------------ documents
_TAG = re.compile(r"<[^>]+>")
_STYLE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_WS = re.compile(r"\s+")


def html_to_text(raw: bytes | str) -> str:
    s = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    s = _STYLE.sub(" ", s)
    s = _TAG.sub(" ", s)
    s = html.unescape(s).replace("\xa0", " ").replace("​", "")
    s = s.replace("“", '"').replace("”", '"').replace("’", "'")
    return _WS.sub(" ", s).strip()


def document_text(cik: int, adsh: str, filename: str, c: EdgarClient | None = None) -> str:
    rel = Path("docs") / f"{adsh}_{re.sub(r'[^A-Za-z0-9._-]+', '_', filename)}.txt.gz"
    path = CACHE_DIR / rel
    if path.exists():
        return gzip.decompress(path.read_bytes()).decode("utf-8")
    c = c or client()
    raw = c.get(ARCHIVE_URL.format(cik=int(cik), adsh_nodash=adsh.replace("-", ""), filename=filename))
    text = html_to_text(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(text.encode("utf-8"))
    tmp = path.with_suffix(".part")
    tmp.write_bytes(buf.getvalue())
    tmp.replace(path)
    return text
