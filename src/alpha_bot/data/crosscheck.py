"""Cross-source price validation: Alpaca SIP bars vs a second source (Yahoo).

Two uses (research/results/data_crosscheck_2026-11.md):

1. **Research audit** (`scripts/data_crosscheck.py`): for each symbol, compare the adjusted
   daily series a research dataset used (Alpaca `adjustment=all`, after our split repair) with
   Yahoo's total-return series (`data/longhist.py`) on DEV. `symbol_report` flags
   - `return` days: |r_alpaca − r_yahoo| > `tol` (0.5%) on the common calendar;
   - `close` days: the split-adjusted close levels disagree by > `tol` after normalizing by
     the median ratio (a bad print or a close taken from a different auction/print);
   - missing days in either source (Alpaca zero-volume filler bars are dropped first);
   - distributions: every Yahoo ex-date is checked against Alpaca's own adjustment step
     (adjusted / raw), with `benchmark.patch_missing_distributions` (applied / missing /
     misdated / ambiguous).
   Each `return` day gets a likely cause: `close_mismatch` (a level divergence on that day or
   the previous one: one bad close makes two bad returns), `distribution` (within one session
   of a Yahoo ex-date), `split` (a split date from either source) or `unexplained`.
2. **Daily monitor** (`monitor/crosscheck.py`): `today_check` compares today's close and
   today's adjusted return for the held symbols against Yahoo's chart API (`yahoo_recent`).
   Never blocks trading.

Everything here except `YahooRecent` is pure (no network) and tested with fixtures.
"""
from __future__ import annotations

import math
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

TOL = 0.005                 # 0.5%: flag threshold for returns and close levels
NEAR_SESSIONS = 1           # a return flag within this many sessions of an event is attributed to it


# ===================================================================== research audit (pure)
def _clean(s: pd.Series | None) -> pd.Series:
    if s is None:
        return pd.Series(dtype=float)
    s = pd.to_numeric(s, errors="coerce").dropna()
    s = s[s > 0]
    s.index = pd.DatetimeIndex(s.index).normalize()
    return s[~s.index.duplicated(keep="last")].sort_index()


def return_divergences(a_close: pd.Series, b_close: pd.Series, tol: float = TOL) -> pd.DataFrame:
    """Close-to-close returns on the common calendar; rows where |r_a − r_b| > tol."""
    a, b = _clean(a_close), _clean(b_close)
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    ra, rb = j["a"].pct_change(), j["b"].pct_change()
    d = (ra - rb).dropna()
    bad = d[d.abs() > tol]
    return pd.DataFrame({"ret_a": ra.reindex(bad.index), "ret_b": rb.reindex(bad.index), "diff": bad})


def level_divergences(a_close: pd.Series, b_close: pd.Series, tol: float = TOL,
                      window: int = 21) -> pd.DataFrame:
    """Close levels that disagree by more than `tol` relative to the rolling median ratio.

    Both inputs should be on the same adjustment basis (e.g. split-adjusted only). The ratio a/b
    is normalized by its centered rolling median (`window` sessions), so a slowly changing
    adjustment base (a dividend one source applies and the other doesn't) isn't flagged here;
    that shows up in the distribution check instead. Only one-off level breaks remain."""
    a, b = _clean(a_close), _clean(b_close)
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    if j.empty:
        return pd.DataFrame(columns=["a", "b", "rel"])
    ratio = j["a"] / j["b"]
    med = ratio.rolling(window, center=True, min_periods=1).median()
    rel = ratio / med - 1
    bad = rel[rel.abs() > tol]
    return pd.DataFrame({"a": j["a"].reindex(bad.index), "b": j["b"].reindex(bad.index), "rel": bad})


