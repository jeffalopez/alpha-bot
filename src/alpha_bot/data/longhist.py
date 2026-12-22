"""Long daily price history (pre-2016) for ETF-level robustness checks.

Alpaca's SIP history starts 2016-01-04, so DEV (2016–2022) can't show how an ETF strategy
behaves through 2000–02 or 2008. This module loads free long history back to each ETF's
inception (SPY 1993-01-29), optionally extended further back with mutual-fund or index
proxies, plus a T-bill cash index. See research/topics/long-history-data.md → "Long price history (pre-2016)".

Sources (free, no API key):
- **Yahoo Finance chart API** (`query1.finance.yahoo.com/v8/finance/chart`): daily OHLCV,
  split-adjusted, plus dividend events. Unofficial and for personal research only (Yahoo's
  terms forbid redistribution). We never redistribute: data stays in the gitignored cache.
- **FRED DTB3** (3-month T-bill, secondary market, discount basis) for the `CASH` series.
  Public domain (US government data).

Adjustment: total return, computed here from Yahoo's split-adjusted OHLC and its dividend
events: each bar before an ex-date is multiplied by `1 − D / close_(ex−1)` (the CRSP /
Yahoo method). Factors use only dividends with ex-date ≤ `end`, and are normalized so the
adjusted close equals the actual close on the last returned date. So nothing after `end`
leaks into the series, not even a scale factor. Volume is left as split-adjusted shares.

Holdout guard: `end` ≥ 2023-01-01 raises `HoldoutViolation` unless `allow_holdout=True`.
Research code must never pass it; only `backtest/holdout.py`-style final tests may.

`CASH` is a synthetic total-return index of 3-month T-bills: daily accrual at the previous
day's bond-equivalent yield, OHLC all equal to the index, volume 0.

`VIX` is the Cboe VIX index close from **FRED VIXCLS** (public domain, from 1990-01-02):
OHLC all equal to the close, volume 0. It is a *signal* series, not tradable. On a panel it is
aligned to the ETFs' calendar without forward-filling (a day FRED lacks stays NaN). The same
holdout guard applies (no row ≥ 2023-01-01 without `allow_holdout`).

Proxies (`extend=True`): before an ETF's first bar, returns come from a proxy (mostly
Vanguard index mutual funds), chain-linked onto the ETF's first close. Mutual funds price
once a day at NAV, so open = high = low = close for those rows. With the vector engine
(decide at close t, fill at open t+1) that means a fill at the next day's NAV: a one-day
delay, which is conservative. `meta["spliced"]` records each splice date.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from alpha_bot.backtest.research import HoldoutViolation  # same class the DEV harness raises
from alpha_bot.backtest.vector import FIELDS, Panels

HOLDOUT_START = pd.Timestamp("2023-01-01")
DEFAULT_END = pd.Timestamp("2022-12-31")   # last allowed date without allow_holdout
DEFAULT_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/longhist"))
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
KEYLESS_ONLY_ENV = "ALPHA_BOT_FRED_KEYLESS"     # set (tests, offline drills): skip the keyed API
CASH = "CASH"
CASH_SERIES = "DTB3"
VIX = "VIX"
VIX_SERIES = "VIXCLS"
USER_AGENT = "Mozilla/5.0 (alpha-bot research; personal use)"


@dataclass(frozen=True)
class Proxy:
    ticker: str
    note: str
    price_only: bool = False       # index without dividends: understates total return


# Pre-inception proxies (Yahoo tickers). Chosen for tracking quality; see research/topics/long-history-data.md.
# No proxy for GLD or DBC: the free candidates (GC=F front-month futures, ^SPGSCI spot index)
# track badly. BIL/SHY: use CASH (DTB3) or VFISX respectively.
PROXIES: dict[str, Proxy] = {
    "SPY": Proxy("VFINX", "Vanguard 500 Index Investor (S&P 500), Yahoo from 1980"),
    "QQQ": Proxy("^NDX", "Nasdaq-100 price index (no dividends, ~0.5-1%/yr understated)", price_only=True),
    "IWM": Proxy("NAESX", "Vanguard Small-Cap Index (Russell 2000 until 2003, then MSCI/CRSP small cap)"),
    "EFA": Proxy("VGTSX", "Vanguard Total International Stock Index (includes ~15-20% EM)"),
    "EEM": Proxy("VEIEX", "Vanguard Emerging Markets Stock Index, from 1994"),
    "TLT": Proxy("VUSTX", "Vanguard Long-Term Treasury (active, ~15-20y duration vs TLT ~17y)"),
    "IEF": Proxy("VFITX", "Vanguard Intermediate-Term Treasury (active, ~5-6y duration vs IEF ~7.5y)"),
    "AGG": Proxy("VBMFX", "Vanguard Total Bond Market Index, from 1986"),
    "VNQ": Proxy("VGSIX", "Vanguard REIT Index (VNQ's own mutual-fund share class), from 1996"),
    "SHY": Proxy("VFISX", "Vanguard Short-Term Treasury (active, ~2y duration)"),
}


# ===================================================================== downloader (network)
class Downloader:
    """Raw downloads. Tests inject a fake with the same two methods."""

    def __init__(self, session: requests.Session | None = None, pause: float = 1.0, retries: int = 4) -> None:
        self._own_session = session is None      # an injected session (tests) never goes to the keyed API
        self.session = session or requests.Session()
        self.pause = pause
        self.retries = retries

    def _get(self, url: str, params: dict) -> requests.Response:
        for attempt in range(self.retries + 1):
            r = self.session.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < self.retries:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            time.sleep(self.pause)
            return r
        raise RuntimeError("unreachable")

    def yahoo(self, symbol: str) -> dict:
        """Full daily history as Yahoo's chart JSON ("result"[0])."""
        r = self._get(YAHOO_URL.format(symbol=symbol), {
            "period1": 0, "period2": int(time.time()), "interval": "1d", "events": "div,split",
            "includeAdjustedClose": "true"})
        j = r.json()["chart"]
        if j.get("error") or not j.get("result"):
            raise ValueError(f"Yahoo has no data for {symbol!r}: {j.get('error')}")
        return j["result"][0]

    def fred(self, series: str) -> pd.Series:
        """A FRED series: the keyed FRED API first when ``FRED_API_KEY`` is set (2026-12-20: the keyless fredgraph
        CSV answered 403 from Akamai to this Mac), else / then the keyless CSV. Same values: both serve FRED's
        current vintage; the key never appears in an error or a log."""
        from alpha_bot.data import riskfree

        if self._own_session and not os.environ.get(KEYLESS_ONLY_ENV):
            try:
                return riskfree.fetch_fred_api(series, session=self.session)
            except Exception:  # noqa: BLE001 - no key, HTTP error, network: the keyless CSV is the fallback
                pass
        r = self._get(FRED_URL, {"id": series})
        from io import StringIO
        df = pd.read_csv(StringIO(r.text))
        s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
        s.index = pd.to_datetime(df.iloc[:, 0])
        return s.dropna().rename(series)


