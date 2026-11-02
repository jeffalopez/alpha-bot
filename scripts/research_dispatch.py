#!/usr/bin/env python3
"""Cloud-safe helper for the autonomous research engineer: validate a prereg, dispatch research-run.yml, wait, fetch.

    python scripts/research_dispatch.py sandbox-run --branch research/<id> --prereg research/prereg/<id>.md [--out D]
    python scripts/research_dispatch.py precheck                                   # 0 = go, 75 = try tomorrow
    python scripts/research_dispatch.py validate --branch research/<id> --prereg research/prereg/<id>.md
    python scripts/research_dispatch.py run      --branch research/<id> --prereg research/prereg/<id>.md [--out DIR]
    python scripts/research_dispatch.py status   --run-id N --prereg research/prereg/<id>.md [--out DIR]
    python scripts/research_dispatch.py open-pr  --branch research/<id> --title T --body-file F

Standard library only (urllib), so it runs in a bare cloud sandbox; the local `validate` step shells out to
`python -m alpha_bot.research.runner validate` (needs the package installed: `pip install -e .`). Token: GH_TOKEN
or GITHUB_TOKEN from the environment, sent only to api.github.com and never printed. Repo: --repo, then
GITHUB_REPOSITORY, then the `origin` remote.

It never pushes, never merges and never touches the default branch.

`sandbox-run` (the DEFAULT venue since 2026-11-02, Jeff: work runs where it costs no Actions minutes) runs the
research runner in the research engineer's own cloud session, the way research-run.yml's runner step does: the same
local checks as `run`, then `python -m alpha_bot.research.runner run <prereg>` with a scrubbed environment (no
GH_TOKEN or any other secret, an EMPTY fresh HOME so every free-data cache is downloaded anew and the research return
store starts empty, CI=true, ALPHA_BOT_RESEARCH_ONLY=1, ALPHA_BOT_RESEARCH_VENUE=routine_sandbox). The runner rebuilds
earlier family members' saved returns from their committed preregs. On success it commits exactly the files the
`publish` job commits (research/results/<id>.md + .json, research/trials.csv, research/prereg_runs.csv) with
`RESULTS_COMMIT`, on the research branch; the routine pushes. Exit 6 = the free data could not be downloaded here:
fall back to `run` (research-run.yml + its budget guard). alpaca_universe preregs need keys: `run` only (exit 2).

`run` (optional venue: research-run.yml on GitHub Actions, spare minutes only) does, in order:

1. **Local checks** (exit 2 on any failure, nothing dispatched): the branch is `research/<id>` and checked out; the
   prereg is `research/prereg/<file>.md`, tracked and clean; the runner's `validate` passes; the branch changes
   ONLY allow-listed paths vs the default branch (strategy code, tests, research/, the three docs; never
   `.github/`, `config/`, the runner, execution or ops code: a dispatched workflow runs the BRANCH's YAML, so a
   branch that edits a workflow could read every secret, reports/security/2026-11_review.md #1) and deletes
   nothing; the local HEAD is exactly the pushed branch head on GitHub.
2. **At most one dispatch per UTC day** (exit 75 if research-run.yml already ran today).
3. **Budget pre-check** (exit 75): `research_run.enabled` in config/budget.yml ON THE DEFAULT BRANCH, then the same
   guard the workflow runs (`alpha_bot.ops.budget.run_check("research", ...)`, SURPLUS tier only). Saves the 1
   billed minute a guard skip costs. The workflow's own guard still decides (`--no-precheck` skips this step).
4. **Dispatch** research-run.yml on the branch, find the new run, poll it (exit 4 on timeout: resume with
   `status --run-id`), classify the result, download the `research-<run id>` artifact into --out (zip entries are
   checked: no absolute paths, no `..`, no symlinks, size cap), print a summary and write <out>/summary.json.

Exit codes (the routine branches on them):
    0   ran: the runner finished (verdict PASS or FAIL is in the results); publish committed them to the branch
    2   refused locally or by the workflow's input check (fix the prereg/branch; nothing ran)
    3   the run failed: runner refused (exit 3 in runner.log) or crashed, the job failed/timed out on Actions, or
        the publish job failed (results are still in --out)
    4   timed out waiting for the run (it may still finish: `status --run-id N`)
    5   GitHub API / network / auth error
    6   sandbox-run only: free data unreachable from this sandbox (network): use `run` instead
    75  try tomorrow: the budget guard said no (or research_run is disabled on main, or already dispatched today)
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

API = "https://api.github.com"
WORKFLOW = "research-run.yml"
RESEARCH_JOB = "research run"
PUBLISH_JOB = "commit results to the research branch"
GUARD_STEP = "Budget guard"
INPUT_STEP = "Validate inputs"
RUNNER_STEP = "Research runner (RESEARCH_ONLY; never trades)"
RC_STEP = "Runner exit code"
GUARD_COST = 25                      # research-run.yml passes --cost 25 to the guard
ROOT = Path(__file__).resolve().parents[1]

EXIT_OK, EXIT_INVALID, EXIT_FAILED, EXIT_TIMEOUT, EXIT_API, EXIT_TRY_TOMORROW = 0, 2, 3, 4, 5, 75
EXIT_NO_DATA = 6
SANDBOX_VENUE = "routine_sandbox"
SANDBOX_TIMEOUT_S = 50 * 60
# The commit `sandbox-run` makes (the publish job's analogue: "research: results for <prereg> (research-run <N>)").
RESULTS_COMMIT = ("research: results for {prereg} ({venue}, code {sha12})\n\n"
                  "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
NETWORK_SIGNS = ("URLError", "ConnectionError", "ConnectTimeout", "ReadTimeout", "NameResolutionError",
                 "Temporary failure in name resolution", "Name or service not known", "Max retries exceeded",
                 "nodename nor servname", "HTTPError: HTTP Error 403", "Network is unreachable", "SSLError",
                 "ProxyError", "RemoteDisconnected")

BRANCH_RE = re.compile(r"^research/[a-z0-9][a-z0-9_-]{1,63}$")
PREREG_RE = re.compile(r"^research/prereg/[A-Za-z0-9._-]+\.md$")
# What a research branch may change (vs the default branch). Everything else needs the main session.
ALLOWED_PREFIXES = ("src/alpha_bot/strategies/", "tests/", "research/")
ALLOWED_FILES = ("ISSUES.md", "ARCHITECTURE.md", "RESEARCH.md")
MAX_ARTIFACT_BYTES = 200 * 1024 * 1024


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode() or "null")


# ===================================================================== transport (never follows redirects)
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102 - stdlib hook
        return None


class UrllibHttp:
    """method, url, headers, body -> Response. Redirects are returned, not followed (the client re-requests the
    Location WITHOUT the Authorization header, so the token never goes to blob storage)."""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self._open = urllib.request.build_opener(_NoRedirect).open

    def __call__(self, method: str, url: str, headers: dict[str, str], body: bytes | None) -> Response:
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with self._open(req, timeout=self.timeout) as r:
                return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
        except urllib.error.HTTPError as e:
            return Response(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b"")


Http = Callable[[str, str, dict[str, str], bytes | None], Response]


class GitHubClient:
    def __init__(self, repo: str, token: str | None, http: Http | None = None,
                 sleep: Callable[[float], None] = time.sleep, retries: int = 3):
        self.repo, self._token, self.http, self.sleep, self.retries = repo, token, http or UrllibHttp(), sleep, retries
        self.requests = 0

    def redact(self, s: str) -> str:
        return s.replace(self._token, "***") if self._token else s

    def _headers(self, auth: bool, accept: str = "application/vnd.github+json") -> dict[str, str]:
        h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "alpha-bot-research-dispatch"}
        if auth and self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    def call(self, method: str, path: str, params: dict | None = None, body: Any = None,
             expect: tuple[int, ...] = (200,), accept: str = "application/vnd.github+json") -> Response:
        url = path if path.startswith("https://") else f"{API}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        auth = url.startswith(API + "/")
        data = json.dumps(body).encode() if body is not None else None
        hdr = self._headers(auth, accept)
        if data is not None:
            hdr["Content-Type"] = "application/json"
        last = ""
        for attempt in range(self.retries):
            self.requests += 1
            try:
                r = self.http(method, url, hdr, data)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f"{type(e).__name__}: {e}"
                self.sleep(2.0 * (attempt + 1))
                continue
            if r.status in expect:
                return r
            last = r.body[:300].decode(errors="replace")
            if r.status < 500 and r.status != 429:
                raise ApiError(r.status, self.redact(f"{method} {path}: {last}"))
            self.sleep(2.0 * (attempt + 1))
        raise ApiError(0, self.redact(f"{method} {path}: {last}"))

    def get_json(self, path: str, params: dict | None = None) -> Any:
        return self.call("GET", path, params).json()

    def fetch_redirected(self, path: str) -> bytes:
        """GET an API URL that answers 302 (artifact zips, job logs): follow it once without the token."""
        r = self.call("GET", path, expect=(200, 301, 302, 303, 307, 308))
        if r.status == 200:
            return r.body
        loc = r.headers.get("location", "")
        if not loc.startswith("https://"):
            raise ApiError(r.status, f"GET {path}: redirect without an https Location")
        return self.call("GET", loc).body

    # ------------------------------------------------------------- endpoints
    def default_branch(self) -> str:
        return self.get_json(f"/repos/{self.repo}")["default_branch"]

    def branch_sha(self, branch: str) -> str | None:
        try:
            return self.get_json(f"/repos/{self.repo}/branches/{urllib.parse.quote(branch, safe='')}")["commit"]["sha"]
        except ApiError as e:
            if e.status == 404:
                return None
            raise

    def file_text(self, path: str, ref: str) -> str:
        r = self.get_json(f"/repos/{self.repo}/contents/{path}", {"ref": ref})
        return base64.b64decode(r.get("content") or "").decode()

    def runs(self, branch: str | None = None, created: str | None = None) -> list[dict]:
        q: dict[str, Any] = {"per_page": 100, "event": "workflow_dispatch"}
        if branch:
            q["branch"] = branch
        if created:
            q["created"] = created
        return self.get_json(f"/repos/{self.repo}/actions/workflows/{WORKFLOW}/runs", q).get("workflow_runs", [])

    def dispatch(self, branch: str, prereg: str) -> int | None:
        r = self.call("POST", f"/repos/{self.repo}/actions/workflows/{WORKFLOW}/dispatches",
                      body={"ref": branch, "inputs": {"prereg": prereg, "ref": branch}}, expect=(200, 204))
        if r.status == 200 and r.body:                 # newer API versions may return the run id
            try:
                return int(r.json().get("workflow_run_id"))
            except (TypeError, ValueError, AttributeError):
                return None
        return None

    def run(self, run_id: int) -> dict:
        return self.get_json(f"/repos/{self.repo}/actions/runs/{run_id}")

    def jobs(self, run_id: int) -> list[dict]:
        return self.get_json(f"/repos/{self.repo}/actions/runs/{run_id}/jobs", {"per_page": 100}).get("jobs", [])

    def job_log(self, job_id: int) -> str:
        return self.fetch_redirected(f"/repos/{self.repo}/actions/jobs/{job_id}/logs").decode(errors="replace")

    def artifacts(self, run_id: int) -> list[dict]:
        return self.get_json(f"/repos/{self.repo}/actions/runs/{run_id}/artifacts").get("artifacts", [])

    def open_pr(self, branch: str, base: str, title: str, body: str) -> dict:
        owner = self.repo.split("/")[0]
        found = self.get_json(f"/repos/{self.repo}/pulls", {"head": f"{owner}:{branch}", "state": "open"})
        if found:
            return {**found[0], "existing": True}
        return self.call("POST", f"/repos/{self.repo}/pulls", expect=(201,),
                         body={"title": title, "head": branch, "base": base, "body": body, "draft": True}).json()


# ===================================================================== local checks
def git(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    exe = "/usr/bin/git" if Path("/usr/bin/git").exists() else "git"
    return subprocess.run([exe, "-C", str(cwd), *args], capture_output=True, text=True, timeout=60)


def prereg_id(path: Path) -> str | None:
    """`id:` of the front-matter block (stdlib only; the runner's parser is the authority)."""
    text = path.read_text()
    if not text.startswith("---"):
        return None
    block = text.split("---", 2)[1] if text.count("---") >= 2 else ""
    m = re.search(r"^id:\s*([A-Za-z0-9_-]+)", block, re.M)
    return m.group(1) if m else None


def path_allowed(p: str) -> bool:
    return p in ALLOWED_FILES or any(p.startswith(x) for x in ALLOWED_PREFIXES)


def branch_violations(name_status: str) -> list[str]:
    """`git diff --name-status <base>...HEAD` output -> list of problems (empty = safe to dispatch)."""
    bad = []
    for line in name_status.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, paths = parts[0], parts[1:]
        if status.startswith("D"):
            bad.append(f"deletes {paths[0]} (research branches never delete)")
        for p in paths:
            if not path_allowed(p):
                bad.append(f"changes {p}: outside the research allow-list (main session only)")
    return bad


def run_validate(prereg: str, cwd: Path = ROOT) -> tuple[int, str]:
    env = {**os.environ, "PYTHONPATH": str(cwd / "src"), "ALPHA_BOT_RESEARCH_ONLY": "1"}
    p = subprocess.run([sys.executable, "-m", "alpha_bot.research.runner", "validate", prereg], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=300)
    return p.returncode, (p.stdout + p.stderr).strip()


def local_checks(branch: str, prereg: str, base_ref: str, cwd: Path = ROOT,
                 validate: Callable[[str, Path], tuple[int, str]] = run_validate) -> list[str]:
    """Everything that can be checked without the network. Empty list = OK."""
    errs: list[str] = []
    if not BRANCH_RE.match(branch):
        errs.append(f"branch {branch!r} must be research/<id> ([a-z0-9_-])")
    if not PREREG_RE.match(prereg):
        errs.append(f"prereg {prereg!r} must be research/prereg/<file>.md")
    if errs:
        return errs
    head = git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd).stdout.strip()
    if head != branch:
        errs.append(f"checked-out branch is {head!r}, not {branch!r}")
    f = cwd / prereg
    if not f.is_file():
        return errs + [f"{prereg} does not exist"]
    if git("ls-files", "--error-unmatch", prereg, cwd=cwd).returncode != 0:
        errs.append(f"{prereg} is not committed")
    if git("status", "--porcelain", "--", prereg, cwd=cwd).stdout.strip():
        errs.append(f"{prereg} has uncommitted changes")
    pid = prereg_id(f)
    if not pid:
        errs.append(f"{prereg}: no front-matter `id:`")
    elif branch != f"research/{pid}":
        errs.append(f"branch {branch!r} does not match the prereg id {pid!r} (expected research/{pid})")
    rc, out = validate(prereg, cwd)
    if rc != 0:
        errs.append(f"runner validate failed (rc {rc}):\n{out}")
    diff = git("diff", "--name-status", "--no-renames", f"{base_ref}...HEAD", cwd=cwd)
    if diff.returncode != 0:
        errs.append(f"cannot diff against {base_ref}: {diff.stderr.strip()} (git fetch origin first)")
    else:
        errs += branch_violations(diff.stdout)
    return errs