def missing_days(a_index: Iterable, b_index: Iterable, start: Any = None, end: Any = None
                 ) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    """(days in b missing from a, days in a missing from b), restricted to the overlap of both."""
    a = pd.DatetimeIndex(a_index).normalize().unique().sort_values()
    b = pd.DatetimeIndex(b_index).normalize().unique().sort_values()
    if len(a) == 0 or len(b) == 0:
        return pd.DatetimeIndex([]), pd.DatetimeIndex([])
    lo = max(a[0], b[0], pd.Timestamp(start) if start is not None else a[0])
    hi = min(a[-1], b[-1], pd.Timestamp(end) if end is not None else a[-1])
    a, b = a[(a >= lo) & (a <= hi)], b[(b >= lo) & (b <= hi)]
    return b.difference(a), a.difference(b)


def _near(d: pd.Timestamp, events: Iterable[pd.Timestamp], cal: pd.DatetimeIndex, k: int = NEAR_SESSIONS) -> bool:
    if not len(cal):
        return False
    i = int(cal.searchsorted(d))
    for e in events:
        j = int(cal.searchsorted(pd.Timestamp(e)))
        if abs(i - j) <= k:
            return True
    return False


def classify_returns(ret_div: pd.DataFrame, level_div: pd.DataFrame, calendar: pd.DatetimeIndex,
                     ex_dates: Iterable = (), split_dates: Iterable = ()) -> pd.Series:
    """Likely cause for each `return_divergences` row (see module docstring)."""
    cal = pd.DatetimeIndex(calendar).sort_values()
    lv = set(pd.DatetimeIndex(level_div.index)) if len(level_div) else set()
    ex = [pd.Timestamp(x) for x in ex_dates]
    sp = [pd.Timestamp(x) for x in split_dates]
    out = {}
    for d in ret_div.index:
        i = int(cal.searchsorted(d))
        prev = cal[i - 1] if i > 0 else None
        if d in lv or (prev is not None and prev in lv):
            out[d] = "close_mismatch"
        elif sp and _near(d, sp, cal):
            out[d] = "split"
        elif ex and _near(d, ex, cal):
            out[d] = "distribution"
        else:
            out[d] = "unexplained"
    return pd.Series(out, dtype=object).reindex(ret_div.index)


def cagr(close: pd.Series) -> float:
    c = _clean(close)
    if len(c) < 2:
        return float("nan")
    return float((c.iloc[-1] / c.iloc[0]) ** (252 / (len(c) - 1)) - 1)


@dataclass
class SymbolReport:
    symbol: str
    summary: dict[str, Any]
    flags: pd.DataFrame                       # one row per flagged day
    distributions: list[dict] = field(default_factory=list)