# ===================================================================== parsing / adjustment
def parse_yahoo(result: dict) -> tuple[pd.DataFrame, pd.Series]:
    """Yahoo chart JSON → (split-adjusted OHLCV by session date, dividends by ex-date)."""
    tz = result.get("meta", {}).get("exchangeTimezoneName", "America/New_York")
    ts = result.get("timestamp") or []
    q = result["indicators"]["quote"][0]
    idx = pd.DatetimeIndex(pd.to_datetime(ts, unit="s", utc=True)).tz_convert(tz).normalize().tz_localize(None)
    bars = pd.DataFrame({f: pd.to_numeric(pd.Series(q.get(f, [None] * len(ts))), errors="coerce").to_numpy()
                         for f in FIELDS}, index=idx).astype(float)
    bars = bars[~bars.index.duplicated(keep="last")].sort_index()
    divs = (result.get("events") or {}).get("dividends") or {}
    d = pd.Series({pd.Timestamp(int(v["date"]), unit="s", tz="UTC").tz_convert(tz).normalize().tz_localize(None):
                   float(v["amount"]) for v in divs.values()}, dtype=float).sort_index()
    d = d.groupby(level=0).sum()
    return bars, d


def clean_ohlc(bars: pd.DataFrame) -> pd.DataFrame:
    """Drop bars without a positive close; fill missing O/H/L from the close; enforce L ≤ O,C ≤ H."""
    b = bars.copy()
    b = b[b["close"] > 0]
    for f in ("open", "high", "low"):
        b[f] = b[f].where(b[f] > 0, b["close"])
    b["high"] = b[["open", "high", "low", "close"]].max(axis=1)
    b["low"] = b[["open", "high", "low", "close"]].min(axis=1)
    b["volume"] = b["volume"].fillna(0.0)
    return b


