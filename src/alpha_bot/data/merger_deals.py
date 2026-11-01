"""All-cash US takeover deals from EDGAR, point-in-time (exploration X-MA).

Spec: research/prereg/explore_cef_merger_macro.md, part B.

Pipeline (each step uses only what was public on the filing date):

1. :func:`collect_hits` — EDGAR full-text search, month by month, for "Agreement and Plan of
   Merger" + "in cash, without interest" in 8-Ks (kept only with **item 1.01**), and the same
   phrase in SC TO-T / DEFM14A / PREM14A (fallbacks; they come after the target's 8-K).
2. :func:`parse_cash_price` — the per-share cash consideration from the document text by regex,
   with an all-cash check around the sentence (exchange ratio / acquirer stock / election → reject).
3. :func:`ticker_on` — filer CIK → ticker on the filing date (SEC Form 3/4/5 ticker history
   from `data/delisted.py`).
4. :func:`build_deals` — target identification by price plausibility on the first session after the
   filing (raw spread within [−2%, +50%]), the $500M size floor (raw close × latest
   ``dei:EntityCommonStockSharesOutstanding`` filed before the announcement), one deal per target,
   later filings with a different price = bumps.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from alpha_bot.data import edgar_search as es

PHRASE_8K = '"Agreement and Plan of Merger" "in cash, without interest"'
FALLBACK_FORMS = "SC TO-T,DEFM14A,PREM14A"
MIN_SPREAD, MAX_SPREAD = -0.02, 0.50
MIN_MCAP = 500e6
DEAL_DAYS = 365

# ------------------------------------------------------------------ parsing
_NUM = r"\$\s?(\d{1,4}(?:,\d{3})*(?:\.\d{1,6})?)(?!\s*(?:million|billion|thousand|m\b|bn\b))"
_ANCHORS = [   # (pattern, where the amount is: "back" = before the phrase, "fwd" = right after it)
    (re.compile(r"in cash,? without interest", re.IGNORECASE), "back"),
    (re.compile(r"net to the (?:seller|holder)s? (?:thereof )?in cash", re.IGNORECASE), "back"),
    (re.compile(r"per share in cash", re.IGNORECASE), "back"),
    (re.compile(r"right to receive (?:an amount )?in cash (?:equal to|of)", re.IGNORECASE), "fwd"),
]
FWD = 40
_PRICE = re.compile(_NUM, re.IGNORECASE)
_MIXED = re.compile(
    r"exchange ratio"
    r"|shares? of (?:the )?(?:parent|acquir\w+|buyer|purchaser)(?:'s)? (?:class [a-z] )?(?:common|ordinary)"
    r"|(?:parent|acquir\w+|buyer|purchaser)(?:'s)? (?:class [a-z] )?(?:common|ordinary) (?:stock|shares)"
    r"|stock consideration|cash election|stock election|mixed election|share consideration"
    r"|fraction of a share|\d+\.\d+\s+(?:of a )?(?:validly issued|fully paid|shares? of)"
    # "and one share of BMS common stock", "0.8708 of a fully paid ... share of Abbott common stock"
    r"|(?:\d*\.\d+|\bone\b)\s+(?:[\w,\-]+\s+){0,8}?shares? of\s+(?:[A-Z][\w&.'\-]*\s+){1,4}(?:class [a-z] )?"
    r"(?:common|ordinary)",
    re.IGNORECASE)
_SHAREISH = re.compile(r"\bshares?\b|\bper share\b|common stock|ordinary share", re.IGNORECASE)
_NOT_COMMON = re.compile(r"\b(?:option|warrant|restricted stock unit|rsu|preferred|exercise price|note|debenture)s?\b",
                         re.IGNORECASE)


_DEAL_CTX = re.compile(r"right to receive|entitled to receive|net to the (?:seller|holder)|tender offer|offer price"
                       r"|purchase price|merger consideration|offer to purchase", re.IGNORECASE)
# 'Acme Corp. (the "Company")' / 'Acme Corp. ("Company")': who the document calls the Company (the target)
_COMPANY_DEF = re.compile(r"([A-Z][A-Za-z0-9.,&'\- ]{2,90}?)\s*\(\s*(?:the\s+)?[\"“]\s*(?:Company|Target)\s*[\"”]\s*\)")
_NAME_STOP = {"THE", "INC", "CORP", "CORPORATION", "COMPANY", "CO", "LTD", "HOLDINGS", "GROUP", "AND", "OF", "A"}


def company_defined_name(text: str) -> str | None:
    m = _COMPANY_DEF.search(text or "")
    if not m:
        return None
    # the lazy match can start at an earlier capitalized word ("Agreement and Plan of Merger with X")
    return re.split(r"\s(?:with|by|among|between|to|from|and)\s(?=[A-Z])", m.group(1).strip())[-1].strip(" ,")


def name_key(name: str | None) -> str | None:
    """First significant word of a company name, upper case (``"The Medicines Co"`` → ``MEDICINES``)."""
    if not isinstance(name, str) or not name:
        return None
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name.upper()) if w and w not in _NAME_STOP]
    return words[0] if words else None


def same_company(defined: str | None, filer_name: str | None) -> bool | None:
    """True/False if both names are known, None if not decidable."""
    a, b = name_key(defined), name_key(filer_name)
    if a is None or b is None:
        return None
    return a == b or a.startswith(b) or b.startswith(a)


@dataclass(frozen=True)
class ParsedPrice:
    price: float | None
    reason: str          # "ok" | "no_anchor" | "no_price" | "mixed" | "implausible"
    snippet: str = ""


def parse_cash_price(text: str, back: int = 260, mixed_window: int = 300) -> ParsedPrice:
    """Per-share cash price for the target's common stock, or a rejection reason.

    For each anchor phrase ("in cash, without interest", "net to the seller in cash", "per share in
    cash") in document order, take the last ``$X`` amount in the preceding ``back`` characters that
    is not followed by million/billion ("right to receive an amount in cash equal to": the first
    amount within ``FWD`` characters after it), in a window that talks about shares and not about options,
    warrants or preferred stock. The first such anchor wins. Within ±``mixed_window`` characters of
    it, an exchange ratio, acquirer stock or election language marks the deal as not all-cash.
    """
    if not text:
        return ParsedPrice(None, "no_anchor")
    found_anchor = False
    hits = []
    for rx, direction in _ANCHORS:
        for m in rx.finditer(text):
            hits.append((m.start(), m.end(), direction))
    for a, b, direction in sorted(hits):
        found_anchor = True
        if direction == "back":
            lo = max(0, a - back)
            prices = list(_PRICE.finditer(text[lo:a + 1]))
            pm = prices[-1] if prices else None
        else:
            lo = b
            pm = _PRICE.search(text[b:b + FWD])
        if pm is None:
            continue
        pre = text[max(0, lo + pm.start() - 200):lo + pm.start()]
        ctx = text[max(0, a - 400):b]
        if not _SHAREISH.search(ctx):
            continue
        # the amount must be the deal's consideration, not a proposal in a proxy's "Background"
        # narrative (hand check 2026-10-31: Monotype $23 proposal vs $19.85 deal, Arena $98 vs $100)
        if not _DEAL_CTX.search(text[max(0, a - back):b + 40]):
            continue
        # skip option/warrant cash-out sentences right before the amount
        if _NOT_COMMON.search(pre[-120:]) and not re.search(r"common stock|ordinary share", pre[-120:], re.I):
            continue
        val = float(pm.group(1).replace(",", ""))
        snip = text[max(0, a - back):min(len(text), b + 60)]
        if not (0.5 <= val <= 5000):
            return ParsedPrice(None, "implausible", snip)
        around = text[max(0, a - mixed_window):min(len(text), b + mixed_window)]
        if _MIXED.search(around):
            return ParsedPrice(None, "mixed", snip)
        return ParsedPrice(val, "ok", snip)
    return ParsedPrice(None, "no_price" if found_anchor else "no_anchor")


# ------------------------------------------------------------------ hits
def collect_hits(start: str = "2015-06-01", end: str = "2022-12-31") -> pd.DataFrame:
    """FTS hits (one row per document) for the 8-K phrase and the fallback forms, monthly windows.
    8-K hits are kept only if the filing lists item 1.01."""
    parts = []
    for s, e in es.monthly_windows(start, end):
        h8 = es.fts_search(PHRASE_8K, "8-K", s, e)
        if len(h8):
            h8 = h8[h8["items"].apply(lambda it: "1.01" in it)]
            h8 = h8.assign(source="8-K")
            parts.append(h8)
        hf = es.fts_search(PHRASE_8K, FALLBACK_FORMS, s, e)
        if len(hf):
            parts.append(hf.assign(source="fallback"))
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if out.empty:
        return out
    out = out[out["file_date"] <= pd.Timestamp(end)]
    return out.drop_duplicates(subset=["adsh", "filename"]).reset_index(drop=True)


def doc_priority(file_type: str | None, form: str | None) -> int:
    """Main form first, then press releases, then anything else; merger agreements last."""
    ft = (file_type or "").upper()
    if ft in ("8-K", "SC TO-T", "DEFM14A", "PREM14A", (form or "").upper()):
        return 0
    if ft.startswith("EX-99"):
        return 1
    if ft.startswith("EX-2"):
        return 3
    return 2


def parse_filings(hits: pd.DataFrame, text_fn: Callable[[int, str, str], str] | None = None,
                  max_docs_per_filing: int = 3) -> pd.DataFrame:
    """One row per filing (adsh): parsed price (first document that parses, by priority)."""
    text_fn = text_fn or (lambda cik, adsh, fn: es.document_text(cik, adsh, fn))
    rows = []
    for adsh, g in hits.groupby("adsh", sort=False):
        g = g.assign(_p=[doc_priority(ft, f) for ft, f in zip(g["file_type"], g["form"], strict=True)])
        g = g.sort_values("_p")
        first = g.iloc[0]
        res = ParsedPrice(None, "no_doc")
        reasons = []
        company = None
        for _, d in g.head(max_docs_per_filing).iterrows():
            if not d["ciks"]:
                continue
            try:
                txt = text_fn(d["ciks"][0], adsh, d["filename"])
            except Exception as exc:  # noqa: BLE001 - network/archive errors: record and move on
                reasons.append(f"fetch_error:{type(exc).__name__}")
                continue
            res = parse_cash_price(txt)
            company = company or company_defined_name(txt)
            reasons.append(res.reason)
            if res.price is not None or res.reason == "mixed":
                break
        rows.append({"adsh": adsh, "file_date": first["file_date"], "form": first["form"], "source": first["source"],
                     "ciks": first["ciks"], "names": first["names"], "price": res.price, "reason": res.reason,
                     "reasons": ",".join(reasons), "snippet": res.snippet[:400], "company": company})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ tickers, shares
def with_active_bar_symbols(table: pd.DataFrame) -> pd.DataFrame:
    """`delisted.py` attaches Alpaca bar symbols only to dead/renamed rows (live names are in Alpaca's
    universe already). For event studies every row needs one, or still-listed names (e.g. targets of
    *broken* deals) silently drop out: fill `bar_symbol` = ticker for `active` rows that lack it."""
    t = table.copy()
    miss = t["bar_symbol"].isna() & (t["status"] == "active")
    t.loc[miss, "bar_symbol"] = t.loc[miss, "ticker"].str.replace("-", ".", regex=False)
    return t


def ticker_on(table: pd.DataFrame, cik: int, day: pd.Timestamp, before_days: int = 30,
              after_days: int = 180) -> pd.Series | None:
    """Row of the ticker history whose [first_seen − before, last_seen + after] contains `day`,
    preferring strict containment, then the most filings. Only rows with Alpaca bars."""
    r = table[(table["cik"] == cik) & table["bar_symbol"].notna()]
    if r.empty:
        return None
    lo = r["first_seen"] - pd.Timedelta(days=before_days)
    hi = r["last_seen"] + pd.Timedelta(days=after_days)
    r = r[(lo <= day) & (day <= hi)]
    if r.empty:
        return None
    inside = (r["first_seen"] <= day) & (day <= r["last_seen"])
    r = r.assign(_in=inside.astype(int)).sort_values(["_in", "n_filings"], ascending=False)
    return r.iloc[0]


def shares_outstanding(facts: dict, before: pd.Timestamp) -> float | None:
    """``dei:EntityCommonStockSharesOutstanding`` for the latest period (``end``) among facts filed
    strictly before ``before``, from the latest filing reporting that period, summed over share
    classes; fallback ``us-gaap:CommonStockSharesOutstanding``. Choosing by period first ignores
    late amendments of older periods (hand check: ASV's 10-K/A reported 9.9 billion shares)."""
    for tax, tag in (("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding")):
        units = facts.get("facts", {}).get(tax, {}).get(tag, {}).get("units", {}).get("shares", [])
        rows = [u for u in units if u.get("filed") and pd.Timestamp(u["filed"]) < before and u.get("val")]
        if not rows:
            continue
        last_end = max(u.get("end", "") for u in rows)
        rows = [u for u in rows if u.get("end", "") == last_end]
        last_filed = max(pd.Timestamp(u["filed"]) for u in rows)
        same = [u for u in rows if pd.Timestamp(u["filed"]) == last_filed]
        if tax == "dei":
            return float(sum(float(u["val"]) for u in same))
        return float(same[-1]["val"])
    return None


def load_facts_json(cik: int) -> dict | None:
    from alpha_bot.data.edgar import FACTS_URL, EdgarClient

    c = EdgarClient(cache_dir=es.CACHE_DIR.parent)
    try:
        p = c.cached(FACTS_URL.format(cik=int(cik)), f"companyfacts/CIK{int(cik):010d}.json")
    except Exception:  # noqa: BLE001 - 404 for filers without XBRL
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return None


# ------------------------------------------------------------------ deals
def segment_containing(bars: pd.DataFrame, day: pd.Timestamp, max_gap_days: int = 30) -> pd.DataFrame:
    """The run of bars (no gap > max_gap_days) that is trading on/after `day` within 10 days."""
    if bars is None or bars.empty:
        return pd.DataFrame()
    b = bars[bars["volume"] > 0].sort_index()
    if b.empty:
        return b
    seg = (b.index.to_series().diff().dt.days.fillna(0) > max_gap_days).cumsum()
    after = b.index[b.index > day]
    if not len(after) or (after[0] - day).days > 10:
        return pd.DataFrame()
    return b[seg == seg.loc[after[0]]]


RUNUP_SESSIONS, RUNUP_MIN = 60, 0.05

# Hand check of the 90 largest parsed deals (2026-10-31, before any backtest): errors the automatic
# rules miss. Each reason is knowable on the announcement date (who the acquirer was, the terms).
HAND_EXCLUDE = {
    "GILD@20200302": "acquirer (Gilead buying Forty Seven at $95.50); GILD rallied on remdesivir, so the run-up passed",
    "ON@20190327": "acquirer (ON Semiconductor buying Quantenna at $24.50)",
    "APC@20190417": "mixed deal (Chevron: $16.25 cash + 0.3869 CVX share = $65), not all-cash",
    "TIF@20201127": "stale price: the Oct-2020 amendment cut LVMH's price to $131.50, the parse kept $135",
    "TYPE@20190826": "wrong price ($20.50 parsed; HGGC paid $19.85)",
}


def runup_ok(seg: pd.DataFrame, day: pd.Timestamp, price: float, spread_now: float) -> bool:
    """Target check from prices ≤ entry only: over the `RUNUP_SESSIONS` sessions before the filing the
    stock must have moved at least `RUNUP_MIN` toward the deal price, i.e. (deal/close₋₆₀ − 1) −
    spread_now ≥ 5%. An acquirer's own price has no reason to do that (hand check 2026-10-31: PFE for
    Array at $48, ORCL for Cerner at $95). True when there is too little history to tell (< 40 bars)."""
    before = seg[seg.index <= day]["close"]
    if len(before) < 40:
        return True
    ref = float(before.iloc[-min(RUNUP_SESSIONS, len(before))])
    return (price / ref - 1) - spread_now >= RUNUP_MIN


def build_deals(filings: pd.DataFrame, table: pd.DataFrame, raw_bars: Callable[[str], pd.DataFrame],
                shares_fn: Callable[[int, pd.Timestamp], float | None], *, end: str = "2022-12-31",
                min_mcap: float = MIN_MCAP) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (deals, events).

    ``events``: one row per parsed filing per candidate filer with the PIT checks (ticker, first
    session after filing, raw close, spread, mcap, verdict). ``deals``: one row per target deal:
    instrument name, bar_symbol, cik, announce (first filing date), entry (first session after),
    window end (last bar of the segment, capped at announce + 365 d), price schedule (list of
    (effective session, price)).
    """
    end_ts = pd.Timestamp(end)
    ev_rows = []
    ok = filings[filings["price"].notna()].sort_values("file_date")
    for _, f in ok.iterrows():
        day = pd.Timestamp(f["file_date"])
        # tender offers list the subject company (the target) first, then the bidder(s)
        ciks = f["ciks"][:1] if str(f["form"]).upper().startswith("SC TO-T") else f["ciks"]
        for cik in ciks:
            row = ticker_on(table, cik, day)
            base = {"adsh": f["adsh"], "file_date": day, "form": f["form"], "source": f["source"], "cik": cik,
                    "price": f["price"]}
            if row is None:
                ev_rows.append({**base, "verdict": "no_ticker"})
                continue
            seg = segment_containing(raw_bars(row["bar_symbol"]), day)
            if seg.empty:
                ev_rows.append({**base, "ticker": row["ticker"], "verdict": "no_bars"})
                continue
            first = seg.index[seg.index > day][0]
            close = float(seg.loc[first, "close"])
            spread = f["price"] / close - 1
            sh = shares_fn(cik, day)
            mcap = close * sh if sh else np.nan
            same = same_company(f.get("company"), row.get("name"))
            verdict = ("not_target" if same is False else
                       "implausible_spread" if not (MIN_SPREAD <= spread <= MAX_SPREAD) else
                       "no_shares" if not sh else "small" if mcap < min_mcap else "ok")
            ev_rows.append({**base, "ticker": row["ticker"], "bar_symbol": row["bar_symbol"], "entry": first,
                            "close": close, "spread": spread, "shares": sh, "mcap": mcap, "verdict": verdict,
                            "seg_start": seg.index[0], "seg_end": seg.index[-1],
                            "runup_ok": runup_ok(seg, day, f["price"], spread)})
    events = pd.DataFrame(ev_rows)
    if events.empty:
        return pd.DataFrame(), events
    cand = events[events["verdict"] == "ok"].copy()
    # several filers of one filing passed: keep the smallest |spread| (the target)
    cand["_abs"] = cand["spread"].abs()
    cand = cand.sort_values(["adsh", "_abs"]).drop_duplicates("adsh")
    deals = []
    for (cik, _seg_end), g in cand.sort_values("file_date").groupby(["cik", "seg_end"], sort=False):
        g = g.sort_values("file_date")
        i = 0
        rows = g.to_dict("records")
        while i < len(rows):
            first = rows[i]
            if not first.get("runup_ok", True):      # a deal can only *start* at a filing with a run-up
                i += 1
                continue
            announce = first["file_date"]
            stop = min(first["seg_end"], announce + pd.Timedelta(days=DEAL_DAYS), end_ts)
            sched = [(first["entry"], first["price"])]
            j = i + 1
            while j < len(rows) and rows[j]["file_date"] <= stop:
                if abs(rows[j]["price"] - sched[-1][1]) > 1e-6:
                    sched.append((rows[j]["entry"], rows[j]["price"]))
                j += 1
            if first["entry"] <= stop:
                deals.append({"instrument": f"{first['bar_symbol']}@{announce:%Y%m%d}",
                              "bar_symbol": first["bar_symbol"],
                              "ticker": first["ticker"], "cik": cik, "announce": announce, "entry": first["entry"],
                              "stop": stop, "seg_start": first["seg_start"], "seg_end": first["seg_end"],
                              "price0": first["price"], "schedule": sched, "mcap": first["mcap"],
                              "spread0": first["spread"], "adsh": first["adsh"], "form": first["form"]})
            i = j
    out = pd.DataFrame(deals)
    if len(out):
        out = out[~out["instrument"].isin(HAND_EXCLUDE)].reset_index(drop=True)
    return out, events


def deal_panels(deals: pd.DataFrame, index: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """Daily panels (dates × instrument): ``deal_price`` (current known price, NaN outside the
    window) and ``announce_day`` (announce date as days since 1970, for the expected-close clock)."""
    price = pd.DataFrame(np.nan, index=index, columns=list(deals["instrument"]))
    ann = price.copy()
    for _, d in deals.iterrows():
        col = d["instrument"]
        live = (index >= d["entry"]) & (index <= d["stop"])
        s = pd.Series(np.nan, index=index)
        for eff, px in d["schedule"]:
            s[index >= eff] = px
        price[col] = s.where(live)
        ann[col] = np.where(live, (pd.Timestamp(d["announce"]) - pd.Timestamp("1970-01-01")).days, np.nan)
    return {"deal_price": price, "announce_day": ann}
