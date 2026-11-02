"""Verified-release pointer: which commit of the code the trading jobs run.

    python3 src/alpha_bot/ops/release.py resolve [--requested REF] [--github-output] [--record FILE]

Continuous development lands on ``main`` all day; trading must not run whatever was merged a minute before
its cron. ``.github/workflows/release.yml`` verifies main (weekdays pre-market, on dispatch, and on pushes
that edit a workflow file; ruff, the full pytest suite, a dry
run of every trading slot, both day-trade labs, the virtual forward tests, the monitor, combined health and
the dashboard, each slot with its own keys, read-only at the broker) and only if ALL of them pass, its
``promote`` job (scripts/promote_release.sh) pushes, in ONE atomic push:

- ``refs/tags/release/history/<UTC yyyymmddTHHMMSSZ>-run<run id>`` -> the commit (lightweight tag, append-only:
  never moved or deleted; this is the green release record: sha, time, run id);
- ``refs/tags/last-green`` -> the same commit (annotated, force-moved: the one allowed force push, tags only).

Every trading job (paper-trade, daylab, monitor, optional; the Mac fallback too) asks this module which
commit to run, then checks out exactly that sha (never the moving tag name, so a promote that lands while a
job starts can't split it between two commits). Rules (``choose``), in order:

1. a manual ``ref`` (workflow_dispatch input other than ``last-green``) is used as is (LOG ``manual_ref``);
2. ``last-green`` exists and its commit has a green release record -> that commit (a rollback to an older
   recorded commit is respected);
3. ``last-green`` is missing (not seeded yet, or deleted) or points to a commit with NO record (moved by hand,
   tampered) -> the newest recorded commit (LOG ``tag_missing`` / ``tag_unrecorded``);
4. no record at all -> ``main`` HEAD, loudly (LOG ``no_green_release``): before the first seed only;
5. the remote can't be read at all -> ``last-green`` by name (checkout fails if it doesn't exist: the job
   fails rather than silently running untested code) (LOG ``resolve_failed``).

Verification is by recorded sha (the history tags), not by asking the Actions API about the run id: the
trading jobs' tokens have no ``actions`` scope, and anyone able to move the tag could also write a record,
so an API check would add a dependency without adding protection. What it does catch: a tag moved by hand
(``git tag -f last-green HEAD``), a deleted tag, an unseeded repo.

``hold``: ``last-green``'s annotation starts ``rollback:`` (scripts/rollback_release.sh), so release.yml promotes
nothing on its own until a deliberate dispatch -> LOG ``release_hold`` (read from the tag the job just fetched:
no API call). A failed release run is reported by the monitor (monitor/combined.py ``release_failed``).

``stuck``: the release in use is older than ``STUCK_DAYS`` while ``main`` has moved on (every later push
failed its checks, or was budget-skipped for days) -> LOG ``release_stuck``. Each trading job writes its
result (``--record``) to ``release/used/<job>.json`` on paper-reports; monitor/combined.py puts them in
``health.json`` -> ``release`` and the dashboard.

Standard library only, no package imports: the workflows run it with the runner's ``python3`` before any
install, from the ``last-green`` commit's own copy when there is one (so a broken edit of this file on main
can't stop trading).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TAG = "last-green"
TAG_REF = f"refs/tags/{TAG}"
HISTORY_PREFIX = "refs/tags/release/history/"
MAIN_REF = "refs/heads/main"
STUCK_DAYS = 3
RECORD_RE = re.compile(r"^refs/tags/release/history/(\d{8}T\d{6}Z)-run(\d+)$")

Runner = Callable[[list[str]], str]


def record_name(at: datetime, run_id: int | str) -> str:
    """The history tag name for a release promoted at ``at`` by Actions run ``run_id``."""
    return f"release/history/{at.astimezone(UTC):%Y%m%dT%H%M%SZ}-run{run_id}"


def parse_ls_remote(text: str) -> dict[str, str]:
    """``git ls-remote`` output -> {ref: sha}; annotated tags resolve to their commit (the ``^{}`` line)."""
    raw: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.strip().split("\t")
        if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{40}", parts[0]):
            raw[parts[1]] = parts[0]
    out = {k: v for k, v in raw.items() if not k.endswith("^{}")}
    for k, v in raw.items():
        if k.endswith("^{}"):
            out[k[:-3]] = v                 # peeled: the commit an annotated tag points to
    return out


def records(refs: dict[str, str]) -> list[dict[str, Any]]:
    """Green release records, oldest first."""
    out = []
    for ref, sha in refs.items():
        m = RECORD_RE.match(ref)
        if m:
            at = datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            out.append({"name": ref.removeprefix("refs/tags/"), "sha": sha, "at": at.isoformat(timespec="seconds"),
                        "run_id": int(m.group(2))})
    return sorted(out, key=lambda r: (r["at"], r["run_id"]))


def _alert(aid: str, detail: str) -> dict[str, str]:
    return {"id": aid, "tier": "LOG", "detail": detail}


def choose(refs: dict[str, str] | None, requested: str | None = None, now: datetime | None = None,
           tag_subject: str | None = None) -> dict[str, Any]:
    """Which code a trading job runs. ``refs`` = parsed ls-remote of origin (None: the remote was unreadable);
    ``tag_subject`` = the first line of ``last-green``'s annotation, when known (rollback hold)."""
    now = now or datetime.now(UTC)
    req = (requested or "").strip() or TAG
    out: dict[str, Any] = {"requested": req, "at": now.astimezone(UTC).isoformat(timespec="seconds"),
                           "ref": None, "sha": None, "source": None, "record": None, "tag_sha": None,
                           "main_sha": None, "age_days": None, "tag_subject": tag_subject, "alerts": []}
    if req != TAG:
        out.update(ref=req, source="manual")
        out["alerts"].append(_alert("manual_ref", f"manual run on {req!r} (workflow_dispatch input), not {TAG}"))
        return out
    if refs is None:
        out.update(ref=TAG, source="unresolved")
        out["alerts"].append(_alert("resolve_failed", f"could not read the remote's refs: checking out {TAG} by "
                                    "name, unverified (the job fails if it doesn't exist)"))
        return out
    recs = records(refs)
    tag_sha, main_sha = refs.get(TAG_REF), refs.get(MAIN_REF)
    out.update(tag_sha=tag_sha, main_sha=main_sha)
    by_sha = {r["sha"]: r for r in recs}            # later records win: the newest record of that commit
    if tag_sha and tag_sha in by_sha:
        out.update(sha=tag_sha, source="last-green", record=by_sha[tag_sha])
    elif recs:
        newest = recs[-1]
        aid, why = (("tag_unrecorded", f"{TAG} points to {tag_sha[:12]}, which has no green release record "
                     "(moved by hand?)") if tag_sha else ("tag_missing", f"no {TAG} tag (deleted?)"))
        out.update(sha=newest["sha"], source="newest-record", record=newest)
        out["alerts"].append(_alert(aid, f"{why}: using the newest green record {newest['name']} "
                                         f"({newest['sha'][:12]})"))
    elif main_sha:
        out.update(sha=main_sha, source="main-fallback")
        out["alerts"].append(_alert("no_green_release", f"no {TAG} tag and no green release record: running main "
                                    f"HEAD {main_sha[:12]} UNVERIFIED (seed it: README 'How updates reach trading')"))
    else:
        out.update(ref=TAG, source="unresolved")
        out["alerts"].append(_alert("resolve_failed", "neither a release nor main found on the remote"))
        return out
    out["ref"] = out["sha"]
    if out["source"] == "last-green" and (tag_subject or "").startswith("rollback:"):
        out["alerts"].append(_alert("release_hold", f"rollback hold: {tag_subject.strip()[:200]}. Nothing is "
                                    "promoted until a fix is on main and release.yml is dispatched "
                                    "(gh workflow run release.yml)"))
    rec = out["record"]
    if rec:
        age = (now - datetime.fromisoformat(rec["at"])).total_seconds() / 86400
        out["age_days"] = round(age, 2)
        if age > STUCK_DAYS and main_sha and main_sha != out["sha"]:
            out["alerts"].append(_alert("release_stuck", f"trading runs a release {age:.1f} days old while main "
                                        f"({main_sha[:12]}) has moved on: release.yml has not promoted anything "
                                        f"for > {STUCK_DAYS} days (failing checks? budget?)"))
    return out


