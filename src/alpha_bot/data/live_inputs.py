"""Live fundamentals provider for the paper engine (``--fundamentals``).

    python -m alpha_bot.execution.live --strategy quality_core \\
        --fundamentals alpha_bot.data.live_inputs:live_fundamentals

:func:`live_fundamentals` returns what ``data/stock_inputs.py`` builds for the backtests,
``{"signals": {name: month-end × symbol DataFrame}, "meta": {...}}``, with the same
definitions, computed by the same functions:

* ``gross_profitability``, ``accruals``, ``net_issuance`` (split-adjusted with raw vs adjusted
  prices): :func:`stock_inputs.fundamental_signal_panels` on an :func:`edgar.fundamentals_panel`
  over consecutive month-ends, so the 12-month lags are "as known 12 months ago".
* ``sue``: :func:`stock_inputs.sue_events` / :func:`stock_inputs.sue_panel`.
* ``insider``: :func:`stock_inputs.insider_panel` on Form 4 trades from a pluggable source.
* Extra panels for strategies that need them (STMOM turnover): ``shares_out`` (latest known
  count, as reported) and ``shares_out_split_adj`` (that count × the split ratio between its
  share-count date and the row date, i.e. on the row date's share basis).
* ``meta``: ``cik_map``, ``sic`` and ``financial`` (SIC 6000–6999, current SIC), plus
  freshness and timing information.

Rows are the month-end sessions ≤ ``asof`` covering the strategy's price panel (≥ 17), each
computed point-in-time from filings dated ≤ row − 1 day, exactly like the backtest. The
strategies read the latest row ≤ t and forward-fill, so a month-end's row is what trades.

**Incremental and cached** under ``data/cache/live/edgar/`` (persisted by ``actions/cache``):

* ``facts/CIK*.pkl.gz``: tidy XBRL facts per CIK (≈ 50 KB each; the raw companyfacts JSON,
  ~3 MB each, is never stored). A CIK is re-fetched only when it is new to us, or when the
  EDGAR **daily index** (``master.YYYYMMDD.idx``, one file per day since the last scan) lists
  a 10-K/10-Q-family filing for it dated on or after our last fetch.
* ``memo/CIK*.pkl.gz``: snapshots and SUE events per filing date. Each depends only on facts
  filed ≤ its date, so only new filings cost compute.
* ``sic.json``, ``company_tickers.json``, ``insider/*.pkl`` (slim quarterly Form 4 sets),
  ``state.json`` (fetch dates, index scan pointer, pending re-fetches).
* ``results/*.pkl``: the finished output per (latest month-end, symbols). Every run after the
  first one of a month is a cache hit: nothing is fetched or computed.

Insider trades: the bulk quarterly data sets lag by up to a quarter. Trades filed after the
last published quarter come from a pluggable live source: by default
``form4_live.load_recent_insider_trades`` (daily Form 4 feed, universe issuers only, cache in
``insider_live/``; result-cache hits top up the last 7 days). Override with
``insider_source=`` or env ``ALPHA_BOT_INSIDER_SOURCE=module:function``: ``fn(start, end) ->
DataFrame`` with at least the columns in :data:`INSIDER_MIN_COLUMNS`. If nothing covers asof,
``meta["insider_coverage"]`` says where coverage ends and ``meta["warnings"]`` flags it.

SEC access: User-Agent from ``edgar.USER_AGENT``, ≤ 5 requests/s across all threads.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib
import io
import json
import math
import os
import pickle
import re
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pandas as pd
import requests

from alpha_bot.data import edgar
from alpha_bot.data import stock_inputs as si
from alpha_bot.data.universe import month_end_sessions

VERSION = 1
DEFAULT_CACHE = Path(os.environ.get("ALPHA_BOT_LIVE_EDGAR_CACHE", "data/cache/live/edgar"))
ROW_MONTHS = 18                 # output rows (covers the engine's 320-session price panel + 1)
LAG_MONTHS = 12                 # accruals / issuance read the row 12 month-ends earlier
SUE_SINCE_DAYS = 400            # older SUE events can't pass sue_panel's 200-day age limit
INSIDER_WINDOW_DAYS = 90
INSIDER_DEDUPE_BUFFER_DAYS = 180   # earlier quarters loaded so 4/A duplicates dedupe as in the backtest
CIK_SPAN_DAYS = 365             # Form 4 issuer-CIK lookup window for current tickers
INDEX_URL = "https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/"
MAX_INDEX_GAP_DAYS = 100        # older scan pointer → re-fetch everything instead
NEW_QUARTER_GRACE_DAYS = 5      # calendar days into a quarter in which its index directory may not exist yet
MAX_FAILED_FORM4 = 5            # more unread Form 4 filings than this: the insider counts are not final (not cached)
SIC_MAX_AGE_DAYS = 180
REFERENCE_SYMBOL = "SPY"        # its bars give the trading calendar before the engine's calendar
INSIDER_SLIM = ["accession", "filing_date", "issuer_cik", "issuer_ticker", "owner_cik", "code",
                "plan_10b5_1", "trans_date", "shares", "price"]
INSIDER_MIN_COLUMNS = INSIDER_SLIM
LIVE_INSIDER_FUNCS = ("insider_trades", "live_insider_trades", "load_trades", "recent_trades")
ROUTINE_HISTORY_MONTHS = 37     # CMP routine flag: same month in each of the 3 prior years (+1 month slack)
STATE_SAVE_EVERY = 100          # refresh: persist fetch markers this often (a killed cold run keeps its progress)
ACTIVIST_WINDOW_DAYS = 60       # SM-1 13D flag window (strategies/smallmid.py)
LIVE_13D_ROWS = 3               # month-end rows whose 13D window a cold start covers (only the last one trades)


# ====================================================================== I/O helpers
class Fetcher(Protocol):
    def get(self, url: str) -> bytes | None:
        """Body of `url`, or None on 404."""
        ...

    def map(self, fn: Callable, items: Iterable) -> list:
        ...


class SecFetcher:
    """Thread-safe SEC client: User-Agent, ≤ `max_rps` request starts per second across all
    threads, retries on 429/5xx/network errors, `None` on 404."""

    def __init__(self, user_agent: str = edgar.USER_AGENT, max_rps: float = 5.0, workers: int = 5,
                 retries: int = 4) -> None:
        self.user_agent = user_agent
        self.interval = 1.0 / max_rps
        self.workers = workers
        self.retries = retries
        self._lock = threading.Lock()
        self._next = 0.0
        self._local = threading.local()
        self.requests = 0
        self.bytes = 0

    def _session(self) -> requests.Session:
        s = getattr(self._local, "s", None)
        if s is None:
            s = requests.Session()
            s.headers.update({"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"})
            self._local.s = s
        return s

    def _slot(self) -> None:
        with self._lock:
            now = time.monotonic()
            at = max(now, self._next)
            self._next = at + self.interval
        if at > now:
            time.sleep(at - now)

    def get(self, url: str) -> bytes | None:
        for attempt in range(self.retries + 1):
            self._slot()
            try:
                r = self._session().get(url, timeout=120)
            except requests.RequestException:
                if attempt >= self.retries:
                    raise
                time.sleep(2.0 * (attempt + 1))
                continue
            with self._lock:
                self.requests += 1
                self.bytes += len(r.content)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
            if r.status_code in (403, 429, 500, 502, 503, 504) and attempt < self.retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            r.raise_for_status()
        raise RuntimeError(f"unreachable: {url}")

    def map(self, fn: Callable, items: Iterable) -> list:
        items = list(items)
        if len(items) <= 1 or self.workers <= 1:
            return [fn(x) for x in items]
        with ThreadPoolExecutor(self.workers) as ex:
            return list(ex.map(fn, items))


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def _dump(path: Path, obj: Any) -> None:
    _atomic_write(path, gzip.compress(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL), compresslevel=6))


def _load(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return pickle.loads(gzip.decompress(path.read_bytes()))
    except Exception:  # noqa: BLE001 - a corrupt cache file is just a cache miss
        return default


def _day(x) -> pd.Timestamp:
    t = pd.Timestamp(x)
    return (t.tz_localize(None) if t.tzinfo else t).normalize()


# ====================================================================== EDGAR store
class EdgarStore:
    """Incremental on-disk store of tidy XBRL facts, SIC codes and per-filing memo."""

    def __init__(self, root: Path | str = DEFAULT_CACHE, fetcher: Fetcher | None = None,
                 log: Callable[[str], None] | None = print) -> None:
        self.root = Path(os.path.expanduser(str(root)))
        self.root.mkdir(parents=True, exist_ok=True)
        self.fetcher = fetcher or SecFetcher()
        self.log = log or (lambda _m: None)
        self._state_lock = threading.Lock()
        self.state = self._read_state()

    # ---------------------------------------------------------------- state
    def _read_state(self) -> dict:
        p = self.root / "state.json"
        st = json.loads(p.read_text()) if p.exists() else {}
        if st.get("version") != VERSION:
            st = {"version": VERSION}
        for k in ("fetched", "max_filed", "dirty", "no_facts"):
            st.setdefault(k, {})
        st.setdefault("index_through", None)
        return st

    def save_state(self) -> None:
        with self._state_lock:
            _atomic_write(self.root / "state.json", json.dumps(self.state, indent=0, sort_keys=True).encode())

    def _facts_path(self, cik: int) -> Path:
        return self.root / "facts" / f"CIK{int(cik):010d}.pkl.gz"

    def _shares_path(self, cik: int) -> Path:
        return self.root / "facts" / f"CIK{int(cik):010d}.shares.pkl.gz"

    def _memo_path(self, cik: int) -> Path:
        return self.root / "memo" / f"CIK{int(cik):010d}.pkl.gz"

    def fetched(self, cik: int) -> str | None:
        k = str(int(cik))
        if k in self.state["fetched"] and self._facts_path(cik).exists() and self._shares_path(cik).exists():
            return self.state["fetched"][k]
        if k in self.state["no_facts"]:
            return self.state["no_facts"][k]
        return None

    # ---------------------------------------------------------------- ticker map
    def ticker_map(self, max_age_days: float = 7, refresh: bool = True) -> pd.DataFrame:
        p = self.root / "company_tickers.json"
        if refresh and (not p.exists() or time.time() - p.stat().st_mtime > max_age_days * 86400):
            b = self.fetcher.get(edgar.TICKERS_URL)
            if b:
                _atomic_write(p, b)
        if not p.exists():
            raise RuntimeError("SEC ticker map unavailable (no cache, refresh disabled or failed)")
        return edgar.parse_ticker_map(json.loads(p.read_text()))

    # ---------------------------------------------------------------- daily index
    def scan_daily_index(self, today: date) -> dict[int, str]:
        """CIK → latest filing date of a 10-K/10-Q-family form in the daily indexes after
        the scan pointer (exclusive) through `today` − 1. Advances the pointer."""
        last = self.state.get("index_through")
        end = pd.Timestamp(today) - pd.Timedelta(days=1)
        if last is None:
            return {}
        start = pd.Timestamp(last) + pd.Timedelta(days=1)
        if start > end:
            return {}
        quarters = sorted({(d.year, (d.month - 1) // 3 + 1) for d in pd.date_range(start, end, freq="D")})
        files: list[tuple[pd.Timestamp, str]] = []
        for y, q in quarters:
            try:
                b = self.fetcher.get(INDEX_URL.format(y=y, q=q) + "index.json")
            except requests.HTTPError as e:
                # SEC answers 403 for a directory it hasn't created: a new quarter has none until its first business
                # day's index is posted (Mon 2027-01-04 08:00 ET asks for 2027/QTR1). Only for a quarter this young;
                # any other refusal still stops the build. The pointer stays on the last file read: nothing is missed.
                young = (end - pd.Timestamp(year=y, month=3 * q - 2, day=1)).days < NEW_QUARTER_GRACE_DAYS
                if not young or e.response is None or e.response.status_code not in (403, 404):
                    raise
                self.log(f"[live-inputs] daily index {y}/QTR{q}: not there yet (HTTP {e.response.status_code})")
                continue
            if b is None:
                continue
            for it in json.loads(b).get("directory", {}).get("item", []):
                n = it.get("name", "")
                if n.startswith("master.") and n.endswith(".idx"):
                    d = pd.Timestamp(n.split(".")[1])
                    if start <= d <= end:
                        files.append((d, INDEX_URL.format(y=y, q=q) + n))
        out: dict[int, str] = {}
        done = sorted(files)

        def one(item):
            return item[0], self.fetcher.get(item[1])

        newest = None
        for d, body in self.fetcher.map(one, done):
            if body is None:
                break
            for k, v in parse_master_index(body).items():
                out[k] = max(out.get(k, v), v)
            newest = d
        if newest is not None:
            self.state["index_through"] = str(newest.date())
        self.log(f"[live-inputs] daily index: {len(done)} files {start.date()}→{end.date()}, "
                 f"{len(out)} CIKs with periodic filings")
        return out

    # ---------------------------------------------------------------- facts
    def refresh(self, ciks: Iterable[int], today: date, allow_network: bool = True) -> dict:
        """Make the cached facts of `ciks` current. Returns stats."""
        ciks = sorted({int(k) for k in ciks})
        st = self.state
        stats = {"index_ciks": 0, "fetched": 0, "new": 0, "dirty": 0, "failed": []}
        if not allow_network:
            return stats
        last = st.get("index_through")
        if last is not None and (pd.Timestamp(today) - pd.Timestamp(last)).days > MAX_INDEX_GAP_DAYS:
            self.log(f"[live-inputs] index pointer {last} too old: re-fetching all facts")
            st["fetched"], st["no_facts"], st["index_through"] = {}, {}, None
        seen = self.scan_daily_index(today)
        stats["index_ciks"] = len(seen)
        for k, d in seen.items():
            f = self.fetched(k)
            if f is not None and d >= f:
                st["dirty"][str(k)] = max(st["dirty"].get(str(k), d), d)
        todo, new = [], 0
        for k in ciks:
            f = self.fetched(k)
            if f is None:
                todo.append(k)
                new += 1
            elif str(k) in st["dirty"]:
                todo.append(k)
            elif str(k) in st["no_facts"] and (pd.Timestamp(today) - pd.Timestamp(f)).days > 30:
                todo.append(k)
        stats["new"], stats["dirty"] = new, len(todo) - new
        if todo:
            self.log(f"[live-inputs] fetching companyfacts for {len(todo)} CIKs ({new} new)")
        t0 = time.monotonic()
        done = [0]

        def fetch(k: int) -> str:
            r = self._fetch_facts(k, today)
            with self._state_lock:
                done[0] += 1
                due = done[0] % STATE_SAVE_EVERY == 0
            if due:
                self.save_state()
            return r

        res = self.fetcher.map(fetch, todo)
        stats["fetched"] = sum(1 for r in res if r == "ok" or r == "none")
        stats["failed"] = [k for k, r in zip(todo, res, strict=True) if r not in ("ok", "none")]
        stats["fetch_s"] = round(time.monotonic() - t0, 1)
        if st.get("index_through") is None:
            st["index_through"] = str((pd.Timestamp(today) - pd.Timedelta(days=1)).date())
        self.save_state()
        return stats

    def _fetch_facts(self, cik: int, today: date) -> str:
        k = str(int(cik))
        try:
            b = self.fetcher.get(edgar.FACTS_URL.format(cik=int(cik)))
        except Exception as e:  # noqa: BLE001 - keep the old copy, retry next run
            self.log(f"[live-inputs] companyfacts CIK {cik}: {type(e).__name__}: {e}")
            return "error"
        st = self.state
        if b is None:
            with self._state_lock:
                st["no_facts"][k] = str(today)
                st["dirty"].pop(k, None)
            return "none"
        from alpha_bot.strategies.round2 import share_events  # STMOM's share-count rule

        raw = json.loads(b)
        f = edgar.parse_company_facts(raw)
        _dump(self._shares_path(cik), share_events([raw]))
        _dump(self._facts_path(cik), f)
        mx = str(f["filed"].max().date()) if len(f) else None
        with self._state_lock:
            st["fetched"][k] = str(today)
            st["no_facts"].pop(k, None)
            d = st["dirty"].get(k)
            if d is None or (mx is not None and mx >= d):
                st["dirty"].pop(k, None)     # else the facts API hasn't caught up: retry next run
            st["max_filed"][k] = mx
        return "ok"

    def facts(self, cik: int) -> pd.DataFrame:
        """Tidy facts for a company, merged across predecessor CIKs (like `load_cik_facts`)."""
        return load_facts(self.root, cik)

    def share_events(self, cik: int) -> pd.DataFrame:
        """`round2.share_events` over the CIK and its predecessors (computed at fetch time from
        the raw companyfacts JSON, per CIK; concatenating per-CIK results is the same thing,
        since the rule works per filing accession)."""
        frames = [_load(self._shares_path(k)) for k in edgar.cik_history(int(cik))]
        frames = [f for f in frames if f is not None and len(f)]
        if not frames:
            return pd.DataFrame(columns=["filed", "end", "val", "tag"])
        return pd.concat(frames).sort_values(["filed", "end"]).reset_index(drop=True)

    def components(self, cik: int) -> dict[str, str | None]:
        """Fetch date of each CIK whose facts make up this company (the memo's signature)."""
        return {str(k): self.state["fetched"].get(str(k)) for k in edgar.cik_history(int(cik))}

    # ---------------------------------------------------------------- SIC
    def sic(self, ciks: Iterable[int], today: date, allow_network: bool = True) -> dict[int, int | None]:
        p = self.root / "sic.json"
        cache = json.loads(p.read_text()) if p.exists() else {}
        ciks = sorted({int(k) for k in ciks})
        stale = [k for k in ciks if str(k) not in cache
                 or (pd.Timestamp(today) - pd.Timestamp(cache[str(k)][1])).days > SIC_MAX_AGE_DAYS]
        if stale and allow_network:
            self.log(f"[live-inputs] SIC: fetching {len(stale)} submissions records")

            def one(k):
                try:
                    b = self.fetcher.get(si.SUBMISSIONS_URL.format(cik=k))
                except Exception:  # noqa: BLE001 - unknown industry, retried next run
                    return k, None, False
                if b is None:
                    return k, None, True
                s = json.loads(b).get("sic")
                return k, (int(s) if s not in (None, "") else None), True

            for k, s, ok in self.fetcher.map(one, stale):
                if ok:
                    cache[str(k)] = [s, str(today)]
            _atomic_write(p, json.dumps(cache, sort_keys=True).encode())
        return {k: (cache[str(k)][0] if str(k) in cache else None) for k in ciks}

    # ---------------------------------------------------------------- insider (bulk)
    def insider_listing(self, allow_network: bool = True, max_age_days: float = 3) -> dict[str, str]:
        """Published quarterly Form 3/4/5 data sets {"2026q3": url} (SEC listing page, cached)."""
        p = self.root / "insider" / "listing.html"
        if allow_network and (not p.exists() or time.time() - p.stat().st_mtime > max_age_days * 86400):
            try:
                b = self.fetcher.get(edgar.INSIDER_PAGE_URL)
                if b:
                    _atomic_write(p, b)
            except Exception as e:  # noqa: BLE001 - use the cached listing
                self.log(f"[live-inputs] insider listing unavailable: {type(e).__name__}: {e}")
        if not p.exists():
            return {}
        out: dict[str, str] = {}
        for href in re.findall(r'href="([^"]*_form345\.zip)"', p.read_text(errors="replace")):
            q = re.search(r"(\d{4}q[1-4])_form345\.zip", href)
            if q:
                out[q.group(1)] = href if href.startswith("http") else "https://www.sec.gov" + href
        return dict(sorted(out.items()))

    def bulk_insider(self, start: pd.Timestamp, end: pd.Timestamp, allow_network: bool = True
                     ) -> tuple[pd.DataFrame, pd.Timestamp | None]:
        """Form 4 P/S trades filed in [start, end] from SEC's quarterly data sets (slim pickles
        in ``insider/``). Returns (trades, last day covered by a published quarter)."""
        listing = self.insider_listing(allow_network)
        frames, covered = [], None
        for q, url in listing.items():
            qs = pd.Period(q.upper(), freq="Q")
            q0, q1 = qs.start_time.normalize(), qs.end_time.normalize()
            if q1 < start or q0 > end:
                if q1 <= end:
                    covered = max(covered, q1) if covered is not None else q1
                continue
            p = self.root / "insider" / f"{q}.pkl"
            if p.exists():
                df = pd.read_pickle(p)
            elif allow_network:
                b = self.fetcher.get(url)
                if b is None:
                    continue
                df = edgar.parse_form345(b)
                df = df[[c for c in INSIDER_SLIM if c in df.columns]]
                p.parent.mkdir(parents=True, exist_ok=True)
                buf = io.BytesIO()
                df.to_pickle(buf)
                _atomic_write(p, buf.getvalue())
            else:
                continue
            frames.append(df)
            covered = max(covered, q1) if covered is not None else q1
        df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=INSIDER_SLIM)
        df = df[(df["filing_date"] >= start) & (df["filing_date"] <= end)]
        return df, covered