def symbol_report(symbol: str, a_adj: pd.Series, y_adj: pd.Series, *, a_level: pd.Series | None = None,
                  y_level: pd.Series | None = None, a_raw: pd.DataFrame | None = None,
                  a_adj_bars: pd.DataFrame | None = None, y_yields: pd.Series | None = None,
                  split_dates: Iterable = (), tol: float = TOL, start: Any = None, end: Any = None) -> SymbolReport:
    """Compare one symbol's Alpaca adjusted closes (`a_adj`) with Yahoo's (`y_adj`).

    Optional: `a_level`/`y_level` split-adjusted closes for the level check (default: the
    adjusted series themselves); `a_raw` + `a_adj_bars` (Alpaca raw and adjusted bars with
    volume) and `y_yields` (Yahoo ex-date → D / prior close) for the distribution check."""
    a, y = _clean(a_adj), _clean(y_adj)
    if start is not None or end is not None:
        a, y = a.loc[start:end], y.loc[start:end]
    common = a.index.intersection(y.index)
    miss_a, miss_y = missing_days(a.index, y.index, start, end)
    if len(common) < 2:
        summary = {"symbol": symbol, "days": len(common), "missing_in_alpaca": len(miss_a),
                   "missing_in_yahoo": len(miss_y), "status": "no_overlap"}
        return SymbolReport(symbol, summary, pd.DataFrame(columns=["kind", "value_a", "value_b", "diff", "cause"]))
    rd = return_divergences(a, y, tol)
    la = _clean(a_level).loc[common[0]:common[-1]] if a_level is not None else a
    ly = _clean(y_level).loc[common[0]:common[-1]] if y_level is not None else y
    ld = level_divergences(la, ly, tol)
    yields = y_yields if y_yields is not None else pd.Series(dtype=float)
    ex = [d for d in yields.index if common[0] < d <= common[-1]]
    causes = classify_returns(rd, ld, common, ex, split_dates)
    dists: list[dict] = []
    if a_raw is not None and a_adj_bars is not None and len(yields):
        from alpha_bot.data.benchmark import patch_missing_distributions

        bars = a_adj_bars.loc[common[0]:common[-1]]
        _, dists = patch_missing_distributions(bars, a_raw, yields.loc[common[0]:common[-1]], symbol=symbol)
    rows = [{"date": d, "kind": "return", "value_a": r.ret_a, "value_b": r.ret_b, "diff": r["diff"],
             "cause": causes[d]} for d, r in rd.iterrows()]
    rows += [{"date": d, "kind": "close", "value_a": r.a, "value_b": r.b, "diff": r.rel, "cause": ""}
             for d, r in ld.iterrows()]
    rows += [{"date": d, "kind": "missing_in_alpaca", "value_a": np.nan, "value_b": float(y[d]), "diff": np.nan,
              "cause": ""} for d in miss_a]
    rows += [{"date": d, "kind": "missing_in_yahoo", "value_a": float(a[d]), "value_b": np.nan, "diff": np.nan,
              "cause": ""} for d in miss_y]
    flags = pd.DataFrame(rows, columns=["date", "kind", "value_a", "value_b", "diff", "cause"])
    flags = flags.sort_values(["date", "kind"]).set_index("date") if len(flags) else flags.set_index("date")
    ra = a.reindex(common).pct_change().dropna()
    ry = y.reindex(common).pct_change().dropna()
    dd = (ra - ry).abs()
    ca, cy = cagr(a.reindex(common)), cagr(y.reindex(common))
    summary = {
        "symbol": symbol, "days": len(common), "first": str(common[0].date()), "last": str(common[-1].date()),
        "missing_in_alpaca": len(miss_a), "missing_in_yahoo": len(miss_y),
        "return_flags": len(rd), "close_flags": len(ld),
        "max_abs_ret_diff_bp": float(dd.max() * 1e4) if len(dd) else 0.0,
        "date_max": str(dd.idxmax().date()) if len(dd) else "",
        "corr": float(ra.corr(ry)) if len(ra) > 2 else float("nan"),
        "cagr_alpaca": ca, "cagr_yahoo": cy, "cagr_diff_bp": (ca - cy) * 1e4,
        "dist_missing": sum(e["status"] == "missing_patched" for e in dists),
        "dist_misdated": sum(e["status"] == "misdated" for e in dists),
        "dist_ambiguous": sum(e["status"] == "ambiguous" for e in dists),
        "causes": causes.value_counts().to_dict() if len(causes) else {},
    }
    summary["status"] = "ok" if not (len(rd) or len(ld) or len(miss_a) or len(miss_y)) else "flagged"
    return SymbolReport(symbol, summary, flags, dists)


def yahoo_yields(bars: pd.DataFrame, divs: pd.Series) -> pd.Series:
    """Ex-date → D / previous split-adjusted close (as `benchmark.distribution_yields`)."""
    close = _clean(bars["close"])
    out = {}
    for ex, amt in divs.items():
        prior = close.loc[:ex - pd.Timedelta(days=1)]
        if len(prior) and amt > 0:
            out[pd.Timestamp(ex)] = float(amt) / float(prior.iloc[-1])
    return pd.Series(out, dtype=float).sort_index()


