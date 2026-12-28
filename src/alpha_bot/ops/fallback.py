"""Local fallback runner: keeps the paper bot trading from Jeff's Mac when GitHub Actions doesn't run.

    python -m alpha_bot.ops.fallback setup                       # clone code + paper-reports, seed caches
    python -m alpha_bot.ops.fallback status --phase morning      # detection only: what is present / missing
    python -m alpha_bot.ops.fallback run --phase morning|postopen|afternoon|close|evening [--dry-run [--as-of ISO]]
    python -m alpha_bot.ops.fallback dispatch [--phase P] [--dry-run [--as-of ISO]]   # ask GitHub to run what's missing
    python -m alpha_bot.ops.fallback merge-scores [--dry-run]    # merge valid score-only PRs (ops/merge_scores.py)
    python -m alpha_bot.ops.fallback prewarm                     # month-edge nights: warm the stock slots' caches

launchd (ops/launchd/, scripts/install_fallback.sh) starts ``run`` a few minutes after each GitHub
schedule's grace deadline. The script itself decides from the ET clock and the Alpaca calendar whether
to act, so an early, late or repeated start is harmless. Earlier, the ``dispatch`` agent asks GitHub (workflow_dispatch)
to run any job that is still missing 15 min after its cron, so the local run is only the last resort (see
"dispatch first" below).

**What it does.** For every job of the phase it looks at the ``paper-reports`` branch for evidence
that GitHub already ran that job for today's session (``*_ran`` functions below). Only a job with no
evidence, inside its window, and no GitHub run of its workflow still in progress (Actions API; see
``_GithubGate``), is run locally, with exactly the workflow's command and only that slot's
two key variables (env indirection, as in Actions). The result is committed to ``paper-reports`` as
``fallback: <job> <utc>`` (the fallback's own ``reports/fallback/runs.log`` goes in a separate last commit)
and pushed. Before a trading job's engine runs, the slot's lease ``leases/<slot>.json`` is claimed with a push
(ops/lease.py, review M5): a GitHub run holding it → wait and re-plan (its results then show as evidence); the
lease is released in the job's result commit. Pushes are plain (never ``--force``; on rejection: fetch,
rebase, retry ×5). A rebase conflict (only possible now with a holder that outlived its lease, or a release
without leases) means another run touched the same files: the local commit is saved as a patch under
``<home>/rejected/`` and dropped, so GitHub's record wins. If GitHub is unreachable altogether (git too),
the run works from the local copy and keeps its commits for the next run that reaches GitHub; a clone that
never saw the branch runs nothing. Orders can't be
doubled in that race: client order ids are deterministic per (fill day, slot, strategy, symbol, side,
leg) (``safeguards.client_order_id``; the day-trade lab: per session/sleeve), the engine skips ids
already at the broker, Alpaca rejects a duplicate id, and an engine that finds orders its own state
doesn't know halts on ``unknown_order`` (tests/test_fallback.py drills both).

Phases and windows (America/New_York, relative to the Alpaca calendar's open/close of today's session):

| phase | job | GitHub schedule (ET) | deadline (act from) | act until |
|---|---|---|---|---|
| morning | paper slots (live.py) | 08:50 EDT; 07:50+08:50 EST | open − 18 (09:12) | open − 6 (09:24; OPG cut 09:28) |
| morning | day-lab exits (daylab run) | 08:50 / 09:15 | 09:12 | 12:00 (after the open: late market sells) |
| morning | virtual forward tests | after the paper jobs | 09:12 | 16:00 |
| postopen | paper post-open buy leg | dispatched 09:42 (fixed ET; no cron needed) | open + 30 (10:00) | 11:00 |
| postopen | day-lab exit repair (--phase repair) | dispatched 09:42 | open + 30 (10:00) | open + 120 (11:30) |
| afternoon | day-lab entries | 15:20 / 15:36 | close − 20 (15:40) | close − 12 (15:48; CLS cutoff 15:50) |
| close | day-lab late day-limit entries (paper) | 15:52 | close − 7 (15:53) | close − 3 (15:57) |
| evening | monitor (per slot, lab, combined) | 17:30 EDT / 16:30 EST | 18:00 | 23:30 |
| evening | forward-data archives (after the monitors) | in monitor.yml's combined job | 18:00 | 23:30 |

The evening deadline is 18:00 ET, not 17:30: GitHub's 21:30 UTC cron *is* 17:30 EDT in summer, so a 17:30 deadline
would race every summer run. The post-open phase runs a slot only when its state says a pass is due
(`execution/postopen.blocker`: this morning sent legs and no pass has finished, or the first pass left buys unfunded
and its one top-up pass is due from ~15 min after it: launchd's 10:15 / 10:20 / 10:40 ET starts); otherwise the job is
"present". The lab's post-open exit repair (sells what Alpaca's partial OPG fills left, and a multi-night lot's CLS
exit, which on a 13:00 early close only that run can send) runs when no execute run of the lab is logged since open +
1 (the GitHub gate's own test, `precheck.LAB_POSTOPEN_FROM`). The close phase (2026-11-03) exists for labs with
``paper_close_style: day_limit_late`` only (Alpaca paper has no real closing auction: the decided entry goes out as a
marketable `day` limit in [close − 10, close − 3)); it runs a lab whose state shows a sized sleeve with no entry sent
yet, or no decision at all (the engine decides then, capped at close − 16 as always). Early-close days: no
afternoon or close entries (the lab's ``trade_early_close`` default); morning and evening run as usual.
The evening's forward-data archives (borrow fees, FINRA short volume / Form 144 / ETF shares, options, the event
log; `ARCHIVE_STEPS`) are monitor.yml's fail-soft combined-job steps, run only after the monitor jobs are committed and
pushed: a failing archive never fails or delays a monitor and never sets the phase's exit code. A bounded catch-up
(`archive:backfill`, `archive_gaps`) re-fetches missed FINRA / Form 144 days, the two sources with permanent history.
Non-sessions (weekends, holidays): nothing runs. Unknown calendar (Alpaca unreachable): nothing runs (fail closed).
The calendar call is retried (3 tries, 3 s and 8 s apart) and every success is cached in ``calendar.json`` with the
next 14 days (`resilient_calendar`; 2026-12-04: three DNS failures, three phases lost). The cache answers only a
request whose whole date range it covers and only for 7 days after it was fetched; anything else still fails closed.

Logs: ``logs/fallback.log`` (this module's logger) rotates at 2 MB, 3 old files kept. ``logs/fallback.launchd.log``
(launchd's stdout/stderr of every job, append mode) is cut back to its last 256 KB when a run starts and finds it
over 2 MB (`trim_appended_log`): the newest lines, this run's included, are the ones kept.

Safety: paper only (``TRADING_MODE=paper`` is forced, as in the workflows). The kill switch and the
monitor's flags are respected exactly as the engines do, because the engines read them: the
``state/<slot>/KILL_SWITCH`` / ``HALT_SAFE`` / ``DEGRADE`` files come with the paper-reports checkout and
``ALPHA_BOT_KILL_SWITCH`` is passed through from the local environment or ``~/alpha-bot/.env`` (the
GitHub repo *variable* of that name can't be read from the Mac: use the state files, which stop both).
A ``<home>/DISABLE`` file turns the fallback off. A lock file (``flock``) stops two instances. Child
processes get ``HOME=<home>/envhome`` so the engines' own ``~/alpha-bot/.env`` loading finds nothing and
each process holds only the keys it was given. ``--dry-run`` works on a throwaway copy of the
checkout, passes ``--dry-run`` to every engine (read-only at the broker), commits and pushes nothing.

Local layout (``--home``, default ``~/alpha-bot-fallback``): ``code/`` (clone of ``main``, checked out each
run at the verified release ``ops/release.py`` resolves (``last-green``; the same code Actions runs); a run
that moved the clone restarts itself once on the new code, so its plan and slot config are never the previous
commit's), ``paper-reports/`` (clone of that branch), ``run/<slot>/`` (per-job working dir holding
``data/cache/...``, like Actions' per-slot cache), ``envhome/``, ``rejected/``, ``fallback.lock``.
Log: ``~/alpha-bot/logs/fallback.log``. No notifications.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time as _time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from alpha_bot.ops import lease as leases
from alpha_bot.ops import release as release_ref

NY = ZoneInfo("America/New_York")
log = logging.getLogger("alpha_bot.fallback")

PHASES = ("morning", "postopen", "afternoon", "close", "evening")
TRADING_KINDS = ("paper", "paper_postopen", "daylab_am", "daylab_pm", "daylab_repair", "daylab_close")
POSTOPEN_DEADLINE = timedelta(minutes=30)    # open + 30 = 10:00 ET: 18 min after the 09:42 dispatch
POSTOPEN_DISPATCH_FROM = timedelta(minutes=12)   # open + 12 = 09:42 ET: the pass starts ~09:45 (backtest: open)
POSTOPEN_SINCE = timedelta(minutes=5)       # = postopen.START_AFTER_OPEN: runs created from here are post-open
LAB_REPAIR_WINDOW = timedelta(minutes=120)   # = daylab LabParams.repair_window_min (repair acts in [open, +120))
PUSH_ATTEMPTS = 5
REEXEC_ENV = "ALPHA_BOT_FALLBACK_REEXECED"   # set in the re-exec'd process: re-exec at most once per start
EARLY_MORNING = timedelta(minutes=85)   # morning 'act from' when GitHub Actions is blocked: 08:05 ET
MAX_WAIT_S = 15 * 60          # started early: wait for the deadline at most this long, else do nothing


# ====================================================================== paths
@dataclass(frozen=True)
class Paths:
    home: Path
    python: Path
    log_file: Path
    env_file: Path
    code_dir: Path | None = None        # override: run this checkout's code instead of the main clone

    @classmethod
    def default(cls, home: str | None = None, **kw) -> Paths:
        h = Path(os.path.expanduser(home or os.environ.get("ALPHA_BOT_FALLBACK_HOME") or "~/alpha-bot-fallback"))
        repo = Path(os.path.expanduser("~/alpha-bot"))
        return cls(home=h, python=Path(kw.get("python") or repo / ".venv/bin/python"),
                   log_file=Path(kw.get("log_file") or repo / "logs/fallback.log"),
                   env_file=Path(kw.get("env_file") or repo / ".env"),
                   code_dir=Path(kw["code_dir"]) if kw.get("code_dir") else None)

    @property
    def code(self) -> Path:
        return self.code_dir or self.home / "code"

    @property
    def reports(self) -> Path:
        return self.home / "paper-reports"

    @property
    def lock(self) -> Path:
        return self.home / "fallback.lock"

    @property
    def envhome(self) -> Path:
        return self.home / "envhome"

    @property
    def rejected(self) -> Path:
        return self.home / "rejected"

    @property
    def ledger(self) -> Path:
        return self.home / "dispatches.json"

    @property
    def calendar_cache(self) -> Path:
        return self.home / "calendar.json"

    def run_dir(self, name: str) -> Path:
        return self.home / "run" / name


# ====================================================================== lock
class LockBusy(RuntimeError):
    pass


@contextlib.contextmanager
def instance_lock(path: Path, wait_s: float = 0.0, sleep: Callable[[float], None] = _time.sleep,
                  poll_s: float = 5.0) -> Iterator[None]:
    """Exclusive ``flock``; released by the OS even if the process dies. ``wait_s`` = how long to keep trying before
    giving up (0 = one try). 2026-12-18: a ``dispatch`` holding the lock made the afternoon and close day-lab runs
    exit at once ("another instance"), and both phases were missed; trading phases now wait (LOCK_WAIT_S)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")  # noqa: SIM115 - held for the duration of the context
    try:
        waited = 0.0
        while True:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as e:
                if waited >= wait_s:
                    raise LockBusy(f"another fallback instance holds {path}"
                                   + (f" (waited {waited:.0f}s)" if wait_s else "")) from e
                sleep(poll_s)
                waited += poll_s
        fh.seek(0)
        fh.truncate()
        fh.write(f"{os.getpid()} {datetime.now(NY).isoformat(timespec='seconds')}\n")
        fh.flush()
        yield
    finally:
        with contextlib.suppress(OSError):
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


# ====================================================================== sessions and windows
@dataclass(frozen=True)
class Session:
    date: date
    open: datetime
    close: datetime

    @property
    def early_close(self) -> bool:
        return self.close.astimezone(NY).time() < time(16, 0)


def windows(phase: str, s: Session, early: bool = False) -> dict[str, tuple[datetime, datetime]]:
    """Job kind → [act from, act until) in ET for `phase` on session `s`. ``early`` (morning only): GitHub is known
    to be blocked (ops/gh_block.py), so nobody else will run it: act from open − EARLY_MORNING (08:05 ET, when the
    dispatched Actions run would have started) instead of waiting for the last 18 minutes (12-16..12-18: the
    Mac-only runs finished 5-13 minutes before the 09:25 cutoff)."""
    o, c = s.open.astimezone(NY), s.close.astimezone(NY)
    day = s.date
    if phase == "morning":
        dl = o - (EARLY_MORNING if early else timedelta(minutes=18))
        return {"paper": (dl, o - timedelta(minutes=6)),
                "daylab_am": (dl, datetime.combine(day, time(12, 0), NY)),
                "virtual": (dl, datetime.combine(day, time(16, 0), NY))}
    if phase == "postopen":
        from alpha_bot.execution.postopen import window as po_window
        _, hi = po_window(s.open, s.close)
        return {"paper_postopen": (o + POSTOPEN_DEADLINE, hi),
                "daylab_repair": (o + POSTOPEN_DEADLINE, min(o + LAB_REPAIR_WINDOW, c - timedelta(minutes=2)))}
    if phase == "afternoon":
        return {"daylab_pm": (c - timedelta(minutes=20), c - timedelta(minutes=12))}
    if phase == "close":     # = daylab LabParams late_submit window [close − 10, close − 3); local deadline close − 7
        return {"daylab_close": (c - timedelta(minutes=7), c - timedelta(minutes=3))}
    if phase == "evening":
        return {"monitor": (datetime.combine(day, time(18, 0), NY), datetime.combine(day, time(23, 30), NY))}
    raise ValueError(f"phase must be one of {PHASES}, got {phase!r}")


# ====================================================================== evidence (pure, read the checkout)
def _runs_lines(path: Path, day: date) -> list[str]:
    if not path.exists():
        return []
    return [x for x in path.read_text(errors="replace").splitlines()
            if x.startswith(str(day)) and " execute " in x]


def _json(path: Path) -> dict | None:
    try:
        v = json.loads(path.read_text())
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def paper_ran(root: Path, slot, day: date) -> str | None:
    """Evidence that an execute run of paper slot `slot` happened for session `day` (any outcome)."""
    d = root / "state" / slot.name
    # any engine state file (the strategy can be overridden for slot1), never a dry-run copy
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        if p.name.endswith(".dry-run.json") or p.name == "monitor.json":
            continue
        st = _json(p)
        if st and st.get("last_completed") == str(day):
            return f"state {p.name} last_completed={day}"
    # a no-op for being outside the OPG window (e.g. GitHub's backup cron firing ~17 h late, at 01:12 ET of this
    # session: 2026-12-11) is not evidence that this session's morning run happened
    lines = [x for x in _runs_lines(root / "reports" / slot.name / "runs.log", day)
             if "outside the OPG submission window" not in x]
    return f"runs.log: {lines[-1][:120]}" if lines else None


