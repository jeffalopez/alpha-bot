"""Live Form 4 insider trades: the days after SEC's latest quarterly bulk data set.

:mod:`alpha_bot.data.edgar` reads SEC's quarterly *Insider Transactions Data Sets*, which
are published after quarter end, so the current quarter is missing. This module fills the
gap from the raw filings:

1. **Discover** Form 4 / 4-A filings from EDGAR's daily ``master.YYYYMMDD.idx`` files
   (``/Archives/edgar/daily-index/YYYY/QTRn/``). The index for day D is posted around
   10 pm ET on D. Its "Date Filed" is the same ``FILING_DATE`` the bulk set uses.
2. **Fetch** each filing's full submission text (``edgar/data/<cik>/<accession>.txt``,
   one request per filing) and pull out the ``<ownershipDocument>`` XML.
3. **Convert** the XML into rows of the four bulk tables edgar.py reads (SUBMISSION,
   REPORTINGOWNER, NONDERIV_TRANS, FOOTNOTES), using SEC's bulk conventions (dates like
   ``31-JAN-2024``, relationships like ``Director,Officer``, footnote ids like ``F1, F2``),
   pack them into an in-memory zip, and run the **unchanged** :func:`edgar.parse_form345`
   on it. Roles, CEO/CFO detection, footnote-linked 10b5-1 flags, primary-owner choice and
   dtypes are therefore identical to the bulk path by construction.

Caching, per index day under ``<cache>/insider_live/days/``: ``YYYYMMDD.json`` (the day's
index and the accessions already fetched) and ``YYYYMMDD.xml.zip`` (their raw XML, parsed
at load time so parser fixes apply without refetching). Re-runs
only fetch accessions not yet done (resumable mid-day; idempotent), so the daily job
fetches one new index file (< 1 s) plus that day's ~300-700 filings (1-2 min at 5 req/s;
up to ~5 min on spike days). ``issuer_ciks=`` limits fetching to a universe's issuers.

Known difference from the bulk set: on joint filings by several equally ranked owners,
SEC's bulk row order (and so edgar.py's "primary owner") is arbitrary; here it is the
first owner in the XML. Trades, roles of the chosen owner, and 10b5-1 flags are unaffected.

Entry points:

* :func:`load_recent_insider_trades`: filings dated after the last bulk quarter (P/S rows,
  ``edgar.INSIDER_COLUMNS``, amendment-de-duplicated like edgar.py).
* :func:`load_insider_trades_live`: bulk + daily feed, same schema as
  :func:`edgar.load_insider_trades` (incl. ``routine``), so ``insider_purchases(...,
  trades=...)`` and ``insider_buy_signal`` work unchanged.
"""
from __future__ import annotations

import io
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterable, Sequence
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.data import edgar
from alpha_bot.data.edgar import INSIDER_COLUMNS, DateLike, EdgarClient

log = logging.getLogger(__name__)
GONE_STATUS = (404, 410)     # a filing the index lists but the archive no longer serves: skipped for good

ARCHIVES = "https://www.sec.gov/Archives/"
DAILY_INDEX_URL = ARCHIVES + "edgar/daily-index/{year}/QTR{qtr}/"
FORM4_TYPES = ("4", "4/A")
CACHE_SUBDIR = "insider_live"
TEXT_MAX = 4000  # bulk FOOTNOTE_TXT / REMARKS are VARCHAR(4000)
PARSER_VERSION = 1  # bump when XML -> table conversion changes (invalidates per-day memos)

# Bulk-table columns we emit (a superset of what edgar.parse_form345 reads).
SUBMISSION_COLS = ["ACCESSION_NUMBER", "FILING_DATE", "PERIOD_OF_REPORT", "DOCUMENT_TYPE", "ISSUERCIK",
                   "ISSUERNAME", "ISSUERTRADINGSYMBOL", "REMARKS", "AFF10B5ONE"]
OWNER_COLS = ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNERNAME", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE",
              "RPTOWNER_TXT"]
