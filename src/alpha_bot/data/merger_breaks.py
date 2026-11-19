"""Point-in-time deal-break dates for merger-arb targets, from the target's own 8-K filings (X-MA-H).

Spec: research/prereg/merger_arb_hold.md. A US public company that terminates a material agreement
must file an 8-K under **item 1.02** ("Termination of a Material Definitive Agreement") within four
business days. A broken merger shows up as a 1.02 from the target. A completed merger also often lists
1.02 (the target's credit facility is terminated at closing), but always next to the closing items
2.01 (completion of acquisition), 3.01 (delisting notice) or 5.01 (change in control), or with a
Form 25 / Form 15 delisting filing.

Rule (:func:`break_date`, uses only filings dated on or before the day it fires): the first 8-K /
8-K/A filed strictly after the announcement and on or before ``until`` that lists item 1.02, when no
completion evidence (an 8-K with 2.01, 3.01 or 5.01, or a Form 25 / 25-NSE / 15-12B / 15-12G / 15-15D)
is dated in the ``lookback_days`` before it, up to and including the same day. A closing 3.01 filed a
day *after* a 1.02 would be read as a break: a conservative error (one spread paid early).

Data: the SEC submissions JSON (``data.sec.gov/submissions/CIK##########.json``; ``filings.recent``
plus the older ``filings.files`` pages, fetched only when they overlap the deal window), cached through
:class:`alpha_bot.data.edgar.EdgarClient` (≤ 5 requests/second, declared User-Agent).
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable

import pandas as pd

from alpha_bot.data.delisted import CACHE_DIR, SUBMISSIONS_URL
from alpha_bot.data.edgar import EdgarClient

FORMS_8K = ("8-K", "8-K/A")
COMPLETION_ITEMS = ("2.01", "3.01", "5.01")
COMPLETION_FORMS = ("25", "25-NSE", "15-12B", "15-12G", "15-15D")
LOOKBACK_DAYS = 10
PAGE_URL = "https://data.sec.gov/submissions/{name}"


def _frame(block: dict) -> pd.DataFrame:
    if not block or not block.get("form"):
        return pd.DataFrame(columns=["form", "date", "items"])
    n = len(block["form"])
    return pd.DataFrame({"form": block["form"], "date": pd.to_datetime(block.get("filingDate", [None] * n)),
                         "items": block.get("items") or [""] * n})


def filings_frame(sub: dict, pages: Iterable[dict] = ()) -> pd.DataFrame:
    """All filings (form, filing date, 8-K items) from a submissions JSON and its extra pages."""
    parts = [_frame((sub.get("filings") or {}).get("recent") or {})] + [_frame(p) for p in pages]
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame(columns=["form", "date", "items"])
    out = pd.concat(parts, ignore_index=True)
    out["items"] = out["items"].fillna("").astype(str)
    return out.drop_duplicates().sort_values("date").reset_index(drop=True)


def pages_needed(sub: dict, start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    """Names of the older submissions pages whose [filingFrom, filingTo] overlaps [start, end]."""
    out = []
    for f in (sub.get("filings") or {}).get("files") or []:
        lo, hi = pd.Timestamp(f.get("filingFrom")), pd.Timestamp(f.get("filingTo"))
        if lo <= end and hi >= start:
            out.append(f["name"])
    return out


def load_filings(cik: int, start: pd.Timestamp, end: pd.Timestamp, client: EdgarClient | None = None,
                 log: Callable[[str], None] | None = None) -> pd.DataFrame:
    """Filings of `cik` (recent + the older pages that overlap [start, end]), from the local cache or SEC."""
    c = client or EdgarClient(cache_dir=CACHE_DIR)
    sub = json.loads(c.cached(SUBMISSIONS_URL.format(cik=int(cik)), f"submissions/CIK{int(cik):010d}.json").read_text())
    pages = []
    for name in pages_needed(sub, pd.Timestamp(start), pd.Timestamp(end)):
        try:
            pages.append(json.loads(c.cached(PAGE_URL.format(name=name), f"submissions/{name}").read_text()))
        except Exception as exc:  # noqa: BLE001 - a missing page leaves the window partly unseen: report it
            if log:
                log(f"[merger_breaks] {name}: {type(exc).__name__}")
    return filings_frame(sub, pages)


def _has_item(items: pd.Series, item: str) -> pd.Series:
    pat = re.escape(item)
    return items.str.contains(rf"(?:^|[^0-9.]){pat}(?:$|[^0-9])", regex=True)


def break_date(filings: pd.DataFrame, after: pd.Timestamp, until: pd.Timestamp,
               lookback_days: int = LOOKBACK_DAYS) -> pd.Timestamp | None:
    """Filing date of the first item-1.02 8-K in (after, until] without completion evidence dated in
    [date − lookback_days, date]; None if there is none."""
    if filings is None or filings.empty:
        return None
    f = filings
    is8k = f["form"].isin(FORMS_8K)
    term = f[is8k & _has_item(f["items"], "1.02") & (f["date"] > pd.Timestamp(after))
             & (f["date"] <= pd.Timestamp(until))]
    if term.empty:
        return None
    done_mask = (is8k & pd.concat([_has_item(f["items"], i) for i in COMPLETION_ITEMS], axis=1).any(axis=1)) \
        | f["form"].isin(COMPLETION_FORMS)
    done = f.loc[done_mask, "date"]
    for d in sorted(term["date"].unique()):
        d = pd.Timestamp(d)
        if not ((done >= d - pd.Timedelta(days=lookback_days)) & (done <= d)).any():
            return d
    return None


def deal_breaks(deals: pd.DataFrame, filings_of: Callable[[int, pd.Timestamp, pd.Timestamp], pd.DataFrame],
                lookback_days: int = LOOKBACK_DAYS) -> pd.Series:
    """Break date (or NaT) per deal instrument, searching (announce, stop]."""
    out = {}
    for _, d in deals.iterrows():
        f = filings_of(int(d["cik"]), pd.Timestamp(d["announce"]) - pd.Timedelta(days=lookback_days),
                       pd.Timestamp(d["stop"]))
        b = break_date(f, d["announce"], d["stop"], lookback_days)
        out[d["instrument"]] = pd.NaT if b is None else b
    return pd.Series(out, dtype="datetime64[ns]", name="break_date")
