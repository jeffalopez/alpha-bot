"""Bulk daily-bar downloader for research universes (hundreds to thousands of symbols).

`AlpacaDataSource` fetches a handful of symbols for one strategy. This module downloads
daily bars for thousands of symbols at once: many symbols per HTTP request, 10,000-bar
pages, and a client-side rate limit under Alpaca's 200 requests/minute (free plan).

Bars are cached one pickle per symbol under `<cache_dir>/bulk_<adjustment>/`, with a
`manifest.json` recording which contiguous date range is covered for each symbol
(`{symbol: [start, end]}`, the format older code reads). That way, symbols that returned
no data aren't requested again. `coverage.json` next to it adds per-symbol detail (first and
last bar, bar count, last update).

The cache only ever grows (fixed 2026-10-31; before that a shorter request *replaced* the
file and truncated SPY/QQQ/IEF to 2016–2022):
- A request outside the cached range downloads only the missing piece(s), with a 7-day
  overlap, and merges them in: union of dates, newer bars win on overlap, and the manifest
  keeps the widest contiguous range. A request that doesn't touch the cached range also
  fills the gap, so coverage stays contiguous.
- With `adjustment=all`, prices fetched on different days can sit on different adjustment
  bases (a dividend in between rescales all history). If the overlap disagrees by more than
  0.02% (median ratio), the whole merged range is downloaded again instead.
- Writes are atomic (temp file + `os.replace`) and the read-merge-write of each symbol and
  of the manifests runs under an exclusive `flock` on `<dir>/.lock`, re-reading the file on
  disk first, so concurrent processes never shrink each other's data. (Processes running the
  old code still can; they don't take the lock.)

Adjusted bars (`adjustment=all`) are returned with unadjusted splits repaired (see
`data/corporate_actions.py`; e.g. BIL's 2017-11-30 1-for-2 reverse split). The cache keeps
Alpaca's bars as delivered; the repair is applied on every read and logged
(`BulkBars.repairs`). The hand-listed non-split defects in `corporate_actions.KNOWN_BAR_PATCHES` (XLF's
2016 XLRE spin-off and over-applied dividends, EWA's 2019-03-06 late print) are fixed the same way
(`BulkBars.patches`). Pass `repair_splits=False` to get Alpaca's bars untouched.

Facts about Alpaca's data (probed 2026-10-31, see research/topics/survivorship-universe.md → Alpaca historical
universe data):
- SIP daily history starts on **2016-01-04**. Nothing earlier is returned.
- Dead tickers are padded with **zero-volume filler bars** that repeat the last price,
  sometimes for years. We drop bars with volume == 0.
- Tickers get reused (e.g. MON = Monsanto until 2018, then a SPAC from 2021). After the
  filler bars are dropped, a long gap separates the two securities. `split_segments()`
  turns each run of bars into its own instrument.
- One unknown symbol makes the whole multi-symbol request fail with HTTP 400. The client
  drops that symbol and retries.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import time
import uuid
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.config import Settings, load_settings
from alpha_bot.data.corporate_actions import (
    SplitRepair,
    apply_known_bar_patches,
    fetch_split_actions,
    repair_unadjusted_splits,
    split_candidates,
)

BARS_URL = "https://data.alpaca.markets/v2/stocks/bars"
COLUMNS = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
_RENAME = {"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "n": "trade_count", "vw": "vwap"}
VALID_SYMBOL = re.compile(r"^[A-Z]{1,6}(\.[A-Z]{1,2})?$")
ALPACA_HISTORY_START = date(2016, 1, 4)


# ---------------------------------------------------------------- cache helpers (pure)
def _atomic_write(path: Path, write: Callable[[Path], object]) -> None:
    """Write via a unique temp file in the same directory, then `os.replace` (atomic on POSIX)."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        write(tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def merge_bars(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Union of dates; on dates present in both, `new` wins. Sorted, no duplicate dates."""
    frames = [f for f in (old, new) if f is not None and len(f)]
    if not frames:
        return new if new is not None else pd.DataFrame(columns=COLUMNS)
    if len(frames) == 1:
        f = frames[0]
        return f[~f.index.duplicated(keep="last")].sort_index()
    o, n = frames
    o = o[~o.index.isin(n.index)]
    m = pd.concat([o, n])
    return m[~m.index.duplicated(keep="last")].sort_index()


