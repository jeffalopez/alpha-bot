"""Data-quality fixes for the Alpaca **research** stock panels (fix version `dq1`, 2026-11).

Research only: nothing in the live path (`data/live.py`, `execution/*`, `BulkBars.fetch`,
`AlpacaDataSource`) calls this module. It takes a cached `UniverseData` build
(`data/universe.py`) and returns a corrected copy, cached under a new name
(`universe_top{n}{tag}dq1_{end}.pkl`); the original pickle is never touched. Defects come from
`research/results/data_crosscheck_2026-11.md`; results in `research/results/data_fixes_2026-11.md`.

Three defect classes, applied in this order, only to events dated on or before `FIX_END`
(2022-12-31, the end of DEV; the holdout stays untouched):

1. **Ticker handoffs** (`handoff_cuts`): a cash merger, stock merger or rename after which the
   *same ticker* keeps trading as a different security (BHVN 2022-10-04: old Biohaven cashed
   out by Pfizer, new Biohaven Ltd lists under BHVN the next session). Raw and adjusted agree
   on the fake −94.5% day, so `universe.reconcile_adjusted` can't see it. The instrument is cut
   at the handoff: bars before it become `TICKER~YYYYMMDD` (the engine exits at its last close,
   i.e. near the deal price), bars from it on keep the ticker. Evidence: Alpaca's
   corporate-actions feed (acquiree / old symbol equal to the ticker, ±3 days) or
   `KNOWN_HANDOFFS`.
2. **Late off-exchange prints as the daily close** (`close_repairs`): Alpaca's daily close is
   the last trade it got, including FINRA TRF/ADF prints reported up to 16:08 that are not
   last-sale eligible (EWA 2019-03-06 +10%, SPY 2020-03-12 255.24 vs 248.11). Two-step test:
   (a) screen: the daily close is more than `max(0.5%, 6 × the symbol's median gap)` from both
   the closing-auction minute bar and the last regular-hours minute bar (minute bars don't carry
   those prints); (b) confirm: Yahoo's official close agrees with the minute bars, not with
   Alpaca's daily close. Step (b) is needed because minute bars also miss some genuine official
   closing prints (BIIB 2016-12-19: daily = Yahoo = 278.77, minutes 273.60/274.90); without it
   most screen hits would be "repairs" of correct closes. The replacement is Yahoo's close put on
   Alpaca's raw basis. Open/high/low are left alone.
3. **Spin-offs and stock dividends with a missing or wrong factor** (`distribution_fixes`):
   the economically right ex-date return is computed from raw prices,
   spin-off: (P_ex + rate × S_ex) / P_prev − 1, stock dividend: (P_ex × rate) / P_prev − 1,
   with S_ex the spin-off's raw close on the ex-date (Alpaca raw bars). When the adjusted
   series' ex-date return is too far from it (`decide_distribution`: 1% log, or 5% for a
   spin-off Alpaca did adjust), every adjusted bar before the ex-date is rescaled so the two
   agree (as `reconcile_adjusted` does). Events come from Alpaca's feed (`spin_offs`,
   `stock_dividends`; ~mid-2018 onward) plus `KNOWN_SPINOFFS` (well-known 2016–2022 spin-offs
   the feed lacks). Plausibility guards (corrected return within ±25%, a visible raw drop) turn
   a likely wrong rate or date into `rejected` instead of a fix. Yahoo's ex-date return is
   recorded for comparison and used only where no rate-based target exists (XLF/XLRE).

Adjusted volume is left as delivered. Every change is returned as a `Fix` record and stored in
the build's `info["data_fixes"]`; `fix_bars` applies rules 2 and 3 to one symbol's bars (ETFs).
"""
from __future__ import annotations

import json
import math
import os
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

FIX_VERSION = "dq1"
FIX_END = pd.Timestamp("2022-12-31")
CA_URL = "https://data.alpaca.markets/v1/corporate-actions"
BARS_URL = "https://data.alpaca.markets/v2/stocks/bars"
NY = ZoneInfo("America/New_York")
PRICE_COLS = ("open", "high", "low", "close")
ACTION_TYPES = ("spin_off", "stock_dividend", "cash_merger", "stock_merger", "stock_and_cash_merger",
                "name_change")

CLOSE_TOL = 0.005               # minimum |daily close / reference − 1| for a close repair
CLOSE_MULT = 6.0                # ... and at least this many times the symbol's median |gap|
DIST_TOL = 0.01                 # |log| gap between adjusted and economic ex-date return that triggers a fix
SPIN_OVERRIDE_TOL = 0.05        # ... when Alpaca did adjust the spin-off (a different spin-off price explains < 5%)
VENDOR_ADJUSTED = 0.002         # |log(adjusted / raw move)| above this = Alpaca applied some factor that day
DIST_MAX_ABS = 0.25             # a corrected ex-date return beyond ±25% is rejected
MIN_DROP_SHARE = 0.5            # distributions ≥ 2% of the price must show ≥ half of it as a raw drop
YAHOO_AGREE = 0.015             # reported: Yahoo's ex-date return agrees with the target within 1.5% (log)

