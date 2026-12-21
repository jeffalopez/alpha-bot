"""Every past session has a row in the slot's ``equity_log``: find the gaps, fill them, report what is left.

**Why rows go missing.** The engine writes the row for session S on the *next* session's morning run, from the
broker's ``last_equity`` (execution/live.py ``LiveEngine._performance``: ``equity_log[decision date] =
acct.last_equity``). So S gets no row when that next run never gets as far as ``_performance``:

- it never ran inside the order window (2026-12-11: no row for 2026-12-10 on all seven stock slots, a −2.9% SPY
  day), or
- it stopped before that line (``aborted`` returns first: slot3's 2026-12-01 turnover abort left no row for
  2026-11-30; a crash or a reconciliation halt does the same).

Stored drawdowns then skip the day, and `research/forward_exam.py` refuses a verdict over a window with a missing
session.

**The fix (monitor side; the engine is unchanged).** On every evaluated session (after the close) the monitor looks
for sessions between the log's first row and yesterday that have no row, and fills each from the broker's own
figure for that close, recorded by the first thing that saw it on the following session N:

1. the engine's report for N (``account.last_equity``; an aborted or halted run still writes its report),
2. the monitor's daily file for N (``reports/monitor/<slot>/N.json`` → ``today_broker.last_equity``, written on N
   between 05:00 and 20:00 ET: Alpaca's ``last_equity`` is the previous session's close throughout that time),
3. the broker now, when N is today (``acct.last_equity`` after today's close).

All three are the same number the engine would have written. A row is only ever added, never changed; the engine
state file is re-read just before the write and saved with the engine's own `save_state`. Every fill is logged
(``selfheal.log``, ``monitor.json`` → ``equity_backfill``). A session with no source stays missing and is reported
as LOG ``equity_log_gap`` (a record gap never stops trading).
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from alpha_bot.monitor.records import Layout, PaperRecords
from alpha_bot.monitor.tiers import LOG, Finding

CHECK = "equity_log_gap"
MONITOR_FROM, MONITOR_UNTIL = time(5, 0), time(20, 0)     # when a stored monitor `last_equity` is the prior close


def missing_sessions(log: dict[str, Any], days: list[date], today: date) -> list[date]:
    """Sessions in `days` from the log's first row to the one before `today` that have no row."""
    keys = sorted(k for k, v in (log or {}).items() if v is not None)
    if not keys:
        return []
    first = date.fromisoformat(keys[0])
    have = set(keys)
    return [d for d in days if first < d < today and str(d) not in have]


def _good(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def _from_report(rec: PaperRecords, n: date) -> float | None:
    rep = rec.reports.get(str(n)) or {}
    if str(rep.get("now") or "")[:10] != str(n):          # the run must have happened on N itself
        return None
    return _good((rep.get("account") or {}).get("last_equity"))


def _from_monitor(lay: Layout, n: date) -> float | None:
    p = lay.monitor_dir / f"{n}.json"
    try:
        h = json.loads(p.read_text())
        at = datetime.fromisoformat(str(h.get("generated_at")))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(h, dict) or at.date() != n or not MONITOR_FROM <= at.time() < MONITOR_UNTIL:
        return None
    return _good((h.get("today_broker") or {}).get("last_equity"))


def find_fills(rec: PaperRecords, days: list[date], today: date, acct=None) -> tuple[list[dict], list[date]]:
    """(rows that can be filled: {session, equity, source}, sessions with no source)."""
    log = (rec.state or {}).get("equity_log") or {}
    lay = rec.layout
    fills, left = [], []
    for s in missing_sessions(log, days, today):
        n = next((d for d in days if d > s), None)
        v, src = None, None
        if n is not None:
            v, src = _from_report(rec, n), f"{rec.report_rel}/{n}.json account.last_equity"
            if v is None:
                v, src = _from_monitor(lay, n), f"reports/monitor/{f'{rec.slot}/' if rec.slot else ''}{n}.json"
            if v is None and n == today and acct is not None:
                v, src = _good(getattr(acct, "last_equity", None)), "broker last_equity after the close"
        if v is None:
            left.append(s)
        else:
            fills.append({"session": str(s), "equity": v, "source": src})
    return fills, left


def write_fills(state_path: Path, fills: list[dict]) -> list[dict]:
    """Add the rows to the engine state on disk (re-read first; an existing row is never changed). Returns the
    rows actually written."""
    from alpha_bot.execution.state import read_json_object, save_state

    if not fills or not state_path.exists():
        return []
    state = read_json_object(state_path)
    log = state.setdefault("equity_log", {})
    done = [f for f in fills if log.get(f["session"]) is None]
    for f in done:
        log[f["session"]] = f["equity"]
    if done:
        save_state(state_path, state)
    return done


def backfill(rec: PaperRecords, days: list[date], today: date, acct=None, write: bool = True
             ) -> tuple[list[Finding], dict[str, Any]]:
    """Fill what can be filled (when `write`), update `rec.state` to match, and report the rest.
    Returns (findings, info: {"filled": [...], "missing": [...]})."""
    if not rec.state:
        return [], {"filled": [], "missing": []}
    fills, left = find_fills(rec, days, today, acct)
    done: list[dict] = []
    if fills and write:
        try:
            done = write_fills(rec.layout.state_dir / f"{rec.strategy}.json", fills)
        except Exception as e:  # noqa: BLE001 - a record repair never fails the monitor; the gap is reported
            left = sorted(set(left) | {date.fromisoformat(f["session"]) for f in fills})
            fills = []
            info_err = f"{type(e).__name__}: {e}"[:200]
        else:
            info_err = None
        for f in done:
            rec.state.setdefault("equity_log", {})[f["session"]] = f["equity"]
    else:
        info_err = None
    info: dict[str, Any] = {"filled": done if write else [], "missing": [str(d) for d in left]}
    if not write and fills:
        info["would_fill"] = fills
    if info_err:
        info["error"] = info_err
    out = []
    if left:
        out.append(Finding(CHECK, LOG, f"no paper-equity row for session(s) {', '.join(map(str, left))}: stored "
                                       f"drawdowns and the forward exam skip them, and nothing recorded the "
                                       f"broker's equity for those closes"[:900],
                           {"missing": [str(d) for d in left], **({"error": info_err} if info_err else {})}))
    return out, info