def repair_dividend_dates(close: pd.Series, dividends: pd.Series, min_yield: float = 0.025,
                          lookback_days: int = 30, tol: float = 0.35,
                          min_sigmas: float = 4.0) -> tuple[pd.Series, list[tuple]]:
    """Move large distributions that Yahoo dated after the real ex-date.

    Yahoo sometimes stamps a mutual fund's distribution with a later (pay/record) date, e.g.
    VUSTX's 6.4% Dec-1992 distribution sits on 12-31 while the NAV dropped 5.7% on 12-11.
    Unrepaired, that's a fake −5.7% day and a fake +6.8% day. For distributions ≥ `min_yield`
    of the prior close whose recorded date shows no matching drop, move it to the day within
    the prior `lookback_days` whose price change best matches −yield (within `tol`·yield),
    but only if the yield is ≥ `min_sigmas` daily standard deviations of the other days in
    that window (so a volatile market day is never mistaken for the distribution).
    Small distributions can't be told apart from market noise and are left alone.
    Returns (dividends, [(old_date, new_date, yield)])."""
    r = close.pct_change()
    out, moved = dividends.copy(), []
    for ex, amt in dividends.items():
        prior = close.loc[:ex - pd.Timedelta(days=1)]
        if prior.empty:
            continue
        y = amt / float(prior.iloc[-1])
        if y < min_yield or (ex in r.index and r[ex] <= -(1 - tol) * y):
            continue
        win = r.loc[ex - pd.Timedelta(days=lookback_days):ex - pd.Timedelta(days=1)].dropna()
        err = (win + y).abs()
        if len(win) < 5 or err.min() > tol * y:
            continue
        new = err.idxmin()
        if win.drop(new).std() * min_sigmas > y:   # drop doesn't stand out from normal daily moves
            continue
        out = out.drop(ex)
        out.loc[new] = out.get(new, 0.0) + amt
        moved.append((str(ex.date()), str(new.date()), round(y, 4)))
    return out.sort_index(), moved


def dividend_factors(close: pd.Series, dividends: pd.Series) -> pd.Series:
    """Backward total-return factor per bar: product over later ex-dates of (1 − D/prev close).
    The last bar's factor is 1."""
    f = pd.Series(1.0, index=close.index)
    for ex, amt in dividends.items():
        prior = close.loc[:ex - pd.Timedelta(days=1)]
        if prior.empty or amt <= 0:
            continue
        ratio = 1.0 - amt / float(prior.iloc[-1])
        if not 0.5 < ratio < 1.0:       # bad dividend record (> 50% of price): ignore it
            continue
        f.loc[f.index < ex] *= ratio
    return f


def total_return_bars(bars: pd.DataFrame, dividends: pd.Series, end: pd.Timestamp) -> pd.DataFrame:
    """Clip to ≤ end, then apply dividend factors from ex-dates ≤ end (last close unchanged)."""
    b = clean_ohlc(bars.loc[:end])
    if b.empty:
        return b
    divs, moved = repair_dividend_dates(b["close"], dividends.loc[b.index[0] + pd.Timedelta(days=1):b.index[-1]])
    f = dividend_factors(b["close"], divs)
    for c in ("open", "high", "low", "close"):
        b[c] = b[c] * f
    if moved:
        b.attrs["dividend_dates_repaired"] = moved
    return b


