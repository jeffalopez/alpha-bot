"""Survivorship-aware liquid US stock universe.

On every month-end session *d*, the universe is the top `n` US common stocks ranked by
their trailing 60-session **median dollar volume** (raw close × raw volume), among names
whose raw close on *d* is above $5. Only bars dated on or before *d* are used. The
membership chosen on *d* stays in force until the next month-end.

Candidates (`candidate_symbols`) come from:
1. Alpaca's active US-equity assets on NYSE/NASDAQ/AMEX, with ETFs, funds, warrants,
   units, rights, preferreds and ADRs dropped by name.
2. Alpaca's **inactive** assets on those exchanges (delisted names it still knows about,
   with the `_DELISTED` suffix stripped). Inactive OTC names ending in "Q" are also kept,
   because a bankrupt company's history can sit under its final OTC ticker.
3. Acquiree and old symbols from Alpaca's corporate-actions feed (mergers, renames).
   This feed only has data from about mid-2018 onward.
4. `KNOWN_DELISTED`: a hand-written list of large companies delisted 2016–2023 that the
   asset list doesn't include (e.g. TWTR, ATVI, MON, TWX). This only patches the gaps we
   know about.
5. Optional `extra_candidates` (e.g. `data/delisted.universe_candidates()`: dead tickers found
   in SEC Form 3/4/5 filings), lowest priority, name-filtered like the others.

The universe is only as complete as these lists. Survivorship limitations are spelled out
in ARCHITECTURE.md and research/topics/survivorship-universe.md → Alpaca historical universe data.

Return-series bars use `adjustment=all` (splits and dividends). The price filter and the
dollar-volume ranking use `adjustment=raw` (the actual traded price), because split-adjusted
prices would wrongly fail the $5 filter for names that later split (NVDA 2016 adj ≈ $0.79).
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.bulk import ALPACA_HISTORY_START, VALID_SYMBOL, BulkBars, default_end, split_segments

DEFAULT_CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache"))
# Tag read by `data.benchmark.with_total_return_benchmark` (the SPY benchmark is Alpaca adjusted
# bars, which miss two DEV dividends; research patches them by default).
BENCHMARK_SOURCE = "alpaca_bulk_all:SPY"
LISTED_EXCHANGES = {"NYSE", "NASDAQ", "AMEX"}

_NOT_COMMON = re.compile(
    r"\bETF\b|\bETN\b|\bETP\b|\bFund\b|iShares|SPDR|ProShares|Direxion|Invesco|Vanguard|WisdomTree|Grayscale|"
    r"\bTrust, Series\b|\bIndex\b|Warrant|\bRights?\b|Preferred|Depositary|\bADR\b|\bADS\b|"
    r"Debenture|\bNotes?\b|\d+(\.\d+)?%|Acquisition Corp|Bitcoin|Ether",
    re.IGNORECASE,
)
# "Units" usually means a SPAC unit (share + warrant), a trust unit or an equity-unit bundle (not common stock), but
# MLPs and LLCs list their common equity as units: "Energy Transfer LP Common Units", "Plains GP Holdings, L.P. Class A
# Units representing Limited Partner Interests", "Brookfield Infrastructure Partners L.P. Limited Partnership Units".
# Those are allowed; preferred units are still caught by `_NOT_COMMON` ("Preferred", "%"). Fixed 2026-11-18: the old
# blanket `\bUnits?\b` dropped ET after 2018-10 (research/topics/survivorship-universe.md).
_UNITS = re.compile(r"\bUnits?\b", re.IGNORECASE)
_EQUITY_UNITS = re.compile(r"\b(?:Common|Limited Partnership)\s+Units?\b(?!\s+of\b)"
                           r"|\b(?:L\.P\.|LP|LLC)\b.{0,30}\bClass [A-Z]\s+Units?\b(?!\s+of\b)"
                           r"|\bUnits?\s+representing\s+limited\s+partner", re.IGNORECASE)

# Large US companies delisted (acquired, taken private, failed) 2016–2023 that are missing
# from Alpaca's asset list but still have bars. Hand-maintained; see the module docstring.
KNOWN_DELISTED = sorted(set("""
TWTR ATVI CTXS MON TWX COL LLL CA DISCA DISCK CBS VIAC ANTM SIVB FRC SBNY XLNX CERN CELG RHT ESRX AGN TIF KSU
ALXN MXIM LNKD YHOO AABA EMC BXLT SNDK LLTC RAI WFM SPLS MJN LVLT STJ DOW DD DWDP VAR XEC CXO NBL APC ETFC TSS
WCG CTL MYL STI BBT RTN UTX COG HCP FLIR PBCT NLSN DRE ABMD VMW SGEN HZNP PXD WLL HTZ JCP DNR CHK ARNC HRS
GGP KORS AET CA SCG WYN JEC PX MSG TSRO SHPG BCR DPS PCLN ESV RIG APA TMK ADS CY LM AMTD CELG IR RE BLL FB
JWN M KSS HBI XRX FTR WIN RAD BBBY SHLD GPS COTY SRCL NAVI DISH PARA ATUS LUMN BHF SIRI WRK IPG K MRO DFS
JNPR ANSS HES CTLT SPLK PEAK SAVE SPWR WBA CFX ESS NUAN CREE MDCO SYMC NTAP GRUB ZNGA CHTR TWLO
""".split()))


@dataclass
class UniverseData:
    """Everything a research run needs, for symbols that were ever in the universe."""
    panels: Panels                  # adjusted OHLCV + `universe` membership mask + SPY benchmark
    raw_close: pd.DataFrame         # unadjusted close (for price filters)
    membership: pd.DataFrame        # month-end dates × symbols, bool
    info: dict                      # build stats
    # month-end × instrument dollar-volume rank within the top n (NaN outside); None for builds
    # made before 2026-10-31 (ranks weren't stored then)
    ranks: pd.DataFrame | None = None


# ---------------------------------------------------------------- candidates
def _is_common(name: str) -> bool:
    if not name:
        return True
    if _NOT_COMMON.search(name):
        return False
    return not _UNITS.search(name) or bool(_EQUITY_UNITS.search(name))


def candidate_symbols(assets: dict[str, list[dict]], corporate_actions: dict[str, str] | list[str] | None = None,
                      extra: list[str] | None = None,
                      extra_candidates: pd.DataFrame | list[str] | None = None) -> pd.DataFrame:
    """Build the candidate list. `assets` = {"active": [...], "inactive": [...]} as returned by
    Alpaca's /v2/assets (raw dicts). `corporate_actions` maps old/acquiree symbol → successor
    symbol ("" if none). `extra_candidates` (DataFrame[symbol, name] or a list of symbols) are added
    with source "edgar_delisted" and priority 4, skipping names that look non-common.
    Returns DataFrame[symbol, source, priority, name]; lower priority wins when two tickers
    carry identical bars (e.g. a rename).

    A symbol is rejected whatever its source if Alpaca's *current* record for it (or for its
    rename successor) is a non-common security (ETF, ADR, preferred...) or trades on ARCA/BATS.
    This applies to the current holder of a ticker; older securities that once used the ticker
    are split off later by `split_segments` and can't be classified by name.
    """
    rows: dict[str, tuple[str, int, str]] = {}
    non_common: set[str] = set()
    for a in assets.get("active", []) + assets.get("inactive", []):
        if not _is_common(a.get("name", "")) or (a.get("exchange") in {"ARCA", "BATS"}
                                                  and a.get("status") == "active"):
            non_common.add(a["symbol"].replace("/", ".").upper())
    ca = corporate_actions if isinstance(corporate_actions, dict) else {s: "" for s in corporate_actions or []}

    def add(sym: str, source: str, prio: int, name: str = "") -> None:
        sym = sym.replace("_DELISTED", "").replace("/", ".").upper()
        if prio >= 2 and (sym in non_common or ca.get(sym, "").upper() in non_common):
            return
        if VALID_SYMBOL.match(sym) and (sym not in rows or rows[sym][1] > prio):
            rows[sym] = (source, prio, name)

    for a in assets.get("active", []):
        if a.get("exchange") in LISTED_EXCHANGES and _is_common(a.get("name", "")):
            add(a["symbol"], "active", 0, a.get("name", ""))
    for a in assets.get("inactive", []):
        ex, sym, name = a.get("exchange"), a["symbol"], a.get("name", "")
        if not _is_common(name):
            continue
        if ex in LISTED_EXCHANGES or ex in {"ARCA", "BATS"} and name:
            add(sym, "inactive", 1, name)
        elif ex == "OTC" and len(sym) >= 4 and sym.endswith("Q"):
            add(sym, "inactive_otc_q", 3, name)
    for s in ca:
        add(s, "corporate_action", 2)
    for s in extra or []:
        add(s, "known_delisted", 2)
    if extra_candidates is not None:
        ec = (extra_candidates if isinstance(extra_candidates, pd.DataFrame)
              else pd.DataFrame({"symbol": list(extra_candidates), "name": ""}))
        for sym, name in zip(ec["symbol"], ec.get("name", pd.Series("", index=ec.index)).fillna(""), strict=True):
            if _is_common(name):
                add(sym, "edgar_delisted", 4, name)
    df = pd.DataFrame([(s, *v) for s, v in rows.items()], columns=["symbol", "source", "priority", "name"])
    return df.sort_values(["priority", "symbol"]).reset_index(drop=True)


def fetch_alpaca_assets(settings) -> dict[str, list[dict]]:
    from alpaca.trading.client import TradingClient
    from alpaca.trading.enums import AssetClass, AssetStatus
    from alpaca.trading.requests import GetAssetsRequest

    tc = TradingClient(settings.api_key, settings.secret_key, paper=True, raw_data=True)
    return {st.value: tc.get_all_assets(GetAssetsRequest(status=st, asset_class=AssetClass.US_EQUITY))
            for st in (AssetStatus.ACTIVE, AssetStatus.INACTIVE)}


def fetch_corporate_action_symbols(settings, start: date, end: date) -> dict[str, str]:
    """Acquiree / old symbols from Alpaca corporate actions (history only from ~2018), mapped to
    their successor symbol ("" when unknown)."""
    import requests

    h = {"APCA-API-KEY-ID": settings.api_key, "APCA-API-SECRET-KEY": settings.secret_key}
    types = "cash_merger,stock_merger,stock_and_cash_merger,name_change,worthless_removal"
    out: dict[str, str] = {}
    for s in pd.date_range(start, end, freq="QS"):
        e = min(s + pd.offsets.QuarterEnd(0), pd.Timestamp(end))
        token = None
        while True:
            p = {"types": types, "start": s.date().isoformat(), "end": e.date().isoformat(), "limit": 1000}
            if token:
                p["page_token"] = token
            r = requests.get("https://data.alpaca.markets/v1/corporate-actions", headers=h, params=p, timeout=60)
            if r.status_code == 429:
                time.sleep(10)
                continue
            r.raise_for_status()
            j = r.json()
            for lst in (j.get("corporate_actions") or {}).values():
                for ca in lst:
                    succ = ca.get("new_symbol") or ca.get("acquirer_symbol") or ""
                    for k in ("acquiree_symbol", "old_symbol", "symbol"):
                        if ca.get(k):
                            out[ca[k]] = succ if k != "symbol" else ""
            token = j.get("next_page_token")
            if not token:
                break
            time.sleep(0.35)
        time.sleep(0.35)
    return out


# ---------------------------------------------------------------- universe rule (pure, offline-testable)
def month_end_sessions(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last trading session of each calendar month present in `index`."""
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().values)


