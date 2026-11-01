"""Historical (incl. dead) US stock tickers from SEC EDGAR, to close the universe's survivorship gap.

The universe builder (`data/universe.py`) finds dead companies only through Alpaca's
incomplete inactive-asset list, its corporate-actions feed (from mid-2018) and a
hand-written `KNOWN_DELISTED` list. This module finds them from free SEC data instead:

1. **Ticker by date** from SEC's quarterly *Insider Transactions Data Sets*
   (`SUBMISSION.tsv`: every Form 3/4/5 with `ISSUERCIK`, `ISSUERNAME`,
   `ISSUERTRADINGSYMBOL` and `FILING_DATE`). Any company whose officers, directors or 10%
   owners file Section 16 reports, i.e. essentially every US-listed operating company
   (foreign private issuers are exempt), shows up with its ticker at the time.
   `ticker_history()` → one row per (ticker, CIK) with first and last filing date;
   `history_table()` runs it over all quarters.
2. **Is it dead?** `classify_status()` compares each (ticker, CIK) with SEC's *current*
   `company_tickers.json`: `active` (same CIK still has that ticker), `renamed` (CIK alive
   with other tickers, e.g. FB → META), `gone` (CIK no longer has any ticker).
3. **Why did it end?** `classify_end_reason()` reads the per-CIK submissions JSON
   (`data.sec.gov/submissions/CIK##########.json`) around the end date: 8-K item 1.03
   → `bankruptcy`; 8-K item 5.01 / merger proxies and tender-offer forms (DEFM14A,
   SC 14D9, SC TO-T, SC 13E3, ...) → `merger`; Form 15 / 25 alone → `deregistration`;
   otherwise `unknown` (`add_end_reasons()`).
4. `attach_bars()` checks which tickers have Alpaca SIP bars (via `BulkBars`, batched and
   rate-limited), and `universe_candidates()` turns the table into the list the universe
   builder consumes through `build_universe(extra_candidates=...)`.

`end_reason(ticker_or_instrument)` exposes the classification to the backtester (e.g. for
the bankruptcy delisting haircut). Instruments are named as in the universe
(`TICKER` or `TICKER~YYYYMMDD` for an older security that used the ticker).

Everything is cached under `~/alpha-bot/data/cache/edgar/` (gitignored): per-quarter
symbol tables in `insider_symbols/`, submissions JSON in `submissions/`, and the final
table in `delisted.pkl`. Only facts known at the time are used to build *candidates*
(the ticker on each filing date); the end classification is used only for names whose
bars have already ended, so it carries no look-ahead into the universe rule.
"""
from __future__ import annotations

import json
import os
import re
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.data.edgar import EdgarClient, insider_quarters, ticker_map

CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar"))
TABLE_FILE = "delisted.pkl"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
VALID = re.compile(r"^[A-Z]{1,6}(\.[A-Z]{1,2})?$")
_JUNK = {"NONE", "NA", "N", "NOTICKER", "NOSYMBOL", "NOTAPPLICABLE", "NOTLISTED", "NOTRADINGSYMBOL", "TBD",
         "PRIVATE", "NOT", "NO"}
TABLE_COLUMNS = ["ticker", "cik", "name", "first_seen", "last_seen", "n_filings", "status", "end_reason",
                 "end_evidence", "last_filing"]

MERGER_FORMS = {"DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "SC 14D9", "SC 14D9/A", "SC TO-T", "SC TO-T/A",
                "SC 13E3", "SC 13E3/A", "SC 14F1"}
DEREG_FORMS = {"15-12B", "15-12G", "15-15D", "15-12B/A", "15-12G/A", "15-15D/A", "25", "25-NSE", "25/A"}


# ---------------------------------------------------------------- 1. ticker by date (insider data sets)
def normalize_symbol(raw: object) -> str | None:
    """Clean a free-text ISSUERTRADINGSYMBOL into an Alpaca-style ticker, or None.

    "aapl" → AAPL, "BRK-B"/"BRK/B" → BRK.B, "NYSE: XYZ" → XYZ, "ABC, ABCW" → ABC, "N/A" → None.
    """
    if not isinstance(raw, str):
        return None
    s = raw.upper().strip()
    s = re.sub(r"^(NYSE|NASDAQ|AMEX|NYSE ?AMERICAN|NYSE ?MKT|OTC(BB|QB|QX)?)\s*[:\-]\s*", "", s)
    s = re.split(r"[,;\s()]+", s)[0] if s else s
    s = s.replace("-", ".").replace("/", ".").strip(".")
    if s.replace(".", "") in _JUNK or not VALID.match(s):
        return None
    return s