TRANS_COLS = ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK", "SECURITY_TITLE", "SECURITY_TITLE_FN", "TRANS_DATE",
              "TRANS_DATE_FN", "DEEMED_EXECUTION_DATE", "DEEMED_EXECUTION_DATE_FN", "TRANS_FORM_TYPE", "TRANS_CODE",
              "EQUITY_SWAP_INVOLVED", "EQUITY_SWAP_TRANS_CD_FN", "TRANS_TIMELINESS", "TRANS_TIMELINESS_FN",
              "TRANS_SHARES", "TRANS_SHARES_FN", "TRANS_PRICEPERSHARE", "TRANS_PRICEPERSHARE_FN",
              "TRANS_ACQUIRED_DISP_CD", "TRANS_ACQUIRED_DISP_CD_FN", "SHRS_OWND_FOLWNG_TRANS",
              "SHRS_OWND_FOLWNG_TRANS_FN", "DIRECT_INDIRECT_OWNERSHIP", "DIRECT_INDIRECT_OWNERSHIP_FN"]
FOOTNOTE_COLS = ["ACCESSION_NUMBER", "FOOTNOTE_ID", "FOOTNOTE_TXT"]
TABLES = {"SUBMISSION": SUBMISSION_COLS, "REPORTINGOWNER": OWNER_COLS, "NONDERIV_TRANS": TRANS_COLS,
          "FOOTNOTES": FOOTNOTE_COLS}
# Amendment de-duplication key, as in edgar.load_insider_trades.
DEDUPE_KEY = ["issuer_cik", "owner_cik", "trans_date", "code", "shares", "price"]

_ACCN_RE = re.compile(r"(\d{10}-\d{2}-\d{6})")
_XML_RE = re.compile(rb"<XML>\s*(.*?)\s*</XML>", re.DOTALL | re.IGNORECASE)
_MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


# --------------------------------------------------------------------------------------
# Form 4 XML -> bulk-table rows
# --------------------------------------------------------------------------------------


_CTRL_WS = re.compile(r"[\t\r\n]+")


def _clean(s: str | None) -> str:
    """Tabs/newlines -> one space, ends stripped (the bulk TSVs can't hold them; inner
    double spaces are kept, as in the bulk set)."""
    return _CTRL_WS.sub(" ", s).strip() if s else ""


def _strip_ns(root: ET.Element) -> ET.Element:
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def _text(el: ET.Element | None, path: str) -> str:
    """Text at ``path`` under ``el``; for value-wrapped fields pass e.g. 'securityTitle/value'."""
    if el is None:
        return ""
    node = el.find(path)
    return _clean("".join(node.itertext())) if node is not None else ""


def _fn_ids(el: ET.Element | None, path: str, direct_only: bool = False) -> str:
    """Footnote ids cited on the element at ``path``, joined like the bulk set ('F1, F2')."""
    if el is None:
        return ""
    node = el.find(path)
    if node is None:
        return ""
    found = node.findall("footnoteId") if direct_only else node.iter("footnoteId")
    ids = [f.get("id", "").strip() for f in found]
    return ", ".join(i for i in ids if i)


