"""Daily risk-free (3-month T-bill) returns for excess-of-T-bill Sharpe ratios.

The house Sharpe convention is rf = 0. That flatters books that sit partly in T-bills: at a
5% T-bill yield a half-cash book earns about 2.5%/yr with almost no volatility and looks
"skilled" (research/topics/results-round5.md → Round 5). Every report now shows Sharpe in excess of T-bills next
to the rf = 0 figure. This module supplies the T-bill series.

The rate is an *evaluation* input, not a signal, so point-in-time vintages don't matter.

- `tbill_returns(index)`: research windows ending ≤ 2022-12-31. Built from longhist's `CASH`
  index (FRED DTB3, bond-equivalent yield accrued daily on the previous observation;
  `longhist.cash_index`), forward-filled onto `index`, so the return on day t is the interest
  earned from the previous date in `index` to t. That is exactly the return of holding the
  `CASH` column of a longhist panel. `download=False` (the default inside harness code) reads
  the longhist cache only and returns None if it's missing, so offline tests and CI never hit
  the network.
- `recent_tbill_returns(index)`: live / paper / holdout-evaluation use (any dates). FRED DTB3
  from the FRED API (free `FRED_API_KEY` from env or `~/alpha-bot/.env`; the key is never
  logged), cached under `data/cache/riskfree/` and refreshed once a day. Fallbacks in order:
  the keyless fredgraph CSV, then the BIL total-return closes you pass in. With
  `ALPHA_BOT_RF_OFFLINE` set (the test suite sets it) nothing is downloaded.
- `rf_from_levels(levels, index)`: the same alignment for any total-return level series
  (CASH, BIL adjusted closes).
"""
from __future__ import annotations

import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.data import longhist

RESEARCH_END = pd.Timestamp("2022-12-31")
DEFAULT_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/riskfree"))
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"
SERIES = longhist.CASH_SERIES    # DTB3
NO_NETWORK_ENV = "ALPHA_BOT_RF_OFFLINE"   # set (tests do) → recent rates come from the cache only
PLAIN_ENGLISH = "return per unit of risk, after counting the interest cash earns"


def _as_index(index: Any) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()


def rf_from_levels(levels: pd.Series, index: Any) -> pd.Series:
    """Per-period returns of a total-return level series, forward-filled onto `index`.

    The first date of `index` gets the accrual since the last level before it (NaN if there
    is none). Dates past the last level are NaN, not extrapolated."""
    idx = _as_index(index)
    lv = pd.Series(levels).dropna().astype(float).sort_index()
    lv.index = _as_index(lv.index)
    lv = lv[~lv.index.duplicated(keep="last")]
    if lv.empty or idx.empty:
        return pd.Series(float("nan"), index=idx, dtype=float, name="rf")
    prev = lv.loc[:idx[0] - pd.Timedelta(days=1)]
    base = pd.Series([prev.iloc[-1]], index=[prev.index[-1]]) if len(prev) else pd.Series(dtype=float)
    on = lv.reindex(lv.index.union(idx)).ffill().reindex(idx)
    on[idx > lv.index[-1]] = float("nan")
    full = pd.concat([base, on])
    out = full.pct_change().iloc[len(base):]
    if not len(base):
        out.iloc[0] = float("nan")
    out.index = idx
    return out.rename("rf")


def dtb3_levels(dtb3: pd.Series) -> pd.Series:
    """FRED DTB3 (percent, discount basis) → T-bill total-return level (longhist.cash_index)."""
    s = pd.Series(dtb3).dropna()
    return longhist.cash_index(s, s.index.max())["close"]


def tbill_returns(index: Any, *, download: bool = False, cache_dir: Path | str | None = None,
                  downloader: Any = None) -> pd.Series | None:
    """Daily T-bill return on each date of `index` (all ≤ 2022-12-31), from longhist CASH.

    Returns None if the DTB3 cache is missing and `download` is False. Raises
    `HoldoutViolation` (via longhist) for dates in the holdout: use `recent_tbill_returns`."""
    idx = _as_index(index)
    if idx.empty:
        return pd.Series(dtype=float, name="rf")
    if not download and downloader is None:
        cache = Path(os.path.expanduser(str(cache_dir))) if cache_dir is not None else longhist.DEFAULT_CACHE
        if not (cache / f"fred_{SERIES}.pkl").exists():
            return None
    cash = longhist.load_long_history([longhist.CASH], end=idx.max(), cache_dir=cache_dir,
                                      downloader=downloader)[longhist.CASH]
    return rf_from_levels(cash["close"], idx)


# ===================================================================== recent (live / paper)
def _load_env() -> None:
    try:
        import dotenv
        dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    except ImportError:   # pragma: no cover - python-dotenv is a dependency
        pass


