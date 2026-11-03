"""Deep-history proxies (1926/1954/1962 → 2022) for a report-only 1970–1992 robustness check of the
core portfolio's rules (ISSUES.md → Decisions, "Extra robustness gates before holdout look #2", item 3a;
full text in docs/history/done-2026-10.md).

There are no ETFs before 1993, so each asset class is approximated from free public series:

- US equity: Ken French `F-F_Research_Data_Factors` Mkt-RF + RF, monthly from 1926-07 (CRSP value-weighted
  market incl. dividends); the `_daily` file (from 1926-07) runs the actual daily B1 / R3-1 rules.
- 10y Treasury: FRED `DGS10` constant-maturity yield, daily → month-end, from 1962-01; total return =
  exact repricing of a 10-year par bond (`par_bond_returns`).
- Gold: datahub.io `core/gold-prices` monthly CSV, monthly **average** prices, dollar-rounded. Private US gold
  ownership was illegal until 1975-01-01, so pre-1975 gold is not an investable US asset.
- Cash: FRED `DTB3` → `longhist.cash_index` (the `CASH` index used everywhere), daily → month-end, from 1954.
- Risk-free for excess Sharpe (`tbill_monthly`): French `RF` (1-month T-bill, monthly from 1926-07) for every month
  before the first DTB3 monthly return (1954-02), the DTB3 `CASH` month-end return from then on. No rescaling at
  the splice: both are T-bill returns (1954-02..2022 DTB3 runs 2.2 bp/month above French's 1-month RF on average,
  correlation 0.99: the 3-month bill's small term premium), so the splice adds no visible break.
- CPI: FRED `CPIAUCSL`, monthly; reporting only (real returns), never a signal.

**Bond proxy.** At each month-end t−1 a 10-year par bond is bought at the DGS10 yield y(t−1) (coupon =
y(t−1), semiannual); at t it is repriced at y(t) with 10 − 1/12 years left (dirty price, so the accrued
coupon is included). This is the exact form of the modified-duration approximation
r ≈ y/12 − D_mod·Δy (+ convexity); `duration_approx_returns` gives the approximation for comparison.

**Gold proxy caveat.** Monthly *average* prices smooth returns (lower measured vol) and create spurious
positive autocorrelation between consecutive monthly changes (Working 1960), which would flatter a trend
rule. Callers should lag gold signals one extra month (`backtest/monthly_proxy.py` does).

**Holdout lock.** Every loader refuses `end` ≥ 2023-01-01 (`HoldoutViolation`) and has no override:
these proxies are research-only. Rows after `end` are physically removed after download.

Downloads are cached (raw) under `~/alpha-bot/data/cache/deephist/`; tests inject a fake downloader.
"""
from __future__ import annotations

import io
import os
import re
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from alpha_bot.backtest.academic import parse_french_csv
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.data.longhist import CASH, FRED_URL, USER_AGENT, cash_index

HOLDOUT_START = pd.Timestamp("2023-01-01")
DEFAULT_END = pd.Timestamp("2022-12-31")
DEFAULT_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/deephist"))
FRENCH_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{name}_CSV.zip"
FRENCH_MONTHLY = "F-F_Research_Data_Factors"
FRENCH_DAILY = "F-F_Research_Data_Factors_daily"
GOLD_URL = "https://datahub.io/core/gold-prices/_r/-/data/monthly.csv"
BOND_SERIES = "DGS10"
CASH_SERIES = "DTB3"
CPI_SERIES = "CPIAUCSL"
EQUITY, BOND, GOLD = "EQUITY", "BOND10", "GOLD"


def check_end(end: Any) -> pd.Timestamp:
    """`end` (default 2022-12-31) as a Timestamp; ≥ 2023-01-01 raises `HoldoutViolation` (no override)."""
    end = DEFAULT_END if end is None else pd.Timestamp(end)
    if end >= HOLDOUT_START:
        raise HoldoutViolation(f"deep-history proxies stop at 2022-12-31 (asked for {end.date()}); the holdout "
                               "starts 2023-01-01 and is only read by backtest/holdout.py (CLAUDE.md §6)")
    return end


def month_end_index(idx) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime(idx)).to_period("M").to_timestamp("M")