def load_facts(root: Path, cik: int) -> pd.DataFrame:
    frames = [_load(Path(root) / "facts" / f"CIK{k:010d}.pkl.gz") for k in edgar.cik_history(int(cik))]
    frames = [f for f in frames if f is not None and len(f)]
    return pd.concat(frames, ignore_index=True) if frames else edgar._EMPTY_FACTS.copy()


def load_memo(root: Path, cik: int, comps: dict[str, str | None]) -> dict:
    """{"snap": {filed: snapshot}, "sue": {filed: event|None}}. If any component CIK was
    re-fetched since the memo was written, entries a re-fetch could have changed (filed >= the
    previous fetch date - 2 days) are dropped; a new component drops everything."""
    m = _load(Path(root) / "memo" / f"CIK{int(cik):010d}.pkl.gz") or {}
    sig = m.get("sig", {})
    snap, sue = m.get("snap", {}), m.get("sue", {})
    if sig != comps:
        cut = None
        for k, f in comps.items():
            if sig.get(k) == f:
                continue
            if sig.get(k) is None:
                cut = pd.Timestamp.min
                break
            c = pd.Timestamp(sig[k]) - pd.Timedelta(days=2)
            cut = c if cut is None else min(cut, c)
        if cut is not None:
            snap = {d: v for d, v in snap.items() if d < cut}
            sue = {d: v for d, v in sue.items() if d < cut}
    n = (len(snap), len(sue)) if sig == comps else (-1, -1)     # -1: rewrite the file
    return {"sig": comps, "snap": snap, "sue": sue, "_n": n}