def _bulk_date(s: str) -> str:
    """'2026-10-30' (optionally with a tz suffix) -> '30-OCT-2026'; '' if unparsable."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return ""
    y, mo, d = (int(x) for x in m.groups())
    return f"{d:02d}-{_MONTHS[mo - 1]}-{y:04d}" if 1 <= mo <= 12 else ""


def _num2(s: str) -> str:
    """Round a numeric string to 2 decimals (half-up), as the bulk data set stores numbers.

    Needed so amendment de-duplication (keyed on shares/price) works across the two sources.
    """
    if not s:
        return ""
    try:
        return str(Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return s


def _flag(s: str) -> bool:
    return s.strip().lower() in {"1", "true"}


def extract_ownership_xml(raw: bytes) -> bytes | None:
    """The ``<ownershipDocument>`` XML from a full submission .txt (or a bare XML file)."""
    if raw.lstrip()[:5] == b"<?xml" or raw.lstrip().startswith(b"<ownershipDocument"):
        return raw
    for m in _XML_RE.finditer(raw):
        if b"ownershipDocument" in m.group(1)[:2000]:
            return m.group(1)
    return None


def parse_form4_xml(xml: bytes, accession: str, filing_date: DateLike, form: str = "") -> dict[str, list[dict]]:
    """Convert one ownershipDocument into bulk-table rows ``{table: [row, ...]}``.

    Field mapping follows SEC's Form 3/4/5 data-set readme: the relationship is the
    comma-joined set of Director/Officer/TenPercentOwner/Other flags, the title is
    ``officerTitle``, the ``*_FN`` columns hold the footnote ids cited on that field
    (``transactionCoding`` footnotes go to EQUITY_SWAP_TRANS_CD_FN, as in the bulk set).
    """
    root = _strip_ns(ET.fromstring(xml))
    if root.tag != "ownershipDocument":
        raise ValueError(f"{accession}: not an ownershipDocument ({root.tag})")
    fd = pd.Timestamp(filing_date)
    filing = f"{fd.day:02d}-{_MONTHS[fd.month - 1]}-{fd.year:04d}"
    issuer = root.find("issuer")
    sub = {
        "ACCESSION_NUMBER": accession,
        "FILING_DATE": filing,
        "PERIOD_OF_REPORT": _bulk_date(_text(root, "periodOfReport")),
        "DOCUMENT_TYPE": _text(root, "documentType") or form,
        "ISSUERCIK": _text(issuer, "issuerCik"),
        "ISSUERNAME": _text(issuer, "issuerName"),
        "ISSUERTRADINGSYMBOL": _text(issuer, "issuerTradingSymbol"),
        "REMARKS": _text(root, "remarks")[:TEXT_MAX],
        "AFF10B5ONE": _text(root, "aff10b5One"),
    }
    owners = []
    for ro in root.findall("reportingOwner"):
        rel = ro.find("reportingOwnerRelationship")
        roles = [name for tag, name in (("isDirector", "Director"), ("isOfficer", "Officer"),
                                        ("isTenPercentOwner", "TenPercentOwner"), ("isOther", "Other"))
                 if _flag(_text(rel, tag))]
        owners.append({
            "ACCESSION_NUMBER": accession,
            "RPTOWNERCIK": _text(ro, "reportingOwnerId/rptOwnerCik"),
            "RPTOWNERNAME": _text(ro, "reportingOwnerId/rptOwnerName"),
            "RPTOWNER_RELATIONSHIP": ",".join(roles),
            "RPTOWNER_TITLE": _text(rel, "officerTitle"),
            "RPTOWNER_TXT": _text(rel, "otherText"),
        })
    trans = []
    for i, t in enumerate(root.findall("nonDerivativeTable/nonDerivativeTransaction"), 1):
        trans.append({
            "ACCESSION_NUMBER": accession,
            "NONDERIV_TRANS_SK": str(i),
            "SECURITY_TITLE": _text(t, "securityTitle/value"),
            "SECURITY_TITLE_FN": _fn_ids(t, "securityTitle"),
            "TRANS_DATE": _bulk_date(_text(t, "transactionDate/value")),
            "TRANS_DATE_FN": _fn_ids(t, "transactionDate"),
            "DEEMED_EXECUTION_DATE": _bulk_date(_text(t, "deemedExecutionDate/value")),
            "DEEMED_EXECUTION_DATE_FN": _fn_ids(t, "deemedExecutionDate"),
            "TRANS_FORM_TYPE": _text(t, "transactionCoding/transactionFormType"),
            "TRANS_CODE": _text(t, "transactionCoding/transactionCode"),
            "EQUITY_SWAP_INVOLVED": _text(t, "transactionCoding/equitySwapInvolved"),
            "EQUITY_SWAP_TRANS_CD_FN": _fn_ids(t, "transactionCoding", direct_only=True),
            "TRANS_TIMELINESS": _text(t, "transactionTimeliness/value"),
            "TRANS_TIMELINESS_FN": _fn_ids(t, "transactionTimeliness"),
            "TRANS_SHARES": _num2(_text(t, "transactionAmounts/transactionShares/value")),
            "TRANS_SHARES_FN": _fn_ids(t, "transactionAmounts/transactionShares"),
            "TRANS_PRICEPERSHARE": _num2(_text(t, "transactionAmounts/transactionPricePerShare/value")),
            "TRANS_PRICEPERSHARE_FN": _fn_ids(t, "transactionAmounts/transactionPricePerShare"),
            "TRANS_ACQUIRED_DISP_CD": _text(t, "transactionAmounts/transactionAcquiredDisposedCode/value"),
            "TRANS_ACQUIRED_DISP_CD_FN": _fn_ids(t, "transactionAmounts/transactionAcquiredDisposedCode"),
            "SHRS_OWND_FOLWNG_TRANS": _num2(_text(t, "postTransactionAmounts/sharesOwnedFollowingTransaction/value")),
            "SHRS_OWND_FOLWNG_TRANS_FN": _fn_ids(t, "postTransactionAmounts/sharesOwnedFollowingTransaction"),
            "DIRECT_INDIRECT_OWNERSHIP": _text(t, "ownershipNature/directOrIndirectOwnership/value"),
            "DIRECT_INDIRECT_OWNERSHIP_FN": _fn_ids(t, "ownershipNature/directOrIndirectOwnership"),
        })
    notes = [{"ACCESSION_NUMBER": accession, "FOOTNOTE_ID": (f.get("id") or "").strip(),
              "FOOTNOTE_TXT": _clean("".join(f.itertext()))[:TEXT_MAX]}
             for f in root.findall("footnotes/footnote")]
    return {"SUBMISSION": [sub], "REPORTINGOWNER": owners, "NONDERIV_TRANS": trans, "FOOTNOTES": notes}


def tables_to_zip(tables: dict[str, list[dict]]) -> bytes:
    """Pack bulk-table rows into an in-memory zip shaped like SEC's quarterly data set."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, cols in TABLES.items():
            lines = ["\t".join(cols)]
            for row in tables.get(name, []):
                lines.append("\t".join(_clean(str(row.get(c) or "")) for c in cols))
            zf.writestr(f"{name}.tsv", "\n".join(lines) + "\n")
    return buf.getvalue()