# ===================================================================== downloader (network)
class Downloader:
    """Raw downloads. Tests inject a fake with the same three methods."""

    def __init__(self, session: requests.Session | None = None, timeout: int = 120) -> None:
        self.session = session or requests.Session()
        self.timeout = timeout

    def _get(self, url: str, params: dict | None = None) -> requests.Response:
        r = self.session.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=self.timeout)
        r.raise_for_status()
        return r

    def french(self, name: str) -> str:
        """The CSV text inside a Ken French zip."""
        with zipfile.ZipFile(io.BytesIO(self._get(FRENCH_URL.format(name=name)).content)) as z:
            member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            return io.TextIOWrapper(z.open(member), encoding="latin-1").read()

    def fred(self, series: str) -> pd.Series:
        df = pd.read_csv(StringIO(self._get(FRED_URL, {"id": series}).text))
        s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
        s.index = pd.to_datetime(df.iloc[:, 0])
        return s.dropna().rename(series)

    def gold(self) -> pd.Series:
        df = pd.read_csv(StringIO(self._get(GOLD_URL).text))
        s = pd.to_numeric(df["Price"], errors="coerce")
        s.index = month_end_index(pd.to_datetime(df["Date"], format="%Y-%m"))
        return s.dropna().rename(GOLD)


class _Cache:
    def __init__(self, cache_dir: Path | str | None, downloader: Any, log: Callable[[str], None] | None) -> None:
        self.dir = Path(os.path.expanduser(str(cache_dir))) if cache_dir is not None else DEFAULT_CACHE
        self.dl = downloader
        self.log = log or (lambda _m: None)

    def get(self, key: str, fetch: Callable[[Any], Any]) -> Any:
        p = self.dir / f"{key}.pkl"
        if p.exists():
            return pd.read_pickle(p)["data"]
        if self.dl is None:
            self.dl = Downloader()
        self.log(f"[deephist] downloading {key}")
        data = fetch(self.dl)
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        pd.to_pickle({"data": data, "fetched": datetime.now(UTC).isoformat(timespec="seconds")}, tmp)
        tmp.replace(p)
        return data


# ===================================================================== parsing / transforms
def parse_french_daily(text: str) -> pd.DataFrame:
    """The daily table (rows `YYYYMMDD, ...`) of a Ken French daily CSV, in percent as published."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(",") and i + 1 < len(lines) and re.match(r"^\s*\d{8}\s*,", lines[i + 1]):
            cols = [c.strip() for c in line.split(",")[1:]]
            rows = []
            for row in lines[i + 1:]:
                if not re.match(r"^\s*\d{8}\s*,", row):
                    break
                rows.append([p.strip() for p in row.split(",")][: len(cols) + 1])
            t = pd.DataFrame(rows, columns=["date", *cols])
            idx = pd.DatetimeIndex(pd.to_datetime(t.pop("date"), format="%Y%m%d"))
            t = t.apply(pd.to_numeric, errors="coerce").set_index(idx)
            return t.where(t > -99.0)
    raise ValueError("no daily table (YYYYMMDD rows) found in the French CSV")


def par_bond_returns(month_end_yield_pct: pd.Series, years: float = 10.0, freq: int = 2) -> pd.Series:
    """Monthly total return of buying a `years`-maturity par bond at each month-end yield and repricing it a
    month later at the next month-end yield (remaining maturity `years` − 1/12, dirty price). Unchanged
    yield → return = (1 + y/freq)^(freq/12) − 1 ≈ y/12. Row t uses yields at t−1 and t only."""
    y = month_end_yield_pct.astype(float) / 100.0
    prev, cur = y.shift(1).to_numpy(), y.to_numpy()
    n = int(round(years * freq))
    k = np.arange(1, n + 1, dtype=float) - freq / 12.0          # coupon times in periods, a month later
    disc = (1.0 + cur[:, None] / freq) ** (-k[None, :])
    price = (prev[:, None] / freq * disc).sum(axis=1) + disc[:, -1]
    return pd.Series(price - 1.0, index=y.index, name=BOND).where(~np.isnan(prev) & ~np.isnan(cur))


def duration_approx_returns(month_end_yield_pct: pd.Series, years: float = 10.0, freq: int = 2) -> pd.Series:
    """First-order approximation of `par_bond_returns`: y(t−1)/12 − D_mod·Δy, with the par-bond modified
    duration D_mod = (1/y)·(1 − (1 + y/freq)^(−years·freq))."""
    y = month_end_yield_pct.astype(float) / 100.0
    yp = y.shift(1)
    dmod = (1 - (1 + yp / freq) ** (-years * freq)) / yp
    return (yp / 12 - dmod * (y - yp)).rename(BOND)


def month_end_last(daily: pd.Series) -> pd.Series:
    """Last observation of each calendar month, indexed by month-end."""
    s = daily.dropna().sort_index()
    out = s.groupby(s.index.to_period("M")).last()
    out.index = out.index.to_timestamp("M")
    return out


# ===================================================================== public API
def load_deep_history(end: Any = None, *, cache_dir: Path | str | None = None, downloader: Any = None,
                      log: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Monthly decimal returns (month-end index, ≤ `end`) of the proxies, plus the raw inputs:

    - `"monthly"`: DataFrame with EQUITY (French Mkt-RF + RF), BOND10 (`par_bond_returns` of DGS10
      month-end yields), GOLD (datahub monthly average prices), CASH (month-end `CASH` index from DTB3),
      CPI (CPIAUCSL inflation; reporting only). NaN where a series hasn't started.
    - `"rf_french"`: French monthly RF (decimal, month-end index, from 1926-07), for `tbill_monthly`.
    - `"daily_equity"`: French daily market total return (decimal), `"cash_daily"`: daily `CASH` index,
      `"yields"`: DGS10 month-end yields (percent), `"gold_price"`: monthly average gold price.
    `end` ≥ 2023-01-01 raises `HoldoutViolation`."""
    end = check_end(end)
    c = _Cache(cache_dir, downloader, log)
    fm = parse_french_csv(c.get(f"french_{FRENCH_MONTHLY}", lambda d: d.french(FRENCH_MONTHLY)), 0) / 100.0
    fd = parse_french_daily(c.get(f"french_{FRENCH_DAILY}", lambda d: d.french(FRENCH_DAILY))) / 100.0
    dgs10 = c.get(f"fred_{BOND_SERIES}", lambda d: d.fred(BOND_SERIES))
    dtb3 = c.get(f"fred_{CASH_SERIES}", lambda d: d.fred(CASH_SERIES))
    cpi = c.get(f"fred_{CPI_SERIES}", lambda d: d.fred(CPI_SERIES))
    gold = c.get("gold_monthly", lambda d: d.gold())

    eq_m = (fm["Mkt-RF"] + fm["RF"]).rename(EQUITY)
    eq_d = (fd["Mkt-RF"] + fd["RF"]).rename(EQUITY)
    yields = month_end_last(dgs10.loc[:end])
    cash_d = cash_index(dtb3, end)["close"].rename(CASH)
    cash_m = month_end_last(cash_d).pct_change().rename(CASH)
    gold = gold.loc[:end].astype(float)
    gold.index = month_end_index(gold.index)
    cpi_m = cpi.loc[:end].astype(float)
    cpi_m.index = month_end_index(cpi_m.index)
    monthly = pd.concat([eq_m, par_bond_returns(yields), gold.pct_change().rename(GOLD), cash_m,
                         cpi_m.pct_change().rename("CPI")], axis=1).sort_index()
    monthly = monthly[monthly.index <= end]
    out = {"monthly": monthly, "daily_equity": eq_d[eq_d.index <= end], "cash_daily": cash_d[cash_d.index <= end],
           "yields": yields[yields.index <= end], "gold_price": gold[gold.index <= end],
           "rf_french": fm["RF"].rename("RF")[fm.index <= end]}
    last = max(x.index.max() for x in out.values() if len(x))
    if last > end:
        raise HoldoutViolation("clipping failed")   # defensive; should be impossible
    return out


