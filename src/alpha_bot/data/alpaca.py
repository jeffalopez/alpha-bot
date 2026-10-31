"""Alpaca historical bars, with an on-disk cache.

Uses consolidated SIP data, which is free once it's more than 15 minutes old (see
RESEARCH.md). Bars are fully adjusted for splits and dividends, so buy-and-hold returns
approximate total return.
"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpha_bot.config import Settings, load_settings
from alpha_bot.core.types import Timeframe

_TF = {
    Timeframe.MINUTE: TimeFrame(1, TimeFrameUnit.Minute),
    Timeframe.FIVE_MINUTE: TimeFrame(5, TimeFrameUnit.Minute),
    Timeframe.HOUR: TimeFrame(1, TimeFrameUnit.Hour),
    Timeframe.DAY: TimeFrame(1, TimeFrameUnit.Day),
    Timeframe.WEEK: TimeFrame(1, TimeFrameUnit.Week),
}
COLUMNS = ["open", "high", "low", "close", "volume"]
DEFAULT_CACHE = Path("data/cache")


class AlpacaDataSource:
    def __init__(self, settings: Settings | None = None, cache_dir: Path | None = DEFAULT_CACHE) -> None:
        s = settings or load_settings()
        self.client = StockHistoricalDataClient(s.api_key, s.secret_key)
        self.cache_dir = cache_dir

    def get_bars(
        self, symbols: list[str], timeframe: Timeframe, start: datetime, end: datetime
    ) -> dict[str, pd.DataFrame]:
        # Free plan: SIP data must be >15 minutes old.
        end = min(end, datetime.now(UTC) - timedelta(minutes=16))
        out: dict[str, pd.DataFrame] = {}
        missing: list[str] = []
        for sym in symbols:
            cached = self._read_cache(sym, timeframe, start, end)
            if cached is not None:
                out[sym] = cached
            else:
                missing.append(sym)
        if missing:
            req = StockBarsRequest(
                symbol_or_symbols=missing, timeframe=_TF[timeframe], start=start, end=end,
                adjustment=Adjustment.ALL, feed=DataFeed.SIP,
            )
            df = self.client.get_stock_bars(req).df
            for sym in missing:
                if df.empty or sym not in df.index.get_level_values(0):
                    out[sym] = pd.DataFrame(columns=COLUMNS)
                    continue
                bars = df.xs(sym, level=0)[COLUMNS].sort_index()
                out[sym] = bars
                self._write_cache(sym, timeframe, start, end, bars)
        return out

    def _cache_path(self, sym: str, tf: Timeframe, start: datetime, end: datetime) -> Path | None:
        if self.cache_dir is None:
            return None
        # Key on the calendar day of `end` so repeated runs on the same day reuse the cache.
        key = hashlib.sha1(f"{sym}|{tf}|{start.date()}|{end.date()}".encode()).hexdigest()[:16]
        return self.cache_dir / f"{sym}_{tf.value}_{key}.pkl"

    def _read_cache(self, sym, tf, start, end) -> pd.DataFrame | None:
        p = self._cache_path(sym, tf, start, end)
        return pd.read_pickle(p) if p and p.exists() else None

    def _write_cache(self, sym, tf, start, end, bars: pd.DataFrame) -> None:
        p = self._cache_path(sym, tf, start, end)
        if p:
            p.parent.mkdir(parents=True, exist_ok=True)
            bars.to_pickle(p)