# ===================================================================== classify a finished run
@dataclass
class Outcome:
    code: int
    status: str
    detail: str = ""
    run_id: int | None = None
    url: str = ""
    verdict: str | None = None
    bars: list[dict] = field(default_factory=list)
    files: list[str] = field(default_factory=list)


def _step(job: dict | None, name: str) -> str | None:
    for s in (job or {}).get("steps") or []:
        if s.get("name") == name:
            return s.get("conclusion") or s.get("status")
    return None


def classify(run: dict, jobs: list[dict]) -> Outcome:
    by = {j.get("name"): j for j in jobs}
    research, publish = by.get(RESEARCH_JOB), by.get(PUBLISH_JOB)
    rid, url = run.get("id"), run.get("html_url", "")
    if research is None:
        return Outcome(EXIT_FAILED, "no_research_job", f"run conclusion {run.get('conclusion')}", rid, url)
    guard, inputs = _step(research, GUARD_STEP), _step(research, INPUT_STEP)
    if guard == "success" and inputs == "skipped":
        return Outcome(EXIT_TRY_TOMORROW, "budget_skip", "the budget guard said no", rid, url)
    if guard not in ("success", None):
        return Outcome(EXIT_FAILED, "guard_error", f"budget guard step: {guard}", rid, url)
    if inputs == "failure":
        return Outcome(EXIT_INVALID, "inputs_refused", "the workflow refused the branch/prereg inputs", rid, url)
    rc = _step(research, RC_STEP)
    if research.get("conclusion") in ("cancelled", "timed_out"):
        return Outcome(EXIT_FAILED, "actions_timeout", f"research job {research.get('conclusion')}", rid, url)
    if rc == "failure":
        return Outcome(EXIT_FAILED, "runner_nonzero", "runner exited non-zero (see runner.log)", rid, url)
    if research.get("conclusion") != "success":
        return Outcome(EXIT_FAILED, "research_failed", f"research job {research.get('conclusion')}", rid, url)
    if publish is None or publish.get("conclusion") != "success":
        c = None if publish is None else publish.get("conclusion")
        return Outcome(EXIT_FAILED, "publish_failed", f"publish job {c}: results NOT committed (artifact only)",
                       rid, url)
    return Outcome(EXIT_OK, "ran", "runner finished; results committed to the branch", rid, url)


