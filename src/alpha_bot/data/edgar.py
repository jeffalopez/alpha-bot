"""Point-in-time fundamentals and insider trades from SEC EDGAR (free, no API key).

Everything here is keyed by **when the market could know it**, not by the period it
describes (CLAUDE.md §6):

* Fundamentals come from the XBRL ``companyfacts`` API. Every fact carries the ``filed``
  date of the 10-K/10-Q it appeared in. A value restated in a later filing appears again
  with that later date, so "the value as known on day D" is the most recently *filed*
  value with ``filed <= D``.
* Insider trades come from SEC's quarterly "Insider Transactions Data Sets" (bulk TSVs
  of every Form 3/4/5), keyed by the Form 4 ``FILING_DATE``.

``filed`` and ``FILING_DATE`` are calendar dates without a time of day, and many filings
land after the close. So every as-of function takes ``lag_days`` (default 1): a filing
dated D is first usable on D+1. Pass ``lag_days=0`` to use "filed on or before the date".

SEC asks for a User-Agent with contact info and at most 10 requests/second. We throttle
to 5/second. Everything downloaded is cached under ``data/cache/edgar/`` (gitignored).

Main entry points:

* :func:`ticker_map`, :func:`ticker_to_cik`
* :func:`company_facts` (tidy long facts), :func:`fundamentals_as_of`, :func:`fundamentals_panel`
* :func:`load_insider_trades`, :func:`insider_purchases`, :func:`insider_buy_signal`
"""
from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

USER_AGENT = os.environ.get("SEC_USER_AGENT", "alpha-bot research jlopezmentor@gmail.com")
DEFAULT_CACHE = Path("data/cache/edgar")

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
INSIDER_PAGE_URL = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"
INSIDER_ZIP_URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"

DateLike = str | date | datetime | pd.Timestamp


# --------------------------------------------------------------------------------------
# HTTP client with throttle and cache
# --------------------------------------------------------------------------------------


