"""Cloud dispatcher: the Mac fallback's dispatch-first check, runnable from an Anthropic cloud routine.

    python -m alpha_bot.ops.cloud_dispatch --phase morning|postopen|afternoon|close|evening|release|prewarm|auto
                                           [--dry-run] [--as-of ISO] [--repo owner/name] [--reports DIR]
    python -m alpha_bot.ops.cloud_dispatch --check-token      # can this token dispatch? (nothing runs)

Why: GitHub's ``schedule`` event is best effort; on 2026-11-02/03 this repo's crons came 7-8 h late (the 12:50 and
14:45 UTC trading runs never started in time, the 07:15 UTC release ran at 15:04). The Mac's launchd ``fallback
dispatch`` rescued both days; this module runs the same check from a fresh clone of ``main`` with only ``GH_TOKEN``
(or ``GITHUB_TOKEN``) set: no Mac, no ``gh`` CLI, no Alpaca keys, no persistent disk. The Mac becomes a second backup.

What it does (one start, a few seconds, prints ONE summary line):

1. Token from ``GH_TOKEN`` / ``GITHUB_TOKEN`` (never logged or printed). None: nothing dispatched, exit 1.
2. Session: weekday minus NYSE full-day holidays (``monitor.records.NYSE_HOLIDAYS``; open 09:30, close 16:00 ET,
   13:00 on the known early-close days). No Alpaca calendar here: a missed holiday only costs a dispatched run that
   the engines turn into a no-op (they check the broker calendar themselves).
3. Window: the phase's ``fallback.dispatch_window`` (the same ET windows as the Mac); ``release``: 08:00-12:15 UTC
   on weekdays (the 07:15 UTC cron + 45 min, finished well before the 12:50 UTC trading run). Outside: exit 0.
4. State: the ``paper-reports`` branch (tarball via the contents API) into a temp dir; ``ops/DISPATCH_DISABLE`` on
   that branch (or env ``ALPHA_BOT_DISPATCH_DISABLE=1``) turns this dispatcher off.
5. Detection and dispatch: ``fallback.dispatch_phase``, the Mac's own code (same plan, same evidence functions, same
   inputs: execute=true, ref=last-green; essential runs, never budget-skipped). Idempotency is stateless:
   ``fallback.github_runs_gate`` looks at the workflow's runs on GitHub and skips when a non-practice
   ``workflow_dispatch`` run (any status) or a queued/in-progress ``schedule`` run was created since the phase's
   cron, so cloud + Mac + a late cron never double-dispatch. If GitHub can't be read: NOT dispatched (fail safe: an
   API outage never becomes a dispatch storm; the Mac's local run is still behind it). A duplicate run would be
   harmless anyway (client order ids are deterministic; the engines skip ids already at the broker), only wasteful.
6. ``release``: dispatch release.yml only if no scheduled/dispatched release run exists since 07:00 UTC today, main
   is not already ``last-green``, and the budget guard (``budget.decide("release", ..., catch_up=True)`` on the
   cached tier in ``ops/budget.json``) allows it: RED or the reserve floor means no release today (trading keeps
   the current last-green). The dispatched run re-checks the guard itself.
7. ``prewarm`` (2026-11-18; also run by every ``release`` start, so the night routine needs no new schedule): on a
   session whose day of month is 27-31 or 1-4, in 01:00-05:30 ET, dispatch paper-trade.yml with prewarm=true
   (execute=false; the stock slots' dry run that fills the month-end input cache) unless a non-practice
   paper-trade dispatch exists since 00:00 ET or the cached budget tier refuses ``prewarm``. Replaces the 05:30
   UTC cron, which fired ~13:00 UTC on top of the morning run (same per-slot concurrency group).

Exit 0: handled (dispatched, nothing missing, outside the window, not a session, disabled, budget-skipped, dry run).
Exit 1: could not do its job (no token, paper-reports or the Actions API unreadable, a dispatch POST failed).
Never trades, never writes anything to the repo; the only write is the workflow_dispatch POST.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import os
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from alpha_bot.ops import fallback as fb

log = logging.getLogger("alpha_bot.cloud_dispatch")
NY = fb.NY
DEFAULT_REPO = "jeffalopez/alpha-bot"
REPORTS_BRANCH = "paper-reports"
DISABLE_FILE = "ops/DISPATCH_DISABLE"
DISABLE_ENV = "ALPHA_BOT_DISPATCH_DISABLE"
RELEASE_WF = "release.yml"
RELEASE_SINCE = time(7, 0)                       # UTC: a release run created from here on is today's
RELEASE_WINDOW = (time(8, 0), time(12, 15))      # UTC [from, until): cron 07:15 + 45 min .. 35 min before 12:50
PHASES = (*fb.PHASES, "release")
# Night prewarm of the stock slots' month-end inputs (paper-trade.yml `prewarm`, dispatched prewarm=true; 2026-11-18:
# its 05:30 UTC cron fired ~13:00 UTC, on top of the morning run in the same per-slot concurrency group). Started by
# the `release` routine (08:05 UTC = 03:05 EST / 04:05 EDT): no routine of its own. ET [from, until): after EDGAR's
# daily index (~22:00 ET) and early enough that the 30-min job ends before 06:00 ET, when the morning window opens
# (the job itself refuses to start in [06:00, 12:00) ET).
PREWARM_WF = "paper-trade.yml"
PREWARM_WINDOW = (time(1, 0), time(5, 30))
PREWARM_DAYS = frozenset((27, 28, 29, 30, 31, 1, 2, 3, 4))   # = the old cron's days: around the monthly rebalance
PREWARM_COST = 6.0                                           # 3 stock slots x ~2 min (the job re-checks the guard)
PREWARM_INPUTS = {"prewarm": "true", "execute": "false", "virtual": "false", "ref": fb.RELEASE_INPUT}
TOKEN_CHECK_REF = "alpha-bot-token-check/does-not-exist"


def env_token(env: dict[str, str] | None = None) -> str | None:
    env = os.environ if env is None else env
    tok = (env.get("GH_DISPATCH_TOKEN") or env.get("GH_TOKEN") or env.get("GITHUB_TOKEN") or "").strip()
    return tok or None


# ====================================================================== calendar without a broker
def _holidays() -> set[date]:
    try:
        from alpha_bot.monitor.records import NYSE_HOLIDAYS  # imports pandas; absent in a bare environment
        return set(NYSE_HOLIDAYS)
    except Exception:  # noqa: BLE001 - weekdays only: a holiday dispatch is an engine no-op
        log.warning("NYSE holiday list unavailable (pandas missing?): weekdays only")
        return set()


def _thanksgiving(y: int) -> date:
    d = date(y, 11, 1)
    return d + timedelta(days=(3 - d.weekday()) % 7 + 21)


def is_session(d: date, holidays: set[date]) -> bool:
    return d.weekday() < 5 and d not in holidays


def session_for(d: date, holidays: set[date]) -> fb.Session | None:
    if not is_session(d, holidays):
        return None
    early = d in (_thanksgiving(d.year) + timedelta(days=1), date(d.year, 12, 24), date(d.year, 7, 3))
    return fb.Session(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, time(13 if early else 16, 0), NY))


def prev_session(d: date, holidays: set[date]) -> date | None:
    for i in range(1, 15):
        if is_session(d - timedelta(days=i), holidays):
            return d - timedelta(days=i)
    return None


# ====================================================================== GitHub (stdlib only)
def _request(url: str, token: str, *, data: bytes | None = None, method: str = "GET") -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - fixed https://api.github.com URLs
        return int(r.status), r.read()


def fetch_branch(slug: str, branch: str, token: str, dest: Path,
                 get_bytes: Callable[[str, str], bytes] | None = None) -> Path:
    """Extract `branch` (tarball API) under `dest`; returns the checkout root. Raises on any failure."""
    url = f"https://api.github.com/repos/{slug}/tarball/{branch}"
    raw = get_bytes(url, token) if get_bytes else _request(url, token)[1]
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
        tf.extractall(dest, filter="data")
    roots = [p for p in dest.iterdir() if p.is_dir()]
    if len(roots) != 1:
        raise RuntimeError(f"unexpected tarball layout ({len(roots)} top-level dirs)")
    return roots[0]


def same_commit(slug: str, a: str, b: str, token: str,
                get: Callable[[str, str], dict] | None = None) -> bool | None:
    """Do refs `a` and `b` name the same commit? None: can't tell."""
    g = get or fb._github_get
    try:
        sa = g(f"https://api.github.com/repos/{slug}/commits/{a}", token).get("sha")
        sb = g(f"https://api.github.com/repos/{slug}/commits/{b}", token).get("sha")
    except Exception:  # noqa: BLE001
        return None
    return (sa == sb) if sa and sb else None


