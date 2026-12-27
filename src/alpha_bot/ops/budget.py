"""GitHub Actions minute budget guard (GitHub Free, private repo: 2,000 Linux minutes a month).

    python -m alpha_bot.ops.budget check   --job <name> [--cost N] [--github-output]  # inside a workflow step
    python -m alpha_bot.ops.budget report  [--json] [--full] [--root <paper-reports>]  # read-only summary
    python -m alpha_bot.ops.budget refresh --root <paper-reports>                      # rescan + odds, writes cache
    python -m alpha_bot.ops.budget surplus --root <paper-reports> --window W [--dispatch]  # "use it" jobs

Why: the account has no payment method, so at 2,000 minutes GitHub blocks *every* Actions run until the 1st
of next month, which would stop paper trading. Goal (owner, 2026-11-01): running out must be impossible, and
each month should end near the cap with the spare minutes spent on useful work. Rule (pre-stated in
ISSUES.md, 2026-11-01):

- **Used** = this calendar month's (UTC) billable minutes from the Actions runs/jobs API: per job
  ceil((completed_at - started_at) / 60 s), Linux x1 (Windows x2, macOS x10 for completeness), every
  workflow, every attempt; jobs that were skipped or never started cost 0. A job counts in the month its
  ``completed_at`` falls in; jobs still running count their elapsed time.
- **Daily cost** per policy = sum over job classes of (scheduled jobs per weekday x average billed minutes
  per job), measured on this month's scheduled runs away from the month edges (last month's profile, then
  built-in defaults, until 3 weekdays exist). Budget-skipped jobs are excluded from the averages, so skipping
  never lowers the projection by itself (no flip-flopping). Policies: ``full`` (everything scheduled runs),
  ``amber`` and ``essential`` (RED: essential jobs + the 1 minute each skipped guarded job still bills).
- **Account-wide** (2026-12-14: the screeps-womper Actions work spent ~1,190 of the shared 2,000 minutes unseen and
  the account reached 95% while this guard read ~715): the 2,000 minutes are the ACCOUNT's, shared by every private
  repo. With the ``ACCOUNT_ACTIONS_TOKEN`` secret (a fine-grained token, Actions + Metadata read on all of Jeff's
  repositories) ``refresh_others`` counts every other private repo the same way (runs/jobs API, cached in
  ``ops/budget.json`` under ``others``), ``used`` is the account total, and the projection adds the other repos'
  month-to-date pace for the calendar days left. The token is optional (2026-12-14, Jeff: nothing to set up): without
  it the other repos are **estimated** at ``OTHER_REPOS_ALLOWANCE`` minutes a month (``BUDGET_OTHER_REPOS_MINUTES``),
  spread evenly over the calendar month, and the tiers work as usual. Only a configured token that can't read a repo
  makes the month **blind** (tier capped at AMBER).
- **Projection** = used + rest of today + remaining weekdays x daily cost + month-edge extras still ahead.
  ``scheduled`` = the full projection minus the minutes already spent on optional (surplus) jobs.
- **Reserve (hard floor)** = remaining weekdays (incl. the rest of today) x essential daily cost x 1.3 + 30.
  Non-essential work only spends what is above used + reserve: a guarded job runs only if
  2,000 - used - reserve >= its average cost.
- **Tiers**: RED when used >= 1,940 or used + reserve >= 2,000; AMBER when the scheduled projection
  > 1,850 or the full projection > 1,950 (the target); SURPLUS ("use it") when the scheduled projection
  < 1,800, the full projection < 1,950 and the profile is measured (>= 3 weekdays); else GREEN. The repo
  variable ``BUDGET_OVERRIDE`` (surplus | green | amber | red) forces a tier.
- **Policy** (``decide``): essential jobs (paper-trade execute runs, day-lab runs, slot monitors incl. the lab
  monitor + combined health, and the month-start prewarm nights: ``month_start_prewarm``, 2026-12-01) are NEVER
  skipped. AMBER: the monitor self-test (pytest job and the per-slot dry-run step) on Mondays only, the other
  stock-slot prewarm nights skipped, the virtual forward tests every 2nd weekday (the ledger catches up). RED: all
  three skipped. SURPLUS: everything runs, and ``surplus`` dispatches optional jobs from
  ``config/budget.yml`` (priority order, per-task cadence and cost estimate) spending at most
  min(1,950 - full projection, 2,000 - used - reserve - future scheduled non-essential minutes), spread
  evenly over the remaining weekdays. Optional jobs re-check the guard when they start. ``release``
  (release.yml, verifies main before trading may run it; counted as surplus spending): at most
  ``RELEASE_MAX_PER_DAY[tier]`` verified runs per UTC day, never into the reserve; the weekday pre-market run
  (event ``schedule``) and a ``workflow_dispatch`` are exempt from the daily count (``release_catch_up``).
  Skipped releases cost nothing to trading: it keeps the current ``last-green``. ``manual`` (practice runs:
  a ``workflow_dispatch`` of paper-trade / daylab with execute=false, or of monitor; their runs carry the run
  name marker ``(practice run)``, so their jobs are classified ``manual``, never paper/lab/monitor): generous on
  purpose (owner, 2026-11-01: "if minutes genuinely need to be used, then we use them"). A practice run is refused
  only when it would spend into the essential reserve (headroom < its cost), in RED, or when today's practice
  minutes would pass ``max(MANUAL_DAILY_FLOOR, headroom / remaining weekdays)`` (the month's spare minutes spread
  evenly); the dispatch input ``force=true`` always runs it (logged). Scheduled and execute runs never ask.
  A ``workflow_dispatch`` of release.yml with the variable ``BUDGET_OVERRIDE=force_release`` always runs
  (owner, 2026-11-10: verify pending fixes now; if the month's minutes run out, the Mac fallback trades);
  unset the variable right after the run's guard step. Scheduled/push releases ignore it (no tier is forced).
- **Odds**: ``refresh``/``report`` simulate the rest of the month 20,000 times (the same tier rules applied
  day by day; daily cost noise from the measured day-to-day variation, floor 10%, prior 25%; a 2%/day chance
  of a hung job billing its 30-minute timeout; optional jobs costing 0.6-1.6x their estimate) and report
  P(month-end >= 2,000). Target < 0.1%.

Cost of the guard itself: it is a step inside the job it guards (no extra job; jobs bill rounded up to a whole
minute each), runs on the runner's system ``python3`` with the standard library only (no pip install), and
makes a few API requests: the cache (``ops/budget.json`` on ``paper-reports``, contents API), one runs-list
page since the last refresh, and the jobs of runs not yet cached. If the API fails it falls back to the
cached tier, then to GREEN; it never fails its job, and essential jobs never call it.

Skips are logged, never notified: the guard writes a ``::notice::`` and the step summary, and the daily
``refresh`` (monitor workflow) records every budget-skipped job it finds (a job whose "Budget guard" step
was followed only by skipped steps) in ``ops/budget.json`` -> ``health.json`` -> the weekly digest.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

UTC = UTC
NY = ZoneInfo("America/New_York")
API = "https://api.github.com"
CACHE_PATH = "ops/budget.json"
DISPATCH_DIR = "ops/dispatched"
CACHE_BRANCH = "paper-reports"
CACHE_VERSION = 1
FAILED_CONCLUSIONS = ("failure", "timed_out", "startup_failure")   # a run or job that did not pass
REPO_ROOT = Path(__file__).resolve().parents[3]

CAP = 2000                     # GitHub Free, private repo, Linux minutes / month
TARGET = 1950                  # surplus spending aims for this month-end
AMBER_PROJECTED = 1850         # AMBER when the scheduled projection exceeds this
SURPLUS_BELOW = 1800           # SURPLUS when the scheduled projection is below this
RED_USED = 1940                # RED when used reaches this
ACCOUNT_TOKEN_ENV = "ACCOUNT_ACTIONS_TOKEN"   # read-only token for the other repos sharing the account's minutes
ACCOUNT_REPOS_ENV = "BUDGET_ACCOUNT_REPOS"   # optional comma list; default: every private repo the token lists
# Without the token the other repos (screeps-womper) are assumed to use this many minutes a month, evenly spread.
# 2026-12: their Test gate (~640 min) moved to manual / the Mac; deploys can run on the Mac runner. Override with
# BUDGET_OTHER_REPOS_MINUTES.
OTHER_REPOS_ALLOWANCE = 500
OTHER_REPOS_ALLOWANCE_ENV = "BUDGET_OTHER_REPOS_MINUTES"
RESERVE_SAFETY = 1.3           # reserve = remaining weekdays x essential daily x 1.3 + 30
RESERVE_PAD = 30
SKIP_COST = 1                  # a guarded job that starts and skips still bills one minute
OS_MULTIPLIER = {"linux": 1, "windows": 2, "macos": 10}

SURPLUS, GREEN, AMBER, RED = "surplus", "green", "amber", "red"
TIERS = (SURPLUS, GREEN, AMBER, RED)
ESSENTIAL = ("paper", "lab", "monitor")                  # never skipped by the guard
SCHEDULED_GUARDED = ("selftest", "virtual", "prewarm")   # scheduled, skipped by policy in AMBER / RED
GUARDED = SCHEDULED_GUARDED + ("optional", "research", "release", "manual")  # optional = optional.yml;
#   research = research-run.yml (dispatched by the autonomous research agent; SURPLUS tier only, see `decide`);
#   release = release.yml (verifies a push to main before trading may run it; daily cap per tier, see `decide`);
#   manual = practice runs (workflow_dispatch dry runs of paper-trade / daylab / monitor; see `decide`)
SURPLUS_CLASSES = ("optional", "research", "release", "manual")   # minutes spent from the surplus, not scheduled
PRACTICE_MARK = "(practice run)"   # run-name marker of a practice dispatch (paper-trade, daylab, monitor `run-name:`)
MANUAL_DAILY_FLOOR = 60.0      # practice minutes a day always allowed above the reserve (owner: no artificial block)
# release.yml: verified runs per UTC day by tier (rapid pushes are batched by its cancel-in-progress concurrency
# group; the nightly catch-up run is exempt from the count, not from the tier or the reserve)
RELEASE_MAX_PER_DAY = {SURPLUS: 4, GREEN: 2, AMBER: 1, RED: 0}
RELEASE_COST = 13.0            # billed minutes of one verified release run (tests ~8, dryrun ~3, rest 1, promote 1)
RELEASE_LEADER = "release tests"   # the guarded job: a run "counts" once this job ran the test suite (>= 2 min)
RESEARCH_TASK = "research_run"                            # its config/budget.yml entry (must be enabled on main)
PROFILE_CLASSES = ESSENTIAL + SCHEDULED_GUARDED
GUARD_STEP = "Budget guard"      # every guard step's name starts with this (e.g. "Budget guard (practice run)")
MIN_MEASURED_WEEKDAYS = 3      # below this, per-day job counts come from the prior profile
PROFILE_WINDOW = 7             # weekdays the profile measures (2026-11-18: month-to-date lagged schedule changes)
MIN_SAMPLES = 3                # below this, a class's per-job average comes from the prior profile
AMBER_SHARE = {"selftest": 1 / 5, "virtual": 1 / 2, "prewarm": 2 / 9}   # share of its runs a class keeps in AMBER

# Simulation (odds of reaching the cap)
SIM_N = 20000
PRIOR_CV = 0.25                # day-to-day variation of the scheduled cost before it is measured
MIN_CV = 0.10
P_STUCK = 0.02                 # chance per weekday that some job hangs to its 30-minute timeout
STUCK_MINUTES = 30
SURPLUS_Z = 3.3                # surplus spending keeps 3.3 sigma of the remaining cost (+ one hung job) free
OVERRUN = 1.6                  # optional jobs time out at <= 1.6x their estimate; charged at that worst case

# Prior profile (jobs per weekday, billed minutes per job) for the schedule as of 2026-11-18 (the minutes cuts,
# ISSUES.md "Actions minute budget"; every job bills >= 1 whole minute, so job COUNTS matter most). Measured from
# paper-reports ops/budget.json, 2026-11-09..18 (dispatch-driven days; `is_routine`):
#   paper    7 slot jobs at the dispatched morning run (~1.5 min each: a contended lease claim / push often crosses
#            the minute) + the post-open dispatch on ~half the days (7 more) + 1 keyless gate for the late 12:50
#            backup cron -> 7 + 3.5 + 1 = 11.5 jobs x ~1.4.
#   virtual  1 run (the morning run only).
#   prewarm  3 stock slots on ~9 nights a month (days 27-31, 1-4; since 2026-11-18 sessions only, ~6-7: margin).
#   lab      2 labs x 4 dispatched runs (morning, repair, entry, late day-limit entry); the late-entry run waits
#            ~3 min for its 15:50-15:57 window -> 8 jobs x ~2.
#   monitor  since 2026-11-18 one `slots` job (every slot + lab, step-scoped keys, ~2-3 min) + the keyless
#            `combined` job (~1) -> 2 jobs x 2 (was 9 jobs x 1.15).
#   selftest the dispatched run (~1 min when it reuses release.yml's verified suite result, ~7 when it runs pytest) +
#            the late monitor cron's duplicate skip (1) -> 2 x 1.5.
# Replaced by measurements as the month runs (and by last month's measured profile after a rollover).
DEFAULT_PROFILE: dict[str, dict[str, float]] = {
    "paper": {"jobs_per_weekday": 11.5, "avg_minutes": 1.4},   # 7 slots + post-open on ~half the days + 1 late gate
    "virtual": {"jobs_per_weekday": 1, "avg_minutes": 1.0},
    "prewarm": {"jobs_per_weekday": 1.25, "avg_minutes": 2.0},
    "lab": {"jobs_per_weekday": 8, "avg_minutes": 2.0},        # 2 labs x 4 dispatched runs (no gates on dispatches)
    "monitor": {"jobs_per_weekday": 2, "avg_minutes": 2.0},    # `slots` (every slot + lab) + `combined`
    "selftest": {"jobs_per_weekday": 2, "avg_minutes": 1.5},   # the dispatched run + the late cron's duplicate skip
}
# Month-edge extras (minutes above a normal day; estimates, conservative):
#   first session of the month: the prewarm builds the stock slots' month-end inputs (~12 min each vs ~2)
#   last session of the month: the monitor's stock-slot self-test dry runs take the full path (~8 min each)
EXTRAS = {"first_session": {"prewarm": 30.0, "paper": 6.0}, "last_session": {"selftest": 24.0}}

Getter = Callable[[str, dict | None], Any]


# ====================================================================== minutes
def _ts(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def os_of(labels: list[str] | None) -> str:
    text = " ".join(labels or []).lower()
    if "windows" in text:
        return "windows"
    if "macos" in text or "mac-" in text:
        return "macos"
    return "linux"


def job_minutes(job: dict, now: datetime | None = None) -> int:
    """Billable minutes of one job: whole minutes rounded up; skipped / never-started jobs cost 0.

    A job still running counts its elapsed time so far (needs ``now``)."""
    if job.get("conclusion") == "skipped":
        return 0
    start = _ts(job.get("started_at"))
    end = _ts(job.get("completed_at"))
    if start is None:
        return 0
    if end is None or job.get("status") != "completed":
        if now is None:
            return 0
        end = now
    secs = (end - start).total_seconds()
    if secs <= 0:
        return 0
    return math.ceil(secs / 60.0) * OS_MULTIPLIER[os_of(job.get("labels"))]


def classify(workflow: str, job_name: str) -> str:
    wf, j = (workflow or "").lower(), (job_name or "").lower()
    if wf.startswith("paper-trade"):
        if j.startswith("prewarm"):
            return "prewarm"
        if j.startswith("virtual"):
            return "virtual"
        if j.startswith("paper"):
            return "paper"
    elif wf.startswith("live-trade"):     # the real-money run (GO_LIVE Part H): essential, like paper trading
        return "paper"
    elif wf.startswith("daylab"):
        return "lab"
    elif wf.startswith("monitor"):
        if j.startswith("selftest"):
            return "selftest"
        if j.startswith("monitor") or j.startswith("combined"):
            return "monitor"
    elif wf.startswith("optional"):
        return "optional"
    elif wf.startswith("research"):
        return "research"
    elif wf.startswith("release"):
        return "release"
    elif wf.startswith("branch-check"):     # pre-merge lint + tests of a pushed code branch: on-demand spending
        return "manual"
    return "other"


def budget_skipped(job: dict) -> bool:
    """True when a "Budget guard..." step ran and every later work step was skipped (a job can have two guards:
    the practice-run guard of a dispatch and the class guard; either one skipping the rest counts)."""
    steps = job.get("steps") or []
    for i, s in enumerate(steps):
        if s.get("name", "").startswith(GUARD_STEP) and s.get("conclusion") == "success":
            later = [x for x in steps[i + 1:]
                     if not x.get("name", "").startswith("Post ") and x.get("name") != "Complete job"]
            if later and all(x.get("conclusion") == "skipped" for x in later):
                return True
    return False


# ====================================================================== calendar helpers
def month_start(d: date) -> date:
    return d.replace(day=1)


def month_end(d: date) -> date:
    nxt = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return nxt - timedelta(days=1)


def weekdays_between(a: date, b: date) -> int:
    """Weekdays in [a, b] (inclusive); 0 if b < a."""
    n, d = 0, a
    while d <= b:
        n += d.weekday() < 5
        d += timedelta(days=1)
    return n


def weekday_list(a: date, b: date) -> list[date]:
    out, d = [], a
    while d <= b:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def first_weekdays(d: date, n: int = 2) -> list[date]:
    out, x = [], month_start(d)
    while len(out) < n:
        if x.weekday() < 5:
            out.append(x)
        x += timedelta(days=1)
    return out


def last_weekday(d: date) -> date:
    x = month_end(d)
    while x.weekday() >= 5:
        x -= timedelta(days=1)
    return x


def weekday_index(d: date) -> int:
    """Count of weekdays since Mon 2024-01-01 (consecutive weekdays alternate parity across weekends)."""
    days = (d - date(2024, 1, 1)).days
    return (days // 7) * 5 + min(d.weekday(), 4)


def prewarm_target(d: date) -> date:
    """The session a prewarm run on ET date ``d`` prepares (Saturday's run prepares Monday)."""
    return d if d.weekday() < 5 else d + timedelta(days=7 - d.weekday())


def month_start_prewarm(d: date) -> bool:
    """True when a prewarm on ET date ``d`` prepares one of a month's first two weekdays (the monthly rebalance's
    input build): those nights are essential (``decide``), the other month-edge nights stay guarded. They fall in a
    new budget month, so they never spend the old month's essential reserve."""
    tgt = prewarm_target(d)
    return tgt in first_weekdays(tgt, 2)


def is_month_edge(d: date) -> bool:
    return d in first_weekdays(d, 2) or d == last_weekday(d)


# ====================================================================== policy
RELEASE_FORCE = "force_release"   # BUDGET_OVERRIDE value: force one dispatched release (see module doc)


def decide(job: str, tier: str, today_et: date, headroom: float | None = None,
           cost: float | None = None, surplus_left_today: float | None = None,
           selftest_hold: bool = False, releases_today: int | None = None,
           catch_up: bool = False, manual_today: float | None = None, days_left: float | None = None,
           force: bool = False) -> tuple[bool, str]:
    """Should ``job`` run at ``tier`` on ET date ``today_et``? Essential jobs always run.

    ``headroom`` = 2,000 - used - reserve; a non-essential job never spends into the reserve.
    ``research`` (research-run.yml) is pure surplus spending: SURPLUS tier only, charged at its worst case
    (cost x 1.6, the job's timeout), and only while today's share of the spare minutes still covers it.
    ``release`` (release.yml) runs at most ``RELEASE_MAX_PER_DAY[tier]`` verified runs per UTC day
    (``releases_today`` = runs already verified today); the nightly ``catch_up`` run ignores that count.
    ``manual`` (a practice dispatch): ``force`` always runs; else it runs unless RED, the reserve floor, or today's
    practice minutes (``manual_today``) + its cost would pass max(MANUAL_DAILY_FLOOR, headroom / ``days_left``)."""
    if job in ESSENTIAL:
        return True, f"{job} is essential: never skipped by the budget guard"
    if job not in GUARDED:
        raise ValueError(f"unknown job {job!r}; expected one of {ESSENTIAL + GUARDED}")
    if job == "manual" and force:
        return True, f"{tier}: practice run forced by the dispatch input force=true (logged; owner's override)"
    if job == "release" and force:
        return True, (f"{tier}: release forced by BUDGET_OVERRIDE=force_release on a workflow_dispatch "
                      "(logged; owner, 2026-11-10: spend minutes now, the Mac fallback covers a block)")
    if job == "selftest" and selftest_hold:
        # MR-1: a self-test DEGRADE holds trading and only a self-test run can clear it: never skip it then
        return True, f"{tier}: a self-test hold is open, so the self-test runs (~4 min) to be able to clear it"
    if job == "prewarm" and month_start_prewarm(today_et):
        # 2026-12-01: RED / the reserve floor skipped the 11-27 and 11-30 nights; the month-start build then ran cold
        # and slot6 never traded. The nights before a month's first two weekdays are never skipped.
        return True, (f"{tier}: month-start prewarm (tonight prepares {prewarm_target(today_et)}) is essential: "
                      "never skipped by the budget guard")
    if tier == RED:
        return False, "red: only essential jobs run until the 1st of next month"
    if headroom is not None and headroom < (cost or 0):
        return False, f"reserve floor: {headroom:.0f} min above the reserve < this job's ~{cost or 0:.0f} min"
    if job == "manual":
        cap = MANUAL_DAILY_FLOOR
        if headroom is not None and days_left:
            cap = max(cap, headroom / max(days_left, 1.0))
        spent = manual_today or 0.0
        if spent + (cost or 0) > cap:
            return False, (f"{tier}: {spent:.0f} practice minutes today + this run's ~{cost or 0:.0f} > today's even "
                           f"share {cap:.0f} (re-dispatch with force=true if it is needed now)")
        return True, (f"{tier}: practice run fits ({spent:.0f} + ~{cost or 0:.0f} of {cap:.0f} min today, "
                      "above the reserve)")
    if job == "research":
        worst = (cost or 0) * OVERRUN
        if tier != SURPLUS:
            return False, f"{tier}: research runs spend only surplus minutes (SURPLUS tier)"
        if headroom is None:
            return False, "research: no measured headroom (forced tier or API down): fail closed"
        if headroom < worst:
            return False, f"reserve floor: {headroom:.0f} min above the reserve < research worst case {worst:.0f}"
        if surplus_left_today is not None and surplus_left_today < worst:
            return False, (f"surplus: {surplus_left_today:.0f} min of today's spare share left < research worst "
                           f"case {worst:.0f}")
        return True, f"surplus: research run fits ({worst:.0f} min worst case)"
    if job == "release":
        cap = RELEASE_MAX_PER_DAY.get(tier, 0)
        if catch_up:
            return True, f"{tier}: pre-market or dispatched release run (exempt from the daily count)"
        if releases_today is not None and releases_today >= cap:
            return False, (f"{tier}: {releases_today} verified release run(s) today >= {cap}: batched to the next "
                           "push or the nightly catch-up (trading keeps the current last-green)")
        n = "?" if releases_today is None else releases_today
        return True, f"{tier}: release verification ({n} of {cap} today)"
    if job == "optional":
        ok = tier in (SURPLUS, GREEN)
        return ok, f"{tier}: optional jobs run only with spare minutes" + ("" if ok else " (none now)")
    if tier in (GREEN, SURPLUS):
        return True, f"{tier}: everything scheduled runs"
    if job == "selftest":
        ok = today_et.weekday() == 0
        return ok, "amber: self-test runs on Mondays only" + ("" if ok else " (not Monday)")
    if job == "prewarm":
        return False, "amber: prewarm runs only on the month-edge nights (essential then; see above)"
    ok = weekday_index(today_et) % 2 == 0
    return ok, "amber: virtual forward tests run every 2nd weekday (the ledger catches up)" + (
        "" if ok else " (off day)")


def release_catch_up(event: str | None) -> bool:
    """release.yml runs exempt from the daily count (not from the tier or the reserve): the weekday pre-market run
    (``schedule``) and a deliberate ``workflow_dispatch`` (an urgent fix, or resuming after a rollback hold)."""
    return event in ("schedule", "workflow_dispatch")


def compute_tier(used: float, reserve: float, projected_full: float, projected_sched: float,
                 measured: bool = True) -> tuple[str, str]:
    if used >= RED_USED:
        return RED, f"used {used:.0f} >= {RED_USED}"
    if used + reserve >= CAP:
        return RED, f"reserve floor: used {used:.0f} + reserve {reserve:.0f} >= {CAP}"
    if projected_sched > AMBER_PROJECTED:
        return AMBER, f"scheduled work projects to {projected_sched:.0f} > {AMBER_PROJECTED}"
    if projected_full > TARGET:
        return AMBER, f"projected {projected_full:.0f} > target {TARGET}"
    if measured and projected_sched < SURPLUS_BELOW and projected_full < TARGET:
        return SURPLUS, f"scheduled work projects to {projected_sched:.0f} < {SURPLUS_BELOW}: spare minutes"
    return GREEN, f"projected {projected_full:.0f} (scheduled {projected_sched:.0f})"


def parse_override(v: str | None) -> str | None:
    v = (v or "").strip().lower()
    return v if v in TIERS else None


# ====================================================================== GitHub API
class GitHub:
    """Tiny read-only REST client (urllib). ``getter`` can be injected for tests."""

    def __init__(self, repo: str, token: str | None, getter: Getter | None = None, timeout: float = 15.0):
        self.repo, self.token, self.timeout = repo, token, timeout
        self._getter = getter
        self.requests = 0

    def get(self, path: str, params: dict | None = None) -> Any:
        self.requests += 1
        if self._getter is not None:
            return self._getter(path, params)
        url = f"{API}{path}" + (("?" + urllib.parse.urlencode(params)) if params else "")
        hdr = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "alpha-bot-budget"}
        if self.token:
            hdr["Authorization"] = f"Bearer {self.token}"
        last: Exception | None = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=self.timeout) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise FileNotFoundError(path) from e
                last = e
                if e.code < 500 and e.code != 429:
                    break
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"GitHub API {path}: {last}")

    def runs_since(self, created_from: datetime) -> list[dict]:
        out, page = [], 1
        while True:
            q = {"per_page": 100, "page": page, "created": ">=" + created_from.strftime("%Y-%m-%dT%H:%M:%SZ")}
            batch = self.get(f"/repos/{self.repo}/actions/runs", q).get("workflow_runs", [])
            out += batch
            if len(batch) < 100 or page >= 20:
                return out
            page += 1

    def jobs(self, run_id: int) -> list[dict]:
        out, page = [], 1
        while True:
            q = {"per_page": 100, "page": page, "filter": "all"}       # every attempt is billed
            batch = self.get(f"/repos/{self.repo}/actions/runs/{run_id}/jobs", q).get("jobs", [])
            out += batch
            if len(batch) < 100 or page >= 10:
                return out
            page += 1

    def read_cache(self, branch: str = CACHE_BRANCH, path: str = CACHE_PATH) -> dict | None:
        try:
            r = self.get(f"/repos/{self.repo}/contents/{path}", {"ref": branch})
        except FileNotFoundError:
            return None
        if r.get("content"):
            try:
                return valid_cache(json.loads(base64.b64decode(r["content"]).decode()))
            except ValueError:               # truncated / not JSON / not UTF-8: rescan, never guess GREEN
                return None
        return None                          # > 1 MB (never expected: ~100 KB a month): start fresh

    def selftest_holds(self, branch: str = CACHE_BRANCH) -> list[str]:
        """Slots on `branch` whose ``state/<slot>/DEGRADE`` flag lists a ``selftest_*`` alert (MR-1). An unreadable
        flag counts (it still holds the engine, monitor/flags.py). One request for the listing + one per slot."""
        try:
            listing = self.get(f"/repos/{self.repo}/contents/state", {"ref": branch})
        except FileNotFoundError:
            return []
        out = []
        for e in listing if isinstance(listing, list) else []:
            if not isinstance(e, dict) or e.get("type") != "dir":
                continue
            try:
                r = self.get(f"/repos/{self.repo}/contents/state/{e['name']}/DEGRADE", {"ref": branch})
            except FileNotFoundError:
                continue
            try:
                alerts = json.loads(base64.b64decode(r["content"]).decode()).get("alerts", [])
                if any(str(a).startswith("selftest_") for a in alerts):
                    out.append(e["name"])
            except Exception:  # noqa: BLE001 - unreadable flag: still a hold, let the self-test run
                out.append(e["name"])
        return out