class EdgarClient:
    """Polite SEC client: User-Agent, ≤ ``max_rps`` requests/second, retries, disk cache."""

    def __init__(
        self,
        cache_dir: Path | str = DEFAULT_CACHE,
        user_agent: str = USER_AGENT,
        max_rps: float = 5.0,
        session: requests.Session | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        self._min_interval = 1.0 / max_rps
        self._last = 0.0

    def get(self, url: str, retries: int = 4) -> bytes:
        for attempt in range(retries + 1):
            wait = self._min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            resp = self.session.get(url, timeout=120)
            if resp.status_code == 200:
                return resp.content
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            resp.raise_for_status()
        raise RuntimeError(f"unreachable: {url}")

    def cached(self, url: str, rel_path: str, max_age_days: float | None = None) -> Path:
        """Download ``url`` to ``cache_dir/rel_path`` unless a fresh enough copy exists."""
        path = self.cache_dir / rel_path
        if path.exists() and (max_age_days is None or (time.time() - path.stat().st_mtime) < max_age_days * 86400):
            return path
        data = self.get(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        return path


_default_client: EdgarClient | None = None


def _client(client: EdgarClient | None) -> EdgarClient:
    global _default_client
    if client is not None:
        return client
    if _default_client is None:
        _default_client = EdgarClient()
    return _default_client


def _ts(d: DateLike) -> pd.Timestamp:
    t = pd.Timestamp(d)
    return (t.tz_localize(None) if t.tzinfo else t).normalize()


# --------------------------------------------------------------------------------------
# Ticker <-> CIK
# --------------------------------------------------------------------------------------


def normalize_ticker(t: str) -> str:
    """SEC writes share classes with a dash (BRK-B); accept BRK.B / brk/b too."""
    return t.strip().upper().replace(".", "-").replace("/", "-")


def ticker_map(client: EdgarClient | None = None, max_age_days: float = 7) -> pd.DataFrame:
    """Current ticker → CIK map from SEC (columns: ticker, cik, title).

    **Not point-in-time:** it lists only *current* registrants and tickers. Delisted
    companies and old tickers (e.g. FB) are missing, and tickers can be reused. Key
    historical work on CIK, which never changes.
    """
    c = _client(client)
    path = c.cached(TICKERS_URL, "company_tickers.json", max_age_days)
    return parse_ticker_map(json.loads(path.read_text()))


def parse_ticker_map(raw: dict) -> pd.DataFrame:
    df = pd.DataFrame(list(raw.values()))
    df = df.rename(columns={"cik_str": "cik"})[["ticker", "cik", "title"]]
    df["ticker"] = df["ticker"].map(normalize_ticker)
    df["cik"] = df["cik"].astype(int)
    return df.drop_duplicates("ticker").reset_index(drop=True)


def ticker_to_cik(tickers: Iterable[str], client: EdgarClient | None = None) -> dict[str, int]:
    """Map tickers to CIKs. Unknown tickers are omitted (check the result)."""
    m = ticker_map(client).set_index("ticker")["cik"]
    return {t: int(m[normalize_ticker(t)]) for t in tickers if normalize_ticker(t) in m.index}


# --------------------------------------------------------------------------------------
# Fundamentals: tidy facts
# --------------------------------------------------------------------------------------

# Canonical metric -> XBRL (taxonomy, tag) candidates, best first. When one filing reports
# several candidates for the same period, the first one wins.
DURATION_METRICS: dict[str, list[tuple[str, str]]] = {
    "revenue": [
        ("us-gaap", "Revenues"),
        ("us-gaap", "RevenuesNetOfInterestExpense"),  # banks' 10-Qs (e.g. JPM after 2014)
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"),
        ("us-gaap", "SalesRevenueNet"),
        ("us-gaap", "SalesRevenueGoodsNet"),
    ],
    "cost_of_revenue": [
        ("us-gaap", "CostOfRevenue"),
        ("us-gaap", "CostOfGoodsAndServicesSold"),
        ("us-gaap", "CostOfGoodsSold"),
        ("us-gaap", "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"),
    ],
    "gross_profit": [("us-gaap", "GrossProfit")],
    "net_income": [("us-gaap", "NetIncomeLoss"), ("us-gaap", "ProfitLoss")],
    "rnd": [
        ("us-gaap", "ResearchAndDevelopmentExpense"),
        ("us-gaap", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"),
    ],
    "operating_cash_flow": [
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivities"),
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
    ],
}
INSTANT_METRICS: dict[str, list[tuple[str, str]]] = {
    "assets": [("us-gaap", "Assets")],
    "liabilities": [("us-gaap", "Liabilities")],
    "equity": [
        ("us-gaap", "StockholdersEquity"),
        ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
    ],
    "cash": [
        ("us-gaap", "CashAndCashEquivalentsAtCarryingValue"),
        ("us-gaap", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"),
    ],
    # LongTermDebt (total, incl. current portion) is only a fallback for the noncurrent part.
    "lt_debt": [
        ("us-gaap", "LongTermDebtNoncurrent"),
        ("us-gaap", "LongTermDebtAndCapitalLeaseObligations"),
        ("us-gaap", "LongTermDebt"),
    ],
    "st_debt": [
        ("us-gaap", "DebtCurrent"),
        ("us-gaap", "ShortTermBorrowings"),
        ("us-gaap", "LongTermDebtCurrent"),
        ("us-gaap", "CommercialPaper"),
    ],
    # Cover-page count (dated after the period end) usually wins, as it's the latest instant.
    "shares_out": [("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding")],
}
METRICS = {**DURATION_METRICS, **INSTANT_METRICS}
PERIODIC_FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A", "10-KT", "10-KT/A", "20-F", "20-F/A", "40-F", "40-F/A"}
FACT_COLUMNS = ["metric", "taxonomy", "tag", "priority", "unit", "start", "end", "days", "val",
                "accn", "fy", "fp", "form", "filed"]
_EMPTY_FACTS = pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c in ("start", "end", "filed") else
                                          "float64" if c in ("val", "days", "priority") else object)
                             for c in FACT_COLUMNS})


def parse_company_facts(raw: dict) -> pd.DataFrame:
    """Flatten a companyfacts JSON into one row per (metric, tag, period, filing).

    Keeps only 10-K/10-Q-family filings and USD (or share) units. ``filed`` is the
    point-in-time key; ``start``/``end`` describe the period (``start`` is NaT for
    balance-sheet instants).
    """
    rows: list[dict] = []
    facts = raw.get("facts", {})
    for metric, candidates in METRICS.items():
        unit = "shares" if metric == "shares_out" else "USD"
        for prio, (tax, tag) in enumerate(candidates):
            entries = facts.get(tax, {}).get(tag, {}).get("units", {}).get(unit, [])
            for e in entries:
                if e.get("form") not in PERIODIC_FORMS:
                    continue
                rows.append({
                    "metric": metric, "taxonomy": tax, "tag": tag, "priority": prio, "unit": unit,
                    "start": e.get("start"), "end": e["end"], "val": e["val"], "accn": e["accn"],
                    "fy": e.get("fy"), "fp": e.get("fp"), "form": e["form"], "filed": e["filed"],
                })
    if not rows:
        return _EMPTY_FACTS.copy()
    df = pd.DataFrame(rows)
    for col in ("start", "end", "filed"):
        df[col] = pd.to_datetime(df[col])
    df["val"] = df["val"].astype(float)
    df["days"] = (df["end"] - df["start"]).dt.days
    # Same filing, same period, several candidate tags -> keep the best-priority tag.
    df = df.sort_values(["metric", "accn", "start", "end", "priority"])
    df = df.drop_duplicates(["metric", "accn", "start", "end"], keep="first")
    return df[FACT_COLUMNS].sort_values(["metric", "filed", "end"]).reset_index(drop=True)


def company_facts(
    ticker_or_cik: str | int, client: EdgarClient | None = None, max_age_days: float = 7
) -> pd.DataFrame:
    """Tidy facts for one company (cached raw JSON). Accepts a ticker or a CIK."""
    c = _client(client)
    if isinstance(ticker_or_cik, int | np.integer):
        cik = int(ticker_or_cik)
    else:
        m = ticker_to_cik([ticker_or_cik], c)
        if not m:
            raise KeyError(f"ticker {ticker_or_cik!r} not in SEC company_tickers.json")
        cik = next(iter(m.values()))
    try:
        path = c.cached(FACTS_URL.format(cik=cik), f"companyfacts/CIK{cik:010d}.json", max_age_days)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            return _EMPTY_FACTS.copy()  # no XBRL facts (e.g. some funds)
        raise
    return parse_company_facts(json.loads(path.read_text()))


# --------------------------------------------------------------------------------------
# Fundamentals: point-in-time snapshot
# --------------------------------------------------------------------------------------

MAX_STALE_DAYS = 456  # 15 months: a 10-K can arrive ~90 days after FY end, plus slack
_TOL = pd.Timedelta(days=10)  # 52/53-week fiscal calendars shift period ends by a few days
_YEAR = pd.Timedelta(days=364)
_ANNUAL = (340, 390)
_QUARTER = (75, 105)


def known_as_of(facts: pd.DataFrame, cutoff: DateLike) -> pd.DataFrame:
    """Facts as the market knew them at ``cutoff``: filed <= cutoff, latest filing per period."""
    f = facts[facts["filed"] <= _ts(cutoff)]
    f = f.sort_values(["metric", "start", "end", "filed", "priority"], ascending=[True, True, True, True, False])
    return f.drop_duplicates(["metric", "start", "end"], keep="last")


@dataclass(frozen=True)
class _Val:
    val: float
    end: pd.Timestamp
    filed: pd.Timestamp


def _near(d: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    return d[(d["end"] - end).abs() <= _TOL]


def _annual(d: pd.DataFrame) -> pd.DataFrame:
    return d[d["days"].between(*_ANNUAL)]


def _ttm_at(d: pd.DataFrame, end: pd.Timestamp) -> _Val | None:
    """Trailing-twelve-month value for the period ending ~``end``.

    1. An annual (10-K) value ending at ``end``; else
    2. latest FY + current YTD − prior-year YTD. That equals the sum of the last four
       quarters, and it works for cash-flow items that 10-Qs report only year-to-date.
    """
    near = _near(d, end)
    ann = _annual(near)
    if len(ann):
        r = ann.sort_values("filed").iloc[-1]
        return _Val(r["val"], r["end"], r["filed"])
    for _, ytd in near[near["days"] < _ANNUAL[0]].sort_values("days", ascending=False).iterrows():
        fy = _annual(_near(d, ytd["start"] - pd.Timedelta(days=1)))
        prior = _near(d, ytd["end"] - _YEAR)
        prior = prior[(prior["days"] - ytd["days"]).abs() <= 20]
        if len(fy) and len(prior):
            fy_r, pr_r = fy.sort_values("filed").iloc[-1], prior.sort_values("filed").iloc[-1]
            filed = max(fy_r["filed"], ytd["filed"], pr_r["filed"])
            return _Val(fy_r["val"] + ytd["val"] - pr_r["val"], ytd["end"], filed)
    return None


def _latest_quarter(d: pd.DataFrame, end: pd.Timestamp) -> float:
    """Discrete 3-month value ending ~``end`` (Q4 derived as FY − 9-month YTD)."""
    near = _near(d, end)
    q = near[near["days"].between(*_QUARTER)]
    if len(q):
        return float(q.sort_values("filed").iloc[-1]["val"])
    ann = _annual(near)
    if len(ann):
        a = ann.sort_values("filed").iloc[-1]
        nine = d[d["days"].between(255, 290) & ((d["start"] - a["start"]).abs() <= _TOL)]
        if len(nine):
            return float(a["val"] - nine.sort_values("filed").iloc[-1]["val"])
    return np.nan


def _growth(cur: float, prior: float) -> float:
    if pd.isna(cur) or pd.isna(prior) or prior == 0:
        return np.nan
    return (cur - prior) / abs(prior)


def snapshot(facts: pd.DataFrame, cutoff: DateLike, max_stale_days: int = MAX_STALE_DAYS) -> dict[str, object]:
    """One company's fundamentals as known at ``cutoff`` (filed <= cutoff). Flat dict.

    For balance-sheet items: ``<m>``, ``<m>_end``, ``<m>_filed``.
    For flow items: ``<m>_ttm``, ``<m>_ttm_end``, ``<m>_filed``, ``<m>_q`` (latest
    quarter), ``<m>_fy`` (latest annual), ``<m>_yoy`` (TTM vs TTM a year earlier).
    ``<m>_filed`` is the latest filing date behind the value, never after ``cutoff``.
    Values whose period ended more than ``max_stale_days`` before ``cutoff`` are NaN
    (a tag the company stopped using, or a company that stopped filing).
    """
    k = known_as_of(facts, cutoff)
    oldest = _ts(cutoff) - pd.Timedelta(days=max_stale_days)
    out: dict[str, object] = {}
    by_metric = {m: g for m, g in k.groupby("metric")}
    empty = facts.iloc[0:0]
    for m in INSTANT_METRICS:
        g = by_metric.get(m, empty)
        g = g[g["end"] >= oldest]
        if len(g):
            r = g.sort_values(["end", "filed"]).iloc[-1]
            out.update({m: r["val"], f"{m}_end": r["end"], f"{m}_filed": r["filed"]})
        else:
            out.update({m: np.nan, f"{m}_end": pd.NaT, f"{m}_filed": pd.NaT})
    for m in DURATION_METRICS:
        g = by_metric.get(m, empty)
        ttm = None
        fy_val = np.nan
        q_val = np.nan
        yoy = np.nan
        if len(g):
            ann = _annual(g).sort_values(["end", "filed"])
            if len(ann):
                fy_val = float(ann.iloc[-1]["val"])
            last_end = g["end"].max()
            ttm = _ttm_at(g, last_end)
            if ttm is None and len(ann):  # can't roll forward: fall back to the latest 10-K
                r = ann.iloc[-1]
                ttm = _Val(r["val"], r["end"], r["filed"])
            if ttm is not None:
                q_val = _latest_quarter(g, ttm.end)
                prior = _ttm_at(g, ttm.end - _YEAR)
                yoy = _growth(ttm.val, prior.val if prior else np.nan)
            if ttm is not None and ttm.end < oldest:
                ttm, q_val, fy_val, yoy = None, np.nan, np.nan, np.nan
        out.update({
            f"{m}_ttm": ttm.val if ttm else np.nan,
            f"{m}_ttm_end": ttm.end if ttm else pd.NaT,
            f"{m}_filed": ttm.filed if ttm else pd.NaT,
            f"{m}_q": q_val,
            f"{m}_fy": fy_val,
            f"{m}_yoy": yoy,
        })
    # Derived: gross profit fallback, then simple quality ratios.
    if (pd.isna(out["gross_profit_ttm"]) and pd.notna(out["revenue_ttm_end"])
            and out["revenue_ttm_end"] == out["cost_of_revenue_ttm_end"]):
        out["gross_profit_ttm"] = out["revenue_ttm"] - out["cost_of_revenue_ttm"]
        out["gross_profit_ttm_end"] = out["revenue_ttm_end"]
        out["gross_profit_filed"] = max(out["revenue_filed"], out["cost_of_revenue_filed"])
    assets = out["assets"]
    has_debt = pd.notna(out["lt_debt"]) or pd.notna(out["st_debt"])
    debt = float(np.nansum([out["lt_debt"], out["st_debt"]])) if has_debt else np.nan
    out["total_debt"] = debt
    out["gross_profitability"] = out["gross_profit_ttm"] / assets if assets else np.nan
    out["debt_to_assets"] = debt / assets if assets else np.nan
    filed_cols = [v for key, v in out.items() if key.endswith("_filed") and not pd.isna(v)]
    out["last_filed"] = max(filed_cols) if filed_cols else pd.NaT
    return out


def _cutoff(d: DateLike, lag_days: int) -> pd.Timestamp:
    return _ts(d) - pd.Timedelta(days=lag_days)


def fundamentals_as_of(
    tickers: Sequence[str],
    as_of: DateLike,
    *,
    lag_days: int = 1,
    client: EdgarClient | None = None,
    facts: dict[str, pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """Latest fundamentals per ticker using only filings dated <= ``as_of - lag_days``.

    Returns one row per ticker (index ``ticker``). Pass ``facts`` ({ticker: tidy facts})
    to skip the network, e.g. in tests or when you already loaded them.
    """
    cutoff = _cutoff(as_of, lag_days)
    facts = facts if facts is not None else load_facts(tickers, client)
    rows = []
    for t in tickers:
        f = facts.get(t)
        snap = snapshot(f if f is not None else _EMPTY_FACTS, cutoff)
        rows.append({"ticker": t, "as_of": _ts(as_of), "cutoff": cutoff, **snap})
    return pd.DataFrame(rows).set_index("ticker")


# Successor CIK -> predecessor CIKs whose history belongs to the same listed company
# (holding-company reorganizations, where the ticker moves to a new registrant). The
# current ticker map only knows the successor, so without this the history vanishes.
PREDECESSOR_CIKS: dict[int, tuple[int, ...]] = {
    2115436: (34088,),  # ExxonMobil Holdings Corp (2026) <- Exxon Mobil Corp
}


def cik_history(cik: int) -> list[int]:
    """``cik`` plus its known predecessors (oldest first)."""
    return [*PREDECESSOR_CIKS.get(cik, ()), cik]


def load_facts(
    tickers: Sequence[str], client: EdgarClient | None = None, ciks: dict[str, int | Sequence[int]] | None = None
) -> dict[str, pd.DataFrame]:
    """Tidy facts per ticker, merged across predecessor CIKs. Unknown tickers are skipped.

    ``ciks`` overrides the ticker map (e.g. for delisted companies: ``{"TWTR": 1418091}``).
    """
    c = _client(client)
    resolved: dict[str, list[int]] = {t: cik_history(k) for t, k in ticker_to_cik(tickers, c).items()}
    for t, k in (ciks or {}).items():
        resolved[t] = [int(k)] if isinstance(k, int | np.integer) else [int(x) for x in k]
    out = {}
    for t in tickers:
        if t in resolved:
            frames = [company_facts(k, c) for k in resolved[t]]
            out[t] = pd.concat([f for f in frames if len(f)] or [_EMPTY_FACTS], ignore_index=True)
    return out


def _has_stale(snap: dict[str, object], cutoff: pd.Timestamp, max_stale_days: int = MAX_STALE_DAYS) -> bool:
    """Does a snapshot taken at an earlier filing date hold a value that is stale as of ``cutoff``?
    If not, ``snapshot(f, cutoff)`` equals it (no filing in between, and nothing ages out)."""
    oldest = cutoff - pd.Timedelta(days=max_stale_days)
    return any(k.endswith("_end") and not pd.isna(v) and v < oldest for k, v in snap.items())


def fundamentals_panel(
    tickers: Sequence[str],
    dates: Iterable[DateLike],
    *,
    lag_days: int = 1,
    client: EdgarClient | None = None,
    facts: dict[str, pd.DataFrame] | None = None,
    memo: dict | None = None,
) -> pd.DataFrame:
    """Point-in-time fundamentals for every (date, ticker), e.g. month-ends × universe.

    Identical to calling :func:`fundamentals_as_of` per date, but much faster: a snapshot
    only changes when a new filing arrives, so we compute one per distinct filing date
    actually needed and reuse it. Index: (date, ticker).

    ``memo`` ({ticker: {filing date: snapshot}}) is an optional cache of snapshots that
    persists across calls (the live provider keeps it on disk). A snapshot at filing date
    ``ev`` depends only on facts filed ≤ ``ev``, so entries stay valid as later filings arrive.
    """
    dates = sorted({_ts(d) for d in dates})
    facts = facts if facts is not None else load_facts(tickers, client)
    frames = []
    for t in tickers:
        f = facts.get(t)
        if f is None or not len(f):
            continue
        events = np.array(sorted(f["filed"].unique()), dtype="datetime64[ns]")
        cache: dict[pd.Timestamp, dict] = memo.setdefault(t, {}) if memo is not None else {}
        rows = []
        for d in dates:
            cutoff = _cutoff(d, lag_days)
            i = np.searchsorted(events, np.datetime64(cutoff), side="right") - 1
            if i < 0:
                continue  # nothing filed yet
            ev = pd.Timestamp(events[i])
            if ev not in cache:
                cache[ev] = snapshot(f, ev)
            snap = cache[ev]
            if _has_stale(snap, cutoff):   # staleness runs from the cutoff, not the last filing
                snap = snapshot(f, cutoff)
            rows.append({"date": d, "ticker": t, "cutoff": cutoff, **snap})
        if rows:
            frames.append(pd.DataFrame(rows))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).set_index(["date", "ticker"]).sort_index()


# --------------------------------------------------------------------------------------
# Insider trades (Forms 4 via SEC Insider Transactions Data Sets)
# --------------------------------------------------------------------------------------

INSIDER_COLUMNS = [
    "accession", "filing_date", "form", "issuer_cik", "issuer_name", "issuer_ticker",
    "owner_cik", "owner_name", "n_owners", "relationship", "title",
    "is_officer", "is_director", "is_ten_pct_owner", "is_other", "is_ceo", "is_cfo",
    "security_title", "trans_date", "code", "shares", "price", "value", "acq_disp",
    "shares_after", "direct_indirect", "aff10b5one", "plan_10b5_1",
]
_PLAN_RE = re.compile(r"10b-?5-?1|10b5\s*-\s*1|10b5\s+1|rule\s+10b5", re.IGNORECASE)
_NOT_PLAN_RE = re.compile(r"\bnot\b[^.]{0,60}10b-?5|\bno\b[^.]{0,30}10b-?5", re.IGNORECASE)
_TRANS_FN_COLS = ["SECURITY_TITLE_FN", "TRANS_DATE_FN", "DEEMED_EXECUTION_DATE_FN", "EQUITY_SWAP_TRANS_CD_FN",
                  "TRANS_TIMELINESS_FN", "TRANS_SHARES_FN", "TRANS_PRICEPERSHARE_FN", "TRANS_ACQUIRED_DISP_CD_FN"]
_CEO_RE = re.compile(r"\bCEO\b|chief\s+executive|\bco-?ceo\b", re.IGNORECASE)
_CFO_RE = re.compile(r"\bCFO\b|chief\s+financial", re.IGNORECASE)
_Q_RE = re.compile(r"(\d{4}q[1-4])_form345\.zip")


def _read_tsv(src: zipfile.ZipFile | Path, name: str, usecols: list[str]) -> pd.DataFrame:
    kw = dict(sep="\t", dtype=str, quoting=3, keep_default_na=False, na_values=[""],
              encoding="utf-8", encoding_errors="replace", on_bad_lines="skip")
    if isinstance(src, zipfile.ZipFile):
        with src.open(name) as fh:
            df = pd.read_csv(fh, **kw)
    else:
        df = pd.read_csv(src / name, **kw)
    for c in usecols:  # older quarters lack newer columns (e.g. AFF10B5ONE before 2023)
        if c not in df.columns:
            df[c] = np.nan
    return df[usecols]


def _bool(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().str.lower().isin({"1", "true", "y", "yes"})


def parse_form345(source: Path | str | bytes, codes: Sequence[str] = ("P", "S")) -> pd.DataFrame:
    """Parse one quarterly Form 3/4/5 data set (a zip path, zip bytes, or a directory of TSVs).

    Returns Form 4 / 4-A non-derivative transactions with the given codes ("P" = open-
    market purchase, "S" = open-market sale), one row per transaction, attributed to the
    filing's primary reporting owner (an officer/director if one is on the filing).
    """
    zf: zipfile.ZipFile | None = None
    if isinstance(source, bytes):
        zf = zipfile.ZipFile(io.BytesIO(source))
        src: zipfile.ZipFile | Path = zf
    elif Path(source).is_dir():
        src = Path(source)
    else:
        zf = zipfile.ZipFile(source)
        src = zf
    try:
        sub = _read_tsv(src, "SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK",
                                                "ISSUERNAME", "ISSUERTRADINGSYMBOL", "REMARKS", "AFF10B5ONE"])
        sub = sub[sub["DOCUMENT_TYPE"].isin(["4", "4/A"])]
        tr = _read_tsv(src, "NONDERIV_TRANS.tsv", [
            "ACCESSION_NUMBER", "SECURITY_TITLE", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
            "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD", "SHRS_OWND_FOLWNG_TRANS", "DIRECT_INDIRECT_OWNERSHIP",
            *_TRANS_FN_COLS])
        tr = tr[tr["TRANS_CODE"].isin(list(codes)) & tr["ACCESSION_NUMBER"].isin(sub["ACCESSION_NUMBER"])]
        accns = set(tr["ACCESSION_NUMBER"])
        own = _read_tsv(src, "REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNERNAME",
                                                    "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"])
        own = own[own["ACCESSION_NUMBER"].isin(accns)]
        fn = _read_tsv(src, "FOOTNOTES.tsv", ["ACCESSION_NUMBER", "FOOTNOTE_ID", "FOOTNOTE_TXT"])
        fn = fn[fn["ACCESSION_NUMBER"].isin(accns)]
    finally:
        if zf is not None:
            zf.close()

    if tr.empty:
        return pd.DataFrame(columns=INSIDER_COLUMNS)

    # Owners: pick a primary owner per filing (officer/director first), keep the count.
    rel = own["RPTOWNER_RELATIONSHIP"].fillna("")
    own = own.assign(
        _rank=np.where(rel.str.contains("Officer|Director"), 0, 1),
        is_officer=rel.str.contains("Officer"),
        is_director=rel.str.contains("Director"),
        is_ten_pct_owner=rel.str.contains("TenPercentOwner"),
        is_other=rel.str.contains("Other"),
    )
    n_owners = own.groupby("ACCESSION_NUMBER").size().rename("n_owners")
    prim = own.sort_values(["ACCESSION_NUMBER", "_rank"]).drop_duplicates("ACCESSION_NUMBER")
    prim = prim.join(n_owners, on="ACCESSION_NUMBER")

    # 10b5-1 footnotes, linked to the transactions that cite them (not the whole filing,
    # which often mixes planned sales with discretionary buys).
    txt = fn["FOOTNOTE_TXT"].fillna("")
    is_plan = txt.str.contains(_PLAN_RE) & ~txt.str.contains(_NOT_PLAN_RE)
    plan_ids = set(zip(fn.loc[is_plan, "ACCESSION_NUMBER"], fn.loc[is_plan, "FOOTNOTE_ID"], strict=True))
    fn_ids = tr[_TRANS_FN_COLS].fillna("").agg(",".join, axis=1)
    tr = tr.assign(_plan_fn=[
        any((a, f.strip()) in plan_ids for f in ids.split(",") if f.strip())
        for a, ids in zip(tr["ACCESSION_NUMBER"], fn_ids, strict=True)
    ])

    df = tr.merge(sub, on="ACCESSION_NUMBER", how="inner").merge(prim, on="ACCESSION_NUMBER", how="left")
    title = df["RPTOWNER_TITLE"].fillna("")
    out = pd.DataFrame({
        "accession": df["ACCESSION_NUMBER"],
        "filing_date": pd.to_datetime(df["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
        "form": df["DOCUMENT_TYPE"],
        "issuer_cik": pd.to_numeric(df["ISSUERCIK"], errors="coerce").astype("Int64"),
        "issuer_name": df["ISSUERNAME"],
        "issuer_ticker": df["ISSUERTRADINGSYMBOL"].fillna("").str.upper().str.strip(),
        "owner_cik": pd.to_numeric(df["RPTOWNERCIK"], errors="coerce").astype("Int64"),
        "owner_name": df["RPTOWNERNAME"],
        "n_owners": df["n_owners"].fillna(1).astype(int),
        "relationship": df["RPTOWNER_RELATIONSHIP"],
        "title": df["RPTOWNER_TITLE"],
        "is_officer": df["is_officer"].fillna(False).astype(bool),
        "is_director": df["is_director"].fillna(False).astype(bool),
        "is_ten_pct_owner": df["is_ten_pct_owner"].fillna(False).astype(bool),
        "is_other": df["is_other"].fillna(False).astype(bool),
        "is_ceo": title.str.contains(_CEO_RE),
        "is_cfo": title.str.contains(_CFO_RE),
        "security_title": df["SECURITY_TITLE"],
        "trans_date": pd.to_datetime(df["TRANS_DATE"], format="%d-%b-%Y", errors="coerce"),
        "code": df["TRANS_CODE"],
        "shares": pd.to_numeric(df["TRANS_SHARES"], errors="coerce"),
        "price": pd.to_numeric(df["TRANS_PRICEPERSHARE"], errors="coerce"),
        "acq_disp": df["TRANS_ACQUIRED_DISP_CD"],
        "shares_after": pd.to_numeric(df["SHRS_OWND_FOLWNG_TRANS"], errors="coerce"),
        "direct_indirect": df["DIRECT_INDIRECT_OWNERSHIP"],
        "aff10b5one": df["AFF10B5ONE"],
    })
    out["value"] = out["shares"] * out["price"]
    out["plan_10b5_1"] = (
        _bool(df["AFF10B5ONE"])
        | df["_plan_fn"].astype(bool)
        | (df["REMARKS"].fillna("").str.contains(_PLAN_RE) & ~df["REMARKS"].fillna("").str.contains(_NOT_PLAN_RE))
    )
    return out[INSIDER_COLUMNS].reset_index(drop=True)


def insider_quarters(client: EdgarClient | None = None, max_age_days: float = 7) -> dict[str, str]:
    """Available quarterly data sets {"2024q1": url}, scraped from SEC's listing page."""
    c = _client(client)
    html = c.cached(INSIDER_PAGE_URL, "insider/listing.html", max_age_days).read_text(errors="replace")
    out: dict[str, str] = {}
    for href in re.findall(r'href="([^"]*_form345\.zip)"', html):
        q = _Q_RE.search(href)
        if q:
            out[q.group(1)] = href if href.startswith("http") else "https://www.sec.gov" + href
    return dict(sorted(out.items()))


def load_insider_quarter(
    quarter: str, client: EdgarClient | None = None, url: str | None = None, keep_raw: bool = False
) -> pd.DataFrame:
    """P/S trades for one quarter ("2024q1"), cached as a small pickle. Raw zip deleted unless keep_raw."""
    c = _client(client)
    pkl = c.cache_dir / "insider" / f"{quarter}.pkl"
    if pkl.exists():
        return pd.read_pickle(pkl)
    zpath = c.cached(url or INSIDER_ZIP_URL.format(q=quarter), f"insider/raw/{quarter}_form345.zip")
    df = parse_form345(zpath)
    pkl.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(pkl)
    if not keep_raw:
        zpath.unlink(missing_ok=True)
    return df


def flag_routine(trades: pd.DataFrame) -> pd.DataFrame:
    """Add ``routine``: the insider made the same kind of trade (code) in the same calendar
    month in each of the 3 prior years (Cohen, Malloy & Pomorski 2012). Uses only earlier
    trades, so it's point-in-time, but it needs 3 years of history loaded before a trade
    to be able to flag it.
    """
    t = trades.copy()
    ym = t["trans_date"].dt.year * 12 + t["trans_date"].dt.month - 1
    keys = set(zip(t["owner_cik"], t["issuer_cik"], t["code"], ym, strict=True))
    t["routine"] = [
        all((o, i, c, m - 12 * k) in keys for k in (1, 2, 3))
        for o, i, c, m in zip(t["owner_cik"], t["issuer_cik"], t["code"], ym, strict=True)
    ]
    return t


def load_insider_trades(
    start_year: int = 2015, end_year: int | None = None, client: EdgarClient | None = None,
    keep_raw: bool = False,
) -> pd.DataFrame:
    """All Form 4 open-market purchases and sales (P/S) from ``start_year`` on, cached.

    De-duplicates amendments: the same trade (owner, issuer, date, code, shares, price)
    reported again in a 4/A keeps only its earliest filing date. Adds ``routine``.
    """
    c = _client(client)
    qs = insider_quarters(c)
    frames = [load_insider_quarter(q, c, url, keep_raw) for q, url in qs.items()
              if int(q[:4]) >= start_year and (end_year is None or int(q[:4]) <= end_year)]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=INSIDER_COLUMNS)
    df = df.sort_values(["filing_date", "accession"])
    df = df.drop_duplicates(["issuer_cik", "owner_cik", "trans_date", "code", "shares", "price"], keep="first")
    return flag_routine(df).reset_index(drop=True)


def insider_purchases(
    tickers: Sequence[str],
    start: DateLike,
    end: DateLike,
    *,
    codes: Sequence[str] = ("P",),
    trades: pd.DataFrame | None = None,
    client: EdgarClient | None = None,
) -> pd.DataFrame:
    """Open-market insider trades (default purchases only) for ``tickers`` with
    ``start <= filing_date <= end``. Matched on issuer CIK (robust to ticker changes),
    falling back to the ticker as reported on the filing. Adds a ``ticker`` column.
    """
    c = client
    if trades is None:
        c = _client(client)
        trades = load_insider_trades(start_year=min(2015, _ts(start).year), client=c)
    try:
        ciks = {t: cik_history(k) for t, k in ticker_to_cik(tickers, c).items()} if c is not None else {}
    except requests.RequestException:
        ciks = {}
    t = trades[trades["code"].isin(list(codes))
               & trades["filing_date"].between(_ts(start), _ts(end))]
    frames = []
    for tk in tickers:
        if tk in ciks:
            sel = t[t["issuer_cik"].isin(ciks[tk])]
        else:
            sel = t[t["issuer_ticker"] == normalize_ticker(tk).replace("-", ".")]
            if sel.empty:
                sel = t[t["issuer_ticker"] == normalize_ticker(tk)]
        frames.append(sel.assign(ticker=tk))
    cols = ["ticker", *INSIDER_COLUMNS, *(["routine"] if "routine" in trades.columns else [])]
    if not frames:
        return pd.DataFrame(columns=cols)
    return pd.concat(frames, ignore_index=True)[cols].sort_values(["ticker", "filing_date"]).reset_index(drop=True)


def insider_buy_signal(
    purchases: pd.DataFrame,
    dates: Iterable[DateLike],
    tickers: Sequence[str] | None = None,
    *,
    window_days: int = 90,
    cluster_days: int = 30,
    min_cluster: int = 2,
    exclude_10b5_1: bool = True,
    exclude_routine: bool = False,
    lag_days: int = 1,
) -> pd.DataFrame:
    """Insider-buying features per (date, ticker), from filings dated <= date − lag_days.

    * ``n_insiders``: distinct insiders with open-market purchases filed in the trailing
      ``window_days``.
    * ``buy_value``: dollar value of those purchases.
    * ``cluster_buy``: at least ``min_cluster`` distinct insiders filed purchases in the
      trailing ``cluster_days``.
    * ``ceo_cfo_buy``: a CEO or CFO is among the trailing-window buyers.

    ``purchases`` is the output of :func:`insider_purchases` (needs a ``ticker`` column).
    Windows use the **filing** date, since that's when the market learned of the trade.
    """
    p = purchases[purchases["code"] == "P"] if "code" in purchases.columns else purchases
    if exclude_10b5_1 and "plan_10b5_1" in p.columns:
        p = p[~p["plan_10b5_1"].astype(bool)]
    if exclude_routine and "routine" in p.columns:
        p = p[~p["routine"].astype(bool)]
    tickers = list(tickers) if tickers is not None else sorted(p["ticker"].unique())
    groups = {tk: g for tk, g in p.groupby("ticker")}
    rows = []
    for d in sorted({_ts(x) for x in dates}):
        cutoff = _cutoff(d, lag_days)
        for tk in tickers:
            g = groups.get(tk)
            if g is None:
                rows.append({"date": d, "ticker": tk, "n_insiders": 0, "buy_value": 0.0,
                             "cluster_buy": False, "ceo_cfo_buy": False})
                continue
            fd = g["filing_date"]
            w = g[(fd <= cutoff) & (fd > cutoff - pd.Timedelta(days=window_days))]
            cl = g[(fd <= cutoff) & (fd > cutoff - pd.Timedelta(days=cluster_days))]
            rows.append({
                "date": d, "ticker": tk,
                "n_insiders": int(w["owner_cik"].nunique()),
                "buy_value": float(w["value"].sum(min_count=1)) if len(w) else 0.0,
                "cluster_buy": bool(cl["owner_cik"].nunique() >= min_cluster),
                "ceo_cfo_buy": bool((w["is_ceo"] | w["is_cfo"]).any()) if len(w) else False,
            })
    return pd.DataFrame(rows).set_index(["date", "ticker"])
