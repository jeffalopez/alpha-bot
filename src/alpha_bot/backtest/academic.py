"""Academic portfolio returns (Open Source Asset Pricing, Ken French) and long-leg-vs-market metrics.

Used for robustness checks of our fixed signal definitions on pre-2016 CRSP-based data
(pre-registration: `research/prereg/round1_osap_check.md`). Nothing here selects or tunes a
strategy.

* OSAP (Chen & Zimmermann, release 2026.10, CC-BY-4.0): portfolio parquet files read over HTTPS
  from Hugging Face. Long format: signalname, port ('01'..'05' / '10', 'LS'), date, ret (% per
  month). The signal is pre-signed, so the highest port is always the long leg.
* Ken French: zipped CSVs with several stacked tables (value-weighted first). Returns in %.

**Holdout guard:** every loader drops rows after 2022-12-31 (`LAST_MONTH`), so these series can
never reach the locked holdout. Downloads are cached in `~/alpha-bot/data/cache/osap/`.
All returns come out as decimals indexed by month-end timestamps.
"""
from __future__ import annotations

import io
import math
import os
import re
import zipfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import requests

CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/osap"))
LAST_MONTH = pd.Timestamp("2022-12-31")      # DEV end; the holdout starts 2023-01
OSAP_RELEASE = "Data-Release-2026.10"
OSAP_URL = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/{rev}/{path}"
OSAP_FILES = {
    "quintiles_vw": "Portfolios/Full Sets Alt/PredictorAltPorts_QuintilesVW.parquet",
    "deciles_vw": "Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet",
    "quintiles_ew": "Portfolios/Full Sets Alt/PredictorAltPorts_QuintilesEW.parquet",
    "liq_me_gt_nyse20": "Portfolios/Full Sets Alt/PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct.parquet",
    "ff93": "Portfolios/Full Sets Alt/PredictorAltPorts_FF93style.parquet",
    "signal_doc": "SignalDoc.csv",
}
FRENCH_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{name}_CSV.zip"


def _cached_download(url: str, dest: Path, timeout: int = 300) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with tmp.open("wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        tmp.replace(dest)
    return dest


def _clip(obj, end: pd.Timestamp = LAST_MONTH):
    return obj[obj.index <= end]


def month_end(dates) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime(dates)).to_period("M").to_timestamp("M")


# ------------------------------------------------------------------ OSAP
def osap_path(kind: str, cache_dir: Path = CACHE_DIR, release: str = OSAP_RELEASE) -> Path:
    path = OSAP_FILES[kind]
    return Path(cache_dir) / f"{release}__{Path(path).name}"


def download_osap(kind: str, cache_dir: Path = CACHE_DIR, release: str = OSAP_RELEASE) -> Path:
    return _cached_download(OSAP_URL.format(rev=release, path=OSAP_FILES[kind].replace(" ", "%20")),
                            osap_path(kind, cache_dir, release))


def osap_long_legs(frame: pd.DataFrame, signals: Iterable[str], end: pd.Timestamp = LAST_MONTH
                   ) -> pd.DataFrame:
    """Wide (month-end × signal) decimal returns of each signal's long leg (highest numeric port)."""
    df = frame[frame["signalname"].isin(list(signals))].copy()
    df = df[df["port"].astype(str).str.fullmatch(r"\d+")]
    df["portnum"] = df["port"].astype(int)
    top = df.groupby("signalname")["portnum"].transform("max")
    df = df[df["portnum"] == top]
    df["date"] = month_end(df["date"])
    out = df.pivot_table(index="date", columns="signalname", values="ret", aggfunc="first") / 100.0
    out.columns.name = None
    return _clip(out.sort_index(), end)


def osap_port(frame: pd.DataFrame, signals: Iterable[str], port: str, end: pd.Timestamp = LAST_MONTH
              ) -> pd.DataFrame:
    """Wide (month-end × signal) decimal returns of one named port (e.g. 'SH' in the FF93-style file)."""
    df = frame[frame["signalname"].isin(list(signals)) & (frame["port"].astype(str) == port)].copy()
    df["date"] = month_end(df["date"])
    out = df.pivot_table(index="date", columns="signalname", values="ret", aggfunc="first") / 100.0
    out.columns.name = None
    return _clip(out.sort_index(), end)