def seam_consistent(old: pd.DataFrame | None, new: pd.DataFrame, tol: float = 2e-4, min_overlap: int = 3) -> bool:
    """True unless `old` and `new` overlap on ≥ `min_overlap` traded bars whose closes differ by more
    than `tol` (median ratio): a sign the adjustment base moved between the two downloads."""
    if old is None or not len(old) or not len(new):
        return True
    o = old[old["volume"] > 0]["close"]
    n = new[new["volume"] > 0]["close"]
    common = o.index.intersection(n.index)
    if len(common) < min_overlap:
        return True
    ratio = (n.loc[common] / o.loc[common]).median()
    return bool(abs(ratio - 1) <= tol)


def _next_day(iso: str) -> str:
    return (date.fromisoformat(iso) + timedelta(days=1)).isoformat()


def _group(symbols: Iterable[str], ranges: dict[str, tuple[str, str]]) -> dict[tuple[str, str], list[str]]:
    out: dict[tuple[str, str], list[str]] = {}
    for s in symbols:
        out.setdefault(ranges[s], []).append(s)
    return out


def to_session_dates(ts: pd.Series | pd.DatetimeIndex) -> pd.DatetimeIndex:
    """UTC bar timestamps (midnight New York time) → tz-naive session dates."""
    idx = pd.DatetimeIndex(pd.to_datetime(ts, utc=True))
    return idx.tz_convert("America/New_York").normalize().tz_localize(None)


def clean_bars(df: pd.DataFrame) -> pd.DataFrame:
    """Drop Alpaca's zero-volume filler bars (stale price, no trades)."""
    if df.empty:
        return df
    return df[df["volume"] > 0]


def split_segments(symbol: str, df: pd.DataFrame, max_gap_days: int = 30) -> dict[str, pd.DataFrame]:
    """Split one ticker's bars into separate instruments wherever trading stops for more than
    `max_gap_days` calendar days (ticker reuse, or relisting after a delisting).

    The most recent segment keeps the plain ticker. Earlier ones are named
    `TICKER~YYYYMMDD`, after their last trading day.
    """
    df = clean_bars(df)
    if df.empty:
        return {}
    gaps = df.index.to_series().diff().dt.days.fillna(0)
    seg_id = (gaps > max_gap_days).cumsum()
    parts = [g for _, g in df.groupby(seg_id.values)]
    out: dict[str, pd.DataFrame] = {}
    for i, part in enumerate(parts):
        name = symbol if i == len(parts) - 1 else f"{symbol}~{part.index[-1]:%Y%m%d}"
        out[name] = part
    return out


class RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self.min_interval = 60.0 / per_minute
        self._last = 0.0

    def wait(self) -> None:
        delay = self._last + self.min_interval - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._last = time.monotonic()