# ===================================================================== artifact
def safe_extract(blob: bytes, dest: Path, max_bytes: int = MAX_ARTIFACT_BYTES) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    out, total = [], 0
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for info in z.infolist():
            name = info.filename
            parts = Path(name).parts
            if name.startswith(("/", "\\")) or ".." in parts or re.match(r"^[A-Za-z]:", name):
                raise ValueError(f"unsafe path in artifact: {name!r}")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"symlink in artifact: {name!r}")
            total += info.file_size
            if total > max_bytes:
                raise ValueError("artifact larger than the size cap")
            if info.is_dir():
                continue
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))
            out.append(name)
    return sorted(out)


def read_results(dest: Path, pid: str | None) -> tuple[str | None, list[dict]]:
    if not pid:
        return None, []
    f = dest / "research" / "results" / f"{pid}.json"
    if not f.is_file():
        return None, []
    try:
        res = json.loads(f.read_text())
    except ValueError:
        return None, []
    return res.get("verdict"), [b for b in res.get("bars") or [] if isinstance(b, dict)]


def runner_log_tail(dest: Path, n: int = 25) -> str:
    f = dest / "runner.log"
    return "\n".join(f.read_text(errors="replace").splitlines()[-n:]) if f.is_file() else ""


# ===================================================================== the dispatcher
class Dispatcher:
    def __init__(self, gh: GitHubClient, *, sleep: Callable[[float], None] = time.sleep,
                 now: Callable[[], datetime] = lambda: datetime.now(UTC), log: Callable[[str], None] = print,
                 precheck: Callable[[GitHubClient, str], tuple[bool, str]] | None = None):
        self.gh, self.sleep, self.now, self.log = gh, sleep, now, log
        self.precheck = precheck if precheck is not None else budget_precheck

    def already_today(self) -> list[dict]:
        day = self.now().strftime("%Y-%m-%d")
        return [r for r in self.gh.runs(created=f">={day}T00:00:00Z") if str(r.get("created_at", ""))[:10] == day]

    def find_new_run(self, branch: str, before: set[int], wait_s: float, poll_s: float) -> dict | None:
        deadline = time.monotonic() + wait_s
        while True:
            fresh = [r for r in self.gh.runs(branch=branch) if r.get("id") not in before]
            if fresh:
                return max(fresh, key=lambda r: r.get("created_at", ""))
            if time.monotonic() >= deadline:
                return None
            self.sleep(poll_s)

    def wait(self, run_id: int, timeout_s: float, poll_s: float) -> dict | None:
        deadline = time.monotonic() + timeout_s
        while True:
            run = self.gh.run(run_id)
            if run.get("status") == "completed":
                return run
            if time.monotonic() >= deadline:
                return None
            self.sleep(poll_s)

    def collect(self, run: dict, pid: str | None, out: Path) -> Outcome:
        jobs = self.gh.jobs(run["id"])
        oc = classify(run, jobs)
        if oc.status == "budget_skip":
            reason = self.guard_reason(jobs)
            oc.detail = f"the budget guard said no: {reason}" if reason else oc.detail
            return oc
        arts = [a for a in self.gh.artifacts(run["id"]) if a.get("name") == f"research-{run['id']}"
                and not a.get("expired")]
        if arts:
            try:
                oc.files = safe_extract(self.gh.fetch_redirected(arts[0]["archive_download_url"]), out)
            except (ValueError, zipfile.BadZipFile) as e:
                oc.detail += f"; artifact rejected: {e}"
            except ApiError as e:            # e.g. the blob host is not reachable from the sandbox
                oc.detail += f"; artifact download failed ({self.gh.redact(str(e))[:120]}): read the branch instead"
            oc.verdict, oc.bars = read_results(out, pid)
            tail = runner_log_tail(out)
            if oc.status == "runner_nonzero" and "REFUSED" in tail:
                oc.status, oc.detail = "runner_refused", "the runner REFUSED the prereg (nothing was logged)"
        elif oc.code == EXIT_OK:
            oc.detail += "; no artifact found"
        return oc

    def guard_reason(self, jobs: list[dict]) -> str:
        job = next((j for j in jobs if j.get("name") == RESEARCH_JOB), None)
        if not job or not job.get("id"):
            return ""
        try:
            text = self.gh.job_log(job["id"])
        except ApiError:
            return ""
        lines = [ln for ln in text.splitlines() if "[budget] job=research" in ln]
        return lines[-1].split("[budget] ", 1)[1].strip() if lines else ""

    def run(self, branch: str, prereg: str, pid: str | None, out: Path, *, timeout_s: float = 3600,
            poll_s: float = 30, find_s: float = 180, precheck: bool = True, once_a_day: bool = True,
            local_head: str | None = None) -> Outcome:
        remote = self.gh.branch_sha(branch)
        if remote is None:
            return Outcome(EXIT_INVALID, "branch_not_pushed", f"{branch} does not exist on GitHub: push it first")
        if local_head and remote != local_head:
            return Outcome(EXIT_INVALID, "branch_out_of_sync",
                           f"local HEAD {local_head[:12]} != pushed {branch} {remote[:12]}: push (or pull) first")
        if once_a_day:
            today = self.already_today()
            if today:
                return Outcome(EXIT_TRY_TOMORROW, "already_today",
                               f"{WORKFLOW} already ran today (run {today[0].get('id')}): at most one per UTC day")
        if precheck:
            ok, why = self.precheck(self.gh, self.gh.default_branch())
            if not ok:
                return Outcome(EXIT_TRY_TOMORROW, "precheck_no", why)
            self.log(f"[dispatch] budget pre-check: {why}")
        before = {r.get("id") for r in self.gh.runs(branch=branch)}
        rid = self.gh.dispatch(branch, prereg)
        self.log(f"[dispatch] dispatched {WORKFLOW} on {branch} ({prereg})")
        run = {"id": rid} if rid else self.find_new_run(branch, before, find_s, min(poll_s, 10))
        if not run or not run.get("id"):
            return Outcome(EXIT_TIMEOUT, "run_not_found", f"no new {WORKFLOW} run appeared on {branch}")
        self.log(f"[dispatch] run {run['id']}: polling every {poll_s:.0f}s (timeout {timeout_s / 60:.0f} min)")
        done = self.wait(run["id"], timeout_s, poll_s)
        if done is None:
            return Outcome(EXIT_TIMEOUT, "poll_timeout", f"run {run['id']} still running: `status --run-id "
                           f"{run['id']}` later", run["id"], run.get("html_url", ""))
        return self.collect(done, pid, out)


