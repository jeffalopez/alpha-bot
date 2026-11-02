"""scripts/research_dispatch.py: the cloud research engineer's dispatch helper. Offline: a fake HTTP layer stands in
for api.github.com and the artifact blob host; a temp git repo stands in for the research branch."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("research_dispatch", REPO / "scripts" / "research_dispatch.py")
RD = importlib.util.module_from_spec(_spec)
sys.modules["research_dispatch"] = RD
_spec.loader.exec_module(RD)

TOKEN = "ghp_SECRET_TEST_TOKEN_123"
API = "https://api.github.com/repos/o/r"
BLOB = "https://blob.example.net/artifact.zip?sig=abc"
BRANCH, PREREG, PID = "research/mom-qqq", "research/prereg/mom-qqq.md", "mom-qqq"
NOW = datetime(2026, 11, 17, 22, 0, tzinfo=UTC)


def _steps(guard="success", inputs="success", runner="success", rc="success"):
    return [{"name": RD.GUARD_STEP, "conclusion": guard}, {"name": RD.INPUT_STEP, "conclusion": inputs},
            {"name": RD.RUNNER_STEP, "conclusion": runner}, {"name": RD.RC_STEP, "conclusion": rc}]


def _jobs(research="success", publish="success", **steps):
    out = [{"id": 501, "name": RD.RESEARCH_JOB, "conclusion": research, "steps": _steps(**steps)}]
    if publish is not None:
        out.append({"id": 502, "name": RD.PUBLISH_JOB, "conclusion": publish, "steps": []})
    return out


def _zip(files: dict[str, bytes], symlink: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = (0o120777 << 16)
            z.writestr(info, "/etc/passwd")
    return buf.getvalue()


RESULT_JSON = json.dumps({"id": PID, "verdict": "FAIL", "bars": [
    {"bar": "DEV psr_excess >= 0.8", "ok": False, "detail": "0.41"},
    {"bar": "DEV speed_limit_pass == 1", "ok": True, "detail": "1"}]}).encode()


class FakeGitHub:
    """Routes (method, url) like the REST API; records every request with its headers."""

    def __init__(self, *, jobs=None, polls_before_done=1, runs_today=(), sha="abc123", artifact=None,
                 job_log="", dispatch_status=204):
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.jobs = jobs if jobs is not None else _jobs()
        self.polls_left = polls_before_done
        self.runs_today = list(runs_today)
        self.sha = sha
        self.dispatched = False
        self.artifact = artifact if artifact is not None else _zip({
            f"research/results/{PID}.json": RESULT_JSON, f"research/results/{PID}.md": b"# r\n",
            "runner.log": b"VERDICT mom-qqq: FAIL\n"})
        self.job_log_text = job_log
        self.dispatch_status = dispatch_status
        self.flaky = 0

    def _r(self, status, obj=None, headers=None, raw=None):
        body = raw if raw is not None else (json.dumps(obj).encode() if obj is not None else b"")
        return RD.Response(status, headers or {}, body)

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, dict(headers), body))
        if self.flaky:
            self.flaky -= 1
            return self._r(502, {"message": "bad gateway"})
        path = url.split("?")[0]
        if url.startswith("https://blob.example.net/"):
            return self._r(200, raw=self.artifact)
        if path == API:
            return self._r(200, {"default_branch": "main"})
        if path == f"{API}/branches/research%2Fmom-qqq":
            return self._r(200, {"commit": {"sha": self.sha}}) if self.sha else self._r(404, {"message": "nf"})
        if path == f"{API}/actions/workflows/{RD.WORKFLOW}/runs":
            if "created=" in url:
                return self._r(200, {"workflow_runs": self.runs_today})
            runs = [{"id": 900, "created_at": "2026-11-10T22:00:00Z"}]
            if self.dispatched:
                runs.append({"id": 901, "created_at": "2026-11-17T22:00:05Z",
                             "html_url": "https://github.com/o/r/actions/runs/901"})
            return self._r(200, {"workflow_runs": runs})
        if path == f"{API}/actions/workflows/{RD.WORKFLOW}/dispatches" and method == "POST":
            self.dispatched = True
            return self._r(self.dispatch_status)
        if path == f"{API}/actions/runs/901":
            if self.polls_left > 0:
                self.polls_left -= 1
                return self._r(200, {"id": 901, "status": "in_progress"})
            return self._r(200, {"id": 901, "status": "completed", "conclusion": "success",
                                 "html_url": "https://github.com/o/r/actions/runs/901"})
        if path == f"{API}/actions/runs/901/jobs":
            return self._r(200, {"jobs": self.jobs})
        if path == f"{API}/actions/runs/901/artifacts":
            return self._r(200, {"artifacts": [{"name": "research-901", "expired": False,
                                                "archive_download_url": f"{API}/actions/artifacts/77/zip"}]})
        if path == f"{API}/actions/artifacts/77/zip":
            return self._r(302, headers={"location": BLOB})
        if path == f"{API}/actions/jobs/501/logs":
            return self._r(200, raw=self.job_log_text.encode())
        return self._r(404, {"message": f"no route {method} {path}"})

    def posts(self):
        return [c for c in self.calls if c[0] == "POST"]


def _dispatcher(fake, precheck=(True, "tier=surplus (fits)"), logs=None):
    gh = RD.GitHubClient("o/r", TOKEN, fake, sleep=lambda _s: None)
    return RD.Dispatcher(gh, sleep=lambda _s: None, now=lambda: NOW, log=(logs.append if logs is not None else
                                                                           (lambda _m: None)),
                         precheck=lambda _gh, _b: precheck)


# ===================================================================== classify
def test_classify_every_outcome_the_routine_branches_on():
    run = {"id": 1, "html_url": "u"}
    assert RD.classify(run, _jobs()).code == RD.EXIT_OK
    skip = RD.classify(run, _jobs(publish="skipped", inputs="skipped", runner="skipped", rc="skipped"))
    assert (skip.code, skip.status) == (RD.EXIT_TRY_TOMORROW, "budget_skip")
    assert RD.classify(run, _jobs(research="failure", publish="skipped", inputs="failure",
                                  runner="skipped", rc="skipped")).code == RD.EXIT_INVALID
    bad = RD.classify(run, _jobs(research="failure", publish="skipped", rc="failure"))
    assert (bad.code, bad.status) == (RD.EXIT_FAILED, "runner_nonzero")
    assert RD.classify(run, _jobs(research="timed_out", publish="skipped", rc="skipped")).status == "actions_timeout"
    pub = RD.classify(run, _jobs(publish="failure"))
    assert (pub.code, pub.status) == (RD.EXIT_FAILED, "publish_failed")
    assert RD.classify(run, []).code == RD.EXIT_FAILED


def test_step_and_job_names_match_the_workflow():
    """classify() keys on research-run.yml's job and step names: a rename there must fail here, not in the cloud."""
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "research-run.yml").read_text())
    assert wf["jobs"]["research"]["name"] == RD.RESEARCH_JOB
    assert wf["jobs"]["publish"]["name"] == RD.PUBLISH_JOB
    names = [s.get("name") for s in wf["jobs"]["research"]["steps"]]
    for n in (RD.GUARD_STEP, RD.INPUT_STEP, RD.RUNNER_STEP, RD.RC_STEP):
        assert n in names
    assert names.index(RD.GUARD_STEP) < names.index(RD.INPUT_STEP)      # a skip shows as "guard ok, inputs skipped"
    guard = next(s for s in wf["jobs"]["research"]["steps"] if s.get("name") == RD.GUARD_STEP)
    assert f"--cost {RD.GUARD_COST}" in guard["run"]
    assert "artifact" in json.dumps(wf["jobs"]["research"]["steps"]) and "research-${{ github.run_id }}" in \
        json.dumps(wf["jobs"]["research"]["steps"])


