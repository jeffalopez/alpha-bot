"""US closed-end funds (CEFs): point-in-time list, daily NAV and discount panels (exploration X-CEF).

Spec: research/prereg/explore_cef_merger_macro.md, part A.

* **Which listings are CEFs, when:** CIKs that filed N-CSR / N-CSRS in SEC's quarterly index
  (2015–2022), joined to the Form 3/4/5 ticker-by-date table of `data/delisted.py` (Section 30(h)
  of the 1940 Act makes CEF insiders file them). A listing is a candidate from its first to its last
  insider filing + 90 days. Municipal funds are flagged by name (`MUNI_RE`) and excluded.
* **NAV:** the Nasdaq Fund Network NAV symbol ``X{TICKER}X`` from the Yahoo chart API (gray-zone,
  personal research use only, like `data/longhist.py`), requested only up to 2022-12-31. SEC data
  can't do this: N-PORT has net assets but no NAV per share, is public only quarterly with a
  60-day lag and only from late 2019. **Yahoo drops dead funds**, so coverage is measured
  (`coverage`) and the prereg's 90% gate decides whether a backtest is run at all.
* **Discount** d = split-adjusted close / NAV − 1 (Yahoo NAV closes are split-adjusted, not
  dividend-adjusted; Alpaca ``adjustment="split"`` matches), NAV forward-filled ≤ 5 sessions,
  |d| > 0.6 → NaN. The strategy lags it one session (NAV is published after the close).
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.data import edgar_search as es
from alpha_bot.data.longhist import USER_AGENT, YAHOO_URL, parse_yahoo

NAV_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/cef/nav"))
NCSR_FORMS = ("N-CSR", "N-CSRS", "N-CSR/A", "N-CSRS/A")
MUNI_RE = re.compile(r"MUNI|TAX[- ]?FREE|TAX[- ]?EXEMPT|AMT[- ]?FREE|INSURED", re.IGNORECASE)
CANDIDATE_TAIL_DAYS = 90
NAV_FFILL = 5
MAX_ABS_DISCOUNT = 0.6
PERIOD2 = int(pd.Timestamp("2023-01-01", tz="UTC").timestamp())   # never request holdout NAVs
DEV_END = pd.Timestamp("2022-12-31")


def nav_symbol(ticker: str) -> str:
    return f"X{ticker.replace('.', '').replace('-', '')}X"


def ncsr_ciks(start_year: int = 2015, end_year: int = 2022) -> set[int]:
    idx = es.form_index_range(start_year, end_year, NCSR_FORMS)
    return set(int(c) for c in idx["cik"].dropna().unique())


def cef_candidates(table: pd.DataFrame, ciks: set[int] | None = None) -> pd.DataFrame:
    """Rows of the ticker history that are CEF listings with Alpaca bars, plus `muni` and the
    candidate window [`cand_start`, `cand_end`]."""
    ciks = ncsr_ciks() if ciks is None else ciks
    from alpha_bot.data.merger_deals import with_active_bar_symbols

    table = with_active_bar_symbols(table)
    t = table[table["cik"].isin(ciks) & table["bar_symbol"].notna()].copy()
    t = t[(t["n_bars"].fillna(0) > 0) | (t["status"] == "active")]   # live rows: bars checked later
    t["muni"] = t["name"].fillna("").str.contains(MUNI_RE)
    t["cand_start"] = t["first_seen"]
    t["cand_end"] = t["last_seen"] + pd.Timedelta(days=CANDIDATE_TAIL_DAYS)
    return t.reset_index(drop=True)


def parse_nav(result: dict) -> pd.Series:
    bars, _ = parse_yahoo(result)
    s = bars["close"].dropna()
    s = s[s > 0]
    return s.loc[:DEV_END]


def fetch_navs(tickers: list[str], cache_dir: Path | str = NAV_CACHE, pause: float = 0.6,
               session: requests.Session | None = None) -> dict[str, pd.Series | None]:
    """ticker → NAV close series (≤ 2022-12-31), or None if Yahoo has no NAV symbol for it.
    Cached per ticker (a 404 is cached as an empty series)."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    sess = session or requests.Session()
    out: dict[str, pd.Series | None] = {}
    for t in tickers:
        p = cache / f"{nav_symbol(t)}.pkl"
        if p.exists():
            s = pd.read_pickle(p)
            out[t] = s.loc[:DEV_END] if len(s) else None
            continue
        s = pd.Series(dtype=float)
        for attempt in range(4):
            r = sess.get(YAHOO_URL.format(symbol=nav_symbol(t)), headers={"User-Agent": USER_AGENT}, timeout=60,
                         params={"period1": 0, "period2": PERIOD2, "interval": "1d"})
            if r.status_code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code == 200:
                j = r.json().get("chart", {})
                if j.get("result") and (j["result"][0].get("timestamp") or []):
                    s = parse_nav(j["result"][0])
            break
        time.sleep(pause)
        s.to_pickle(p)
        out[t] = s if len(s) else None
    return out