# ====================================================================== cache
def valid_cache(c: Any) -> dict[str, Any] | None:
    """`c` if it has the shape refresh/summarize rely on, else None (→ a full rescan of the month). A broken
    ops/budget.json must cost one rescan, never crash the guard or the daily refresh (which would leave the
    broken file in place and the guard on its blind GREEN fallback for the rest of the month)."""
    if not isinstance(c, dict) or not isinstance(c.get("runs"), dict) or not isinstance(c.get("month"), str):
        return None
    for run in c["runs"].values():
        if not isinstance(run, dict) or not isinstance(run.get("jobs"), list):
            return None
        if any(not isinstance(j, list) or len(j) != 5 for j in run["jobs"]):
            return None
    if c.get("summary") is not None and not isinstance(c["summary"], dict):
        return None
    if c.get("scan_from") is not None and (not isinstance(c["scan_from"], str) or _ts(c["scan_from"]) is None):
        return None
    return c


def empty_cache(month: str) -> dict[str, Any]:
    return {"version": CACHE_VERSION, "month": month, "runs": {}, "scan_from": None, "updated_at": None,
            "summary": None, "last_month": None}


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def roll_month(cache: dict | None, now: datetime) -> dict[str, Any]:
    """The cache for ``now``'s month; at a rollover the old month's summary/profile is kept as a prior."""
    key = _month_key(now.date())
    cache = valid_cache(cache)
    if not cache or cache.get("version") != CACHE_VERSION:
        return empty_cache(key)
    if cache.get("month") == key:
        return cache
    new = empty_cache(key)
    s = cache.get("summary") or {}
    measured = {k: v for k, v in (s.get("profile") or {}).items() if "measured" in str(v.get("source"))}
    new["last_month"] = {"month": cache.get("month"), "used": s.get("used"),
                         "profile": {**DEFAULT_PROFILE, **measured} if measured else None,
                         "skipped_jobs": len(s.get("skipped_jobs") or [])}
    return new