def tbill_monthly(cash_monthly: pd.Series, rf_french: pd.Series | None) -> pd.Series:
    """Monthly T-bill return for excess Sharpe: French RF before the first DTB3 (`CASH`) monthly return, DTB3 from
    that month on. DTB3 only starts 1954-01, so without the splice a 1928+ window's excess Sharpe silently covered
    1954+ only (ISSUES 2026-11-02, fixed). `rf_french` None → `cash_monthly` unchanged."""
    cash = cash_monthly.dropna()
    if rf_french is None or not len(rf_french):
        return cash_monthly
    rf = rf_french.dropna()
    head = rf[rf.index < cash.index[0]] if len(cash) else rf
    return pd.concat([head, cash]).sort_index().rename(CASH)


def equity_panels(daily_equity: pd.Series, cash_daily: pd.Series, start: Any = None, end: Any = None) -> Panels:
    """Daily `Panels` for the B1 / R3-1 rules on the French market: "SPY" = market total-return index
    (OHLC all equal: the engine's next-open fill becomes the next close, a one-day delay), `CASH` =
    the T-bill index forward-filled onto the market calendar, benchmark = the market itself."""
    end = check_end(end)
    r = daily_equity.dropna().loc[start:end]
    level = 100.0 * (1.0 + r).cumprod()
    cal = level.index
    cash = cash_daily.reindex(cash_daily.index.union(cal)).ffill().reindex(cal)
    mkt = pd.DataFrame({"open": level, "high": level, "low": level, "close": level, "volume": 0.0})
    csh = pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0})
    fields = {f: pd.DataFrame({"SPY": mkt[f], CASH: csh[f]}, index=cal) for f in FIELDS}
    return Panels(**fields, benchmark=mkt, meta={"calendar": cal, "source": "ken_french_daily+fred_dtb3"})
