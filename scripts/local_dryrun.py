"""Local practice run: every GitHub Actions trading/monitor job, dry-run, on the Mac (CLAUDE.md §7).

    scripts/local_dryrun_all.sh [--ref last-green|main|<sha>] [--jobs paper,daylab,virtual,monitor]
                                [--slots slot1,slot2] [--phase auto|morning|afternoon|repair] [--now ISO]

What it mimics (the workflow YAML is parsed by tests/test_local_dryrun.py to keep the commands equal):

- ``paper-trade.yml`` ``paper``: ``python -m alpha_bot.execution.live --slot S --root $OUT --dry-run
  --cache-dir data/cache/live`` for every trading slot of ``config/paper_slots.yml``.
- ``daylab.yml``: ``python -m alpha_bot.execution.daylab run --slot S --root $OUT --dry-run --phase P
  --cache-dir data/cache/daylab`` for every lab slot (slot4, slot7).
- ``paper-trade.yml`` ``virtual``: ``python -m alpha_bot.execution.virtual --all --root $OUT
  --cache-dir data/cache/live --dry-run``.
- ``monitor.yml``: per trading slot the self-test engine dry run on a COPY of the slot's state, then
  ``python -m alpha_bot.monitor ... --dry-run``; the lab monitors; ``monitor.combined --dry-run``;
  ``monitor.dashboard --dry-run``.

Read-only by construction: never ``--execute`` (checked before every launch), never pushes, no GitHub API.
State = ``git archive`` of ``origin/paper-reports`` into a scratch dir (the branch is never touched).
Each child gets a fresh environment: ``PATH``, ``HOME`` = an empty scratch dir, ``TRADING_MODE=paper``,
``GITHUB_ACTIONS=true``, ``CI=true``, ``PYTHONPATH`` = the code under test, and ONLY its own job's two key
variables (read from ``~/alpha-bot/.env``; values are never printed). The engines' own ``.env`` loading is
switched off in the child (a small ``-c`` shim no-ops ``dotenv.load_dotenv`` before running the module),
so a child can't pick up another slot's keys from ``~/alpha-bot/.env`` either. Each job works in its own
``run/<name>/`` dir whose ``data/cache/live`` is an APFS clone (copy-on-write) of the main checkout's cache:
the real cache is never written.

``--ref`` runs another commit's code through ``git worktree add --detach`` (``last-green`` is resolved with
``ops/release.py`` exactly as the workflows do), so a practice run checks exactly what trading will run.
Exit code: 0 if every job that ran exited 0, else 1 (2 = setup error).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from alpha_bot.ops import fallback  # noqa: E402  (job-command builders + env scrubbing, shared with the fallback)

GIT = os.environ.get("ALPHA_BOT_GIT") or ("/usr/bin/git" if Path("/usr/bin/git").exists() else "git")
KINDS = ("paper", "daylab", "virtual", "monitor")
LAB_PHASES = ("auto", "morning", "afternoon", "repair")

# Runs a module with python-dotenv's load_dotenv switched off: the engines call it on ~/alpha-bot/.env and on
# find_dotenv() (which walks up from the code's own directory and would find ~/alpha-bot/.env from a checkout
# inside ~/alpha-bot). argv: python -c SHIM -m <module> <args...>
SHIM = (
    "import runpy, sys\n"
    "import dotenv, dotenv.main\n"
    "def _off(*a, **k):\n"
    "    return False\n"
    "dotenv.load_dotenv = dotenv.main.load_dotenv = _off\n"
    "mod = sys.argv[2]\n"
    "sys.argv = [mod] + sys.argv[3:]\n"
    "runpy.run_module(mod, run_name='__main__', alter_sys=True)\n"
)


def shim_argv(argv: list[str]) -> list[str]:
    """``[py, -m, mod, *args]`` → ``[py, -c, SHIM, -m, mod, *args]``."""
    assert argv[1] == "-m", argv
    return [argv[0], "-c", SHIM, *argv[1:]]


def unshim(argv: list[str]) -> list[str]:
    return [argv[0], *argv[3:]] if argv[1:3] == ["-c", SHIM] else list(argv)


# ====================================================================== jobs
@dataclass
class Job:
    name: str                          # "paper slot1", "daylab slot4", "virtual", "monitor slot2", ...
    kind: str                          # paper | daylab | virtual | monitor | monitor_lab | combined | dashboard
    slot: str | None
    keys: tuple[str, str] | None       # the only two key variables the child receives
    steps: list[list[str]]             # argv per step (monitor: self-test dry run, then the monitor)
    cwd: Path
    stage: int                         # 1 = trading-time jobs, 2 = after-close monitors, 3 = combined/dashboard
    timeout: float
    kill_switch: bool = False
    copy_state: tuple[Path, Path] | None = None   # monitor: copy the slot's state here before the dry run
    rc: int | None = None
    step_rcs: list[int] = field(default_factory=list)
    status: str = "pending"
    orders: int | None = None
    clipped: int | None = None
    warnings: int = 0
    seconds: float = 0.0
    note: str = ""
    log: Path | None = None


def _fjob(kind: str, slot: str | None, keys) -> fallback.Job:
    return fallback.Job(f"{kind}:{slot}", kind, slot, (None, None), keys, (), "")


def build_jobs(cfg, paths: fallback.Paths, out: Path, *, kinds=KINDS, slots: list[str] | None = None,
               phase: str = "auto", now_arg: str | None = None, run_root: Path | None = None) -> list[Job]:
    """Every job of the practice run, with exactly the workflows' argv (dry-run). Pure: nothing runs."""
    py = str(paths.python)
    run_root = run_root or paths.home / "run"
    trading = [s for s in cfg.trading_slots().values() if not slots or s.name in slots]
    labs = [s for s in cfg.lab_slots().values() if not slots or s.name in slots]
    jobs: list[Job] = []
    if "paper" in kinds:
        for s in trading:
            argv = fallback.commands(_fjob("paper", s.name, None), paths, out, dry_run=True, now_arg=now_arg)[0]
            jobs.append(Job(f"paper {s.name}", "paper", s.name, (s.key_env, s.secret_env), [argv],
                            run_root / s.name, 1, fallback.TIMEOUTS["paper"], kill_switch=True))
    if "daylab" in kinds:
        for s in labs:
            argv = fallback.commands(_fjob("daylab_am", s.name, None), paths, out, dry_run=True, now_arg=now_arg)[0]
            argv[argv.index("--phase") + 1] = phase
            jobs.append(Job(f"daylab {s.name}", "daylab", s.name, (s.key_env, s.secret_env), [argv],
                            run_root / s.name, 1, fallback.TIMEOUTS["daylab_am"], kill_switch=True))
    v = cfg.virtual
    if "virtual" in kinds and v is not None and v.strategies and not slots:
        argv = fallback.commands(_fjob("virtual", None, None), paths, out, dry_run=True, now_arg=None)[0]
        jobs.append(Job("virtual", "virtual", None, (v.data_key_env, v.data_secret_env), [argv],
                        run_root / "virtual", 1, fallback.TIMEOUTS["virtual"]))
    if "monitor" in kinds:
        for s in trading:
            tmp = run_root / s.name / "monitor-tmp"         # monitor.yml's $RUNNER_TEMP for this slot
            st, rep, dlog = tmp / "st", tmp / "rep", tmp / "dryrun.log"
            dry, mon = monitor_commands(py, s.name, out, st, rep, dlog, now_arg=now_arg)
            src = out / "state" / s.name
            if s.name == "slot1" and not src.is_dir() and (out / "state" / "paper").is_dir():
                src = out / "state" / "paper"
            jobs.append(Job(f"monitor {s.name}", "monitor", s.name, (s.key_env, s.secret_env), [dry, mon],
                            run_root / s.name, 2, fallback.TIMEOUTS["monitor"], copy_state=(src, st)))
        for s in labs:
            argv = fallback.commands(_fjob("monitor_lab", s.name, None), paths, out, dry_run=True, now_arg=None)[0]
            jobs.append(Job(f"monitor {s.name}", "monitor_lab", s.name, (s.key_env, s.secret_env), [argv],
                            run_root / s.name, 2, fallback.TIMEOUTS["monitor_lab"]))
        if not slots:
            argv = fallback.commands(_fjob("combined", None, None), paths, out, dry_run=True, now_arg=None)[0]
            jobs.append(Job("combined", "combined", None, None, [argv], run_root / "combined", 3,
                            fallback.TIMEOUTS["combined"]))
            jobs.append(Job("dashboard", "dashboard", None, None, [dashboard_command(py, out, paths.code)],
                            run_root / "combined", 3, 2 * 60))
    return jobs