def is_practice(run: dict) -> bool:
    """A practice dispatch (paper-trade / daylab with execute=false, a monitor dispatch without fallback=true): its
    run-name marker. The Mac fallback's dispatches (execute=true / fallback=true) are named like scheduled runs."""
    return run.get("event") == "workflow_dispatch" and PRACTICE_MARK in str(run.get("display_title") or "")


def _job_record(wf: str, job: dict, now: datetime, practice: bool = False) -> list:
    cls = classify(wf, job.get("name", ""))
    if practice and cls in ("paper", "virtual", "lab", "monitor", "selftest"):
        cls = "manual"
    return [job.get("name", ""), cls, job_minutes(job, now),
            job.get("completed_at") or (now.strftime("%Y-%m-%dT%H:%M:%SZ") if job.get("started_at") else None),
            1 if budget_skipped(job) else 0]


def refresh(api: GitHub, cache: dict | None, now: datetime, full: bool = False,
            log: Callable[[str], None] = lambda _m: None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Bring the cache up to date. Returns (cache with completed runs, live overlay of in-progress runs)."""
    cache = roll_month(cache, now)
    ms = datetime.combine(month_start(now.date()), datetime.min.time(), UTC)
    scan = ms - timedelta(days=1)          # a run created just before the 1st can finish jobs inside this month
    if not full and cache.get("scan_from"):
        scan = max(scan, _ts(cache["scan_from"]) or scan)
    runs = api.runs_since(scan)
    live: dict[str, Any] = {}
    oldest_open: datetime | None = None
    newest: datetime | None = None
    for r in runs:
        rid = str(r["id"])
        created = _ts(r.get("created_at"))
        if created and (newest is None or created > newest):
            newest = created
        done = r.get("status") == "completed"
        cached = cache["runs"].get(rid)
        if done and cached and cached.get("a") == r.get("run_attempt"):
            continue
        jobs = api.jobs(r["id"])
        rec = {"a": r.get("run_attempt"), "wf": r.get("name"), "ev": r.get("event"), "c": r.get("created_at"),
               "jobs": [_job_record(r.get("name", ""), j, now, is_practice(r)) for j in jobs],
               # run outcome (M4: monitor/combined.py's release_failed): no extra request, both lists are fetched
               "k": r.get("conclusion"),
               "fj": sorted(j.get("name", "") for j in jobs if j.get("conclusion") in FAILED_CONCLUSIONS)}
        if done and all(j.get("status") == "completed" for j in jobs):
            cache["runs"][rid] = rec
        else:
            live[rid] = rec
            if created and (oldest_open is None or created < oldest_open):
                oldest_open = created
    # 2026-12-22: a PUBLIC repo's GitHub-hosted minutes are free and outside the account's cap. Each run object
    # carries `repository.private`: read it there (no extra request); no run with the flag = keep what we knew
    flags = {(r.get("repository") or {}).get("private") for r in runs if isinstance(r, dict)} - {None}
    if len(flags) == 1:
        cache["visibility"] = "private" if flags.pop() else "public"
    pivot = oldest_open or newest           # next incremental scan starts here (minus a margin)
    if pivot is not None:
        cache["scan_from"] = (pivot - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cache["updated_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    log(f"[budget] scanned {len(runs)} runs since {scan:%Y-%m-%d %H:%M}Z; {len(cache['runs'])} cached, "
        f"{len(live)} in progress; {api.requests} API requests")
    return cache, live


# ====================================================================== other repos (account-wide minutes)
def refresh_others(cache: dict, now: datetime, own_repo: str, token: str | None = None,
                   repos: list[str] | None = None, getter: Getter | None = None,
                   log: Callable[[str], None] = lambda _m: None) -> dict[str, Any]:
    """Count the minutes of every other private repo on the account into ``cache["others"]`` (never raises).

    ``{"status": "ok" | "estimated" | "blind", "reason": str, "repos": {...}, "allowance": int}``.
    Estimated = no token: summarize assumes ``allowance`` minutes a month for the other repos (no tier cap).
    Blind = the token is set but a repo (or the repo list) couldn't be read: summarize caps the tier at AMBER. A repo
    that fails keeps its last cached runs (counted), so a transient error never lowers ``used``."""
    env_repos = os.environ.get(ACCOUNT_REPOS_ENV, "").strip()
    if repos is None and env_repos.lower() == "none":       # declared alone on the account (tests, forks)
        cache["others"] = {"status": "ok", "reason": f"{ACCOUNT_REPOS_ENV}=none", "repos": {}}
        return cache
    token = token if token is not None else os.environ.get(ACCOUNT_TOKEN_ENV, "").strip()
    prev = cache.get("others") if isinstance(cache.get("others"), dict) else {}
    month = _month_key(now.date())
    kept = {r: v for r, v in (prev.get("repos") or {}).items()
            if isinstance(v, dict) and valid_cache(v.get("cache")) and v["cache"].get("month") == month}
    out: dict[str, Any] = {"status": "ok", "reason": "", "repos": kept}
    if not token:
        allowance = other_repos_allowance()
        out.update(status="estimated", allowance=allowance, repos={},
                   reason=f"no {ACCOUNT_TOKEN_ENV}: the other repos are assumed to use {allowance} min a month")
        cache["others"] = out
        return cache
    if repos is None and env_repos:
        repos = [r.strip() for r in env_repos.split(",") if r.strip()]
    if repos is None:
        try:
            lister = GitHub(own_repo, token, getter)
            listed, page = [], 1
            while True:
                batch = lister.get("/user/repos", {"visibility": "private", "affiliation": "owner",
                                                   "per_page": 100, "page": page})
                listed += [b["full_name"] for b in batch if isinstance(b, dict) and b.get("full_name")]
                if len(batch) < 100 or page >= 10:
                    break
                page += 1
            repos = listed
        except Exception as e:  # noqa: BLE001 - blind, never fail the guard
            out.update(status="blind", reason=f"can't list the account's repos ({type(e).__name__}: {e})")
            cache["others"] = out
            return cache
    bad = []
    for repo in sorted(set(repos) - {own_repo}):
        try:
            sub, live = refresh(GitHub(repo, token, getter), (kept.get(repo) or {}).get("cache"), now)
            out["repos"][repo] = {"cache": sub, "live": live}
        except Exception as e:  # noqa: BLE001
            bad.append(f"{repo} ({type(e).__name__})")
    if bad:
        out.update(status="blind", reason="can't read " + ", ".join(bad))
    used = others_used(out, month)
    log(f"[budget] other repos: {used} min this month ({out['status']}{': ' + out['reason'] if out['reason'] else ''})")
    cache["others"] = out
    return cache


def other_repos_allowance() -> int:
    """Minutes a month assumed for the other repos when they aren't counted (env override, else the default)."""
    raw = os.environ.get(OTHER_REPOS_ALLOWANCE_ENV, "").strip()
    try:
        return max(0, int(float(raw))) if raw else OTHER_REPOS_ALLOWANCE
    except ValueError:
        return OTHER_REPOS_ALLOWANCE


def others_estimate(allowance: float, now: datetime) -> tuple[int, float]:
    """(assumed used so far, assumed still to come) this month: ``allowance`` spread evenly over the calendar month."""
    ms = datetime.combine(month_start(now.date()), datetime.min.time(), UTC)
    nxt = datetime.combine(month_end(now.date()) + timedelta(days=1), datetime.min.time(), UTC)
    frac = min(max((now - ms).total_seconds() / (nxt - ms).total_seconds(), 0.0), 1.0)
    used = round(allowance * frac)
    return used, round(max(allowance - used, 0.0), 1)


def others_used(others: dict | None, month: str) -> int:
    """Minutes the other repos billed this month (completed jobs + live elapsed)."""
    total = 0
    for v in ((others or {}).get("repos") or {}).values():
        total += sum(j["minutes"] for j in _iter_jobs(v.get("cache") or {}, v.get("live") or {}, month))
    return total


def others_by_repo(others: dict | None, month: str) -> dict[str, int]:
    return {r: sum(j["minutes"] for j in _iter_jobs(v.get("cache") or {}, v.get("live") or {}, month))
            for r, v in sorted(((others or {}).get("repos") or {}).items())}


def others_pace(used_other: float, now: datetime) -> float:
    """Expected further minutes from the other repos this month: their month-to-date pace per calendar day
    (at least one day elapsed) times the calendar days left, including the rest of today."""
    ms = datetime.combine(month_start(now.date()), datetime.min.time(), UTC)
    nxt = datetime.combine(month_end(now.date()) + timedelta(days=1), datetime.min.time(), UTC)
    elapsed = max((now - ms).total_seconds() / 86400.0, 1.0)
    left = max((nxt - now).total_seconds() / 86400.0, 0.0)
    return used_other / elapsed * left


# ====================================================================== profile + projection
def _iter_jobs(cache: dict, live: dict, month: str):
    for rid, run in list(cache.get("runs", {}).items()) + list((live or {}).items()):
        for name, cls, minutes, completed, skipped in run["jobs"]:
            if not completed or not completed.startswith(month):
                continue
            yield {"run": rid, "wf": run.get("wf"), "ev": run.get("ev"), "name": name, "cls": cls,
                   "minutes": minutes, "completed": completed, "skipped": bool(skipped)}


def is_routine(j: dict) -> bool:
    """A job of the daily schedule: a cron run, or a non-practice dispatch of a scheduled class. Since 2026-11-08 the
    trading, lab and monitor runs are started on time by workflow_dispatch (cloud dispatcher, Mac fallback) while
    GitHub's crons fire hours late as 1-minute no-ops; counting only `schedule` runs left most of the essential cost
    out of the profile (2026-11-18: ~10 min a weekday under-projected). Practice dispatches are class `manual`."""
    return j["ev"] == "schedule" or (j["ev"] == "workflow_dispatch" and j["cls"] in PROFILE_CLASSES)


def window_start(today: date, n: int | None = None) -> date:
    """The first day of the profile window: the ``PROFILE_WINDOW`` weekdays before ``today``."""
    n = PROFILE_WINDOW if n is None else n
    d, k = today, 0
    while k < n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


def build_profile(jobs: list[dict], today: date, prior: dict | None) -> tuple[dict[str, dict[str, Any]], dict]:
    """Per class: routine jobs (``is_routine``) per weekday and average billed minutes per (non-skipped) job.

    Also returns stats: measured weekdays and the coefficient of variation of daily routine totals."""
    prior = prior or DEFAULT_PROFILE
    since = str(window_start(today))       # the recent shape only: a schedule change shows within a week
    sched = [j for j in jobs if is_routine(j) and since <= j["completed"][:10] < str(today)]
    normal = [j for j in sched if not is_month_edge(date.fromisoformat(j["completed"][:10]))]
    days = sorted({j["completed"][:10] for j in normal})
    wd = weekdays_between(date.fromisoformat(days[0]), date.fromisoformat(days[-1])) if days else 0
    out: dict[str, dict[str, Any]] = {}
    for cls in PROFILE_CLASSES:
        p = prior.get(cls) or DEFAULT_PROFILE[cls]
        mine = [j for j in normal if j["cls"] == cls and j["minutes"] > 0]   # a skipped / never-started job bills 0
        ran = [j["minutes"] for j in mine if not j["skipped"] and j["minutes"] > 0]
        if wd >= MIN_MEASURED_WEEKDAYS:
            per_day, src_n = len(mine) / wd, "measured"
        else:
            per_day, src_n = float(p["jobs_per_weekday"]), "prior"
        if len(ran) >= MIN_SAMPLES:
            avg, src_a = sum(ran) / len(ran), "measured"
        else:
            avg, src_a = float(p["avg_minutes"]), "prior"
        out[cls] = {"jobs_per_weekday": round(per_day, 3), "avg_minutes": round(avg, 3),
                    "source": src_n if src_n == src_a else f"{src_n} count / {src_a} minutes"}
    totals: dict[str, float] = {}
    for j in normal:
        d = date.fromisoformat(j["completed"][:10])
        if d.weekday() < 5 and j["cls"] in PROFILE_CLASSES:
            totals[str(d)] = totals.get(str(d), 0) + j["minutes"]
    vals = list(totals.values())
    cv = PRIOR_CV
    if len(vals) >= MIN_MEASURED_WEEKDAYS and sum(vals) > 0:
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1))
        cv = max(MIN_CV, sd / mu)
    return out, {"measured_weekdays": wd, "cv": round(cv, 3), "daily_totals": totals}


