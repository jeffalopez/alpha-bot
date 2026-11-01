"""Read what the paper bot left on the `paper-reports` branch, the trading calendar, and retries.

Layout under ``root`` (a checkout of paper-reports):

    state/paper/<strategy>.json      engine state (execution/state.py)
    state/paper/monitor.json         monitor state (alerts, history)
    state/paper/{HALT_SAFE,DEGRADE,RESYNC}   flags (monitor/flags.py)
    reports/paper/YYYY-MM-DD.json    daily engine reports (execute mode; .dry-run.* ignored)
    reports/paper/runs.log           one line per engine run
    reports/paper/alerts.log         engine alerts
    reports/monitor/                 monitor daily JSON + selfheal.log
    reports/weekly/YYYY-MM-DD.md     weekly digest
    alerts/{open,resolved}/          alert files
    health.json                      machine-readable health

With paper slots (execution/slots.py) each slot has its own copy of the per-account files:
``state/<slot>/``, ``reports/<slot>/``, ``alerts/<slot>/``, ``reports/monitor/<slot>/``,
``reports/weekly/<slot>/`` and ``health/<slot>.json``; ``health.json`` and ``reports/weekly/`` at the
root combine all slots (monitor/combined.py). `Layout` maps both.
"""
from __future__ import annotations

import json
import re
import time as _time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar

import pandas as pd

T = TypeVar("T")

# NYSE full-day closures, used only when the broker calendar is unreachable (tests use the broker).
NYSE_HOLIDAYS = {date(*d) for d in [
    (2026, 1, 1), (2026, 1, 19), (2026, 2, 16), (2026, 4, 3), (2026, 5, 25), (2026, 6, 19), (2026, 7, 3),
    (2026, 9, 7), (2026, 11, 26), (2026, 12, 25),
    (2027, 1, 1), (2027, 1, 18), (2027, 2, 15), (2027, 3, 26), (2027, 5, 31), (2027, 6, 18), (2027, 7, 5),
    (2027, 9, 6), (2027, 11, 25), (2027, 12, 24)]}

RUN_LINE = re.compile(r"^(?P<ts>\S+) (?P<strategy>\S+) (?P<mode>execute|dry-run) (?P<status>[\w-]+): (?P<detail>.*?)"
                      r"(?: run=(?P<run_id>\S+))?$")
REPORT_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def retry(fn: Callable[[], T], *, attempts: int = 3, wait_s: float = 2.0, what: str = "call",
          log: Callable[[str], None] | None = None) -> T:
    """Call `fn` with exponential backoff (wait, 2×wait, …). Re-raises the last error."""
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - transient broker/data errors are retried, then surfaced
            if i == attempts - 1:
                raise
            if log:
                log(f"retry {what} ({i + 1}/{attempts - 1}) after {type(e).__name__}: {e}")
            _time.sleep(wait_s * (2 ** i))
    raise RuntimeError("unreachable")


def sessions(start: date, end: date, broker=None, log: Callable[[str], None] | None = None,
             wait_s: float = 2.0) -> tuple[list[date], str]:
    """Trading sessions in [start, end] and where they came from ("broker" or "fallback")."""
    if broker is not None:
        try:
            cal = retry(lambda: broker.get_calendar(start, end), what="get_calendar", log=log, wait_s=wait_s)
            return sorted(s.date for s in cal), "broker"
        except Exception as e:  # noqa: BLE001
            if log:
                log(f"calendar from broker failed ({e}); using the built-in NYSE holiday list")
    return [d.date() for d in pd.bdate_range(start, end) if d.date() not in NYSE_HOLIDAYS], "fallback"


@dataclass(frozen=True)
class Layout:
    """Where one account's files live under the paper-reports root (legacy single account or a slot)."""
    root: Path
    slot: str | None = None

    @property
    def state_rel(self) -> str:
        return f"state/{self.slot}" if self.slot else "state/paper"

    @property
    def report_rel(self) -> str:
        return f"reports/{self.slot}" if self.slot else "reports/paper"

    @property
    def state_dir(self) -> Path:
        return self.root / self.state_rel

    @property
    def report_dir(self) -> Path:
        return self.root / self.report_rel

    @property
    def alerts_dir(self) -> Path:
        return self.root / "alerts" / self.slot if self.slot else self.root / "alerts"

    @property
    def monitor_dir(self) -> Path:
        return self.root / "reports" / "monitor" / self.slot if self.slot else self.root / "reports" / "monitor"

    @property
    def weekly_dir(self) -> Path:
        return self.root / "reports" / "weekly" / self.slot if self.slot else self.root / "reports" / "weekly"

    @property
    def health_path(self) -> Path:
        return self.root / "health" / f"{self.slot}.json" if self.slot else self.root / "health.json"


@dataclass
class RunLine:
    ts: datetime
    strategy: str
    mode: str
    status: str
    detail: str
    run_id: str | None = None
    raw: str = ""