# Spin-offs missing from Alpaca's corporate-actions feed (it starts ~mid-2018 and is incomplete),
# for names in the research panels: (parent, ex-date, spin-off symbol, spin-off shares per parent share).
# Public distribution terms; ex-dates checked against the first regular-way bar of the spin-off in
# Alpaca's raw data. `None` rate = use Yahoo's ex-date ratio (the "Yahoo-ratio patch").
KNOWN_SPINOFFS: tuple[tuple[str, str, str, float | None], ...] = (
    ("WRK", "2016-05-16", "NGVT", 1 / 6),
    ("HON", "2016-10-03", "ASIX", 1 / 4),
    ("APD", "2016-10-03", "VSM", 1 / 2),
    ("JCI", "2016-10-31", "ADNT", 1 / 10),
    ("YUM", "2016-11-01", "YUMC", 1.0),
    ("CAG", "2016-11-10", "LW", 1 / 3),
    ("XRX", "2017-01-03", "CNDT", 1 / 5),
    ("BIIB", "2017-02-02", "BIVV", 1 / 2),
    ("TGNA", "2017-06-01", "CARS", 1 / 3),
    ("MET", "2017-08-07", "BHF", 1 / 11),
    ("PNR", "2018-05-01", "NVT", 1.0),
    ("DOV", "2018-05-09", "APY", 1 / 2),
    ("WYN", "2018-06-01", "WH", 1.0),
    ("HON", "2018-10-01", "GTX", 1 / 10),
    ("HON", "2018-10-29", "REZI", 1 / 6),
    ("TRN", "2018-11-01", "ACA", 1 / 3),
    ("BGC", "2018-12-03", "NMRK", 0.463895),
    ("FTV", "2020-10-09", "VNT", 0.4),
    ("MRK", "2021-06-03", "OGN", 1 / 10),
    ("IBM", "2021-11-04", "KD", 1 / 5),
    ("EXC", "2022-02-02", "CEG", 1 / 3),
    ("UHAL", "2022-11-10", "UHAL.B", 9.0),      # 9 non-voting UHAL.B per UHAL (a share-class distribution)
    ("XLF", "2016-09-19", "XLRE", None),        # ETF in-kind XLRE distribution (not in the stock panels)
)

# Same ticker, different security from this session on, not visible as a gap in the bars.
KNOWN_HANDOFFS: tuple[tuple[str, str, str], ...] = (
    ("BHVN", "2022-10-04", "Pfizer cash-out of Biohaven Pharmaceutical; Biohaven Ltd lists as BHVN"),
)


@dataclass(frozen=True)
class Fix:
    instrument: str
    date: str
    kind: str                  # handoff | close | spin_off | stock_dividend | rejected
    before: float | None       # adjusted return into `date` before the fix (close: old close / ref − 1)
    after: float | None        # ... after the fix
    source: str                # alpaca_feed | known_list | minute_ref | yahoo
    detail: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Event:
    """A distribution to apply: spin-off (`new_symbol`, `rate` = new shares per parent share) or
    stock dividend (`rate` = shares after / shares before)."""
    kind: str                   # spin_off | stock_dividend
    symbol: str
    ex_date: pd.Timestamp
    rate: float | None
    new_symbol: str = ""
    source: str = "alpaca_feed"
    yahoo_ret: float | None = None   # Yahoo's adjusted ex-date return, if fetched
    extra: dict = field(default_factory=dict)


def base_symbol(inst: str) -> str:
    return inst.split("~")[0]


# ===================================================================== corporate actions (network, cached)
def parse_actions(payload: dict) -> list[dict]:
    """Alpaca /v1/corporate-actions JSON → flat records with a `type` key (singular type name)."""
    out = []
    for kind, lst in (payload.get("corporate_actions") or {}).items():
        t = kind[:-1] if kind.endswith("s") else kind
        for x in lst or []:
            out.append({"type": t, **x})
    return out


