"""Point-in-time macro series from ALFRED (FRED's archive of every published vintage).

Revised macro data leak the future: today's UNRATE for 2008 includes later benchmark and
seasonal-factor revisions nobody knew in 2008. ALFRED keeps each value with the real-time
period during which it was the published number. `as_known_on(series, date)` returns the
series exactly as it was published on `date` — no later revisions, no observations released
after `date`.

Release lag: a vintage's `realtime_start` is its publication date (for UNRATE, the BLS
Employment Situation release, usually the first Friday of the month, 08:30 ET). So a value is
"known" from its release date on. `first_release_dates` gives, for each observation month, the
date it was first published; `decision_dates_after_release` maps those to the first trading
session strictly after the release (the C3 decision rule, `research/prereg/round4_growth_trend.md`).

Source: FRED API `fred/series/observations` with `realtime_start`/`realtime_end` and
`output_type=1` (one row per observation per real-time period). Needs a free `FRED_API_KEY`
(env or `~/alpha-bot/.env`). The key is only ever sent as a request parameter: it is never
logged, cached, or put into an error message (exceptions are re-raised without the URL).

Cache: `~/alpha-bot/data/cache/alfred/` (gitignored), one pickle per (series, realtime_end).
Downloads stop at real-time 2022-12-31 by default, so the cache holds nothing published in the
holdout. Evaluation helpers refuse dates ≥ 2023-01-01 unless `allow_holdout=True` (only a
logged final test, `backtest/holdout.py`, may pass it).

Tests inject a fake client (any object with `observations(series_id, realtime_start,
realtime_end) -> DataFrame`); no network or key needed.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from alpha_bot.backtest.research import HoldoutViolation

API_URL = "https://api.stlouisfed.org/fred/series/observations"
DEFAULT_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/alfred"))
HOLDOUT_START = pd.Timestamp("2023-01-01")
DEFAULT_REALTIME_END = pd.Timestamp("2022-12-31")
EARLIEST_REALTIME = "1776-07-04"        # ALFRED's documented minimum real-time date
OPEN_END = pd.Timestamp("2262-04-11")   # stands in for FRED's "9999-12-31" (still current)
PAGE = 100_000                          # FRED's max `limit`
COLUMNS = ["date", "realtime_start", "realtime_end", "value"]


class AlfredError(RuntimeError):
    """FRED API failure. The message never contains the request URL (it would carry the key)."""


def _check_date(date: Any, allow_holdout: bool) -> pd.Timestamp:
    d = pd.Timestamp(date).normalize()
    if d >= HOLDOUT_START and not allow_holdout:
        raise HoldoutViolation(
            f"{d.date()} is inside the locked holdout (starts {HOLDOUT_START.date()}); ALFRED evaluation helpers "
            "refuse it unless allow_holdout=True (CLAUDE.md §6).")
    return d


# ===================================================================== client (network)
class FredClient:
    """Minimal FRED API client for ALFRED vintages."""

    def __init__(self, api_key: str | None = None, session: requests.Session | None = None,
                 pause: float = 0.6, retries: int = 4) -> None:
        if api_key is None:
            import dotenv
            dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
            api_key = os.environ.get("FRED_API_KEY")
        if not api_key:
            raise AlfredError("FRED_API_KEY is not set (env or ~/alpha-bot/.env)")
        self._key = api_key
        self.session = session or requests.Session()
        self.pause = pause
        self.retries = retries

    def __repr__(self) -> str:                      # never show the key
        return "FredClient(api_key=***)"

    def _get(self, params: dict) -> dict:
        q = {**params, "api_key": self._key, "file_type": "json"}
        for attempt in range(self.retries + 1):
            try:
                r = self.session.get(API_URL, params=q, timeout=60)
            except requests.RequestException as e:   # message would include the URL → key
                raise AlfredError(f"FRED request failed ({type(e).__name__})") from None
            if r.status_code in (429, 500, 502, 503, 504) and attempt < self.retries:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code != 200:
                try:
                    msg = r.json().get("error_message", "")
                except ValueError:
                    msg = ""
                raise AlfredError(f"FRED API HTTP {r.status_code} for {params.get('series_id')}: {msg[:200]}")
            time.sleep(self.pause)
            return r.json()
        raise AlfredError("unreachable")

    def observations(self, series_id: str, realtime_start: str = EARLIEST_REALTIME,
                     realtime_end: str | pd.Timestamp = DEFAULT_REALTIME_END) -> pd.DataFrame:
        """Every (observation, real-time period) row of `series_id`, paginated."""
        rows: list[dict] = []
        offset = 0
        while True:
            j = self._get({"series_id": series_id, "realtime_start": str(realtime_start),
                           "realtime_end": str(pd.Timestamp(realtime_end).date()), "output_type": 1,
                           "limit": PAGE, "offset": offset, "sort_order": "asc"})
            obs = j.get("observations", [])
            rows.extend(obs)
            offset += len(obs)
            if not obs or offset >= int(j.get("count", 0)):
                break
        return parse_observations(rows)


def parse_observations(rows: list[dict]) -> pd.DataFrame:
    """FRED JSON rows → DataFrame[date, realtime_start, realtime_end, value] (missing '.' dropped)."""
    df = pd.DataFrame(rows, columns=COLUMNS)
    if df.empty:
        return pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c != "value" else float) for c in COLUMNS})
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    df["realtime_start"] = pd.to_datetime(df["realtime_start"])
    df["realtime_end"] = pd.to_datetime(df["realtime_end"].replace("9999-12-31", str(OPEN_END.date())))
    df = df.dropna(subset=["value"])
    return df.sort_values(["realtime_start", "date"]).reset_index(drop=True)[COLUMNS]


# ===================================================================== cache
def load_vintages(series_id: str, *, realtime_end: Any = DEFAULT_REALTIME_END, cache_dir: Path | str | None = None,
                  client: Any | None = None, refresh: bool = False, allow_holdout: bool = False,
                  log: Callable[[str], None] | None = None) -> pd.DataFrame:
    """All vintages of `series_id` published up to `realtime_end` (cached). Real-time periods that
    were still open at `realtime_end` are reported ending there (FRED clips them)."""
    end = _check_date(realtime_end, allow_holdout)
    d = Path(os.path.expanduser(str(cache_dir))) if cache_dir is not None else DEFAULT_CACHE
    p = d / f"{series_id}_rt{end.date()}.pkl"
    if p.exists() and not refresh:
        return pd.read_pickle(p)["data"]
    client = client or FredClient()
    (log or (lambda _m: None))(f"[alfred] downloading {series_id} vintages through {end.date()}")
    data = client.observations(series_id, EARLIEST_REALTIME, end)
    if data.empty:
        raise AlfredError(f"ALFRED returned no vintages for {series_id}")
    d.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    pd.to_pickle({"data": data, "series": series_id, "realtime_end": str(end.date()),
                  "fetched": datetime.now(UTC).isoformat(timespec="seconds")}, tmp)
    tmp.replace(p)
    return data


# ===================================================================== point-in-time queries
def as_known_on(series: pd.DataFrame | str, date: Any, *, allow_holdout: bool = False, **load_kw) -> pd.Series:
    """The series as published on `date` (observation date → value), using only vintages with
    realtime_start ≤ date ≤ realtime_end. Empty before the first vintage. `series` is a vintages
    frame (`load_vintages`) or a series id (loaded from the cache)."""
    d = _check_date(date, allow_holdout)
    v = load_vintages(series, allow_holdout=allow_holdout, **load_kw) if isinstance(series, str) else series
    name = series if isinstance(series, str) else "value"
    if len(v) and d > v["realtime_end"].max():
        raise ValueError(f"{d.date()} is after the last real-time date in these vintages "
                         f"({v['realtime_end'].max().date()}); download a later realtime_end")
    live = v[(v["realtime_start"] <= d) & (v["realtime_end"] >= d)]
    out = pd.Series(live["value"].to_numpy(dtype=float), index=pd.DatetimeIndex(live["date"]), name=name)
    if out.index.has_duplicates:
        raise ValueError(f"vintages overlap on {d.date()}: duplicate observations")
    return out.sort_index()


def vintage_dates(vintages: pd.DataFrame) -> pd.DatetimeIndex:
    """Every publication (revision or new data) date."""
    return pd.DatetimeIndex(sorted(vintages["realtime_start"].unique()))


def first_release_dates(vintages: pd.DataFrame) -> pd.Series:
    """Observation date → the date it was first published (its earliest realtime_start)."""
    s = vintages.groupby("date")["realtime_start"].min().sort_index()
    s.name = "first_release"
    return s


def new_data_release_dates(vintages: pd.DataFrame, after: Any | None = None) -> pd.DatetimeIndex:
    """Publication dates that added at least one new observation (e.g. each monthly jobs report;
    pure revision vintages excluded). `after` drops releases before that date."""
    rel = pd.DatetimeIndex(sorted(set(first_release_dates(vintages))))
    return rel[rel >= pd.Timestamp(after)] if after is not None else rel


def decision_dates_after_release(release_dates: pd.DatetimeIndex, calendar: pd.DatetimeIndex) -> pd.Series:
    """Release date → first session in `calendar` strictly after it (releases with no later session
    are dropped). Returned as a Series indexed by decision date, values = the release date."""
    cal = pd.DatetimeIndex(calendar).sort_values()
    pos = cal.searchsorted(pd.DatetimeIndex(release_dates), side="right")
    keep = pos < len(cal)
    dec = cal[pos[keep]]
    out = pd.Series(pd.DatetimeIndex(release_dates)[keep], index=dec, name="release")
    return out[~out.index.duplicated(keep="last")]
