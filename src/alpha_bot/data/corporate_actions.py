"""Repair splits that Alpaca's *adjusted* bars leave in place (shared by every Alpaca loader).

Alpaca's `adjustment=all` series sometimes skips a split. Known case: BIL's 1-for-2 reverse
split on 2017-11-30 shows as a fake **+100%** day (adjusted close 36.64 → 73.29). The raw
series shows the same ×2, because nothing was adjusted. Alpaca's own corporate-actions feed
*does* list the split (`reverse_splits`: ex 2017-11-30, old_rate 2, new_rate 1).

Detection (`detect_unadjusted_splits`), on bars with volume > 0:

1. The adjusted close-to-close move on day d is larger than `min_jump` (40%) and within
   `tol` (1%, log) of a clean split ratio (×2, ×1/4, ...).
2. If raw bars are given, the raw move on d must match the adjusted move (also within
   `tol`). If raw moved but adjusted didn't, the adjustment is fine. If adjusted moved but raw
   didn't, it's a different defect (`universe.reconcile_adjusted` handles those).
3. Evidence that it really is a split, not a genuine price move. One of:
   - `corporate_action`: Alpaca's corporate-actions feed lists a forward/reverse split for
     the symbol within ±3 calendar days of d, with the same price multiplier; or
   - `quiet_instrument`: the instrument's robust daily volatility over the 20 sessions on
     each side is ≤ 0.3% and the jump is ≥ 30 of those σ (cash and T-bill ETFs, which
     cannot move 100% in a day); or
   - `caller_asserted`: the caller passes `require_evidence=False`, saying the instrument
     cannot genuinely move that much (the old `stock_inputs.repair_unadjusted_splits`
     contract).

Repair (`apply_split_repairs`): every bar before d gets its prices multiplied by the split's
price multiplier and its volume divided by it, so the series is continuous and the last
bar is unchanged. Each repair is logged and returned as a `SplitRepair`.

Known non-split defects (`KNOWN_BAR_PATCHES`, `apply_known_bar_patches`, run after the split repair by
`BulkBars` and `AlpacaDataSource`): a short hand-checked list of days where Alpaca's adjusted bars are wrong
for another reason (XLF 2016: XLRE spin-off ignored and dividends applied 2-4×; EWA 2019-03-06: a late
FINRA TRF print taken as the close). Each patch sets that day's return to the official one and heals itself
(nothing changes once the delivered bars already agree). The broad, data-driven versions of these fixes for
the research stock panels live in `data/panel_fixes.py` (they need minute bars and Yahoo).
"""
from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import date

import numpy as np
import pandas as pd
import requests

CA_URL = "https://data.alpaca.markets/v1/corporate-actions"
SPLIT_TYPES = "forward_split,reverse_split"
PRICE_COLS = ("open", "high", "low", "close", "vwap")

# Clean split ratios (new shares per old share), forward and reverse.
CLEAN_SPLIT_RATIOS = sorted({*(float(x) for x in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 15, 20)),
                             *(1 / x for x in (1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50))})


@dataclass(frozen=True)
class SplitRepair:
    symbol: str
    date: str               # ex-date (first bar at the new price scale)
    multiplier: float       # price after / price before the split (reverse 1:2 → 2.0, forward 4:1 → 0.25)
    adj_return: float       # the fake close-to-close move in the adjusted series
    raw_return: float | None
    evidence: str           # corporate_action | quiet_instrument | caller_asserted

    def as_dict(self) -> dict:
        return asdict(self)

    def __str__(self) -> str:
        return (f"{self.symbol} {self.date}: unadjusted split ×{self.multiplier:g} "
                f"(adjusted move {self.adj_return:+.1%}, evidence {self.evidence})")


def nearest_clean_ratio(x: float) -> tuple[float, float]:
    """(clean ratio closest to x in log terms, |log distance|)."""
    best = min(CLEAN_SPLIT_RATIOS, key=lambda c: abs(math.log(x / c)))
    return best, abs(math.log(x / best))