def load_osap_port(kind: str, signals: Iterable[str], port: str | None = None, cache_dir: Path = CACHE_DIR
                   ) -> pd.DataFrame:
    """`port=None`: each signal's long leg (highest numeric port); otherwise the named port."""
    signals = list(signals)
    frame = pd.read_parquet(download_osap(kind, cache_dir), filters=[("signalname", "in", signals)])
    return osap_long_legs(frame, signals) if port is None else osap_port(frame, signals, port)


def load_osap_long_legs(kind: str, signals: Iterable[str], cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    signals = list(signals)
    path = download_osap(kind, cache_dir)
    frame = pd.read_parquet(path, filters=[("signalname", "in", signals)])
    return osap_long_legs(frame, signals)


def load_signal_doc(cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    return pd.read_csv(download_osap("signal_doc", cache_dir)).set_index("Acronym")


# ------------------------------------------------------------------ Ken French
def parse_french_csv(text: str, table: int = 0) -> pd.DataFrame:
    """Parse table number `table` (0 = first, which is value-weighted monthly for the portfolio
    files and the monthly factors for F-F_Research_Data_Factors) of a Ken French CSV.
    A table is a header row starting with ',' followed by rows whose first field is YYYYMM."""
    lines = text.splitlines()
    tables: list[pd.DataFrame] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(",") and i + 1 < len(lines) and re.match(r"^\s*\d{6}\s*,", lines[i + 1]):
            cols = [c.strip() for c in line.split(",")[1:]]
            rows = []
            i += 1
            while i < len(lines) and re.match(r"^\s*\d{6}\s*,", lines[i]):
                parts = [p.strip() for p in lines[i].split(",")]
                rows.append(parts[: len(cols) + 1])
                i += 1
            t = pd.DataFrame(rows, columns=["yyyymm", *cols])
            idx = month_end(pd.to_datetime(t.pop("yyyymm"), format="%Y%m"))
            t = t.apply(pd.to_numeric, errors="coerce").set_index(idx)
            t = t.where(t > -99.0)               # French's missing-value codes (-99.99, -999)
            tables.append(t)
            continue
        i += 1
    if table >= len(tables):
        raise ValueError(f"French CSV has {len(tables)} monthly tables, asked for #{table}")
    return tables[table]


def load_french(name: str, table: int = 0, cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    """Decimal monthly returns of a Ken French file's `table`, clipped at `LAST_MONTH`."""
    path = _cached_download(FRENCH_URL.format(name=name), Path(cache_dir) / f"french__{name}_CSV.zip")
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        text = io.TextIOWrapper(z.open(member), encoding="latin-1").read()
    return _clip(parse_french_csv(text, table) / 100.0)


def market_and_rf(cache_dir: Path = CACHE_DIR) -> tuple[pd.Series, pd.Series]:
    ff = load_french("F-F_Research_Data_Factors", 0, cache_dir)
    return (ff["Mkt-RF"] + ff["RF"]).rename("MKT"), ff["RF"].rename("RF")


# French international (Bloomberg-based) regions. All returns are in U.S. dollars and the regional market
# factor is "region's value-weight market minus the U.S. one-month T-bill" (Data Library, f-f_developed.html),
# so the regional RF column must equal the U.S. RF: `load_french_intl` checks that as the currency guard.
FRENCH_INTL_REGIONS = {
    "developed_ex_us": "Developed_ex_US", "europe": "Europe", "japan": "Japan",
    "asia_pacific_ex_japan": "Asia_Pacific_ex_Japan", "north_america": "North_America",
}
FRENCH_6_COLUMNS = ["SMALL LoBM", "ME1 BM2", "SMALL HiBM", "BIG LoBM", "ME2 BM2", "BIG HiBM"]


def load_french_intl(region: str, cache_dir: Path = CACHE_DIR, us_rf: pd.Series | None = None
                     ) -> dict[str, pd.Series | pd.DataFrame]:
    """One French international region: {'six': value-weighted 2x3 size x B/M monthly returns (decimal, USD),
    'mkt': regional market total return (Mkt-RF + RF), 'rf': U.S. one-month T-bill}. Clipped at `LAST_MONTH`
    (2022-12; the files run to 2026). Raises ValueError if the columns are not the 2x3 layout or if the
    regional RF differs from the U.S. RF (a non-USD file). `us_rf` defaults to `market_and_rf()`'s RF."""
    if region not in FRENCH_INTL_REGIONS:
        raise ValueError(f"unknown French region {region!r}; one of {sorted(FRENCH_INTL_REGIONS)}")
    stem = FRENCH_INTL_REGIONS[region]
    six = load_french(f"{stem}_6_Portfolios_ME_BE-ME", 0, cache_dir)
    if list(six.columns) != FRENCH_6_COLUMNS:
        raise ValueError(f"{stem}: unexpected 2x3 columns {list(six.columns)}")
    ff = load_french(f"{stem}_3_Factors", 0, cache_dir)
    if "Mkt-RF" not in ff or "RF" not in ff:
        raise ValueError(f"{stem}: factor file lacks Mkt-RF / RF")
    rf = ff["RF"].rename("RF")
    if us_rf is None:
        us_rf = market_and_rf(cache_dir)[1]
    common = rf.index.intersection(us_rf.index)
    gap = (rf.loc[common] - us_rf.loc[common]).abs()
    # Tolerance: one 0.01%-per-month rounding step (the 202609 files differ from the US file in 1995-04 only);
    # a non-USD rate differs by far more, and in many months.
    if len(common) == 0 or float(gap.max()) > 1.5e-4 or float(gap.mean()) > 1e-5:
        raise ValueError(f"{stem}: regional RF is not the U.S. T-bill (returns not in USD?)")
    out = {"six": six, "mkt": (ff["Mkt-RF"] + ff["RF"]).rename("MKT"), "rf": rf}
    for k, v in out.items():
        if len(v) and v.index.max() > LAST_MONTH:          # belt and braces: never the 2023+ holdout
            raise ValueError(f"{stem}/{k}: data after {LAST_MONTH.date()}")
    return out


def bucket_value_weighted(rets: pd.DataFrame, n_firms: pd.DataFrame, avg_cap: pd.DataFrame,
                          columns: Iterable[str]) -> pd.Series:
    """Value-weighted average of the portfolios `columns` (e.g. all NI groups of one size bucket), weights
    = number of firms × average market cap from the same French file and month. Months where any weight
    or return is missing are NaN."""
    cols = list(columns)
    w = (n_firms[cols] * avg_cap[cols]).reindex(rets.index)
    r = rets[cols]
    ok = (w.notna() & r.notna()).all(axis=1) & (w.sum(axis=1) > 0)
    return ((r * w).sum(axis=1) / w.sum(axis=1)).where(ok)


def cost_drag(index: pd.DatetimeIndex, schedule: Iterable[tuple[str, float]], turnover: float,
              factor: float = 1.0) -> pd.Series:
    """Monthly cost drag (decimal) = 2 × one-way annual `turnover` × cost per side / 12.
    `schedule` = [(first month 'YYYY-MM-DD', bps per side), ...] in date order; each cost applies from
    its date until the next one. Months before the first date get the first cost."""
    sched = sorted((pd.Timestamp(d), float(b)) for d, b in schedule)
    bps = pd.Series(sched[0][1], index=index, dtype=float)
    for d, b in sched:
        bps[index >= d] = b
    return 2.0 * turnover * factor * bps / 1e4 / 12.0


# ------------------------------------------------------------------ metrics
@dataclass
class LegStats:
    n: int
    start: str
    end: str
    ann_excess: float        # 12 × mean(r − m)
    t_excess: float          # mean(r − m) / (sd / √n)
    sharpe: float            # √12 × mean(r − rf) / sd(r − rf)
    mkt_sharpe: float
    max_dd: float
    mkt_max_dd: float
    cagr: float
    mkt_cagr: float
    vol: float
    skew: float
    kurt: float              # raw kurtosis (normal = 3)

    def as_dict(self) -> dict:
        return asdict(self)


def max_drawdown_monthly(r: pd.Series) -> float:
    eq = (1 + r.fillna(0)).cumprod()
    return float((eq / eq.cummax() - 1).min()) if len(eq) else float("nan")


def _cagr(r: pd.Series) -> float:
    if len(r) == 0:
        return float("nan")
    return float((1 + r).prod() ** (12 / len(r)) - 1)


def _sharpe(ex: pd.Series) -> float:
    sd = ex.std()
    return float(math.sqrt(12) * ex.mean() / sd) if len(ex) > 1 and sd > 0 else float("nan")


def leg_stats(r: pd.Series, mkt: pd.Series, rf: pd.Series, months: pd.DatetimeIndex | None = None
              ) -> LegStats | None:
    """Long-leg vs market statistics over the months where r, mkt and rf all exist (∩ `months`)."""
    df = pd.concat({"r": r, "m": mkt, "rf": rf}, axis=1).dropna()
    if months is not None:
        df = df[df.index.isin(months)]
    n = len(df)
    if n < 2:
        return None
    d = df["r"] - df["m"]
    sd = d.std()
    ex = df["r"] - df["rf"]
    return LegStats(
        n=n, start=str(df.index[0].date()), end=str(df.index[-1].date()),
        ann_excess=float(12 * d.mean()), t_excess=float(d.mean() / (sd / math.sqrt(n))) if sd > 0 else float("nan"),
        sharpe=_sharpe(ex), mkt_sharpe=_sharpe(df["m"] - df["rf"]),
        max_dd=max_drawdown_monthly(df["r"]), mkt_max_dd=max_drawdown_monthly(df["m"]),
        cagr=_cagr(df["r"]), mkt_cagr=_cagr(df["m"]), vol=float(df["r"].std() * math.sqrt(12)),
        skew=float(ex.skew()) if n > 3 else 0.0, kurt=float(ex.kurt() + 3) if n > 3 else 3.0)


def passes(s: LegStats | None, min_months: int = 36) -> str:
    """Pre-registered bar: ann. excess ≥ 0 and t ≥ 1.0 and Sharpe ≥ market Sharpe (≥ 36 months)."""
    if s is None or s.n < min_months:
        return "INCONCLUSIVE"
    ok = s.ann_excess >= 0 and s.t_excess >= 1.0 and s.sharpe >= s.mkt_sharpe
    return "PASS" if ok else "FAIL"


def months_between(start: str, end: str) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq="ME")


def post_pub_months(pub_year: int, start: str = "1990-01-01", end: str = "2015-12-31") -> pd.DatetimeIndex:
    """Months from January of pub_year + 1 to `end`, inside [start, end]."""
    lo = max(pd.Timestamp(start), pd.Timestamp(f"{int(pub_year) + 1}-01-01"))
    return pd.date_range(lo, end, freq="ME") if lo <= pd.Timestamp(end) else pd.DatetimeIndex([])


def composite(legs: pd.DataFrame, active: pd.DataFrame | None = None, min_legs: int = 2) -> pd.Series:
    """Equal-weight average of the long legs each month. `active` (bool, same shape) masks the legs
    allowed in each month (e.g. post-publication); months with < `min_legs` legs are NaN."""
    x = legs if active is None else legs.where(active.reindex_like(legs).fillna(False).astype(bool))
    n = x.notna().sum(axis=1)
    return x.mean(axis=1).where(n >= min_legs)


def excess_corr(a: pd.Series, a_bench: pd.Series, b: pd.Series, b_bench: pd.Series) -> tuple[float, float, int]:
    """(corr of raw returns, corr of returns in excess of each one's own benchmark, n months)."""
    df = pd.concat({"a": a, "ab": a_bench, "b": b, "bb": b_bench}, axis=1).dropna()
    if len(df) < 3:
        return float("nan"), float("nan"), len(df)
    return (float(np.corrcoef(df["a"], df["b"])[0, 1]),
            float(np.corrcoef(df["a"] - df["ab"], df["b"] - df["bb"])[0, 1]), len(df))