# ===================================================================== full dispatch with a fake GitHub
def test_run_dispatches_polls_downloads_and_never_leaks_the_token(tmp_path, capsys):
    fake, logs = FakeGitHub(polls_before_done=2), []
    oc = _dispatcher(fake, logs=logs).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == RD.EXIT_OK and oc.status == "ran" and oc.run_id == 901
    assert oc.verdict == "FAIL" and len(oc.bars) == 2
    assert (tmp_path / "research" / "results" / f"{PID}.json").is_file()
    (post,) = fake.posts()
    assert json.loads(post[3]) == {"ref": BRANCH, "inputs": {"prereg": PREREG, "ref": BRANCH}}
    for _method, url, headers, _b in fake.calls:
        if url.startswith("https://api.github.com/"):
            assert headers["Authorization"] == f"Bearer {TOKEN}"
        else:                                                # the redirected blob never sees the token
            assert "Authorization" not in headers
    text = RD.summarize(oc, tmp_path) + "\n".join(logs)
    assert TOKEN not in text and "VERDICT FAIL" in text and "status=ran exit=0" in text


def test_budget_skip_means_try_tomorrow_with_the_guard_reason(tmp_path):
    log = "2026-11-17T22:00:10Z [budget] job=research run=false tier=green used=900 (green: research runs spend " \
          "only surplus minutes (SURPLUS tier); 3 requests, 0.4s; api)\n"
    fake = FakeGitHub(jobs=_jobs(publish="skipped", inputs="skipped", runner="skipped", rc="skipped"), job_log=log)
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == RD.EXIT_TRY_TOMORROW == 75 and oc.status == "budget_skip"
    assert "SURPLUS tier" in oc.detail
    assert not any("/artifacts" in c[1] for c in fake.calls)              # nothing to download on a skip