def daily_cost(profile: dict, policy: str) -> float:
    """Expected billed minutes per weekday under ``policy`` (green/surplus = full, amber, red = essential)."""
    total = 0.0
    for cls, p in profile.items():
        n, m = p["jobs_per_weekday"], p["avg_minutes"]
        if cls in ESSENTIAL or policy in (GREEN, SURPLUS):
            total += n * m
        elif policy == RED:
            total += n * SKIP_COST
        else:
            share = AMBER_SHARE[cls]
            total += n * (share * m + (1 - share) * SKIP_COST)
    return total


def edge_extras(d: date, policy: str) -> float:
    """Month-edge extra minutes on weekday ``d`` under ``policy``."""
    out = 0.0
    for when, day in (("first_session", first_weekdays(d, 1)[0]), ("last_session", last_weekday(d))):
        if d != day:
            continue
        for cls, mins in EXTRAS[when].items():
            if cls in ESSENTIAL or policy in (GREEN, SURPLUS) or (policy == AMBER and decide(cls, AMBER, d)[0]):
                out += mins
    return out


def extras_ahead(today: date, policy: str) -> float:
    """Month-edge extra minutes still ahead this month (after today) under ``policy``."""
    return sum(edge_extras(d, policy) for d in weekday_list(today + timedelta(days=1), month_end(today)))


