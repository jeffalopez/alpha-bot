"""Total-return benchmark bars (SPY by default), with Alpaca's missing distributions patched in.

Alpaca's adjusted SPY skips two dividends inside DEV (ex 2016-03-18 and 2018-06-15, about
0.5% each): the adjusted/raw ratio doesn't step on those dates, and Alpaca's corporate-actions
feed doesn't list them either. Uncorrected, the DEV SPY benchmark is understated by ~15 bp/yr
(research/topics/long-history-data.md → Long price history, cross-validation table).

**Method used by default (`method="alpaca_patched"`):** keep Alpaca's adjusted bars (so the
benchmark uses the same SIP closes, calendar and fills as the strategy panels) and patch only
the distributions Alpaca missed, using the dividend calendar from `longhist`'s cached Yahoo
records:

1. For each Yahoo ex-date in range, yield `y = D / Yahoo close on the previous session`
   (both split-adjusted, so stock splits don't distort it).
2. Alpaca's own adjustment factor is `F = adjusted close / raw close`. If Alpaca applied the
   distribution, `F(prev) / F(ex) ≈ 1 − y`.
   - `applied`: the step is within `tol·y` of `1 − y`. Nothing to do.
   - `missing`: there's no step (`|log step| < tol·y`), and none within ±3 sessions either.
     All bars before the ex-date are multiplied by `1 − y` (the CRSP/Yahoo method), so only
     the ex-date return changes, by +y. No look-ahead: the factor uses one known dividend.
   - `misdated` (a matching step within ±3 sessions) or `ambiguous`: left alone, logged.
3. Patches are logged and kept in `attrs["distribution_patches"]`.

`method="longhist"` returns `longhist`'s own Yahoo total-return series instead (official
closes; its calendar can differ slightly from Alpaca's and its March-2020 closes differ by up
to 2.7% on single days, so it's not the default for comparisons with Alpaca-based strategies).

Holdout guard: `end` ≥ 2023-01-01 raises `HoldoutViolation` unless `allow_holdout=True`
(only `backtest/holdout.py` may pass it).
"""
from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.data import longhist

SHARED_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
PRICE_COLS = ("open", "high", "low", "close", "vwap")
TR_PATCHED = "alpaca_tr_patched"
TR_ADJUSTMENTS = {TR_PATCHED, "total_return_own"}       # benchmark already total return


def distribution_yields(symbol: str, *, cache_dir: Path | str | None = None, downloader: Any = None,
                        log: Callable[[str], None] | None = None) -> pd.Series:
    """Ex-date → distribution yield (D / previous Yahoo close), from longhist's cached Yahoo
    records (downloaded once if missing). Covers the full cached history; clip it yourself."""
    bars, divs = longhist._Cache(cache_dir, downloader, False, log).yahoo(symbol)
    close = bars["close"].dropna()
    close = close[close > 0]
    out = {}
    for ex, amt in divs.items():
        prior = close.loc[:ex - pd.Timedelta(days=1)]
        if len(prior) and amt > 0:
            out[ex] = float(amt) / float(prior.iloc[-1])
    return pd.Series(out, dtype=float).sort_index()