def _session_dates(idx: pd.Index) -> pd.DatetimeIndex:
    """Tz-naive session dates (tz-aware UTC bar stamps are converted to New York dates)."""
    idx = pd.DatetimeIndex(idx)
    if idx.tz is not None:
        idx = idx.tz_convert("America/New_York").tz_localize(None)
    return idx.normalize()


def _traded(bars: pd.DataFrame) -> pd.DataFrame:
    b = bars[bars["close"] > 0]
    b = b[b["volume"] > 0] if "volume" in b.columns else b
    return b.set_axis(_session_dates(b.index))


def _robust_sigma(logret: pd.Series, d: pd.Timestamp, window: int = 20) -> float:
    i = logret.index.get_loc(d)
    around = pd.concat([logret.iloc[max(0, i - window):i], logret.iloc[i + 1:i + 1 + window]]).dropna()
    if len(around) < 5:
        return float("inf")
    return float(1.4826 * (around - around.median()).abs().median())


def _split_on(splits: pd.DataFrame | None, symbol: str, d: pd.Timestamp, multiplier: float, tol: float) -> bool:
    if splits is None or splits.empty:
        return False
    s = splits[splits["symbol"] == symbol] if "symbol" in splits.columns else splits
    near = s[(pd.to_datetime(s["ex_date"]) - d).abs() <= pd.Timedelta(days=3)]
    return bool(any(abs(math.log(float(m) / multiplier)) <= tol for m in near["multiplier"]))


def detect_unadjusted_splits(adj: pd.DataFrame, raw: pd.DataFrame | None = None, *, symbol: str = "",
                             splits: pd.DataFrame | None = None, require_evidence: bool = True,
                             min_jump: float = 0.4, tol: float = 0.01, quiet_sigma: float = 0.003,
                             quiet_multiple: float = 30.0, max_gap_days: int = 7) -> list[SplitRepair]:
    """Split jumps left in an adjusted series. See the module docstring for the rules.

    `splits`: DataFrame[symbol (optional), ex_date, multiplier] from `fetch_split_actions`.
    Jumps across a gap of more than `max_gap_days` calendar days (ticker reuse, relisting)
    are only repaired with corporate-action evidence."""
    b = _traded(adj)
    if len(b) < 2:
        return []
    c = b["close"].astype(float)
    x = c / c.shift(1)
    lr = np.log(x)
    rc = None
    if raw is not None and not raw.empty:
        rc = _traded(raw)["close"].astype(float).reindex(b.index)
    out: list[SplitRepair] = []
    for d in x.index[((x - 1).abs() > min_jump).fillna(False).to_numpy()]:
        xd = float(x[d])
        m, dist = nearest_clean_ratio(xd)
        if m == 1.0 or dist > tol:
            continue
        raw_ret = None
        if rc is not None:
            i = b.index.get_loc(d)
            r0, r1 = rc.iloc[i - 1], rc.iloc[i]
            if not (r0 > 0 and r1 > 0) or abs(math.log((r1 / r0) / xd)) > tol:
                continue            # raw disagrees: not an unadjusted split
            raw_ret = float(r1 / r0 - 1)
        if _split_on(splits, symbol, d, m, tol):
            evidence = "corporate_action"
        elif not require_evidence:
            evidence = "caller_asserted"
        else:
            prev = b.index[b.index.get_loc(d) - 1]
            sig = _robust_sigma(lr, d)
            if (d - prev).days > max_gap_days or not (sig <= quiet_sigma and abs(lr[d]) >= quiet_multiple * sig):
                continue
            evidence = "quiet_instrument"
        out.append(SplitRepair(symbol, str(d.date()), m, xd - 1, raw_ret, evidence))
    return out