def git_runner(cwd: str | Path | None = None, git: str = "git") -> Runner:
    def run(args: list[str]) -> str:
        return subprocess.run([git, *args], cwd=cwd, capture_output=True, text=True, check=True, timeout=120).stdout
    return run


def remote_refs(run: Runner, remote: str = "origin", tries: int = 3, sleep: Callable[[float], None] = time.sleep,
                log: Callable[[str], None] = print) -> dict[str, str] | None:
    """origin's branches and tags (annotated tags peeled), or None if it can't be read after ``tries``."""
    for i in range(tries):
        try:
            return parse_ls_remote(run(["ls-remote", "--heads", "--tags", remote]))
        except Exception as e:  # noqa: BLE001 - any failure to read the remote: retry, then report None
            log(f"[release] ls-remote {remote} failed ({type(e).__name__}); try {i + 1}/{tries}")
            if i + 1 < tries:
                sleep(5 * (i + 1))
    return None


def local_tag_subject(run: Runner, tag_sha: str | None) -> str | None:
    """The annotation subject of the LOCAL ``last-green`` (the workflow step fetched it just before), only if it
    peels to ``tag_sha`` (the remote's): a stale local tag says nothing. None if unknown."""
    if not tag_sha:
        return None
    try:
        out = run(["for-each-ref", "--format=%(*objectname) %(contents:subject)", TAG_REF]).strip()
    except Exception:  # noqa: BLE001 - informational only: never stop a trading job over it
        return None
    peeled, _, subject = out.partition(" ")
    return subject if peeled == tag_sha else None