def save_memo(root: Path, cik: int, memo: dict) -> None:
    if (len(memo["snap"]), len(memo["sue"])) != memo.get("_n"):
        _dump(Path(root) / "memo" / f"CIK{int(cik):010d}.pkl.gz",
              {"sig": memo["sig"], "snap": memo["snap"], "sue": memo["sue"]})


def compute_company(root: Path, cik: int, comps: dict[str, str | None], grid: pd.DatetimeIndex,
                    sue_since: pd.Timestamp) -> tuple[int, pd.DataFrame, pd.DataFrame, bool]:
    """One company's fundamentals panel rows over `grid` and its SUE events (filed >=
    `sue_since`), from the cached facts, reusing and updating the on-disk memo. Top-level so
    it can run in a worker process. Returns (cik, fund rows, SUE events, has facts)."""
    f = load_facts(root, cik)
    if not len(f):
        return cik, pd.DataFrame(), pd.DataFrame(columns=["filed", "quarter_end", "sue"]), False
    memo = load_memo(root, cik, comps)
    fund = edgar.fundamentals_panel([cik], grid, facts={cik: f}, memo={cik: memo["snap"]})
    ev = si.sue_events(f[f["metric"] == "net_income"], since=sue_since, memo=memo["sue"])
    save_memo(root, cik, memo)
    return cik, fund, ev, True