# ===================================================================== daily check (live)
def parse_yahoo_recent(result: dict) -> pd.DataFrame:
    """Yahoo chart JSON ("result"[0]) → DataFrame[close, adjclose] by session date."""
    tz = (result.get("meta") or {}).get("exchangeTimezoneName", "America/New_York")
    ts = result.get("timestamp") or []
    ind = result.get("indicators") or {}
    q = (ind.get("quote") or [{}])[0]
    adj = (ind.get("adjclose") or [{}])[0].get("adjclose") or [None] * len(ts)
    idx = pd.DatetimeIndex(pd.to_datetime(ts, unit="s", utc=True)).tz_convert(tz).normalize().tz_localize(None)
    close = q.get("close") or [None] * len(ts)
    df = pd.DataFrame({"close": pd.to_numeric(pd.Series(close), errors="coerce").to_numpy(),
                       "adjclose": pd.to_numeric(pd.Series(adj), errors="coerce").to_numpy()}, index=idx)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["close"])


class YahooRecent:
    """Recent daily closes from Yahoo's chart API (free, no key), several symbols in parallel,
    inside a wall-clock budget. Symbols not fetched in time are reported as skipped."""

    URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

    def __init__(self, session=None, workers: int = 8, timeout: float = 8.0) -> None:
        import requests

        self.session = session or requests.Session()
        self.workers = workers
        self.timeout = timeout

    def one(self, symbol: str, range_: str = "1mo") -> pd.DataFrame:
        from alpha_bot.data.longhist import USER_AGENT

        r = self.session.get(self.URL.format(symbol=symbol.replace(".", "-")),
                             params={"range": range_, "interval": "1d", "includeAdjustedClose": "true",
                                     "events": "div,split"},
                             headers={"User-Agent": USER_AGENT}, timeout=self.timeout)
        r.raise_for_status()
        j = r.json()["chart"]
        if j.get("error") or not j.get("result"):
            raise ValueError(f"Yahoo has no data for {symbol!r}")
        return parse_yahoo_recent(j["result"][0])

    def fetch(self, symbols: Iterable[str], range_: str = "1mo", budget_s: float = 15.0
              ) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
        """(symbol → frame, symbol → error) for everything fetched within `budget_s`."""
        syms = sorted(set(symbols))
        got: dict[str, pd.DataFrame] = {}
        errors: dict[str, str] = {}
        deadline = time.monotonic() + budget_s
        ex = ThreadPoolExecutor(max_workers=max(1, self.workers))
        futs = {ex.submit(self.one, s, range_): s for s in syms}
        try:
            for f in as_completed(futs, timeout=max(0.0, deadline - time.monotonic())):
                s = futs[f]
                try:
                    got[s] = f.result()
                except Exception as e:  # noqa: BLE001 - per-symbol failure is recorded, never raised
                    errors[s] = f"{type(e).__name__}: {e}"[:200]
        except TimeoutError:
            pass
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        for s in syms:
            if s not in got and s not in errors:
                errors[s] = "skipped: time budget"
        return got, errors