def fetch_actions(headers: dict, symbols: Iterable[str], start: date, end: date,
                  types: Iterable[str] = ACTION_TYPES, session=None, chunk: int = 50,
                  log: Callable[[str], None] = print) -> list[dict]:
    """All corporate-action records of `types` for `symbols` with dates in [start, end] (read-only)."""
    import requests

    sess = session or requests.Session()
    syms = sorted({base_symbol(s) for s in symbols})
    out: list[dict] = []
    for i in range(0, len(syms), chunk):
        token, tries = None, 0
        while True:
            p = {"symbols": ",".join(syms[i:i + chunk]), "types": ",".join(types),
                 "start": start.isoformat(), "end": end.isoformat(), "limit": 1000}
            if token:
                p["page_token"] = token
            r = sess.get(CA_URL, headers=headers, params=p, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                tries += 1
                if tries > 10:
                    r.raise_for_status()
                time.sleep(10)
                continue
            r.raise_for_status()
            j = r.json()
            out += parse_actions(j)
            token = j.get("next_page_token")
            if not token:
                break
        if (i // chunk) % 20 == 0:
            log(f"[actions] {min(i + chunk, len(syms))}/{len(syms)} symbols, {len(out)} records")
    # the same record can come back for two queried symbols (acquirer and acquiree)
    seen, uniq = set(), []
    for x in out:
        k = json.dumps(x, sort_keys=True)
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq


def events_from_actions(actions: list[dict], end: pd.Timestamp = FIX_END) -> list[Event]:
    """Spin-off and stock-dividend records → `Event`s (ex-date ≤ `end`)."""
    ev = []
    for x in actions:
        if not x.get("ex_date"):
            continue
        d = pd.Timestamp(x["ex_date"])
        if d > end:
            continue
        if x["type"] == "spin_off" and x.get("source_symbol") and x.get("new_symbol"):
            rate = float(x.get("new_rate") or 0) / float(x.get("source_rate") or 1)
            if rate > 0:
                ev.append(Event("spin_off", x["source_symbol"], d, rate, x["new_symbol"]))
        elif x["type"] == "stock_dividend" and x.get("symbol") and float(x.get("rate") or 0) > 0:
            # Alpaca's `rate` is the shares received per share held (0.05 = a 5% stock dividend)
            # or, in some records, already 1 + that; normalize to shares after / before.
            r = float(x["rate"])
            ev.append(Event("stock_dividend", x["symbol"], d, r if r >= 1 else 1 + r))
    return ev


def known_events(end: pd.Timestamp = FIX_END) -> list[Event]:
    return [Event("spin_off", p, pd.Timestamp(d), r, s, source="known_list")
            for p, d, s, r in KNOWN_SPINOFFS if pd.Timestamp(d) <= end]


def handoffs_from_actions(actions: list[dict], end: pd.Timestamp = FIX_END) -> list[tuple[str, pd.Timestamp, str]]:
    """(ticker, effective date, detail) for mergers / renames whose old ticker is the record's subject."""
    out = []
    for x in actions:
        t = x["type"]
        if t in ("cash_merger", "stock_merger", "stock_and_cash_merger"):
            sym, d = x.get("acquiree_symbol"), x.get("effective_date") or x.get("ex_date")
            succ = x.get("acquirer_symbol") or ""
        elif t == "name_change":
            sym, d = x.get("old_symbol"), x.get("process_date") or x.get("ex_date")
            succ = x.get("new_symbol") or ""
        else:
            continue
        if sym and d and pd.Timestamp(d) <= end and succ != sym:
            out.append((sym, pd.Timestamp(d), f"{t} → {succ or '?'}"))
    return out


# ===================================================================== minute reference closes (network, cached)
def session_closes(calendar_rows: list[dict]) -> dict[pd.Timestamp, pd.Timestamp]:
    """Alpaca /v2/calendar rows → {session date: close time (tz-aware New York)}."""
    out = {}
    for c in calendar_rows:
        d = pd.Timestamp(c["date"])
        out[d] = pd.Timestamp(f"{c['date']} {c['close']}").tz_localize(NY)
    return out


def reference_from_bars(bars: list[dict], close_time: pd.Timestamp, lookback_min: int = 5) -> dict | None:
    """Last regular-hours minute bar (start < close_time, within `lookback_min`) and the bar starting at
    close_time (the closing-auction minute). `bars`: Alpaca bar dicts with `t` (UTC ISO) and `c`, `v`."""
    ref, auct = None, None
    lo = close_time - pd.Timedelta(minutes=lookback_min)
    for b in bars:
        t = pd.Timestamp(b["t"]).tz_convert(NY)
        if lo <= t < close_time and (ref is None or t >= ref[0]):
            ref = (t, float(b["c"]))
        elif t == close_time:
            auct = (float(b["c"]), float(b.get("v", 0)))
    if ref is None:
        return None
    return {"ref_close": ref[1], "ref_minute": ref[0].strftime("%H:%M"),
            "auction_close": auct[0] if auct else np.nan, "auction_volume": auct[1] if auct else np.nan}


class CloseRefStore:
    """One pickle per session: DataFrame[symbol → ref_close, ref_minute, auction_close, auction_volume]
    under `<cache>/close_ref_v1/`. Resumable; files are written atomically and never deleted."""

    def __init__(self, cache_dir: Path | str, headers: dict | None = None, per_minute: int = 150,
                 batch: int = 500, log: Callable[[str], None] = print) -> None:
        self.dir = Path(os.path.expanduser(str(cache_dir))) / "close_ref_v1"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.headers = headers or {}
        self.min_interval = 60.0 / per_minute
        self.batch = batch
        self.log = log
        self._last = 0.0
        self.requests = 0

    def path(self, d: pd.Timestamp) -> Path:
        return self.dir / f"{pd.Timestamp(d).date().isoformat()}.pkl"

    def load(self, d: pd.Timestamp) -> pd.DataFrame | None:
        p = self.path(d)
        return pd.read_pickle(p) if p.exists() else None

    def load_all(self, days: Iterable[pd.Timestamp]) -> dict[pd.Timestamp, pd.DataFrame]:
        out = {}
        for d in days:
            f = self.load(d)
            if f is not None:
                out[pd.Timestamp(d)] = f
        return out

    def _get(self, sess, params: dict) -> dict:
        tries = 0
        while True:
            delay = self._last + self.min_interval - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()
            try:
                r = sess.get(BARS_URL, headers=self.headers, params=params, timeout=60)
            except Exception as e:  # noqa: BLE001 - network hiccup: back off and retry
                tries += 1
                if tries > 8:
                    raise
                self.log(f"[closeref] network error {type(e).__name__}, retry {tries}")
                time.sleep(5 * tries)
                continue
            self.requests += 1
            if r.status_code == 429 or r.status_code >= 500:
                tries += 1
                if tries > 12:
                    r.raise_for_status()
                time.sleep(10)
                continue
            if r.status_code == 400 and "invalid symbol" in r.text:
                bad = r.text.split("invalid symbol:")[-1].strip().strip('"}').strip()
                params = {**params, "symbols": ",".join(s for s in params["symbols"].split(",") if s != bad)}
                if not params["symbols"]:
                    return {}
                continue
            r.raise_for_status()
            return r.json()

    def fetch_day(self, d: pd.Timestamp, close_time: pd.Timestamp, symbols: list[str], session=None) -> pd.DataFrame:
        import requests

        sess = session or requests.Session()
        start = (close_time - pd.Timedelta(minutes=5)).tz_convert("UTC")
        end = (close_time + pd.Timedelta(seconds=59)).tz_convert("UTC")
        bars: dict[str, list[dict]] = {}
        syms = sorted(set(symbols))
        for i in range(0, len(syms), self.batch):
            token = None
            while True:
                p = {"symbols": ",".join(syms[i:i + self.batch]), "timeframe": "1Min",
                     "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "adjustment": "raw", "feed": "sip", "limit": 10000}
                if token:
                    p["page_token"] = token
                j = self._get(sess, p)
                for s, b in (j.get("bars") or {}).items():
                    bars.setdefault(s, []).extend(b)
                token = j.get("next_page_token")
                if not token:
                    break
        rows = {}
        for s, b in bars.items():
            ref = reference_from_bars(b, close_time)
            if ref:
                rows[s] = ref
        df = pd.DataFrame.from_dict(rows, orient="index",
                                    columns=["ref_close", "ref_minute", "auction_close", "auction_volume"])
        df.attrs["requested"] = len(syms)
        p = self.path(d)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
        df.to_pickle(tmp)
        os.replace(tmp, p)
        return df


# ===================================================================== pure fixes
def handoff_cuts(close: pd.DataFrame, raw_close: pd.DataFrame,
                 handoffs: Iterable[tuple[str, pd.Timestamp, str]], window_days: int = 3,
                 min_abs_move: float = 0.5, min_after: int = 5) -> list[tuple[str, pd.Timestamp, str]]:
    """Instrument cuts: (instrument, first session of the new security, detail).

    For each (ticker, date, detail): an instrument whose base is `ticker` and that keeps trading for at least
    `min_after` sessions after `date`. The cut is the session within ±`window_days` calendar days with the
    largest |raw log move|, if that move is at least log(1 + `min_abs_move`): a handoff to a different
    security moves the price level a lot, a rename of the same security doesn't (and isn't cut)."""
    out, seen = [], set()
    by_base: dict[str, list[str]] = {}
    for c in close.columns:
        by_base.setdefault(base_symbol(c), []).append(c)
    w = pd.Timedelta(days=window_days)
    for sym, d, detail in handoffs:
        for inst in by_base.get(sym, []):
            if inst not in raw_close.columns:
                continue
            rc = raw_close[inst].dropna()
            rc = rc[rc > 0]
            if len(rc) < 3 or rc.index[0] >= d or (rc.index > d).sum() < min_after:
                continue
            lr = np.log(rc / rc.shift(1)).abs()
            win = lr[(lr.index >= d - w) & (lr.index <= d + w)].dropna()
            if win.empty:
                continue
            day = win.idxmax()
            if win[day] < math.log(1 + min_abs_move) or (inst, day) in seen:
                continue
            seen.add((inst, day))
            out.append((inst, day, detail))
    return out


def close_repairs(raw_close: pd.DataFrame, refs: dict[pd.Timestamp, pd.DataFrame], tol: float = CLOSE_TOL,
                  mult: float = CLOSE_MULT, min_obs: int = 60) -> pd.DataFrame:
    """Days whose raw daily close matches neither the closing-auction minute nor the last regular minute.

    `refs`: {date: frame indexed by base symbol with `ref_close` (last bar before the session close) and
    optionally `auction_close` (the bar starting at the close: the auction print and same-minute trades)}.
    Minute bars leave out the non-last-sale-eligible prints that Alpaca's daily close can pick up, so a
    genuine closing-auction move (BIIB 2016-12-19: 273.60 at 15:59, 278.77 official) matches the auction
    minute and is kept, while a late print (SPY 2020-03-12: 255.24 vs 248.17) matches neither.

    gap = the smaller |log(daily / x)| over x in {auction minute, last minute} (signed). Repaired when
    |gap| > the symbol's threshold, max(tol, mult × median |gap|) over its days with a reference (needs
    ≥ `min_obs` days, else 2 × tol). The replacement is the auction-minute close, else the last minute.
    Returns DataFrame[instrument, date, raw_close, ref_close, gap, threshold] (ref_close = replacement)."""
    cols = ["instrument", "date", "raw_close", "ref_close", "gap", "threshold"]
    days = [d for d in sorted(refs) if d in raw_close.index and refs[d] is not None and len(refs[d])]
    if not days:
        return pd.DataFrame(columns=cols)

    def wide(col: str) -> pd.DataFrame:
        w = pd.DataFrame({d: (refs[d][col] if col in refs[d].columns else pd.Series(np.nan, index=refs[d].index))
                          .astype(float) for d in days}).T                  # dates x base symbols
        bases = [base_symbol(c) for c in raw_close.columns]
        return w.reindex(columns=sorted(set(bases)))[bases].set_axis(raw_close.columns, axis=1)

    rc = raw_close.loc[days]
    last, auct = wide("ref_close"), wide("auction_close")
    g_last = np.log(rc.where((rc > 0) & (last > 0)) / last.where(last > 0))
    g_auct = np.log(rc.where((rc > 0) & (auct > 0)) / auct.where(auct > 0))
    use_auct = g_auct.notna() & ~(g_last.abs() < g_auct.abs())
    gap = g_auct.where(use_auct, g_last)
    repl = auct.where(auct > 0).fillna(last.where(last > 0))
    n = gap.notna().sum()
    med = gap.abs().median()
    thr = pd.Series(np.where(n >= min_obs, np.maximum(math.log1p(tol), mult * med), 2 * math.log1p(tol)),
                    index=gap.columns)
    bad = gap.abs().gt(thr, axis=1) & repl.notna()
    st = bad.stack()
    st = st[st]
    if st.empty:
        return pd.DataFrame(columns=cols)
    idx = st.index
    out = pd.DataFrame({"instrument": idx.get_level_values(1), "date": idx.get_level_values(0)})
    out["raw_close"] = [rc.at[d, i] for d, i in idx]
    out["ref_close"] = [repl.at[d, i] for d, i in idx]
    out["gap"] = [gap.at[d, i] for d, i in idx]
    out["threshold"] = thr.reindex(out["instrument"]).to_numpy()
    return out.sort_values(["date", "instrument"]).reset_index(drop=True)


def confirm_close_repairs(cands: pd.DataFrame, raw_close: pd.DataFrame, yahoo_close: dict[str, pd.Series],
                          tol: float = CLOSE_TOL, window: int = 5, max_disp: float = 0.005) -> pd.DataFrame:
    """Keep only the minute-screen candidates (`close_repairs`) that a second source confirms.

    The minute bars alone can't tell a late print from a genuine closing-auction move (minute bars also
    leave out some official closing prints: BIIB 2016-12-19 official 278.77, last minutes 273.60/274.90).
    Yahoo's daily close is the listing exchange's official close. For each candidate, Yahoo's close on the
    day is put on Alpaca's raw basis with the median Yahoo/Alpaca ratio over `window` sessions on each side
    (which must agree within `max_disp`, else the two series aren't the same security and the candidate is
    dropped). Confirmed if the daily close is more than `tol` from Yahoo's and the minute reference is at
    most half as far. The replacement is Yahoo's close on Alpaca's basis. Adds columns `yahoo_close` and
    `confirmed`; returns all candidates (filter on `confirmed`)."""
    out = cands.copy()
    out["yahoo_close"] = np.nan
    out["confirmed"] = False
    for i, r in out.iterrows():
        y = yahoo_close.get(base_symbol(r.instrument))
        if y is None or r.date not in y.index or r.instrument not in raw_close.columns:
            continue
        a = raw_close[r.instrument]
        j = y.index.get_loc(r.date)
        near = [d for d in y.index[max(0, j - window):j + window + 1] if d != r.date]
        ratio = pd.Series({d: y[d] / a.get(d, np.nan) for d in near}).replace([np.inf, -np.inf], np.nan).dropna()
        ratio = ratio[ratio > 0]
        if len(ratio) < 4:
            continue
        k = float(ratio.median())
        if float((ratio / k - 1).abs().median()) > max_disp:
            continue
        yc = float(y[r.date]) / k
        if not yc > 0:
            continue
        d_daily, d_ref = abs(math.log(r.raw_close / yc)), abs(math.log(r.ref_close / yc))
        out.at[i, "yahoo_close"] = yc
        out.at[i, "confirmed"] = bool(d_daily > math.log1p(tol) and d_ref <= d_daily / 2)
    return out


def _confirmed(cands: pd.DataFrame, raw_close: pd.DataFrame, yahoo_close: dict[str, pd.Series] | None
               ) -> pd.DataFrame:
    if cands.empty or not yahoo_close:
        return cands.iloc[0:0]
    c = confirm_close_repairs(cands, raw_close, yahoo_close)
    c = c[c["confirmed"]].copy()
    c["ref_close"] = c["yahoo_close"]
    return c


def apply_close_repairs(fields: dict[str, pd.DataFrame], raw_close: pd.DataFrame,
                        repairs: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, list[Fix]]:
    """Set the adjusted close to adj × ref / raw on each repair day (raw close too). High/low are widened
    only if the new close falls outside them (it can't, in practice, as the minute close is inside the
    day's range); open untouched."""
    out = {k: v.copy() for k, v in fields.items()}
    rc = raw_close.copy()
    fixes = []
    close = out["close"]
    for r in repairs.itertuples():
        if r.instrument not in close.columns:
            continue
        a = close.at[r.date, r.instrument]
        if not (a > 0):
            continue
        new = a * r.ref_close / r.raw_close
        close.at[r.date, r.instrument] = new
        rc.at[r.date, r.instrument] = r.ref_close
        for k, fn in (("high", max), ("low", min)):
            if k in out and pd.notna(out[k].at[r.date, r.instrument]):
                out[k].at[r.date, r.instrument] = fn(out[k].at[r.date, r.instrument], new)
        fixes.append(Fix(r.instrument, str(r.date.date()), "close", float(r.raw_close / r.ref_close - 1), 0.0,
                         "minute_ref+yahoo", f"raw close {r.raw_close:g} → official close {r.ref_close:g}"))
    return out, rc, fixes


def economic_return(ev: Event, p_prev: float, p_ex: float, s_ex: float | None) -> float | None:
    """The total return a holder earned on the ex-date (raw prices)."""
    if not (p_prev > 0 and p_ex > 0) or ev.rate is None:
        return None
    if ev.kind == "stock_dividend":
        return p_ex * ev.rate / p_prev - 1
    if s_ex is None or not (s_ex > 0):
        return None
    return (p_ex + ev.rate * s_ex) / p_prev - 1


def distributed_share(ev: Event, p_prev: float, s_ex: float | None) -> float | None:
    """Value handed out, as a share of the parent's previous close."""
    if ev.rate is None or not (p_prev > 0):
        return None
    if ev.kind == "stock_dividend":
        return 1 - 1 / ev.rate
    return ev.rate * s_ex / p_prev if s_ex and s_ex > 0 else None


def _instrument_on(close: pd.DataFrame, sym: str, d: pd.Timestamp) -> tuple[str, pd.Timestamp] | None:
    """(instrument with base `sym` that has a bar on the first session ≥ d and one before it, that session)."""
    for inst in close.columns:
        if base_symbol(inst) != sym:
            continue
        s = close[inst].dropna()
        after = s.index[s.index >= d]
        if len(after) and (after[0] - d).days <= 4 and (s.index < after[0]).any():
            return inst, after[0]
    return None


def decide_distribution(ev: Event, r_adj: float, r_raw: float | None, target: float | None,
                        share: float | None) -> tuple[str, float | None, str]:
    """(decision, target used, note) for one event: `fix`, `keep` (the adjusted series is already right
    within tolerance) or `rejected` (no usable target, or it fails a plausibility check).

    1. No rate-based target (no spin-off price, or no rate): Yahoo's ex-date return if it was fetched and
       passed the identity check (`ev.yahoo_ret`), else `rejected`.
    2. Tolerance: 1% (log) for stock dividends (the target is exact) and for spin-offs Alpaca ignored; 5% for
       spin-offs Alpaca did adjust (which spin-off price to use, when-issued or first close, is a judgment
       call, so a vendor factor within 5% is left alone). Within it → `keep`.
    3. Plausibility: the corrected return must be within ±25%, and a distribution worth ≥ 2% of the price
       must show at least half of it as a raw drop that day (else the ex-date or rate is wrong) → `rejected`.
    Otherwise Yahoo is only reported: it ignores some spin-offs and stock dividends itself (SAN, CBSH, YUM)."""
    src_note = ""
    if target is None:
        if ev.yahoo_ret is None or not math.isfinite(ev.yahoo_ret):
            return "rejected", None, "no price for a rate-based target and no Yahoo check"
        target, src_note = ev.yahoo_ret, "Yahoo ratio (no rate-based target)"
    vendor = r_raw is not None and abs(math.log1p(r_adj) - math.log1p(r_raw)) > VENDOR_ADJUSTED
    tol = SPIN_OVERRIDE_TOL if (ev.kind == "spin_off" and vendor) else DIST_TOL
    gap = math.log1p(r_adj) - math.log1p(target)
    note = src_note
    if ev.yahoo_ret is not None and math.isfinite(ev.yahoo_ret) and not src_note:
        agree = abs(math.log1p(target) - math.log1p(ev.yahoo_ret)) <= YAHOO_AGREE
        note = f"Yahoo {ev.yahoo_ret:+.2%} {'agrees' if agree else 'differs'}"
    if abs(gap) <= tol:
        return "keep", target, note
    if abs(target) > DIST_MAX_ABS:
        return "rejected", target, f"target beyond ±{DIST_MAX_ABS:.0%}; {note}".strip("; ")
    if share is not None and share >= 0.02 and r_raw is not None and r_raw > -MIN_DROP_SHARE * share:
        return "rejected", target, f"no ex-date drop (raw {r_raw:+.2%} vs {share:.1%} distributed); {note}".strip("; ")
    return "fix", target, note


def distribution_fixes(close: pd.DataFrame, raw_close: pd.DataFrame, events: Iterable[Event],
                       spin_close: Callable[[str, pd.Timestamp], float | None]
                       ) -> tuple[list[tuple[str, pd.Timestamp, float, Fix]], list[dict]]:
    """Corrections (instrument, ex session, multiplier for every adjusted price before it, Fix) and one
    audit row per event found in the panel. `spin_close(symbol, date)`: the spin-off's raw close on the ex
    session (None if unknown)."""
    out, audit = [], []
    done: set[tuple[str, pd.Timestamp]] = set()
    for ev in sorted(events, key=lambda e: (e.ex_date, e.symbol)):
        hit = _instrument_on(close, ev.symbol, ev.ex_date)
        if hit is None:
            continue
        inst, d = hit
        if (inst, d) in done:
            continue
        a = close[inst].dropna()
        i = a.index.get_loc(d)
        prev = a.index[i - 1]
        r_adj = float(a.iloc[i] / a.iloc[i - 1] - 1)
        rc = raw_close[inst] if inst in raw_close.columns else pd.Series(dtype=float)
        p_prev, p_ex = float(rc.get(prev, np.nan)), float(rc.get(d, np.nan))
        r_raw = p_ex / p_prev - 1 if p_prev > 0 and p_ex > 0 else None
        s_ex = spin_close(ev.new_symbol, d) if ev.kind == "spin_off" and ev.new_symbol else None
        target = economic_return(ev, p_prev, p_ex, s_ex)
        share = distributed_share(ev, p_prev, s_ex)
        decision, used, note = decide_distribution(ev, r_adj, r_raw, target, share)
        if ev.kind == "spin_off":
            desc = f"{ev.symbol}→{ev.new_symbol} " + (f"rate {ev.rate:g}" if ev.rate is not None else "(no rate)")
        else:
            desc = f"{ev.symbol} stock dividend ×{ev.rate:g}"
        audit.append({"instrument": inst, "date": str(d.date()), "kind": ev.kind, "source": ev.source,
                      "event": desc, "spin_close": s_ex, "adj_ret": r_adj, "raw_ret": r_raw,
                      "target": used, "yahoo_ret": ev.yahoo_ret, "decision": decision, "note": note})
        if decision != "fix":
            continue
        done.add((inst, d))
        mult = (1 + r_adj) / (1 + used)       # prices before d × mult → ex-date return = target
        src = "yahoo" if note.startswith("Yahoo ratio") else ev.source
        out.append((inst, d, mult, Fix(inst, str(d.date()), ev.kind, r_adj, used, src,
                                       f"{desc}; {note}".strip("; "))))
    return out, audit


def apply_multipliers(fields: dict[str, pd.DataFrame], items: Iterable[tuple[str, pd.Timestamp, float, Fix]]
                      ) -> dict[str, pd.DataFrame]:
    out = {k: v.copy() for k, v in fields.items()}
    for inst, d, mult, _fix in items:
        if mult == 1.0:
            continue
        for k in PRICE_COLS:
            if k in out and inst in out[k].columns:
                col = out[k][inst]
                out[k].loc[out[k].index < d, inst] = col[col.index < d] * mult
    return out


def cut_instruments(fields: dict[str, pd.DataFrame], raw_close: pd.DataFrame, universe: pd.DataFrame,
                    ranks: pd.DataFrame | None, cuts: Iterable[tuple[str, pd.Timestamp, str]]
                    ) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.DataFrame, pd.DataFrame | None, list[Fix]]:
    """Split each cut instrument into `X~YYYYMMDD` (bars before the cut) and `X` (from the cut on).

    The new security's daily membership starts only at the first month-end ≥ its first bar (it wasn't
    ranked as itself before that); the old piece keeps the parent's membership up to its last bar."""
    f = {k: v.copy() for k, v in fields.items()}
    rc, uni = raw_close.copy(), universe.copy()
    rk = ranks.copy() if ranks is not None else None
    fixes = []
    for inst, d, detail in cuts:
        s = f["close"][inst]
        before = s[s.index < d].dropna()
        if before.empty:
            continue
        old = f"{inst}~{before.index[-1]:%Y%m%d}"
        r = float(s.get(d, np.nan) / before.iloc[-1] - 1)
        for k in f:
            f[k][old] = f[k][inst].where(f[k].index < d)
            f[k][inst] = f[k][inst].where(f[k].index >= d)
        rc[old] = rc[inst].where(rc.index < d)
        rc[inst] = rc[inst].where(rc.index >= d)
        uni[old] = uni[inst] & (uni.index < d)
        me = uni.index[(uni.index >= d)]
        # first month-end session on/after the cut
        month_ends = pd.Series(uni.index, index=uni.index).groupby(uni.index.to_period("M")).max()
        nxt = month_ends[month_ends >= d]
        start_new = nxt.iloc[0] if len(nxt) else (me[-1] if len(me) else d)
        uni[inst] = uni[inst] & (uni.index >= start_new)
        if rk is not None and inst in rk.columns:
            rk[old] = rk[inst].where(rk.index < d)
            rk[inst] = rk[inst].where(rk.index >= start_new)
        fixes.append(Fix(inst, str(d.date()), "handoff", r, None, "alpaca_feed" if "→" in detail else "known_list",
                         f"cut: {old} ends {before.index[-1].date()}; {detail}"))
    return f, rc, uni, rk, fixes


# ===================================================================== whole build
def fix_universe(ud, actions: list[dict], refs: dict[pd.Timestamp, pd.DataFrame],
                 spin_close: Callable[[str, pd.Timestamp], float | None],
                 yahoo: dict[str, dict] | None = None, bench_raw_close: pd.Series | None = None,
                 yahoo_close: dict[str, pd.Series] | None = None, end: pd.Timestamp = FIX_END,
                 log: Callable[[str], None] = print):
    """A corrected copy of a `universe.UniverseData` (the input is not modified) and the audit table.

    `actions`: Alpaca corporate-action records (`fetch_actions`); `refs`: {session: minute reference frame}
    (`CloseRefStore`); `spin_close(symbol, date)`: a spin-off's raw close; `yahoo`: {"SYM|YYYY-MM-DD": {status,
    yahoo_ret}} from the build script's Yahoo check; `bench_raw_close`: SPY raw closes for the benchmark repair;
    `yahoo_close`: {base symbol: Yahoo daily close} that confirms close repairs (none without it).
    Only events and sessions ≤ `end` are used. Returns (UniverseData, fixes: list[Fix], audit: DataFrame)."""
    from alpha_bot.backtest.vector import Panels
    from alpha_bot.data.universe import UniverseData

    p = ud.panels
    fields = {k: getattr(p, k) for k in ("open", "high", "low", "close", "volume")}
    fixes: list[Fix] = []
    # 1. ticker handoffs
    hand = handoffs_from_actions(actions, end) + [(s, pd.Timestamp(d), f"known: {t}") for s, d, t in KNOWN_HANDOFFS
                                                 if pd.Timestamp(d) <= end]
    cuts = handoff_cuts(fields["close"], ud.raw_close, hand)
    fields, raw_close, uni, ranks, fx = cut_instruments(fields, ud.raw_close, p.universe, ud.ranks, cuts)
    fixes += fx
    membership = ud.membership.copy()
    for inst, d, _ in cuts:
        old = [c for c in fields["close"].columns if c.startswith(f"{inst}~") and c not in ud.panels.close.columns]
        if inst in membership.columns:
            for o in old:
                membership[o] = membership[inst] & (membership.index < d)
            membership[inst] = membership[inst] & (membership.index >= d)
    log(f"[fixes] {len(fx)} ticker handoffs cut")
    # 2. late-print closes (DEV sessions only)
    refs = {d: f for d, f in refs.items() if d <= end}
    cands = close_repairs(raw_close.loc[:end], refs)
    rep = _confirmed(cands, raw_close, yahoo_close)
    fields, raw_close, fx = apply_close_repairs(fields, raw_close, rep)
    fixes += fx
    log(f"[fixes] {len(cands)} minute-screen close candidates, {len(fx)} confirmed by Yahoo and replaced")
    bench = p.benchmark.copy() if p.benchmark is not None else None
    if bench is not None and bench_raw_close is not None:
        brc = pd.DataFrame({"SPY": bench_raw_close.reindex(bench.index)})
        brep = _confirmed(close_repairs(brc.loc[:end], refs), brc, yahoo_close)
        bf, _, bfx = apply_close_repairs({k: bench[[k]].rename(columns={k: "SPY"}) for k in ("high", "low", "close")},
                                         brc, brep)
        for k in ("high", "low", "close"):
            bench[k] = bf[k]["SPY"]
        fixes += [Fix("benchmark:SPY", f.date, f.kind, f.before, f.after, f.source, f.detail) for f in bfx]
        log(f"[fixes] {len(bfx)} benchmark SPY closes replaced")
    # 3. spin-offs and stock dividends
    events = events_from_actions(actions, end) + known_events(end)
    for ev in events:
        y = (yahoo or {}).get(f"{ev.symbol}|{ev.ex_date.date()}")
        if y and y.get("status") == "ok":
            ev.yahoo_ret = float(y["yahoo_ret"])
    items, audit = distribution_fixes(fields["close"], raw_close, events, spin_close)
    fields = apply_multipliers(fields, items)
    fixes += [it[3] for it in items]
    rejected = [a for a in audit if a["decision"] == "rejected"]
    fixes += [Fix(a["instrument"], a["date"], "rejected", a["adj_ret"], a["target"], a["source"],
                  f"{a['event']}; {a['note']}") for a in rejected]
    log(f"[fixes] {len(items)} distribution factors corrected, {len(rejected)} rejected, "
        f"{sum(a['decision'] == 'keep' for a in audit)} already right")
    meta = {**(p.meta or {}), "data_fixes": FIX_VERSION}
    panels = Panels(**fields, universe=uni.reindex(columns=fields["close"].columns, fill_value=False),
                    benchmark=bench, meta=meta)
    info = {**ud.info, "data_fixes": [f.as_dict() for f in fixes], "fix_version": FIX_VERSION,
            "fix_end": str(end.date()), "instruments": int(fields["close"].shape[1])}
    out = UniverseData(panels=panels, raw_close=raw_close, membership=membership, info=info, ranks=ranks)
    return out, fixes, pd.DataFrame(audit)


def fix_bars(symbol: str, adj: pd.DataFrame, raw: pd.DataFrame, actions: list[dict],
             refs: dict[pd.Timestamp, pd.DataFrame], spin_close: Callable[[str, pd.Timestamp], float | None],
             yahoo_ret: dict[str, float] | None = None, yahoo_close: pd.Series | None = None,
             end: pd.Timestamp = FIX_END) -> tuple[pd.DataFrame, list[Fix]]:
    """The same close-repair and distribution rules for one symbol's adjusted bars (e.g. a research ETF such
    as XLF, whose 2016-09-19 XLRE distribution Alpaca ignores). `adj`/`raw`: OHLCV frames on session dates
    (raw = `adjustment=raw`); `yahoo_ret`: {"YYYY-MM-DD": Yahoo ex-date return} for hand-listed events
    without a rate; `yahoo_close`: Yahoo's daily close (confirms close repairs; none without it). Returns
    (fixed bars, fixes); the input is not modified."""
    a = adj[adj["volume"] > 0] if "volume" in adj.columns else adj
    r = raw[raw["volume"] > 0] if "volume" in raw.columns else raw
    fields = {k: a[[k]].rename(columns={k: symbol}) for k in PRICE_COLS if k in a.columns}
    rc = r[["close"]].rename(columns={"close": symbol}).reindex(a.index)
    cands = close_repairs(rc.loc[:end], {d: f for d, f in refs.items() if d <= end})
    rep = _confirmed(cands, rc, {symbol: yahoo_close} if yahoo_close is not None else None)
    fields, rc, fixes = apply_close_repairs(fields, rc, rep)
    events = [e for e in events_from_actions(actions, end) + known_events(end) if e.symbol == symbol]
    for e in events:
        y = (yahoo_ret or {}).get(str(e.ex_date.date()))
        if y is not None:
            e.yahoo_ret = float(y)
    items, audit = distribution_fixes(fields["close"], rc, events, spin_close)
    fields = apply_multipliers(fields, items)
    fixes += [it[3] for it in items]
    fixes += [Fix(x["instrument"], x["date"], "rejected", x["adj_ret"], x["target"], x["source"],
                  f"{x['event']}; {x['note']}") for x in audit if x["decision"] == "rejected"]
    out = a.copy()
    for k, f in fields.items():
        out[k] = f[symbol]
    return out, fixes