def compute_companies(root: Path, store: EdgarStore, ciks: list[int], grid: pd.DatetimeIndex,
                      sue_since: pd.Timestamp, workers: int | None = None) -> tuple[pd.DataFrame, dict, list]:
    """`compute_company` for every CIK, in worker processes when there are many."""
    jobs = [(root, k, store.components(k), grid, sue_since) for k in ciks]
    workers = workers if workers is not None else min(8, os.cpu_count() or 1)
    res = None
    if workers > 1 and len(jobs) >= 40:
        from concurrent.futures import ProcessPoolExecutor
        from concurrent.futures.process import BrokenProcessPool
        try:
            with ProcessPoolExecutor(workers) as ex:
                res = list(ex.map(compute_company, *zip(*jobs, strict=True), chunksize=8))
        except (BrokenProcessPool, OSError, RuntimeError):
            res = None      # e.g. a caller script without a __main__ guard under "spawn": run serially
    if res is None:
        res = [compute_company(*j) for j in jobs]
    frames = [r[1] for r in res if len(r[1])]
    fund = pd.concat(frames).sort_index() if frames else pd.DataFrame()
    return fund, {r[0]: r[2] for r in res}, [r[0] for r in res if not r[3]]


def parse_master_index(body: bytes) -> dict[int, str]:
    """CIK → latest 'Date Filed' (YYYY-MM-DD) of 10-K/10-Q-family filings in a daily master.idx."""
    out: dict[int, str] = {}
    for line in body.decode("latin-1").splitlines():
        parts = line.split("|")
        if len(parts) != 5 or not parts[0].strip().isdigit():
            continue
        cik, _name, form, filed, _fn = parts
        if form.strip() not in edgar.PERIODIC_FORMS:
            continue
        d = filed.strip()
        d = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else d
        k = int(cik)
        out[k] = max(out.get(k, d), d)
    return out


# ====================================================================== insider sources
InsiderSource = Callable[[pd.Timestamp, pd.Timestamp], pd.DataFrame]


def resolve_live_insider_source(spec: str | InsiderSource | None = "auto") -> tuple[InsiderSource | None, str]:
    """The live Form 4 source for filings after the last bulk quarter: a callable, a
    'module:function' string, or "auto" (env ALPHA_BOT_INSIDER_SOURCE, then
    `alpha_bot.data.form4_live` if it exists). Returns (callable or None, description)."""
    if callable(spec):
        return spec, getattr(spec, "__qualname__", "callable")
    if spec in (None, "", "none", "bulk"):
        return None, "bulk only"
    if spec == "auto":
        env = os.environ.get("ALPHA_BOT_INSIDER_SOURCE", "").strip()
        if env:
            return resolve_live_insider_source(env)
        try:
            mod = importlib.import_module("alpha_bot.data.form4_live")
        except ImportError:
            return None, "bulk only (alpha_bot.data.form4_live not installed)"
        if callable(getattr(mod, "load_recent_insider_trades", None)):
            return FORM4_LIVE, "alpha_bot.data.form4_live:load_recent_insider_trades"
        for n in LIVE_INSIDER_FUNCS:
            fn = getattr(mod, n, None)
            if callable(fn):
                return fn, f"alpha_bot.data.form4_live:{n}"
        return None, "bulk only (form4_live has no known trades function)"
    mod, fn = str(spec).split(":")
    return getattr(importlib.import_module(mod), fn), str(spec)


def FORM4_LIVE(start, end):  # noqa: N802 - sentinel, replaced by `form4_live_source` in live_fundamentals
    raise RuntimeError("FORM4_LIVE is a placeholder")


def form4_live_source(root: Path, issuer_ciks: set[int] | None) -> InsiderSource:
    """`form4_live.load_recent_insider_trades` with its per-day cache under `root/insider_live/`,
    fetching only filings of `issuer_ciks` (the universe's issuers)."""
    from alpha_bot.data import form4_live

    client = edgar.EdgarClient(cache_dir=root)

    def fn(start, end):
        df = form4_live.load_recent_insider_trades(pd.Timestamp(start).date(), pd.Timestamp(end).date(),
                                                   as_of=pd.Timestamp(end).date(), client=client,
                                                   issuer_ciks=issuer_ciks)
        df.attrs["failed"] = form4_live.failed_filings(client, start, end)   # refused filings are only logged there
        return df
    return fn