def reserve_for(days_left: float, essential_daily: float, cv: float = PRIOR_CV) -> float:
    """Hard floor kept for essential jobs: the owner's rule (days x essential x 1.3 + 30), or, if larger,
    the expected essential cost + SURPLUS_Z sigma of its day-to-day variation + one hung job."""
    days_left = max(days_left, 0.0)
    owner = days_left * essential_daily * RESERVE_SAFETY + RESERVE_PAD
    stat = days_left * essential_daily + SURPLUS_Z * cv * essential_daily * math.sqrt(days_left) + STUCK_MINUTES
    return max(owner, stat)


def safety_margin(days_left: float, daily_full: float, cv: float) -> float:
    """Minutes kept between the surplus target and the cap: SURPLUS_Z sigma of the rest of the month's
    scheduled cost (independent days) plus one hung job billing its timeout."""
    return SURPLUS_Z * cv * daily_full * math.sqrt(max(days_left, 0.0)) + STUCK_MINUTES


def spendable_minutes(used: float, p_full: float, p_ess: float, reserve: float, days_left: float,
                      daily_full: float, cv: float) -> float:
    """Spare minutes optional jobs may spend over the rest of the month (never the reserve)."""
    return max(0.0, min(TARGET - p_full,
                        CAP - safety_margin(days_left, daily_full, cv) - p_full,
                        CAP - used - reserve - (p_full - p_ess)))


