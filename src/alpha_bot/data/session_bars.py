"""23/5 guard for Alpaca daily bars: the daily open rebuilt from the SIP trade tape and its condition codes.

From Sun 2026-12-06 US equities trade 23/5 (night session 21:00-04:00 ET on Nasdaq, Arca, EDGX, MEMX, 24X).
Night trades print with the Form T (extended-hours, ``T``) condition. Alpaca builds daily bars from SIP trades
by condition code (docs.alpaca.markets/docs/market-data-faq, read 2026-11-30): ``T``/``U`` trades add to the
daily **volume** but never set the daily open, close, high or low, while *minute* bars do include ``T`` trades.
Every daily strategy, the virtual runner and the labs read the daily ``open`` as the session's opening price, so
if a night print ever leaked into it (a new condition code, a vendor change) decisions and simulated fills
would silently move. Research and the pre-launch baseline: research/topics/intraday-literature.md.

Why trades and not the 09:30 minute bar: the minute bar's open is often a ``T``-flagged print in the first
milliseconds of 09:30 (MSFT 2026-11-24: minute open 490.79, daily open 490.13), so a minute-bar reference
disagreed with Alpaca's daily open by up to 13 bp on ordinary pre-launch days. Applying Alpaca's own condition
rules to the trade tape reproduces the daily open exactly (baseline: 0 mismatches).

- `qualifies_open(conditions, tape)`: may this trade set a daily open (Alpaca's daily-bar table)?
- `reference_open(trades)`: the first qualifying trade at/after 09:30 ET.
- `compare(day, symbol, daily_row, ref)`: ``ok`` | ``open_mismatch`` (> `OPEN_TOL_BPS`) | ``missing_daily`` |
  ``missing_reference``.
- **Fix path, off by default:** with ``ALPHA_BOT_DAILY_OPEN_SOURCE=regular`` the live data path
  (`data/live.AlpacaLiveData.daily_bars`) replaces each daily open on/after `NIGHT_SESSION_START` with
  `reference_open` (`regular_opens` + `apply_regular_opens`). The default (``bar``) keeps today's behaviour
  exactly. Turn it on only if the guard shows *systematic* mismatches (`systematic`).
"""
from __future__ import annotations

import math
import os
from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

NY = ZoneInfo("America/New_York")
NIGHT_SESSION_START = date(2026, 12, 7)   # first regular session after the 23/5 launch (Sun 2026-12-06 21:00 ET)
FLAG_ENV = "ALPHA_BOT_DAILY_OPEN_SOURCE"  # "bar" (default, Alpaca's daily open) | "regular" (trade-tape open)
OPEN_TOL_BPS = 0.5
REGULAR_OPEN = time(9, 30)
# Fetch windows after 09:30:00 (seconds): liquid names open in milliseconds, quiet ones may take minutes.
WINDOWS_S = ((0, 2), (2, 60), (60, 1800))
BAD = {"open_mismatch"}

# Alpaca daily-bar rules (market-data FAQ): codes that never set the daily open/close ...
NO_OPEN = {"C", "H", "I", "M", "N", "Q", "R", "T", "U", "V", "W", "7"}
# ... codes that set it only as the bar's first trade (we see trades from 09:30, so never "first": treat as no)
FIRST_ONLY = {"G", "P", "Z", "4"}
NO_OPEN_CTS = {"B"}                       # B = average-price trade on tapes A/B (bunched trade on C: allowed)

# fetch(symbols, start, end) -> symbol -> list of Alpaca trade dicts {"t", "p", "c", "z", ...}
TradeFetch = Callable[[list[str], datetime, datetime], dict[str, list[dict]]]


def daily_open_source() -> str:
    """The configured daily-open source: "bar" unless the env flag says "regular"."""
    return "regular" if os.environ.get(FLAG_ENV, "bar").strip().lower() == "regular" else "bar"


def qualifies_open(conditions: Iterable[str] | None, tape: str | None = None) -> bool:
    """True if a trade with these condition codes may set Alpaca's daily open (strictest code wins)."""
    cs = {str(c).strip() for c in (conditions or [])}
    if cs & (NO_OPEN | FIRST_ONLY):
        return False
    return not (tape in ("A", "B") and cs & NO_OPEN_CTS)


