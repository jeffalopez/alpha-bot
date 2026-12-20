"""Is GitHub refusing to start this repo's Actions jobs (billing block)?

2026-12-16: the account ran out of included Actions minutes (the cap is account-wide, other repos count). From then on
every run of every workflow "failed" within seconds: each job concluded ``failure`` with no steps and the annotation
"The job was not started because recent account payments have failed or your spending limit needs to be increased".
Nothing was wrong with the bot, and the Mac's local runs traded every session, but:

- every dispatch (cloud routines + the Mac, ~10 a day) created another dead run and another failure email to Jeff;
- release.yml could not verify anything, so ``last-green`` froze while main moved on.

``actions_blocked`` recognises exactly that shape, from the newest completed run only (3 small API calls):

    (True, why)   the newest completed run was refused for billing: dispatching is pointless
    (False, "")   the newest completed run started its jobs normally
    (None, why)   can't tell (no token, API error, nothing recent, unexpected response)

Callers treat only ``True`` as blocked. The block ends by itself: GitHub's own crons (paper-trade, monitor, release)
keep firing, so the first run after the minutes reset starts normally, becomes the newest run, and dispatching
resumes. A newest run older than ``STALE`` is "can't tell", so a quiet repo always probes again.

stdlib only (the cloud dispatcher and the keyless gates import nothing else). ``python -m alpha_bot.ops.gh_block``
exits 0 when blocked, 1 when not or unknown (scripts/local_release.sh --only-when-blocked).
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

BILLING_MARKS = ("payments have failed", "spending limit")
STALE = timedelta(days=4)      # spans a weekend: Friday's refusal still counts on Monday morning
API = "https://api.github.com"


def _refused(job: dict) -> bool:
    """A job GitHub never started: failed, with no step at all."""
    return job.get("conclusion") == "failure" and not job.get("steps")


def actions_blocked(slug: str | None, token: str | None, get: Callable[[str, str], Any],
                    now: datetime | None = None) -> tuple[bool | None, str]:
    if not slug:
        return None, "no GitHub repo"
    if not token:
        return None, "no token"
    now = now or datetime.now(UTC)
    try:
        data = get(f"{API}/repos/{slug}/actions/runs?status=completed&per_page=5", token)
        runs = data.get("workflow_runs") if isinstance(data, dict) else None
        if not isinstance(runs, list) or not runs or not isinstance(runs[0], dict):
            return None, "no completed run to judge from"
        run = runs[0]
        created = datetime.fromisoformat(str(run.get("created_at")).replace("Z", "+00:00"))
        if now - created > STALE:
            return None, f"newest completed run is {(now - created).days} d old"
        if run.get("conclusion") != "failure" or not run.get("id"):
            return False, ""
        jd = get(f"{API}/repos/{slug}/actions/runs/{run['id']}/jobs?per_page=30", token)
        jobs = [j for j in (jd.get("jobs") if isinstance(jd, dict) else None) or []
                if isinstance(j, dict) and j.get("conclusion") != "skipped"]
        if not jobs or not all(_refused(j) for j in jobs):
            return False, ""
        notes = get(f"{API}/repos/{slug}/check-runs/{jobs[0].get('id')}/annotations", token)
        text = " ".join(str(n.get("message", "")) for n in notes if isinstance(n, dict)) \
            if isinstance(notes, list) else ""
    except Exception as e:  # noqa: BLE001 - unknown is never "blocked"
        return None, f"GitHub API {type(e).__name__} {getattr(e, 'code', '') or ''}".strip()
    if any(m in text for m in BILLING_MARKS):
        at = f"{created.astimezone(UTC):%m-%d %H:%MZ}"
        return True, f"GitHub Actions is refusing to start jobs (billing: run of {at} was not started)"
    return False, ""


def main(argv: list[str] | None = None) -> int:
    import subprocess

    from alpha_bot.ops import fallback as fb

    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True,
                             timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        url = ""
    blocked, why = actions_blocked(fb.repo_slug(url), fb._gh_token(), fb._github_get)
    print({True: f"blocked: {why}", False: "not blocked", None: f"unknown: {why}"}[blocked])
    return 0 if blocked else 1


if __name__ == "__main__":
    sys.exit(main())