def budget_precheck(gh: GitHubClient, default_branch: str) -> tuple[bool, str]:
    """The workflow's guard, run here first (stdlib-only module): config switch on the default branch + tier."""
    sys.path.insert(0, str(ROOT / "src"))
    from alpha_bot.ops import budget as B

    cfg = gh.file_text("config/budget.yml", default_branch)
    if not B.task_enabled(cfg, B.RESEARCH_TASK):
        return False, f"{B.RESEARCH_TASK} is disabled in config/budget.yml on {default_branch}"
    override = None
    try:
        override = gh.get_json(f"/repos/{gh.repo}/actions/variables/BUDGET_OVERRIDE").get("value")
    except ApiError:
        pass                                   # needs admin scope; the workflow's guard reads it anyway
    api = B.GitHub(gh.repo, gh._token)
    res = B.run_check("research", api, datetime.now(UTC), override, cost=GUARD_COST, config_text=cfg,
                      log=lambda _m: None)
    return bool(res["run"]), f"tier={res.get('tier')} ({res.get('reason')})"


# ===================================================================== sandbox venue
def results_paths(pid: str) -> list[str]:
    """What a finished run adds to the branch: the publish job's three paths, narrowed to this prereg's results."""
    return [f"research/results/{pid}.md", f"research/results/{pid}.json", "research/trials.csv",
            "research/prereg_runs.csv"]


