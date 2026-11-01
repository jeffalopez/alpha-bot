"""Daily second-source price check for the held symbols (LOG tier; never blocks trading).

After the close, today's Alpaca close and adjusted return for every symbol the slot holds are
compared with Yahoo's chart API (`data/crosscheck.today_check`). Rows go to
``reports/monitor/<slot>/crosscheck.csv`` (append-only, one row per symbol and session), and a
``data_crosscheck`` LOG alert opens when any symbol diverges by more than 0.5% or has no bar
on the day in one source. The weekly digest lists the week's rows (`weekly_section`).

Cost: one Alpaca bars request batch (already-held symbols only) and one Yahoo request per
symbol, 8 in parallel, inside a hard wall-clock budget (default 20 s, Yahoo part 15 s).
Symbols not reached in time are recorded as ``no_yahoo`` (skipped) and are not an alert.
Yahoo outages or a missing second source are never an alert either: the check just records
that it couldn't run. Research and trading never read these files.
"""
from __future__ import annotations

import csv
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from alpha_bot.data.crosscheck import TOL, YahooRecent, summarize_rows, today_check
from alpha_bot.monitor.tiers import LOG, Finding

CHECK = "data_crosscheck"
CSV_FIELDS = ["day", "symbol", "status", "close_alpaca", "close_yahoo", "close_diff", "ret_alpaca", "ret_yahoo",
              "ret_diff", "note"]
ALERT_STATUSES = {"diverged", "missing_alpaca", "missing_yahoo"}


def run_crosscheck(symbols: list[str], data, today: date, *, yahoo: Any = None, budget_s: float = 20.0,
                   tol: float = TOL, clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    """Compare today's bars for `symbols`. Returns {"rows", "summary", "errors", "elapsed_s"}.
    Never raises: a failing source becomes a note in the result."""
    t0 = clock()
    syms = sorted({s for s in symbols if s and s.isascii()})
    out: dict[str, Any] = {"rows": [], "summary": {}, "errors": {}, "elapsed_s": 0.0}
    if not syms:
        return out
    try:
        bars = data.daily_bars(syms, today - timedelta(days=10), today, "all")
    except Exception as e:  # noqa: BLE001
        out["errors"]["alpaca"] = f"{type(e).__name__}: {e}"[:300]
        out["elapsed_s"] = clock() - t0
        return out
    left = max(1.0, min(budget_s - (clock() - t0), budget_s * 0.75))
    try:
        got, errs = (yahoo or YahooRecent()).fetch(syms, range_="1mo", budget_s=left)
    except Exception as e:  # noqa: BLE001
        out["errors"]["yahoo"] = f"{type(e).__name__}: {e}"[:300]
        got, errs = {}, {s: "Yahoo unavailable" for s in syms}
    rows = today_check(today, {s: bars.get(s) for s in syms if bars.get(s) is not None}, got, errs, tol=tol)
    have = {r["symbol"] for r in rows}
    rows += [{"day": str(today), "symbol": s, "status": "missing_alpaca", "note": "no Alpaca bars"}
             for s in syms if s not in have]
    out["rows"] = sorted(rows, key=lambda r: r["symbol"])
    out["summary"] = summarize_rows(out["rows"])
    out["elapsed_s"] = round(clock() - t0, 2)
    return out


def findings_from(result: dict[str, Any]) -> tuple[list[Finding], bool]:
    """(findings, evaluated). Evaluated only when Yahoo answered for at least one symbol, so an outage
    neither opens nor clears the alert."""
    rows = result.get("rows") or []
    answered = [r for r in rows if r.get("status") != "no_yahoo"]
    if not answered:
        return [], False
    bad = [r for r in answered if r.get("status") in ALERT_STATUSES]
    if not bad:
        return [], True
    detail = f"{len(bad)}/{len(answered)} held symbol(s) disagree with Yahoo: " + ", ".join(
        f"{r['symbol']} {r['status']}{' (' + r['note'] + ')' if r.get('note') else ''}" for r in bad[:8])
    return [Finding(CHECK, LOG, detail[:500], {"rows": bad, "summary": result.get("summary")},
                    ["recorded only; trading is unaffected (review in the weekly digest)"])], True


def append_csv(path: Path, rows: list[dict]) -> None:
    """Append rows, replacing earlier rows for the same (day, symbol) so a monitor re-run doesn't duplicate."""
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = {(r["day"], r["symbol"]) for r in rows}
    old = []
    if path.exists():
        with path.open() as fh:
            old = [r for r in csv.DictReader(fh) if (r.get("day"), r.get("symbol")) not in keys]
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in old + rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in CSV_FIELDS})
    tmp.replace(path)


def weekly_section(path: Path, start: date, end: date) -> list[str]:
    """Markdown lines for the weekly digest: the week's cross-check rows that weren't clean."""
    lines = ["## Data cross-check (Alpaca vs Yahoo, held symbols)", ""]
    if not Path(path).exists():
        return lines + ["No cross-check rows yet.", ""]
    with Path(path).open() as fh:
        rows = [r for r in csv.DictReader(fh) if str(start) <= r.get("day", "") <= str(end)]
    if not rows:
        return lines + ["No cross-check ran this week.", ""]
    bad = [r for r in rows if r["status"] in ALERT_STATUSES]
    skipped = sum(r["status"] == "no_yahoo" for r in rows)
    lines.append(f"{len(rows)} symbol-days checked, {len(bad)} disagreed by more than {TOL:.1%} or had no bar"
                 f"{f', {skipped} not checked (Yahoo unavailable or out of time)' if skipped else ''}. "
                 "Trading is never affected; persistent rows point at a data defect to fix in the loaders.")
    for r in bad[:20]:
        lines.append(f"- {r['day']} {r['symbol']}: {r['status']} {r.get('note') or ''}".rstrip())
    return lines + [""]