def split_candidates(adj: pd.DataFrame, min_jump: float = 0.4, tol: float = 0.01) -> list[pd.Timestamp]:
    """Days whose adjusted move looks like a clean split ratio (cheap pre-filter, no evidence)."""
    b = _traded(adj)
    if len(b) < 2:
        return []
    x = b["close"] / b["close"].shift(1)
    out = []
    for d in x.index[((x - 1).abs() > min_jump).fillna(False).to_numpy()]:
        m, dist = nearest_clean_ratio(float(x[d]))
        if m != 1.0 and dist <= tol:
            out.append(d)
    return out


def apply_split_repairs(bars: pd.DataFrame, repairs: Iterable[SplitRepair]) -> pd.DataFrame:
    """Rescale every bar before each repair date: prices × multiplier, volume ÷ multiplier."""
    b = bars.copy()
    px = [c for c in PRICE_COLS if c in b.columns]
    b[px] = b[px].astype(float)
    if "volume" in b.columns:
        b["volume"] = b["volume"].astype(float)
    days = _session_dates(b.index)
    for r in repairs:
        before = days < pd.Timestamp(r.date)
        b.loc[before, px] = b.loc[before, px] * r.multiplier
        if "volume" in b.columns:
            b.loc[before, "volume"] = b.loc[before, "volume"] / r.multiplier
    return b


def repair_unadjusted_splits(adj: pd.DataFrame, raw: pd.DataFrame | None = None, *, symbol: str = "",
                             splits: pd.DataFrame | None = None, require_evidence: bool = True,
                             log: Callable[[str], None] | None = None, **kw) -> tuple[pd.DataFrame, list[SplitRepair]]:
    """`detect_unadjusted_splits` + `apply_split_repairs`. Logs each repair. Returns (bars, repairs)."""
    reps = detect_unadjusted_splits(adj, raw, symbol=symbol, splits=splits, require_evidence=require_evidence, **kw)
    if not reps:
        return adj, []
    for r in reps:
        if log:
            log(f"[split-repair] {r}")
    return apply_split_repairs(adj, reps), reps


# ---------------------------------------------------------------- known non-split defects (hand-listed)
@dataclass(frozen=True)
class BarPatch:
    """One known defect in Alpaca's adjusted daily bars that isn't a split, with the right ex-date return.

    `kind`:
    - "history": the day's move is wrong because a distribution's factor is missing or wrong (spin-off
      ignored, dividend applied several times). Every bar before `date` is rescaled (prices only, as a
      dividend/spin-off factor; volume left alone) so the close-to-close return on `date` is `target_return`.
    - "close": that one close is a bad print (a late FINRA TRF/ADF trade taken as the close). The close
      becomes previous close × (1 + `target_return`); the high/low are pulled in if the bad print set them.

    `target_return` = the official close-to-close total return that day (Yahoo official close plus the
    dividend, research/results/data_crosscheck_2026-11.md, `…_dev_flags.csv`). The patch is computed from the
    delivered bars each time, so it heals itself: if Alpaca fixes its data, the day's move already matches
    and nothing is changed."""
    symbol: str
    date: str
    kind: str                # history | close
    target_return: float
    note: str


# Each entry was root-caused against Yahoo's official close, Alpaca's raw bars and Alpaca's trades feed
# (research/results/data_crosscheck_2026-11.md → Root causes). DEV-era dates only.
KNOWN_BAR_PATCHES: dict[str, tuple[BarPatch, ...]] = {
    "XLF": (
        BarPatch("XLF", "2016-03-18", "history", 0.008877, "2016-03 dividend applied several times (+2.11% vs +0.89%)"),
        BarPatch("XLF", "2016-06-17", "history", -0.00084, "2016-06 dividend applied several times (+0.43% vs −0.08%)"),
        BarPatch("XLF", "2016-09-19", "history", 0.006376,
                 "XLRE in-kind spin-off ignored, 2016-09 dividend over-applied (−17.80% vs +0.64%)"),
    ),
    "EWA": (
        BarPatch("EWA", "2019-03-06", "close", 0.000935,
                 "16:00:00.58 FINRA TRF print (condition H) at 23.52 taken as the close; official 21.41"),
    ),
}
PATCH_TOL = 0.002          # |log gap| between the delivered move and the target at or below which nothing is done
PATCH_MAX = 0.35           # a gap above this means the bars aren't the ones the patch was written for: skip, log