def parse_insider_symbols(source: Path | str) -> pd.DataFrame:
    """(issuer_cik, ticker, issuer_name, first, last, n) from one quarter's SUBMISSION.tsv
    (a `_form345.zip` path or a directory holding the TSV). All Form 3/4/5 and amendments."""
    kw = dict(sep="\t", dtype=str, quoting=3, keep_default_na=False, na_values=[""], encoding="utf-8",
              encoding_errors="replace", on_bad_lines="skip",
              usecols=["FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERNAME", "ISSUERTRADINGSYMBOL"])
    src = Path(source)
    if src.is_dir():
        sub = pd.read_csv(src / "SUBMISSION.tsv", **kw)
    else:
        with zipfile.ZipFile(src) as zf, zf.open("SUBMISSION.tsv") as fh:
            sub = pd.read_csv(fh, **kw)
    sub = sub[sub["DOCUMENT_TYPE"].fillna("").str.match(r"^[345](/A)?$")]
    df = pd.DataFrame({
        "issuer_cik": pd.to_numeric(sub["ISSUERCIK"], errors="coerce"),
        "ticker": sub["ISSUERTRADINGSYMBOL"].map(normalize_symbol),
        "issuer_name": sub["ISSUERNAME"].fillna("").str.strip(),
        "filing_date": pd.to_datetime(sub["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
    }).dropna(subset=["issuer_cik", "ticker", "filing_date"])
    df["issuer_cik"] = df["issuer_cik"].astype(int)
    df = df.sort_values("filing_date")
    g = df.groupby(["issuer_cik", "ticker"], sort=False)
    out = g.agg(issuer_name=("issuer_name", "last"), first=("filing_date", "min"), last=("filing_date", "max"),
                n=("filing_date", "size")).reset_index()
    return out


def load_insider_symbols(quarter: str, client: EdgarClient, url: str | None = None) -> pd.DataFrame:
    """Cached per-quarter symbol table. Downloads the quarter's zip once and deletes it afterwards
    (unless `data/edgar.py` already keeps it)."""
    pkl = client.cache_dir / "insider_symbols" / f"{quarter}.pkl"
    if pkl.exists():
        return pd.read_pickle(pkl)
    zpath = client.cache_dir / "insider" / "raw" / f"{quarter}_form345.zip"
    existed = zpath.exists()
    zpath = client.cached(url or "", f"insider/raw/{quarter}_form345.zip")
    df = parse_insider_symbols(zpath)
    pkl.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(pkl)
    if not existed:
        zpath.unlink(missing_ok=True)
    return df


def ticker_history(frames: Iterable[pd.DataFrame], min_filings: int = 2, min_share: float = 0.005) -> pd.DataFrame:
    """Combine per-quarter symbol tables into one row per (ticker, cik).

    Typos are common in the free-text symbol field, so a (ticker, cik) pair needs at least
    `min_filings` filings and at least `min_share` of that CIK's filings.
    """
    df = pd.concat(list(frames), ignore_index=True)
    if df.empty:
        return pd.DataFrame(columns=["ticker", "cik", "name", "first_seen", "last_seen", "n_filings"])
    df = df.sort_values("last")
    g = df.groupby(["ticker", "issuer_cik"], sort=False)
    h = g.agg(name=("issuer_name", "last"), first_seen=("first", "min"), last_seen=("last", "max"),
              n_filings=("n", "sum")).reset_index().rename(columns={"issuer_cik": "cik"})
    share = h["n_filings"] / h.groupby("cik")["n_filings"].transform("sum")
    h = h[(h["n_filings"] >= min_filings) & (share >= min_share)]
    return h.sort_values(["ticker", "first_seen"]).reset_index(drop=True)


# ---------------------------------------------------------------- 2. status vs today's SEC ticker map
def classify_status(hist: pd.DataFrame, current: pd.DataFrame) -> pd.Series:
    """`active` / `renamed` / `gone` for each row of `ticker_history()`, given SEC's current
    ticker map (columns ticker, cik; tickers with SEC's dash for share classes)."""
    cur = current.assign(ticker=current["ticker"].str.replace("-", ".", regex=False))
    pairs = set(zip(cur["ticker"], cur["cik"].astype(int), strict=True))
    alive = set(cur["cik"].astype(int))
    status = [("active" if (t, c) in pairs else "renamed" if c in alive else "gone")
              for t, c in zip(hist["ticker"], hist["cik"].astype(int), strict=True)]
    return pd.Series(status, index=hist.index, name="status")


# ---------------------------------------------------------------- 3. end reason from submissions JSON
def submissions(cik: int, client: EdgarClient, max_age_days: float | None = None) -> dict:
    path = client.cached(SUBMISSIONS_URL.format(cik=cik), f"submissions/CIK{cik:010d}.json", max_age_days)
    return json.loads(path.read_text())


def _filings(sub: dict) -> pd.DataFrame:
    r = (sub.get("filings") or {}).get("recent") or {}
    if not r.get("form"):
        return pd.DataFrame(columns=["form", "date", "items"])
    n = len(r["form"])
    return pd.DataFrame({"form": r["form"], "date": pd.to_datetime(r.get("filingDate", [None] * n)),
                         "items": r.get("items") or [""] * n})


def classify_end_reason(sub: dict, end: pd.Timestamp | str) -> tuple[str, str]:
    """(reason, evidence) for a company whose ticker stopped around `end` (last insider filing).

    Precedence: bankruptcy (8-K item 1.03 from 18 months before to 1 year after `end`; a wider
    window would mislabel companies that emerged from Chapter 11 and were acquired later) >
    merger (8-K item 5.01, or a merger proxy / tender-offer form, within ~18 months before to
    6 months after) > deregistration (Form 15 or 25 within a year either side) > unknown.
    """
    end = pd.Timestamp(end)
    f = _filings(sub)
    if f.empty:
        return "unknown", "no filings"
    items = f["items"].fillna("").astype(str)
    is8k = f["form"].isin(["8-K", "8-K/A"])

    def win(before_days: int, after_days: int) -> pd.Series:
        return (f["date"] >= end - pd.Timedelta(days=before_days)) & (f["date"] <= end + pd.Timedelta(days=after_days))

    hit = f[is8k & items.str.contains(r"\b1\.03\b") & win(548, 365)]
    if len(hit):
        first = hit["date"].min()
        # filers sometimes tick 1.03 by mistake (Ping Identity 2022): a merger proxy or tender
        # offer filed after it means the company was bought, not liquidated
        later = f[f["form"].isin(MERGER_FORMS) & (f["date"] > first) & win(550, 183)]
        if not len(later):
            return "bankruptcy", f"8-K 1.03 {first:%Y-%m-%d}"
    hit = f[(is8k & items.str.contains(r"\b5\.01\b") | f["form"].isin(MERGER_FORMS)) & win(550, 183)]
    if len(hit):
        r = hit.iloc[0]
        return "merger", f"{r['form']}{' ' + r['items'] if r['form'].startswith('8-K') else ''} {r['date']:%Y-%m-%d}"
    hit = f[f["form"].isin(DEREG_FORMS) & win(365, 365)]
    if len(hit):
        r = hit.iloc[0]
        return "deregistration", f"{r['form']} {r['date']:%Y-%m-%d}"
    return "unknown", ""


# ---------------------------------------------------------------- orchestration (network, cached)
def history_table(client: EdgarClient | None = None, start_year: int = 2015, through: str | None = None,
                  window: tuple[str, str] = ("2016-01-01", "2022-12-31"),
                  log: Callable[[str], None] = print) -> pd.DataFrame:
    """Every (ticker, cik) seen in Form 3/4/5 filings that overlaps `window`, with its status
    vs today's SEC map. End reasons are filled by `add_end_reasons()`; until then rows that
    are `renamed` (or superseded by a later ticker of the same CIK) say "renamed" and the
    rest None."""
    c = client or EdgarClient(cache_dir=CACHE_DIR)
    qs = {q: u for q, u in insider_quarters(c).items() if int(q[:4]) >= start_year and (not through or q <= through)}
    frames = []
    for i, (q, url) in enumerate(qs.items()):
        frames.append(load_insider_symbols(q, c, url))
        log(f"[delisted] insider symbols {q} ({i + 1}/{len(qs)})")
    hist = ticker_history(frames)
    lo, hi = pd.Timestamp(window[0]), pd.Timestamp(window[1])
    hist = hist[(hist["last_seen"] >= lo) & (hist["first_seen"] <= hi)].reset_index(drop=True)
    hist["status"] = classify_status(hist, ticker_map(c))
    return mark_superseded(drop_shadows(hist))


def drop_shadows(hist: pd.DataFrame, min_overlap_days: int = 90) -> pd.DataFrame:
    """Drop non-active rows whose ticker was used *at the same time* by a company that still
    has it: subsidiaries and operating partnerships filing under the parent's symbol (T-Mobile
    USA as TMUS, Digital Realty LP as DLR), a predecessor CIK (Google Inc. as GOOG), foreign
    or OTC filers quoting someone else's US ticker (AirXpanders as AXP), and typos. Genuine
    ticker reuse doesn't overlap in time, so it is kept."""
    act = hist[hist["status"] == "active"][["ticker", "first_seen", "last_seen"]]
    m = hist.reset_index().merge(act, on="ticker", how="inner", suffixes=("", "_a"))
    m = m[m["status"] != "active"]
    overlap = (m[["last_seen", "last_seen_a"]].min(axis=1) - m[["first_seen", "first_seen_a"]].max(axis=1)).dt.days
    shadow = set(m.loc[overlap > min_overlap_days, "index"])
    return hist.drop(index=list(shadow)).reset_index(drop=True)


def mark_superseded(hist: pd.DataFrame, min_gap_days: int = 90) -> pd.DataFrame:
    """Set end_reason "renamed" for `renamed` rows and for rows whose CIK kept filing under a
    later ticker (last seen ≥ `min_gap_days` later); other rows get None."""
    out = hist.copy()
    for col, val in (("end_reason", None), ("end_evidence", ""), ("last_filing", pd.NaT)):
        if col not in out.columns:
            out[col] = val
    latest = out.groupby("cik")["last_seen"].transform("max")
    sup = (out["status"] != "active") & (latest > out["last_seen"] + pd.Timedelta(days=min_gap_days))
    out.loc[(out["status"] == "renamed") | sup, "end_reason"] = "renamed"
    return out[TABLE_COLUMNS]


def add_end_reasons(table: pd.DataFrame, mask: pd.Series | None = None, client: EdgarClient | None = None,
                    log: Callable[[str], None] = print) -> pd.DataFrame:
    """Fill end_reason / end_evidence / last_filing for non-active rows (optionally only where
    `mask`), from each CIK's submissions JSON (cached; ≤ 5 requests/second).

    Rows already marked "renamed" are re-labelled only if a bankruptcy is found: a company that
    went through Chapter 11 often keeps its CIK and relists under a new ticker (FTR → FYBR,
    DNR → DEN) while the old equity is cancelled."""
    c = client or EdgarClient(cache_dir=CACHE_DIR)
    out = table.copy()
    todo = (out["status"] != "active") & (out["end_reason"].isna() | (out["end_reason"] == "renamed"))
    if mask is not None:
        todo &= mask.reindex(out.index, fill_value=False)
    ciks = sorted(set(out.loc[todo, "cik"].astype(int)))
    log(f"[delisted] classifying {int(todo.sum())} dead (ticker, cik) rows, {len(ciks)} CIKs")
    subs: dict[int, dict] = {}
    for i, cik in enumerate(ciks):
        try:
            subs[cik] = submissions(cik, c)
        except Exception as e:  # noqa: BLE001 - one missing CIK must not stop the build
            log(f"[delisted] submissions CIK {cik}: {type(e).__name__}")
            subs[cik] = {}
        if (i + 1) % 250 == 0:
            log(f"[delisted] submissions {i + 1}/{len(ciks)}")
    for idx in out.index[todo]:
        sub = subs.get(int(out.at[idx, "cik"]), {})
        reason, evidence = classify_end_reason(sub, out.at[idx, "last_seen"])
        if out.at[idx, "end_reason"] != "renamed" or reason == "bankruptcy":
            out.at[idx, "end_reason"], out.at[idx, "end_evidence"] = reason, evidence
        f = _filings(sub)
        out.at[idx, "last_filing"] = f["date"].max() if len(f) else pd.NaT
    return out


def q_symbol(ticker: str) -> str | None:
    """The OTC bankruptcy ticker Alpaca files a dead name's raw history under (SIVB → SIVBQ)."""
    q = ticker.replace(".", "") + "Q"
    return q if VALID.match(q) and len(q) >= 5 else None


def attach_bars(table: pd.DataFrame, bars: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Add Alpaca bar coverage (raw bars, filler removed): bar_symbol, bars_first, bars_last, n_bars
    and the median raw dollar volume over the bars that overlap the row's EDGAR [first_seen, last_seen].

    With `adjustment=raw` Alpaca keeps a security's history under its *latest* symbol, so a
    company that went bankrupt and ended on OTC has its listed history under `TICKERQ`
    (SIVB → SIVBQ). When the ticker itself has no bars in the window, the Q symbol is tried."""
    out = table.copy()
    cols = {"bar_symbol": None, "bars_first": pd.NaT, "bars_last": pd.NaT, "n_bars": 0, "med_dollar_vol": np.nan}
    for k, v in cols.items():
        out[k] = v
    for idx, r in out.iterrows():
        seg = None
        for sym in (r["ticker"], q_symbol(r["ticker"])):
            df = bars.get(sym) if sym else None
            if df is None or df.empty:
                continue
            df = df[df["volume"] > 0]
            seg = df.loc[r["first_seen"] - pd.Timedelta(days=60): r["last_seen"] + pd.Timedelta(days=120)]
            if not seg.empty:
                out.at[idx, "bar_symbol"] = sym
                break
        if seg is None or seg.empty:
            continue
        out.at[idx, "bars_first"], out.at[idx, "bars_last"] = seg.index[0], seg.index[-1]
        out.at[idx, "n_bars"] = len(seg)
        out.at[idx, "med_dollar_vol"] = float((seg["close"] * seg["volume"]).median())
    return out


def universe_candidates(table: pd.DataFrame, min_bars: int = 20) -> pd.DataFrame:
    """Non-active (ticker, name) rows that have Alpaca bars, one row per ticker (most recent name),
    as consumed by `universe.build_universe(extra_candidates=...)`: DataFrame[symbol, name]."""
    t = table[table["status"] != "active"]
    if "n_bars" in t.columns:
        t = t[t["n_bars"] >= min_bars]
    sym = t["bar_symbol"].fillna(t["ticker"]) if "bar_symbol" in t.columns else t["ticker"]
    t = t.assign(symbol=sym).sort_values("last_seen").drop_duplicates("symbol", keep="last")
    return pd.DataFrame({"symbol": t["symbol"].values, "name": t["name"].values}).sort_values("symbol",
                                                                                              ignore_index=True)


def save_table(table: pd.DataFrame, cache_dir: Path | str = CACHE_DIR) -> Path:
    p = Path(os.path.expanduser(str(cache_dir))) / TABLE_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    table.to_pickle(p)
    _TABLE.clear()
    return p


_TABLE: dict[str, pd.DataFrame] = {}


def load_table(cache_dir: Path | str = CACHE_DIR) -> pd.DataFrame:
    """The cached table built by `scripts/build_delisted.py` (empty frame if it hasn't been built)."""
    key = str(cache_dir)
    if key not in _TABLE:
        p = Path(os.path.expanduser(key)) / TABLE_FILE
        _TABLE[key] = pd.read_pickle(p) if p.exists() else pd.DataFrame(columns=TABLE_COLUMNS)
    return _TABLE[key]


# ---------------------------------------------------------------- 4. lookup for the backtester
def end_reason(ticker_or_instrument: str, last_date: pd.Timestamp | str | None = None,
               table: pd.DataFrame | None = None, tolerance_days: int = 400) -> str | None:
    """Why a ticker / universe instrument stopped trading, from the EDGAR table.

    Returns "bankruptcy", "merger", "deregistration", "renamed", "unknown", or None when
    the name isn't in the table or the matching security is still active under that ticker.

    The instrument's end date picks the right security when a ticker was reused: taken from
    `last_date` if given, else from a `~YYYYMMDD` suffix; the row whose EDGAR `last_seen` is
    closest (within `tolerance_days`) is used. Without a date, the most recent security under
    that ticker is used.
    """
    t = load_table() if table is None else table
    base, _, suffix = str(ticker_or_instrument).upper().partition("~")
    if last_date is None and re.fullmatch(r"\d{8}", suffix):
        last_date = pd.Timestamp(suffix)
    rows = t[t["ticker"] == base]
    if rows.empty and "bar_symbol" in t.columns:          # e.g. "SIVBQ": bars filed under the Q symbol
        rows = t[t["bar_symbol"] == base]
    if rows.empty:
        return None
    if last_date is not None:
        gap = (rows["last_seen"] - pd.Timestamp(last_date)).abs()
        if gap.min() > pd.Timedelta(days=tolerance_days):
            return None
        r = rows.loc[gap.idxmin()]
    else:
        r = rows.loc[rows["last_seen"].idxmax()]
    return None if r["status"] == "active" else (r["end_reason"] or "unknown")