def summarize(cache: dict, live: dict, now: datetime, override: str | None = None,
              sim_n: int = 0) -> dict[str, Any]:
    today = now.date()
    month = _month_key(today)
    jobs = list(_iter_jobs(cache, live, month))
    own_used = sum(j["minutes"] for j in jobs)
    others = cache.get("others") if isinstance(cache.get("others"), dict) else None
    if others and others.get("status") == "estimated":     # no token: an assumed share, spread over the month
        other_used, other_future = others_estimate(others.get("allowance", other_repos_allowance()), now)
    else:
        other_used = others_used(others, month) if others else 0
        other_future = round(others_pace(other_used, now), 1) if others else 0.0
    used = own_used + other_used               # the account's minutes: every private repo shares the 2,000
    optional_used = sum(j["minutes"] for j in jobs if j["cls"] in SURPLUS_CLASSES)
    surplus_today = sum(j["minutes"] for j in jobs if j["cls"] in SURPLUS_CLASSES and j["completed"][:10] == str(today))
    manual_today = sum(j["minutes"] for j in jobs if j["cls"] == "manual" and j["completed"][:10] == str(today))
    research_today = sum(j["minutes"] for j in jobs if j["cls"] == "research" and j["completed"][:10] == str(today))
    releases_today = len({j["run"] for j in jobs if j["cls"] == "release" and j["name"] == RELEASE_LEADER
                          and j["minutes"] >= 2 and j["completed"][:10] == str(today)})
    by_cls: dict[str, int] = {}
    by_wf: dict[str, int] = {}
    for j in jobs:
        by_cls[j["cls"]] = by_cls.get(j["cls"], 0) + j["minutes"]
        by_wf[j["wf"] or "?"] = by_wf.get(j["wf"] or "?", 0) + j["minutes"]
    prior = ((cache.get("last_month") or {}).get("profile")) or DEFAULT_PROFILE
    profile, stats = build_profile(jobs, today, prior)
    measured = stats["measured_weekdays"] >= MIN_MEASURED_WEEKDAYS
    future = weekdays_between(today + timedelta(days=1), month_end(today))
    today_sched = sum(j["minutes"] for j in jobs if is_routine(j) and j["completed"][:10] == str(today))
    proj, daily, rest = {}, {}, {}
    for pol, label in ((GREEN, "full"), (AMBER, "amber"), (RED, "essential")):
        d = daily_cost(profile, pol)
        rest[label] = max(0.0, d - today_sched) if today.weekday() < 5 else 0.0
        daily[label] = round(d, 1)
        proj[label] = round(used + rest[label] + future * d + extras_ahead(today, pol) + other_future, 1)
    proj["scheduled"] = round(proj["full"] - optional_used, 1)
    ess = daily_cost(profile, RED)
    today_share = (rest["essential"] / ess) if ess else 0.0
    days_left = future + today_share
    reserve = reserve_for(days_left, ess, stats["cv"])
    headroom = CAP - used - reserve
    tier, why = compute_tier(used, reserve, proj["full"], proj["scheduled"], measured)
    if others is not None and others.get("status") == "blind" and tier in (SURPLUS, GREEN):
        tier, why = AMBER, f"blind to the other repos ({others.get('reason')}); {why}"
    if cache.get("visibility") == "public":
        # only a positive "public" from the API: the repo's own GitHub-hosted minutes are free and don't count
        # toward the account's 2,000 (Jeff made it public 2026-12-22). Unknown or private: the capped rules above.
        tier, why = SURPLUS, "public repository: GitHub-hosted Actions minutes are free (no monthly cap)"
    eff = override or tier
    spendable = spendable_minutes(used, proj["full"], proj["essential"], reserve, days_left, daily["full"],
                                  stats["cv"])
    surplus_days = future + (1 if today.weekday() < 5 else 0)
    warnings = []
    if others is not None and others.get("status") == "blind":
        warnings.append(f"account-wide minutes unseen: {others.get('reason')}; check the {ACCOUNT_TOKEN_ENV} secret")
    if proj["essential"] > CAP:
        warnings.append(f"essential jobs alone project to {proj['essential']:.0f} > {CAP}: the guard can't prevent "
                        "a block this month; cut a schedule (fewer slots or runs)")
    skipped = [{"day": j["completed"][:10], "workflow": j["wf"], "job": j["name"], "class": j["cls"]}
               for j in jobs if j["skipped"]]
    out = {"month": month, "as_of": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "cap": CAP, "target": TARGET,
           "used": used, "used_own": own_used, "used_other_repos": other_used,
           "other_repos": {"status": (others or {}).get("status", "not checked"),
                           "reason": (others or {}).get("reason", ""),
                           "by_repo": others_by_repo(others, month), "projected_more": other_future},
           "optional_used": optional_used, "surplus_used_today": surplus_today,
           "releases_today": releases_today, "manual_today": manual_today, "research_today": research_today,
           "days_left": round(days_left, 2),
           "pct_used": round(100.0 * used / CAP, 1),
           "remaining": CAP - used,
           "used_by_class": dict(sorted(by_cls.items())), "used_by_workflow": dict(sorted(by_wf.items())),
           "profile": profile, "profile_stats": {k: v for k, v in stats.items() if k != "daily_totals"},
           "daily": daily, "remaining_weekdays": future, "projected": proj,
           "reserve": round(reserve, 1), "headroom": round(headroom, 1),
           "surplus": {"spendable": round(spendable, 1), "per_day": round(spendable / max(1, surplus_days), 1)},
           "tier_computed": tier, "tier_reason": why, "override": override, "tier": eff,
           "thresholds": {"amber_projected": AMBER_PROJECTED, "surplus_below": SURPLUS_BELOW, "target": TARGET,
                          "red_used": RED_USED, "reserve": f"days x essential x {RESERVE_SAFETY} + {RESERVE_PAD}"},
           "skipped_jobs": skipped, "warnings": warnings}
    if sim_n:
        out["odds"] = simulate(used + other_future, optional_used, now, profile, stats["cv"], measured, today_sched,
                               n=sim_n)
    return out


