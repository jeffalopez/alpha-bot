"""Per-slot leases on the ``paper-reports`` branch: one runner at a time writes a slot's state (pre-flight M5).

    python3 -m alpha_bot.ops.lease claim   --root DIR --key slot1 --holder github:<run>.<attempt>:slot1 --ttl-min 30
                                           [--github-output]
    python3 -m alpha_bot.ops.lease release --root DIR --key slot1 --holder <same holder>

Why (review 2026-11-02, M5): a GitHub run (late cron, or one the Mac / cloud dispatchers started) and the Mac
fallback (ops/fallback.py) could trade the same slot at the same time. Orders were safe (deterministic client ids),
but both then pushed ``state/<slot>/`` and ``reports/<slot>/runs.log`` to paper-reports from the same base: the
second pusher's rebase conflicted and its whole commit was thrown away (GitHub: ``push_paper_reports.sh`` exits 1,
a red run; the fallback: the commit is dropped as a patch in ``rejected/``). Whichever state survived was the
other runner's view, and the lost run's report and telemetry were gone.

The lease makes the runs serial instead. ``leases/<slot>.json`` = {key, holder, acquired, expires, released}.
A runner claims it BEFORE its engine reads the state, by committing the file and pushing it with a plain push:
git's fast-forward rule is the compare-and-swap. A rejected push → drop the claim commit, re-sync with the
remote, re-read the lease, try again. So a successful claim also means the checkout is the latest branch (any
earlier holder's results included): the engine never trades on a stale state.

A claim succeeds when there is no lease, it is ours, it was released, it expired, or ``alive(lease)`` says its
holder is gone: for a GitHub run any ``github:`` holder (same-slot GitHub runs are serialized by concurrency
groups, so it finished); for the fallback any ``fallback:`` holder (it holds the instance flock, so that process is
dead) and a ``github:`` holder the Actions API doesn't positively show running. Otherwise it is HELD: the runner
does nothing (GitHub: the engine and commit steps are skipped, the run stays green; the fallback waits and
re-plans, then finds the holder's results). The holder releases the lease in the SAME commit as its results, so
"released" always means the results are on the branch. TTL = the holder's own maximum run time (GitHub's job
timeout kills the job before its lease expires), so a holder that died blocks the slot only until then.

Fail open: git unreachable, retries exhausted, any error → "unavailable", and the runner runs as before the
lease existed (engines stay idempotent at the broker; racing runners adopt each other's ids, live.py B1/B3).
Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import random
import re
import subprocess
import sys
import time as _time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

LEASE_DIR = "leases"
ATTEMPTS = 20              # well over the 9 jobs (7 paper slots, 2 labs, + the Mac) that can push at once; the
                           # deadline is the real cap (2026-11-04: 9 contending jobs needed up to 9 attempts)
IDENT = ("-c", "user.name=alpha-bot", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com")
_KEY = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

Git = Callable[..., subprocess.CompletedProcess]


@dataclass
class Result:
    status: str                 # claimed | held | unavailable
    why: str
    lease: dict | None = None


def path(root: Path, key: str) -> Path:
    if not _KEY.match(key):
        raise ValueError(f"bad lease key {key!r}")
    return Path(root) / LEASE_DIR / f"{key}.json"


def read(root: Path, key: str) -> dict | None:
    try:
        d = json.loads(path(root, key).read_text())
    except (OSError, ValueError):
        return None                 # absent or unreadable: free (a claim overwrites it)
    return d if isinstance(d, dict) else None


def _ts(v) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def verdict(cur: dict | None, holder: str, now: datetime,
            alive: Callable[[dict], bool | None] | None = None) -> tuple[bool, str]:
    """(may claim, why). Pure."""
    if not cur:
        return True, "free"
    who = str(cur.get("holder"))
    if who == holder:
        return True, "ours"
    if cur.get("released"):
        return True, f"released by {who} at {cur.get('released')}"
    exp = _ts(cur.get("expires"))
    if exp is None or exp <= now:
        return True, f"expired (held by {who} until {cur.get('expires')})"
    if alive is not None and alive(cur) is False:
        return True, f"holder {who} is not running any more"
    return False, f"held by {who} since {cur.get('acquired')} until {cur.get('expires')}"


def _write(root: Path, key: str, rec: dict) -> None:
    p = path(root, key)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def release(root: Path, key: str, holder: str, now: datetime) -> bool:
    """Mark our lease released (in the working tree; the caller commits it with its results)."""
    cur = read(root, key)
    if not cur or cur.get("holder") != holder or cur.get("released"):
        return False
    _write(root, key, {**cur, "released": now.isoformat(timespec="seconds")})
    return True


def claim(root: Path, keys: Iterable[str], holder: str, *, ttl: timedelta, git: Git, resync: Callable[[], bool],
          now: Callable[[], datetime] = lambda: datetime.now(UTC), branch: str = "paper-reports",
          remote: str = "origin", attempts: int = ATTEMPTS, sleep: Callable[[float], None] = _time.sleep,
          base_sleep: float = 2.0, alive: Callable[[dict], bool | None] | None = None,
          deadline_s: float | None = None) -> dict[str, Result]:
    """Claim every key in one commit + plain push. The working tree must hold no uncommitted changes under
    ``leases/`` (a rejected claim is undone with ``reset --hard HEAD~1``). ``resync()`` brings the checkout to the
    remote branch (fetch + rebase/replay of other local commits); False = git unreachable. ``deadline_s``: stop
    retrying (unavailable = fail open) rather than sleep past it."""
    out: dict[str, Result] = {}
    todo = list(dict.fromkeys(keys))
    started = _time.monotonic()
    attempt = 0
    for attempt in range(1, attempts + 1):
        t = now()
        write = []
        for k in todo:
            cur = read(root, k)
            ok, why = verdict(cur, holder, t, alive)
            if not ok:
                out[k] = Result("held", why, cur)
            elif why == "ours" and not cur.get("released"):
                out[k] = Result("claimed", "already ours", cur)
            else:
                write.append(k)
        todo = write
        if not todo:
            return out
        recs = {k: {"key": k, "holder": holder, "acquired": t.isoformat(timespec="seconds"),
                    "expires": (t + ttl).isoformat(timespec="seconds"), "released": None} for k in todo}
        prev = {k: path(root, k).read_bytes() if path(root, k).exists() else None for k in todo}
        for k, rec in recs.items():
            _write(root, k, rec)
        rels = [str(path(Path("."), k)) for k in todo]
        try:
            git("add", "--", *rels)
            if git(*IDENT, "commit", "-qm", f"lease: {' '.join(todo)} claimed by {holder}", "--", *rels).returncode:
                raise RuntimeError("commit failed")
        except Exception as e:  # noqa: BLE001 - fail open
            _restore(root, git, prev)   # never leave a live claim behind for a later commit/sync to push (review #5)
            for k in todo:
                out[k] = Result("unavailable", f"could not commit the claim ({e})")
            return out
        if git("push", "-q", remote, f"HEAD:{branch}").returncode == 0:
            for k in todo:
                out[k] = Result("claimed", f"claimed (attempt {attempt})", recs[k])
            return out
        # drop our unpushed claim only, wait, THEN re-read on the new base
        if git("reset", "-q", "--hard", "HEAD~1").returncode:
            for k in todo:
                out[k] = Result("unavailable", "push rejected and the claim could not be undone")
            return out
        # short waits, wide jitter: a rejected push only means another job won this round, so retry soon and
        # spread the contenders apart rather than back off (2026-11-04: 2 s x attempt up to 4 left 2 of 7 slots
        # without a lease after 75 s)
        wait = base_sleep * min(attempt, 2) + random.random() * 2 * base_sleep   # noqa: S311 - jitter, not crypto
        if deadline_s is not None and _time.monotonic() - started + wait > deadline_s:
            resync()            # fail open on the latest branch, as before
            break
        sleep(wait)
        # Re-sync AFTER the wait (2026-11-18): fetching before it left a base that was 4-8 s old at the next push,
        # stale whenever another of the ~9 contenders pushed meanwhile, so each round let only ~one job through
        # (13:06 claims of 54-85 s). Fetch -> push is now ~2 round trips; the lease rules are unchanged.
        if not resync():
            for k in todo:
                out[k] = Result("unavailable", "push rejected and the checkout could not re-sync")
            return out
    for k in todo:
        out[k] = Result("unavailable", f"push rejected {attempt} times")
    return out


def _restore(root: Path, git: Git, prev: dict[str, bytes | None]) -> None:
    """Undo the lease files a failed claim wrote: unstage them, put back the old bytes, remove new files."""
    for k, old in prev.items():
        rel = str(path(Path("."), k))
        with contextlib.suppress(Exception):
            if git("reset", "-q", "--", rel).returncode:
                git("rm", "-q", "--cached", "--ignore-unmatch", "--", rel)      # unborn branch: no HEAD to reset to
        p = path(root, k)
        if old is None:
            p.unlink(missing_ok=True)
        else:
            p.write_bytes(old)


# ---------------------------------------------------------------------- CLI (the workflows)
def github_holder_finished(cur: dict) -> bool | None:
    """``alive`` as a GitHub run sees it. Same-slot GitHub runs are serialized by their concurrency groups
    (paper-trade.yml ``paper-trade-<slot>`` for every paper trigger, daylab.yml ``daylab`` for every lab trigger;
    cancel-in-progress false; pinned by tests/test_lease.py), so a ``github:`` holder seen by a GitHub run has
    finished (it died, or its push failed): stale. A re-run attempt, a queued re-dispatch or the 14:45 run then
    trades instead of finishing green doing nothing. ``fallback:`` holders: unknown (TTL decides)."""
    return False if str(cur.get("holder", "")).startswith("github:") else None



def _git_in(root: Path) -> Git:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=120)
    return git


def _resync(git: Git, branch: str, remote: str) -> Callable[[], bool]:
    def go() -> bool:
        if git("fetch", "-q", remote, f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}").returncode:
            return False
        if git(*IDENT, "rebase", "-q", f"{remote}/{branch}").returncode:
            git("rebase", "--abort")
            return False
        return True
    return go


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="alpha_bot.ops.lease")
    ap.add_argument("cmd", choices=("claim", "release"))
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--key", required=True)
    ap.add_argument("--holder", required=True)
    ap.add_argument("--ttl-min", type=float, default=30.0)
    ap.add_argument("--branch", default="paper-reports")
    ap.add_argument("--github-output", action="store_true")
    ap.add_argument("--now", type=datetime.fromisoformat, default=None, help="clock override (tests)")
    ap.add_argument("--deadline-s", type=float, default=75.0,
                    help="stop retrying a rejected claim after this long (fail open); < the step's timeout")
    a = ap.parse_args(argv)
    clock = (lambda: a.now) if a.now else (lambda: datetime.now(UTC))
    if a.cmd == "release":
        try:
            print(f"lease {a.key}: " + ("released" if release(a.root, a.key, a.holder, clock())
                                        else "not ours (nothing to release)"))
        except Exception as e:  # noqa: BLE001 - never fail the commit step
            print(f"lease {a.key}: release failed ({e})")
        return 0
    run = True
    try:
        git = _git_in(a.root)
        r = claim(a.root, [a.key], a.holder, ttl=timedelta(minutes=a.ttl_min), git=git,
                  resync=_resync(git, a.branch, "origin"), branch=a.branch, now=clock,
                  base_sleep=float(os.environ.get("LEASE_SLEEP_S") or 2.0), alive=github_holder_finished,
                  deadline_s=a.deadline_s)[a.key]
        run = r.status != "held"
        msg = f"lease {a.key}: {r.status}: {r.why}"
        if r.status == "held":
            msg += " -> another runner is trading this slot now; this run does nothing"
        elif r.status == "unavailable":
            msg += " -> running without a lease (fail open)"
    except Exception as e:  # noqa: BLE001 - fail open
        msg = f"lease {a.key}: error ({type(e).__name__}: {e}) -> running without a lease (fail open)"
    print(("::notice::" if not run else "") + msg)
    out = os.environ.get("GITHUB_OUTPUT")
    if a.github_output and out:
        with open(out, "a") as fh:
            fh.write(f"run={'true' if run else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