def topup_form4_live(root: Path, issuer_ciks: set[int] | None, today: date, days: int = 7,
                     log: Callable[[str], None] | None = None) -> None:
    """Sync the last `days` of the daily Form 4 feed (cheap when cached: one listing request plus
    the new day's filings of the universe's issuers), so a month-end run has little to fetch."""
    try:
        from alpha_bot.data import form4_live
        client = edgar.EdgarClient(cache_dir=root)
        form4_live.sync(today - timedelta(days=days), today, client, issuer_ciks=issuer_ciks, today=today)
    except Exception as e:  # noqa: BLE001 - a prefetch; the month-end run retries
        if log:
            log(f"[live-inputs] form4_live top-up failed: {type(e).__name__}: {e}")


def _issuer_ciks(tmap: pd.DataFrame, symbols: list[str], extra: Iterable[int] = ()) -> set[int]:
    tm = tmap.set_index("ticker")["cik"]
    ks = {int(tm[edgar.normalize_ticker(si.base_ticker(s))]) for s in symbols
          if edgar.normalize_ticker(si.base_ticker(s)) in tm.index}
    ks |= {int(k) for k in extra}
    return {x for k in ks for x in edgar.cik_history(k)}


def dedupe_trades(df: pd.DataFrame) -> pd.DataFrame:
    """Same de-duplication as `edgar.load_insider_trades` (4/A repeats keep the first filing)."""
    if df.empty:
        return df
    df = df.sort_values(["filing_date", "accession"])
    return df.drop_duplicates(["issuer_cik", "owner_cik", "trans_date", "code", "shares", "price"], keep="first")


# ====================================================================== calendar helpers
def month_end_grid(sessions: pd.DatetimeIndex, asof: pd.Timestamp, n_rows: int, lag: int = LAG_MONTHS,
                   asof_month_complete: bool | None = None) -> pd.DatetimeIndex:
    """`n_rows + lag` consecutive month-end sessions ≤ asof (oldest first).

    The month of `asof` counts only if `asof` is its last session: known from `sessions` when
    they extend past asof, else `asof_month_complete`, else asof is the last weekday of the month.
    """
    sessions = pd.DatetimeIndex(sorted(set(sessions)))
    me = month_end_sessions(sessions)
    cur = asof.to_period("M")
    later = sessions[sessions > asof]
    if len(later):
        complete = later[0].to_period("M") != cur
    elif asof_month_complete is not None:
        complete = asof_month_complete
    else:
        complete = pd.offsets.BMonthEnd().rollforward(asof) == asof
    me = me[me.to_period("M") < cur] if not complete else me[me <= asof]
    if complete and (not len(me) or me[-1] != asof):
        me = me.append(pd.DatetimeIndex([asof]))
    need = n_rows + lag
    me = me[-need:]
    if len(me) < need:
        raise ValueError(f"calendar too short: {len(me)} month-ends, need {need}")
    p = me.to_period("M")
    if any((p[i + 1] - p[i]).n != 1 for i in range(len(p) - 1)):
        raise ValueError("month-end grid has gaps (calendar incomplete)")
    return me


# ====================================================================== prices
class PriceSource(Protocol):
    def daily_bars(self, symbols: list[str], start: date, end: date, adjustment: str = "all"
                   ) -> dict[str, pd.DataFrame]:
        ...


def _closes(src: PriceSource, symbols: list[str], start: date, end: date, adjustment: str) -> pd.DataFrame:
    if not symbols:
        return pd.DataFrame()
    got = src.daily_bars(sorted(symbols), start, end, adjustment)
    return pd.DataFrame({s: df["close"] for s, df in got.items() if df is not None and len(df)}).sort_index()


