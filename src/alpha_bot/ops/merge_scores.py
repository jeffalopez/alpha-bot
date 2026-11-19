"""Daily strict merge of score-only PRs (``python -m alpha_bot.ops.fallback merge-scores [--dry-run]``).

The AI routines (``ops/routines/ai_analyst.md``, ``ai_analyst_next400.md``, ``fed_reader.md``) push one dated score
file per run on their own branch and open a (draft) PR; they never merge. The Fed reader's signal lasts 21 days
(prereg ``forward_fed_reader_2026-11.md`` P3: median merge latency ≤ 2 business days), so waiting for weekly
maintenance loses most of it. launchd (``ops/launchd/com.alphabot.fallback.merge-scores.plist``) runs this on weekday
evenings after the routines; weekly maintenance step 5b stays as the backup.

An open PR on ``jeffalopez/alpha-bot`` whose head branch is ``research/fed-scores-<date>``,
``research/ai-scores-<date>`` or ``research/ai-scores-next400-<date>`` is merged only if ALL of these hold:

- base ``main``; head branch in this same repo (no fork);
- its changes vs the merge base with ``main`` are exactly one ADDED ``<dir>/<date>.jsonl`` (``research/fed_scores``,
  ``research/ai_scores``, ``research/ai_scores_next400``; ``<date>`` = the branch's) that is not on ``main`` yet,
  plus optionally ``ISSUES.md`` where exactly one line changes: the routine's own ``- <prefix>: ...`` line in
  *Research inbox* (``fed-reader``, ``ai-analyst``, ``ai-analyst-next400``), replaced or added, and ISSUES.md stays
  ≤ 40,000 characters;
- the repo's validator (``python -m alpha_bot.research.{fed_scores|ai_scores} validate``), run from the fallback's
  code clone (the verified release of ``main``, never the PR's code) on the file's bytes read from the PR head via
  the API, exits 0 and the file has at least one row;
- GitHub says it is mergeable (no conflict).

Then (a draft is first marked ready for review) it is merged with a normal merge commit
(``PUT .../pulls/<n>/merge``, ``merge_method=merge``, ``sha`` = the validated head, so a push after the checks makes
the merge fail instead of merging unchecked bytes). No force, no admin bypass. Oldest date first. Any failed check,
conflict or API error leaves the PR open, logs why, and moves on; the next scheduled start looks again (no retry
loop). PR contents are untrusted data: nothing from the PR is executed; the file is written to a fresh temp dir that
holds only that file, and the validator runs there with a minimal environment (no secrets). Idempotent: a merged PR is
no longer open, and a score file already on ``main`` is never merged again.

**Pushed score branch with no PR** (2026-11-13: the FWD-AI-1 routine pushed ``research/ai-scores-2026-11-13`` but its
PR step never ran, so nothing merged it): before merging, every ``research/<kind>-<date>`` branch of this repo dated
within ``ORPHAN_MAX_AGE_DAYS`` that has NO pull request in any state (a closed one is a deliberate decision and is
left alone) and whose score file is not on ``main`` goes through the same ``check`` (same diff rules, same validator
on the branch head's bytes). Only if it passes is a PR opened for it (``POST .../pulls``, not a draft); it then
goes through the normal merge path above in the same run, re-checked. A failed check opens nothing and is logged.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import tempfile
import time as _time
import urllib.error
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

log = logging.getLogger("alpha_bot.fallback")

REPO_SLUG = "jeffalopez/alpha-bot"
API = "https://api.github.com"
BRANCH_RE = re.compile(r"^research/(fed-scores|ai-scores-next400|ai-scores)-(\d{4}-\d{2}-\d{2})$")


@dataclass(frozen=True)
class Kind:
    directory: str        # score files: <directory>/<date>.jsonl
    inbox: str            # ISSUES.md Research-inbox line prefix: "- <inbox>: "
    validator: str        # module with a `validate <file>` CLI


KINDS = {
    "fed-scores": Kind("research/fed_scores", "fed-reader", "alpha_bot.research.fed_scores"),
    "ai-scores": Kind("research/ai_scores", "ai-analyst", "alpha_bot.research.ai_scores"),
    "ai-scores-next400": Kind("research/ai_scores_next400", "ai-analyst-next400", "alpha_bot.research.ai_scores"),
}
ISSUES = "ISSUES.md"
ISSUES_MAX_CHARS = 40_000
MAX_SCORE_BYTES = 20 * 1024 * 1024
MAX_INBOX_LINE = 400
MERGEABLE_POLLS = 4          # GitHub computes `mergeable` lazily (null at first)
MERGEABLE_WAIT_S = 3.0
ORPHAN_MAX_AGE_DAYS = 30     # a score branch older than this with no PR is left for a human-led session

Validator = Callable[[str, bytes, str], tuple[int, str]]     # (module, file bytes, date) -> (exit code, output)


# ====================================================================== GitHub API (token never logged)
class GithubApi:
    """The few REST/GraphQL calls this needs. Errors raise (``urllib.error.HTTPError`` etc.); callers catch."""

    def __init__(self, slug: str, token: str, timeout: float = 30) -> None:
        self.slug, self._token, self.timeout = slug, token, timeout

    def _call(self, method: str, url: str, body: dict | None = None,
              accept: str = "application/vnd.github+json") -> bytes:
        import urllib.request

        headers = {"Authorization": f"Bearer {self._token}", "Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 - fixed https://api.github.com URL
            return r.read()

    def _json(self, method: str, path: str, body: dict | None = None):
        return json.loads(self._call(method, f"{API}{path}", body).decode() or "null")

    def open_pulls(self) -> list[dict]:
        out: list[dict] = []
        for page in range(1, 6):
            got = self._json("GET", f"/repos/{self.slug}/pulls?state=open&base=main&per_page=100&page={page}")
            out += got or []
            if not got or len(got) < 100:
                break
        return out

    def score_branches(self) -> list[tuple[str, str]]:
        """(branch, head sha) for every ``research/...`` branch of this repo (matching-refs, paged)."""
        got: list = []
        for page in range(1, 11):
            batch = self._json("GET", f"/repos/{self.slug}/git/matching-refs/heads/research/?per_page=100&page={page}")
            got += batch or []
            if not batch or len(batch) < 100:
                break
        return [(str(r["ref"]).removeprefix("refs/heads/"), str((r.get("object") or {}).get("sha") or ""))
                for r in got if isinstance(r, dict) and str(r.get("ref", "")).startswith("refs/heads/")]

    def pulls_for_branch(self, branch: str) -> list[dict]:
        """Every PR (open, closed or merged) whose head is ``branch`` of this repo."""
        owner = self.slug.split("/")[0]
        q = urllib.parse.urlencode({"state": "all", "head": f"{owner}:{branch}", "per_page": 100})
        return self._json("GET", f"/repos/{self.slug}/pulls?{q}") or []

    def create_pull(self, branch: str, title: str, body: str) -> dict:
        return self._json("POST", f"/repos/{self.slug}/pulls",
                          {"title": title, "head": branch, "base": "main", "body": body, "draft": False})

    def pull(self, number: int) -> dict:
        return self._json("GET", f"/repos/{self.slug}/pulls/{number}")

    def compare(self, base: str, head: str) -> dict:
        return self._json("GET", f"/repos/{self.slug}/compare/{urllib.parse.quote(base)}...{urllib.parse.quote(head)}")

    def file(self, path: str, ref: str) -> bytes | None:
        """Raw bytes of ``path`` at ``ref``; None if it doesn't exist there."""
        url = f"{API}/repos/{self.slug}/contents/{urllib.parse.quote(path)}?ref={urllib.parse.quote(ref)}"
        try:
            return self._call("GET", url, accept="application/vnd.github.raw")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def mark_ready(self, node_id: str) -> None:
        q = "mutation($id: ID!) { markPullRequestReadyForReview(input: {pullRequestId: $id}) { clientMutationId } }"
        res = json.loads(self._call("POST", f"{API}/graphql", {"query": q, "variables": {"id": node_id}}).decode())
        if res.get("errors"):
            raise RuntimeError(f"markPullRequestReadyForReview: {str(res['errors'])[:200]}")

    def merge(self, number: int, sha: str) -> tuple[bool, str]:
        try:
            res = self._json("PUT", f"/repos/{self.slug}/pulls/{number}/merge", {"merge_method": "merge", "sha": sha})
        except urllib.error.HTTPError as e:      # 405 not mergeable, 409 head moved, 422 ...
            return False, f"HTTP {e.code}"
        return bool(res and res.get("merged")), str((res or {}).get("sha") or (res or {}).get("message", ""))[:80]