def sandbox_env(home: Path, cwd: Path, base: dict[str, str] | None = None) -> dict[str, str]:
    """The runner step's environment: nothing inherited but PATH and locale, so no token or key can leak in."""
    base = os.environ if base is None else base
    env = {k: base[k] for k in ("PATH", "LANG", "LC_ALL", "TZ", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE",
                                "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy",
                                "SEC_USER_AGENT")
           if k in base}
    env.update(HOME=str(home), PYTHONPATH=str(cwd / "src"), CI="true", ALPHA_BOT_RESEARCH_ONLY="1",
               TRADING_MODE="paper", ALPHA_BOT_RESEARCH_VENUE=SANDBOX_VENUE, PYTHONHASHSEED="0")
    return env


def classify_sandbox(rc: int | None, log: str) -> tuple[int, str]:
    if rc == 0:
        return EXIT_OK, "ran"
    if rc == 3 and "REFUSED" in log:
        return EXIT_FAILED, "runner_refused"
    if any(s in log for s in NETWORK_SIGNS):
        return EXIT_NO_DATA, "data_unavailable"
    if rc is None:
        return EXIT_FAILED, "sandbox_timeout"
    return EXIT_FAILED, "runner_nonzero"


def sandbox_run(branch: str, prereg: str, out: Path, base_ref: str, cwd: Path = ROOT,
                runner: Callable[[list[str], dict[str, str], Path, Path, float], int | None] | None = None,
                checks: Callable[..., list[str]] = local_checks, timeout_s: float = SANDBOX_TIMEOUT_S) -> Outcome:
    errs = checks(branch, prereg, base_ref, cwd=cwd)
    pid = prereg_id(cwd / prereg) if (cwd / prereg).is_file() else None
    if not errs and "source: alpaca_universe" in (cwd / prereg).read_text():
        errs.append("data.source alpaca_universe needs the Alpaca data keys: use `run` (research-run.yml)")
    if not errs:
        dirty = git("status", "--porcelain", "--", *results_paths(pid or "x"), cwd=cwd).stdout.strip()
        if dirty:
            errs.append(f"uncommitted changes in the results paths before the run:\n{dirty}")
    if errs:
        return Outcome(EXIT_INVALID, "local_checks", "; ".join(errs))
    out.mkdir(parents=True, exist_ok=True)
    home = out / "home"
    if home.exists() and any(home.iterdir()):
        return Outcome(EXIT_INVALID, "home_not_empty", f"{home} must be a new, empty directory (use a new --out)")
    home.mkdir(parents=True, exist_ok=True)
    code_sha = git("rev-parse", "HEAD", cwd=cwd).stdout.strip()
    cmd = [sys.executable, "-m", "alpha_bot.research.runner", "run", prereg]
    log_path = out / "runner.log"
    rc = (runner or _run_logged)(cmd, sandbox_env(home, cwd), cwd, log_path, timeout_s)
    log = log_path.read_text(errors="replace") if log_path.is_file() else ""
    code, status = classify_sandbox(rc, log)
    oc = Outcome(code, status, f"runner exit {rc} (venue {SANDBOX_VENUE}, code {code_sha[:12]})")
    if code != EXIT_OK:
        changed = git("status", "--porcelain", "--", *results_paths(pid or "x"), cwd=cwd).stdout.strip()
        if changed:
            oc.detail += f"; WARNING: results paths changed although the run failed:\n{changed}"
        return oc
    oc.verdict, oc.bars = read_results(cwd, pid)
    paths = results_paths(pid or "x")
    missing = [p for p in paths[:2] if not (cwd / p).is_file()]
    if missing:
        return Outcome(EXIT_FAILED, "no_results", f"runner exited 0 but wrote no {missing}")
    git("add", "--", *paths, cwd=cwd)
    staged = git("diff", "--cached", "--name-only", cwd=cwd).stdout.split()
    stray = [s for s in staged if s not in paths]
    if stray:
        return Outcome(EXIT_FAILED, "stray_staged", f"refusing to commit files outside the results paths: {stray}")
    msg = RESULTS_COMMIT.format(prereg=prereg, venue=SANDBOX_VENUE, sha12=code_sha[:12])
    c = git("commit", "-q", "-m", msg, cwd=cwd)
    if c.returncode != 0:
        return Outcome(EXIT_FAILED, "commit_failed", c.stderr.strip()[:300])
    oc.files = staged
    oc.detail += f"; committed {len(staged)} files: push the branch"
    return oc