def postopen_not_due(root: Path, slot, day: date, now: datetime | None = None) -> str | None:
    """Evidence that no post-open pass is (still) due for paper slot `slot` today: None = one is due (run it). A
    top-up pass (``topup_due``, execution/postopen.py) counts as due from its ``topup_after`` (with `now`)."""
    from alpha_bot.execution.postopen import due_in

    rows = due_in(root / "state" / slot.name, str(day), now)
    if any(b is None for _, b in rows):
        return None
    return "not due: " + ("; ".join(f"{n}: {b}" for n, b in rows)[:160] if rows else "no engine state")


def daylab_morning_ran(root: Path, slot, day: date) -> str | None:
    lines = [x for x in _runs_lines(root / "reports" / slot.name / "runs.log", day) if x[11:13] < "12"]
    return f"runs.log: {lines[-1][:120]}" if lines else None


def daylab_postopen_ran(root: Path, slot, day: date, open_dt: datetime) -> str | None:
    """An execute run of lab `slot` logged after the open (from open + 1, like precheck's LAB_POSTOPEN_FROM) and
    before noon: the dispatched ~09:42 ET repair run, GitHub's 13:50 UTC run in summer, or a late morning run
    (phase auto sells the leftovers at market too)."""
    lo = f"{(open_dt.astimezone(NY) + timedelta(minutes=1)):%H:%M}"
    lines = [x for x in _runs_lines(root / "reports" / slot.name / "runs.log", day) if lo <= x[11:16] < "12:00"]
    return f"runs.log: {lines[-1][:120]}" if lines else None


def daylab_afternoon_ran(root: Path, slot, day: date) -> str | None:
    st = _json(root / "state" / slot.name / "daylab.json") or {}
    sess = (st.get("sessions") or {}).get(str(day)) or {}
    if sess.get("decision") or sess.get("blocked"):
        return "state: afternoon " + ("decision" if sess.get("decision") else "blocked") + " recorded"
    lines = [x for x in _runs_lines(root / "reports" / slot.name / "runs.log", day)
             if x[11:13] >= "12" and "entry=before_window" not in x and "entry=-" not in x]
    return f"runs.log: {lines[-1][:120]}" if lines else None


def daylab_close_done(root: Path, slot, day: date) -> str | None:
    """Evidence that lab `slot` has nothing left for the late day-limit window today: blocked, or a decision whose
    sized sleeves all have a submitted entry order (or nothing to buy). None = run (no decision yet, or unsent)."""
    st = _json(root / "state" / slot.name / "daylab.json") or {}
    sess = (st.get("sessions") or {}).get(str(day)) or {}
    if sess.get("blocked") and not sess.get("decision"):
        return "state: entries blocked today"
    if not sess.get("decision"):
        return None
    qty = (sess.get("sizing") or {}).get("qty") or {}
    sent = {o.get("sleeve") for o in st.get("orders") or []
            if o.get("kind") == "entry" and o.get("session") == str(day) and o.get("submitted")}
    left = sorted(n for n, q in qty.items() if q and n not in sent)
    return None if left else f"state: every sized entry sent ({len(qty)} sized)"


def virtual_ran(root: Path, names: list[str], last_session: date) -> str | None:
    behind = []
    for n in names:
        st = _json(root / "state" / "virtual" / f"{n}.json") or {}
        if (st.get("through") or "") < str(last_session):
            behind.append(n)
    return None if behind else f"all {len(names)} ledgers through {last_session}"


def monitor_ran(root: Path, slot_name: str | None, day: date) -> str | None:
    h = _json(root / ("health.json" if slot_name is None else f"health/{slot_name}.json"))
    if not h or h.get("day") != str(day):
        return None
    # a run before the day's close (e.g. GitHub's 17:30 cron firing after midnight) evaluated nothing: not evidence
    if isinstance(h.get("today"), dict) and h["today"].get("pre_close"):
        return None
    return f"health day={day}"


# ====================================================================== forward-data archives (monitor.yml combined)
# research/topics/forward-data-archive.md. monitor.yml's combined job runs these after the combined health step, each
# fail-soft (`|| true`, continue-on-error, `timeout N`) and inert-safe (a release without the module skips). While
# Actions is blocked (2026-12-16 on) the Mac runs them after its monitors; borrow fees and options are snapshots that
# can never be fetched later, so every missed evening is lost for good.
ARCHIVE_DATA_KEYS = ("ALPACA_PAPER4_API_KEY", "ALPACA_PAPER4_SECRET_KEY")   # monitor.yml: slot4's pair, ...
ARCHIVE_DATA_AS = ("ALPACA_DATA_API_KEY", "ALPACA_DATA_SECRET_KEY")         # ... named so, in its own step
FORWARD_MODULE = "src/alpha_bot/data/forward_archive.py"


@dataclass(frozen=True)
class ArchiveStep:
    name: str
    module: str                    # the module file in the release; absent → skipped (as monitor.yml's `if [ ! -f`)
    marker: str | None             # text the module must contain (monitor.yml's grep for the options step)
    argv: tuple[str, ...]          # after `python -m`; {out} = the paper-reports root
    timeout: int                   # monitor.yml's `timeout N` (seconds)
    data_key: bool                 # slot4's pair as ALPACA_DATA_* (monitor.yml gives it to the options/events steps)
    commit_paths: tuple[str, ...]  # as monitor.yml's combined commit lists them


ARCHIVE_STEPS = (
    ArchiveStep("borrow_fees", "src/alpha_bot/data/borrow_fees.py", None,
                ("alpha_bot.data.borrow_fees", "archive", "--out", "{out}/data/forward/borrow_fees"), 50, False,
                ("data/forward/borrow_fees",)),
    ArchiveStep("forward", FORWARD_MODULE, None,
                ("alpha_bot.data.forward_archive", "run", "--out", "{out}/data/forward"),
                100, False, ("data/forward/finra_shvol", "data/forward/form144", "data/forward/etf_shares")),
    ArchiveStep("options", FORWARD_MODULE, "def archive_options",
                ("alpha_bot.data.forward_archive", "run", "--out", "{out}/data/forward", "--sources", "options"), 100,
                True, ("data/forward/options",)),
    ArchiveStep("events", "src/alpha_bot/research/event_log.py", None,
                ("alpha_bot.research.event_log", "run", "--out", "{out}/data/forward/events"), 55, True,
                ("data/forward/events",)),
    # Alpaca's monthly SEC Rule 605 summaries (data/rule605.py; keyless; reads the index at most weekly). monitor.yml
    # gets the same step ("Rule 605 archive (fail-soft)"); until it does, tests/test_fallback_archive.py lists it
    # as pending
    ArchiveStep("rule605", "src/alpha_bot/data/rule605.py", None,
                ("alpha_bot.data.rule605", "archive", "--out", "{out}/data/forward/rule605"), 60, False,
                ("data/forward/rule605",)),
    # not in monitor.yml: the Mac's catch-up of missed days (FINRA and EDGAR keep their files; see archive_gaps)
    ArchiveStep("backfill", FORWARD_MODULE, '"--dates"',
                ("alpha_bot.data.forward_archive", "run", "--out", "{out}/data/forward", "--sources", "finra,form144"),
                100, False, ("data/forward/finra_shvol", "data/forward/form144")),
)
ARCHIVE_BY_NAME = {a.name: a for a in ARCHIVE_STEPS}
DAY_ARG_STEPS = ("forward", "options")   # named by the ET session date (`--day`) when the release supports it
BACKFILL_WINDOW_DAYS = 30                # catch-up looks this many calendar days back ...
BACKFILL_FLOOR = date(2026, 11, 18)      # ... never before the G5 archive began
BACKFILL_MAX_DAYS = 8                    # ... and fetches at most this many days per run (oldest first)


def archive_gaps(root: Path, sessions: list[date], day: date, window: int = BACKFILL_WINDOW_DAYS) -> list[date]:
    """Sessions before `day` (in the window, from BACKFILL_FLOOR) with no FINRA short-volume or no Form 144 file,
    oldest first. Only these two sources can be fetched for a past day; `day` itself is the daily job's."""
    lo = max(BACKFILL_FLOOR, day - timedelta(days=window))
    d = root / "data" / "forward"
    return sorted(x for x in set(sessions) if lo <= x < day and not (
        (d / "finra_shvol" / f"{x}.csv.gz").exists() and (d / "form144" / f"{x}.csv.gz").exists()))


def archive_present(root: Path, step: str, day: date, sessions: list[date] | None = None) -> str | None:
    """Evidence that archive `step` already ran for session `day` (GitHub's combined job, or an earlier Mac run)."""
    d = root / "data" / "forward"
    one = {"borrow_fees": d / "borrow_fees" / f"{day}.csv.gz",       # named by IBKR's own (ET) timestamp
           "forward": d / "etf_shares" / f"{day}.csv.gz",            # the run's one same-day file (FINRA/EDGAR lag)
           "options": d / "options" / f"{day}.csv.gz"}.get(step)
    if one is not None:
        return f"{one.relative_to(root)} exists" if one.exists() else None
    if step == "events":    # bars/<UTC fetch stamp>.csv.gz: a fetch after that session's close (ET)
        bars = d / "events" / "bars"
        for p in sorted(bars.glob("*.csv.gz")) if bars.is_dir() else []:
            try:
                t = datetime.strptime(p.name[:16], "%Y-%m-%dT%H%MZ").replace(tzinfo=UTC).astimezone(NY)
            except ValueError:
                continue
            if t.date() == day and t.time() >= time(16, 0):
                return f"events/bars/{p.name} fetched after the close"
        return None
    if step == "rule605":   # monthly reports: an index read within the module's own interval is the evidence
        from alpha_bot.data.rule605 import CHECK_EVERY_DAYS, checked_recently

        now = datetime.combine(day, time(23, 59), tzinfo=NY)
        return (f"rule605 index checked within {CHECK_EVERY_DAYS} days"
                if checked_recently(d / "rule605", now) else None)
    if step == "backfill":
        if sessions is None:
            return None
        gaps = archive_gaps(root, sessions, day)
        return None if gaps else f"no FINRA / Form 144 gaps in the last {BACKFILL_WINDOW_DAYS} days"
    raise ValueError(f"unknown archive step {step!r}")


def archive_command(step: str, paths: Paths, out: Path, day: date, sessions: list[date] | None = None
                    ) -> tuple[list[str] | None, str]:
    """(argv, why) of archive `step`: monitor.yml's command, or None when the release lacks it (inert-safe) or the
    catch-up has nothing left. Plus, when the release supports them, `--day <session>` (forward, options: a run
    after 00:00 UTC must not name today's snapshot by tomorrow's date) and the catch-up's `--dates`."""
    a = ARCHIVE_BY_NAME[step]
    try:
        src = (paths.code / a.module).read_text(errors="replace")
    except OSError:
        return None, f"{a.module} not in this release: skipped"
    if a.marker and a.marker not in src:
        return None, f"{step} not in this release: skipped"
    argv = [str(paths.python), "-m", *(x.replace("{out}", str(out)) for x in a.argv)]
    if step in DAY_ARG_STEPS and '"--day"' in src:
        argv += ["--day", str(day)]
    if step == "backfill":
        gaps = archive_gaps(out, sessions or [], day)
        if not gaps:
            return None, "nothing left to catch up"
        argv += ["--dates", ",".join(str(x) for x in gaps[:BACKFILL_MAX_DAYS])]
    return argv, "ok"


# ====================================================================== jobs
@dataclass
class Job:
    name: str                      # "paper:slot2", "daylab_am:slot4", "virtual", "monitor:slot1", ...
    kind: str                      # paper | daylab_am | daylab_pm | virtual | monitor | monitor_lab | combined
    slot: str | None
    window: tuple[datetime, datetime]
    keys: tuple[str, str] | None   # (key_env, secret_env) passed to the child, nothing else
    commit_paths: tuple[str, ...]
    label: str                     # commit message body, after "fallback: "
    action: str = "pending"        # run | present | skip
    reason: str = ""
    rc: int | None = None
    pushed: str | None = None
    lease: str | None = None       # holder id of the slot lease this run claimed (ops/lease.py), released on commit
    step: str | None = None        # kind "archive": the ARCHIVE_STEPS name