def apply_known_bar_patches(bars: pd.DataFrame, symbol: str, log: Callable[[str], None] | None = None,
                            patches: dict[str, tuple[BarPatch, ...]] | None = None
                            ) -> tuple[pd.DataFrame, list[dict]]:
    """Apply `KNOWN_BAR_PATCHES[symbol]` to adjusted daily bars (after split repair). Returns (bars, applied
    records); the input is not modified, and a symbol with no patch comes back as the same object."""
    table = KNOWN_BAR_PATCHES if patches is None else patches
    todo = table.get(symbol, ())
    if not todo or bars is None or bars.empty or "close" not in bars.columns:
        return bars, []
    out = None
    applied: list[dict] = []
    for p in todo:
        b = out if out is not None else bars
        tr = _traded(b)
        d = pd.Timestamp(p.date)
        if d not in tr.index:
            continue
        i = tr.index.get_loc(d)
        if i == 0:
            continue
        prev, cur = float(tr["close"].iloc[i - 1]), float(tr["close"].iloc[i])
        gap = math.log((cur / prev) / (1 + p.target_return))
        if abs(gap) <= PATCH_TOL:
            continue                                   # already right (vendor fixed it, or applied before)
        if abs(gap) > PATCH_MAX:
            if log:
                log(f"[bar-patch] {symbol} {p.date}: move {cur / prev - 1:+.2%} too far from target "
                    f"{p.target_return:+.2%}; not patched")
            continue
        out = b.copy()
        px = [c for c in PRICE_COLS if c in out.columns]
        out[px] = out[px].astype(float)
        days = _session_dates(out.index)
        if p.kind == "history":
            m = math.exp(gap)                           # (1 + r_delivered) / (1 + target)
            out.loc[days < d, px] = out.loc[days < d, px] * m
        elif p.kind == "close":
            new = prev * (1 + p.target_return)
            row = days == d
            out.loc[row, "close"] = new
            if "high" in out.columns:
                hi = out.loc[row, "high"]
                lo_open = out.loc[row, "open"] if "open" in out.columns else pd.Series(new, index=hi.index)
                set_by_print = hi >= cur * (1 - 1e-9)
                out.loc[row, "high"] = np.where(set_by_print, np.maximum(lo_open, new), np.maximum(hi, new))
            if "low" in out.columns:
                out.loc[row, "low"] = np.minimum(out.loc[row, "low"], new)
        else:
            raise ValueError(f"unknown BarPatch kind {p.kind!r}")
        rec = {**asdict(p), "delivered_return": cur / prev - 1}
        applied.append(rec)
        if log:
            log(f"[bar-patch] {symbol} {p.date} ({p.kind}): {cur / prev - 1:+.2%} → {p.target_return:+.2%}; {p.note}")
    return (out if out is not None else bars), applied


# ---------------------------------------------------------------- Alpaca corporate actions (network)
def parse_split_actions(payload: dict) -> pd.DataFrame:
    """Alpaca /v1/corporate-actions JSON → DataFrame[symbol, ex_date, multiplier] (price multiplier
    = old_rate / new_rate: reverse 1-for-2 → 2.0, forward 4-for-1 → 0.25)."""
    rows = []
    for kind in ("forward_splits", "reverse_splits"):
        for ca in (payload.get("corporate_actions") or {}).get(kind, []) or []:
            old, new = float(ca.get("old_rate") or 0), float(ca.get("new_rate") or 0)
            if old > 0 and new > 0 and ca.get("ex_date"):
                rows.append({"symbol": ca.get("symbol", ""), "ex_date": pd.Timestamp(ca["ex_date"]),
                             "multiplier": old / new})
    return pd.DataFrame(rows, columns=["symbol", "ex_date", "multiplier"])