def tables_to_trades(tables: dict[str, list[dict]], codes: Sequence[str] = ("P", "S")) -> pd.DataFrame:
    """Bulk-table rows -> trades, via the unchanged :func:`edgar.parse_form345`."""
    return edgar.parse_form345(tables_to_zip(tables), codes=codes)


def merge_tables(parts: Iterable[dict[str, list[dict]]]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {k: [] for k in TABLES}
    for p in parts:
        for k in TABLES:
            out[k].extend(p.get(k, []))
    return out


# --------------------------------------------------------------------------------------
# Daily index discovery
# --------------------------------------------------------------------------------------


def _day(d: DateLike) -> date:
    return pd.Timestamp(d).date()


def quarter_of(d: date) -> tuple[int, int]:
    return d.year, (d.month - 1) // 3 + 1


def quarter_end(q: str) -> date:
    """'2026q3' -> 2026-09-30."""
    y, n = int(q[:4]), int(q[-1])
    return (pd.Timestamp(year=y, month=3 * n, day=1) + pd.offsets.MonthEnd(0)).date()


def _quarter_start(year: int, qtr: int) -> date:
    return date(year, 3 * qtr - 2, 1)


def bulk_end_date(client: EdgarClient | None = None) -> date:
    """Last filing date covered by SEC's bulk insider data sets (end of the latest quarter)."""
    return quarter_end(max(edgar.insider_quarters(edgar._client(client))))


def _cache_root(client) -> Path:
    return Path(client.cache_dir) / CACHE_SUBDIR


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def index_days(year: int, qtr: int, client, *, today: date | None = None) -> list[date]:
    """Days with a published ``master.YYYYMMDD.idx`` in one quarter (from the dir's index.json).

    Listings of quarters that ended more than a week ago are cached for good; the current
    quarter's listing is re-read when older than 30 minutes.
    """
    today = today or date.today()
    path = _cache_root(client) / "listings" / f"{year}QTR{qtr}.json"
    end = quarter_end(f"{year}q{qtr}")
    stale_after = None if end < today - timedelta(days=7) else 1800
    if not (path.exists() and (stale_after is None or time.time() - path.stat().st_mtime < stale_after)):
        try:
            raw = client.get(DAILY_INDEX_URL.format(year=year, qtr=qtr) + "index.json")
        except requests.HTTPError as e:
            # only a quarter that has just begun has no listing; later a 403 is SEC refusing us, not "no filings"
            if e.response is not None and e.response.status_code in (403, 404) and \
                    today <= _quarter_start(year, qtr) + timedelta(days=7):
                return []  # quarter not started yet
            raise
        _write_atomic(path, raw)
    items = json.loads(path.read_text())["directory"]["item"]
    days = []
    for it in items:
        m = re.fullmatch(r"master\.(\d{8})\.idx", it.get("name", ""))
        if m:
            days.append(datetime.strptime(m.group(1), "%Y%m%d").date())
    return sorted(days)


def available_days(start: DateLike, end: DateLike, client, *, today: date | None = None) -> list[date]:
    s, e = _day(start), _day(end)
    out: list[date] = []
    y, q = quarter_of(s)
    while (y, q) <= quarter_of(e):
        out.extend(d for d in index_days(y, q, client, today=today) if s <= d <= e)
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def parse_master_index(text: str, forms: Sequence[str] = FORM4_TYPES) -> list[dict]:
    """Form 4 filings in a daily master index, one per accession, with every filer CIK.

    Each filing is listed once per filer (issuer and each reporting owner); we keep one
    entry per accession and collect the CIKs so callers can filter by issuer.
    """
    by_acc: dict[str, dict] = {}
    for line in text.splitlines():
        parts = line.split("|")
        if len(parts) != 5 or parts[2] not in forms:
            continue
        cik, _name, form, filed, path = parts
        m = _ACCN_RE.search(path)
        if not m or not cik.isdigit():
            continue
        acc = m.group(1)
        e = by_acc.setdefault(acc, {"accession": acc, "form": form, "date_filed": filed, "path": path, "ciks": []})
        if int(cik) not in e["ciks"]:
            e["ciks"].append(int(cik))
    return list(by_acc.values())


# --------------------------------------------------------------------------------------
# Per-day sync (incremental, resumable, idempotent)
# --------------------------------------------------------------------------------------


def _day_path(client, d: date, suffix: str = ".json") -> Path:
    return _cache_root(client) / "days" / f"{d:%Y%m%d}{suffix}"


def _load_day(client, d: date) -> dict | None:
    p = _day_path(client, d)
    return json.loads(p.read_text()) if p.exists() else None


def _save_day(client, rec: dict) -> None:
    _write_atomic(_day_path(client, _day(rec["date"])), json.dumps(rec, separators=(",", ":")).encode())


def _append_xml(client, d: date, docs: dict[str, bytes]) -> None:
    """Append raw ownership XMLs to the day's zip (``<accession>.xml``); skips names present."""
    if not docs:
        return
    p = _day_path(client, d, ".xml.zip")
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "a", zipfile.ZIP_DEFLATED) as zf:
        have = set(zf.namelist())
        for acc, xml in docs.items():
            if f"{acc}.xml" not in have:
                zf.writestr(f"{acc}.xml", xml)
    docs.clear()