def plan(phase: str, now: datetime, session: Session | None, prev_session: date | None, cfg, root: Path,
         env: dict[str, str], early: bool = False, archive_sessions: list[date] | None = None) -> list[Job]:
    """Every job of `phase` with its action (run / present / skip) and why. Pure: no network. `archive_sessions`:
    the recent sessions the evening's archive catch-up looks at (None: no catch-up)."""
    if session is None:
        return []
    win = windows(phase, session, early)
    day = session.date
    jobs: list[Job] = []

    def has_keys(slot) -> bool:
        return bool((env.get(slot.key_env) or "").strip() and (env.get(slot.secret_env) or "").strip())

    def add(job: Job, evidence: str | None, *, since=None, keys_ok=True, extra_skip: str | None = None):
        lo, hi = job.window
        if not keys_ok:
            job.action, job.reason = "skip", f"keys not set ({job.keys[0]} / {job.keys[1]})"
        elif since is not None and day < since:
            job.action, job.reason = "skip", f"not started (since {since})"
        elif extra_skip:
            job.action, job.reason = "skip", extra_skip
        elif evidence:
            job.action, job.reason = "present", evidence
        elif now < lo:
            job.action, job.reason = "skip", f"before the deadline {lo:%H:%M} ET"
        elif now >= hi:
            job.action, job.reason = "skip", f"missing, but past {hi:%H:%M} ET (too late to act)"
        else:
            job.action, job.reason = "run", "missing on paper-reports after the deadline"
        jobs.append(job)

    # Every day-trade lab (slot4 and slot7). Until 2026-11 only the first lab was planned, so slot7 had no
    # fallback: if Actions didn't run, its overnight lots weren't sold at the next open.
    labs = list(cfg.lab_slots().values())
    if phase == "morning":
        for s in cfg.trading_slots().values():
            add(Job(f"paper:{s.name}", "paper", s.name, win["paper"], (s.key_env, s.secret_env),
                    (f"state/{s.name}", f"reports/{s.name}", f"alerts/{s.name}"), f"paper {s.name}"),
                paper_ran(root, s, day), since=s.since, keys_ok=has_keys(s))
        for lab in labs:
            add(Job(f"daylab_am:{lab.name}", "daylab_am", lab.name, win["daylab_am"], (lab.key_env, lab.secret_env),
                    (f"state/{lab.name}", f"reports/{lab.name}"), f"daylab {lab.name} (morning)"),
                daylab_morning_ran(root, lab, day), since=lab.since, keys_ok=has_keys(lab))
        v = cfg.virtual
        if v is not None and v.strategies:
            vk = (v.data_key_env, v.data_secret_env)
            add(Job("virtual", "virtual", None, win["virtual"], vk, ("state/virtual", "reports/virtual"),
                    "virtual forward tests"),
                virtual_ran(root, sorted(v.strategies), prev_session) if prev_session else None,
                keys_ok=bool(env.get(vk[0]) and env.get(vk[1])))
    elif phase == "postopen":
        for s in cfg.trading_slots().values():
            add(Job(f"postopen:{s.name}", "paper_postopen", s.name, win["paper_postopen"], (s.key_env, s.secret_env),
                    (f"state/{s.name}", f"reports/{s.name}", f"alerts/{s.name}"), f"paper {s.name} (post-open)"),
                postopen_not_due(root, s, day, now), since=s.since, keys_ok=has_keys(s))
        for lab in labs:   # the lab's post-open exit repair (daylab.yml `--phase repair`, dispatched ~09:42 ET)
            add(Job(f"daylab_repair:{lab.name}", "daylab_repair", lab.name, win["daylab_repair"],
                    (lab.key_env, lab.secret_env), (f"state/{lab.name}", f"reports/{lab.name}"),
                    f"daylab {lab.name} (post-open repair)"),
                daylab_postopen_ran(root, lab, day, session.open), since=lab.since, keys_ok=has_keys(lab))
    elif phase == "afternoon":
        for lab in labs:
            early = None
            if session.early_close and not bool((lab.params or {}).get("trade_early_close", False)):
                early = "early-close day: the lab takes no entries"
            add(Job(f"daylab_pm:{lab.name}", "daylab_pm", lab.name, win["daylab_pm"], (lab.key_env, lab.secret_env),
                    (f"state/{lab.name}", f"reports/{lab.name}"), f"daylab {lab.name} (afternoon)"),
                daylab_afternoon_ran(root, lab, day), since=lab.since, keys_ok=has_keys(lab), extra_skip=early)
    elif phase == "close":
        for lab in labs:
            skip = None
            if (lab.params or {}).get("paper_close_style", "cls") != "day_limit_late":
                skip = "CLS lab (paper_close_style cls): its entries were the afternoon's"
            elif session.early_close and not bool((lab.params or {}).get("trade_early_close", False)):
                skip = "early-close day: the lab takes no entries"
            add(Job(f"daylab_close:{lab.name}", "daylab_close", lab.name, win["daylab_close"],
                    (lab.key_env, lab.secret_env), (f"state/{lab.name}", f"reports/{lab.name}"),
                    f"daylab {lab.name} (late day-limit entry)"),
                daylab_close_done(root, lab, day), since=lab.since, keys_ok=has_keys(lab), extra_skip=skip)
    else:
        for s in cfg.trading_slots().values():
            add(Job(f"monitor:{s.name}", "monitor", s.name, win["monitor"], (s.key_env, s.secret_env),
                    (f"state/{s.name}", f"reports/{s.name}", f"reports/monitor/{s.name}", f"reports/weekly/{s.name}",
                     f"alerts/{s.name}", f"health/{s.name}.json"), f"monitor {s.name}"),
                monitor_ran(root, s.name, day), keys_ok=has_keys(s))
        for lab in labs:   # no keys → the lab monitor itself writes "not_configured" (as in monitor.yml)
            add(Job(f"monitor_lab:{lab.name}", "monitor_lab", lab.name, win["monitor"], (lab.key_env, lab.secret_env),
                    (f"state/{lab.name}", f"reports/{lab.name}", f"reports/weekly/{lab.name}",
                     f"health/{lab.name}.json"),
                    f"monitor {lab.name} daylab"), monitor_ran(root, lab.name, day))
        add(Job("combined", "combined", None, win["monitor"], None,
                ("health.json", "reports/weekly", "reports/paper_adjust", "DASHBOARD.md"),
                "monitor combined"), monitor_ran(root, None, day))
        data_keys_ok = all((env.get(k) or "").strip() for k in ARCHIVE_DATA_KEYS)
        for a in ARCHIVE_STEPS:     # after the monitors, always (Fallback._run acts on them last)
            add(Job(f"archive:{a.name}", "archive", None, win["monitor"], ARCHIVE_DATA_KEYS if a.data_key else None,
                    a.commit_paths, f"archive {a.name}", step=a.name),
                archive_present(root, a.name, day, archive_sessions),
                # without slot4's pair the options step does nothing and the event log only its EDGAR part; a
                # planned job always has its keys (tests/property/test_prop_fallback.py), and the Mac has them
                keys_ok=data_keys_ok or not a.data_key,
                extra_skip="no calendar for the catch-up" if a.name == "backfill" and archive_sessions is None
                else None)
    return jobs


# ====================================================================== GitHub runs in progress
# A GitHub run that is still running (a heavy bootstrap, or one about to be killed at its step timeout) has
# left no trace on paper-reports yet, so the branch alone can't tell "missing" from "in progress". Before
# acting, ask the Actions API whether a run of the job's workflow is still queued/running: if so, wait for it
# and re-read the branch (its record wins); if it's still running at the job's cutoff, don't double it. API
# unknown (no token, network): wait until open − 10 (09:20 ET; afternoon close − 16) before acting.
WORKFLOWS = {"paper": "paper-trade.yml", "virtual": "paper-trade.yml", "daylab_am": "daylab.yml",
             "daylab_pm": "daylab.yml", "monitor": "monitor.yml", "monitor_lab": "monitor.yml",
             "combined": "monitor.yml", "paper_postopen": "paper-trade.yml", "daylab_repair": "daylab.yml",
             "daylab_close": "daylab.yml", "archive": "monitor.yml"}
POLL_S = 30
MAX_GH_WAIT = timedelta(minutes=25)   # a run stuck longer than this: give up (the lock must not block all day)
RUN_MAX_AGE_H = 6        # an unfinished run older than this isn't today's job (e.g. the night prewarm)
GH_USER = "jeffalopez"
QUEUED_STATUSES = ("queued", "waiting", "pending", "requested")
QUEUED_STALE = timedelta(minutes=10)   # queued this long without a runner: treat as not running (see github_checker)


