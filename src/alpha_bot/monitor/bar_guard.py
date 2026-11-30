"""23/5 daily-bar guard (LOG tier; never blocks trading, never changes an order).

From the first session after the 23/5 launch (`data/session_bars.NIGHT_SESSION_START`, Mon 2026-12-07) the
after-close monitor rebuilds the daily open of SPY, QQQ, IWM, TLT and the slot's held symbols (capped) from the
SIP trade tape with Alpaca's own condition rules (first trade after 09:30 that may set an open) and compares it
with Alpaca's raw daily bar (0.5 bp). A night (Form T) print leaking into the daily open breaks the match;
before the launch it matched on every symbol-day checked (research/topics/intraday-literature.md). The previous
session is re-checked too: Alpaca dates trades by their own timestamp, so the bar can change after the monitor ran.

Rows go to ``reports/monitor/<slot>/bar_guard.csv`` (one row per symbol and session, re-runs replace); any
mismatch opens a ``daily_bar_23x5`` LOG alert whose detail says when it is systematic, i.e. time to set
``ALPHA_BOT_DAILY_OPEN_SOURCE=regular`` (the fix path in data/session_bars.py; default off). Before the
launch date the guard does nothing. Failures (no trades, network) are notes, never alerts.
"""
from __future__ import annotations

import csv
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.data import session_bars as sb
from alpha_bot.monitor.tiers import LOG, Finding

CHECK = "daily_bar_23x5"
CORE = ("SPY", "QQQ", "IWM", "TLT")
MAX_SYMBOLS = 40
CSV_NAME = "bar_guard.csv"
CSV_FIELDS = ["day", "symbol", "status", "daily_open", "ref_open", "open_diff_bps", "ref_ts", "note"]


def guard_symbols(held: list[str] | None) -> list[str]:
    extra = sorted({s for s in (held or []) if s and s.isascii() and s not in CORE})
    return list(CORE) + extra[:MAX_SYMBOLS - len(CORE)]


def run_bar_guard(held: list[str] | None, data, today: date, days: list[date], *,
                  active_from: date | None = None, budget_s: float = 30.0,
                  clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    """Check today's and the previous session's daily bars. Returns {"rows", "errors", "skipped", "elapsed_s"};
    never raises."""
    t0 = clock()
    active_from = active_from or sb.NIGHT_SESSION_START
    out: dict[str, Any] = {"rows": [], "errors": {}, "skipped": None, "elapsed_s": 0.0}
    check_days = [d for d in sorted(days) if active_from <= d <= today][-2:]
    if today < active_from or not check_days:
        out["skipped"] = f"inactive before {active_from} (23/5 launch)"
        return out
    syms = guard_symbols(held)
    try:
        daily = data.daily_bars(syms, check_days[0] - timedelta(days=7), today, "raw")
    except Exception as e:  # noqa: BLE001
        out["errors"]["daily"] = f"{type(e).__name__}: {e}"[:300]
        return out
    for day in check_days:
        if clock() - t0 > budget_s:
            out["errors"][str(day)] = "out of time budget"
            continue
        try:
            refs = sb.fetch_reference_opens(data.trades, syms, day)
        except Exception as e:  # noqa: BLE001
            out["errors"][str(day)] = f"{type(e).__name__}: {e}"[:300]
            continue
        ts = pd.Timestamp(day)
        for s in syms:
            df = daily.get(s)
            drow = df.loc[ts] if df is not None and ts in df.index else None
            out["rows"].append(sb.compare(day, s, drow, refs.get(s)))
    out["elapsed_s"] = round(clock() - t0, 2)
    return out


def findings_from(result: dict[str, Any], history: list[dict] | None = None) -> tuple[list[Finding], bool]:
    """(findings, evaluated). Evaluated only when at least one core symbol was compared on both sources."""
    rows = result.get("rows") or []
    compared = [r for r in rows if r.get("status") in ("ok", *sb.BAD)]
    if not any(r["symbol"] in CORE for r in compared):
        return [], False
    bad = [r for r in compared if r["status"] in sb.BAD]
    if not bad:
        return [], True
    pattern = sb.systematic([*(history or []), *bad])
    detail = (f"{len(bad)}/{len(compared)} daily bar(s) disagree with the trade-tape open"
              f"{' (SYSTEMATIC: set ALPHA_BOT_DAILY_OPEN_SOURCE=regular, data/session_bars.py)' if pattern else ''}: "
              + ", ".join(f"{r['day']} {r['symbol']} {r['status']}" for r in bad[:8]))
    return [Finding(CHECK, LOG, detail[:500], {"rows": bad, "systematic": pattern},
                    ["recorded only; no order changes (fix path is a flag, default off)"])], True


def read_csv(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    with Path(path).open() as fh:
        return list(csv.DictReader(fh))


def append_csv(path: Path, rows: list[dict]) -> None:
    """Append rows, replacing earlier rows for the same (day, symbol)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = {(r["day"], r["symbol"]) for r in rows}
    old = [r for r in read_csv(path) if (r.get("day"), r.get("symbol")) not in keys]
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in old + rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in CSV_FIELDS})
    tmp.replace(path)