def monitor_commands(py: str, slot: str, out: Path, st: Path, rep: Path, dlog: Path, *,
                     now_arg: str | None = None, dryrun_rc: str = "{dryrun_rc}") -> tuple[list[str], list[str]]:
    """monitor.yml's slot job (as ``Fallback._monitor``): engine dry run on a copy of the state, then the
    monitor with that run's rc/log, in ``--dry-run`` (no writes)."""
    dry = [py, "-m", "alpha_bot.execution.live", "--slot", slot, "--dry-run", "--state-dir", str(st),
           "--report-dir", str(rep), "--cache-dir", "data/cache/live", *(["--now", now_arg] if now_arg else [])]
    mon = [py, "-m", "alpha_bot.monitor", "--root", str(out), "--slot", slot, "--weekly", "auto",
           "--cache-dir", "data/cache/live", "--dryrun-rc", dryrun_rc, "--dryrun-log", str(dlog), "--dry-run"]
    return dry, mon


def dashboard_command(py: str, out: Path, repo_dir: Path) -> list[str]:
    return [py, "-m", "alpha_bot.monitor.dashboard", "--root", str(out), "--repo-dir", str(repo_dir), "--dry-run"]


# ====================================================================== environment
CI_ENV = {"GITHUB_ACTIONS": "true", "CI": "true"}