def build_membership(raw_close: pd.DataFrame, raw_volume: pd.DataFrame, n: int = 500,
                     min_price: float = 5.0, adv_window: int = 60, min_obs: int = 40,
                     max_stale_days: int = 5, priority: pd.Series | None = None,
                     dates: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Month-end membership (dates × symbols, bool) using only data at or before each date.

    A symbol qualifies on date d if it traded within `max_stale_days` sessions of d, its
    raw close on its latest bar ≤ d exceeds `min_price`, and it has ≥ `min_obs` bars in the
    trailing `adv_window` sessions. Qualifiers are ranked by trailing median dollar volume.
    Tickers whose last 5 bars are identical (same security under two tickers) are de-duplicated,
    keeping the lowest `priority`. Membership = rank ≤ n (`dollar_volume_ranks`).
    """
    return dollar_volume_ranks(raw_close, raw_volume, n=n, min_price=min_price, adv_window=adv_window,
                               min_obs=min_obs, max_stale_days=max_stale_days, priority=priority,
                               dates=dates).notna()


def dollar_volume_ranks(raw_close: pd.DataFrame, raw_volume: pd.DataFrame, n: int = 500,
                        min_price: float = 5.0, adv_window: int = 60, min_obs: int = 40,
                        max_stale_days: int = 5, priority: pd.Series | None = None,
                        dates: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Month-end rank (1 = most liquid) by trailing median dollar volume for the top `n`
    qualifiers after de-duplication (NaN otherwise); the rule of `build_membership`. Lets a
    research run carve a sub-universe out of one build (e.g. ranks 501–2000 of a top-2000 build)."""
    raw_close = raw_close.sort_index()
    raw_volume = raw_volume.reindex_like(raw_close)
    dv = raw_close * raw_volume
    med = dv.rolling(adv_window, min_periods=min_obs).median()
    last_close = raw_close.ffill(limit=max_stale_days)
    dates = month_end_sessions(raw_close.index) if dates is None else dates
    prio = (priority.reindex(raw_close.columns).fillna(9) if priority is not None
            else pd.Series(0, index=raw_close.columns))
    pos = {d: i for i, d in enumerate(raw_close.index)}
    out = pd.DataFrame(np.nan, index=dates, columns=raw_close.columns)
    for d in dates:
        i = pos[d]
        ok = (last_close.iloc[i] > min_price) & med.iloc[i].notna()
        ranked = med.iloc[i][ok].sort_values(ascending=False)
        # de-duplicate identical bar histories among the top ~2n before cutting to n
        top = ranked.index[: 2 * n]
        if len(top):
            sig = pd.concat([raw_close.iloc[max(0, i - 4): i + 1][top].round(4),
                             raw_volume.iloc[max(0, i - 4): i + 1][top]]).T
            sig = sig.loc[sorted(top, key=lambda s: (prio[s], s))]
            dup = sig.duplicated(keep="first")
            keep = [s for s in top if not dup[s]]
            ranked = ranked[keep]
        top_n = ranked.index[:n]
        out.loc[d, top_n] = np.arange(1, len(top_n) + 1, dtype=float)
    return out


def membership_mask(membership: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily mask: on each session, the membership decided at the latest month-end ≤ that session."""
    m = membership.astype(float).reindex(index.union(membership.index)).ffill().reindex(index)
    return m.fillna(0.0).astype(bool)


def reconcile_adjusted(symbol: str, adj: pd.DataFrame, raw: pd.DataFrame, extreme_down: float = -0.4,
                       extreme_up: float = 0.7, disagree: float = 1.4) -> tuple[dict[str, pd.DataFrame], list]:
    """Repair Alpaca's bad split/dividend adjustments using the raw series.

    Alpaca sometimes misapplies spin-offs and reverse splits in `adjustment=all` data (e.g. NVS
    on the 2019-04-09 Alcon spin-off: adjusted −82%, raw −12%). On a day where the adjusted
    close-to-close return is extreme (< `extreme_down` or > `extreme_up`) and differs from the
    raw return by more than a factor of `disagree`:
    - raw move moderate → the adjustment is wrong. All adjusted prices before that day are
      rescaled so the adjusted return equals the raw return. This is conservative: it ignores
      the value of anything spun off.
    - raw move extreme too → the ticker passed to a different security (e.g. ARNC 2020-04-01).
      The series is split, and the old part becomes `SYMBOL~YYYYMMDD`, which the engine
      exits at its last close.
    Real crashes (raw and adjusted agree) are left alone. Returns ({name: frame}, [events]).
    """
    adj = adj.copy()
    rc = raw["close"].reindex(adj.index)
    events: list[tuple[str, str, float, float, str]] = []
    cuts: list[pd.Timestamp] = []
    ar = adj["close"].pct_change(fill_method=None)
    rr = rc.pct_change(fill_method=None)
    bad = ((ar < extreme_down) | (ar > extreme_up)) & (
        (np.log1p(ar) - np.log1p(rr)).abs() > np.log(disagree))
    price_cols = [c for c in ("open", "high", "low", "close", "vwap") if c in adj.columns]
    for d in adj.index[bad.fillna(False).to_numpy()]:
        r_raw, r_adj = float(rr[d]), float(ar[d])
        if extreme_down <= r_raw <= extreme_up:
            factor = (1 + r_adj) / (1 + r_raw)        # rescale history before d
            adj.loc[adj.index < d, price_cols] *= factor
            events.append((symbol, str(d.date()), r_adj, r_raw, "rescaled"))
        else:
            cuts.append(d)
            events.append((symbol, str(d.date()), r_adj, r_raw, "split"))
    if not cuts:
        return {symbol: adj}, events
    out: dict[str, pd.DataFrame] = {}
    bounds = [adj.index[0], *cuts]
    for i, lo in enumerate(bounds):
        hi = bounds[i + 1] if i + 1 < len(bounds) else None
        part = adj[(adj.index >= lo) & (adj.index < hi)] if hi is not None else adj[adj.index >= lo]
        if part.empty:
            continue
        name = symbol if hi is None else f"{symbol}~{part.index[-1]:%Y%m%d}"
        out[name] = part
    return out, events


# ---------------------------------------------------------------- end-to-end build (network)
def _wide(frames: dict[str, pd.DataFrame], col: str, index: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame({s: f[col] for s, f in frames.items() if not f.empty}).reindex(index)


def build_universe(n: int = 500, end: date | None = None, cache_dir: Path | str = DEFAULT_CACHE_DIR,
                   settings=None, refresh: bool = False, log=print,
                   extra_candidates: pd.DataFrame | list[str] | None = None, tag: str = "") -> UniverseData:
    """Download (or load from cache) everything and build the universe. Cached as a pickle,
    `universe_top{n}{tag}_{end}.pkl` (e.g. tag "v2" → `universe_top500v2_2026-10-30.pkl`; the tag
    sits before the date so the default `load_universe()` glob never picks a tagged build).
    `extra_candidates` go to `candidate_symbols`."""
    from alpha_bot.config import load_settings

    end = end or default_end()
    cache_dir = Path(os.path.expanduser(str(cache_dir)))
    out_path = cache_dir / f"universe_top{n}{tag}_{end.isoformat()}.pkl"
    if out_path.exists() and not refresh:
        return pd.read_pickle(out_path)

    settings = settings or load_settings()
    timings: dict[str, float] = {}
    t = time.monotonic()
    assets = fetch_alpaca_assets(settings)
    ca = fetch_corporate_action_symbols(settings, ALPACA_HISTORY_START, end)
    cands = candidate_symbols(assets, ca, KNOWN_DELISTED, extra_candidates)
    timings["candidates_s"] = time.monotonic() - t
    log(f"[universe] {len(cands)} candidates ({cands.source.value_counts().to_dict()})")

    bulk = BulkBars(settings, cache_dir=cache_dir, log=log)
    t = time.monotonic()
    raw = bulk.fetch(list(cands.symbol) + ["SPY"], ALPACA_HISTORY_START, end, adjustment="raw")
    timings["raw_download_s"] = time.monotonic() - t

    t = time.monotonic()
    calendar = raw["SPY"].index[raw["SPY"]["volume"] > 0]
    segs: dict[str, pd.DataFrame] = {}
    seg_base: dict[str, str] = {}
    for sym, df in raw.items():
        if sym == "SPY" or df.empty:
            continue
        for name, part in split_segments(sym, df).items():
            segs[name] = part
            seg_base[name] = sym
    raw_close = _wide(segs, "close", calendar)
    raw_vol = _wide(segs, "volume", calendar)
    prio = cands.set_index("symbol")["priority"]
    seg_prio = pd.Series({s: prio.get(b, 9) for s, b in seg_base.items()})
    ranks_all = dollar_volume_ranks(raw_close, raw_vol, n=n, priority=seg_prio)
    membership = ranks_all.notna()
    membership = membership.loc[:, membership.any()]
    ranks_all = ranks_all[membership.columns]
    timings["membership_s"] = time.monotonic() - t
    members = list(membership.columns)
    log(f"[universe] {len(segs)} instruments with data, {len(members)} ever in the top {n}")

    t = time.monotonic()
    bases = sorted({seg_base[s] for s in members} | {"SPY"})
    adj = bulk.fetch(bases, ALPACA_HISTORY_START, end, adjustment="all")
    timings["adjusted_download_s"] = time.monotonic() - t
    adj_frames: dict[str, pd.DataFrame] = {}
    parent: dict[str, str] = {}
    fallback_raw, adj_events = [], []
    for s in members:
        seg = segs[s]
        a = adj.get(seg_base[s])
        part = a.loc[seg.index[0]:seg.index[-1]] if a is not None and not a.empty else None
        part = part[part["volume"] > 0] if part is not None else None
        if part is None or len(part) < 0.9 * len(seg):
            part = seg
            fallback_raw.append(s)
        pieces, ev = reconcile_adjusted(s, part, seg)
        adj_events += ev
        for name, piece in pieces.items():
            adj_frames[name] = piece
            parent[name] = s
    instruments = list(adj_frames)
    fields = {c: _wide(adj_frames, c, calendar)[instruments] for c in ("open", "high", "low", "close", "volume")}
    # membership of a split instrument = its parent's membership, restricted to its own dates
    parent_mask = membership_mask(membership, calendar)
    live = fields["close"].notna()
    first = {k: f.index[0] for k, f in adj_frames.items()}
    last = {k: f.index[-1] for k, f in adj_frames.items()}
    universe_mask = pd.DataFrame({k: parent_mask[parent[k]] & (calendar >= first[k]) & (calendar <= last[k])
                                  for k in instruments}, index=calendar) & live
    spy = adj["SPY"]
    spy = spy[spy["volume"] > 0].reindex(calendar)
    panels = Panels(**fields, universe=universe_mask,
                    benchmark=spy[["open", "high", "low", "close", "volume"]],
                    meta={"benchmark_source": BENCHMARK_SOURCE})
    raw_close_out = pd.DataFrame({k: raw_close[parent[k]].where((calendar >= first[k]) & (calendar <= last[k]))
                                  for k in instruments}, index=calendar)
    # ranks of a split instrument = its parent's, restricted to its own dates (like the mask)
    ranks = pd.DataFrame({k: ranks_all[parent[k]].where((ranks_all.index >= first[k]) & (ranks_all.index <= last[k]))
                          for k in instruments}, index=ranks_all.index)
    info = {
        "n": n, "end": end.isoformat(), "candidates": len(cands),
        "candidate_sources": cands.source.value_counts().to_dict(),
        "instruments_with_data": len(segs), "members_ever": len(members),
        "adjusted_fallback_to_raw": fallback_raw, "requests": bulk.requests_made, "timings": timings,
        "adjustment_repairs": adj_events, "instruments": len(instruments),
        "member_sources": pd.Series({s: cands.set_index("symbol").source.get(seg_base[s], "?")
                                     for s in members}).value_counts().to_dict(),
    }
    ud = UniverseData(panels=panels, raw_close=raw_close_out, membership=membership, info=info, ranks=ranks)
    pd.to_pickle(ud, out_path)
    return ud


def load_universe(n: int = 500, end: date | None = None, cache_dir: Path | str = DEFAULT_CACHE_DIR,
                  tag: str = "", fixes: str | None = "auto") -> UniverseData:
    """Load the most recent cached universe of size `n` and build `tag` (building it if none exists;
    a tagged build must be made explicitly with its `extra_candidates`).

    `fixes` selects the data-quality-fixed copy made by `scripts/build_data_fixes.py`
    (`data/panel_fixes.py`, `universe_top{n}{tag}{version}_{end}.pkl`):
    - "auto" (default): the current fix version (`panel_fixes.FIX_VERSION`) if that file exists,
      else the build as downloaded (with a printed note);
    - a version string, e.g. "dq1": that version, or FileNotFoundError;
    - None: the build as downloaded (what every registry row before 2026-11-01 P9 used)."""
    cache_dir = Path(os.path.expanduser(str(cache_dir)))
    if fixes is not None:
        from alpha_bot.data.panel_fixes import FIX_VERSION

        version = FIX_VERSION if fixes == "auto" else fixes
        pattern = (f"universe_top{n}{tag}{version}_{end.isoformat()}.pkl" if end is not None
                   else f"universe_top{n}{tag}{version}_*.pkl")
        fixed = sorted(cache_dir.glob(pattern))
        if fixed:
            return _tag(pd.read_pickle(fixed[-1]))
        if fixes != "auto":
            raise FileNotFoundError(f"no {pattern} in {cache_dir}; run scripts/build_data_fixes.py build")
        if sorted(cache_dir.glob(f"universe_top{n}{tag}_*.pkl")):
            print(f"[universe] no {version} data-fixed copy of top{n}{tag}; using the build as downloaded")
    if end is None:
        cached = sorted(cache_dir.glob(f"universe_top{n}{tag}_*.pkl"))
        if cached:
            return _tag(pd.read_pickle(cached[-1]))
    if tag:
        raise FileNotFoundError(f"no cached universe_top{n}{tag}_*.pkl; build it with build_universe(tag=...)")
    return _tag(build_universe(n=n, end=end, cache_dir=cache_dir))


def _tag(ud: UniverseData) -> UniverseData:
    """Mark the benchmark's source (pickles built before 2026-10-31 lack the tag)."""
    if not hasattr(ud, "panels"):  # e.g. test doubles
        return ud
    ud.panels.meta = {"benchmark_source": BENCHMARK_SOURCE, **(ud.panels.meta or {})}
    return ud


def survivorship_report(ud: UniverseData) -> dict:
    """How much of the universe consists of names that no longer trade today."""
    m = ud.membership
    last_bar = ud.panels.close.apply(lambda s: s.last_valid_index())
    end = ud.panels.close.index[-1]
    dead = last_bar < end - pd.Timedelta(days=10)
    per_year = {int(y): float(np.nanmean([dead[m.loc[d][m.loc[d]].index].mean() for d in g.index]))
                for y, g in m.groupby(m.index.year)}
    return {"members_ever": int(m.shape[1]), "members_since_delisted": int(dead.sum()),
            "avg_frac_of_monthly_universe_later_delisted": per_year}
