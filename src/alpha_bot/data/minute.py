"""1-minute SIP bars for intraday research, regular session only, cached on disk.

- Feed: consolidated SIP (free on Alpaca's Basic plan once >15 minutes old), `adjustment=all`
  (splits and dividends), so multi-day comparisons such as "prior close → 10:00" are on one
  price scale.
- **DEV only.** Requests ending after 2022-12-31 raise `HoldoutViolation` (CLAUDE.md §6).
- **Regular session from the exchange calendar, not from a bar count.** Alpaca's trading
  calendar (`/v2/calendar`) gives each session's open and close in New York time (early
  closes such as 13:00 on the day after Thanksgiving included). Bar timestamps are the
  *start* of the minute, so the regular session is `open <= t < close`: 390 bars on a
  normal day, 210 on a half-day. The bar stamped exactly at the close (16:00, or 13:00) is
  dropped: it carries the closing-auction print mixed with after-hours trades.
- DST is handled by converting UTC timestamps to America/New_York before comparing.
- Cache: one pickle per symbol and calendar month under
  `~/alpha-bot/data/cache/minute/<SYMBOL>_<adjustment>_<YYYY-MM>.pkl` (gitignored), plus the
  calendar as JSON.

Frames returned by `load_minute_bars` are indexed by tz-aware New York timestamps with
columns open, high, low, close, volume, trade_count, vwap, and a `session` column (tz-naive
session date). Use `session_grid` to put them on a complete per-minute grid.
"""
from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.config import Settings, load_settings
from alpha_bot.data.bulk import RateLimiter