def repo_slug(url: str) -> str | None:
    """owner/name of a GitHub remote URL (ssh host aliases like ``github-jeff`` included), else None."""
    m = re.search(r"github[^:/]*[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$", url or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def _gh_token() -> str | None:
    """Token of Jeff's gh login (never logged). GH_TOKEN in the environment wins."""
    if os.environ.get("GH_TOKEN"):
        return os.environ["GH_TOKEN"]
    gh = shutil.which("gh") or "/opt/homebrew/bin/gh"
    try:
        p = subprocess.run([gh, "auth", "token", "--user", os.environ.get("ALPHA_BOT_GH_USER", GH_USER)],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    tok = p.stdout.strip()
    return tok if p.returncode == 0 and tok else None


def _github_get(url: str, token: str) -> dict:
    import urllib.request

    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                               "Accept": "application/vnd.github+json",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed https://api.github.com URL
        return json.loads(r.read().decode())


def github_checker(slug: str | None, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
                   ) -> Callable[[str], bool | None]:
    """workflow file → True (a recent run is queued/in progress), False (none), None (can't tell)."""
    def check(workflow: str) -> bool | None:
        if not slug:
            return None
        token = _gh_token()
        if not token:
            log.warning("GitHub API: no gh token; status of %s unknown", workflow)
            return None
        try:
            data = _github_get(f"https://api.github.com/repos/{slug}/actions/workflows/{workflow}/runs?per_page=30",
                               token)
        except Exception as e:  # noqa: BLE001 - any failure: unknown, never "not running"
            log.warning("GitHub API: %s for %s; status unknown", type(e).__name__, workflow)
            return None
        runs = data.get("workflow_runs") if isinstance(data, dict) else None
        if not isinstance(runs, list):
            return None
        now = clock()
        since = now - timedelta(hours=RUN_MAX_AGE_H)
        for r in runs:
            if not isinstance(r, dict) or r.get("status") == "completed":
                continue
            try:
                created = datetime.fromisoformat(str(r.get("created_at")).replace("Z", "+00:00"))
            except ValueError:
                continue
            if created < since:
                continue
            # A run that never left the queue isn't running anything: it can't race us now, and when it starts later
            # it finds today's state and order ids (the late-cron race). Don't let it block the local run.
            if r.get("status") in QUEUED_STATUSES and now - created >= QUEUED_STALE:
                continue
            return True
        return False
    return check


def unknown_until(job: Job, s: Session) -> datetime:
    """With GitHub's status unknown, the latest a job waits before acting anyway."""
    if job.kind in ("paper", "virtual", "daylab_am"):
        return s.open.astimezone(NY) - timedelta(minutes=10)
    if job.kind == "daylab_pm":
        return s.close.astimezone(NY) - timedelta(minutes=16)
    return job.window[0]


class _GithubGate:
    """Splits the jobs to run into ready-now and wait-for-GitHub, across the rounds of one fallback run."""

    def __init__(self, check: Callable[[str], bool | None]) -> None:
        self.check = check
        self.seen_busy: set[str] = set()
        self.settled: set[str] = set()
        self.started: datetime | None = None

    def split(self, todo: list[Job], s: Session, now: datetime, *, report_only: bool
              ) -> tuple[list[Job], list[Job], float]:
        self.started = self.started or now
        state: dict[str, bool | None] = {}
        for wf in sorted({WORKFLOWS[j.kind] for j in todo}):
            try:
                state[wf] = self.check(wf)
            except Exception:  # noqa: BLE001
                state[wf] = None
        ready, pending, waits = [], [], []
        for j in todo:
            wf = WORKFLOWS[j.kind]
            st = state[wf]
            if st:
                self.seen_busy.add(wf)
                if report_only:
                    j.reason += f"; GitHub {wf} run in progress (a real run waits for it)"
                    ready.append(j)
                elif now >= min(j.window[1] - timedelta(seconds=POLL_S + 60), self.started + MAX_GH_WAIT):
                    j.action, j.reason = "skip", f"GitHub {wf} run still in progress at {now:%H:%M} ET: not doubling it"
                else:
                    pending.append(j)
                    waits.append(POLL_S)
            elif st is None:
                until = unknown_until(j, s)
                if report_only:
                    j.reason += "; GitHub status unknown" + (f" (a real run waits until {until:%H:%M} ET)"
                                                            if now < until else "")
                    ready.append(j)
                elif now >= until:
                    ready.append(j)
                else:
                    pending.append(j)
                    waits.append(min(POLL_S, (until - now).total_seconds()))
            elif wf in self.seen_busy and wf not in self.settled and not report_only:
                pending.append(j)      # it just finished: re-read the branch first (its push precedes completion)
                waits.append(0)
            else:
                ready.append(j)
        self.settled |= {wf for wf, st in state.items() if st is False and wf in self.seen_busy}
        for j in todo:
            if j.action == "skip" or (report_only and "GitHub" in j.reason):
                log.info("%-18s %-7s %s", j.name, j.action, j.reason)
        return ready, pending, (min(waits) if waits else 0.0)


# ====================================================================== dispatch first (a second trigger)
# GitHub's `schedule` event is best effort ("can be delayed during periods of high loads ... some queued jobs may be
# dropped", docs.github.com, events that trigger workflows). On 2026-11-02 every trading cron of this repo was missing
# and two others arrived 8-10 h late (research/topics/broker-alpaca-live.md → GitHub Actions scheduled runs), while
# workflow_dispatch runs started within a minute all weekend. So before the local deadline the fallback first ASKS
# GitHub to run the job (`dispatch`, launchd agent com.alphabot.fallback.dispatch): the Mac is awake for a few
# seconds and GitHub's runners do the work. The later `run` at the deadline then finds the dispatched run's record
# (present), or waits for it while it is in progress (_GithubGate), or, if it produced nothing, runs locally exactly
# as before. Trading no longer depends on only one of {GitHub cron, the Mac at the deadline}.
#
# Dispatch windows (ET) open DISPATCH_GRACE after the cron the job normally comes from (a working, slightly late cron
# is not doubled) and close a few minutes before the local deadline (a dispatched run has time to finish):
#   morning    12:50 UTC + 15 = 08:05 EST / 09:05 EDT  ..  open - 22 (09:08)                     local run 09:12
#   postopen   open + 12 (09:42, fixed ET in both DST regimes; no cron behind it)  ..  open + 26 (09:56)   local 10:00
#              (2026-11-08: was 15 min after the 13:50/14:45 UTC crons = 10:00-10:05 ET. The backtest fills at the
#              open, so every minute of delay is drift in the paper-vs-backtest shadow test; 09:42 lets the pass
#              start ~09:45, after the widest opening spreads. Runs created from open + 5 count as this phase's.)
#   afternoon  close - 30 (15:30; the 15:20 ET cron + 10)  ..  close - 24 (15:36)                local 15:40
#   close      close - 14 (15:46)  ..  close - 11 (15:49): BEFORE its 15:52 cron (a run needs ~3 min to start the
#              engine, which waits for 15:50 itself); the cron then finds the entries sent (gate skip)    local 15:53
#   evening    21:30 UTC + 15 = 16:45 EST / 17:45 EDT  ..  17:50                                local 18:00
# Inputs = the scheduled run's: execute=true, ref=last-green (the verified release a scheduled run resolves), the
# lab's phase (repair for the post-open run), monitor fallback=true (the real monitor, no practice guard). These
# dispatches are named like scheduled runs, so the budget scan classifies them essential: never budget-skipped.
# At most one successful dispatch per (session, phase, workflow) (ledger <home>/dispatches.json); a failed one
# (no token, network, 4xx/5xx) is retried by the next start in the window, and the local run covers it anyway.
# GitHub itself is the shared ledger too (github_runs_gate): a non-practice dispatch run of the workflow since the
# phase's cron (from the cloud routine, ops/cloud_dispatch.py, which has no disk) means "already asked": not again.
# The token (Jeff's gh login, _gh_token) is used only for this POST and the read-only runs API; it is never put in
# a child's environment (job_env builds that from scratch).
DISPATCH_GRACE = timedelta(minutes=15)
CLOSE_SINCE_SLACK = timedelta(minutes=1)   # afternoon/close: a dispatcher a minute early still counts
DISPATCH_BRANCH = "main"        # the YAML always comes from main; the code it runs is inputs.ref (last-green)
RELEASE_INPUT = "last-green"
DISPATCH_KINDS = ("paper", "paper_postopen", "daylab_am", "daylab_repair", "daylab_pm", "daylab_close", "monitor",
                  "monitor_lab", "combined")   # virtual rides along with a paper dispatch; it alone never triggers one
LEDGER_DAYS = 10


def _cron_et(day: date, hh: int, mm: int) -> datetime:
    """A UTC cron time on `day`, in ET."""
    return datetime.combine(day, time(hh, mm), UTC).astimezone(NY)


def dispatch_window(phase: str, s: Session) -> tuple[datetime, datetime]:
    """[from, until) in ET in which `dispatch` asks GitHub to run `phase`'s missing jobs (empty if from >= until)."""
    o, c, day = s.open.astimezone(NY), s.close.astimezone(NY), s.date
    if phase == "morning":
        return _cron_et(day, 12, 50) + DISPATCH_GRACE, o - timedelta(minutes=22)
    if phase == "postopen":
        return o + POSTOPEN_DISPATCH_FROM, o + POSTOPEN_DEADLINE - timedelta(minutes=4)
    if phase == "afternoon":
        return c - timedelta(minutes=30), c - timedelta(minutes=24)
    if phase == "close":
        return c - timedelta(minutes=14), c - timedelta(minutes=11)
    if phase == "evening":
        return _cron_et(day, 21, 30) + DISPATCH_GRACE, datetime.combine(day, time(17, 50), NY)
    raise ValueError(f"phase must be one of {PHASES}, got {phase!r}")


LIVE_WF = "live-trade.yml"
LIVE_PHASES = {"morning": "auto", "postopen": "postopen"}     # dispatcher phase -> live-trade.yml `phase` input
LIVE_CONFIG = Path(__file__).resolve().parents[3] / "config" / "live.json"


def live_armed(path: Path | None = None) -> bool:
    """A live account is configured (config/live.json in this checkout of main). Only decides whether the
    dispatchers ASK for a live-trade run; every lock is still checked by the workflow and the engine."""
    try:
        return (path or LIVE_CONFIG).is_file()
    except OSError:
        return False


def dispatch_requests(phase: str, jobs: list[Job], live: bool = False) -> list[tuple[str, dict[str, str]]]:
    """(workflow file, inputs) to dispatch for the jobs of `phase` that are missing (action "run" at the local
    deadline). Inputs mirror the scheduled run; strings, as the dispatch API takes them. `live` (config/live.json
    exists): the morning and post-open phases also ask for ``live-trade.yml`` (execute=true; no ``ref``: the live
    workflow always resolves the verified release itself). Its state is on live-reports, which this planner doesn't
    read, so it is requested every phase; the de-duplication is GitHub's runs (`github_runs_gate`) and the engine's
    own once-per-session idempotency (a second run is a no-op)."""
    missing = [j for j in jobs if j.action == "run"]
    trig = [j for j in missing if j.kind in DISPATCH_KINDS]
    out: list[tuple[str, dict[str, str]]] = []
    paper = sorted({j.slot for j in trig if j.kind in ("paper", "paper_postopen") and j.slot})
    if paper:
        virtual = phase == "morning" and any(j.kind == "virtual" for j in missing)
        out.append(("paper-trade.yml", {"execute": "true", "slot": paper[0] if len(paper) == 1 else "all",
                                        "virtual": "true" if virtual else "false", "ref": RELEASE_INPUT}))
    if any(j.kind in ("daylab_am", "daylab_repair", "daylab_pm", "daylab_close") for j in trig):
        out.append(("daylab.yml", {"execute": "true", "phase": "repair" if phase == "postopen" else "auto",
                                   "ref": RELEASE_INPUT}))
    if any(j.kind in ("monitor", "monitor_lab", "combined") for j in trig):
        out.append(("monitor.yml", {"fallback": "true", "ref": RELEASE_INPUT, "weekly": "auto", "selftest": "true"}))
    if live and phase in LIVE_PHASES:
        out.append((LIVE_WF, {"execute": "true", "phase": LIVE_PHASES[phase]}))
    return out


def _github_post(url: str, token: str, body: dict) -> int:
    import urllib.request

    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed https://api.github.com URL
        return int(r.status)


def github_dispatcher(slug: str | None, token_fn: Callable[[], str | None] | None = None,
                      post: Callable[[str, str, dict], int] | None = None
                      ) -> Callable[[str, dict[str, str]], tuple[bool, str]]:
    """(workflow file, inputs) → (dispatched?, detail). Never raises; the token is never logged or returned."""
    def send(workflow: str, inputs: dict[str, str]) -> tuple[bool, str]:
        if not slug:
            return False, "no GitHub repo (origin is not github.com)"
        token = (token_fn or _gh_token)()
        if not token:
            return False, "no gh token"
        try:
            st = (post or _github_post)(f"https://api.github.com/repos/{slug}/actions/workflows/{workflow}/dispatches",
                                        token, {"ref": DISPATCH_BRANCH, "inputs": inputs})
        except Exception as e:  # noqa: BLE001 - HTTPError (422 unknown input, 403, 5xx), network: not dispatched
            return False, f"{type(e).__name__} {getattr(e, 'code', '') or ''}".strip()[:120]
        return (200 <= st < 300), f"HTTP {st}"
    return send


def github_runs_gate(slug: str | None, token_fn: Callable[[], str | None] | None = None,
                     get: Callable[[str, str], dict] | None = None,
                     clock: Callable[[], datetime] = lambda: datetime.now(UTC)
                     ) -> Callable[[str, datetime, bool], tuple[bool | None, str]]:
    """Stateless "already dispatched?" ledger shared by every dispatcher (the Mac, the cloud routine, a late cron):
    (workflow file, since, completed_counts) → (True, why) when GitHub already has a run that covers this phase,
    (False, "") when it has none, (None, why) when it can't tell (no token, API error: callers without a ledger of
    their own must then NOT dispatch, so an API outage can't become a dispatch storm).

    Covers = created at or after ``since`` and either a non-practice ``workflow_dispatch`` run in any status (some
    dispatcher already asked for this phase; if that run failed, the local run is the remedy, not a second
    dispatch), or a ``schedule`` run that is queued (< QUEUED_STALE) / in progress, or any ``schedule`` run when
    ``completed_counts`` (release: a finished scheduled verification is today's). The token is never logged."""
    from alpha_bot.ops.budget import is_practice
    from alpha_bot.ops.gh_block import actions_blocked

    block: list[tuple[bool | None, str]] = []      # judged once per gate (3 API calls), not once per workflow

    def gate(workflow: str, since: datetime, completed_counts: bool = False) -> tuple[bool | None, str]:
        if not slug:
            return None, "no GitHub repo"
        token = (token_fn or _gh_token)()
        if not token:
            return None, "no token"
        if not block:
            block.append(actions_blocked(slug, token, get or _github_get, clock()))
        if block[0][0]:
            # 2026-12-16: a dispatch into a billing-blocked account only makes a dead run and a failure email;
            # the Mac's local run at the phase's deadline is the remedy (ops/gh_block.py)
            return True, block[0][1]
        try:
            data = (get or _github_get)(
                f"https://api.github.com/repos/{slug}/actions/workflows/{workflow}/runs?per_page=30", token)
        except Exception as e:  # noqa: BLE001 - unknown, never "no run"
            return None, f"GitHub API {type(e).__name__} {getattr(e, 'code', '') or ''}".strip()
        runs = data.get("workflow_runs") if isinstance(data, dict) else None
        if not isinstance(runs, list):
            return None, "GitHub API: unexpected runs response"
        now = clock()
        for r in runs:
            if not isinstance(r, dict) or r.get("event") not in ("workflow_dispatch", "schedule") or is_practice(r):
                continue
            try:
                created = datetime.fromisoformat(str(r.get("created_at")).replace("Z", "+00:00"))
            except ValueError:
                continue
            if not since <= created <= now + timedelta(minutes=1):     # (an --as-of dry run: not from its future)
                continue
            st = r.get("status")
            at = f"{created.astimezone(UTC):%H:%MZ}"
            if r.get("event") == "workflow_dispatch":
                return True, f"a {workflow} dispatch created {at} ({st}) already covers this phase"
            if st == "completed":
                if completed_counts:
                    return True, f"the scheduled {workflow} run created {at} already ran ({r.get('conclusion')})"
                continue
            if st in QUEUED_STATUSES and now - created >= QUEUED_STALE:
                continue
            return True, f"the scheduled {workflow} run created {at} is {st}"
        return False, ""
    return gate


def github_env(env: dict[str, str], cfg) -> dict[str, str]:
    """GitHub holds every slot's keys as secrets, whatever the local env has: judge "missing" as if each key were set
    (placeholders, only for planning; dispatch never starts an engine and never passes env anywhere)."""
    return {**env, **{k: env.get(k) or "(github secret)" for s in cfg.slots.values()
                      for k in (s.key_env, s.secret_env)}}


def dispatch_since(phase: str, s: Session) -> datetime:
    """A run created from here on is this phase's: the dispatch window's start minus DISPATCH_GRACE (= the cron);
    post-open (a fixed ET window, no cron): from open + 5, the earliest a post-open pass can act."""
    if phase == "postopen":
        return s.open.astimezone(NY) + POSTOPEN_SINCE
    if phase in ("afternoon", "close"):
        # No cron behind these since 2026-11-08 (daylab.yml has no schedule). The full grace would reach back to
        # 15:31, so the afternoon dispatch (15:31) "covered" close and GitHub never got the close entry (the Mac's
        # 15:53 run did it every day 11-09..11-12). From the window's start only: the afternoon run never enters.
        return dispatch_window(phase, s)[0] - CLOSE_SINCE_SLACK
    return dispatch_window(phase, s)[0] - DISPATCH_GRACE


def dispatch_phase(ph: str, now: datetime, session: Session, prev: date | None, cfg, root: Path, env: dict[str, str],
                   *, send: Callable[[str, dict[str, str]], tuple[bool, str]], dry_run: bool,
                   check: Callable[[str], bool | None] | None = None,
                   runs_gate: Callable[[str, datetime, bool], tuple[bool | None, str]] | None = None,
                   strict: bool = False, ledger: dict | None = None,
                   on_sent: Callable[[], None] | None = None, tag: str = "dispatch",
                   live: bool | None = None) -> tuple[list[Job], list[dict]]:
    """Plan phase `ph` on the paper-reports checkout `root` and dispatch (workflow_dispatch) each missing workflow
    once. Shared by the Mac's ``dispatch`` and ``ops/cloud_dispatch.py``. A request is skipped when ``ledger`` (the
    Mac's dispatches.json day) has it, when ``runs_gate`` sees a covering run on GitHub, or when ``check`` sees one
    in progress. ``strict`` (no local ledger: the cloud): a runs_gate that can't tell means do NOT dispatch."""
    # judged as the local run will judge it at its deadline: "run" there = missing = worth dispatching
    deadline = min(w[0] for w in windows(ph, session).values())
    jobs = plan(ph, max(now, deadline), session, prev, cfg, root, github_env(env, cfg))
    for j in jobs:
        log.info("%s: %-9s %-18s %-7s %s", tag, ph, j.name, j.action, j.reason)
    out: list[dict] = []
    since = dispatch_since(ph, session)
    for wf, inputs in dispatch_requests(ph, jobs, live=live_armed() if live is None else live):
        rec = {"phase": ph, "workflow": wf, "inputs": inputs, "at": now.isoformat(timespec="seconds")}
        key = f"{ph}/{wf}"
        busy: bool | None = None
        covered, why = None, "not checked"
        if ledger is not None and key in ledger:
            rec["result"] = f"already dispatched at {ledger[key].get('at', '?')}: not again"
        elif runs_gate is not None and (cw := _safe_gate(runs_gate, wf, since))[0]:
            rec["result"] = f"{cw[1]}: not dispatching"
        elif strict and (runs_gate is None or cw[0] is None):
            rec["result"] = f"GitHub runs unknown ({cw[1] if runs_gate else why}): not dispatching (fail safe)"
        elif check is not None and (busy := _safe(check, wf)) is True:
            rec["result"] = f"a GitHub {wf} run is queued/in progress: not dispatching"
        elif dry_run:
            covered = cw[0] if runs_gate is not None else None
            known = covered is False or busy is False
            rec["result"] = "dry-run: would dispatch" + ("" if known else " (GitHub status unknown)")
        else:
            ok, detail = send(wf, inputs)
            rec["result"] = ("dispatched" if ok else "dispatch failed") + f" ({detail})"
            if ok and ledger is not None:
                ledger[key] = {"at": rec["at"], "inputs": inputs}
                if on_sent:
                    on_sent()
        log.info("%s: %s %s %s: %s", tag, ph, wf, json.dumps(inputs, sort_keys=True), rec["result"])
        out.append(rec)
    return jobs, out


def _safe_gate(gate: Callable[[str, datetime, bool], tuple[bool | None, str]], workflow: str, since: datetime,
               completed_counts: bool = False) -> tuple[bool | None, str]:
    try:
        return gate(workflow, since, completed_counts)
    except Exception as e:  # noqa: BLE001 - unknown
        return None, f"{type(e).__name__}"


def _safe(check: Callable[[str], bool | None], workflow: str) -> bool | None:
    try:
        return check(workflow)
    except Exception:  # noqa: BLE001 - unknown
        return None


def load_ledger(path: Path) -> dict:
    return _json(path) or {}


def save_ledger(path: Path, ledger: dict, today: date) -> None:
    keep = {d: v for d, v in ledger.items() if d >= str(today - timedelta(days=LEDGER_DAYS))}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(keep, indent=1, sort_keys=True))
    tmp.replace(path)


# ====================================================================== commands (mirror the workflows)
# monitor.yml sets these on a job's step; a child here inherits nothing, so they are named per job kind. Without
# ALPHA_BOT_PAPER_ADJUST the paper-adjustment ledgers (reports/paper_adjust) stopped on the last GitHub-run day
# (2026-12-15) while the Mac carried the monitor.
STEP_ENV: dict[str, dict[str, str]] = {"combined": {"ALPHA_BOT_PAPER_ADJUST": "1"}}


def job_env(paths: Paths, env: dict[str, str], keys: tuple[str, str] | None, *, kill_switch: bool,
            kind: str | None = None, key_as: tuple[str, str] | None = None) -> dict[str, str]:
    """The child's whole environment: no inherited secrets, this job's two key variables only (plus the fixed,
    non-secret switches monitor.yml sets for that kind of job: `STEP_ENV`). ``key_as``: the names the child gets
    them under (monitor.yml's archive steps: slot4's pair as ALPACA_DATA_*), instead of their own."""
    out = {"PATH": os.environ.get("PATH") or "/usr/bin:/bin:/usr/sbin:/sbin",
           "HOME": str(paths.envhome), "LANG": "en_US.UTF-8", "PYTHONUNBUFFERED": "1",
           "PYTHONPATH": str(paths.code / "src"), "TRADING_MODE": "paper",
           "TMPDIR": os.environ.get("TMPDIR") or tempfile.gettempdir()}
    if kill_switch:
        out["ALPHA_BOT_KILL_SWITCH"] = (env.get("ALPHA_BOT_KILL_SWITCH") or "").strip()
    for k in ("PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS"):   # slot1-only overrides (repo vars in CI)
        if env.get(k):
            out[k] = env[k]
    if keys:
        for k, name in zip(keys, key_as or keys, strict=True):
            out[name] = env.get(k, "")
    out.update(STEP_ENV.get(kind or "", {}))
    return out


def commands(job: Job, paths: Paths, out: Path, *, dry_run: bool, now_arg: str | None) -> list[list[str]]:
    """The argv of each step: exactly the workflow's, with ``--dry-run`` (+ ``--now``) in a dry run."""
    py = str(paths.python)
    mode = "--dry-run" if dry_run else "--execute"
    now = ["--now", now_arg] if (dry_run and now_arg) else []
    if job.kind == "paper":
        return [[py, "-m", "alpha_bot.execution.live", "--slot", job.slot, "--root", str(out), mode,
                 "--cache-dir", "data/cache/live", *now]]
    if job.kind == "paper_postopen":
        return [[py, "-m", "alpha_bot.execution.live", "--slot", job.slot, "--root", str(out), mode,
                 "--cache-dir", "data/cache/live", "--phase", "postopen", *now]]
    if job.kind in ("daylab_am", "daylab_pm", "daylab_repair", "daylab_close"):
        phase = "repair" if job.kind == "daylab_repair" else "auto"
        return [[py, "-m", "alpha_bot.execution.daylab", "run", "--slot", job.slot, "--root", str(out), mode,
                 "--phase", phase, "--cache-dir", "data/cache/daylab", *now]]
    if job.kind == "virtual":
        return [[py, "-m", "alpha_bot.execution.virtual", "--all", "--root", str(out), "--cache-dir", "data/cache/live",
                 *(["--dry-run"] if dry_run else [])]]
    if job.kind == "monitor_lab":
        return [[py, "-m", "alpha_bot.execution.daylab", "monitor", "--slot", job.slot, "--root", str(out),
                 "--weekly", "auto"]]
    if job.kind == "combined":
        return [[py, "-m", "alpha_bot.monitor.combined", "--root", str(out), "--weekly", "auto",
                 *(["--dry-run"] if dry_run else [])]]
    raise ValueError(f"no single command for {job.kind}")   # monitor: see Fallback._monitor


# ====================================================================== git
NET_GIT_COMMANDS = frozenset({"fetch", "push", "ls-remote", "pull"})
NET_TRIES = 3
NET_BACKOFF_S = (5.0, 15.0)
_TRANSIENT = ("connection reset", "early eof", "timed out", "could not resolve host", "broken pipe",
              "unexpected disconnect", "operation timed out", "connection refused", "network is unreachable",
              "ssh: connect to host", "remote end hung up", "the requested url returned error: 5", "tls")


def _transient(text: str) -> bool:
    t = text.lower()
    return any(m in t for m in _TRANSIENT)


class GitError(RuntimeError):
    pass


IDENT = ("-c", "user.name=alpha-bot", "-c", "user.email=alpha-bot-fallback@users.noreply.github.com")


class Repo:
    """The local paper-reports clone. Plain pushes only; never --force."""

    TRACKED = ("state", "reports", "alerts", "health", "health.json", leases.LEASE_DIR, "data/forward")

    def __init__(self, path: Path, git: str | None = None, sleep: Callable[[float], None] = _time.sleep,
                 rejected_dir: Path | None = None, branch: str = "paper-reports") -> None:
        self.path = Path(path)
        self.git_bin = git or shutil.which("git") or "/usr/bin/git"
        self.sleep = sleep
        self.rejected_dir = rejected_dir
        self.branch = branch
        self.dropped: list[str] = []          # subjects of local commits dropped after a conflict

    def git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        # Network commands get 3 tries with a short backoff: the Mac's link to GitHub drops now and then
        # ("Connection reset by peer", "early EOF", timeouts; 2026-12-04/05). Local commands run once.
        tries = NET_TRIES if args and args[0] in NET_GIT_COMMANDS else 1
        for attempt in range(tries):
            try:
                p = subprocess.run([self.git_bin, "-C", str(self.path), *args], capture_output=True, text=True,
                                   timeout=300)
            except subprocess.TimeoutExpired as e:
                p = subprocess.CompletedProcess(e.cmd, 124, "", f"timed out after {e.timeout}s")
            if p.returncode == 0 or attempt == tries - 1 or not _transient(p.stderr + p.stdout):
                break
            self.sleep(NET_BACKOFF_S[min(attempt, len(NET_BACKOFF_S) - 1)])
        if check and p.returncode != 0:
            raise GitError(f"git {' '.join(args)}: {p.stderr.strip() or p.stdout.strip()}")
        return p

    def fetch(self) -> None:
        self.git("fetch", "-q", "origin", f"+refs/heads/{self.branch}:refs/remotes/origin/{self.branch}")

    def local_commits(self) -> list[str]:
        return [c for c in self.git("rev-list", "--reverse", f"origin/{self.branch}..HEAD").stdout.split() if c]

    def replay(self) -> list[str]:
        """Put the local commits back on top of origin one by one. A commit that conflicts (another run,
        normally GitHub's own late run, touched the same files) is saved as a patch and dropped: the
        remote record wins. Returns the dropped commits' subjects."""
        commits = self.local_commits()
        self.git("reset", "-q", "--hard", f"origin/{self.branch}")
        dropped = []
        for c in commits:
            # the committer identity the commits were made with: a clone without a global git identity (a
            # fresh account, a Linux box: no auto-detected email) must not turn every replay into a "conflict"
            if self.git(*IDENT, "cherry-pick", "--allow-empty", c, check=False).returncode == 0:
                continue
            self.git("cherry-pick", "--abort", check=False)
            subj = self.git("log", "-1", "--format=%s", c).stdout.strip()
            if self.rejected_dir is not None:
                d = self.rejected_dir / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
                d.mkdir(parents=True, exist_ok=True)
                self.git("format-patch", "-q", "-1", "-o", str(d), c)
                log.warning("conflict: dropped local commit %r (patch saved in %s)", subj, d)
            dropped.append(subj)
        self.dropped += dropped
        return dropped

    def has_origin_ref(self) -> bool:
        ref = f"refs/remotes/origin/{self.branch}"
        return self.git("rev-parse", "--verify", "-q", ref, check=False).returncode == 0

    def _fetched_age(self) -> str:
        p = self.path / ".git" / "FETCH_HEAD"
        if not p.exists():
            return "never fetched"
        return f"last fetched {(_time.time() - p.stat().st_mtime) / 3600:.1f} h ago"

    def sync(self) -> str:
        """Fetch and bring the clone up to date. Results an interrupted run left uncommitted are committed
        first (never thrown away); local unpushed commits are replayed on top of origin and pushed.

        GitHub unreachable (git down too, the whole-day outage): work from the local copy, which is safe
        because the engines reconcile against the broker (stale state + orders it doesn't know → halt;
        known ids → skipped); the commits stay local and the next run that reaches GitHub replays them.
        A clone that never saw the branch (fresh repo) raises: no engine may run without its state."""
        try:
            self.fetch()
        except GitError as e:
            if not self.has_origin_ref():
                raise
            if self.git("status", "--porcelain", "--", *self.TRACKED).stdout.strip():
                self.commit(self.TRACKED,
                            f"fallback: recovered uncommitted results {datetime.now(UTC):%Y-%m-%dT%H:%MZ}")
            log.warning("fetch failed (%s); using the local copy (%s)", e, self._fetched_age())
            return f"fetch failed; using the local copy ({self._fetched_age()})"
        if self.git("status", "--porcelain", "--", *self.TRACKED).stdout.strip():
            self.commit(self.TRACKED, f"fallback: recovered uncommitted results {datetime.now(UTC):%Y-%m-%dT%H:%MZ}")
        if not self.local_commits():
            self.git("reset", "-q", "--hard", f"origin/{self.branch}")
            return "up to date"
        dropped = self.replay()
        res = self.push() if self.local_commits() else "nothing left to push"
        return f"unpushed local commits: {res}" + (f"; dropped {dropped}" if dropped else "")

    def commit(self, paths: tuple[str, ...], message: str) -> bool:
        keep = [p for p in paths if (self.path / p).exists() or self.git("ls-files", "--", p).stdout.strip()]
        if not keep:
            return False
        self.git("add", "-A", "--", *keep)
        if self.git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return False
        self.git(*IDENT, "commit", "-qm", message)
        return True

    def push(self) -> str:
        """Push HEAD (plain push). Rejected → fetch, replay the local commits on origin, retry (×5)."""
        for attempt in range(1, PUSH_ATTEMPTS + 1):
            if not self.local_commits():
                return "nothing to push"
            if self.git("push", "-q", "origin", f"HEAD:{self.branch}", check=False).returncode == 0:
                return "pushed" if attempt == 1 else f"pushed (attempt {attempt})"
            log.info("push rejected; replaying on the latest %s (attempt %d)", self.branch, attempt)
            self.sleep(attempt * 5)
            try:
                self.fetch()
            except GitError as e:
                log.warning("fetch failed: %s", e)
                continue
            self.replay()
        return "not pushed (retries exhausted; the next run pushes it)"


# ====================================================================== the runner
Runner = Callable[[list[str], dict[str, str], Path, float, Path | None], int]


def subprocess_runner(argv: list[str], env: dict[str, str], cwd: Path, timeout: float, out: Path | None) -> int:
    cwd.mkdir(parents=True, exist_ok=True)
    fh = open(out, "w") if out else subprocess.DEVNULL  # noqa: SIM115
    try:
        return subprocess.run(argv, env=env, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT,
                              timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        return 124
    finally:
        if out:
            fh.close()


# ONE bound for a stock slot's engine run (live-input build + plan), wherever it runs: paper-trade.yml's engine and
# prewarm steps, release.yml's per-slot dry-run steps (timeout-minutes) and the fallback's paper / prewarm jobs
# (tests/test_month_start.py holds them equal). 2026-12-01: a cold SM-1 month-start build outran 18-24 min on every
# runner. Inside the OPG window (a 08:05 ET start leaves 80 min) and still a bound on a hang.
STOCK_ENGINE_TIMEOUT_MIN = 45
TIMEOUTS = {"paper": STOCK_ENGINE_TIMEOUT_MIN * 60, "prewarm": STOCK_ENGINE_TIMEOUT_MIN * 60,
            "daylab_am": 25 * 60, "daylab_pm": 25 * 60, "virtual": 15 * 60,
            "monitor": 30 * 60, "monitor_lab": 10 * 60, "combined": 10 * 60, "paper_postopen": 15 * 60,
            "daylab_repair": 25 * 60, "daylab_close": 12 * 60}


def load_env(paths: Paths) -> dict[str, str]:
    """``~/alpha-bot/.env`` values under the process environment (process wins, as python-dotenv does).
    Read into a dict only: nothing is exported to this process's own environment."""
    from dotenv import dotenv_values

    vals = {k: v for k, v in dotenv_values(paths.env_file).items() if v is not None} \
        if paths.env_file.exists() else {}
    return {**vals, **os.environ}


def alpaca_sessions(cfg, env: dict[str, str]) -> Callable[[date, date], list[Session]]:
    """Calendar from Alpaca with the virtual runner's read-only data keys (slot1's)."""
    from alpha_bot.config import load_settings
    from alpha_bot.execution.alpaca_broker import AlpacaBroker

    v = cfg.virtual
    kenv, senv = (v.data_key_env, v.data_secret_env) if v else ("ALPACA_API_KEY", "ALPACA_SECRET_KEY")
    sub = {"TRADING_MODE": "paper", kenv: env.get(kenv, ""), senv: env.get(senv, "")}

    def get(start: date, end: date) -> list[Session]:
        b = AlpacaBroker(load_settings(sub, key_env=kenv, secret_env=senv))
        return [Session(s.date, s.open, s.close) for s in b.get_calendar(start, end)]
    return get


CAL_TRIES = 3
CAL_BACKOFF_S = (3.0, 8.0)
CAL_AHEAD_DAYS = 14          # fetched (and cached) beyond the requested end, so tomorrow's first run is covered
CAL_CACHE_MAX_AGE_DAYS = 7   # an older cache is not trusted (an unscheduled closure would be missing from it)


def _calendar_to_json(start: date, end: date, rows: list[Session], fetched: datetime) -> dict:
    return {"fetched_at": fetched.isoformat(timespec="seconds"), "start": str(start), "end": str(end),
            "sessions": [{"date": str(s.date), "open": s.open.isoformat(), "close": s.close.isoformat()}
                         for s in rows]}


def cached_calendar(path: Path, start: date, end: date, now: datetime) -> list[Session] | None:
    """The cached sessions in [start, end], or None unless the cache covers that whole range and is fresh."""
    try:
        c = json.loads(path.read_text())
        lo, hi = date.fromisoformat(c["start"]), date.fromisoformat(c["end"])
        age = now - datetime.fromisoformat(c["fetched_at"])
        rows = [Session(date.fromisoformat(s["date"]), datetime.fromisoformat(s["open"]),
                        datetime.fromisoformat(s["close"])) for s in c["sessions"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not (lo <= start and end <= hi) or not timedelta(0) <= age <= timedelta(days=CAL_CACHE_MAX_AGE_DAYS):
        return None
    return [s for s in rows if start <= s.date <= end]


def resilient_calendar(fetch: Callable[[date, date], list[Session]], cache: Path, *,
                       sleep: Callable[[float], None] = _time.sleep,
                       clock: Callable[[], datetime] = lambda: datetime.now(NY)
                       ) -> Callable[[date, date], list[Session]]:
    """`fetch` with a short retry and an on-disk cache of the last successful answer. Each call asks for
    `CAL_AHEAD_DAYS` more than requested and caches the lot; when every try fails, the cache answers if (and only
    if) it covers the requested range and is at most `CAL_CACHE_MAX_AGE_DAYS` old. Otherwise the error is raised
    and the caller fails closed, exactly as before. The engines still ask the broker themselves before any order,
    so a session the cache gets wrong costs a no-op run, never an order."""
    def get(start: date, end: date) -> list[Session]:
        err: Exception | None = None
        for i in range(CAL_TRIES):
            try:
                rows = fetch(start, end + timedelta(days=CAL_AHEAD_DAYS))
            except Exception as e:  # noqa: BLE001 - network / DNS / broker: retried, then the cache, then raised
                err = e
                if i < CAL_TRIES - 1:
                    wait = CAL_BACKOFF_S[min(i, len(CAL_BACKOFF_S) - 1)]
                    log.warning("calendar: try %d of %d failed (%s: %s); again in %.0fs", i + 1, CAL_TRIES,
                                type(e).__name__, e, wait)
                    sleep(wait)
                continue
            try:
                cache.parent.mkdir(parents=True, exist_ok=True)
                tmp = cache.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(_calendar_to_json(start, end + timedelta(days=CAL_AHEAD_DAYS), rows,
                                                            clock()), indent=1))
                tmp.replace(cache)
            except OSError as e:
                log.warning("calendar: cache not written (%s)", e)
            return [s for s in rows if start <= s.date <= end]
        rows = cached_calendar(cache, start, end, clock())
        if rows is None:
            assert err is not None
            raise err
        log.warning("calendar: Alpaca unavailable after %d tries (%s: %s); using the cached calendar (%s)",
                    CAL_TRIES, type(err).__name__, err, cache.name)
        return rows
    return get


@dataclass
class Fallback:
    paths: Paths
    phase: str
    dry_run: bool = False
    now: datetime | None = None                 # as-of (dry-run) or test clock
    env: dict[str, str] | None = None
    cfg: object = None
    calendar: Callable[[date, date], list[Session]] | None = None
    runner: Runner = subprocess_runner
    repo: Repo | None = None
    sleep: Callable[[float], None] = _time.sleep
    update_code: bool = True
    parallel: int = 4
    plan_only: bool = False                     # `status`: detection only, nothing runs (implies dry_run)
    early: bool = False                         # morning: GitHub is blocked, act from open − EARLY_MORNING
    reexec: Callable[[], None] | None = None    # restart on new code (default: os.execve of this command)
    github_active: Callable[[str], bool | None] | None = None   # workflow file → run in progress? (None: unknown)
    github_dispatch: Callable[[str, dict[str, str]], tuple[bool, str]] | None = None   # default: github_dispatcher
    github_runs: Callable[[str, datetime, bool], tuple[bool | None, str]] | None = None   # default: github_runs_gate
    jobs: list[Job] = field(default_factory=list)
    archive_sessions: list[date] | None = None              # evening: the catch-up's sessions (None: no catch-up)
    session_day: date | None = None                         # the session this run acts for (archive --day)
    dispatches: list[dict] = field(default_factory=list)    # `dispatch`: what was (or would be) dispatched, and why
    _slept: float = field(default=0.0, repr=False)

    def __post_init__(self) -> None:
        if self.plan_only:
            self.dry_run = True

    def clock(self) -> datetime:
        if self.now is not None:      # as-of / test clock: advanced by every sleep of this run
            return (self.now + timedelta(seconds=self._slept)).astimezone(NY)
        return datetime.now(NY)

    def _sleep(self, seconds: float) -> None:
        self.sleep(seconds)
        self._slept += seconds

    def _calendar(self, env: dict[str, str]) -> Callable[[date, date], list[Session]]:
        """The injected calendar (tests), else Alpaca's with a retry and the on-disk cache."""
        return self.calendar or resilient_calendar(alpaca_sessions(self.cfg, env), self.paths.calendar_cache,
                                                   sleep=self._sleep, clock=self.clock)

    # -------------------------------------------------------------- top level
    def run(self) -> dict:
        p = self.paths
        if (p.home / "DISABLE").exists():
            log.info("%s: %s exists; fallback disabled", self.phase, p.home / "DISABLE")
            return {"status": "disabled"}
        try:
            with instance_lock(p.lock, wait_s=0.0 if self.dry_run or self.plan_only else LOCK_WAIT_S,
                               sleep=self._sleep):
                res = self._run()
        except LockBusy as e:
            log.error("%s: %s; exiting WITHOUT running this phase", self.phase, e)
            return {"status": "busy"}
        if res.get("status") == "reexec":      # lock released first: the new process takes it again
            (self.reexec or _reexec_self)()
        return res

    # -------------------------------------------------------------- release a self-test hold (2026-12-20)
    def recheck(self) -> dict:
        """Re-run the self-test and the monitor of every slot that is on a hold opened ONLY by self-test alerts, now,
        whatever the day or hour. 2026-12-16..18: a self-test hold could only clear at the next evening's monitor, so
        every morning in between ran held. The monitor decides as always: the hold goes only if the tests pass."""
        p = self.paths
        if (p.home / "DISABLE").exists():
            return {"status": "disabled"}
        try:
            with instance_lock(p.lock):
                return self._recheck()
        except LockBusy as e:
            log.info("recheck: %s; exiting", e)
            return {"status": "busy"}

    def _recheck(self) -> dict:
        from alpha_bot.monitor.flags import read_hold

        p = self.paths
        env = self.env if self.env is not None else load_env(p)
        if self.update_code and p.code_dir is None:
            self._update_code()
        if self.cfg is None:
            from alpha_bot.execution.slots import load_slots
            self.cfg = load_slots(p.code / "config" / "paper_slots.yml")
        repo = self.repo or Repo(p.reports, rejected_dir=p.rejected)
        try:
            log.info("recheck: paper-reports %s", repo.sync())
        except GitError as e:
            log.error("recheck: paper-reports unavailable (%s): doing nothing", e)
            return {"status": "git_unavailable", "error": str(e)}
        held = {}
        for name in self.cfg.slots:
            h = read_hold(repo.path / "state" / name)
            if h and h.get("alerts") and set(h["alerts"]) <= SELFTEST_HOLD_ALERTS:
                held[name] = h
        if not held:
            log.info("recheck: no slot is on a self-test hold: nothing to do")
            return {"status": "no_selftest_hold"}
        now = self.clock()
        try:
            rows = self._calendar(env)(now.date() - timedelta(days=10), now.date())
        except Exception as e:  # noqa: BLE001 - unknown calendar: never act
            log.error("recheck: calendar unavailable (%s): doing nothing", e)
            return {"status": "no_calendar", "error": str(e)}
        past = [s for s in rows if s.open.astimezone(NY) <= now]
        if not past:
            return {"status": "no_session"}
        session = past[-1]
        prev = max((s.date for s in rows if s.date < session.date), default=None)
        at = windows("evening", session)["monitor"][0] + timedelta(minutes=1)
        todo = [j for j in plan("evening", at, session, prev, self.cfg, repo.path, env)
                if j.kind == "monitor" and j.slot in held and j.action != "skip"]
        for j in todo:
            j.action = "run"
            h = held[j.slot]
            j.reason = f"recheck: {h['tier']} hold since {h.get('since')} ({h['alerts']})"
            log.info("recheck: %-18s %s", j.name, j.reason)
        if not todo:
            return {"status": "no_selftest_hold"}
        self._act(todo, repo, env, session, "recheck")
        left = [n for n in held if read_hold(repo.path / "state" / n)]
        log.info("recheck: %d hold(s) released, %d left%s", len(held) - len(left), len(left),
                 f" ({', '.join(left)})" if left else "")
        return {"status": "ok", "released": sorted(set(held) - set(left)), "left": left}

    # -------------------------------------------------------------- dispatch first (see dispatch_window)
    def dispatch(self) -> dict:
        """Ask GitHub to run every missing job of the phases whose dispatch window is open now (``phase`` None =
        any phase). Short: no engine runs here, nothing is committed; the later ``run`` decides as before."""
        p = self.paths
        if (p.home / "DISABLE").exists():
            log.info("dispatch: %s exists; fallback disabled", p.home / "DISABLE")
            return {"status": "disabled"}
        try:
            with instance_lock(p.lock):
                return self._dispatch()
        except LockBusy as e:
            log.info("dispatch: %s; exiting", e)
            return {"status": "busy"}

    def _dispatch(self) -> dict:
        p = self.paths
        tag = f"dispatch{' [dry-run]' if self.dry_run else ''}"
        env = self.env if self.env is not None else load_env(p)
        now = self.clock()
        if self.cfg is None:
            from alpha_bot.execution.slots import load_slots
            self.cfg = load_slots(p.code / "config" / "paper_slots.yml")
        cal = self._calendar(env)
        try:
            rows = cal(now.date() - timedelta(days=10), now.date())
        except Exception as e:  # noqa: BLE001 - unknown calendar: dispatch nothing (the run fails closed too)
            log.error("%s: calendar unavailable (%s): doing nothing", tag, e)
            return {"status": "no_calendar", "error": str(e)}
        session = next((s for s in rows if s.date == now.date()), None)
        prev = max((s.date for s in rows if s.date < now.date()), default=None)
        if session is None:
            log.info("%s: %s is not a trading session: nothing to do", tag, now.date())
            return {"status": "not_session", "day": str(now.date())}
        phases = [self.phase] if self.phase in PHASES else list(PHASES)
        active = [ph for ph in phases if dispatch_window(ph, session)[0] <= now < dispatch_window(ph, session)[1]]
        if not active:
            log.info("%s: %s ET is outside every dispatch window (%s)", tag, f"{now:%H:%M}", ", ".join(
                f"{ph} {dispatch_window(ph, session)[0]:%H:%M}-{dispatch_window(ph, session)[1]:%H:%M}"
                for ph in phases))
            return {"status": "outside_window"}
        repo = self.repo or Repo(p.reports, rejected_dir=p.rejected)
        try:
            log.info("%s: paper-reports %s", tag, repo.sync() if not self.dry_run else self._sync_readonly(repo))
        except GitError as e:     # no state to judge from: don't dispatch blind (the run fails closed the same way)
            log.error("%s: paper-reports unavailable (%s): doing nothing", tag, e)
            return {"status": "git_unavailable", "error": str(e)}
        slug = repo_slug(repo.git("remote", "get-url", "origin", check=False).stdout.strip())
        check = self.github_active or github_checker(slug)
        send = self.github_dispatch or github_dispatcher(slug)
        # the cloud routine's (and a late cron's) runs are seen here too: the Mac never doubles a cloud dispatch
        gate = self.github_runs or (github_runs_gate(slug) if self.github_active is None else None)
        ledger = load_ledger(p.ledger)
        today = ledger.setdefault(str(session.date), {})
        self.dispatches = []
        for ph in active:
            self.jobs, recs = dispatch_phase(
                ph, now, session, prev, self.cfg, repo.path, env, send=send, dry_run=self.dry_run, check=check,
                runs_gate=gate, ledger=today, on_sent=lambda: save_ledger(p.ledger, ledger, session.date), tag=tag)
            self.dispatches += recs
        if not self.dispatches:
            log.info("%s: nothing missing in %s: nothing to dispatch", tag, ", ".join(active))
        return {"status": "ok", "dispatches": self.dispatches}

    def _run(self) -> dict:
        p = self.paths
        tag = f"{self.phase}{' [dry-run]' if self.dry_run else ''}"
        env = self.env if self.env is not None else load_env(p)
        now = self.clock()
        if self.cfg is None:
            from alpha_bot.execution.slots import load_slots
            self.cfg = load_slots(p.code / "config" / "paper_slots.yml")
        cal = self._calendar(env)
        try:
            rows = cal(now.date() - timedelta(days=10), now.date())
        except Exception as e:  # noqa: BLE001 - unknown calendar: never act
            log.error("%s: calendar unavailable (%s): doing nothing", tag, e)
            return {"status": "no_calendar", "error": str(e)}
        session = next((s for s in rows if s.date == now.date()), None)
        prev = max((s.date for s in rows if s.date < now.date()), default=None)
        if session is None:
            log.info("%s: %s is not a trading session: nothing to do", tag, now.date())
            return {"status": "not_session", "day": str(now.date())}
        lo = min(w[0] for w in windows(self.phase, session, self.early).values())
        if now < lo and not self.dry_run:
            wait = (lo - now).total_seconds()
            if wait > MAX_WAIT_S:
                log.info("%s: %s ET is before the deadline %s ET: nothing to do", tag, f"{now:%H:%M}", f"{lo:%H:%M}")
                return {"status": "too_early"}
            log.info("%s: waiting %.0fs for the deadline %s ET", tag, wait, f"{lo:%H:%M}")
            self._sleep(wait + 1)
            now = self.clock()

        repo = self.repo or Repo(p.reports, rejected_dir=p.rejected)
        if not self.dry_run and self.update_code and p.code_dir is None and self._update_code() \
                and not os.environ.get(REEXEC_ENV):
            # This process (fallback.py and the slot config) was loaded from the clone BEFORE the update: a clone
            # last updated before slots 7-9 existed would plan without them. Restart on the new code.
            log.info("%s: code updated; restarting on the new code", tag)
            return {"status": "reexec"}
        try:
            log.info("%s: paper-reports %s", tag, repo.sync() if not self.dry_run else self._sync_readonly(repo))
        except GitError as e:     # e.g. the branch doesn't exist (fresh repo): never run without the state
            log.error("%s: paper-reports unavailable (%s): doing nothing", tag, e)
            return {"status": "git_unavailable", "error": str(e)}
        check = self.github_active or github_checker(repo_slug(
            repo.git("remote", "get-url", "origin", check=False).stdout.strip()))
        disp = {k: v for k, v in load_ledger(p.ledger).get(str(session.date), {}).items()
                if k.startswith(f"{self.phase}/")}
        if disp:       # a dispatched GitHub run that left no record by now is covered below exactly like a missing cron
            log.info("%s: dispatched to GitHub earlier: %s", tag,
                     ", ".join(f"{k} at {v.get('at')}" for k, v in disp.items()))
        done: dict[str, Job] = {}          # run, or given up on (GitHub still running): final for this process
        ran: set[str] = set()
        gate = _GithubGate(check)
        self.session_day = session.date
        if self.phase == "evening" and self.archive_sessions is None:
            self.archive_sessions = self._recent_sessions(cal, session.date, tag)
        while True:
            now = self.clock()
            self.jobs = [done.get(j.name, j) for j in plan(self.phase, now, session, prev, self.cfg, repo.path, env,
                                                         early=self.early, archive_sessions=self.archive_sessions)]
            for j in self.jobs:
                if j.name not in done:
                    log.info("%s: %-18s %-7s %s", tag, j.name, j.action, j.reason)
            todo = [j for j in self.jobs if j.action == "run" and j.name not in done]
            if not todo:
                break
            ready, pending, wait = gate.split(todo, session, now, report_only=self.dry_run)
            done.update((j.name, j) for j in todo if j.action == "skip")
            if self.plan_only:
                break
            if ready and not self.dry_run:
                ready, held = self._claim(ready, repo, check, now)
                if held:
                    wait = min(wait, POLL_S) if pending else POLL_S
                for j in held:    # another runner (GitHub) is trading the slot now: wait, re-plan, find its results
                    if now >= j.window[1] - timedelta(seconds=POLL_S + 60):
                        j.action = "skip"
                        j.reason += f"; slot lease still held at {now:%H:%M} ET: not doubling"
                        done[j.name] = j
                    else:
                        pending.append(j)
            arch = [j for j in ready if j.kind == "archive"]
            ready = [j for j in ready if j.kind != "archive"]
            if arch and any(j.kind != "archive" for j in pending):
                pending += arch            # never before a monitor still waiting for GitHub
                wait = min(wait, POLL_S)
                arch = []
            if ready:
                self._act(ready, repo, env, session, tag)
                done.update((j.name, j) for j in ready)
                ran |= {j.name for j in ready}
            if arch:     # the monitors are committed and pushed already: an archive can't fail or delay them
                try:
                    self._act(arch, repo, env, session, tag)
                except Exception as e:  # noqa: BLE001 - fail-soft, as monitor.yml's continue-on-error steps
                    log.error("%s: archives failed (%s: %s); the monitors are unaffected", tag, type(e).__name__, e)
                done.update((j.name, j) for j in arch)
                ran |= {j.name for j in arch}
            if not pending:
                break
            log.info("%s: waiting %.0fs for GitHub (%s)", tag, wait, ", ".join(sorted({j.name for j in pending})))
            self._sleep(wait)
            try:
                log.info("%s: paper-reports %s", tag, repo.sync())
            except GitError as e:
                log.warning("%s: paper-reports sync failed while waiting (%s); re-checking the local copy", tag, e)
        return {"status": "ok", "ran": [j.name for j in self.jobs if j.name in ran],
                "jobs": [j.__dict__ for j in self.jobs]}

    def _recent_sessions(self, cal: Callable[[date, date], list[Session]], day: date, tag: str) -> list[date] | None:
        """The sessions of the archive catch-up window; None (no catch-up tonight) if the calendar can't say."""
        try:
            return [s.date for s in cal(day - timedelta(days=BACKFILL_WINDOW_DAYS), day)]
        except Exception as e:  # noqa: BLE001 - the catch-up is optional: the monitors never depend on it
            log.warning("%s: no calendar for the archive catch-up (%s); skipped tonight", tag, e)
            return None

    def _claim(self, ready: list[Job], repo: Repo, check: Callable[[str], bool | None], now: datetime
               ) -> tuple[list[Job], list[Job]]:
        """Claim the slot lease (ops/lease.py, M5) of every trading job before any engine runs: one commit, one
        plain push. Returns (run now, held by another runner). Stale (taken over): any ``fallback:`` holder (this
        process holds the instance lock, so that one is dead), and a ``github:`` holder unless the Actions API
        positively shows its workflow running (unknown = stale: the gate already decided to act). Claim unavailable
        (git down): run anyway, as before the lease (fail open)."""
        trading = [j for j in ready if j.kind in TRADING_KINDS and j.slot]
        if not trading:
            return ready, []
        holder = f"fallback:{os.getpid()}@{now.astimezone(UTC):%Y%m%dT%H%M%SZ}"
        rounds = -(-len(trading) // max(1, self.parallel))           # trading jobs run `parallel` at a time
        ttl = timedelta(seconds=max(TIMEOUTS[j.kind] for j in trading) * rounds) + timedelta(minutes=10)
        wf = {j.slot: WORKFLOWS[j.kind] for j in trading}

        def alive(cur: dict) -> bool | None:
            who = str(cur.get("holder", ""))
            if who.startswith("fallback:"):
                return False      # this process holds the instance lock (flock): any other fallback holder is dead
            if not who.startswith("github:"):
                return None
            # the gate already decided to act on this job: only a run the API positively sees keeps its lease
            return _safe(check, wf.get(str(cur.get("key")), "paper-trade.yml")) is True

        def resync() -> bool:
            try:
                repo.fetch()
                repo.replay()
                return True
            except GitError as e:
                log.warning("lease: re-sync failed (%s)", e)
                return False

        try:
            res = leases.claim(repo.path, [j.slot for j in trading], holder, ttl=ttl,
                               git=lambda *a: repo.git(*a, check=False), resync=resync, now=self.clock,
                               branch=repo.branch, sleep=repo.sleep, attempts=PUSH_ATTEMPTS, alive=alive)
        except Exception as e:  # noqa: BLE001 - fail open: never block a run on the lease itself
            log.warning("lease: claim failed (%s); running without a lease", e)
            return ready, []
        held = []
        for j in trading:
            r = res.get(j.slot)
            if r is None:
                continue
            log.info("lease %s: %s (%s)", j.slot, r.status, r.why)
            if r.status == "claimed":
                j.lease = holder
            elif r.status == "held":
                j.reason += f"; slot lease {r.why}"
                held.append(j)
        return [j for j in ready if j not in held], held

    def _act(self, todo: list[Job], repo: Repo, env: dict[str, str], session: Session, tag: str) -> None:
        self._flags_note(repo.path, todo)
        with self._workspace(repo) as out:
            now_arg = self.clock().isoformat(timespec="seconds") if self.now else None
            try:
                self._execute(todo, out, env, now_arg)
            finally:      # even on an exception: commit what ran and release the claimed leases (review M5 #1)
                if not self.dry_run:
                    self._commit_push(repo, todo, session.date, session)
        for j in todo:
            log.info("%s: %s rc=%s %s", tag, j.name, j.rc, j.pushed or ("dry-run: nothing committed"
                                                                       if self.dry_run else ""))

    # -------------------------------------------------------------- pieces
    def _update_code(self) -> bool:
        """Check out the verified release in the code clone: the commit src/alpha_bot/ops/release.py picks
        (``last-green`` if it has a green record, else the newest green record, else origin/main with a LOG
        alert), exactly as the workflows do. True when the checked-out commit changed."""
        code = Repo(self.paths.code, branch="main")
        try:
            before = code.git("rev-parse", "HEAD", check=False).stdout.strip()
            code.git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main",
                     "+refs/tags/release/history/*:refs/tags/release/history/*")
            choice = release_ref.resolve(lambda args: code.git(*args).stdout, sleep=lambda _s: None,
                                         log=log.warning)
            for al in choice["alerts"]:
                log.error("release ref: LOG alert %s: %s", al["id"], al["detail"])
            if not choice.get("sha"):           # remote unreadable: keep what is checked out (verified earlier)
                log.warning("could not resolve the release (%s); using what is checked out", choice["source"])
                return False
            code.git("checkout", "-q", "--detach", choice["sha"])
            after = code.git("rev-parse", "HEAD").stdout.strip()
            log.info("code at %s %s%s", choice["source"], after[:7], f" (was {before[:7]})" if before != after else "")
            return before != after
        except GitError as e:
            log.warning("could not update the code clone (%s); using what is checked out", e)
            return False

    def _sync_readonly(self, repo: Repo) -> str:
        try:
            repo.fetch()
            clean = not repo.git("status", "--porcelain", "--", *repo.TRACKED).stdout.strip()
            if clean and not repo.local_commits():    # fast-forward only; never touch a real run's leftovers
                repo.git("reset", "-q", "--hard", f"origin/{repo.branch}")
                return "fetched and fast-forwarded (dry-run)"
            return "fetched (dry-run; local changes left alone)"
        except GitError as e:
            return f"fetch failed ({e}); using the local copy"

    def _flags_note(self, root: Path, todo: list[Job]) -> None:
        for j in todo:
            if j.slot:
                fl = [f for f in ("KILL_SWITCH", "HALT_SAFE", "DEGRADE", "RESYNC")
                      if (root / "state" / j.slot / f).exists()]
                if fl:
                    log.info("%s: flags on paper-reports %s (the engine applies them)", j.name, fl)

    @contextlib.contextmanager
    def _workspace(self, repo: Repo) -> Iterator[Path]:
        if not self.dry_run:
            yield repo.path
            return
        with tempfile.TemporaryDirectory(prefix="fallback-dry-") as d:
            out = Path(d) / "paper-reports"
            shutil.copytree(repo.path, out, ignore=shutil.ignore_patterns(".git"))
            yield out

    def _execute(self, todo: list[Job], out: Path, env: dict[str, str], now_arg: str | None) -> None:
        trading = [j for j in todo if j.kind in TRADING_KINDS]
        rest = [j for j in todo if j not in trading]
        if trading:    # separate state dirs and caches (run/<slot>): safe in parallel, like the Actions matrix
            with ThreadPoolExecutor(max_workers=max(1, self.parallel)) as ex:
                list(ex.map(lambda j: self._one(j, out, env, now_arg), trading))
        for j in [x for x in rest if x.kind == "virtual"]:
            self._one(j, out, env, now_arg)
        monitors = [x for x in rest if x.kind == "monitor"]
        tests_rc = self._selftest() if monitors else None
        for j in monitors:
            self._monitor(j, out, env, tests_rc, now_arg)
        for j in [x for x in rest if x.kind in ("monitor_lab", "combined")]:
            if j.kind == "monitor_lab" and self.dry_run:
                j.rc, j.reason = 0, j.reason + "; dry-run: the lab monitor has no dry-run mode, not run"
                continue
            self._one(j, out, env, now_arg)
        for j in [x for x in rest if x.kind == "archive"]:
            self._archive(j, out, env)

    def _archive(self, j: Job, out: Path, env: dict[str, str]) -> None:
        """One monitor.yml archive step, fail-soft: its result is logged, nothing it does can raise from here."""
        if self.dry_run:
            j.rc, j.reason = 0, j.reason + "; dry-run: the archives have no dry-run mode, not run"
            return
        try:
            a = ARCHIVE_BY_NAME[j.step or ""]
            argv, why = archive_command(a.name, self.paths, out, self.session_day or self.clock().date(),
                                        self.archive_sessions)
            if argv is None:
                j.rc, j.reason = 0, f"{j.reason}; {why}"
                log.info("%s: %s", j.name, why)
                return
            cenv = job_env(self.paths, env, j.keys, kill_switch=False, kind="archive",
                           key_as=ARCHIVE_DATA_AS if a.data_key else None)
            log.info("%s: running %s", j.name, " ".join(argv[1:]))
            # cwd = the code checkout, as in the workflow (event_log's default --universe-dir is relative)
            j.rc = self.runner(argv, cenv, self.paths.code, a.timeout, self._logfile(j))
        except Exception as e:  # noqa: BLE001 - fail-soft (monitor.yml: continue-on-error, `|| true`)
            j.rc, j.reason = 1, f"{j.reason}; failed ({type(e).__name__}: {e})"
            log.warning("%s: failed (%s: %s); fail-soft, carrying on", j.name, type(e).__name__, e)
            return
        if j.rc:
            log.warning("%s: exit %s (fail-soft: the phase's result is unaffected)", j.name, j.rc)

    def _logfile(self, j: Job, step: str = "") -> Path:
        d = self.paths.log_file.parent / "fallback-runs"
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{self.clock():%Y%m%d}-{j.name.replace(':', '-')}{step}.log"

    def _one(self, j: Job, out: Path, env: dict[str, str], now_arg: str | None) -> None:
        argv = commands(j, self.paths, out, dry_run=self.dry_run, now_arg=now_arg)[0]
        cenv = job_env(self.paths, env, j.keys, kill_switch=j.kind in TRADING_KINDS, kind=j.kind)
        cwd = self.paths.run_dir(j.slot or j.kind)
        log.info("%s: running %s", j.name, " ".join(argv[1:]))
        j.rc = self.runner(argv, cenv, cwd, TIMEOUTS[j.kind], self._logfile(j))

    def _selftest(self) -> int | None:
        if self.dry_run:
            return None
        import importlib.util

        # as monitor.yml's self-test: xdist when installed (~2 min instead of ~6 serial, far inside the limit)
        par = ["-n", "auto"] if importlib.util.find_spec("xdist") else []
        argv = [str(self.paths.python), "-m", "pytest", "-q", *par]
        cenv = job_env(self.paths, {}, None, kill_switch=False)
        # tests that start `python3` (the stdlib-only checks, the release-step drills) must get this interpreter, not
        # macOS's 3.9: under launchd's bare PATH four of them failed every night (2026-12)
        cenv["PATH"] = f"{self.paths.python.parent}{os.pathsep}{cenv['PATH']}"
        return self.runner(argv, cenv, self.paths.code, 15 * 60, self._pytest_log)

    @property
    def _pytest_log(self) -> Path:
        return self.paths.log_file.parent / "fallback-pytest.log"

    def _monitor(self, j: Job, out: Path, env: dict[str, str], tests_rc: int | None, now_arg: str | None) -> None:
        """monitor.yml's slot job: a dry run on a COPY of the slot's state, then the monitor itself."""
        py, cwd = str(self.paths.python), self.paths.run_dir(j.slot)
        cenv = job_env(self.paths, env, j.keys, kill_switch=False)
        with tempfile.TemporaryDirectory(prefix="fallback-mon-") as d:
            st, rep, dlog = Path(d) / "st", Path(d) / "rep", Path(d) / "dryrun.log"
            st.mkdir()
            rep.mkdir()
            src = out / "state" / j.slot
            if not src.is_dir() and j.slot == "slot1":
                src = out / "state" / "paper"
            if src.is_dir():
                shutil.copytree(src, st, dirs_exist_ok=True)
            dry = [py, "-m", "alpha_bot.execution.live", "--slot", j.slot, "--dry-run", "--state-dir", str(st),
                   "--report-dir", str(rep), "--cache-dir", "data/cache/live",
                   *(["--now", now_arg] if now_arg else [])]
            drc = self.runner(dry, cenv, cwd, 15 * 60, dlog)
            argv = [py, "-m", "alpha_bot.monitor", "--root", str(out), "--slot", j.slot, "--weekly", "auto",
                    "--cache-dir", "data/cache/live"]
            if tests_rc is not None:
                argv += ["--tests-rc", str(tests_rc)]
                if tests_rc != 0 and self._pytest_log.exists():
                    # the failed node ids, as monitor.yml passes them: only trading-critical failures DEGRADE
                    argv += ["--tests-failed", f"@{self._pytest_log}"]
            argv += ["--dryrun-rc", str(drc), "--dryrun-log", str(dlog)]
            if self.dry_run:
                argv.append("--dry-run")
            j.rc = self.runner(argv, cenv, cwd, TIMEOUTS["monitor"], self._logfile(j))

    def _commit_push(self, repo: Repo, todo: list[Job], day: date, session: Session | None = None) -> None:
        """One commit per job (only that job's paths, as its workflow adds them), then one commit of the
        fallback's own runs.log, then one push. Every output is committed before anything is pushed, so a
        conflict on one job can't lose another's. The shared runs.log is deliberately NOT part of the job
        commits: if it were, dropping one conflicting job commit would make every later job commit conflict
        on runs.log too and drop them all (tests/test_chaos_fallback.py)."""
        msgs: dict[str, Job] = {}
        for j in todo:
            msg = f"fallback: {j.label} {datetime.now(UTC):%Y-%m-%dT%H:%MZ}"
            paths = j.commit_paths
            if j.lease and j.slot:      # released in the same commit as the results: "released" = results are there
                leases.release(repo.path, j.slot, j.lease, self.clock())
                paths = (*paths, f"{leases.LEASE_DIR}/{j.slot}.json")
            if repo.commit(paths, msg):
                msgs[msg] = j
                j.pushed = "committed"
            else:
                j.pushed = "nothing to commit"
        rec = repo.path / "reports" / "fallback" / "runs.log"
        rec.parent.mkdir(parents=True, exist_ok=True)
        with rec.open("a") as fh:
            for j in todo:
                fh.write(f"{datetime.now(NY).isoformat(timespec='seconds')} phase={self.phase} job={j.name} "
                         f"session={day} rc={j.rc} reason={j.reason}\n")
        repo.commit(("reports/fallback",), f"fallback: runs.log {self.phase} {datetime.now(UTC):%Y-%m-%dT%H:%MZ}")
        if not msgs:
            res = repo.push()
            for j in todo:
                j.pushed = f"{j.pushed}; runs.log {res}"
            return
        before = len(repo.dropped)
        res = repo.push()
        for subj in repo.dropped[before:]:
            j = msgs.get(subj)
            if j is not None:
                ran = self._remote_has(repo, j, day, session)
                j.pushed = "discarded: " + ("GitHub ran meanwhile (its record wins; order ids are idempotent)"
                                            if ran else "conflict with a newer remote change (patch saved)")
        for j in msgs.values():
            if j.pushed == "committed":
                j.pushed = res

    def _remote_has(self, repo: Repo, j: Job, day: date, session: Session | None = None) -> bool:
        """After a conflict: does origin now show GitHub's own run of this job?"""
        def show(rel: str) -> str | None:
            p = repo.git("show", f"origin/{repo.branch}:{rel}", check=False)
            return p.stdout if p.returncode == 0 else None
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            slot = self.cfg.slot(j.slot) if j.slot else None
            rels = [f"reports/{j.slot}/runs.log", f"state/{j.slot}/daylab.json", f"health/{j.slot}.json"] if slot else \
                ["health.json"]
            if slot is not None and j.kind in ("paper", "paper_postopen"):
                ls = repo.git("ls-tree", "--name-only", f"origin/{repo.branch}", f"state/{j.slot}/", check=False)
                rels += [x for x in ls.stdout.split() if x.endswith(".json")]
            for rel in rels:
                txt = show(rel)
                if txt is not None:
                    (root / rel).parent.mkdir(parents=True, exist_ok=True)
                    (root / rel).write_text(txt)
            if j.kind == "paper":
                return paper_ran(root, slot, day) is not None
            if j.kind == "paper_postopen":      # GitHub's pass finished (or nothing is due any more)
                return postopen_not_due(root, slot, day) is not None
            if j.kind == "daylab_am":
                return daylab_morning_ran(root, slot, day) is not None
            if j.kind == "daylab_pm":
                return daylab_afternoon_ran(root, slot, day) is not None
            if j.kind == "daylab_close":
                return daylab_close_done(root, slot, day) is not None
            if j.kind == "daylab_repair":
                o = session.open if session else datetime.combine(day, time(9, 30), NY)
                return daylab_postopen_ran(root, slot, day, o) is not None
            if j.kind in ("monitor", "monitor_lab"):
                return monitor_ran(root, j.slot, day) is not None
            if j.kind == "combined":
                return monitor_ran(root, None, day) is not None
            return False


def _reexec_self() -> None:
    """Replace this process with the same command on the freshly checked-out code (launchd's PYTHONPATH points
    at the code clone). The flock is not inherited (Python fds are close-on-exec); the new process re-takes it."""
    for h in log.handlers:
        h.flush()
    env = {**os.environ, REEXEC_ENV: "1"}
    os.execve(sys.executable, [sys.executable, "-m", "alpha_bot.ops.fallback", *sys.argv[1:]], env)


# ====================================================================== setup
def setup(paths: Paths, origin: str | None = None, seed_cache: Path | None = None) -> list[str]:
    """Create the clones and per-slot working dirs (idempotent). Returns what was done."""
    done = []
    git = shutil.which("git") or "/usr/bin/git"
    if origin is None:
        origin = subprocess.run([git, "-C", os.path.expanduser("~/alpha-bot"), "remote", "get-url", "origin"],
                                capture_output=True, text=True, check=True).stdout.strip()
    for d, branch in ((paths.home / "code", "main"), (paths.reports, "paper-reports")):
        if not (d / ".git").exists():
            subprocess.run([git, "clone", "-q", "--single-branch", "--branch", branch, origin, str(d)], check=True)
            done.append(f"cloned {branch} into {d}")
    for d in (paths.envhome, paths.rejected, paths.home / "run", paths.log_file.parent):
        d.mkdir(parents=True, exist_ok=True)
    seed = seed_cache or Path(os.path.expanduser("~/alpha-bot/data/cache/live"))
    from alpha_bot.execution.slots import load_slots
    cfg = load_slots(paths.code / "config" / "paper_slots.yml")
    for s in cfg.trading_slots().values():
        dst = paths.run_dir(s.name) / "data" / "cache" / "live"
        if s.fundamentals and seed.is_dir() and not dst.exists():
            shutil.copytree(seed, dst)
            done.append(f"seeded {dst} from {seed}")
        dst.mkdir(parents=True, exist_ok=True)
    return done


# ====================================================================== night prewarm (Mac, no Actions minutes)
def prewarm(paths: Paths, now: datetime | None = None, *, runner: Callable[..., int] = subprocess_runner,
            env: dict[str, str] | None = None, cfg=None) -> list[dict]:
    """The Mac's own month-edge prewarm (2026-12-01): on the nights the cloud dispatcher prewarms (sessions dated
    the 27th-31st and 1st-4th, inside its 01:00-05:30 ET window, after EDGAR's daily index is out), run each stock
    slot's engine as a dry run on an EMPTY scratch state in ``run/<slot>`` (the fallback's own per-slot cache, the
    one its morning job reads), with only that slot's two keys. Never trades, commits or pushes; one slot at a
    time (EDGAR's rate limit is per machine). Returns one record per slot."""
    from alpha_bot.ops.cloud_dispatch import PREWARM_DAYS, PREWARM_WINDOW

    now = (now or datetime.now(NY)).astimezone(NY)
    d = now.date()
    if d.day not in PREWARM_DAYS or d.weekday() >= 5:
        return [{"result": f"{d}: not a month-edge session night: nothing to do"}]
    if not PREWARM_WINDOW[0] <= now.time() < PREWARM_WINDOW[1]:
        return [{"result": f"{now:%H:%M} ET is outside the prewarm window "
                           f"{PREWARM_WINDOW[0]:%H:%M}-{PREWARM_WINDOW[1]:%H:%M}: nothing to do"}]
    if cfg is None:
        from alpha_bot.execution.slots import load_slots
        cfg = load_slots(paths.code / "config" / "paper_slots.yml")
    env = load_env(paths) if env is None else env
    out = []
    for s in cfg.trading_slots().values():
        if not s.fundamentals:
            continue
        if not ((env.get(s.key_env) or "").strip() and (env.get(s.secret_env) or "").strip()):
            out.append({"slot": s.name, "result": f"{s.key_env} / {s.secret_env} not set: skipped"})
            continue
        (paths.log_file.parent / "fallback-runs").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=f"fallback-prewarm-{s.name}-") as tmp:
            argv = [str(paths.python), "-m", "alpha_bot.execution.live", "--slot", s.name, "--dry-run",
                    "--root", tmp, "--cache-dir", "data/cache/live"]
            t0 = _time.monotonic()
            rc = runner(argv, job_env(paths, env, (s.key_env, s.secret_env), kill_switch=False),
                        paths.run_dir(s.name), TIMEOUTS["prewarm"],
                        paths.log_file.parent / "fallback-runs" / f"{d:%Y%m%d}-prewarm-{s.name}.log")
        out.append({"slot": s.name, "rc": rc, "seconds": round(_time.monotonic() - t0)})
        log.info("prewarm %s: rc=%s in %ss", s.name, rc, out[-1]["seconds"])
    return out


# ====================================================================== CLI
CAFFEINATE = "/usr/bin/caffeinate"


def keep_awake(pid: int | None = None, popen: Callable[..., object] = subprocess.Popen) -> object | None:
    """macOS: hold an idle-sleep assertion for as long as this process lives (``caffeinate -i -s -w <pid>``; -s
    counts on AC power only). launchd only *starts* a run; without it a Mac idling at its 1-minute battery sleep
    setting can sleep in the middle of one (e.g. while it waits for a GitHub run, up to 25 min) and wake past the
    job's cutoff. The assertion ends by itself when the process exits; ``execve`` (code-update restart) keeps the
    pid, so it survives that too. Best effort: anything missing → None, the run goes on."""
    if sys.platform != "darwin" or not Path(CAFFEINATE).exists():
        return None
    try:
        return popen([CAFFEINATE, "-i", "-s", "-w", str(pid or os.getpid())], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None


LOG_MAX_BYTES = 2_000_000       # logs/fallback.log: rotate here (about 4 months at December 2026's rate)
LOG_BACKUPS = 3                 # fallback.log.1 .. .3
APPENDED_LOG_KEEP = 256_000     # logs/fallback.launchd.log: what a trim keeps (the newest bytes)
LAUNCHD_LOG_NAME = "fallback.launchd.log"


def trim_appended_log(path: Path, fd: int = 1, max_bytes: int = LOG_MAX_BYTES, keep: int = APPENDED_LOG_KEEP) -> int:
    """Cut launchd's stdout file back to its newest `keep` bytes once it is over `max_bytes`. Returns the bytes
    removed (0 = nothing done).

    launchd owns that file (StandardOutPath, shared by every fallback job) and never rotates it. It is trimmed in
    place, and only when it is safe: `fd` (our stdout) must be that same file and be open in append mode, so what
    this run writes after the trim lands at the new end. The tail is kept (from a line start), so lines this run
    already wrote are the newest and survive. Any other case (a terminal, a pipe, a file not opened O_APPEND, an
    error) leaves the file alone."""
    try:
        st, mine = os.stat(path), os.fstat(fd)
        if (st.st_ino, st.st_dev) != (mine.st_ino, mine.st_dev) or st.st_size <= max_bytes:
            return 0
        if not fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_APPEND:
            return 0
        with open(path, "rb") as f:
            f.seek(st.st_size - keep)
            tail = f.read()
        cut = tail.find(b"\n")
        tail = tail[cut + 1:] if cut >= 0 else tail
        note = (f"[{datetime.now(NY):%Y-%m-%d %H:%M:%S} {path.name} was {st.st_size:,} bytes: older lines dropped, "
                f"the newest {len(tail):,} bytes kept; the full history is in fallback.log and its rotations]\n")
        os.truncate(path, 0)
        os.write(fd, note.encode() + tail)           # append mode: lands at the (new) end
        return st.st_size - len(tail)
    except (OSError, ValueError):
        return 0


def _setup_logging(paths: Paths, verbose: bool = True) -> None:
    from logging.handlers import RotatingFileHandler

    paths.log_file.parent.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.INFO)
    if not any(isinstance(h, logging.FileHandler) for h in log.handlers):
        fh = RotatingFileHandler(paths.log_file, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS)
        fh.setFormatter(fmt)
        log.addHandler(fh)
    if verbose and not any(type(h) is logging.StreamHandler for h in log.handlers):
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        log.addHandler(sh)


LOCK_WAIT_S = 240.0     # a trading phase waits this long for a dispatch / recheck / other phase to release the lock
COMMANDS = ("run", "status", "setup", "dispatch", "merge-scores", "prewarm", "recheck")
BLOCK_MARK = "GitHub Actions is refusing to start jobs"      # ops/gh_block.py's reason, in a dispatch result
SELFTEST_HOLD_ALERTS = frozenset({"selftest_tests", "selftest_dryrun"})   # `recheck` releases only these holds
# `run` updates inside its own flow (Fallback._run); not `setup`
SELF_UPDATE = ("status", "dispatch", "merge-scores", "prewarm")


def self_update(argv: list[str]) -> None:
    """Before the subcommand is parsed: bring the code clone to the verified release (`Fallback._update_code`,
    the routine every ``run`` phase uses: ``last-green``) and restart on it when it changed. For ``dispatch`` /
    ``status`` (which never update the clone themselves) and for any subcommand this code doesn't know (a release
    that adds one: the clone's old code would fail with "invalid choice" until a ``run`` phase updated it; seen
    2026-11-02 12:31-12:40 PT). Fail safe: no update on a dry run / ``--as-of`` / ``--code-dir`` / a re-exec'd
    process / a DISABLE file / a busy lock, and any error just carries on with the code already checked out."""
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("command", nargs="?")
    pre.add_argument("--home", default=None)
    pre.add_argument("--code-dir", default=None)
    pre.add_argument("--log-file", default=None)
    pre.add_argument("--dry-run", action="store_true")
    pre.add_argument("--as-of", default=None)
    try:
        a, _ = pre.parse_known_args(argv)
    except SystemExit:
        return
    if (a.command in COMMANDS and a.command not in SELF_UPDATE) or not a.command or a.dry_run or a.as_of \
            or a.code_dir or os.environ.get(REEXEC_ENV):
        return
    try:
        paths = Paths.default(a.home, log_file=a.log_file)
        if (paths.home / "DISABLE").exists() or not (paths.code / ".git").exists():
            return
        _setup_logging(paths, verbose=False)
        with instance_lock(paths.lock):
            changed = Fallback(paths, "")._update_code()
    except LockBusy:
        return                                  # a run holds the lock (and updates the clone itself)
    except Exception as e:  # noqa: BLE001 - fail safe: carry on with the existing code
        log.warning("self-update before %r failed (%s); carrying on with the checked-out code", a.command, e)
        return
    if changed:
        log.info("%s: code updated before parsing; restarting on the new code", a.command)
        _reexec_self()


def _off_hours(et: datetime) -> bool:
    """Outside 08:30-17:00 ET: when the dispatch tick may also run `recheck` (it holds the lock for minutes)."""
    return et.time() < time(8, 30) or et.time() >= time(17, 0)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    self_update(argv)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=list(COMMANDS))
    p.add_argument("--phase", choices=PHASES)
    p.add_argument("--dry-run", action="store_true", help="never submit, commit or push (engines get --dry-run)")
    p.add_argument("--as-of", default=None, help="ISO time (ET if naive) to evaluate; implies --dry-run for run")
    p.add_argument("--home", default=None, help="fallback dir (default ~/alpha-bot-fallback)")
    p.add_argument("--code-dir", default=None, help="run this checkout's code instead of the main clone")
    p.add_argument("--python", default=None)
    p.add_argument("--log-file", default=None)
    p.add_argument("--origin", default=None, help="setup: clone URL (default: ~/alpha-bot's origin)")
    a = p.parse_args(argv)
    paths = Paths.default(a.home, python=a.python, log_file=a.log_file, code_dir=a.code_dir)
    trim_appended_log(paths.log_file.with_name(LAUNCHD_LOG_NAME))     # launchd's stdout file; no-op in a terminal
    _setup_logging(paths)
    if a.command == "setup":
        for line in setup(paths, a.origin) or ["already set up"]:
            log.info("setup: %s", line)
        return 0
    now = None
    if a.as_of:
        now = datetime.fromisoformat(a.as_of)
        now = now if now.tzinfo else now.replace(tzinfo=NY)
    dry = a.dry_run or a.as_of is not None
    if a.command == "merge-scores":   # validator from the code clone (verified main), PR files read via the API only
        from alpha_bot.ops import merge_scores
        return 0 if merge_scores.run(paths, dry_run=dry).get("status") in ("ok", "disabled", "busy") else 1
    if a.command == "dispatch":      # --phase optional: every phase whose dispatch window is open now
        if not dry:
            keep_awake()             # a dispatch frozen by sleep while holding the lock cost 12-18's afternoon runs
        res = Fallback(paths, a.phase or "", dry_run=dry, now=now).dispatch()
        if not dry and not a.phase and _off_hours((now or datetime.now(NY)).astimezone(NY)):
            # outside trading hours only (it holds the lock for the self-test's minutes): a self-test hold is
            # released at the 08:06 ET tick, before the morning run, not at the next evening's monitor
            try:
                Fallback(paths, "evening", update_code=False).recheck()     # the dispatch above already updated
            except Exception as e:  # noqa: BLE001 - a side step: it must never break the dispatch command
                log.warning("dispatch: recheck failed (%s: %s); carrying on", type(e).__name__, e)
        if not dry and any(d.get("phase") == "morning" and BLOCK_MARK in d.get("result", "")
                           for d in res.get("dispatches", [])):
            # GitHub won't run the morning (billing block): run it here now, with the whole window ahead
            log.info("dispatch: GitHub Actions is blocked: running the morning phase locally now")
            res2 = Fallback(paths, "morning", early=True).run()
            if res2.get("status") == "reexec":
                return 0
        return 0 if res.get("status") != "ok" or all(not d["result"].startswith("dispatch failed")
                                                    for d in res.get("dispatches", [])) else 1
    if a.command == "recheck":       # any day, any hour: re-test and release a self-test hold (see `recheck`)
        res = Fallback(paths, "evening").recheck()
        return 0 if res.get("status") in ("ok", "no_selftest_hold", "busy", "disabled") else 1
    if a.command == "prewarm":       # month-edge nights only (see `prewarm`); never trades, commits or pushes
        if (paths.home / "DISABLE").exists():
            return 0
        keep_awake()
        try:
            with instance_lock(paths.lock):
                res = prewarm(paths, now)
        except LockBusy:
            log.info("prewarm: another fallback instance holds the lock: skipped")
            return 0
        for r in res:
            log.info("prewarm: %s", r)
        return 1 if any(r.get("rc") not in (0, None) for r in res) else 0
    if not a.phase:
        p.error("--phase is required")
    if a.command == "run" and not dry:
        keep_awake()
    return run_rc(Fallback(paths, a.phase, dry_run=dry, now=now, plan_only=a.command == "status").run())


def run_rc(res: dict) -> int:
    """A phase's exit code: 1 if a job it ran failed. The archives never count (fail-soft, as in monitor.yml)."""
    return 1 if [j for j in res.get("jobs", []) if j.get("action") == "run" and j.get("rc") not in (0, None)
                 and j.get("kind") != "archive"] else 0


if __name__ == "__main__":
    sys.exit(main())