def test_precheck_no_and_already_today_never_dispatch(tmp_path):
    fake = FakeGitHub()
    oc = _dispatcher(fake, precheck=(False, "research_run is disabled in config/budget.yml on main")).run(
        BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == 75 and oc.status == "precheck_no" and not fake.posts()
    fake = FakeGitHub(runs_today=[{"id": 899, "created_at": "2026-11-17T09:00:00Z"}])
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == 75 and oc.status == "already_today" and not fake.posts()
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123", once_a_day=False)
    assert oc.code == RD.EXIT_OK and len(fake.posts()) == 1


def test_unpushed_or_out_of_sync_branch_is_refused_before_dispatch(tmp_path):
    fake = FakeGitHub(sha=None)
    assert _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path).status == "branch_not_pushed"
    fake = FakeGitHub(sha="def456")
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == RD.EXIT_INVALID and oc.status == "branch_out_of_sync" and not fake.posts()


def test_poll_timeout_and_resume_with_status(tmp_path):
    fake = FakeGitHub(polls_before_done=10**6)
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123", timeout_s=0)
    assert oc.code == RD.EXIT_TIMEOUT == 4 and oc.run_id == 901 and "status --run-id 901" in oc.detail
    fake.polls_left = 0
    d = _dispatcher(fake)
    oc = d.collect(d.wait(901, 0, 1), PID, tmp_path)
    assert oc.code == RD.EXIT_OK and oc.verdict == "FAIL"


def test_runner_refusal_is_reported_from_the_artifact_log(tmp_path):
    art = _zip({"runner.log": b"REFUSED: research/prereg/mom-qqq.md has uncommitted changes\n"})
    fake = FakeGitHub(jobs=_jobs(research="failure", publish="skipped", rc="failure"), artifact=art)
    oc = _dispatcher(fake).run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == RD.EXIT_FAILED and oc.status == "runner_refused"
    assert "REFUSED" in RD.summarize(oc, tmp_path)


def test_api_errors_retry_5xx_then_redact_the_token(tmp_path, monkeypatch, capsys):
    fake = FakeGitHub()
    fake.flaky = 2                                            # two 502s, then fine
    gh = RD.GitHubClient("o/r", TOKEN, fake, sleep=lambda _s: None)
    assert gh.default_branch() == "main" and gh.requests == 3

    def denied(method, url, headers, body):
        return RD.Response(401, {}, f'{{"message": "Bad credentials {TOKEN}"}}'.encode())

    monkeypatch.setenv("GH_TOKEN", TOKEN)
    rc = RD.main(["status", "--repo", "o/r", "--run-id", "5", "--out", str(tmp_path), "--timeout-min", "0"],
                 http=denied)
    out = capsys.readouterr().out
    assert rc == RD.EXIT_API == 5 and "api_error" in out and TOKEN not in out and "***" in out