def accrued_income_close(bars: pd.DataFrame, dividends: pd.Series, end: pd.Timestamp,
                         income_max_yield: float = 0.015) -> pd.Series:
    """Total-return close for a daily-accrual bond mutual fund (e.g. VUSTX), with income spread over time.

    Vanguard bond funds declare income daily and pay it monthly, so the NAV does not drop on the
    distribution date, and Yahoo dates those distributions on the month's last session. The standard
    `total_return_bars` then books a whole month of income on that one day: harmless for monthly
    returns, wrong for any within-month timing study (LAB-TME prereg §8). Here a distribution below
    `income_max_yield` of the prior close is income: each later session accrues the *previous*
    income distribution's yield × calendar days since the prior session ÷ calendar days that
    distribution covered (known at each close: no look-ahead). Larger ones (capital gains, with a
    real NAV drop) keep the ex-date factor (with `repair_dividend_dates`). Last close = actual close.
    """
    b = clean_ohlc(bars.loc[:end])
    if b.empty:
        return b["close"]
    c = b["close"]
    divs = dividends.loc[b.index[0] + pd.Timedelta(days=1):b.index[-1]]
    prev_close = pd.Series([float(c.asof(d - pd.Timedelta(days=1))) for d in divs.index], index=divs.index)
    yld = divs / prev_close
    income = yld[yld < income_max_yield].dropna()
    big = divs[(yld >= income_max_yield).to_numpy()]
    big, _ = repair_dividend_dates(c, big)
    f = dividend_factors(c, big)
    adj = c * f
    r = adj.pct_change().fillna(0.0)
    days = c.index.to_series().diff().dt.days.fillna(0.0)
    acc = pd.Series(0.0, index=c.index)
    inc_dates = list(income.index)
    for i, d in enumerate(inc_dates):
        span_start = inc_dates[i - 1] if i > 0 else d - pd.Timedelta(days=30)
        span = max((d - span_start).days, 1)
        nxt = inc_dates[i + 1] if i + 1 < len(inc_dates) else c.index[-1] + pd.Timedelta(days=1)
        sel = (c.index > d) & (c.index <= nxt)
        acc[sel] = float(income[d]) * days[sel] / span
    level = (1 + r + acc).cumprod()
    return level / level.iloc[-1] * float(c.iloc[-1])


def cash_index(dtb3: pd.Series, end: pd.Timestamp) -> pd.DataFrame:
    """3-month T-bill total-return index (starts at 100) from FRED DTB3 (percent, discount basis).

    Daily accrual between consecutive observations uses the earlier day's bond-equivalent
    yield, `365·d / (360 − 91·d)`, times calendar days / 365. Known at each close (no look-ahead)."""
    y = dtb3.loc[:end].dropna().sort_index() / 100.0
    if y.empty:
        return pd.DataFrame(columns=list(FIELDS))
    bey = 365 * y / (360 - 91 * y)
    days = y.index.to_series().diff().dt.days.fillna(0).to_numpy()
    growth = 1 + np.r_[0.0, bey.to_numpy()[:-1]] * days / 365
    level = pd.Series(100.0 * np.cumprod(growth), index=y.index)
    return pd.DataFrame({"open": level, "high": level, "low": level, "close": level, "volume": 0.0})


def vix_frame(vixcls: pd.Series, end: pd.Timestamp) -> pd.DataFrame:
    """FRED VIXCLS (index points) → OHLCV frame clipped to ≤ end (OHLC = close, volume 0)."""
    v = vixcls.loc[:end].dropna().sort_index().astype(float)
    v = v[v > 0]
    return pd.DataFrame({"open": v, "high": v, "low": v, "close": v, "volume": 0.0})


def splice(etf: pd.DataFrame, proxy: pd.DataFrame) -> pd.DataFrame:
    """Prepend proxy history before the ETF's first bar, scaled so its close chains onto the
    ETF's first close. Proxy rows get open = high = low = close (daily NAV)."""
    if etf.empty:
        return etf
    first = etf.index[0]
    pre = proxy.loc[proxy.index <= first, "close"]
    if len(pre) < 2 or pre.index[-1] < first - pd.Timedelta(days=7):
        return etf          # proxy doesn't reach the ETF's inception: nothing to chain onto
    scale = float(etf["close"].iloc[0]) / float(pre.iloc[-1])
    c = pre[pre.index < first] * scale
    head = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 0.0})
    return pd.concat([head, etf]).sort_index()


