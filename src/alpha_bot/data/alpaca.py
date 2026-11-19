"""Alpaca historical bars, with an on-disk cache.

Uses consolidated SIP data, which is free once it's more than 15 minutes old (see
research/topics/broker-alpaca-live.md). Bars are fully adjusted for splits and dividends, so buy-and-hold returns
approximate total return.

Daily bars are returned with unadjusted splits repaired (`data/corporate_actions.py`):
Alpaca's adjusted series sometimes leaves a split in place (BIL's 1-for-2 reverse split on
2017-11-30 shows as +100%). A clean-ratio jump is repaired when Alpaca's corporate-actions
feed confirms a split on that date, or when the instrument is too quiet to move that much
(cash ETFs). Repairs are logged and kept in `AlpacaDataSource.repairs`. Hand-listed non-split
defects (`corporate_actions.KNOWN_BAR_PATCHES`: XLF 2016, EWA 2019-03-06) are fixed too
(`AlpacaDataSource.patches`). The on-disk cache
keeps Alpaca's bars as delivered, written atomically.
"""
from __future__ import annotations

import hashlib
import os
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpha_bot.config import Settings, load_settings
from alpha_bot.core.types import Timeframe
from alpha_bot.data.corporate_actions import (
    SplitRepair,
    apply_known_bar_patches,
    fetch_split_actions,
    repair_unadjusted_splits,
    split_candidates,
)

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
    def __init__(self, settings: Settings | None = None, cache_dir: Path | None = DEFAULT_CACHE,
                 client=None, split_lookup: Callable[[str], pd.DataFrame | None] | None = None,
                 repair_splits: bool = True, log: Callable[[str], None] | None = print) -> None:
        s = settings or load_settings()
        self.headers = {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}
        self.client = client or StockHistoricalDataClient(s.api_key, s.secret_key)
        self.cache_dir = cache_dir
        self.repair_splits = repair_splits
        self.split_lookup = split_lookup or self._fetch_splits
        self.log = log or (lambda _m: None)
        self.repairs: list[SplitRepair] = []
        self.patches: list[dict] = []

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
        if self.repair_splits and timeframe is Timeframe.DAY:
            out = {sym: self._repair(sym, bars) for sym, bars in out.items()}
        return out

    def _fetch_splits(self, sym: str) -> pd.DataFrame | None:
        try:
            return fetch_split_actions(self.headers, [sym], datetime(2016, 1, 1).date(), datetime.now(UTC).date())
        except Exception as e:  # noqa: BLE001 - evidence is optional; the quiet-instrument rule still applies
            self.log(f"[split-repair] corporate actions for {sym} unavailable ({type(e).__name__})")
            return None

    def _repair(self, sym: str, bars: pd.DataFrame) -> pd.DataFrame:
        if bars.empty:
            return bars
        if split_candidates(bars):
            bars, reps = repair_unadjusted_splits(bars, symbol=sym, splits=self.split_lookup(sym), log=self.log)
            self.repairs += reps
        bars, applied = apply_known_bar_patches(bars, sym, log=self.log)   # XLF 2016, EWA 2019; no-op elsewhere
        self.patches += applied
        return bars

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
            tmp = p.with_name(f".{p.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
            bars.to_pickle(tmp)
            os.replace(tmp, p)
