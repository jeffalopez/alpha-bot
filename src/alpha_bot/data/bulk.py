"""Bulk daily-bar downloader for research universes (hundreds to thousands of symbols).

`AlpacaDataSource` fetches a handful of symbols for one strategy. This module downloads
daily bars for thousands of symbols at once: many symbols per HTTP request, 10,000-bar
pages, and a client-side rate limit under Alpaca's 200 requests/minute (free plan).

Bars are cached one pickle per symbol under `<cache_dir>/bulk_<adjustment>/`, with a
`manifest.json` recording which date range was requested for each symbol. That way,
symbols that returned no data aren't requested again.

Facts about Alpaca's data (probed 2026-10-31, see RESEARCH.md → Alpaca historical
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

import json
import os
import re
import time
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.config import Settings, load_settings

BARS_URL = "https://data.alpaca.markets/v2/stocks/bars"
COLUMNS = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
_RENAME = {"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "n": "trade_count", "vw": "vwap"}
VALID_SYMBOL = re.compile(r"^[A-Z]{1,6}(\.[A-Z]{1,2})?$")
ALPACA_HISTORY_START = date(2016, 1, 4)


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

    def __init__(self, settings: Settings | None = None, cache_dir: Path | str = "data/cache",
                 per_minute: int = 180, session: requests.Session | None = None,
                 log: Callable[[str], None] | None = print) -> None:
        s = settings or load_settings()
        self.headers = {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}
        self.cache_dir = Path(os.path.expanduser(str(cache_dir)))
        self.limiter = RateLimiter(per_minute)
        self.session = session or requests.Session()
        self.log = log or (lambda _msg: None)
        self.requests_made = 0

    # ---------- cache ----------
    def _dir(self, adjustment: str) -> Path:
        d = self.cache_dir / f"bulk_{adjustment}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _manifest(self, adjustment: str) -> dict[str, list[str]]:
        p = self._dir(adjustment) / "manifest.json"
        return json.loads(p.read_text()) if p.exists() else {}

    def _save_manifest(self, adjustment: str, m: dict[str, list[str]]) -> None:
        p = self._dir(adjustment) / "manifest.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(m))
        tmp.replace(p)

    def _path(self, adjustment: str, sym: str) -> Path:
        return self._dir(adjustment) / f"{sym}.pkl"

    # ---------- public ----------
    def fetch(self, symbols: Iterable[str], start: date, end: date, adjustment: str = "all",
              batch_size: int = 100) -> dict[str, pd.DataFrame]:
        """Return symbol → DataFrame[open, high, low, close, volume, trade_count, vwap] indexed by
        tz-naive session date. Symbols with no data map to an empty frame. Zero-volume bars kept
        (call `clean_bars`/`split_segments` yourself)."""
        symbols = sorted({s for s in symbols if VALID_SYMBOL.match(s)})
        manifest = self._manifest(adjustment)
        s_iso, e_iso = start.isoformat(), end.isoformat()
        missing = [s for s in symbols
                   if not (s in manifest and manifest[s][0] <= s_iso and manifest[s][1] >= e_iso)]
        if missing:
            self.log(f"[bulk:{adjustment}] downloading {len(missing)} of {len(symbols)} symbols "
                     f"{s_iso}→{e_iso}")
            t0 = time.monotonic()
            for i in range(0, len(missing), batch_size):
                batch = missing[i:i + batch_size]
                got = self._download(batch, start, end, adjustment)
                for sym in batch:
                    df = got.get(sym, pd.DataFrame(columns=COLUMNS))
                    df.to_pickle(self._path(adjustment, sym))
                    manifest[sym] = [s_iso, e_iso]
                self._save_manifest(adjustment, manifest)
                done = min(i + batch_size, len(missing))
                self.log(f"[bulk:{adjustment}] {done}/{len(missing)} symbols, {self.requests_made} requests, "
                         f"{time.monotonic() - t0:.0f}s")
        out = {}
        for sym in symbols:
            df = pd.read_pickle(self._path(adjustment, sym))
            out[sym] = df.loc[pd.Timestamp(start):pd.Timestamp(end)] if not df.empty else df
        return out

    def _download(self, batch: list[str], start: date, end: date, adjustment: str) -> dict[str, pd.DataFrame]:
        rows: dict[str, list[dict]] = {}
        batch = list(batch)
        token = None
        failures = 0
        while batch:
            params = {"symbols": ",".join(batch), "timeframe": "1Day", "start": start.isoformat(),
                      "end": end.isoformat(), "adjustment": adjustment, "feed": "sip", "limit": 10000}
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


def default_end() -> date:
    """Latest complete session we can request on the free plan (yesterday)."""
    return (datetime.now() - timedelta(days=1)).date()