# ====================================================================== the dispatcher
@dataclass
class CloudDispatch:
    phase: str
    dry_run: bool = False
    now: datetime | None = None
    slug: str = DEFAULT_REPO
    token: str | None = None
    reports: Path | None = None                  # an existing paper-reports checkout (else: tarball API)
    cfg: object = None
    holidays: set[date] | None = None
    env: dict[str, str] = field(default_factory=dict)
    # injection points (tests): the GitHub API
    get: Callable[[str, str], dict] | None = None
    post: Callable[[str, str, dict], int] | None = None
    get_bytes: Callable[[str, str], bytes] | None = None
    dispatches: list[dict] = field(default_factory=list)

    def clock(self) -> datetime:
        return (self.now or datetime.now(UTC)).astimezone(NY)

    def run(self) -> tuple[int, str]:
        now = self.clock()
        head = f"cloud-dispatch {self.phase}{' [dry-run]' if self.dry_run else ''} {now:%Y-%m-%d %H:%M} ET"
        try:
            rc, msg = self._run(now)
        except Exception as e:  # noqa: BLE001 - one line, never a traceback storm; nothing was dispatched after it
            rc, msg = 1, f"error {type(e).__name__}: {str(e)[:160]}"
        return rc, f"{head}: {msg}"

    def _run(self, now: datetime) -> tuple[int, str]:
        if (self.env.get(DISABLE_ENV) or "").strip().lower() in ("1", "true", "yes", "on"):
            return 0, f"disabled ({DISABLE_ENV})"
        if not self.token and not (self.dry_run and self.reports):
            return 1, "no GH_TOKEN/GITHUB_TOKEN in the environment: nothing dispatched"
        if self.phase == "prewarm":
            return self._prewarm(now)
        if self.phase == "release":      # the night routine: release verification, then the month-edge prewarm
            parts = []
            for name, fn in (("release", self._release), ("prewarm", self._prewarm)):
                try:
                    parts.append(fn(now))
                except Exception as e:  # noqa: BLE001 - one failing must not hide or block the other
                    parts.append((1, f"{name}: error {type(e).__name__}: {str(e)[:120]}"))
            return max(rc for rc, _ in parts), "; ".join(m for _, m in parts)
        hol = self._holidays()
        session = session_for(now.date(), hol)
        if session is None:
            return 0, f"{now.date()} is not a trading session: nothing to do"
        phases = list(fb.PHASES) if self.phase == "auto" else [self.phase]
        win = {ph: fb.dispatch_window(ph, session) for ph in phases}
        active = [ph for ph in phases if win[ph][0] <= now < win[ph][1]]
        if not active:
            wins = ", ".join(f"{ph} {win[ph][0]:%H:%M}-{win[ph][1]:%H:%M}" for ph in phases)
            return 0, f"outside the dispatch window ({wins} ET): nothing to do"
        with self._checkout() as root:
            if root is None:
                return 1, "paper-reports unavailable: nothing dispatched (fail safe)"
            if (root / DISABLE_FILE).exists():
                return 0, f"disabled ({DISABLE_FILE} on {REPORTS_BRANCH})"
            if self.cfg is None:
                from alpha_bot.execution.slots import load_slots
                self.cfg = load_slots()
            gate = fb.github_runs_gate(self.slug, token_fn=lambda: self.token, get=self.get,
                                       clock=lambda: now.astimezone(UTC))
            send = fb.github_dispatcher(self.slug, token_fn=lambda: self.token, post=self.post)
            prev = prev_session(session.date, hol)
            for ph in active:
                _, recs = fb.dispatch_phase(ph, now, session, prev, self.cfg, root, {}, send=send,
                                            dry_run=self.dry_run, runs_gate=gate, strict=True,
                                            tag="cloud-dispatch")
                self.dispatches += recs
        return self._summary(active)

    def _summary(self, active: list[str]) -> tuple[int, str]:
        if not self.dispatches:
            return 0, f"{', '.join(active)}: nothing missing on {REPORTS_BRANCH}: nothing to dispatch"
        parts, bad = [], False
        for r in self.dispatches:
            res = r["result"]
            bad |= res.startswith("dispatch failed") or "not dispatching (fail safe)" in res
            slot = r["inputs"].get("slot")
            parts.append(f"{r['phase']} {r['workflow']}{f'(slot={slot})' if slot else ''}: {res}")
        return (1 if bad else 0), "; ".join(parts)

    def _holidays(self) -> set[date]:
        if self.holidays is None:
            self.holidays = _holidays()
        return self.holidays

    def _checkout(self):
        import contextlib

        @contextlib.contextmanager
        def cm():
            if self.reports is not None:
                yield self.reports
                return
            with tempfile.TemporaryDirectory(prefix="cloud-dispatch-") as d:
                try:
                    root = fetch_branch(self.slug, REPORTS_BRANCH, self.token or "", Path(d), self.get_bytes)
                except Exception as e:  # noqa: BLE001 - no state to judge from: don't dispatch blind
                    log.error("paper-reports unavailable: %s", type(e).__name__)
                    root = None
                yield root
        return cm()

    # -------------------------------------------------------------- release.yml
    def _release(self, now: datetime) -> tuple[int, str]:
        from alpha_bot.ops import budget

        utc = now.astimezone(UTC)
        if utc.weekday() >= 5:
            return 0, "release: not a weekday (the cron is Mon-Fri): nothing to do"
        lo, hi = (datetime.combine(utc.date(), t, UTC) for t in RELEASE_WINDOW)
        if not lo <= utc < hi:
            return 0, f"release: outside the dispatch window ({lo:%H:%M}-{hi:%H:%M} UTC): nothing to do"
        since = datetime.combine(utc.date(), RELEASE_SINCE, UTC)
        gate = fb.github_runs_gate(self.slug, token_fn=lambda: self.token, get=self.get, clock=lambda: utc)
        covered, why = fb._safe_gate(gate, RELEASE_WF, since, True)
        if covered:
            return 0, f"release: {why}: not dispatching"
        if covered is None:
            return 1, f"release: GitHub runs unknown ({why}): not dispatching (fail safe)"
        if same_commit(self.slug, "main", "last-green", self.token or "", self.get) is True:
            return 0, "release: main is already last-green: nothing to verify"
        with self._checkout() as root:
            if root is not None and (root / DISABLE_FILE).exists():
                return 0, f"disabled ({DISABLE_FILE} on {REPORTS_BRANCH})"
            cache = budget.valid_cache(fb._json(root / budget.CACHE_PATH)) if root is not None else None
        summary = (cache or {}).get("summary") or {}
        if summary.get("month") == utc.strftime("%Y-%m"):
            tier, headroom, src = summary.get("tier", budget.GREEN), summary.get("headroom"), "cached tier"
        else:
            tier, headroom, src = budget.GREEN, None, "no current budget cache: green (the run re-checks)"
        ok, reason = budget.decide("release", tier, now.date(), headroom, budget.RELEASE_COST, catch_up=True)
        if not ok:
            return 0, f"release: budget guard says no ({src}: {reason}): not dispatching"
        rec = {"phase": "release", "workflow": RELEASE_WF, "inputs": {}, "at": now.isoformat(timespec="seconds")}
        if self.dry_run:
            rec["result"] = f"dry-run: would dispatch ({tier})"
        else:
            sent, detail = fb.github_dispatcher(self.slug, token_fn=lambda: self.token, post=self.post)(RELEASE_WF, {})
            rec["result"] = ("dispatched" if sent else "dispatch failed") + f" ({detail}; budget {tier})"
        self.dispatches.append(rec)
        return (1 if rec["result"].startswith("dispatch failed") else 0), f"release {RELEASE_WF}: {rec['result']}"


    # -------------------------------------------------------------- paper-trade.yml prewarm (night, month edges)
    def _prewarm(self, now: datetime) -> tuple[int, str]:
        """Dispatch the stock slots' prewarm once per month-edge session night, inside PREWARM_WINDOW (ET)."""
        from alpha_bot.ops import budget

        d = now.date()
        if d.day not in PREWARM_DAYS:
            return 0, "prewarm: mid-month (nothing reads the prewarmed inputs): nothing to do"
        if session_for(d, self._holidays()) is None:
            return 0, f"prewarm: {d} is not a trading session: nothing to do"
        lo, hi = (datetime.combine(d, t, NY) for t in PREWARM_WINDOW)
        if not lo <= now < hi:
            return 0, f"prewarm: outside the dispatch window ({lo:%H:%M}-{hi:%H:%M} ET): nothing to do"
        since = datetime.combine(d, time(0, 0), NY)
        gate = fb.github_runs_gate(self.slug, token_fn=lambda: self.token, get=self.get,
                                   clock=lambda: now.astimezone(UTC))
        covered, why = fb._safe_gate(gate, PREWARM_WF, since)
        if covered:
            return 0, f"prewarm: {why}: not dispatching"
        if covered is None:
            return 1, f"prewarm: GitHub runs unknown ({why}): not dispatching (fail safe)"
        with self._checkout() as root:
            if root is not None and (root / DISABLE_FILE).exists():
                return 0, f"prewarm: disabled ({DISABLE_FILE} on {REPORTS_BRANCH})"
            cache = budget.valid_cache(fb._json(root / budget.CACHE_PATH)) if root is not None else None
        summary = (cache or {}).get("summary") or {}
        if summary.get("month") == now.astimezone(UTC).strftime("%Y-%m"):
            tier, headroom = summary.get("tier", budget.GREEN), summary.get("headroom")
        else:
            tier, headroom = budget.GREEN, None
        ok, reason = budget.decide("prewarm", tier, d, headroom, PREWARM_COST)
        if not ok:
            return 0, f"prewarm: budget guard says no ({reason}): not dispatching"
        rec = {"phase": "prewarm", "workflow": PREWARM_WF, "inputs": dict(PREWARM_INPUTS),
               "at": now.isoformat(timespec="seconds")}
        if self.dry_run:
            rec["result"] = f"dry-run: would dispatch ({tier})"
        else:
            sent, detail = fb.github_dispatcher(self.slug, token_fn=lambda: self.token, post=self.post)(
                PREWARM_WF, dict(PREWARM_INPUTS))
            rec["result"] = ("dispatched" if sent else "dispatch failed") + f" ({detail}; budget {tier})"
        self.dispatches.append(rec)
        return (1 if rec["result"].startswith("dispatch failed") else 0), f"prewarm {PREWARM_WF}: {rec['result']}"


