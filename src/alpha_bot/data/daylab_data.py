"""Market data for the day-trade lab (execution/daylab.py): live operation, not research.

Two things are needed, both read-only:

- **Late-session minute bars** (`window_bars`): the last `minutes` minutes before each session's
  close, for the 15:00 → decision-time return of today and of the previous ~252 sessions (the
  sell-off threshold). Default feed **IEX**: the free Alpaca plan serves SIP only once it's 15+
  minutes old, so a 15:30 decision can't see SIP bars after ~15:15 (research/topics/broker-alpaca-live.md → Alpaca
  market
  data plans). The threshold history uses the *same* feed as today's signal so the quantile compares
  like with like. Completed months are cached as small pickles under ``<cache>/<SYM>_<feed>_<YYYY-MM>.pkl``
  (only the window minutes are kept); the current month is always re-fetched.
- **Daily SIP bars, unadjusted** (`auction_bars`): the daily ``open`` is the opening-auction print and
  ``close`` the official closing-auction price (checked in research/topics/intraday-literature.md → Intraday round 2).
  Raw
  (`adjustment=raw`) because paper fills are raw prices. Requested only for sessions that closed
  30+ minutes ago, which the free plan allows.

This is a live data path (like data/live.py): it reads recent data to make today's decision and to
measure fills. It never evaluates a strategy on 2023+ data, so the research holdout rule doesn't
apply; data/minute.py (research) keeps its DEV-only guard.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from alpha_bot.data import cache_format
from alpha_bot.data.bulk import RateLimiter

BARS_URL = "https://data.alpaca.markets/v2/stocks/bars"
NY = ZoneInfo("America/New_York")


class LabData(Protocol):
    def window_bars(self, symbol: str, sessions: list, minutes: int, until: datetime, feed: str) -> pd.DataFrame:
        """1-minute bars (index = tz-aware NY bar *start*, column ``close``) with
        ``close - minutes <= start < close`` of each `SessionInfo` in `sessions`, and start < `until`."""
        ...

    def auction_bars(self, symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
        """symbol → daily SIP bars (raw) indexed by session date, columns ``open``, ``close``."""
        ...


def restrict_to_windows(bars: pd.DataFrame, sessions: list, minutes: int, until: datetime | None = None
                        ) -> pd.DataFrame:
    """Keep bars whose start lies in [close − minutes, close) of one of `sessions` (and < `until`)."""
    if bars.empty:
        return bars
    keep = pd.Series(False, index=bars.index)
    for s in sessions:
        lo = pd.Timestamp(s.close) - pd.Timedelta(minutes=minutes)
        keep |= (bars.index >= lo) & (bars.index < pd.Timestamp(s.close))
    out = bars[keep.to_numpy()]
    if until is not None:
        out = out[out.index < pd.Timestamp(until)]
    return out


class AlpacaLabData:
    def __init__(self, settings, cache_dir: Path | str = "data/cache/daylab", per_minute: int = 150,
                 session: requests.Session | None = None, log: Callable[[str], None] | None = print,
                 now: Callable[[], datetime] | None = None) -> None:
        self.headers = {"APCA-API-KEY-ID": settings.api_key, "APCA-API-SECRET-KEY": settings.secret_key}
        self.cache_dir = Path(os.path.expanduser(str(cache_dir)))
        cache_format.ensure(self.cache_dir, "daylab", log=log)   # M8: never read a cache another release wrote
        self.limiter = RateLimiter(per_minute)
        self.http = session or requests.Session()
        self.log = log or (lambda _m: None)
        self._now = now or (lambda: datetime.now(NY))
        self.requests_made = 0

    # ------------------------------------------------------------ HTTP
    def _get(self, params: dict) -> dict:
        failures = 0
        while True:
            self.limiter.wait()
            self.requests_made += 1
            try:
                r = self.http.get(BARS_URL, headers=self.headers, params=params, timeout=60)
            except requests.RequestException as e:
                failures += 1
                if failures > 5:
                    raise
                self.log(f"[daylab-data] network error ({type(e).__name__}), retry {failures}/5")
                time.sleep(min(30, 3 * failures))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                failures += 1
                if failures > 8:
                    r.raise_for_status()
                time.sleep(10 if r.status_code == 429 else 3)
                continue
            r.raise_for_status()
            return r.json()

    def _bars(self, symbols: list[str], timeframe: str, start: datetime, end: datetime, feed: str,
              adjustment: str) -> dict[str, pd.DataFrame]:
        params = {"symbols": ",".join(symbols), "timeframe": timeframe, "start": start.isoformat(),
                  "end": end.isoformat(), "adjustment": adjustment, "feed": feed, "limit": 10000}
        rows: dict[str, list[dict]] = {s: [] for s in symbols}
        token = None
        while True:
            j = self._get(dict(params, **({"page_token": token} if token else {})))
            for s, bars in (j.get("bars") or {}).items():
                rows.setdefault(s, []).extend(bars)
            token = j.get("next_page_token")
            if not token:
                break
        out = {}
        for s, rr in rows.items():
            if not rr:
                out[s] = pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                                      index=pd.DatetimeIndex([], tz=NY))
                continue
            df = pd.DataFrame(rr).rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
            df.index = pd.DatetimeIndex(pd.to_datetime(df.pop("t"), utc=True)).tz_convert(NY)
            df = df[[c for c in ("open", "high", "low", "close", "volume") if c in df.columns]].astype(float)
            out[s] = df[~df.index.duplicated(keep="last")].sort_index()
        return out

    # ------------------------------------------------------------ LabData
    def window_bars(self, symbol, sessions, minutes, until, feed="iex"):
        today = self._now().date()
        by_month: dict[pd.Period, list] = {}
        for s in sessions:
            by_month.setdefault(pd.Period(s.date, freq="M"), []).append(s)
        parts = []
        for month, ss in sorted(by_month.items()):
            complete = month.end_time.date() < today
            p = self.cache_dir / f"{symbol}_{feed}_{month}.pkl"
            if complete and p.exists():
                df = pd.read_pickle(p)
            else:
                start = datetime.combine(month.start_time.date(), datetime.min.time(), NY)
                end = min(datetime.combine(month.end_time.date() + timedelta(days=1), datetime.min.time(), NY),
                          until)
                raw = self._bars([symbol], "1Min", start, end, feed, "raw")[symbol]
                df = restrict_to_windows(raw, ss if not complete else _month_sessions(sessions, month), minutes)
                if complete:
                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    df.to_pickle(p)
            parts.append(restrict_to_windows(df, ss, minutes, until))
        if not parts:
            return pd.DataFrame(columns=["close"], index=pd.DatetimeIndex([], tz=NY))
        out = pd.concat(parts).sort_index()
        return out[~out.index.duplicated(keep="last")]

    def auction_bars(self, symbols, start, end):
        s = datetime.combine(start, datetime.min.time(), NY)
        e = min(datetime.combine(end + timedelta(days=1), datetime.min.time(), NY),
                self._now() - timedelta(minutes=16))           # free plan: SIP must be 15+ minutes old
        if e <= s:
            return {}
        got = self._bars(sorted(set(symbols)), "1Day", s, e, "sip", "raw")
        out = {}
        for sym, df in got.items():
            if df.empty:
                continue
            df = df.copy()
            df.index = pd.DatetimeIndex(df.index.tz_convert(NY).date)
            out[sym] = df[["open", "close"]]
        return out


def _month_sessions(sessions: list, month: pd.Period) -> list:
    return [s for s in sessions if pd.Period(s.date, freq="M") == month]
