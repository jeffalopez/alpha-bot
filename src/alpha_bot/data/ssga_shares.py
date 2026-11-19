"""Research loader: daily shares outstanding of SPDR funds from State Street's free NAV-history workbooks.

Source (A, read 2026-11-18): `https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-<t>.xlsx`
(the same file the G5 forward archive snapshots, `data/forward_archive.py`; robots.txt allows the path). Columns:
Date, NAV, Shares Outstanding, Total Net Assets; history starts 2006-05-31 for SPY and the 9 original Select Sector
SPDRs. The workbook is the issuer's *current* history (possibly restated), not an as-of archive: treat it as revised
data (research/topics/forward-data-archive.md).

Publication timing (research/topics/etf-flow-reversal.md → Timing): the file's HTTP Last-Modified on 2026-11-18 was
06:01 UTC (01:01 ET) with the newest row dated 2026-11-17, and a fetch at 23:04 ET on 11-18 still showed 11-17 as
newest. So the row dated t is public before the open of t+1, never on t itself. Strategies must use the row dated
<= the previous trading session (`lag` >= 1).

Holdout lock: every series is clipped at 2022-12-31 right after parsing, before anything else touches it, and the
loader refuses an `end` on/after 2023-01-01. Only the clipped table is written to the local cache.
"""
from __future__ import annotations

import os
import urllib.request
from pathlib import Path

import pandas as pd

LAST = pd.Timestamp("2022-12-31")
HOLDOUT_START = pd.Timestamp("2023-01-01")
URL = "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-{t}.xlsx"
CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/ssga_navhist"))
USER_AGENT = "alpha-bot-research/1.0 (research download)"


def parse_workbook(raw: bytes, ticker: str, end: pd.Timestamp | str = LAST) -> pd.DataFrame:
    """Rows (date-indexed, ascending) with columns nav, shares, tna for one fund, clipped at `end` (≤ 2022-12-31)."""
    from alpha_bot.data.forward_archive import _xlsx_grid, parse_ssga

    end = pd.Timestamp(end)
    if end >= HOLDOUT_START:
        raise ValueError(f"end {end.date()} touches the locked holdout (>= {HOLDOUT_START.date()})")
    rows = parse_ssga(_xlsx_grid(raw), ticker, keep=10 ** 7)
    if not rows:
        raise ValueError(f"{ticker}: not a State Street NAV-history workbook")
    return frame_from_rows(rows, end)


def frame_from_rows(rows: list[list], end: pd.Timestamp | str = LAST) -> pd.DataFrame:
    """[ticker, iso date, nav, shares, tna] rows → ascending frame clipped at `end` (≤ 2022-12-31)."""
    end = min(pd.Timestamp(end), LAST)
    df = pd.DataFrame(rows, columns=["ticker", "date", "nav", "shares", "tna"])
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] <= end]                                    # clip first: nothing after `end` survives
    for c in ("nav", "shares", "tna"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.drop_duplicates("date", keep="first").set_index("date").sort_index()
    return df[["nav", "shares", "tna"]]


def _download(ticker: str) -> bytes:
    req = urllib.request.Request(URL.format(t=ticker.lower()), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:               # noqa: S310 (fixed https URL)
        return r.read()


def load_shares(tickers, end: pd.Timestamp | str = LAST, cache_dir: Path | str | None = None,
                download=_download, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """{ticker: frame(nav, shares, tna)} clipped at `end`. Caches only the clipped table (`<t>_le2022.csv`)."""
    end = pd.Timestamp(end)
    if end >= HOLDOUT_START:
        raise ValueError(f"end {end.date()} touches the locked holdout (>= {HOLDOUT_START.date()})")
    d = Path(cache_dir) if cache_dir is not None else CACHE
    d.mkdir(parents=True, exist_ok=True)
    out = {}
    for t in tickers:
        p = d / f"{t.lower()}_le2022.csv"
        if p.exists() and not refresh:
            df = pd.read_csv(p, index_col="date", parse_dates=["date"])
        else:
            df = parse_workbook(download(t), t, LAST)
            df.index.name = "date"
            df.to_csv(p)
        df = df[df.index <= end]
        if len(df) and df.index.max() >= HOLDOUT_START:            # defensive
            raise ValueError(f"{t}: a row inside the holdout reached the loader")
        out[t] = df
    return out


def shares_panel(frames: dict[str, pd.DataFrame], max_tna_err: float = 0.01, median_rows: int = 3) -> pd.DataFrame:
    """Dates × tickers shares outstanding (issuer dates), cleaned with two point-in-time rules (prereg §4, I2):
    a row whose own TNA disagrees with NAV × shares by more than `max_tna_err` is dropped (e.g. 2014-10-07, a
    broken row in every fund that reverses the next day), then each fund's count is the median of its last
    `median_rows` valid rows (a one-day spike never moves it; uses rows dated <= the row's own date only)."""
    out = {}
    for t, f in frames.items():
        ok = (f["tna"] / (f["nav"] * f["shares"]) - 1).abs() <= max_tna_err
        s = f["shares"].where(ok & (f["shares"] > 0)).dropna()
        out[t] = s.rolling(median_rows, min_periods=median_rows).median()
    return pd.DataFrame(out).sort_index()


def integrity_report(frames: dict[str, pd.DataFrame], share_jump: float = 0.20, nav_jump: float = 0.15) -> dict:
    """Checks that would expose a split / re-basing or broken rows (research/prereg/etf-flow-reversal.md → I1-I2):
    days with |Δln shares| > `share_jump` AND |Δln NAV| > `nav_jump` (a split moves both, in opposite directions),
    the median and worst |TNA / (NAV × shares) − 1|, non-positive or missing share counts, and duplicate dates."""
    import numpy as np

    rep = {}
    for t, f in frames.items():
        dls, dln = np.log(f["shares"]).diff(), np.log(f["nav"]).diff()
        split_like = f.index[(dls.abs() > share_jump) & (dln.abs() > nav_jump)]
        ratio = (f["tna"] / (f["nav"] * f["shares"]) - 1).abs()
        rep[t] = {"rows": int(len(f)), "first": str(f.index.min().date()) if len(f) else None,
                  "last": str(f.index.max().date()) if len(f) else None,
                  "split_like_days": [str(x.date()) for x in split_like],
                  "tna_ratio_median_abs_err": float(ratio.median()), "tna_ratio_max_abs_err": float(ratio.max()),
                  "bad_shares": int(((f["shares"] <= 0) | f["shares"].isna()).sum()),
                  "max_abs_dlog_shares": float(dls.abs().max()), "max_abs_dlog_nav": float(dln.abs().max())}
    return rep