# ===================================================================== cache + public API
def _check_end(end: Any, allow_holdout: bool) -> pd.Timestamp:
    if end is None:
        end = DEFAULT_END if not allow_holdout else pd.Timestamp.today().normalize()
    end = pd.Timestamp(end)
    if end >= HOLDOUT_START and not allow_holdout:
        raise HoldoutViolation(
            f"end {end.date()} is inside the locked holdout (starts {HOLDOUT_START.date()}). Long history is for "
            "pre-DEV/DEV research; only a logged final test may pass allow_holdout=True (CLAUDE.md §6).")
    return end


class _Cache:
    def __init__(self, cache_dir: Path | str | None, downloader: Any, refresh: bool,
                 log: Callable[[str], None] | None) -> None:
        self.dir = Path(os.path.expanduser(str(cache_dir))) if cache_dir is not None else DEFAULT_CACHE
        self.dl = downloader
        self.refresh = refresh
        self.log = log or (lambda _m: None)

    def _path(self, kind: str, key: str) -> Path:
        safe = key.replace("^", "IDX_").replace("=", "_").replace("/", "_")
        return self.dir / f"{kind}_{safe}.pkl"

    def _get(self, kind: str, key: str, fetch: Callable[[], Any]) -> Any:
        p = self._path(kind, key)
        if p.exists() and not self.refresh:
            return pd.read_pickle(p)["data"]
        if self.dl is None:
            self.dl = Downloader()
        self.log(f"[longhist] downloading {kind}:{key}")
        data = fetch()
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        pd.to_pickle({"data": data, "fetched": datetime.now(UTC).isoformat(timespec="seconds")}, tmp)
        tmp.replace(p)
        return data

    def yahoo(self, symbol: str) -> tuple[pd.DataFrame, pd.Series]:
        return self._get("yahoo", symbol, lambda: parse_yahoo(self.dl.yahoo(symbol)))

    def fred(self, series: str) -> pd.Series:
        return self._get("fred", series, lambda: self.dl.fred(series))


def load_long_history(symbols: Iterable[str], start: Any = None, end: Any = None, *, extend: bool = False,
                      allow_holdout: bool = False, cache_dir: Path | str | None = None,
                      downloader: Any = None, refresh: bool = False,
                      log: Callable[[str], None] | None = None) -> dict[str, pd.DataFrame]:
    """symbol → total-return-adjusted daily OHLCV (open, high, low, close, volume) on [start, end].

    - `end` defaults to 2022-12-31 (DEV end). `end` ≥ 2023-01-01 raises `HoldoutViolation`
      unless `allow_holdout=True` (never pass it from research code).
    - `"CASH"` gives the 3-month T-bill index from FRED DTB3.
    - `"VIX"` gives the VIX close from FRED VIXCLS (a signal series, not tradable).
    - `extend=True` splices the `PROXIES` proxy before ETF inception (see module docstring).
      The returned frame's `attrs["spliced"]` holds the first real ETF date, if spliced.
    - Downloads are cached under `~/alpha-bot/data/cache/longhist/` (raw, unadjusted for
      dividends); adjustment and clipping happen on every load. `refresh=True` re-downloads.
    """
    end = _check_end(end, allow_holdout)
    start = pd.Timestamp(start) if start is not None else None
    cache = _Cache(cache_dir, downloader, refresh, log)
    out: dict[str, pd.DataFrame] = {}
    for sym in dict.fromkeys(symbols):
        if sym == CASH:
            df = cash_index(cache.fred(CASH_SERIES), end)
        elif sym == VIX:
            df = vix_frame(cache.fred(VIX_SERIES), end)
        else:
            bars, divs = cache.yahoo(sym)
            df = total_return_bars(bars, divs, end)
            attrs = dict(df.attrs)
            if extend and sym in PROXIES and len(df):
                first_real = df.index[0]
                proxy = total_return_bars(*cache.yahoo(PROXIES[sym].ticker), end)
                df = splice(df, proxy)
                if df.index[0] < first_real:
                    attrs["spliced"] = {"proxy": PROXIES[sym].ticker, "etf_start": str(first_real.date())}
                    if "dividend_dates_repaired" in proxy.attrs:
                        attrs["proxy_dividend_dates_repaired"] = proxy.attrs["dividend_dates_repaired"]
        attrs = attrs if sym not in (CASH, VIX) else {}
        df = df.loc[start:end, list(FIELDS)].astype(float)
        df.attrs = attrs
        if len(df) and df.index.max() > end:
            raise HoldoutViolation("clipping failed")   # defensive; should be impossible
        out[sym] = df
    return out