def fetch_split_actions(headers: dict, symbols: Iterable[str], start: date, end: date,
                        session: requests.Session | None = None, chunk: int = 50,
                        deadline_s: float | None = None) -> pd.DataFrame:
    """Forward/reverse splits for `symbols` with ex-dates in [start, end] from Alpaca. `deadline_s` (the trading
    engine's path): raise TimeoutError once that many seconds have passed, so rate limiting can't stall a run."""
    sess = session or requests.Session()
    t0 = time.monotonic()
    syms = sorted(set(symbols))
    frames = []
    for i in range(0, len(syms), chunk):
        token = None
        for _ in range(100):
            p = {"symbols": ",".join(syms[i:i + chunk]), "types": SPLIT_TYPES, "start": start.isoformat(),
                 "end": end.isoformat(), "limit": 1000}
            if token:
                p["page_token"] = token
            r = sess.get(CA_URL, headers=headers, params=p, timeout=30)
            if r.status_code == 429:
                if deadline_s is not None and time.monotonic() - t0 + 10 > deadline_s:
                    raise TimeoutError(f"split lookup rate-limited past its {deadline_s:g}s deadline")
                time.sleep(10)
                continue
            r.raise_for_status()
            j = r.json()
            frames.append(parse_split_actions(j))
            token = j.get("next_page_token")
            if not token:
                break
    frames = [f for f in frames if len(f)]
    return pd.concat(frames, ignore_index=True) if frames else parse_split_actions({})


def _rate(ca: dict, new: str, old: str) -> float | None:
    """New shares per old share from two rate fields; None when either is missing or not positive."""
    try:
        n, o = float(ca.get(new) or 0), float(ca.get(old) or 0)
    except (TypeError, ValueError):
        return None
    return n / o if n > 0 and o > 0 else None


def parse_position_actions(payload: dict) -> list[dict]:
    """Alpaca /v1/corporate-actions JSON → each action's share-count effect on a held position (the engine's
    reconciliation, `execution.corpactions.explain_mismatches`):
    ``{"kind": "split" | "exchange" | "spin_off", "old": symbol, "new": symbol | None, "ratio": float | None}``.
    split: `old` == `new`, shares × ratio (forward / reverse split, stock dividend). exchange: `old`'s shares
    become ratio × as many `new` shares (unit split, name change, stock merger); `new` None (cash merger,
    worthless removal): the shares just vanish. spin_off: `old` is kept and ratio × its shares of `new` appear."""
    acts = payload.get("corporate_actions") or {}
    out: list[dict] = []

    def add(kind: str, old, new, ratio) -> None:
        if old:
            out.append({"kind": kind, "old": old, "new": new or None, "ratio": ratio})

    for k in ("forward_splits", "reverse_splits"):
        for x in acts.get(k) or []:
            add("split", x.get("symbol"), x.get("symbol"), _rate(x, "new_rate", "old_rate"))
    for x in acts.get("stock_dividends") or []:
        r = float(x.get("rate") or 0)
        add("split", x.get("symbol"), x.get("symbol"), 1 + r if r > 0 else None)
    for x in acts.get("unit_splits") or []:
        add("exchange", x.get("old_symbol"), x.get("new_symbol"), _rate(x, "new_rate", "old_rate"))
    for x in acts.get("name_changes") or []:
        add("exchange", x.get("old_symbol"), x.get("new_symbol"), 1.0)
    for k in ("stock_mergers", "stock_and_cash_mergers"):
        for x in acts.get(k) or []:
            add("exchange", x.get("acquiree_symbol"), x.get("acquirer_symbol"),
                _rate(x, "acquirer_rate", "acquiree_rate"))
    for x in acts.get("cash_mergers") or []:
        add("exchange", x.get("acquiree_symbol"), None, None)
    for x in acts.get("worthless_removals") or []:
        add("exchange", x.get("symbol"), None, None)
    for x in acts.get("spin_offs") or []:
        add("spin_off", x.get("source_symbol"), x.get("new_symbol"), _rate(x, "new_rate", "source_rate"))
    return out