def reference_open(trades: list[dict] | None, day: date | None = None) -> dict | None:
    """{price, ts} of the first trade at/after 09:30 ET on `day` (if given) that may set the daily open."""
    best = None
    lo = pd.Timestamp(datetime.combine(day, REGULAR_OPEN, NY)) if day else None
    for t in trades or []:
        try:
            ts = pd.Timestamp(t["t"])
            px = float(t["p"])
        except (KeyError, TypeError, ValueError):
            continue
        ts = ts.tz_localize("UTC") if ts.tz is None else ts
        if (lo is not None and ts < lo) or not (math.isfinite(px) and px > 0):
            continue
        if qualifies_open(t.get("c"), t.get("z")) and (best is None or ts < best[0]):
            best = (ts, px)
    return None if best is None else {"price": best[1], "ts": best[0].tz_convert(NY).strftime("%H:%M:%S.%f")}


def fetch_reference_opens(fetch: TradeFetch, symbols: list[str], day: date) -> dict[str, dict]:
    """symbol -> reference_open for `day`, widening the window after 09:30 only for symbols still without one."""
    out: dict[str, dict] = {}
    t0 = datetime.combine(day, REGULAR_OPEN, NY)
    left = sorted(set(symbols))
    for a, b in WINDOWS_S:
        if not left:
            break
        got = fetch(left, t0 + timedelta(seconds=a), t0 + timedelta(seconds=b)) or {}
        for s in left:
            ref = reference_open(got.get(s), day)
            if ref is not None:
                out[s] = ref
        left = [s for s in left if s not in out]
    return out


def _bps(a: float, b: float) -> float:
    return (a / b - 1.0) * 1e4


def compare(day: date, symbol: str, daily_row: pd.Series | dict | None, ref: dict | None, *,
            open_tol_bps: float = OPEN_TOL_BPS) -> dict:
    """One CSV-ready row: Alpaca's daily open vs the trade-tape reference open."""
    row: dict = {"day": str(day), "symbol": symbol, "status": "ok", "note": ""}
    if daily_row is None:
        return {**row, "status": "missing_daily", "note": "no daily bar"}
    d_open = float(daily_row["open"])
    row["daily_open"] = d_open
    if ref is None:
        return {**row, "status": "missing_reference", "note": "no qualifying trade after 09:30"}
    row.update({"ref_open": ref["price"], "ref_ts": ref["ts"]})
    if not (math.isfinite(d_open) and d_open > 0):
        return {**row, "status": "open_mismatch", "note": "non-finite daily open"}
    diff = _bps(d_open, ref["price"])
    row["open_diff_bps"] = round(diff, 3)
    if abs(diff) > open_tol_bps:
        row["status"] = "open_mismatch"
        row["note"] = f"daily open {d_open:g} vs first regular trade {ref['price']:g} at {ref['ts']} ({diff:+.1f} bp)"
    return row


def systematic(rows: Iterable[dict], min_rows: int = 3, min_sessions: int = 2) -> bool:
    """True when open mismatches are a pattern, not a one-off: ≥ `min_rows` symbol-sessions over ≥ `min_sessions`
    sessions. That is the trigger to turn the fix path on (`FLAG_ENV=regular`)."""
    bad = [r for r in rows if r.get("status") in BAD]
    return len(bad) >= min_rows and len({r.get("day") for r in bad}) >= min_sessions


# ===================================================================== fix path (flag, default off)
def regular_opens(fetch: TradeFetch, symbols: list[str], sessions: Iterable[date]) -> dict[date, dict[str, float]]:
    """session -> symbol -> trade-tape reference open."""
    return {day: {s: r["price"] for s, r in fetch_reference_opens(fetch, symbols, day).items()}
            for day in sorted(set(sessions))}


def apply_regular_opens(bars: dict[str, pd.DataFrame], opens: dict[date, dict[str, float]]
                        ) -> tuple[dict[str, pd.DataFrame], list[dict]]:
    """Replace daily opens with the reference opens (high/low widened to contain the new open). Returns the
    patched bars and one record per changed bar. Sessions or symbols without a reference are left unchanged."""
    out, patches = {}, []
    for sym, df in bars.items():
        new = df
        for day, by_sym in opens.items():
            px = by_sym.get(sym)
            ts = pd.Timestamp(day)
            if px is None or ts not in df.index or float(df.at[ts, "open"]) == px:
                continue
            if new is df:
                new = df.copy()
            old = float(new.at[ts, "open"])
            new.at[ts, "open"] = px
            new.at[ts, "high"] = max(float(new.at[ts, "high"]), px)
            new.at[ts, "low"] = min(float(new.at[ts, "low"]), px)
            patches.append({"symbol": sym, "day": str(day), "old_open": old, "new_open": px})
        out[sym] = new
    return out, patches