def discount_panel(close: pd.DataFrame, nav: pd.DataFrame) -> pd.DataFrame:
    n = nav.reindex(close.index.union(nav.index)).ffill(limit=NAV_FFILL).reindex(close.index)
    d = close / n - 1.0
    return d.where(d.abs() <= MAX_ABS_DISCOUNT)


def candidate_mask(funds: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    cols = sorted(funds["bar_symbol"].unique())
    m = pd.DataFrame(False, index=index, columns=cols)
    for _, f in funds[~funds["muni"]].iterrows():
        m.loc[(index >= f["cand_start"]) & (index <= f["cand_end"]), f["bar_symbol"]] = True
    return m


def build_cef_inputs(funds: pd.DataFrame, split_bars: dict[str, pd.DataFrame], adj_bars: dict[str, pd.DataFrame],
                     navs: dict[str, pd.Series | None], spy: pd.DataFrame, bil: pd.DataFrame | None = None,
                     adv_min: float = 1e6) -> tuple[Panels, dict, dict]:
    """(panels of adjusted bars + SPY benchmark, fundamentals dict for the strategies, coverage).

    Coverage = among (month-end DEV session, fund) pairs that are candidates, non-muni, with a
    close and 60-session median dollar volume > `adv_min`: the share with a valid discount at t−1;
    also for funds whose bars end before 2022-11-30 ("died in DEV")."""
    spy = spy[spy["volume"] > 0].loc[:DEV_END]
    idx = spy.index
    syms = [s for s in sorted(funds["bar_symbol"].unique()) if s in adj_bars and len(adj_bars[s])]
    tick_of = funds.drop_duplicates("bar_symbol").set_index("bar_symbol")["ticker"].to_dict()

    def clean(b: pd.DataFrame | None) -> pd.DataFrame:
        if b is None or b.empty:
            return pd.DataFrame(columns=list(FIELDS))
        return b[b["volume"] > 0].reindex(idx)

    adj = {s: clean(adj_bars.get(s)) for s in syms}
    spl = {s: clean(split_bars.get(s)) for s in syms}
    frames = dict(adj)
    panels = Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}, index=idx) for f in FIELDS},
                    benchmark=spy, meta={"calendar": idx, "benchmark_source": "alpaca"})
    close_s = pd.DataFrame({s: spl[s]["close"] for s in syms}, index=idx)
    dvol = pd.DataFrame({s: spl[s]["close"] * spl[s]["volume"] for s in syms}, index=idx)
    nav = pd.DataFrame({s: navs.get(tick_of[s]) if navs.get(tick_of[s]) is not None else pd.Series(dtype=float)
                        for s in syms})
    nav = nav.reindex(columns=syms)
    disc = discount_panel(close_s, nav)
    cand = candidate_mask(funds, idx).reindex(columns=syms).fillna(False)
    f = {"discount": disc, "dollar_volume": dvol, "candidate": cand.astype(float)}
    # coverage
    me = pd.Series(idx, index=idx).groupby(idx.to_period("M")).max().to_numpy()
    me = pd.DatetimeIndex(me)
    adv = dvol.rolling(60, min_periods=40).median()
    elig = (cand & (adv > adv_min) & close_s.notna()).loc[me]
    has = disc.shift(1).notna().loc[me]
    last_bar = close_s.apply(lambda c: c.last_valid_index())
    dead = [s for s in syms if last_bar[s] is not None and last_bar[s] < pd.Timestamp("2022-11-30")]
    tot = int(elig.to_numpy().sum())
    cov = {"funds_candidates": len(syms), "funds_non_muni": int(cand.any().sum()),
           "funds_with_nav": int(sum(1 for s in syms if navs.get(tick_of[s]) is not None)),
           "eligible_fund_months": tot,
           "eligible_nav_coverage": float((elig & has).to_numpy().sum() / tot) if tot else 0.0,
           "dead_funds_eligible": int(elig[dead].any().sum()) if dead else 0,
           "dead_fund_months": int(elig[dead].to_numpy().sum()) if dead else 0,
           "dead_nav_coverage": float((elig[dead] & has[dead]).to_numpy().sum() / max(1, elig[dead].to_numpy().sum()))
           if dead else float("nan"),
           "eligible_funds_per_month_mean": float(elig.sum(axis=1).mean())}
    if bil is not None:
        b = bil[bil["volume"] > 0].reindex(idx)
        for fld in FIELDS:
            getattr(panels, fld)["BIL"] = b[fld]
    return panels, f, cov

