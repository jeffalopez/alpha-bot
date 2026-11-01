"""Point-in-time equity-premium predictors for a B1 exposure modifier (exploration X-MM).

Source: Amit Goyal's "all data up to 2025" workbook (Goyal-Welch 2008 + Goyal-Welch-Zafirov 2024
variables), linked from https://sites.google.com/view/agoyal145 (Google Drive; no stated terms,
academic data posted for reuse; cite the papers). Downloaded once and cached under
``~/alpha-bot/data/cache/explore/gwz/``. **Every sheet is truncated at 2022-12 on load** so no
holdout-period value can leak into research.

Signals (research/prereg/explore_cef_merger_macro.md, part C), each with an explicit release lag:

* ``tchi``: recomputed here from the month-end S&P 500 level (the workbook's ``tchi`` is a
  full-sample principal component, i.e. look-ahead): 6 moving-average rules MA_s ≥ MA_l
  (s ∈ {1,2,3}, l ∈ {9,12} months) and 2 momentum rules P_t ≥ P_{t−9}, P_t ≥ P_{t−12}.
  Bearish when fewer than 4 of the 8 say "buy". Known at the month-end.
* ``i/k`` (quarterly): released at the end of the 3rd month after the quarter. Bearish when
  above the median of all values released so far.
* ``gpce`` (annual): released end of March of the next year. Bearish when above the median.
* ``accrul`` (annual): released end of June of the next year. Bearish when below the median.
* ``vrp``: VIX² − (252/22)·Σ₂₂(100·ln r)² from daily VIX and SPY closes at each month-end.
  Bearish when below the median of the month-end values so far.

Values are final vintage (no real-time vintages exist for these series): revision bias is a
known limitation. ``shtint`` is not used: the workbook only has a full-sample-detrended version.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from alpha_bot.data.xlsx import read_xlsx

GWZ_FILE_ID = "17mw_IpaiLFDrGnrPRQ2o1ugV5nJsZuD1"
GWZ_URL = f"https://docs.google.com/spreadsheets/d/{GWZ_FILE_ID}/export?format=xlsx"
CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/gwz"))
LAST_MONTH = 202212            # DEV end; nothing later is ever returned
SIGNALS = ("tchi", "ik", "gpce", "accrul", "vrp")
MIN_HISTORY = {"ik": 20, "gpce": 10, "accrul": 10, "vrp": 36}


def download_gwz(cache_dir: Path | str = CACHE_DIR, session: requests.Session | None = None) -> Path:
    path = Path(cache_dir) / "gwz_all_2025.xlsx"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    r = (session or requests.Session()).get(GWZ_URL, timeout=120)
    r.raise_for_status()
    tmp = path.with_suffix(".part")
    tmp.write_bytes(r.content)
    tmp.replace(path)
    return path


def load_gwz(source: Path | str | bytes | None = None) -> dict[str, pd.DataFrame]:
    """Monthly / Quarterly / Annual sheets, truncated at 2022-12 (2022Q4, 2022)."""
    sheets = read_xlsx(source if source is not None else download_gwz())
    out = {}
    for name, key, last in (("Monthly", "yyyymm", LAST_MONTH), ("Quarterly", "yyyyq", 20224),
                            ("Annual", "yyyy", 2022)):
        df = sheets[name].copy()
        df[key] = pd.to_numeric(df[key], errors="coerce")
        df = df.dropna(subset=[key])
        df[key] = df[key].astype(int)
        df = df[df[key] <= last].set_index(key).apply(pd.to_numeric, errors="coerce")
        out[name.lower()] = df
    return out


# ------------------------------------------------------------------ release timing
def quarter_release(yyyyq: int) -> pd.Period:
    """Month in which a quarterly value becomes usable: quarter-end month + 3."""
    y, q = divmod(int(yyyyq), 10)
    return pd.Period(year=y, month=3 * q, freq="M") + 3


def annual_release(year: int, month: int) -> pd.Period:
    return pd.Period(year=int(year) + 1, month=month, freq="M")


def released(values: pd.Series, release_months: list[pd.Period]) -> pd.Series:
    """Series indexed by release month (last value wins if two share a month), NaNs dropped."""
    s = pd.Series(values.to_numpy(dtype=float), index=pd.PeriodIndex(release_months, freq="M"))
    return s[~s.isna()].groupby(level=0).last().sort_index()


def bearish_vs_median(rel: pd.Series, months: pd.PeriodIndex, bearish_if: str, min_history: int) -> pd.Series:
    """At each month M: latest released value vs the median of all values released by M
    (inclusive). 1.0 bearish, 0.0 not, NaN if fewer than ``min_history`` values."""
    out = pd.Series(np.nan, index=months)
    vals = rel.to_numpy()
    rm = rel.index
    for m in months:
        k = int(np.searchsorted(rm, m, side="right"))
        if k < min_history:
            continue
        cur, med = vals[k - 1], float(np.median(vals[:k]))
        out[m] = float(cur > med) if bearish_if == "above" else float(cur < med)
    return out


def tchi_bearish(price: pd.Series) -> pd.Series:
    """Month-end S&P level (PeriodIndex) → 1.0 if fewer than 4 of 8 technical rules say buy."""
    p = price.astype(float)
    rules = []
    for s in (1, 2, 3):
        for lng in (9, 12):
            ma_s, ma_l = p.rolling(s, min_periods=s).mean(), p.rolling(lng, min_periods=lng).mean()
            rules.append((ma_s >= ma_l).where(ma_l.notna()))
    for m in (9, 12):
        rules.append((p >= p.shift(m)).where(p.shift(m).notna()))
    r = pd.concat(rules, axis=1).astype(float)
    buys = r.sum(axis=1).where(r.notna().all(axis=1))
    return (buys < 4).astype(float).where(buys.notna())


def month_end_sessions(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().to_numpy())


def vrp_monthly(vix_close: pd.Series, spy_close: pd.Series, window: int = 22) -> pd.Series:
    """VIX² − annualized 22-session realized variance (both in %²), at each month-end session
    (PeriodIndex). Uses only closes up to that session."""
    idx = spy_close.dropna().index
    lr = np.log(spy_close.reindex(idx)).diff() * 100.0
    rv = (lr ** 2).rolling(window, min_periods=window).sum() * (252.0 / window)
    vix = vix_close.reindex(idx).ffill(limit=3)
    vrp = vix ** 2 - rv
    me = month_end_sessions(idx)
    out = vrp.reindex(me)
    out.index = me.to_period("M")
    return out


def signal_table(gwz: dict[str, pd.DataFrame], vix_close: pd.Series, spy_close: pd.Series,
                 start: str = "1990-01", end: str = "2022-12") -> pd.DataFrame:
    """Monthly (PeriodIndex) bearish flags for the 5 signals, ``count`` of bearish among available,
    and ``n_avail``. Row M uses only information released by the end of month M."""
    months = pd.period_range(start, min(pd.Period(end, "M"), pd.Period(str(LAST_MONTH)[:4] + "-12", "M")),
                             freq="M")
    m, q, a = gwz["monthly"], gwz["quarterly"], gwz["annual"]
    price = m["price"].copy()
    price.index = pd.PeriodIndex([pd.Period(year=k // 100, month=k % 100, freq="M") for k in m.index], freq="M")
    out = pd.DataFrame(index=months)
    out["tchi"] = tchi_bearish(price).reindex(months)
    ik = q["i/k"].dropna()
    out["ik"] = bearish_vs_median(released(ik, [quarter_release(k) for k in ik.index]), months, "above",
                                  MIN_HISTORY["ik"])
    g = a["gpce"].dropna()
    out["gpce"] = bearish_vs_median(released(g, [annual_release(y, 3) for y in g.index]), months, "above",
                                    MIN_HISTORY["gpce"])
    ac = a["accrul"].dropna()
    out["accrul"] = bearish_vs_median(released(ac, [annual_release(y, 6) for y in ac.index]), months, "below",
                                      MIN_HISTORY["accrul"])
    v = vrp_monthly(vix_close, spy_close).dropna()
    v = v[v.index <= months[-1]]
    out["vrp"] = bearish_vs_median(v, months, "below", MIN_HISTORY["vrp"])
    out["count"] = out[list(SIGNALS)].sum(axis=1, min_count=1)
    out["n_avail"] = out[list(SIGNALS)].notna().sum(axis=1)
    return out


def daily_count(table: pd.DataFrame, index: pd.DatetimeIndex) -> pd.Series:
    """Bearish count on every session: month M's count applies from the last session of M (the
    decision close) until the next month-end. NaN before the first month-end."""
    me = month_end_sessions(index)
    c = table["count"].reindex(me.to_period("M"))
    c.index = me
    return c.reindex(index).ffill()


def multiplier(count: pd.Series, threshold: int = 3, scale: float = 0.5) -> pd.Series:
    m = pd.Series(1.0, index=count.index)
    m[count >= threshold] = scale
    return m