class BulkBars:
    """Batched, cached daily bars from Alpaca's REST API (SIP feed)."""

    OVERLAP_DAYS = 7          # calendar days re-downloaded at each seam to check the adjustment base
    SEAM_TOL = 2e-4           # max |median(new/old) − 1| on the overlap before a full re-download

    def __init__(self, settings: Settings | None = None, cache_dir: Path | str = "data/cache",
                 per_minute: int = 180, session: requests.Session | None = None,
                 log: Callable[[str], None] | None = print, repair_splits: bool = True) -> None:
        s = settings or load_settings()
        self.headers = {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}
        self.cache_dir = Path(os.path.expanduser(str(cache_dir)))
        self.limiter = RateLimiter(per_minute)
        self.session = session or requests.Session()
        self.log = log or (lambda _msg: None)
        self.requests_made = 0
        self.repair_splits = repair_splits
        self.repairs: list[SplitRepair] = []
        self.patches: list[dict] = []             # hand-listed non-split defects fixed (`KNOWN_BAR_PATCHES`)

    # ---------- cache ----------
    def _dir(self, adjustment: str) -> Path:
        d = self.cache_dir / f"bulk_{adjustment}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @contextmanager
    def _lock(self, adjustment: str) -> Iterator[None]:
        """Exclusive advisory lock for read-merge-write sections (not held during downloads)."""
        with open(self._dir(adjustment) / ".lock", "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def _read_json(self, adjustment: str, name: str) -> dict:
        p = self._dir(adjustment) / name
        try:
            return json.loads(p.read_text()) if p.exists() else {}
        except json.JSONDecodeError:    # torn read from a non-atomic writer: treat as unknown
            return {}

    def _manifest(self, adjustment: str) -> dict[str, list[str]]:
        return self._read_json(adjustment, "manifest.json")

    def _write_json(self, adjustment: str, name: str, obj: dict) -> None:
        _atomic_write(self._dir(adjustment) / name, lambda tmp: tmp.write_text(json.dumps(obj)))

    def _save_manifest(self, adjustment: str, m: dict[str, list[str]]) -> None:
        self._write_json(adjustment, "manifest.json", m)

    def _path(self, adjustment: str, sym: str) -> Path:
        return self._dir(adjustment) / f"{sym}.pkl"

    def _read_cached(self, adjustment: str, sym: str) -> pd.DataFrame | None:
        p = self._path(adjustment, sym)
        return pd.read_pickle(p) if p.exists() else None

    def coverage(self, adjustment: str = "all") -> dict[str, dict]:
        """Per-symbol coverage records from `coverage.json` (start, end, first_bar, last_bar, bars, updated)."""
        return self._read_json(adjustment, "coverage.json")

    def _commit(self, adjustment: str, new: dict[str, pd.DataFrame], ranges: dict[str, tuple[str, str]]) -> None:
        """Merge freshly downloaded frames into the cache (under the lock): union of dates, new bars win,
        manifest ranges only ever widen."""
        with self._lock(adjustment):
            manifest = self._manifest(adjustment)
            cov = self._read_json(adjustment, "coverage.json")
            now = datetime.now().isoformat(timespec="seconds")
            for sym, df in new.items():
                old = self._read_cached(adjustment, sym)          # re-read: another process may have grown it
                merged = merge_bars(old, df)
                _atomic_write(self._path(adjustment, sym), merged.to_pickle)
                lo, hi = ranges[sym]
                if sym in manifest:
                    a, b = manifest[sym]
                    if a <= _next_day(hi) and lo <= _next_day(b):   # overlapping/adjacent: widen
                        lo, hi = min(a, lo), max(b, hi)
                manifest[sym] = [lo, hi]
                cov[sym] = {"start": lo, "end": hi, "bars": int(len(merged)),
                            "first_bar": str(merged.index.min().date()) if len(merged) else None,
                            "last_bar": str(merged.index.max().date()) if len(merged) else None,
                            "updated": now}
            self._save_manifest(adjustment, manifest)
            self._write_json(adjustment, "coverage.json", cov)

    # ---------- public ----------
    def fetch(self, symbols: Iterable[str], start: date, end: date, adjustment: str = "all",
              batch_size: int = 100) -> dict[str, pd.DataFrame]:
        """Return symbol → DataFrame[open, high, low, close, volume, trade_count, vwap] indexed by
        tz-naive session date. Symbols with no data map to an empty frame. Zero-volume bars kept
        (call `clean_bars`/`split_segments` yourself). Adjusted bars come back split-repaired
        unless `repair_splits=False`."""
        symbols = sorted({s for s in symbols if VALID_SYMBOL.match(s)})
        # Nothing exists before Alpaca's first session, and today's bar isn't final: don't record
        # coverage outside what can actually be known (otherwise later bars would never be fetched).
        lo = max(start, ALPACA_HISTORY_START)
        if min(end, default_end()) >= lo:
            self._ensure(symbols, lo, end, adjustment, batch_size)
        out = {}
        for sym in symbols:
            df = self._read_cached(adjustment, sym)
            if df is None:
                df = pd.DataFrame(columns=COLUMNS)
            if adjustment == "all" and self.repair_splits and len(df):
                df = self._repair(sym, df)
            out[sym] = df.loc[pd.Timestamp(start):pd.Timestamp(end)] if not df.empty else df
        return out

    def _ensure(self, symbols: list[str], lo: date, end: date, adjustment: str, batch_size: int) -> None:
        """Download whatever [lo, end] needs beyond the cached coverage and merge it in. Coverage is
        recorded only up to the last complete session (`default_end()`), though bars are requested to `end`."""
        manifest = self._manifest(adjustment)
        hi = min(end, default_end())
        lo_iso, hi_iso = lo.isoformat(), hi.isoformat()
        pad = timedelta(days=self.OVERLAP_DAYS)
        plans: dict[tuple[date, date], list[str]] = {}        # download range → symbols
        target: dict[str, tuple[str, str]] = {}               # symbol → coverage after this call
        for s in symbols:
            have = manifest.get(s)
            if have and have[0] <= lo_iso and have[1] >= hi_iso and self._path(adjustment, s).exists():
                continue
            if not have or not self._path(adjustment, s).exists():
                plans.setdefault((lo, end), []).append(s)
                target[s] = (lo_iso, hi_iso)
                continue
            cs, ce = date.fromisoformat(have[0]), date.fromisoformat(have[1])
            if lo < cs:     # missing head (also fills any gap up to the cached start)
                plans.setdefault((lo, min(cs + pad, ce)), []).append(s)
            if hi > ce:     # missing tail
                plans.setdefault((max(ce - pad, cs), end), []).append(s)
            target[s] = (min(lo, cs).isoformat(), max(hi, ce).isoformat())
        if not plans:
            return
        n_sym = len(target)
        self.log(f"[bulk:{adjustment}] downloading {n_sym} of {len(symbols)} symbols "
                 f"{lo_iso}→{hi_iso} (merging into cache)")
        t0 = time.monotonic()
        got: dict[str, list[pd.DataFrame]] = {}
        done = 0
        for (a, b), syms in plans.items():
            for i in range(0, len(syms), batch_size):
                batch = syms[i:i + batch_size]
                res = self._download(batch, a, b, adjustment)
                for sym in batch:
                    got.setdefault(sym, []).append(res.get(sym, pd.DataFrame(columns=COLUMNS)))
                done += len(batch)
                self.log(f"[bulk:{adjustment}] {done} symbol-pieces, {self.requests_made} requests, "
                         f"{time.monotonic() - t0:.0f}s")
        new = {s: merge_bars(None, pd.concat([f for f in fs if len(f)]) if any(len(f) for f in fs) else fs[0])
               for s, fs in got.items()}
        # Adjustment-base check at the seams: if the overlap disagrees, re-download the whole range.
        redo = [s for s, df in new.items() if not seam_consistent(self._read_cached(adjustment, s), df, self.SEAM_TOL)]
        if redo:
            self.log(f"[bulk:{adjustment}] adjustment base changed for {len(redo)} symbols; full re-download")
            for (a, b), syms in _group(redo, target).items():
                for i in range(0, len(syms), batch_size):
                    batch = syms[i:i + batch_size]
                    res = self._download(batch, date.fromisoformat(a), max(date.fromisoformat(b), end), adjustment)
                    for sym in batch:
                        df = res.get(sym, pd.DataFrame(columns=COLUMNS))
                        old = self._read_cached(adjustment, sym)
                        # full range: keep the old frame only outside the re-downloaded range
                        if old is not None and len(old) and len(df):
                            old = old[(old.index < pd.Timestamp(a)) | (old.index > pd.Timestamp(b))]
                        new[sym] = merge_bars(old, df)
        self._commit(adjustment, new, target)

    # ---------- split repair (adjusted bars) ----------
    def _split_actions(self, sym: str) -> pd.DataFrame | None:
        """Alpaca forward/reverse splits for `sym` since 2016 (cached in `bulk_all/splits.json`)."""
        want_end = default_end().isoformat()
        cache = self._read_json("all", "splits.json")
        rec = cache.get(sym)
        if rec is None or rec.get("checked_end", "") < want_end:
            try:
                df = fetch_split_actions(self.headers, [sym], ALPACA_HISTORY_START, default_end(), session=self.session)
            except Exception as e:  # noqa: BLE001 - evidence is optional; fall back to the quiet-instrument rule
                self.log(f"[split-repair] corporate actions for {sym} unavailable ({type(e).__name__})")
                return None
            rec = {"checked_end": want_end,
                   "splits": [[str(r.ex_date.date()), float(r.multiplier)] for r in df.itertuples()]}
            with self._lock("all"):
                cache = self._read_json("all", "splits.json")
                cache[sym] = rec
                self._write_json("all", "splits.json", cache)
        return pd.DataFrame([{"symbol": sym, "ex_date": pd.Timestamp(e), "multiplier": m} for e, m in rec["splits"]],
                            columns=["symbol", "ex_date", "multiplier"])

    def _repair(self, sym: str, df: pd.DataFrame) -> pd.DataFrame:
        if split_candidates(df):
            live = df[df["volume"] > 0]
            raw = self.fetch([sym], live.index[0].date(), live.index[-1].date(), adjustment="raw")[sym]
            df, reps = repair_unadjusted_splits(df, raw, symbol=sym, splits=self._split_actions(sym), log=self.log)
            self.repairs += [r for r in reps if r not in self.repairs]
        df, applied = apply_known_bar_patches(df, sym, log=self.log)   # XLF 2016, EWA 2019-03-06; no-op elsewhere
        self.patches += [a for a in applied if a not in self.patches]
        return df

    def _download(self, batch: list[str], start: date, end: date, adjustment: str) -> dict[str, pd.DataFrame]:
        rows: dict[str, list[dict]] = {}
        batch = list(batch)
        token = None
        failures = 0
        while batch:
            params = {"symbols": ",".join(batch), "timeframe": "1Day", "start": start.isoformat(),
                      "end": sip_end_param(end), "adjustment": adjustment, "feed": "sip", "limit": 10000}
            if token:
                params["page_token"] = token
            self.limiter.wait()
            try:
                r = self.session.get(BARS_URL, headers=self.headers, params=params, timeout=60)
            except requests.RequestException as e:   # timeouts, resets: back off and retry the page
                failures += 1
                if failures > 8:
                    raise
                self.log(f"[bulk] network error ({type(e).__name__}), retry {failures}/8")
                time.sleep(min(60, 5 * failures))
                continue
            self.requests_made += 1
            if r.status_code == 429:
                time.sleep(10)
                continue
            if r.status_code == 400 and "invalid symbol" in r.text:
                bad = r.text.split("invalid symbol:")[-1].strip().strip('"}').strip()
                self.log(f"[bulk] dropping invalid symbol {bad!r}")
                batch = [s for s in batch if s != bad]
                rows, token = {}, None   # restart this batch cleanly
                continue
            if r.status_code >= 500:
                time.sleep(5)
                continue
            r.raise_for_status()
            j = r.json()
            for sym, bars in (j.get("bars") or {}).items():
                rows.setdefault(sym, []).extend(bars)
            token = j.get("next_page_token")
            if not token:
                break
        out = {}
        for sym, bars in rows.items():
            df = pd.DataFrame(bars).rename(columns=_RENAME)
            df.index = to_session_dates(df.pop("t"))
            df = df[[c for c in COLUMNS if c in df.columns]].astype(float)
            out[sym] = df[~df.index.duplicated(keep="last")].sort_index()
        return out


def sip_end_param(end: date, now: datetime | None = None) -> str:
    """The bars request's ``end``. Alpaca's free plan refuses SIP data from the last 15 minutes (403 "subscription
    does not permit querying recent SIP data"), and a date-only end on today's UTC date reaches into them: the
    after-close monitor's same-day bar guard and cross-check got 403 on 2026-12-07. Such an end becomes a UTC
    timestamp 16 minutes ago; an earlier date is sent unchanged."""
    from datetime import UTC

    now = (now or datetime.now(UTC)).astimezone(UTC)
    if end < now.date():
        return end.isoformat()
    return (now - timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_end() -> date:
    """Latest complete session we can request on the free plan (yesterday)."""
    return (datetime.now() - timedelta(days=1)).date()