def child_env(paths: fallback.Paths, env: dict[str, str], job: Job, *, run_id: str | None = None) -> dict[str, str]:
    """``fallback.job_env`` (fresh env, this job's two keys only, HOME = empty dir, TRADING_MODE=paper) plus the
    Actions runner's CI variables. The workflows set the slot1-only overrides and the kill switch from repo
    variables (empty when unset): same here, from the local environment / .env."""
    out = fallback.job_env(paths, env, job.keys, kill_switch=job.kill_switch)
    out.update(CI_ENV)
    if job.kind in ("paper", "monitor"):
        for k in ("PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS"):
            out.setdefault(k, "")
    if job.kill_switch:
        out.setdefault("ALPHA_BOT_KILL_SWITCH", "")
    if run_id:
        out["GITHUB_RUN_ID"] = str(run_id)
    for k in [k for k in out if k.startswith("ALPACA_") and k not in (job.keys or ())]:
        del out[k]                                   # belt and braces: job_env already builds from scratch
    out["TRADING_MODE"] = "paper"
    out.pop("LIVE_TRADING_APPROVED", None)
    return out


def has_keys(env: dict[str, str], keys) -> bool:
    return keys is None or all((env.get(k) or "").strip() for k in keys)


# ====================================================================== running
def _check_safe_all(job: Job) -> None:
    for argv in job.steps:
        if "--execute" in argv:
            raise RuntimeError(f"refusing to run --execute: {job.name}")
        mod = argv[argv.index("-m") + 1]
        if mod == "alpha_bot.execution.daylab" and argv[argv.index("-m") + 2] == "monitor":
            continue                                   # lab monitor: no mode flag; writes only under the scratch root
        if "--dry-run" not in argv:
            raise RuntimeError(f"refusing to run a command without --dry-run: {job.name}")


def run_job(job: Job, env: dict[str, str], paths: fallback.Paths, log_dir: Path, *, run_id=None,
            runner=None) -> Job:
    runner = runner or fallback.subprocess_runner
    t0 = time.monotonic()
    if not has_keys(env, job.keys):
        job.status, job.note = "skip", f"keys not set ({job.keys[0]} / {job.keys[1]})"
        return job
    _check_safe_all(job)
    cenv = child_env(paths, env, job, run_id=run_id)
    job.log = log_dir / f"{job.name.replace(' ', '_')}.log"
    log_dir.mkdir(parents=True, exist_ok=True)
    if job.copy_state:
        src, dst = job.copy_state
        dst.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
    rc = 0
    for i, argv in enumerate(job.steps):
        argv = [a.replace("{dryrun_rc}", str(job.step_rcs[0] if job.step_rcs else "")) for a in argv]
        if job.kind == "monitor" and i == 0:
            Path(argv[argv.index("--report-dir") + 1]).mkdir(parents=True, exist_ok=True)
            step_log = Path(job.steps[1][job.steps[1].index("--dryrun-log") + 1])
        else:
            step_log = job.log if i == len(job.steps) - 1 else log_dir / f"{job.name.replace(' ', '_')}.{i}.log"
        rc = runner(shim_argv(argv), cenv, job.cwd, job.timeout, step_log)
        job.step_rcs.append(rc)
    job.rc = rc
    job.seconds = time.monotonic() - t0
    summarize(job)
    return job