def test_main_without_token_is_an_api_error(monkeypatch, capsys):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert RD.main(["status", "--repo", "o/r", "--run-id", "5"], http=FakeGitHub()) == RD.EXIT_API


def test_open_pr_is_idempotent_and_draft():
    calls = []

    def http(method, url, headers, body):
        calls.append((method, url, body))
        if url.startswith(f"{API}/pulls?"):
            return RD.Response(200, {}, b"[]" if len(calls) == 1 else b'[{"number": 7, "html_url": "p"}]')
        if url == f"{API}/pulls" and method == "POST":
            return RD.Response(201, {}, b'{"number": 7, "html_url": "p"}')
        return RD.Response(404, {}, b"{}")

    gh = RD.GitHubClient("o/r", TOKEN, http, sleep=lambda _s: None)
    assert gh.open_pr(BRANCH, "main", "t", "b")["number"] == 7
    assert json.loads(calls[1][2])["draft"] is True and json.loads(calls[1][2])["base"] == "main"
    assert gh.open_pr(BRANCH, "main", "t", "b")["existing"] is True
    assert sum(1 for c in calls if c[0] == "POST") == 1


# ===================================================================== artifact safety
def test_safe_extract_rejects_traversal_absolute_and_symlinks(tmp_path):
    assert RD.safe_extract(_zip({"research/results/a.md": b"x"}), tmp_path / "ok") == ["research/results/a.md"]
    for bad in (_zip({"../evil.py": b"x"}), _zip({"/etc/evil": b"x"}), _zip({"a.md": b"x"}, symlink="link")):
        with pytest.raises(ValueError):
            RD.safe_extract(bad, tmp_path / "bad")
    with pytest.raises(ValueError):
        RD.safe_extract(_zip({"big.bin": b"0" * 1000}), tmp_path / "big", max_bytes=10)


# ===================================================================== local checks
def test_branch_allow_list():
    ok = "A\tsrc/alpha_bot/strategies/rq_mom_qqq.py\nA\ttests/test_rq_mom_qqq.py\nA\tresearch/prereg/x.md\n" \
         "M\tISSUES.md\nM\tARCHITECTURE.md\nM\tresearch/QUEUE.md\n"
    assert RD.branch_violations(ok) == []
    for bad in ("M\t.github/workflows/research-run.yml", "M\tconfig/budget.yml", "M\tsrc/alpha_bot/research/runner.py",
                "M\tsrc/alpha_bot/execution/alpaca_broker.py", "M\tsrc/alpha_bot/ops/budget.py",
                "M\tscripts/check_docs.py", "M\t.githooks/pre-push", "D\tresearch/trials.csv", "M\tCLAUDE.md"):
        assert RD.branch_violations(bad), bad


def _g(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, env=env)


def test_local_checks_on_a_real_git_branch(tmp_path):
    _g(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "README.md").write_text("x\n")
    _g(tmp_path, "add", ".")
    _g(tmp_path, "commit", "-qm", "init")
    _g(tmp_path, "checkout", "-qb", BRANCH)
    p = tmp_path / PREREG
    p.parent.mkdir(parents=True)
    p.write_text(f"---\nschema: 1\nid: {PID}\n---\n# prereg\n")
    ok = lambda _p, _c: (0, "OK")                               # noqa: E731 - the real validator is tested below
    errs = RD.local_checks(BRANCH, PREREG, "main", cwd=tmp_path, validate=ok)
    assert any("not committed" in e for e in errs)
    _g(tmp_path, "add", ".")
    _g(tmp_path, "commit", "-qm", "prereg first")
    assert RD.local_checks(BRANCH, PREREG, "main", cwd=tmp_path, validate=ok) == []
    p.write_text(p.read_text() + "edit\n")
    assert any("uncommitted" in e for e in RD.local_checks(BRANCH, PREREG, "main", cwd=tmp_path, validate=ok))
    _g(tmp_path, "checkout", "-q", "--", PREREG)
    wf = tmp_path / ".github" / "workflows" / "x.yml"
    wf.parent.mkdir(parents=True)
    wf.write_text("on: push\n")
    _g(tmp_path, "add", ".")
    _g(tmp_path, "commit", "-qm", "sneaky")
    assert any(".github/workflows/x.yml" in e for e in RD.local_checks(BRANCH, PREREG, "main", cwd=tmp_path,
                                                                        validate=ok))
    assert any("rc 2" in e for e in RD.local_checks(BRANCH, PREREG, "main", cwd=tmp_path,
                                                    validate=lambda _p, _c: (2, "INVALID")))
    assert RD.local_checks("research/other", PREREG, "main", cwd=tmp_path, validate=ok)   # id/branch mismatch
    assert RD.local_checks("main", PREREG, "main", cwd=tmp_path, validate=ok)
    assert RD.local_checks(BRANCH, "research/prereg/../x.md", "main", cwd=tmp_path, validate=ok)