def resolve(run: Runner, requested: str | None = None, now: datetime | None = None, remote: str = "origin",
            sleep: Callable[[float], None] = time.sleep, log: Callable[[str], None] = print) -> dict[str, Any]:
    refs = None if (requested or "").strip() not in ("", TAG) else remote_refs(run, remote, sleep=sleep, log=log)
    subject = local_tag_subject(run, (refs or {}).get(TAG_REF))
    return choose(refs, requested, now, tag_subject=subject)


def describe(c: dict[str, Any]) -> str:
    rec = c.get("record") or {}
    return (f"[release] code ref {c['ref']} (source {c['source']}"
            + (f", record {rec.get('name')}, {c.get('age_days')} days old" if rec else "") + ")")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("resolve", help="which commit to run (prints it; --github-output: ref=, sha=, source=)")
    r.add_argument("--requested", default="", help=f"workflow_dispatch input (empty = {TAG})")
    r.add_argument("--remote", default="origin")
    r.add_argument("--github-output", action="store_true")
    r.add_argument("--record", default=None, help="write the result as JSON here (release/used/<job>.json)")
    r.add_argument("--job", default=os.environ.get("RELEASE_JOB", ""))
    a = p.parse_args(argv)
    c = resolve(git_runner(), a.requested, remote=a.remote)
    c["job"] = a.job
    print(describe(c))
    for al in c["alerts"]:
        level = "warning" if al["id"] in ("manual_ref", "release_stuck", "release_hold") else "error"
        print(f"::{level} title=Release ref ({al['id']})::{al['detail']}")
    if a.github_output and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"ref={c['ref']}\nsha={c['sha'] or ''}\nsource={c['source']}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(describe(c) + "\n")
    if a.record:
        Path(a.record).write_text(json.dumps(c, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