_STATUS = re.compile(r"\bstatus=(\S+)")
_ORDERS = re.compile(r"\borders=(\d+)")


def summarize(job: Job) -> None:
    text = job.log.read_text(errors="replace") if job.log and job.log.exists() else ""
    lines = text.splitlines()
    job.warnings = sum(1 for ln in lines if re.search(r"\bWARN(ING)?\b|Traceback", ln))
    tag = {"paper": "[live]", "daylab": "[daylab]"}.get(job.kind)
    if tag:
        for ln in lines:
            if ln.startswith(tag) and "status=" in ln:
                m, o = _STATUS.search(ln), _ORDERS.search(ln)
                job.status = m.group(1) if m else job.status
                job.orders = int(o.group(1)) if o else job.orders
        for ln in lines:
            if ln.startswith("[live] report: ") and ln.endswith(".json"):
                try:
                    rep = json.loads(Path(ln[len("[live] report: "):]).read_text())
                except (OSError, ValueError):
                    continue
                clip = rep.get("bp_clipped")
                job.clipped = len(clip.get("legs", [])) if isinstance(clip, dict) else 0
                job.warnings += len(rep.get("alerts") or [])
                job.note = "; ".join(str(n) for n in (rep.get("notes") or [])[:1])[:90] or str(rep.get("reason") or "")
    if job.kind == "monitor" and job.step_rcs and job.step_rcs[0] != 0:
        job.note = f"self-test dry run rc={job.step_rcs[0]}"
    if job.rc:
        job.status = "FAIL"
        tail = [ln for ln in lines if ln.strip()][-1:] or [""]
        job.note = job.note or tail[0][:90]
    elif job.status == "pending":
        job.status = "ok"
    if not job.note:
        tagged = [ln for ln in lines if ln.startswith("[") and not ln.startswith(("[local-dryrun]", "[live] report:"))]
        last = tagged or [ln for ln in lines if ln.strip()]
        job.note = last[-1][:90] if last else ""


def _run_safely(job: Job, env, paths, log_dir, run_id, runner) -> Job:
    """run_job, but a setup error (refused command, copy failure, ...) fails this job only, never the run."""
    try:
        return run_job(job, env, paths, log_dir, run_id=run_id, runner=runner)
    except Exception as e:  # noqa: BLE001
        job.rc, job.status, job.note = 2, "FAIL", f"{type(e).__name__}: {e}"[:90]
        return job


def run_all(jobs: list[Job], env: dict[str, str], paths: fallback.Paths, log_dir: Path, *, parallel: int = 4,
            run_id=None, runner=None, echo=print) -> list[Job]:
    log_dir.mkdir(parents=True, exist_ok=True)
    for stage in sorted({j.stage for j in jobs}):
        batch = [j for j in jobs if j.stage == stage]
        with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
            for j in ex.map(lambda j: _run_safely(j, env, paths, log_dir, run_id, runner), batch):
                echo(f"[local-dryrun] {j.name:<16} {j.status:<8} {j.seconds:6.0f}s")
    return jobs


def table(jobs: list[Job]) -> str:
    def f(v):
        return "-" if v is None else str(v)
    rows = [("job", "status", "orders", "clipped", "warn", "secs", "note")]
    rows += [(j.name, j.status, f(j.orders), f(j.clipped), str(j.warnings), f"{j.seconds:.0f}", j.note) for j in jobs]
    w = [max(len(r[i]) for r in rows) for i in range(6)]
    return "\n".join("  ".join(r[i].ljust(w[i]) for i in range(6)) + "  " + r[6] for r in rows)