def patch_missing_distributions(adj: pd.DataFrame, raw: pd.DataFrame, yields: pd.Series, *, symbol: str = "",
                                tol: float = 0.5, window: int = 3,
                                log: Callable[[str], None] | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """Patch distributions that Alpaca's adjusted bars skipped (see module docstring).
    Returns (bars, events) where events cover every ex-date that wasn't cleanly `applied`."""
    b = adj.copy()
    px = [c for c in PRICE_COLS if c in b.columns]
    b[px] = b[px].astype(float)
    live = b["close"].notna() & (b["close"] > 0)
    if "volume" in b.columns:
        live &= b["volume"].fillna(0) > 0
    a_close = b.loc[live, "close"]
    r_close = raw["close"].reindex(a_close.index)
    f = (a_close / r_close).dropna()
    f = f[f > 0]
    events: list[dict] = []
    if len(f) < 2:
        return b, events
    idx = f.index
    step = (f.shift(1) / f).dropna()            # F(prev)/F(d): 1 − y on an applied ex-date
    for ex, y in yields.loc[idx[0] + pd.Timedelta(days=1):idx[-1]].items():
        if not 0 < y < 0.5:
            continue
        i = int(idx.searchsorted(ex))           # first session on/after the ex-date
        if i >= len(idx) or i == 0:
            continue
        d = idx[i]
        s = float(step.get(d, 1.0))
        expect = math.log(1 - y)
        if abs(math.log(s) - expect) <= tol * y:
            continue                            # applied
        ev = {"symbol": symbol, "ex_date": str(d.date()), "yield": round(y, 6), "alpaca_step": round(s - 1, 6)}
        if abs(math.log(s)) < tol * y:
            near = step.iloc[max(0, i - 1 - window): i - 1 + window + 1].drop(d, errors="ignore")
            if any(abs(math.log(v) - expect) <= tol * y for v in near):
                ev["status"] = "misdated"
            else:
                ev["status"] = "missing_patched"
                before = b.index < d
                b.loc[before, px] = b.loc[before, px] * (1 - y)
        else:
            ev["status"] = "ambiguous"
        events.append(ev)
        if log:
            log(f"[benchmark] {symbol} {ev['ex_date']}: distribution {y:.4%} {ev['status']} "
                f"(Alpaca factor step {s - 1:+.4%})")
    b.attrs = {**adj.attrs, "distribution_patches": events}
    return b, events


def benchmark_total_return(symbol: str = "SPY", start: Any = "2016-01-04", end: Any = "2022-12-31", *,
                           method: str = "alpaca_patched", allow_holdout: bool = False, bulk: Any = None,
                           cache_dir: Path | str = SHARED_CACHE, longhist_cache: Path | str | None = None,
                           downloader: Any = None, log: Callable[[str], None] | None = print) -> pd.DataFrame:
    """Total-return daily OHLCV for `symbol` on [start, end] (see module docstring for methods).

    `alpaca_patched` reads Alpaca bars through `BulkBars` (shared cache; `bulk` can be injected)
    and the dividend calendar from longhist's Yahoo cache. `attrs` records the method and
    every patch."""
    end_ts = pd.Timestamp(end)
    if end_ts >= longhist.HOLDOUT_START and not allow_holdout:
        raise longhist.HoldoutViolation(
            f"benchmark_total_return end {end_ts.date()} is in the holdout; only backtest/holdout.py may pass "
            "allow_holdout=True (CLAUDE.md §6).")
    if method == "longhist":
        df = longhist.load_long_history([symbol], start, end_ts, allow_holdout=allow_holdout,
                                        cache_dir=longhist_cache, downloader=downloader, log=log)[symbol]
        df.attrs = {**df.attrs, "method": "longhist", "distribution_patches": []}
        return df
    if method != "alpaca_patched":
        raise ValueError(f"unknown method {method!r}")
    if bulk is None:
        from alpha_bot.data.bulk import BulkBars
        bulk = BulkBars(cache_dir=cache_dir, log=log)
    s, e = pd.Timestamp(start).date(), end_ts.date()
    adj = bulk.fetch([symbol], s, e, adjustment="all")[symbol]
    raw = bulk.fetch([symbol], s, e, adjustment="raw")[symbol]
    adj = adj[adj["volume"] > 0]
    yields = distribution_yields(symbol, cache_dir=longhist_cache, downloader=downloader, log=log).loc[:end_ts]
    out, events = patch_missing_distributions(adj, raw, yields, symbol=symbol, log=log)
    out = out[[c for c in FIELDS if c in out.columns]]
    out.attrs = {"method": "alpaca_patched", "distribution_patches": events}
    return out


def with_total_return_benchmark(panels: Panels, *, symbol: str = "SPY", allow_holdout: bool = False,
                                raw: pd.DataFrame | None = None, yields: pd.Series | None = None,
                                bulk: Any = None, log: Callable[[str], None] | None = print) -> Panels:
    """`panels` with its benchmark's missed distributions patched (method `alpaca_patched`).

    No-op (returns `panels` unchanged) when there's no benchmark, when it's already total return
    (`meta["benchmark_adjustment"]` or longhist's `meta["adjustment"]` say so), or when the benchmark
    isn't tagged as Alpaca data (`meta["benchmark_source"]` starting with "alpaca"), e.g. synthetic
    test panels. Pass `raw`/`yields` to stay offline."""
    meta = panels.meta or {}
    if panels.benchmark is None or meta.get("benchmark_adjustment") in TR_ADJUSTMENTS \
            or meta.get("adjustment") in TR_ADJUSTMENTS:
        return panels
    if not str(meta.get("benchmark_source", "")).startswith("alpaca"):
        return panels
    bench = panels.benchmark
    live = bench["close"].dropna().index
    if not len(live):
        return panels
    if live[-1] >= longhist.HOLDOUT_START and not allow_holdout:
        raise longhist.HoldoutViolation("benchmark extends into the holdout; clip to DEV first")
    if raw is None:
        if bulk is None:
            from alpha_bot.data.bulk import BulkBars
            bulk = BulkBars(cache_dir=SHARED_CACHE, log=log)
        raw = bulk.fetch([symbol], live[0].date(), live[-1].date(), adjustment="raw")[symbol]
    if yields is None:
        yields = distribution_yields(symbol, log=log)
    yields = yields.loc[:live[-1]]
    patched, events = patch_missing_distributions(bench, raw, yields, symbol=symbol, log=log)
    return replace(panels, benchmark=patched,
                   meta={**meta, "benchmark_adjustment": TR_PATCHED, "benchmark_patches": events})