def today_check(day: Any, alpaca: dict[str, pd.DataFrame], yahoo: dict[str, pd.DataFrame],
                yahoo_errors: dict[str, str] | None = None, tol: float = TOL, level: str = "close") -> list[dict]:
    """One row per symbol for session `day`:

    - `close`: Alpaca's close on `day` vs Yahoo's close (both unadjusted on the latest bar);
    - `return`: Alpaca's adjusted return into `day` vs Yahoo's adjclose return (catches a
      dividend or split one source applied and the other didn't).
    `level="adjclose"` compares Alpaca's adjusted close with Yahoo's adjclose instead (for past days, where
    Alpaca's `adjustment=all` close already carries later dividends and Yahoo's raw close doesn't).
    `status` is `ok`, `diverged` (either > tol), `missing_alpaca`, `missing_yahoo` (no bar on
    `day`) or `no_yahoo` (fetch failed / skipped)."""
    d = pd.Timestamp(day).normalize()
    yahoo_errors = yahoo_errors or {}
    rows = []
    for s in sorted(set(alpaca) | set(yahoo) | set(yahoo_errors)):
        row: dict[str, Any] = {"day": str(d.date()), "symbol": s, "status": "ok", "close_alpaca": None,
                               "close_yahoo": None, "close_diff": None, "ret_alpaca": None, "ret_yahoo": None,
                               "ret_diff": None, "note": ""}
        a = alpaca.get(s)
        y = yahoo.get(s)
        ac = _clean(a["close"]) if a is not None and len(a) else pd.Series(dtype=float)
        if y is None:
            row.update(status="no_yahoo", note=yahoo_errors.get(s, "no Yahoo data"))
            rows.append(row)
            continue
        yc, ya = _clean(y["close"]), _clean(y.get("adjclose", y["close"]))
        if d not in ac.index:
            row.update(status="missing_alpaca", note="no Alpaca bar on the day")
        if d not in yc.index:
            row.update(status="missing_yahoo" if row["status"] == "ok" else row["status"],
                       note=(row["note"] + "; " if row["note"] else "") + "no Yahoo bar on the day")
        if row["status"] != "ok":
            rows.append(row)
            continue
        yl = ya if level == "adjclose" else yc
        if d not in yl.index:
            row.update(status="missing_yahoo", note="no Yahoo adjclose on the day")
            rows.append(row)
            continue
        row["close_alpaca"], row["close_yahoo"] = float(ac[d]), float(yl[d])
        row["close_diff"] = row["close_alpaca"] / row["close_yahoo"] - 1
        pa, py = ac.loc[:d - pd.Timedelta(days=1)], ya.loc[:d - pd.Timedelta(days=1)]
        if len(pa) and len(py) and d in ya.index and pa.index[-1] == py.index[-1]:
            row["ret_alpaca"] = float(ac[d] / pa.iloc[-1] - 1)
            row["ret_yahoo"] = float(ya[d] / py.iloc[-1] - 1)
            row["ret_diff"] = row["ret_alpaca"] - row["ret_yahoo"]
        elif len(pa) and len(py):
            row["note"] = f"previous session differs (Alpaca {pa.index[-1].date()}, Yahoo {py.index[-1].date()})"
        bad = [k for k in ("close_diff", "ret_diff") if row[k] is not None and abs(row[k]) > tol]
        if bad:
            row["status"] = "diverged"
            row["note"] = ", ".join(f"{k.split('_')[0]} {row[k]:+.2%}" for k in bad)
        rows.append(row)
    return rows


def window_check(alpaca: dict[str, pd.DataFrame], yahoo: dict[str, pd.DataFrame], days: Iterable,
                 tol: float = TOL) -> list[dict]:
    """`today_check` for every day in `days` (a recent window), flattened. Levels are compared on the adjusted
    basis (Alpaca `adjustment=all` close vs Yahoo adjclose, both based on the last bar fetched)."""
    out: list[dict] = []
    for d in days:
        out += today_check(d, {s: f.loc[:pd.Timestamp(d)] for s, f in alpaca.items()},
                           {s: f.loc[:pd.Timestamp(d)] for s, f in yahoo.items()}, tol=tol, level="adjclose")
    return out


def summarize_rows(rows: list[dict]) -> dict[str, Any]:
    st = pd.Series([r["status"] for r in rows], dtype=object)
    cd = [abs(r["close_diff"]) for r in rows if r.get("close_diff") is not None and math.isfinite(r["close_diff"])]
    return {"symbols": len({r["symbol"] for r in rows}), "rows": len(rows),
            "status": st.value_counts().to_dict() if len(st) else {},
            "max_abs_close_diff": max(cd) if cd else None,
            "median_abs_close_diff_bp": float(np.median(cd) * 1e4) if cd else None}