def test_run_validate_uses_the_real_runner_schema_check():
    rc, out = RD.run_validate("research/prereg/rerun_r6_1_crash_only.md")
    assert rc == 0 and "OK" in out
    rc, out = RD.run_validate("research/prereg/TEMPLATE.md")       # placeholders: invalid
    assert rc == 2 and "INVALID" in out


def test_prereg_id_reads_the_front_matter(tmp_path):
    assert RD.prereg_id(REPO / "research/prereg/rerun_r6_1_crash_only.md") == "rerun-r6-1-crash-only"
    (tmp_path / "x.md").write_text("# no front matter\nid: nope\n")
    assert RD.prereg_id(tmp_path / "x.md") is None


# ===================================================================== precheck
def test_precheck_subcommand_exit_codes(monkeypatch, capsys):
    monkeypatch.setenv("GH_TOKEN", TOKEN)
    monkeypatch.setattr(RD, "budget_precheck", lambda _gh, _b: (True, "tier=surplus (fits)"))
    assert RD.main(["precheck", "--repo", "o/r"], http=FakeGitHub()) == RD.EXIT_OK
    assert "PRECHECK go" in capsys.readouterr().out
    busy = FakeGitHub(runs_today=[{"id": 899, "created_at": "2026-11-17T09:00:00Z"}])
    monkeypatch.setattr(RD.Dispatcher, "already_today", lambda self: busy.runs_today)
    assert RD.main(["precheck", "--repo", "o/r"], http=busy) == RD.EXIT_TRY_TOMORROW
    monkeypatch.setattr(RD, "budget_precheck", lambda _gh, _b: (False, "tier=green (no surplus)"))
    assert RD.main(["precheck", "--repo", "o/r"], http=FakeGitHub()) == RD.EXIT_TRY_TOMORROW
    assert TOKEN not in capsys.readouterr().out


def test_budget_precheck_reads_the_switch_from_the_default_branch(monkeypatch):
    import base64 as b64

    from alpha_bot.ops import budget as B

    seen = []

    def http(method, url, headers, body):
        seen.append(url)
        if "/contents/config/budget.yml" in url:
            assert "ref=main" in url
            cfg = "optional_jobs:\n  research_run:\n    priority: 4\n    enabled: false\n"
            return RD.Response(200, {}, json.dumps({"content": b64.b64encode(cfg.encode()).decode()}).encode())
        return RD.Response(404, {}, b"{}")

    monkeypatch.setattr(B, "run_check", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not when disabled")))
    gh = RD.GitHubClient("o/r", TOKEN, http, sleep=lambda _s: None)
    ok, why = RD.budget_precheck(gh, "main")
    assert not ok and "disabled" in why and len(seen) == 1


def test_unreachable_artifact_host_is_not_fatal(tmp_path):
    fake = FakeGitHub()

    def http(method, url, headers, body):
        if url.startswith("https://blob.example.net/"):
            raise OSError("blocked by the sandbox proxy")
        return fake(method, url, headers, body)

    gh = RD.GitHubClient("o/r", TOKEN, http, sleep=lambda _s: None)
    d = RD.Dispatcher(gh, sleep=lambda _s: None, now=lambda: NOW, log=lambda _m: None,
                      precheck=lambda _gh, _b: (True, "ok"))
    oc = d.run(BRANCH, PREREG, PID, tmp_path, local_head="abc123")
    assert oc.code == RD.EXIT_OK and "artifact download failed" in oc.detail and TOKEN not in oc.detail