NOT_TRADING = ("aborted", "halted", "error")   # engine statuses that mean "this run would not have traded"


def failed(jobs: list[Job], strict: bool = False) -> list[Job]:
    """Jobs that exited non-zero (what fails an Actions job); with ``strict`` also engine runs that ended
    aborted/halted (exit 0 on Actions, but the slot would not have traded)."""
    return [j for j in jobs if j.rc not in (None, 0) or (strict and j.status in NOT_TRADING)]


# ====================================================================== setup (git, scratch)
def git(*args: str, cwd: Path = REPO, check: bool = True, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([GIT, *args], cwd=cwd, check=check, capture_output=True, text=True, **kw)


def main_checkout() -> Path:
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
    return common.parent


def resolve_ref(ref: str, fetch: bool = True) -> str:
    """last-green (release.py, as the workflows), main (origin/main) or any branch/tag/sha → a commit sha."""
    if ref == "last-green":
        from alpha_bot.ops import release
        c = release.resolve(release.git_runner(cwd=REPO, git=GIT), "", log=lambda m: print(m, file=sys.stderr))
        sha = c.get("sha")
        if not sha:
            raise SystemExit(f"could not resolve last-green: {c.get('alerts')}")
        print(f"[local-dryrun] last-green → {sha[:12]} ({c.get('source')})")
    elif ref == "main":
        if fetch:
            git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
        sha = git("rev-parse", "origin/main^{commit}").stdout.strip()
    else:
        r = git("rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
        if r.returncode != 0 and fetch:
            git("fetch", "-q", "origin", ref, check=False)
            r = git("rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
            if r.returncode != 0:
                r = git("rev-parse", "--verify", "-q", "FETCH_HEAD^{commit}", check=False)
        if r.returncode != 0:
            raise SystemExit(f"unknown ref {ref!r}")
        sha = r.stdout.strip()
    if git("cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode != 0 and fetch:
        git("fetch", "-q", "origin", sha)
    return sha


def checkout_code(ref: str | None, scratch: Path, fetch: bool) -> tuple[Path, str]:
    if not ref or ref == "current":
        head = git("rev-parse", "HEAD").stdout.strip()
        dirty = bool(git("status", "--porcelain", "--untracked-files=no").stdout.strip())
        return REPO, head[:12] + ("+dirty" if dirty else "")
    sha = resolve_ref(ref, fetch)
    code = scratch / "code"
    git("worktree", "add", "--detach", "-f", str(code), sha)
    return code, sha[:12]


def stage_state(out: Path, fetch: bool) -> str:
    """origin/paper-reports as plain files (git archive): the branch and its worktrees are never touched."""
    out.mkdir(parents=True, exist_ok=True)
    if fetch:
        git("fetch", "-q", "origin", "+refs/heads/paper-reports:refs/remotes/origin/paper-reports", check=False)
    r = git("rev-parse", "--verify", "-q", "refs/remotes/origin/paper-reports", check=False)
    if r.returncode != 0:
        return "none (empty state)"
    sha = r.stdout.strip()
    arch = subprocess.Popen([GIT, "archive", "--format=tar", sha], cwd=REPO, stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(out)], stdin=arch.stdout, check=True)
    if arch.wait() != 0:
        raise SystemExit("git archive of paper-reports failed")
    return sha[:12]


def clone_tree(src: Path, dst: Path) -> None:
    """Copy-on-write clone on APFS (cp -c), else a plain copy. The source is only read."""
    if not src.is_dir():
        dst.mkdir(parents=True, exist_ok=True)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if subprocess.run(["cp", "-cR", str(src), str(dst)], capture_output=True).returncode != 0:
        shutil.copytree(src, dst, dirs_exist_ok=True)


def seed_caches(jobs: list[Job], seed: Path) -> None:
    for cwd in sorted({j.cwd for j in jobs}):
        live = cwd / "data" / "cache" / "live"
        if not live.exists():
            clone_tree(seed, live)
        (cwd / "data" / "cache" / "daylab").mkdir(parents=True, exist_ok=True)


# ====================================================================== CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--ref", default=None, help="code to run: current checkout (default) | last-green | main | <sha>")
    p.add_argument("--jobs", default=",".join(KINDS), help=f"comma list of {','.join(KINDS)}")
    p.add_argument("--slots", default=None, help="comma list (default: every slot; drops virtual/combined)")
    p.add_argument("--phase", default="auto", choices=LAB_PHASES, help="day-lab phase")
    p.add_argument("--now", default=None, help="ISO time override for the engines' dry runs")
    p.add_argument("--parallel", type=int, default=4)
    p.add_argument("--env-file", default=os.path.expanduser("~/alpha-bot/.env"))
    p.add_argument("--seed-cache", default=None, help="default: <main checkout>/data/cache/live")
    p.add_argument("--scratch", default=None, help="default: a new dir under $TMPDIR")
    p.add_argument("--no-fetch", action="store_true", help="use the local origin/* refs as they are")
    p.add_argument("--github-run-id", default=None, help="set GITHUB_RUN_ID in the children (unset by default)")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--plan", action="store_true", help="print the jobs and commands, run nothing")
    p.add_argument("--strict", action="store_true", help="also fail on aborted/halted (exit 0 on Actions)")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)      # progress lines show up when piped to a file
    kinds = tuple(k.strip() for k in a.jobs.split(",") if k.strip())
    bad = set(kinds) - set(KINDS)
    if bad:
        print(f"unknown --jobs {sorted(bad)}", file=sys.stderr)
        return 2
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    scratch = Path(a.scratch or tempfile.mkdtemp(prefix=f"alpha-bot-dryrun-{stamp}-"))
    scratch.mkdir(parents=True, exist_ok=True)
    out = scratch / "paper-out"
    code, code_label = checkout_code(a.ref, scratch, fetch=not a.no_fetch)
    state_label = stage_state(out, fetch=not a.no_fetch)
    paths = fallback.Paths(home=scratch, python=Path(a.python), log_file=scratch / "logs" / "driver.log",
                           env_file=Path(a.env_file), code_dir=code)
    paths.envhome.mkdir(parents=True, exist_ok=True)          # empty HOME: no ~/alpha-bot/.env in the child
    from alpha_bot.execution.slots import load_slots
    cfg = load_slots(code / "config" / "paper_slots.yml")
    slots = [s.strip() for s in a.slots.split(",")] if a.slots else None
    jobs = build_jobs(cfg, paths, out, kinds=kinds, slots=slots, phase=a.phase, now_arg=a.now)
    print(f"[local-dryrun] code {code_label} ({code}); state origin/paper-reports {state_label}; scratch {scratch}")
    if a.plan:
        for j in jobs:
            for s in j.steps:
                print(f"  [{j.stage}] {j.name:<16} keys={'/'.join(j.keys) if j.keys else '-'}  {' '.join(s[1:])}")
        return 0
    seed_caches(jobs, Path(a.seed_cache) if a.seed_cache else main_checkout() / "data" / "cache" / "live")
    env = fallback.load_env(paths)                              # values stay in this dict; never printed
    t0 = time.monotonic()
    run_all(jobs, env, paths, scratch / "logs", parallel=a.parallel, run_id=a.github_run_id)
    print()
    print(table(jobs))
    bad_jobs = failed(jobs, strict=a.strict)
    for j in jobs:
        if j.status in NOT_TRADING and j not in bad_jobs:
            print(f"[local-dryrun] note: {j.name} ended {j.status} (exit 0, as on Actions; --strict fails it)")
    summary = {"code": code_label, "state": state_label, "scratch": str(scratch),
               "seconds": round(time.monotonic() - t0),
               "jobs": [{"name": j.name, "status": j.status, "rc": j.rc, "step_rcs": j.step_rcs, "orders": j.orders,
                         "clipped": j.clipped, "warnings": j.warnings, "seconds": round(j.seconds, 1), "note": j.note,
                         "log": str(j.log) if j.log else None} for j in jobs]}
    (scratch / "summary.json").write_text(json.dumps(summary, indent=1))
    n_ok = len(jobs) - len(bad_jobs)
    print(f"\n[local-dryrun] {n_ok}/{len(jobs)} ok in {summary['seconds']}s; logs {scratch / 'logs'}")
    for j in bad_jobs:
        print(f"[local-dryrun] FAILED {j.name} (rc={j.rc}): {j.log}")
    return 1 if bad_jobs else 0


if __name__ == "__main__":
    sys.exit(main())