BARS_URL = "https://data.alpaca.markets/v2/stocks/bars"
CALENDAR_URL = "https://paper-api.alpaca.markets/v2/calendar"
NY = "America/New_York"
DEV_START = date(2016, 1, 1)
DEV_END = date(2022, 12, 31)
SIP_FIRST_SESSION = date(2016, 1, 4)   # Alpaca SIP history starts here
DEFAULT_CACHE = Path("~/alpha-bot/data/cache/minute")
COLUMNS = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
_RENAME = {"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "n": "trade_count", "vw": "vwap"}


class HoldoutViolation(RuntimeError):
    """Raised when minute data inside the locked holdout (2023+) is requested."""


def _check_dev(start: date, end: date) -> None:
    if end > DEV_END or start > DEV_END:
        raise HoldoutViolation(f"minute data past {DEV_END} is locked holdout (CLAUDE.md §6)")


# ===================================================================== calendar / session filter
def calendar_frame(rows: list[dict]) -> pd.DataFrame:
    """Alpaca calendar JSON rows → DataFrame indexed by session date with tz-aware `open`/`close`."""
    df = pd.DataFrame(rows)
    d = pd.to_datetime(df["date"])
    opens = pd.to_datetime(df["date"] + " " + df["open"]).dt.tz_localize(NY)
    closes = pd.to_datetime(df["date"] + " " + df["close"]).dt.tz_localize(NY)
    out = pd.DataFrame({"open": opens, "close": closes})
    out.index = pd.DatetimeIndex(d, name="session")
    return out


def regular_session(bars: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    """Keep bars with `open <= t < close` of their session (t = bar start, any tz). Adds `session`."""
    if bars.empty:
        return bars.assign(session=pd.Series(dtype="datetime64[ns]"))
    idx = bars.index
    idx = idx.tz_localize("UTC") if idx.tz is None else idx
    idx = idx.tz_convert(NY)
    out = bars.copy()
    out.index = idx
    sess = idx.normalize().tz_localize(None)
    cal = calendar.reindex(sess)
    keep = (cal["open"].notna().to_numpy()
            & (idx >= pd.DatetimeIndex(cal["open"])) & (idx < pd.DatetimeIndex(cal["close"])))
    out = out[keep]
    out["session"] = sess[keep]
    return out


def session_grid(bars: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    """Regular-session bars on a complete 1-minute grid per session (calendar open → close − 1 min).

    Minutes with no trades get open = high = low = close = previous close, volume 0, vwap NaN.
    Adds `session` (date) and `minute` (minutes since the open, 0-based). Sessions with no bars
    at all (e.g. an unscheduled closure the calendar missed) are dropped.
    """
    bars = regular_session(bars, calendar) if "session" not in bars.columns else bars
    parts = []
    for sess, g in bars.groupby("session", sort=True):
        o, c = calendar.loc[sess, "open"], calendar.loc[sess, "close"]
        grid = pd.date_range(o, c - pd.Timedelta(minutes=1), freq="1min")
        g = g[~g.index.duplicated(keep="last")].reindex(grid)
        g["close"] = g["close"].ffill().bfill()   # a missing first minute takes the first trade
        for col in ("open", "high", "low"):
            g[col] = g[col].fillna(g["close"])
        g["volume"] = g["volume"].fillna(0.0)
        if "trade_count" in g:
            g["trade_count"] = g["trade_count"].fillna(0.0)
        g["session"] = sess
        g["minute"] = range(len(g))
        parts.append(g)
    if not parts:
        return bars.iloc[0:0].assign(minute=pd.Series(dtype=int))
    return pd.concat(parts)


# ===================================================================== downloader
class MinuteBars:
    """Download and cache 1-minute SIP bars (regular session) for a few symbols."""

    def __init__(self, settings: Settings | None = None, cache_dir: Path | str = DEFAULT_CACHE,
                 per_minute: int = 180, session: requests.Session | None = None,
                 log: Callable[[str], None] | None = print) -> None:
        s = settings or load_settings()
        self.headers = {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}
        self.cache_dir = Path(os.path.expanduser(str(cache_dir)))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.limiter = RateLimiter(per_minute)
        self.http = session or requests.Session()
        self.log = log or (lambda _m: None)

    # ---------- calendar ----------
    def calendar(self, start: date = DEV_START, end: date = DEV_END) -> pd.DataFrame:
        _check_dev(start, end)
        p = self.cache_dir / f"calendar_{start}_{end}.json"
        if not p.exists():
            r = self._get(CALENDAR_URL, {"start": start.isoformat(), "end": end.isoformat()})
            p.write_text(json.dumps(r))
        return calendar_frame(json.loads(p.read_text()))

    # ---------- bars ----------
    def _path(self, sym: str, adjustment: str, month: pd.Period) -> Path:
        return self.cache_dir / f"{sym}_{adjustment}_{month}.pkl"

    def fetch(self, symbol: str, start: date = DEV_START, end: date = DEV_END, adjustment: str = "all"
              ) -> pd.DataFrame:
        """Regular-session minute bars for `symbol`, `start`..`end` inclusive (DEV only)."""
        _check_dev(start, end)
        cal = self.calendar()
        parts = []
        for month in pd.period_range(start, end, freq="M"):
            p = self._path(symbol, adjustment, month)
            if not p.exists():
                m0 = max(month.start_time.date(), DEV_START)
                m1 = min(month.end_time.date(), DEV_END)
                raw = self._download(symbol, m0, m1, adjustment)
                regular_session(raw, cal).to_pickle(p)
                self.log(f"[minute] {symbol} {month}: cached")
            parts.append(pd.read_pickle(p))
        df = pd.concat(parts) if parts else pd.DataFrame(columns=COLUMNS + ["session"])
        df = df[(df["session"] >= pd.Timestamp(start)) & (df["session"] <= pd.Timestamp(end))]
        return df[~df.index.duplicated(keep="last")].sort_index()

    def _download(self, symbol: str, start: date, end: date, adjustment: str) -> pd.DataFrame:
        s = pd.Timestamp(start).tz_localize(NY)
        e = (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize(NY)   # exclusive, still ≤ DEV end + 1d 00:00
        params = {"symbols": symbol, "timeframe": "1Min", "start": s.isoformat(), "end": e.isoformat(),
                  "adjustment": adjustment, "feed": "sip", "limit": 10000}
        rows: list[dict] = []
        token = None
        while True:
            q = dict(params, **({"page_token": token} if token else {}))
            j = self._get(BARS_URL, q)
            rows.extend((j.get("bars") or {}).get(symbol, []))
            token = j.get("next_page_token")
            if not token:
                break
        if not rows:
            return pd.DataFrame(columns=COLUMNS, index=pd.DatetimeIndex([], tz="UTC"))
        df = pd.DataFrame(rows).rename(columns=_RENAME)
        df.index = pd.DatetimeIndex(pd.to_datetime(df.pop("t"), utc=True))
        df = df[[c for c in COLUMNS if c in df.columns]].astype(float)
        df = df[df.index < (pd.Timestamp(DEV_END) + pd.Timedelta(days=1)).tz_localize(NY)]   # belt and braces
        return df[~df.index.duplicated(keep="last")].sort_index()

    def _get(self, url: str, params: dict):
        failures = 0
        while True:
            self.limiter.wait()
            try:
                r = self.http.get(url, headers=self.headers, params=params, timeout=60)
            except requests.RequestException as e:
                failures += 1
                if failures > 8:
                    raise
                self.log(f"[minute] network error ({type(e).__name__}), retry {failures}/8")
                time.sleep(min(60, 5 * failures))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(10 if r.status_code == 429 else 5)
                continue
            r.raise_for_status()
            return r.json()


def load_daily_auction_bars(symbol: str, start: date = DEV_START, end: date = DEV_END,
                            cache_dir: Path | str = "~/alpha-bot/data/cache") -> pd.DataFrame:
    """Daily SIP bars (`adjustment=all`) for `symbol` over DEV, from the `BulkBars` cache.

    The daily `open` is the opening print and `close` the official closing-auction price
    (checked against minute bars: research/topics/intraday-literature.md → Intraday round 2), so these price auction
    (OPG / CLS) fills. Rows past `end` are dropped; ends past DEV raise `HoldoutViolation`.
    """
    _check_dev(start, end)
    import dotenv

    from alpha_bot.data.bulk import BulkBars
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    # Ask from the first SIP session (2016-01-04): a 2016-01-01 start misses manifests that begin
    # on 01-04 and would re-download, overwriting a shared cache file with a DEV-only copy.
    df = BulkBars(cache_dir=cache_dir).fetch([symbol], max(start, SIP_FIRST_SESSION), end)[symbol]
    df = df[(df.index >= pd.Timestamp(start)) & (df.index <= pd.Timestamp(end))]
    return df[df["volume"] > 0]


def load_minute_bars(symbol: str, start: date = DEV_START, end: date = DEV_END,
                     cache_dir: Path | str = DEFAULT_CACHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(gridded regular-session minute bars, calendar) for `symbol` over DEV. Loads `.env` keys."""
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    mb = MinuteBars(cache_dir=cache_dir)
    cal = mb.calendar()
    return session_grid(mb.fetch(symbol, start, end), cal), cal