def fetch_split_prices(src: PriceSource, needed_start: dict[str, pd.Timestamp], end: pd.Timestamp,
                       floor: date = date(2016, 1, 4)) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw and adjusted closes per symbol from its needed start (grouped by quarter) to `end`."""
    groups: dict[pd.Timestamp, list[str]] = {}
    for s, d in needed_start.items():
        q = max(pd.Timestamp(d), pd.Timestamp(floor)).to_period("Q").start_time
        groups.setdefault(q, []).append(s)
    raws, adjs = [], []
    for q, syms in sorted(groups.items()):
        raws.append(_closes(src, syms, q.date(), end.date(), "raw"))
        adjs.append(_closes(src, syms, q.date(), end.date(), "all"))
    raw = pd.concat(raws, axis=1).sort_index() if raws else pd.DataFrame()
    adj = pd.concat(adjs, axis=1).sort_index() if adjs else pd.DataFrame()
    return raw, adj


def split_adjusted_shares(shares: pd.DataFrame, shares_end: pd.DataFrame, raw_close: pd.DataFrame,
                          adj_close: pd.DataFrame) -> pd.DataFrame:
    """shares × split ratio between the share-count date and the row date (row-date basis)."""
    out = pd.DataFrame(np.nan, index=shares.index, columns=shares.columns)
    for inst in shares.columns:
        if inst not in raw_close.columns:
            continue
        rc, ac = raw_close[inst], adj_close[inst]
        for d in shares.index:
            s, e = shares.at[d, inst], shares_end.at[d, inst]
            if not (s > 0) or pd.isna(e):
                continue
            e = pd.Timestamp(e)
            r = si.split_ratio(rc, ac, e, d) if e < d else 1.0
            if not math.isnan(r):
                out.at[d, inst] = s * r
    return out


# ====================================================================== main entry point
def _key(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, default=str).encode()).hexdigest()[:16]


def live_fundamentals(panels=None, asof=None, symbols: list[str] | None = None, *,
                      cache_dir: Path | str = DEFAULT_CACHE, fetcher: Fetcher | None = None,
                      prices: PriceSource | None = None, insider_source: str | InsiderSource | None = "auto",
                      n_rows: int | None = None, refresh: bool = True, today: date | None = None,
                      use_result_cache: bool = True, workers: int | None = None, compute_signals: bool = True,
                      opp_insider: bool = False, log: Callable[[str], None] | None = print) -> dict:
    """Point-in-time signal inputs as of `asof` for `symbols` (see the module docstring).

    The engine calls it as ``fn(panels=, asof=, symbols=)``. `panels` (optional) supplies the
    exchange calendar (`meta["calendar"]`) and the panel start (how many rows are needed).
    `prices` defaults to `AlpacaLiveData` (raw + adjusted closes for split detection);
    `fetcher` to a throttled SEC client. `refresh=False` uses the cache only (no network
    except prices). `today` defaults to the real date (it drives the incremental refresh).
    `opp_insider=True` adds ``insider_opp`` (SM-1): distinct *opportunistic* open-market buyers
    (code P, not 10b5-1, not routine per Cohen-Malloy-Pomorski, `edgar.flag_routine`), filed in the
    trailing 90 days, lag 1 day. The routine flag needs each insider's trades in the same month of
    the 3 prior years, so Form 4 sets are loaded :data:`ROUTINE_HISTORY_MONTHS` further back.
    """
    t_start = time.monotonic()
    log = log or (lambda _m: None)
    tm: dict[str, float] = {}

    def lap(name: str) -> None:
        tm[name] = round(time.monotonic() - t_start - sum(tm.values()), 2)

    if asof is None:
        raise ValueError("asof is required")
    asof = _day(asof)
    today = today or date.today()
    if symbols is None:
        symbols = list(panels.symbols) if panels is not None else []
    symbols = sorted({str(s) for s in symbols})
    root = Path(os.path.expanduser(str(cache_dir)))
    calendar = None
    if panels is not None and getattr(panels, "meta", None):
        cal = panels.meta.get("calendar")
        calendar = pd.DatetimeIndex(cal) if cal is not None else None
    if n_rows is None:
        n_rows = ROW_MONTHS
        if panels is not None and len(panels.index):
            months = (asof.to_period("M") - panels.index[0].to_period("M")).n + 2
            n_rows = max(n_rows, months)

    # ---- fast path: this month-end's result already computed --------------------------
    prices = prices if prices is not None else _default_prices(root, log)
    ref_start = (asof - pd.DateOffset(months=n_rows + LAG_MONTHS + 1)).date()
    sess = _closes(prices, [REFERENCE_SYMBOL], ref_start, asof.date(), "raw").index
    sessions = sess.union(calendar) if calendar is not None else sess
    grid = month_end_grid(sessions, asof, n_rows)
    rows = grid[-n_rows:]
    lap("calendar")
    src_name = insider_source if isinstance(insider_source, str) or insider_source is None else \
        getattr(insider_source, "__qualname__", "callable")
    key = _key(VERSION, str(rows[0].date()), str(rows[-1].date()), symbols, src_name,
               *(["opp_insider"] if opp_insider else []))
    rpath = root / "results" / f"{rows[-1].date()}_{key}.pkl.gz"
    if use_result_cache and compute_signals:
        hit = _load(rpath)
        if hit is not None and not hit["meta"].get("incomplete"):
            hit["meta"]["cache_hit"] = True
            hit["meta"]["timings"] = {"total": round(time.monotonic() - t_start, 2)}
            log(f"[live-inputs] cached inputs for month-end {rows[-1].date()} ({len(symbols)} symbols)")
            if refresh and insider_source == "auto" and resolve_live_insider_source("auto")[0] is FORM4_LIVE \
                    and (pd.Timestamp(today) - asof).days < 45:
                ks = {int(k) for k in hit["meta"]["cik_map"]["cik"].dropna()}
                topup_form4_live(root, {x for k in ks for x in edgar.cik_history(k)}, today, log=log)
                hit["meta"]["timings"]["total"] = round(time.monotonic() - t_start, 2)
            return hit

    fetcher = fetcher or SecFetcher()
    store = EdgarStore(root, fetcher, log)
    warnings: list[str] = []

    # ---- insider trades (also used to map tickers → CIKs) -------------------------------
    ins_start = min(rows[0] - pd.Timedelta(days=INSIDER_WINDOW_DAYS + INSIDER_DEDUPE_BUFFER_DAYS),
                    asof - pd.Timedelta(days=CIK_SPAN_DAYS + 90))
    if opp_insider:
        ins_start = min(ins_start, rows[0] - pd.Timedelta(days=INSIDER_WINDOW_DAYS + INSIDER_DEDUPE_BUFFER_DAYS)
                        - pd.DateOffset(months=ROUTINE_HISTORY_MONTHS))
    trades, bulk_through = store.bulk_insider(ins_start, asof, allow_network=refresh)
    live_fn, live_desc = resolve_live_insider_source(insider_source)
    tmap = store.ticker_map(refresh=refresh)
    if live_fn is FORM4_LIVE:
        live_fn = form4_live_source(root, _issuer_ciks(tmap, symbols))
    live_through, live_failed = None, False
    if live_fn is not None and (bulk_through is None or bulk_through < asof):
        lo = (bulk_through + pd.Timedelta(days=1)) if bulk_through is not None else ins_start
        try:
            lt = live_fn(lo, asof)
            unread = int(lt.attrs.get("failed") or 0)
            if unread > MAX_FAILED_FORM4:       # e.g. SEC refusing us midway through the filings: never cached either
                live_failed = True
                warnings.append(f"{unread} Form 4 filings could not be fetched: insider counts are understated")
            lt = lt[(lt["filing_date"] >= lo) & (lt["filing_date"] <= asof)]
            trades = pd.concat([trades, lt[[c for c in INSIDER_SLIM if c in lt.columns]]], ignore_index=True)
            live_through = asof
        except Exception as e:  # noqa: BLE001 - fall back to the bulk sets
            live_failed = True      # never cached for the month: the next run (the trade after a prewarm) retries
            warnings.append(f"live insider source failed ({type(e).__name__}: {e}); bulk sets only")
    trades = dedupe_trades(trades)
    covered = live_through or bulk_through
    if covered is None or covered < asof - pd.Timedelta(days=1):
        warnings.append(f"insider trades cover filings through {covered.date() if covered is not None else 'none'}"
                        f" only (asof {asof.date()}): insider counts are understated")
    lap("insider_load")

    # ---- tickers → CIKs (same rule as the backtest: Form 4 issuer CIK, then ticker map) --
    spans = pd.DataFrame({"first": [asof - pd.Timedelta(days=CIK_SPAN_DAYS)] * len(symbols),
                          "last": [asof] * len(symbols)}, index=pd.Index(symbols, name="instrument"))
    rtrades = trades[trades["filing_date"] <= asof].copy()
    if "issuer_ticker" not in rtrades.columns:
        rtrades["issuer_ticker"] = None
    cmap = prefer_successors(si.resolve_ciks(spans, tmap, rtrades), tmap)
    cik_of = {i: int(k) for i, k in cmap["cik"].dropna().items()}
    ciks = sorted(set(cik_of.values()))
    lap("cik_map")

    # ---- incremental EDGAR refresh ------------------------------------------------------
    comps = sorted({x for k in ciks for x in edgar.cik_history(k)})
    stats = store.refresh(comps, today, allow_network=refresh)
    if stats["failed"]:
        warnings.append(f"companyfacts fetch failed for {len(stats['failed'])} CIKs: {stats['failed'][:10]}")
    lap("edgar_refresh")
    sic = store.sic(ciks, today, allow_network=refresh)
    lap("sic")
    financial = {i for i, k in cik_of.items()
                 if sic.get(k) is not None and si.FINANCIAL_SIC[0] <= sic[k] <= si.FINANCIAL_SIC[1]}
    if not compute_signals:       # metadata only (used by live_stmom_inputs); never result-cached
        return {"signals": {}, "meta": {"asof": asof, "rows": rows, "grid": grid, "cik_map": cmap,
                                        "sic": {i: sic.get(k) for i, k in cik_of.items()},
                                        "financial": sorted(financial), "cik_of": cik_of, "refresh": stats,
                                        "warnings": warnings, "timings": tm, "_store": store}}

    # ---- fundamentals panel (memoized snapshots) ----------------------------------------
    since = rows[0] - pd.Timedelta(days=SUE_SINCE_DAYS)
    fund, ev, missing_facts = compute_companies(root, store, ciks, grid, since, workers)
    lap("fundamentals_and_sue_events")

    # ---- prices for split detection -----------------------------------------------------
    need = _needed_price_start(fund, grid, cik_of)
    raw_close, adj_close = (fetch_split_prices(prices, need, asof) if need else (pd.DataFrame(), pd.DataFrame()))
    lap("prices")
    insts = list(cik_of)
    sig = si.fundamental_signal_panels(fund, grid, cik_of, raw_close, adj_close, financial) if len(fund) else {
        n: pd.DataFrame(np.nan, index=grid, columns=insts) for n in ("gross_profitability", "accruals",
                                                                     "net_issuance")}
    lap("fundamental_signals")
    sig["sue"] = si.sue_panel({i: ev[k] for i, k in cik_of.items()}, grid)
    lap("sue")
    sig["insider"] = si.insider_panel(trades, {i: edgar.cik_history(k) for i, k in cik_of.items()}, grid)
    if opp_insider:
        from alpha_bot.strategies.freakonomics import opportunistic_trades

        tr = trades.copy()
        tr["trans_date"] = pd.to_datetime(tr["trans_date"], errors="coerce")
        tr = tr.dropna(subset=["trans_date"])
        sig["insider_opp"] = si.insider_panel(opportunistic_trades(edgar.flag_routine(tr)),
                                              {i: edgar.cik_history(k) for i, k in cik_of.items()}, grid,
                                              window_days=INSIDER_WINDOW_DAYS, lag_days=1)
    lap("insider")
    sh, sh_end = _wide(fund, "shares_out", grid, cik_of), _wide(fund, "shares_out_end", grid, cik_of)
    sig["shares_out"] = sh.astype(float)
    sig["shares_out_split_adj"] = split_adjusted_shares(sh.loc[rows].astype(float), sh_end.loc[rows],
                                                        raw_close, adj_close)
    lap("shares")

    out_sig = {n: v.reindex(index=rows, columns=symbols) for n, v in sig.items()}
    unresolved = [s for s in symbols if s not in cik_of]
    meta = {
        "asof": asof, "rows": rows, "cik_map": cmap, "sic": {i: sic.get(k) for i, k in cik_of.items()},
        "financial": sorted(financial), "missing_facts": missing_facts, "unresolved": unresolved,
        "insider_coverage": {"bulk_through": bulk_through, "live_through": live_through, "live_source": live_desc},
        "refresh": stats, "warnings": warnings, "built": pd.Timestamp.now().isoformat(), "cache_hit": False,
        "incomplete": bool(stats["failed"]) or live_failed, "version": VERSION,
    }
    lap("assemble")
    meta["timings"] = {**tm, "total": round(time.monotonic() - t_start, 2)}
    res = {"signals": out_sig, "meta": meta}
    if use_result_cache:
        _dump(rpath, res)
        _prune_results(root / "results", keep=6)
    cov = {n: int(v.iloc[-1].notna().sum()) for n, v in out_sig.items()}
    log(f"[live-inputs] month-end {rows[-1].date()}: {len(symbols)} symbols, {len(cik_of)} with CIK, "
        f"latest-row coverage {cov}, {meta['timings']['total']:.0f}s"
        + (f"; warnings: {warnings}" if warnings else ""))
    return res


def prefer_successors(cmap: pd.DataFrame, tmap: pd.DataFrame) -> pd.DataFrame:
    """Where SEC's current ticker map gives a successor registrant whose predecessor is the
    Form 4 CIK (holding-company reorganization, `edgar.PREDECESSOR_CIKS`), use the successor:
    its `cik_history` covers both, so the newest filings aren't missed. The backtest never
    meets this case (the only listed reorganization is from 2026)."""
    tm = tmap.set_index("ticker")["cik"]
    cmap = cmap.copy()
    for inst, r in cmap.iterrows():
        key = edgar.normalize_ticker(si.base_ticker(inst))
        if pd.isna(r["cik"]) or key not in tm.index:
            continue
        succ = int(tm[key])
        if succ != int(r["cik"]) and int(r["cik"]) in edgar.PREDECESSOR_CIKS.get(succ, ()):
            cmap.at[inst, "cik"], cmap.at[inst, "source"] = succ, "ticker_map_successor"
    return cmap


def _wide(fund: pd.DataFrame, col: str, dates: pd.DatetimeIndex, cik_of: dict[str, int]) -> pd.DataFrame:
    if not len(fund) or col not in fund.columns:
        return pd.DataFrame(np.nan, index=dates, columns=list(cik_of))
    w = fund[col].unstack("ticker").reindex(index=dates)
    return pd.DataFrame({i: (w[k] if k in w.columns else np.nan) for i, k in cik_of.items()}, index=dates)


def _needed_price_start(fund: pd.DataFrame, grid: pd.DatetimeIndex, cik_of: dict[str, int]
                        ) -> dict[str, pd.Timestamp]:
    """Earliest date whose prices the split ratio needs per symbol: the oldest share-count date
    read through the 12-month lag, minus the 30-day split padding and a margin."""
    ends = _wide(fund, "shares_out_end", grid, cik_of)
    first = pd.Timestamp(grid[0])
    out = {}
    for inst in cik_of:
        col = pd.to_datetime(ends[inst], errors="coerce").dropna() if inst in ends else pd.Series(dtype=object)
        e = col.min() if len(col) else first
        out[inst] = min(pd.Timestamp(e), first) - si.SPLIT_PAD - pd.Timedelta(days=7)
    return out


def live_stmom_inputs(panels=None, asof=None, symbols: list[str] | None = None, *,
                      cache_dir: Path | str = DEFAULT_CACHE, fetcher: Fetcher | None = None,
                      prices: PriceSource | None = None, today: date | None = None,
                      use_result_cache: bool = True, log: Callable[[str], None] | None = print, **kw) -> dict:
    """Live inputs for `stmom_top500_long` (`strategies/round2.py`): {"shares", "mcap",
    "non_financial"} month-end panels, built by the backtest's own `build_stmom_inputs` from
    the same `share_events` rule, on the engine's price panel (`panels`, adjusted volume) plus
    raw closes/volumes of the same sessions. EDGAR refresh, CIK map and SIC are shared with
    `live_fundamentals` (same cache). Cached per month-end like `live_fundamentals`.

        --fundamentals alpha_bot.data.live_inputs:live_stmom_inputs
    """
    from alpha_bot.strategies.round2 import build_stmom_inputs

    t0 = time.monotonic()
    log = log or (lambda _m: None)
    if panels is None or asof is None:
        raise ValueError("live_stmom_inputs needs the engine's panels and asof")
    asof = _day(asof)
    root = Path(os.path.expanduser(str(cache_dir)))
    symbols = sorted({str(s) for s in (symbols if symbols is not None else panels.symbols)})
    prices = prices if prices is not None else _default_prices(root, log)
    base = live_fundamentals(panels, asof, symbols, cache_dir=root, fetcher=fetcher, prices=prices, today=today,
                             compute_signals=False, log=log, **kw)
    m = base["meta"]
    rows = m["rows"]
    key = _key("stmom", VERSION, str(rows[0].date()), str(rows[-1].date()), symbols)
    rpath = root / "results" / f"{rows[-1].date()}_stmom_{key}.pkl.gz"
    if use_result_cache:
        hit = _load(rpath)
        if hit is not None:
            log(f"[live-inputs] cached STMOM inputs for month-end {rows[-1].date()}")
            return hit
    store: EdgarStore = m["_store"]
    cik_of = m["cik_of"]
    events = {}
    for i, k in cik_of.items():
        ev = store.share_events(k)
        events[i] = ev[ev["filed"] <= asof] if len(ev) else ev
    idx = panels.index[panels.index <= asof]
    got = prices.daily_bars(symbols, idx[0].date(), asof.date(), "raw")
    raw_close = pd.DataFrame({s: df["close"] for s, df in got.items() if len(df)}).reindex(idx)
    raw_vol = pd.DataFrame({s: df["volume"] for s, df in got.items() if len(df)}).reindex(idx)
    p = panels.clip(end=asof)
    dates = pd.DatetimeIndex([d for d in rows if d in idx])
    out, stats = build_stmom_inputs(p, raw_close.reindex(columns=p.symbols), raw_vol.reindex(columns=p.symbols),
                                    events, set(m["financial"]), dates)
    res = {**out, "meta": {"asof": asof, "rows": dates, "cik_map": m["cik_map"], "sic": m["sic"],
                           "financial": m["financial"], "stats": stats, "warnings": m["warnings"],
                           "refresh": m["refresh"], "timings": {"total": round(time.monotonic() - t0, 2)}}}
    if use_result_cache and not m["refresh"].get("failed"):
        _dump(rpath, res)
    log(f"[live-inputs] STMOM inputs {dates[-1].date() if len(dates) else '-'}: "
        f"{int(out['mcap'].iloc[-1].notna().sum()) if len(dates) else 0} market caps, "
        f"{res['meta']['timings']['total']:.0f}s")
    return res


def live_smallmid_inputs(panels=None, asof=None, symbols: list[str] | None = None, *,
                         cache_dir: Path | str = DEFAULT_CACHE, fetcher: Fetcher | None = None,
                         today: date | None = None, use_result_cache: bool = True,
                         log: Callable[[str], None] | None = print, **kw) -> dict:
    """Live inputs for SM-1 `smallmid_composite` (`strategies/smallmid.py`): the five month-end
    panels its composite reads besides momentum, by the backtest's own definitions:

    * ``gross_profitability``, ``accruals``, ``net_issuance``: `live_fundamentals` (same code as
      the backtest's `stock_inputs.fundamental_signal_panels`);
    * ``insider_opp``: `live_fundamentals(opp_insider=True)` (opportunistic buyers, 90 days, lag 1);
    * ``activist_13d``: `strategies.smallmid.activist_flag_panel` on forward-only live events
      (`data/live_13d.py`). A cold start covers the 60-day windows of the last
      :data:`LIVE_13D_ROWS` month-end rows; earlier rows are NaN (counted as a missing signal, as
      for an unmapped name). Only the latest row trades.

        --fundamentals alpha_bot.data.live_inputs:live_smallmid_inputs

    Cached per (month-end rows, symbols) in ``results/``; a result whose 13D coverage stops before
    `asof` (index not published yet) is flagged ``incomplete`` and not cached, so the next run retries.
    """
    from alpha_bot.data.live_13d import Live13D
    from alpha_bot.strategies.smallmid import activist_flag_panel

    t0 = time.monotonic()
    log = log or (lambda _m: None)
    if asof is None:
        raise ValueError("asof is required")
    asof = _day(asof)
    root = Path(os.path.expanduser(str(cache_dir)))
    symbols = sorted({str(s) for s in (symbols if symbols is not None else panels.symbols)})
    base = live_fundamentals(panels, asof, symbols, cache_dir=root, fetcher=fetcher, today=today,
                             use_result_cache=use_result_cache, opp_insider=True, log=log, **kw)
    m = base["meta"]
    rows = pd.DatetimeIndex(m["rows"])
    key = _key("smallmid", VERSION, str(rows[0].date()), str(rows[-1].date()), symbols)
    rpath = root / "results" / f"{rows[-1].date()}_smallmid_{key}.pkl.gz"
    if use_result_cache:
        hit = _load(rpath)
        if hit is not None and not hit["meta"].get("incomplete"):
            log(f"[live-inputs] cached SM-1 inputs for month-end {rows[-1].date()}")
            return hit
    cmap = m["cik_map"]
    cik_hist = {i: edgar.cik_history(int(k)) for i, k in cmap["cik"].dropna().items()}
    first = rows[-min(LIVE_13D_ROWS, len(rows))]
    lo = (first - pd.Timedelta(days=ACTIVIST_WINDOW_DAYS + 1)).date()
    events, covered = Live13D(root, fetcher, log).events(lo, asof.date(), today=today)
    flags = activist_flag_panel(events, cik_hist, rows).reindex(columns=symbols)
    flags.loc[rows < first] = np.nan
    warnings = list(m.get("warnings", []))
    incomplete = bool(m.get("incomplete"))
    if covered is None or pd.Timestamp(covered) < asof:
        warnings.append(f"13D index covered through {covered} only (asof {asof.date()})")
        incomplete = True
    sig = {k: v for k, v in base["signals"].items()
           if k in ("gross_profitability", "accruals", "net_issuance", "insider_opp")}
    sig["activist_13d"] = flags
    meta = {**{k: v for k, v in m.items() if k not in ("timings", "warnings", "incomplete")},
            "warnings": warnings, "incomplete": incomplete, "activist_coverage": {"from": str(lo),
                                                                                   "through": str(covered)},
            "timings": {**(m.get("timings") or {}), "smallmid_total": round(time.monotonic() - t0, 2)}}
    res = {"signals": sig, "meta": meta}
    if use_result_cache and not incomplete:
        _dump(rpath, res)
    last = rows[-1]
    log(f"[live-inputs] SM-1 inputs {last.date()}: {len(symbols)} symbols, insider_opp > 0: "
        f"{int((sig['insider_opp'].loc[last] > 0).sum())}, activist 13D: {int((flags.loc[last] > 0).sum())}, "
        f"{meta['timings']['smallmid_total']:.0f}s" + (f"; warnings: {warnings}" if warnings else ""))
    return res


def _prune_results(d: Path, keep: int) -> None:
    files = sorted(d.glob("*.pkl.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files[keep:]:
        p.unlink(missing_ok=True)


def _default_prices(root: Path, log) -> PriceSource:
    from alpha_bot.data.live import AlpacaLiveData

    return AlpacaLiveData(cache_dir=root.parent, log=log)


def cache_size(cache_dir: Path | str = DEFAULT_CACHE) -> dict[str, int]:
    """Bytes per top-level entry of the cache (for the Actions cache budget)."""
    root = Path(os.path.expanduser(str(cache_dir)))
    out: dict[str, int] = {}
    for p in root.rglob("*"):
        if p.is_file():
            top = p.relative_to(root).parts[0]
            out[top] = out.get(top, 0) + p.stat().st_size
    return out