# ====================================================================== simulation
def simulate(used: float, optional_used: float, now: datetime, profile: dict, cv: float, measured: bool,
             today_sched: float = 0.0, n: int = SIM_N, seed: int = 20261101) -> dict[str, Any]:
    """Monte Carlo of the month-end total under the guard's own rules, applied day by day."""
    today = now.date()
    days = weekday_list(today, month_end(today))
    if not days:
        return {"p_cap": 1.0 if used >= CAP else 0.0, "n": n, "p50": used, "p99": used, "max": used}
    d_full, d_ess = daily_cost(profile, GREEN), daily_cost(profile, RED)
    ess_core = sum(p["jobs_per_weekday"] * p["avg_minutes"] for c, p in profile.items() if c in ESSENTIAL)
    guarded = {c: (p["jobs_per_weekday"], p["avg_minutes"]) for c, p in profile.items() if c in SCHEDULED_GUARDED}
    frac0 = (max(0.0, d_full - today_sched) / d_full) if (days[0] == today and d_full) else 1.0
    fracs = [frac0 if d == today else 1.0 for d in days]
    nk = len(days)
    # per day k: weekdays after it, extras on/after it per policy, AMBER run decisions per class
    after = [nk - k - 1 for k in range(nk)]
    ex_on = {pol: [edge_extras(d, pol) for d in days] for pol in (GREEN, AMBER, RED)}
    ex_from = {pol: [sum(v[k:]) for k in range(nk)] for pol, v in ex_on.items()}
    amber_runs = [{c: decide(c, AMBER, d)[0] for c in guarded} for d in days]
    rng = random.Random(seed)
    totals = []
    for _ in range(n):
        u, opt = float(used), float(optional_used)
        for k in range(nk):
            f, left = fracs[k], after[k]
            p_full = u + f * d_full + left * d_full + ex_from[GREEN][k]
            p_ess = u + f * d_ess + left * d_ess + ex_from[RED][k]
            reserve = reserve_for(f + left, d_ess, cv)
            tier, _ = compute_tier(u, reserve, p_full, p_full - opt, measured)
            g = 0.0
            for c, (cnt, avg) in guarded.items():
                runs = tier in (GREEN, SURPLUS) or (tier == AMBER and amber_runs[k][c])
                g += cnt * (avg if runs else SKIP_COST)
            pol = GREEN if tier == SURPLUS else tier
            noise = max(0.3, rng.gauss(1.0, cv))
            cost = (ess_core + g) * f * noise + ex_on[pol][k]
            if rng.random() < P_STUCK * f:
                cost += STUCK_MINUTES
            if tier == SURPLUS:
                spend = spendable_minutes(u, p_full, p_ess, reserve, f + left, d_full, cv) / (left + 1)
                spend = spend / OVERRUN * rng.uniform(0.6, OVERRUN)   # charged at the worst case
                cost += spend
                opt += spend
            u += cost
        totals.append(u)
    totals.sort()
    hit = sum(1 for t in totals if t >= CAP)
    return {"n": n, "p_cap": hit / n, "p50": round(totals[n // 2], 1), "p99": round(totals[int(n * 0.99)], 1),
            "p999": round(totals[min(n - 1, int(n * 0.999))], 1), "max": round(totals[-1], 1), "cv": cv,
            "p_stuck_per_day": P_STUCK, "stuck_minutes": STUCK_MINUTES}


# ====================================================================== surplus ("use it") jobs
def load_tasks(path: Path | str | None = None) -> list[dict[str, Any]]:
    import yaml  # the surplus planner runs after pip install; the guard itself never needs this

    doc = yaml.safe_load(Path(path or REPO_ROOT / "config" / "budget.yml").read_text())
    if doc.get("version") != 1:
        raise ValueError("config/budget.yml: version must be 1")
    tasks = []
    for name, t in (doc.get("optional_jobs") or {}).items():
        if t.get("cadence") not in ("daily", "weekly"):
            raise ValueError(f"{name}: cadence must be daily | weekly")
        if t.get("window") not in ("intraday", "after_close"):
            raise ValueError(f"{name}: window must be intraday | after_close")
        tasks.append({"name": name, "priority": int(t["priority"]), "enabled": bool(t.get("enabled", True)),
                      "workflow": t.get("workflow", "optional.yml"), "window": t["window"], "cadence": t["cadence"],
                      "cost_minutes": float(t.get("cost_minutes", 0)),
                      "cost_per_slot": float(t.get("cost_per_slot", 0)),
                      "what": t.get("what", "")})
    return sorted(tasks, key=lambda x: x["priority"])


def task_cost(task: dict, n_slots: int) -> float:
    return task["cost_minutes"] + task["cost_per_slot"] * n_slots


def read_dispatched(root: Path | str | None, month: str) -> list[dict]:
    if not root:
        return []
    d = Path(root) / DISPATCH_DIR
    out = []
    for p in sorted(d.glob(f"{month}-*.json")) if d.exists() else []:
        try:
            out.append(json.loads(p.read_text()))
        except ValueError:
            continue
    return out


def plan_surplus(summary: dict, tasks: list[dict], dispatched: list[dict], now: datetime, window: str,
                 n_slots: int) -> tuple[list[dict], str]:
    """Optional jobs to dispatch now (priority order, cadence, today's share of the spare minutes)."""
    if summary["tier"] != SURPLUS:
        return [], f"tier {summary['tier']}: no optional jobs"
    today = now.astimezone(NY).date()
    iso = today.isocalendar()[:2]
    # today's share minus what the planner dispatched today AND the research jobs' measured minutes today (2026-11-18:
    # research-run.yml is dispatched by the research agent, never recorded in ops/dispatched/, so it wasn't counted)
    allowance = summary["surplus"]["per_day"] - sum(x.get("cost", 0) for x in dispatched
                                                    if x.get("day") == str(today)) - summary.get("research_today", 0)
    picks = []
    for t in tasks:
        if not t["enabled"] or t["window"] != window:
            continue
        if t["name"] == RESEARCH_TASK:      # dispatched by the research agent (with a prereg), never by the planner
            continue
        mine = [x for x in dispatched if x.get("task") == t["name"]]
        if t["cadence"] == "daily" and any(x.get("day") == str(today) for x in mine):
            continue
        if t["cadence"] == "weekly" and any(date.fromisoformat(x["day"]).isocalendar()[:2] == iso for x in mine):
            continue
        c = task_cost(t, n_slots)
        if c * OVERRUN > allowance:          # charged at the worst case (the jobs time out at 1.6x)
            continue
        picks.append({**t, "cost": c})
        allowance -= c * OVERRUN
    return picks, f"surplus: {summary['surplus']['per_day']:.0f} min/day spare; {len(picks)} job(s) fit"


def gh_dispatch(workflow: str, task: str, cost: float, ref: str) -> bool:
    """`gh workflow run` with the job's GITHUB_TOKEN (needs `actions: write`)."""
    cmd = ["gh", "workflow", "run", workflow, "--ref", ref, "-f", f"task={task}", "-f", f"cost={cost:.0f}"]
    env = {**os.environ, "GH_TOKEN": os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")}
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print(f"[budget] dispatch {task} failed: {r.stderr.strip()[:300]}")
    return r.returncode == 0


def record_dispatch(root: Path | str, task: dict, now: datetime, ok: bool) -> Path:
    today = now.astimezone(NY).date()
    p = Path(root) / DISPATCH_DIR / f"{today}-{task['name']}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"day": str(today), "task": task["name"], "cost": task["cost"], "window": task["window"],
                             "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "ok": ok}, indent=1) + "\n")
    return p


def trading_slot_count(path: Path | str | None = None) -> int:
    import yaml

    doc = yaml.safe_load(Path(path or REPO_ROOT / "config" / "paper_slots.yml").read_text())
    return sum(1 for s in (doc.get("slots") or {}).values() if s.get("role") != "daylab")


# ====================================================================== words
SKIP_WORDS = {"selftest": "self-test", "virtual": "virtual forward test", "prewarm": "data prewarm",
              "release": "release test", "optional": "optional job", "research": "research job",
              "manual": "manual job"}


def plain_english(s: dict | None, dispatched: list[dict] | None = None) -> list[str]:
    """A short paragraph for the weekly digest."""
    if not s:
        return ["GitHub Actions minutes: no budget data yet (the first daily refresh hasn't run)."]
    word = {SURPLUS: "🟢 green with spare minutes (extra checks are being run)",
            GREEN: "🟢 green (everything runs)", AMBER: "🟡 amber (some extra jobs run less often)",
            RED: "🔴 red (only trading and monitoring run)"}[s["tier"]]
    p = s["projected"]
    L = [f"GitHub Actions minutes this month ({s['month']}): **{s['used']:,} of {s['cap']:,} "
         f"({100.0 * s['used'] / s['cap']:.0f}%) used**, on course "
         f"for about **{p['full']:,.0f}** by month-end. Budget level: {word}."]
    odds = s.get("odds")
    if odds:
        pc = odds["p_cap"]
        L.append(f"Chance of hitting the free limit this month: {'under 0.01%' if pc < 1e-4 else f'{pc:.2%}'} "
                 f"(a {s['reserve']:,.0f}-minute reserve is held back for trading and monitoring).")
    if s.get("override"):
        L.append(f"The level is forced to {s['override']} by the BUDGET_OVERRIDE setting "
                 f"(it would be {s['tier_computed']}).")
    skipped = s.get("skipped_jobs") or []
    n = len(skipped)
    if n:
        counts: dict[str, int] = {}
        for j in skipped:
            c = j.get("class") if isinstance(j, dict) else None
            counts[c or "other"] = counts.get(c or "other", 0) + 1
        what = ", ".join(f"{k} {SKIP_WORDS.get(c, (c or 'other') + ' job')} run{'s' * (k != 1)}"
                         for c, k in sorted(counts.items(), key=lambda x: (-x[1], str(x[0]))))
        L.append(f"To stay under the free limit, {n} non-essential job run(s) were skipped this month "
                 f"({what}). Trading and monitoring were never skipped.")
    else:
        L.append("No jobs have been skipped this month.")
    if dispatched:
        names = sorted({d["task"] for d in dispatched})
        L.append(f"Spare minutes were used for {len(dispatched)} extra job run(s): {', '.join(names)}.")
    for w in s.get("warnings") or []:
        L.append(f"Note: {w}.")
    return L


# ====================================================================== CLI
def _now(arg: str | None) -> datetime:
    return datetime.fromisoformat(arg.replace("Z", "+00:00")).astimezone(UTC) if arg else datetime.now(UTC)


def load_local(root: str | Path | None) -> dict | None:
    if not root:
        return None
    p = Path(root) / CACHE_PATH
    try:
        return valid_cache(json.loads(p.read_text())) if p.exists() else None
    except ValueError:                       # incl. UnicodeDecodeError
        return None


def save_local(root: str | Path, cache: dict) -> Path:
    p = Path(root) / CACHE_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, sort_keys=True, separators=(",", ":")) + "\n")
    tmp.replace(p)
    return p


def _api(args) -> GitHub:
    repo = args.repo or os.environ.get("GITHUB_REPOSITORY") or "jeffalopez/alpha-bot"
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if getattr(args, "token_stdin", False):          # local use: `gh auth token | ... --token-stdin`
        tok = sys.stdin.readline().strip() or tok
    return GitHub(repo, tok)


def task_enabled(config_text: str, task: str) -> bool:
    """`enabled:` of one optional_jobs entry of config/budget.yml, read with the standard library only (the guard
    runs before any pip install). Missing task -> False; a task without `enabled:` -> True (load_tasks' default)."""
    inside, found, enabled = False, False, True
    for line in config_text.splitlines():
        body = line.split("#", 1)[0].rstrip()
        if not body.strip():
            continue
        indent = len(body) - len(body.lstrip())
        if indent == 2 and body.strip().endswith(":"):
            inside = body.strip()[:-1] == task
            found = found or inside
            continue
        if indent <= 2:
            inside = False
            continue
        if inside and body.strip().startswith("enabled:"):
            enabled = body.split(":", 1)[1].strip().lower() in ("true", "yes", "on", "1")
    return found and enabled


def run_check(job: str, api: GitHub | None, now: datetime, override_raw: str | None, cache: dict | None = None,
              cost: float | None = None, log: Callable[[str], None] = print,
              config_text: str | None = None, catch_up: bool = False, force: bool = False) -> dict[str, Any]:
    """The guard. Never raises for API trouble: falls back to the cached tier, then GREEN (research: refused).

    ``config_text`` (research only): config/budget.yml as on the default branch; the research job runs only
    while its `research_run` entry there is enabled (the main session's switch, not the research branch's)."""
    override = parse_override(override_raw)
    today_et = now.astimezone(NY).date()
    if job == "research" and not task_enabled(config_text or "", RESEARCH_TASK):
        return {"job": job, "run": False, "tier": override or "n/a", "source": "config",
                "reason": f"{RESEARCH_TASK} is disabled (or missing) in config/budget.yml on the default branch",
                "requests": 0, "seconds": 0}
    if job in ESSENTIAL:                     # no API call at all: nothing can skip an essential job
        _, why = decide(job, override or GREEN, today_et)
        return {"job": job, "run": True, "tier": override or "n/a", "reason": why, "source": "essential",
                "requests": 0, "seconds": 0}
    summary, source, headroom, left_today, releases_today = None, "api", None, None, None
    manual_today, days_left = None, None
    if job == "release" and cost is None:
        cost = RELEASE_COST
    t0 = time.monotonic()
    try:
        if api is None:
            raise RuntimeError("no API client")
        if cache is None:
            cache = api.read_cache()
        cache2, live = refresh(api, cache, now, log=log)
        cache2 = refresh_others(cache2, now, api.repo, getter=api._getter, log=log)
        summary = summarize(cache2, live, now, override)
        tier, headroom = summary["tier"], summary["headroom"]
        left_today = summary["surplus"]["per_day"] - summary.get("surplus_used_today", 0)
        releases_today = summary.get("releases_today")
        manual_today, days_left = summary.get("manual_today"), summary.get("days_left")
        if cost is None and job in summary["profile"]:
            cost = summary["profile"][job]["avg_minutes"]
    except Exception as e:  # noqa: BLE001 - the guard must never fail its job
        cached = roll_month(cache, now).get("summary") if cache else None
        if cached and cached.get("month") == _month_key(now.date()):
            tier, source = override or cached.get("tier", GREEN), f"cached summary ({type(e).__name__}: {e})"
            headroom = cached.get("headroom")
        else:
            tier, source = override or GREEN, f"fallback green ({type(e).__name__}: {e})"
        log(f"::warning::budget guard: API unavailable, using {source}")
        if job == "research":
            headroom = None                  # research is pure surplus: never on a stale or guessed budget
    if override and job not in SURPLUS_CLASSES:
        headroom = None                      # a forced tier is obeyed as is (the reserve still binds surplus jobs)
    holds: list[str] | None = None
    if job == "selftest":
        try:
            if api is None:
                raise RuntimeError("no API client")
            holds = api.selftest_holds()
        except Exception as e:  # noqa: BLE001 - can't see the flags: run the self-test (never leave a hold stuck)
            holds = [f"unknown ({type(e).__name__})"]
            log(f"::warning::budget guard: could not read the DEGRADE flags ({e}); running the self-test")
    run, why = decide(job, tier, today_et, headroom, cost, left_today if job == "research" else None,
                      selftest_hold=bool(holds), releases_today=releases_today, catch_up=catch_up,
                      manual_today=manual_today, days_left=days_left, force=force)
    out = {"job": job, "run": run, "tier": tier, "reason": why, "source": source,
           "seconds": round(time.monotonic() - t0, 2), "requests": api.requests if api else 0}
    if holds is not None:
        out["selftest_holds"] = holds
    if summary:
        out.update(used=summary["used"], projected=summary["projected"]["full"], reserve=summary["reserve"],
                   headroom=summary["headroom"])
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "report", "refresh", "surplus"):
        sp = sub.add_parser(name)
        sp.add_argument("--repo", default=None)
        sp.add_argument("--now", default=None, help="ISO time (tests / what-if)")
        sp.add_argument("--root", default=None, help="paper-reports checkout (ops/budget.json)")
        sp.add_argument("--token-stdin", action="store_true", help="read the API token from stdin")
        if name == "check":
            sp.add_argument("--job", required=True, choices=list(ESSENTIAL + GUARDED))
            sp.add_argument("--cost", type=float, default=None, help="expected minutes (optional jobs)")
            sp.add_argument("--github-output", action="store_true", help="append run=/tier= to $GITHUB_OUTPUT")
            sp.add_argument("--config", default=None,
                            help="config/budget.yml to read the research_run switch from (default branch copy)")
        if name == "report":
            sp.add_argument("--json", action="store_true")
            sp.add_argument("--full", action="store_true", help="rescan the whole month (ignore the cache window)")
        if name == "surplus":
            sp.add_argument("--window", required=True, choices=["intraday", "after_close"])
            sp.add_argument("--dispatch", action="store_true", help="actually run `gh workflow run`")
            sp.add_argument("--ref", default=os.environ.get("GITHUB_REF_NAME") or "main")
            sp.add_argument("--config", default=None)
    a = p.parse_args(argv)
    now = _now(a.now)
    override_raw = os.environ.get("BUDGET_OVERRIDE")
    api = _api(a)
    if a.cmd == "check":
        cfg = None
        if a.job == "research":
            try:
                cfg = Path(a.config or REPO_ROOT / "config" / "budget.yml").read_text()
            except OSError:
                cfg = ""
        catch_up = a.job == "release" and release_catch_up(os.environ.get("GITHUB_EVENT_NAME"))
        force = a.job == "manual" and os.environ.get("BUDGET_FORCE", "").strip().lower() == "true"
        if (a.job == "release" and (override_raw or "").strip().lower() == RELEASE_FORCE
                and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"):
            force, override_raw = True, None     # a dispatched release only; schedule/push runs keep every guard
        res = run_check(a.job, api, now, override_raw, cache=load_local(a.root), cost=a.cost, config_text=cfg,
                        catch_up=catch_up, force=force)
        line = (f"[budget] job={res['job']} run={str(res['run']).lower()} tier={res['tier']} "
                f"used={res.get('used', '?')} projected={res.get('projected', '?')} reserve={res.get('reserve', '?')} "
                f"({res['reason']}; {res.get('requests', 0)} requests, {res.get('seconds', 0)}s; {res['source']})")
        print(line)
        if not res["run"]:
            print(f"::notice title=Budget guard::skipping {res['job']}: {res['reason']} "
                  f"(used {res.get('used', '?')} of {CAP} min)")
        if a.github_output and os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"run={str(res['run']).lower()}\ntier={res['tier']}\n")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
                f.write(line + "\n")
        return 0
    cache = load_local(a.root)
    if a.cmd == "surplus":
        s = (cache or {}).get("summary")
        fresh = s and s.get("month") == _month_key(now.date()) and \
            (now - (_ts(s.get("as_of")) or now - timedelta(days=1))) < timedelta(minutes=30)
        if not fresh:
            if cache is None:
                cache = api.read_cache()
            cache, live = refresh(api, cache, now, log=lambda m: print(m, file=sys.stderr))
            cache = refresh_others(cache, now, api.repo, log=lambda m: print(m, file=sys.stderr))
            s = summarize(cache, live, now, parse_override(override_raw))
        tasks = load_tasks(a.config)
        disp = read_dispatched(a.root, s["month"])
        picks, why = plan_surplus(s, tasks, disp, now, a.window, trading_slot_count())
        print(f"[budget] {why}")
        for t in picks:
            ok = gh_dispatch(t["workflow"], t["name"], t["cost"], a.ref) if a.dispatch else False
            if a.dispatch and a.root:
                record_dispatch(a.root, t, now, ok)
            print(f"[budget]   {'dispatched' if ok else 'would dispatch'} {t['name']} (~{t['cost']:.0f} min)")
        return 0
    if cache is None and a.cmd == "report":
        try:
            cache = api.read_cache()
        except Exception as e:  # noqa: BLE001
            print(f"[budget] no cache ({type(e).__name__}: {e}); full scan")
    cache, live = refresh(api, cache, now, full=(a.cmd == "refresh" or getattr(a, "full", False)),
                          log=lambda m: print(m, file=sys.stderr))
    cache = refresh_others(cache, now, api.repo, log=lambda m: print(m, file=sys.stderr))
    s = summarize(cache, live, now, parse_override(override_raw), sim_n=SIM_N)
    if a.cmd == "refresh":
        if not a.root:
            p.error("refresh needs --root")
        cache["summary"] = s
        path = save_local(a.root, cache)
        print(f"[budget] wrote {path}: tier={s['tier']} used={s['used']} projected={s['projected']} "
              f"reserve={s['reserve']} P(cap)={s['odds']['p_cap']:.4%}")
        return 0
    if a.json:
        print(json.dumps(s, indent=2))
        return 0
    print(f"[budget] {s['month']} as of {s['as_of']}: used {s['used']} / {CAP} min "
          f"(by class {s['used_by_class']}; by workflow {s['used_by_workflow']})")
    print(f"[budget] daily cost full/amber/essential = {s['daily']} over {s['remaining_weekdays']} more weekdays")
    print(f"[budget] projected month-end {s['projected']}; reserve {s['reserve']}, headroom {s['headroom']}, "
          f"surplus {s['surplus']}")
    print(f"[budget] tier {s['tier']} ({s['tier_reason']})" + (f" OVERRIDE {s['override']}" if s["override"] else ""))
    o = s["odds"]
    print(f"[budget] simulation n={o['n']}: P(month-end >= {CAP}) = {o['p_cap']:.4%}; p50 {o['p50']}, p99 {o['p99']}, "
          f"p99.9 {o['p999']}, max {o['max']} (cv {o['cv']})")
    for cls, pr in s["profile"].items():
        print(f"[budget]   {cls:9s} {pr['jobs_per_weekday']:6.2f} jobs/weekday x {pr['avg_minutes']:5.2f} min "
              f"({pr['source']})")
    for w in s["warnings"]:
        print(f"[budget] WARNING {w}")
    print(f"[budget] {api.requests} API requests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