def _run_logged(cmd: list[str], env: dict[str, str], cwd: Path, log_path: Path, timeout_s: float) -> int | None:
    with log_path.open("w") as f:
        try:
            return subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout_s,
                                  check=False).returncode
        except subprocess.TimeoutExpired:
            f.write(f"\n[sandbox-run] timed out after {timeout_s / 60:.0f} min\n")
            return None


# ===================================================================== CLI
def detect_repo() -> str | None:
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    url = git("remote", "get-url", "origin").stdout.strip()
    m = re.search(r"github[^:/]*[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
    return m.group(1) if m else None


def summarize(oc: Outcome, out: Path | None) -> str:
    lines = [f"RESULT status={oc.status} exit={oc.code}" + (f" run={oc.run_id}" if oc.run_id else ""),
             f"  {oc.detail}" if oc.detail else ""]
    if oc.url:
        lines.append(f"  {oc.url}")
    if oc.verdict:
        lines.append(f"  VERDICT {oc.verdict}")
        for b in oc.bars:
            lines.append(f"    {'PASS' if b.get('ok') else 'FAIL'}  {b.get('bar', '')}  [{b.get('detail', '')}]")
    if oc.files and out:
        lines.append(f"  artifact: {len(oc.files)} files in {out}")
    if out and oc.status in ("runner_refused", "runner_nonzero", "research_failed", "data_unavailable",
                             "sandbox_timeout"):
        tail = runner_log_tail(out)
        if tail:
            lines += ["  runner.log (tail):", *("    " + ln for ln in tail.splitlines())]
    return "\n".join(ln for ln in lines if ln)


def _write_summary(oc: Outcome, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(
        {"status": oc.status, "exit": oc.code, "detail": oc.detail, "run_id": oc.run_id, "url": oc.url,
         "verdict": oc.verdict, "bars": oc.bars, "files": oc.files}, indent=1) + "\n")


def main(argv: list[str] | None = None, *, http: Http | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("precheck", "validate", "run", "sandbox-run", "status", "open-pr"):
        sp = sub.add_parser(name)
        sp.add_argument("--repo", default=None)
        if name in ("validate", "run", "sandbox-run", "open-pr"):
            sp.add_argument("--branch", required=True)
        if name in ("validate", "run", "sandbox-run", "status"):
            sp.add_argument("--prereg", required=name != "status")
        if name == "sandbox-run":
            sp.add_argument("--out", default=None, help="new directory: runner.log, summary.json, the empty HOME")
            sp.add_argument("--base", default="origin/main")
        if name in ("run", "status"):
            sp.add_argument("--out", default=None, help="artifact directory (default: a new temp dir)")
            sp.add_argument("--timeout-min", type=float, default=60.0)
            sp.add_argument("--poll-sec", type=float, default=30.0)
        if name == "run":
            sp.add_argument("--base", default=None, help="ref to diff the branch against (default origin/<default>)")
            sp.add_argument("--no-precheck", action="store_true")
            sp.add_argument("--allow-second-today", action="store_true")
        if name == "validate":
            sp.add_argument("--base", default="origin/main")
        if name == "status":
            sp.add_argument("--run-id", type=int, required=True)
        if name == "open-pr":
            sp.add_argument("--title", required=True)
            sp.add_argument("--body-file", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "validate":
        errs = local_checks(a.branch, a.prereg, a.base)
        print("\n".join(f"INVALID: {e}" for e in errs) if errs else f"OK: {a.prereg} on {a.branch}")
        return EXIT_INVALID if errs else EXIT_OK
    if a.cmd == "sandbox-run":
        out = Path(a.out) if a.out else Path(os.environ.get("TMPDIR", "/tmp")) / f"research-sandbox-{os.getpid()}"
        oc = sandbox_run(a.branch, a.prereg, out, a.base)
        _write_summary(oc, out)
        print(summarize(oc, out))
        return oc.code

    repo = a.repo or detect_repo()
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        print("ERROR: need --repo (or GITHUB_REPOSITORY / an origin remote) and GH_TOKEN in the environment")
        return EXIT_API
    gh = GitHubClient(repo, token, http)
    try:
        if a.cmd == "precheck":
            ok, why = budget_precheck(gh, gh.default_branch())
            today = Dispatcher(gh).already_today()
            if ok and today:
                ok, why = False, f"{WORKFLOW} already ran today (run {today[0].get('id')})"
            print(f"PRECHECK {'go' if ok else 'try-tomorrow'}: {why}")
            return EXIT_OK if ok else EXIT_TRY_TOMORROW
        if a.cmd == "open-pr":
            body = Path(a.body_file).read_text()
            pr = gh.open_pr(a.branch, gh.default_branch(), a.title, body)
            print(f"PR {'exists' if pr.get('existing') else 'opened'}: #{pr.get('number')} {pr.get('html_url', '')}")
            return EXIT_OK
        out = Path(a.out) if a.out else Path(os.environ.get("TMPDIR", "/tmp")) / f"research-dispatch-{os.getpid()}"
        pid = prereg_id(ROOT / a.prereg) if a.prereg and (ROOT / a.prereg).is_file() else None
        d = Dispatcher(gh)
        if a.cmd == "status":
            run = d.wait(a.run_id, a.timeout_min * 60, a.poll_sec)
            oc = (d.collect(run, pid, out) if run else
                  Outcome(EXIT_TIMEOUT, "poll_timeout", f"run {a.run_id} still running", a.run_id))
        else:
            base = a.base or f"origin/{gh.default_branch()}"
            errs = local_checks(a.branch, a.prereg, base)
            if errs:
                print("\n".join(f"INVALID: {e}" for e in errs))
                return EXIT_INVALID
            head = git("rev-parse", "HEAD").stdout.strip()
            oc = d.run(a.branch, a.prereg, pid, out, timeout_s=a.timeout_min * 60, poll_s=a.poll_sec,
                       precheck=not a.no_precheck, once_a_day=not a.allow_second_today, local_head=head)
    except ApiError as e:
        print(f"RESULT status=api_error exit={EXIT_API}\n  {gh.redact(str(e))}")
        return EXIT_API
    _write_summary(oc, out)
    print(summarize(oc, out))
    return oc.code


if __name__ == "__main__":
    sys.exit(main())