def long_panels(symbols: Iterable[str], start: Any = None, end: Any = None, *, benchmark: str | None = "SPY",
                extend: bool = False, allow_holdout: bool = False, **kw) -> Panels:
    """`Panels` from `load_long_history`, on the union of the ETFs' trading days.

    `CASH` (if requested) is forward-filled onto that calendar; `VIX` is reindexed onto it
    without filling and never defines the calendar. Symbols are NaN before their
    first bar (the vector engine won't trade them). `benchmark` (default SPY) is attached as
    `panels.benchmark` for `benchmark_equity()`. `meta` records the source and splices."""
    symbols = list(dict.fromkeys(symbols))
    want = symbols + ([benchmark] if benchmark and benchmark not in symbols else [])
    bars = load_long_history(want, start, end, extend=extend, allow_holdout=allow_holdout, **kw)
    real = [s for s in want if s not in (CASH, VIX) and not bars[s].empty]
    if real:
        cal = pd.DatetimeIndex(sorted(set().union(*(bars[s].index for s in real))))
    else:
        cal = bars[CASH].index if CASH in bars else pd.DatetimeIndex([])
    aligned = {}
    for s in symbols:
        df = bars[s]
        aligned[s] = (df.reindex(df.index.union(cal)).ffill().reindex(cal) if s == CASH else df.reindex(cal))
        if s == CASH:
            aligned[s] = aligned[s].loc[aligned[s]["close"].first_valid_index():] if len(df) else aligned[s]
    fields = {f: pd.DataFrame({s: aligned[s][f] for s in symbols}, index=cal) for f in FIELDS}
    bench = bars[benchmark].reindex(cal) if benchmark else None
    meta = {"source": "yahoo_chart+fred_dtb3", "adjustment": "total_return_own", "extend": extend,
            "end": str(pd.Timestamp(cal.max()).date()) if len(cal) else None,
            "spliced": {s: bars[s].attrs["spliced"] for s in want if "spliced" in bars[s].attrs},
            "repairs": {s: {k: v for k, v in bars[s].attrs.items() if "repaired" in k}
                        for s in want if any("repaired" in k for k in bars[s].attrs)},
            "first_bar": {s: str(bars[s].index[0].date()) for s in want if len(bars[s])}}
    return Panels(**fields, benchmark=bench, meta=meta)


# ===================================================================== country ETFs (G-international gate)
# iShares MSCI single-country ETFs (US-listed, USD-denominated, all launched 1996-03 as "WEBS").
# Returns are what a US (USD) investor earned: local equity return plus the currency move.
COUNTRY_ETFS: dict[str, str] = {
    "EWJ": "Japan", "EWG": "Germany", "EWU": "United Kingdom", "EWC": "Canada", "EWA": "Australia",
    "EWL": "Switzerland", "EWQ": "France",
}
COUNTRY_SPARES: dict[str, str] = {"EWN": "Netherlands", "EWD": "Sweden"}


def country_panels(country: str, others: Iterable[str] = (), start: Any = None, end: Any = None, *,
                   extend: bool = True, allow_holdout: bool = False, **kw) -> Panels:
    """`long_panels` for one country ETF plus `others` (e.g. the trend-sleeve assets and `CASH`), with the
    **country ETF as `panels.benchmark`** (so `benchmark_equity()` is that country's buy-and-hold).

    Same sources, total-return adjustment and holdout lock as `long_panels`: `end` ≥ 2023-01-01 raises
    `HoldoutViolation` unless `allow_holdout=True` (research code never passes it). Country ETFs have no
    pre-inception proxy, so `extend` only affects `others`."""
    if country not in COUNTRY_ETFS and country not in COUNTRY_SPARES:
        raise ValueError(f"{country!r} is not a known country ETF ({sorted(COUNTRY_ETFS) + sorted(COUNTRY_SPARES)})")
    syms = [country, *[s for s in others if s != country]]
    p = long_panels(syms, start, end, benchmark=country, extend=extend, allow_holdout=allow_holdout, **kw)
    p.meta = {**p.meta, "country": country, "country_name": {**COUNTRY_ETFS, **COUNTRY_SPARES}[country]}
    return p