def sync_day(
    d: DateLike,
    client: EdgarClient | None = None,
    *,
    issuer_ciks: set[int] | None = None,
    checkpoint_every: int = 50,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """Fetch every Form 4/4-A filed on ``d`` that isn't cached yet.

    Cache: ``days/YYYYMMDD.json`` (the day's index, ``done`` accessions, ``failed`` fetches,
    ``no_xml`` filings) and ``days/YYYYMMDD.xml.zip`` (raw ownership XML per accession, so a
    parser fix re-applies without refetching). Fetch failures are retried on the next run.
    ``issuer_ciks`` restricts fetching to filings listing one of those CIKs (a later
    unrestricted run fetches the rest). Safe to interrupt: progress is checkpointed.
    """
    c = edgar._client(client)
    d = _day(d)
    rec = _load_day(c, d)
    if rec is None:
        y, q = quarter_of(d)
        raw = c.get(DAILY_INDEX_URL.format(year=y, qtr=q) + f"master.{d:%Y%m%d}.idx")
        rec = {"date": d.isoformat(), "index": parse_master_index(raw.decode("latin-1")), "done": [],
               "failed": {}, "no_xml": []}
        _save_day(c, rec)
    done = set(rec["done"])
    todo = [e for e in rec["index"] if e["accession"] not in done
            and (issuer_ciks is None or any(k in issuer_ciks for k in e["ciks"]))]
    pending: dict[str, bytes] = {}
    for n, e in enumerate(todo, 1):
        acc = e["accession"]
        try:
            raw = c.get(ARCHIVES + e["path"])
        except requests.RequestException as ex:
            if getattr(getattr(ex, "response", None), "status_code", None) in GONE_STATUS:
                # listed in the day's index but removed from the archive (2026-12-01: 0001999371-26-023092): permanent,
                # so it is recorded as gone and never refetched or warned about again; it holds no trade to read
                rec.setdefault("gone", []).append(acc)
                rec["failed"].pop(acc, None)
                rec["done"].append(acc)
                log.info("form4_live: %s is gone from EDGAR (HTTP 404): skipped", acc)
                continue
            rec["failed"][acc] = str(ex)[:200]
            log.warning("form4_live: fetch failed %s: %s", acc, ex)
            continue
        rec["failed"].pop(acc, None)
        xml = extract_ownership_xml(raw)
        if xml is None:
            rec["no_xml"].append(acc)
        else:
            pending[acc] = xml
        rec["done"].append(acc)
        if n % checkpoint_every == 0:
            _append_xml(c, d, pending)
            _save_day(c, rec)
            if progress:
                progress(f"{d}: {n}/{len(todo)}")
    if todo:
        _append_xml(c, d, pending)
        _save_day(c, rec)
    return rec


def sync(
    start: DateLike,
    end: DateLike | None = None,
    client: EdgarClient | None = None,
    *,
    issuer_ciks: set[int] | None = None,
    today: date | None = None,
    progress: Callable[[str], None] | None = None,
) -> list[date]:
    """Sync every published index day in [start, end] (default end: today). Returns the days."""
    c = edgar._client(client)
    days = available_days(start, end or (today or date.today()), c, today=today)
    for d in days:
        t0 = time.monotonic()
        rec = sync_day(d, c, issuer_ciks=issuer_ciks, progress=progress)
        if progress:
            progress(f"{d}: {len(rec['index'])} filings, {len(rec['failed'])} failed, "
                     f"{time.monotonic() - t0:.1f}s")
    return days


def cached_days(client, start: DateLike, end: DateLike) -> list[date]:
    s, e = _day(start), _day(end)
    root = _cache_root(client) / "days"
    out = []
    for p in root.glob("*.json") if root.exists() else []:
        d = datetime.strptime(p.stem, "%Y%m%d").date()
        if s <= d <= e:
            out.append(d)
    return sorted(out)


def feed_status(client: EdgarClient | None = None) -> dict:
    """Health of the local feed for data-integrity checks: the latest cached index day, and
    days with fetches still pending (failed, or skipped by an ``issuer_ciks`` filter)."""
    c = edgar._client(client)
    days = cached_days(c, date.min, date.max)
    incomplete = []
    for d in days:
        rec = _load_day(c, d)
        if rec["failed"] or len(rec["done"]) < len(rec["index"]):
            incomplete.append(d)
    return {"latest_day": days[-1] if days else None, "n_days": len(days), "incomplete_days": incomplete}


def failed_filings(client, start: DateLike, end: DateLike) -> int:
    """Filings of the cached days in [start, end] whose fetch failed and is still pending (a later sync retries)."""
    return sum(len((_load_day(client, d) or {}).get("failed") or {}) for d in cached_days(client, start, end))


def day_tables(client, days: Iterable[date]) -> dict[str, list[dict]]:
    """Bulk-table rows parsed from the cached XML of ``days`` (an accession seen on two days
    keeps the first). Unparsable XML is logged and skipped."""
    seen: set[str] = set()
    parts = []
    for d in sorted(days):
        rec = _load_day(client, d)
        p = _day_path(client, d, ".xml.zip")
        if rec is None or not p.exists():
            continue
        forms = {e["accession"]: e["form"] for e in rec["index"]}
        done = set(rec["done"])
        with zipfile.ZipFile(p) as zf:
            for name in zf.namelist():
                acc = name.removesuffix(".xml")
                if acc in seen or acc not in done:
                    continue
                try:
                    parts.append(parse_form4_xml(zf.read(name), acc, d, forms.get(acc, "")))
                except (ET.ParseError, ValueError) as ex:
                    log.warning("form4_live: unparsable XML %s: %s", acc, ex)
                seen.add(acc)
    return merge_tables(parts)


def day_trades(client, d: date, codes: Sequence[str] = ("P", "S")) -> pd.DataFrame:
    """Parsed trades for one cached day, memoized in ``days/YYYYMMDD.trades.pkl``.

    The memo is keyed on the parser version, codes, and the day's fetched-accession count
    and XML-zip size, so new fetches or a parser change rebuild it. ``parse_form345``
    works per accession, so per-day parsing equals parsing the days together.
    """
    rec = _load_day(client, d)
    z = _day_path(client, d, ".xml.zip")
    if rec is None or not z.exists():
        return pd.DataFrame(columns=INSIDER_COLUMNS)
    key = {"v": PARSER_VERSION, "codes": sorted(codes), "n_done": len(rec["done"]), "zip": z.stat().st_size}
    memo = _day_path(client, d, ".trades.pkl")
    if memo.exists():
        obj = pd.read_pickle(memo)
        if obj.get("key") == key:
            return obj["df"]
    df = tables_to_trades(day_tables(client, [d]), codes=codes)
    tmp = memo.with_suffix(".part")
    pd.to_pickle({"key": key, "df": df}, tmp)
    tmp.replace(memo)
    return df


def days_trades(client, days: Iterable[date], codes: Sequence[str] = ("P", "S")) -> pd.DataFrame:
    """Trades for several cached days; an accession listed on two days keeps the first."""
    seen: set[str] = set()
    frames = []
    for d in sorted(days):
        df = day_trades(client, d, codes)
        if len(df):
            df = df[~df["accession"].isin(seen)]
            seen |= set(df["accession"])
            frames.append(df)
    if not frames:
        return pd.DataFrame(columns=INSIDER_COLUMNS)
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------------------
# Public loaders
# --------------------------------------------------------------------------------------


def _dedupe_amendments(df: pd.DataFrame) -> pd.DataFrame:
    """Same trade re-reported in a 4/A keeps its earliest filing (as edgar.load_insider_trades)."""
    return df.sort_values(["filing_date", "accession"]).drop_duplicates(DEDUPE_KEY, keep="first")


def load_recent_insider_trades(
    since: DateLike | None = None,
    until: DateLike | None = None,
    *,
    as_of: DateLike | None = None,
    codes: Sequence[str] = ("P", "S"),
    client: EdgarClient | None = None,
    refresh: bool = True,
    issuer_ciks: set[int] | None = None,
    progress: Callable[[str], None] | None = None,
) -> pd.DataFrame:
    """Form 4 open-market trades filed in [since, until] from the daily feed.

    * ``since`` defaults to the day after the last bulk quarter (:func:`bulk_end_date`).
    * ``until`` defaults to today; ``as_of`` caps it (no filing dated after ``as_of`` is
      ever returned or fetched).
    * ``refresh=False`` uses only the local cache (no network).

    Columns are exactly ``edgar.INSIDER_COLUMNS`` with the dtypes of
    :func:`edgar.load_insider_quarter`. Amendments are de-duplicated like
    :func:`edgar.load_insider_trades` (earliest filing wins). No ``routine`` column: it
    needs 3 years of history, so use :func:`load_insider_trades_live` for that.
    """
    c = edgar._client(client)
    s = _day(since) if since is not None else bulk_end_date(c) + timedelta(days=1)
    e = _day(until) if until is not None else date.today()
    if as_of is not None:
        e = min(e, _day(as_of))
    if refresh:
        days = sync(s, e, c, issuer_ciks=issuer_ciks, progress=progress)
        days = sorted(set(days) | set(cached_days(c, s, e)))
    else:
        days = cached_days(c, s, e)
    df = days_trades(c, days, codes=codes)
    if df.empty:
        return df
    df = df[df["filing_date"].between(pd.Timestamp(s), pd.Timestamp(e))]
    return _dedupe_amendments(df).reset_index(drop=True)


def combine_bulk_and_live(bulk: pd.DataFrame, live: pd.DataFrame, bulk_end: DateLike) -> pd.DataFrame:
    """Bulk trades + live trades filed after ``bulk_end``, with edgar.py's amendment de-dupe
    and ``routine`` flag recomputed over the union. Live rows whose accession is already in
    the bulk set are dropped (each filing comes from exactly one source). Output dtypes are
    cast to the bulk frame's, so the schema equals ``edgar.load_insider_trades`` exactly."""
    live = live[live["filing_date"] > pd.Timestamp(bulk_end)]
    if len(bulk) and len(live):
        # An accession has one filing date, so only recent bulk rows could collide (defensive).
        tail = bulk.loc[bulk["filing_date"] > pd.Timestamp(bulk_end) - pd.Timedelta(days=31), "accession"]
        live = live[~live["accession"].isin(set(tail))]
        live = live.astype({c: bulk[c].dtype for c in INSIDER_COLUMNS if live[c].dtype != bulk[c].dtype})
    frames = [f[INSIDER_COLUMNS] for f in (bulk, live) if len(f)]
    if not frames:
        return edgar.flag_routine(pd.DataFrame(columns=INSIDER_COLUMNS))
    # Every bulk row was filed before every live row, so a live 4/A repeating a bulk trade
    # loses to the bulk original ("earliest filing wins").
    df = _dedupe_amendments(pd.concat(frames, ignore_index=True))
    return edgar.flag_routine(df).reset_index(drop=True)


def load_insider_trades_live(
    start: int | DateLike = 2015,
    *,
    as_of: DateLike | None = None,
    client: EdgarClient | None = None,
    refresh: bool = True,
    issuer_ciks: set[int] | None = None,
    bulk: pd.DataFrame | None = None,
    bulk_end: DateLike | None = None,
    progress: Callable[[str], None] | None = None,
) -> pd.DataFrame:
    """Bulk insider trades (``edgar.load_insider_trades``) + daily feed after the last
    bulk quarter, in exactly the bulk loader's schema (``INSIDER_COLUMNS`` + ``routine``).

    ``start`` is a year (as for ``load_insider_trades``) or a date (rows filed earlier are
    dropped after ``routine`` is computed). ``as_of`` drops everything filed after it.
    ``bulk`` / ``bulk_end`` can be injected (tests, or a frame already in memory).
    """
    c = edgar._client(client)
    start_year = start if isinstance(start, int) else pd.Timestamp(start).year
    if bulk is None:
        bulk = edgar.load_insider_trades(start_year=start_year, client=c)
    end = _day(bulk_end) if bulk_end is not None else bulk_end_date(c)
    live = load_recent_insider_trades(end + timedelta(days=1), as_of=as_of, client=c, refresh=refresh,
                                      issuer_ciks=issuer_ciks, progress=progress)
    out = combine_bulk_and_live(bulk, live, end)
    if not isinstance(start, int):
        out = out[out["filing_date"] >= pd.Timestamp(start)]
    if as_of is not None:
        out = out[out["filing_date"] <= pd.Timestamp(as_of).normalize()]
    return out.reset_index(drop=True)