# ====================================================================== token check
def check_token(slug: str, token: str | None,
                request: Callable[..., tuple[int, bytes]] | None = None) -> tuple[int, str]:
    """Read the runs list, then POST a dispatch for a ref that cannot exist: 422 ("No ref found") means the token may
    dispatch (GitHub checks the permission first; nothing runs); 403/404 means it lacks Actions write / repo scope."""
    if not token:
        return 1, "token check: no GH_TOKEN/GITHUB_TOKEN"
    req = request or _request
    base = f"https://api.github.com/repos/{slug}/actions/workflows/{RELEASE_WF}"
    try:
        req(f"{base}/runs?per_page=1", token)
    except urllib.error.HTTPError as e:
        return 1, f"token check: cannot read Actions runs (HTTP {e.code}): needs Actions read + Contents read"
    except Exception as e:  # noqa: BLE001
        return 1, f"token check: GitHub unreachable ({type(e).__name__})"
    try:
        st, _ = req(f"{base}/dispatches", token, method="POST",
                    data=json.dumps({"ref": TOKEN_CHECK_REF}).encode())
        return 1, f"token check: unexpected HTTP {st} for a ref that does not exist"
    except urllib.error.HTTPError as e:
        if e.code == 422:
            return 0, "token check: OK (may read runs and dispatch workflows; nothing was started)"
        return 1, (f"token check: dispatch refused (HTTP {e.code}): fine-grained tokens need Actions: Read and write, "
                   "classic tokens the repo scope")
    except Exception as e:  # noqa: BLE001
        return 1, f"token check: GitHub unreachable ({type(e).__name__})"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--phase", choices=(*PHASES, "prewarm", "auto"))
    p.add_argument("--dry-run", action="store_true", help="decide and report; never POST a dispatch")
    p.add_argument("--as-of", help="ISO time to judge as (with --dry-run)")
    p.add_argument("--repo", default=os.environ.get("ALPHA_BOT_REPO") or DEFAULT_REPO)
    p.add_argument("--reports", type=Path, help="use this paper-reports checkout instead of the tarball API")
    p.add_argument("--check-token", action="store_true", help="verify the token can dispatch (nothing runs)")
    p.add_argument("-v", "--verbose", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, stream=sys.stderr,
                        format="%(levelname)s %(message)s")
    if a.check_token:
        rc, line = check_token(a.repo, env_token())
        print(line)
        return rc
    if not a.phase:
        p.error("--phase is required")
    if a.as_of and not a.dry_run:
        p.error("--as-of needs --dry-run")
    now = datetime.fromisoformat(a.as_of) if a.as_of else None
    if now is not None and now.tzinfo is None:
        now = now.replace(tzinfo=NY)
    rc, line = CloudDispatch(a.phase, dry_run=a.dry_run, now=now, slug=a.repo, token=env_token(), reports=a.reports,
                             env=dict(os.environ)).run()
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