@dataclass
class PaperRecords:
    root: Path
    strategy: str
    state: dict[str, Any] | None
    reports: dict[str, dict] = field(default_factory=dict)        # fill_date → execute report
    runs: list[RunLine] = field(default_factory=list)
    alerts_log: list[str] = field(default_factory=list)
    slot: str | None = None
    problems: list[str] = field(default_factory=list)   # unreadable files (skipped), for the monitor

    @property
    def layout(self) -> Layout:
        return Layout(self.root, self.slot)

    @property
    def report_rel(self) -> str:
        return self.layout.report_rel

    @property
    def state_dir(self) -> Path:
        return self.layout.state_dir

    @property
    def report_dir(self) -> Path:
        return self.layout.report_dir

    def runs_on(self, d: date, mode: str = "execute") -> list[RunLine]:
        return [r for r in self.runs if r.mode == mode and r.ts.date() == d and r.strategy == self.strategy]

    def first_execute_day(self) -> date | None:
        days = [r.ts.date() for r in self.runs if r.mode == "execute" and r.strategy == self.strategy]
        days += [date.fromisoformat(k) for k in self.reports]
        return min(days) if days else None

    def latest_report(self, on_or_before: date | None = None) -> dict | None:
        ks = sorted(k for k in self.reports if on_or_before is None or k <= str(on_or_before))
        return self.reports[ks[-1]] if ks else None


def load_records(root: Path | str, strategy: str, slot: str | None = None) -> PaperRecords:
    root = Path(root)
    lay = Layout(root, slot)
    problems: list[str] = []

    def rel(p: Path) -> str:
        return str(p.relative_to(root)) if p.is_relative_to(root) else str(p)

    def read_obj(p: Path) -> dict | None:
        """A JSON object, or None (and a problem noted) if the file is truncated / garbage / not an object."""
        try:
            v = json.loads(p.read_text())
        except (OSError, ValueError) as e:            # ValueError includes UnicodeDecodeError
            problems.append(f"{rel(p)}: {type(e).__name__}: {e}"[:200])
            return None
        if not isinstance(v, dict):
            problems.append(f"{rel(p)}: not a JSON object ({type(v).__name__})")
            return None
        return v

    sp = lay.state_dir / f"{strategy}.json"
    state = read_obj(sp) if sp.exists() else None
    rd = lay.report_dir
    reports: dict[str, dict] = {}
    if rd.exists():
        for p in sorted(rd.iterdir()):
            if REPORT_NAME.match(p.name):
                r = read_obj(p)
                if r is None:
                    continue
                if r.get("mode") == "execute" and r.get("strategy") == strategy:
                    reports[p.stem] = r
    runs = []
    rl = rd / "runs.log"
    if rl.exists():
        for line in rl.read_text(errors="replace").splitlines():
            m = RUN_LINE.match(line.strip())
            if not m:
                continue
            try:
                ts = datetime.fromisoformat(m["ts"])
            except ValueError:
                continue
            runs.append(RunLine(ts, m["strategy"], m["mode"], m["status"], m["detail"], m["run_id"], line))
    al = rd / "alerts.log"
    alerts = al.read_text(errors="replace").splitlines() if al.exists() else []
    return PaperRecords(root, strategy, state, reports, runs, alerts, slot, problems)


BAD = ("aborted", "halted", "error")


def classify(rec: PaperRecords, d: date) -> tuple[str, dict[str, Any]]:
    """What happened on session `d`: ok | held | aborted | halted | error | kill_switch | late | missing.

    The report (written by the last run of the day, named by fill date) wins; without one, the
    execute lines of runs.log decide. Evidence carries run ids and log lines for the alert files.
    """
    rep = rec.reports.get(str(d))
    lines = rec.runs_on(d)
    ev: dict[str, Any] = {"runs_log": [r.raw for r in lines][-8:],
                          "run_ids": sorted({r.run_id for r in lines if r.run_id} |
                                            ({rep["run_id"]} if rep and rep.get("run_id") else set()))}
    if rep is not None:
        st = rep.get("status", "error")
        ev["report"] = f"{rec.report_rel}/{d}.json"
        ev["status"] = st
        if st in BAD:
            ev["failed_checks"] = [c for c in rep.get("checks", []) if not c.get("ok")][:10]
            if rep.get("error"):
                ev["error"] = rep["error"]
                ev["traceback"] = (rep.get("traceback") or "")[-1500:]
        if st in ("ok", "noop"):
            return "ok", ev
        return (st if st in (*BAD, "held") else "error"), ev
    if not lines:
        return "missing", ev
    sts = [(r.status, r.detail) for r in lines]
    if any(s == "error" for s, _ in sts):
        ev["error"] = next(dt for s, dt in sts if s == "error")
        return "error", ev
    if any("kill switch" in dt for _, dt in sts):
        return "kill_switch", ev
    if any("already completed" in dt for _, dt in sts):
        return "ok", ev
    return "late", ev


def alerts_log_for(rec: PaperRecords, d: date) -> list[str]:
    return [line for line in rec.alerts_log if line.startswith(str(d))][-10:]


def previous_session(days: list[date], d: date) -> date | None:
    xs = [x for x in days if x < d]
    return xs[-1] if xs else None


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())