# ====================================================================== validator (main's code, PR's bytes)
def subprocess_validator(python: Path, code_src: Path, timeout: float = 120) -> Validator:
    """Run ``python -m <module> validate <tmp>/<date>.jsonl`` with ``PYTHONPATH=<code_src>`` (the fallback's clone of
    the verified ``main``). cwd is a fresh temp dir holding only the score file, so nothing the PR wrote can be
    imported; the environment carries no secrets."""
    def run(module: str, data: bytes, day: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory(prefix="merge-scores-") as d:
            f = Path(d) / f"{day}.jsonl"
            f.write_bytes(data)
            env = {"PATH": "/usr/bin:/bin", "HOME": d, "PYTHONPATH": str(code_src), "PYTHONDONTWRITEBYTECODE": "1",
                   "LANG": "en_US.UTF-8"}
            try:
                p = subprocess.run([str(python), "-m", module, "validate", str(f)], cwd=d, env=env,
                                   capture_output=True, text=True, timeout=timeout)
            except (OSError, subprocess.SubprocessError) as e:
                return 99, f"validator did not run: {type(e).__name__}"
            return p.returncode, (p.stdout + p.stderr).strip()
    return run


# ====================================================================== checks
def _inbox_span(lines: list[str]) -> tuple[int, int] | None:
    start = next((i for i, s in enumerate(lines) if s.startswith("### Research inbox")), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    return start, end


def inbox_problem(old: str, new: str, prefix: str) -> str | None:
    """None if ``new`` differs from ``old`` in exactly one line: the ``- <prefix>: `` line in *Research inbox*,
    replaced (the old line had the same prefix) or added. Lines split on ``\\n`` only, so a CR or a trailing-newline
    change counts as a change."""
    if len(new) > ISSUES_MAX_CHARS:
        return f"ISSUES.md would be {len(new)} chars (> {ISSUES_MAX_CHARS})"
    a, b = old.split("\n"), new.split("\n")
    ops = [o for o in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    want = f"- {prefix}: "
    if len(ops) != 1:
        return f"ISSUES.md: {len(ops)} changed regions (only the one `{want.strip()}` inbox line may change)"
    tag, i1, i2, j1, j2 = ops[0]
    if tag not in ("replace", "insert") or j2 - j1 != 1 or i2 - i1 > 1:
        return f"ISSUES.md: {tag} of {i2 - i1} line(s) by {j2 - j1} (only one inbox line may change)"
    line = b[j1]
    if not line.startswith(want) or "\r" in line or len(line) > MAX_INBOX_LINE:
        return f"ISSUES.md: changed line is not a `{want.strip()}` inbox line"
    if tag == "replace" and not a[i1].startswith(want):
        return f"ISSUES.md: replaces a line that is not the `{want.strip()}` line"
    span = _inbox_span(b)
    if span is None or not span[0] < j1 < span[1]:
        return "ISSUES.md: the changed line is outside *Research inbox*"
    return None


@dataclass
class Candidate:
    number: int
    branch: str
    kind: str
    day: str
    sha: str
    pr: dict


def candidates(pulls: list[dict]) -> list[Candidate]:
    """Score PRs by branch name, oldest date first (fed, ai, next400 on the same date: name order)."""
    out = []
    for pr in pulls:
        ref = str((pr.get("head") or {}).get("ref") or "")
        m = BRANCH_RE.match(ref)
        if not m:
            continue
        try:
            date.fromisoformat(m.group(2))
        except ValueError:
            continue
        out.append(Candidate(int(pr["number"]), ref, m.group(1), m.group(2), str(pr["head"].get("sha") or ""), pr))
    return sorted(out, key=lambda c: (c.day, c.branch, c.number))


def check(api, c: Candidate, slug: str, validate: Validator) -> str | None:
    """None if the PR may be merged, else why not. Reads only through the API; executes nothing from the PR."""
    pr, k = c.pr, KINDS[c.kind]
    if pr.get("state") != "open":
        return f"state {pr.get('state')}"
    base = pr.get("base") or {}
    if base.get("ref") != "main" or (base.get("repo") or {}).get("full_name") != slug:
        return "base is not main of this repo"
    head_repo = (pr.get("head") or {}).get("repo") or {}
    if head_repo.get("full_name") != slug or head_repo.get("fork"):
        return f"head is from another repo ({head_repo.get('full_name') or 'deleted'}): forks are never merged"
    if not re.fullmatch(r"[0-9a-f]{40}", c.sha):
        return "no head sha"
    cmp = api.compare("main", c.sha)
    base_sha = str(((cmp or {}).get("merge_base_commit") or {}).get("sha") or "")
    files = (cmp or {}).get("files")
    if not base_sha or not isinstance(files, list):
        return "compare with main returned no merge base / file list"
    score = f"{k.directory}/{c.day}.jsonl"
    changed = {str(f.get("filename")): str(f.get("status")) for f in files}
    renamed_from = [f.get("previous_filename") for f in files if f.get("previous_filename")]
    extra = sorted(set(changed) - {score, ISSUES}) + [f"{p} (renamed)" for p in renamed_from]
    if extra:
        return f"changes other files: {', '.join(extra[:5])}{' ...' if len(extra) > 5 else ''}"
    if changed.get(score) != "added":
        return f"{score} is not a new file ({changed.get(score, 'not in the diff')})"
    if ISSUES in changed and changed[ISSUES] != "modified":
        return f"ISSUES.md {changed[ISSUES]}"
    if api.file(score, "main") is not None:
        return f"{score} already exists on main (score files are append-only)"
    data = api.file(score, c.sha)
    if data is None:
        return f"{score} missing at head"
    if len(data) > MAX_SCORE_BYTES:
        return f"{score} is {len(data)} bytes (> {MAX_SCORE_BYTES})"
    try:
        rows = [ln for ln in data.decode("utf-8").split("\n") if ln.strip()]
    except UnicodeDecodeError:
        return f"{score} is not UTF-8"
    if not rows:
        return f"{score} has no rows"
    if ISSUES in changed:
        old, new = api.file(ISSUES, base_sha), api.file(ISSUES, c.sha)
        if old is None or new is None:
            return "ISSUES.md unreadable at merge base / head"
        try:
            why = inbox_problem(old.decode("utf-8"), new.decode("utf-8"), k.inbox)
        except UnicodeDecodeError:
            return "ISSUES.md is not UTF-8"
        if why:
            return why
    rc, out = validate(k.validator, data, c.day)
    if rc != 0:
        tail = " | ".join(out.splitlines()[-3:])[:300]
        return f"validator {k.validator} exit {rc}: {tail}"
    return None


# ====================================================================== pushed branch, no PR
ORPHAN_BODY = """The routine pushed `{branch}` but no pull request was opened for it (its PR step did not run).
`merge-scores` opened this one after the same checks it applies before every merge: the branch adds only
`{score}` (plus at most its own *Research inbox* line), the file is not on `main` yet, and
`python -m {validator} validate` (the verified release's code) passed on the branch head's bytes ({sha}).
It is merged by the normal score-PR path, re-checked.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
"""


def open_orphans(api, slug: str, validate: Validator, open_heads: set[str], *, dry_run: bool = False,
                 today: date | None = None) -> tuple[list[dict], list[dict]]:
    """(new PR dicts, log records) for pushed score branches that never got a PR and pass ``check``.
    One branch's failure never stops the next; nothing is opened for a branch that fails any check."""
    today = today or date.today()
    tag = f"merge-scores{' [dry-run]' if dry_run else ''}"
    created, records = [], []
    for branch, sha in sorted(api.score_branches()):
        m = BRANCH_RE.match(branch)
        if not m or branch in open_heads:
            continue
        try:
            day = date.fromisoformat(m.group(2))
        except ValueError:
            continue
        if not 0 <= (today - day).days <= ORPHAN_MAX_AGE_DAYS:
            continue
        k = KINDS[m.group(1)]
        score = f"{k.directory}/{m.group(2)}.jsonl"
        rec = {"number": None, "branch": branch}
        try:
            if api.file(score, "main") is not None:
                continue                               # already merged (the usual case for an old branch)
            if api.pulls_for_branch(branch):
                continue                               # a PR exists or was closed on purpose: never reopen
            pseudo = {"state": "open", "base": {"ref": "main", "repo": {"full_name": slug}},
                      "head": {"ref": branch, "sha": sha, "repo": {"full_name": slug, "fork": False}}}
            why = check(api, Candidate(0, branch, m.group(1), m.group(2), sha, pseudo), slug, validate)
            if why is not None:
                rec["result"] = f"no PR, none opened: {why}"
            elif dry_run:
                rec["result"] = "no PR: checks passed: would open one and merge it"
            else:
                title = f"research({m.group(1)}): {m.group(2)} (PR opened by merge-scores)"
                pr = api.create_pull(branch, title, ORPHAN_BODY.format(
                    branch=branch, score=score, validator=k.validator, sha=sha))
                created.append(pr)
                rec["result"] = f"no PR: opened #{pr.get('number')}"
        except Exception as e:  # noqa: BLE001 - API error on this branch: nothing opened, look again next start
            rec["result"] = f"no PR, none opened: error {type(e).__name__} {getattr(e, 'code', '') or ''}".strip()
        log.info("%s: %s: %s", tag, branch, rec["result"])
        records.append(rec)
    return created, records


# ====================================================================== run
def merge_all(api, slug: str, validate: Validator, *, dry_run: bool = False,
              sleep: Callable[[float], None] = _time.sleep, today: date | None = None) -> list[dict]:
    """Open PRs for valid score branches that have none, then check and merge every open score PR once. Never
    raises for one PR's failure."""
    tag = f"merge-scores{' [dry-run]' if dry_run else ''}"
    results = []
    pulls = api.open_pulls()
    try:
        heads = {str((p.get("head") or {}).get("ref") or "") for p in pulls}
        created, results = open_orphans(api, slug, validate, heads, dry_run=dry_run, today=today)
        pulls = pulls + created
    except Exception as e:  # noqa: BLE001 - branch listing failed: merging open PRs still goes ahead
        log.warning("%s: listing score branches failed (%s %s)", tag, type(e).__name__, getattr(e, "code", "") or "")
    cands = candidates(pulls)
    if not cands:
        log.info("%s: no open score PRs", tag)
    for c in cands:
        rec = {"number": c.number, "branch": c.branch}
        try:
            why = check(api, c, slug, validate)
            if why is None:
                why, merged = _merge(api, c, dry_run, sleep)
                rec["result"] = merged
            if why is not None:
                rec["result"] = f"left open: {why}"
        except Exception as e:  # noqa: BLE001 - API/network error on this PR: leave it, look again next start
            rec["result"] = f"left open: error {type(e).__name__} {getattr(e, 'code', '') or ''}".strip()
        log.info("%s: #%s %s: %s", tag, c.number, c.branch, rec["result"])
        results.append(rec)
    return results


def _merge(api, c: Candidate, dry_run: bool, sleep: Callable[[float], None]) -> tuple[str | None, str]:
    """(why not, None) or (None, result)."""
    pr: dict = {}
    for i in range(MERGEABLE_POLLS):
        pr = api.pull(c.number)
        if pr.get("mergeable") is not None:
            break
        if i + 1 < MERGEABLE_POLLS:
            sleep(MERGEABLE_WAIT_S)
    if str((pr.get("head") or {}).get("sha")) != c.sha:
        return "head changed while checking", ""
    if pr.get("mergeable") is None:
        return "GitHub has not computed mergeability yet", ""
    if pr.get("mergeable") is False:
        return f"merge conflict (mergeable_state {pr.get('mergeable_state')})", ""
    if dry_run:
        return None, "checks passed: would merge" + (" (after marking ready)" if pr.get("draft") else "")
    if pr.get("draft"):
        api.mark_ready(str(pr.get("node_id")))
    ok, detail = api.merge(c.number, c.sha)
    if not ok:
        return f"merge refused ({detail})", ""
    return None, f"merged ({detail})"


def run(paths, *, dry_run: bool = False, api=None, validate: Validator | None = None, slug: str = REPO_SLUG,
        sleep: Callable[[float], None] = _time.sleep) -> dict:
    """The ``merge-scores`` subcommand: DISABLE file, its own lock (never blocks a trading phase), token, merge."""
    from alpha_bot.ops.fallback import LockBusy, _gh_token, instance_lock

    if (paths.home / "DISABLE").exists():
        log.info("merge-scores: %s exists; fallback disabled", paths.home / "DISABLE")
        return {"status": "disabled"}
    try:
        with instance_lock(paths.home / "merge-scores.lock"):
            if api is None:
                token = _gh_token()
                if not token:
                    log.warning("merge-scores: no gh token; nothing checked")
                    return {"status": "no_token"}
                api = GithubApi(slug, token)
            v = validate or subprocess_validator(paths.python, paths.code / "src")
            try:
                results = merge_all(api, slug, v, dry_run=dry_run, sleep=sleep)
            except Exception as e:  # noqa: BLE001 - listing failed (network): nothing done, next start retries
                log.warning("merge-scores: listing open PRs failed (%s %s)", type(e).__name__,
                            getattr(e, "code", "") or "")
                return {"status": "error"}
    except LockBusy as e:
        log.info("merge-scores: %s; exiting", e)
        return {"status": "busy"}
    return {"status": "ok", "prs": results}