def fetch_fred_api(series: str, api_key: str | None = None, session: Any = None) -> pd.Series:
    """Full history of a FRED series from the keyed FRED API (current vintage). Errors never include the URL/key."""
    import requests

    if api_key is None:
        _load_env()
        api_key = os.environ.get("FRED_API_KEY")
    if not api_key:
        raise RuntimeError("FRED_API_KEY is not set")
    sess = session or requests.Session()
    try:
        r = sess.get(FRED_API_URL, params={"series_id": series, "api_key": api_key, "file_type": "json",
                                           "observation_start": "1900-01-01"}, timeout=60)
    except requests.RequestException as e:
        raise RuntimeError(f"FRED request failed ({type(e).__name__})") from None
    if r.status_code != 200:
        raise RuntimeError(f"FRED API HTTP {r.status_code} for {series}")
    obs = r.json().get("observations", [])
    s = pd.Series({pd.Timestamp(o["date"]): pd.to_numeric(o["value"], errors="coerce") for o in obs}, dtype=float)
    return s.dropna().sort_index().rename(series)


def fetch_dtb3_api(api_key: str | None = None, session: Any = None) -> pd.Series:
    """Full DTB3 history from the FRED API (current vintage). Errors never include the URL/key."""
    return fetch_fred_api(SERIES, api_key, session)


def load_recent_dtb3(*, cache_dir: Path | str | None = None, max_age_hours: float = 20.0,
                     fetchers: list[Callable[[], pd.Series]] | None = None,
                     log: Callable[[str], None] | None = None) -> pd.Series | None:
    """DTB3 through the latest FRED print: cached copy if fresh, else the first fetcher that works
    (FRED API, then the keyless fredgraph CSV). A stale cache is better than nothing."""
    log = log or (lambda _m: None)
    d = Path(os.path.expanduser(str(cache_dir))) if cache_dir is not None else DEFAULT_CACHE
    p = d / f"{SERIES}.pkl"
    cached = None
    if p.exists():
        blob = pd.read_pickle(p)
        cached = blob["data"]
        age = datetime.now(UTC) - datetime.fromisoformat(blob["fetched"])
        if age.total_seconds() < max_age_hours * 3600:
            return cached
    if fetchers is None and os.environ.get(NO_NETWORK_ENV):
        fetchers = []          # tests / offline: cache only
    if fetchers is None:
        fetchers = [fetch_dtb3_api, lambda: longhist.Downloader(pause=0.0, retries=1).fred(SERIES)]
    for f in fetchers:
        try:
            s = f()
        except Exception as e:  # noqa: BLE001 - fall through to the next source
            log(f"[riskfree] DTB3 source failed: {type(e).__name__}")
            continue
        if s is not None and len(s):
            d.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            pd.to_pickle({"data": s, "fetched": datetime.now(UTC).isoformat(timespec="seconds")}, tmp)
            tmp.replace(p)
            return s
    return cached


def recent_tbill_returns(index: Any, *, bil_close: pd.Series | None = None, dtb3: pd.Series | None = None,
                         cache_dir: Path | str | None = None, log: Callable[[str], None] | None = None
                         ) -> tuple[pd.Series | None, str]:
    """(daily T-bill return on each date of `index`, source label) for any dates, live included.

    Source order: `dtb3` if given, else FRED DTB3 (`load_recent_dtb3`); if DTB3 doesn't cover the
    window, `bil_close` (BIL closes adjusted for dividends, i.e. total return). The last DTB3
    print is carried forward up to 7 calendar days (FRED publishes with a lag of a day or two).
    Returns (None, "none") if nothing works. Never raises."""
    idx = _as_index(index)
    try:
        s = dtb3 if dtb3 is not None else load_recent_dtb3(cache_dir=cache_dir, log=log)
        if s is not None and len(s) and len(idx):
            s = pd.Series(s).dropna().sort_index()
            last = s.index.max()
            if s.index.min() < idx[0] and last >= idx.max() - pd.Timedelta(days=7):
                if last < idx.max():   # carry the latest yield to the end of the window
                    s = pd.concat([s, pd.Series([s.iloc[-1]], index=[idx.max()])])
                return rf_from_levels(dtb3_levels(s), idx), "FRED DTB3"
        if bil_close is not None and len(pd.Series(bil_close).dropna()) > 1:
            return rf_from_levels(bil_close, idx), "BIL total return"
    except Exception as e:  # noqa: BLE001 - an evaluation metric must never break a run
        (log or (lambda _m: None))(f"[riskfree] failed: {type(e).__name__}: {e}")
    return None, "none"
