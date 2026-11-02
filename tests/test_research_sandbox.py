"""`scripts/research_dispatch.py sandbox-run`: the research engineer runs the research runner in its own cloud session
(the default venue, no Actions minutes) and commits exactly what research-run.yml's publish job would. Offline: a
throwaway git repo and a fake runner. Also checks that the routine prompt and the helper agree."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if "research_dispatch" in sys.modules:
    RD = sys.modules["research_dispatch"]
else:
    _spec = importlib.util.spec_from_file_location("research_dispatch", REPO / "scripts" / "research_dispatch.py")
    RD = importlib.util.module_from_spec(_spec)
    sys.modules["research_dispatch"] = RD
    _spec.loader.exec_module(RD)

BRANCH, PREREG, PID = "research/mom-qqq", "research/prereg/mom-qqq.md", "mom-qqq"
NO_CHECKS = lambda *a, **k: []           # noqa: E731 - local_checks itself is tested in test_research_dispatch.py


def _g(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=env).stdout


def _repo(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    _g(tmp_path, "init", "-q", "-b", "main")
    _g(tmp_path, "config", "user.name", "t")
    _g(tmp_path, "config", "user.email", "t@t")
    (tmp_path / "research" / "results").mkdir(parents=True)
    (tmp_path / "research" / "trials.csv").write_text("timestamp,strategy\n")
    (tmp_path / "research" / "prereg_runs.csv").write_text("id,path\n")
    _g(tmp_path, "add", ".")
    _g(tmp_path, "commit", "-qm", "init")
    _g(tmp_path, "checkout", "-qb", BRANCH)
    p = tmp_path / PREREG
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\nschema: 1\nid: {PID}\ndata: {{source: longhist, symbols: [SPY, CASH]}}\n---\n# prereg\n")
    _g(tmp_path, "add", ".")
    _g(tmp_path, "commit", "-qm", "prereg alone")
    return tmp_path


def _fake_runner(rc: int | None = 0, log: str = "", stray: str | None = None):
    seen: dict = {}

    def run(cmd, env, cwd, log_path, timeout_s):
        seen.update(cmd=cmd, env=env, home_empty=not any(Path(env["HOME"]).iterdir()))
        log_path.write_text(log)
        if rc == 0:
            (cwd / "research" / "results" / f"{PID}.md").write_text("# Research result\n")
            (cwd / "research" / "results" / f"{PID}.json").write_text(json.dumps(
                {"verdict": "FAIL", "bars": [{"bar": "x", "ok": False, "detail": "d"}],
                 "venue": env["ALPHA_BOT_RESEARCH_VENUE"]}))
            with (cwd / "research" / "trials.csv").open("a") as f:
                f.write("t,s\n")
            with (cwd / "research" / "prereg_runs.csv").open("a") as f:
                f.write(f"{PID},{PREREG}\n")
        if stray:
            (cwd / stray).write_text("stray\n")
        return rc
    return run, seen


def test_runs_the_runner_scrubbed_and_commits_exactly_the_publish_paths(tmp_path, monkeypatch):
    repo = _repo(tmp_path / "r")
    code_sha = _g(repo, "rev-parse", "HEAD").strip()
    monkeypatch.setenv("GH_TOKEN", "ghp_secret_never_passed")
    monkeypatch.setenv("ALPACA_API_KEY", "nope")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    run, seen = _fake_runner()
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "out", "main", cwd=repo, runner=run, checks=NO_CHECKS)
    assert oc.code == RD.EXIT_OK and oc.status == "ran" and oc.verdict == "FAIL"
    env = seen["env"]
    assert not {"GH_TOKEN", "ALPACA_API_KEY", "GITHUB_ACTIONS"} & set(env) and seen["home_empty"]
    assert env["CI"] == "true" and env["ALPHA_BOT_RESEARCH_ONLY"] == "1"
    assert env["ALPHA_BOT_RESEARCH_VENUE"] == RD.SANDBOX_VENUE == "routine_sandbox"
    assert seen["cmd"][1:] == ["-m", "alpha_bot.research.runner", "run", PREREG]      # research-run.yml's command
    msg = _g(repo, "log", "-1", "--format=%B")
    assert msg.startswith(f"research: results for {PREREG} (routine_sandbox, code {code_sha[:12]})")
    assert "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" in msg
    assert sorted(_g(repo, "show", "--name-only", "--format=", "HEAD").split()) == sorted(RD.results_paths(PID))
    assert sorted(oc.files) == sorted(RD.results_paths(PID))


@pytest.mark.parametrize("rc, log, code, status", [
    (3, "REFUSED: prereg x is not committed", RD.EXIT_FAILED, "runner_refused"),
    (1, "urllib.error.URLError: <urlopen error [Errno -3] Temporary failure in name resolution>",
     RD.EXIT_NO_DATA, "data_unavailable"),
    (1, "requests.exceptions.ConnectionError: Max retries exceeded", RD.EXIT_NO_DATA, "data_unavailable"),
    (1, "Traceback ... ZeroDivisionError", RD.EXIT_FAILED, "runner_nonzero"),
    (None, "", RD.EXIT_FAILED, "sandbox_timeout"),
])
def test_failures_commit_nothing(tmp_path, rc, log, code, status):
    repo = _repo(tmp_path / "r")
    before = _g(repo, "rev-parse", "HEAD")
    run, _ = _fake_runner(rc=rc, log=log)
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "out", "main", cwd=repo, runner=run, checks=NO_CHECKS)
    assert (oc.code, oc.status) == (code, status)
    assert _g(repo, "rev-parse", "HEAD") == before


def test_stray_files_are_never_committed_a_used_home_and_alpaca_preregs_are_refused(tmp_path):
    repo = _repo(tmp_path / "r")
    run, _ = _fake_runner(stray="stray.txt")
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "o1", "main", cwd=repo, runner=run, checks=NO_CHECKS)
    assert oc.code == RD.EXIT_OK and "stray.txt" not in _g(repo, "show", "--name-only", "--format=", "HEAD")
    (tmp_path / "o2" / "home").mkdir(parents=True)
    (tmp_path / "o2" / "home" / "old.pkl").write_text("cache")
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "o2", "main", cwd=repo, runner=run, checks=NO_CHECKS)
    assert oc.status == "home_not_empty"
    p = repo / PREREG
    p.write_text(p.read_text().replace("source: longhist, symbols: [SPY, CASH]", "source: alpaca_universe"))
    _g(repo, "commit", "-qam", "alpaca")
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "o3", "main", cwd=repo, runner=run, checks=NO_CHECKS)
    assert oc.code == RD.EXIT_INVALID and "alpaca_universe" in oc.detail


def test_local_check_failures_stop_before_the_runner(tmp_path):
    repo = _repo(tmp_path / "r")
    run, seen = _fake_runner()
    oc = RD.sandbox_run(BRANCH, PREREG, tmp_path / "o", "main", cwd=repo, runner=run,
                        checks=lambda *a, **k: ["prereg is not committed"])
    assert oc.code == RD.EXIT_INVALID and not seen


def test_routine_prompt_and_helper_agree():
    """ops/routines/research_engineer.md drives the helper: the default venue and its exit codes, the optional
    Actions venue, and the results commit (the publish job's analogue, same subject)."""
    prompt = (REPO / "ops" / "routines" / "research_engineer.md").read_text()
    wf = (REPO / ".github" / "workflows" / "research-run.yml").read_text()
    assert "research_dispatch.py sandbox-run --branch research/<id> --prereg <prereg>" in prompt
    assert "research_dispatch.py run --branch research/<id> --prereg <prereg>" in prompt       # optional venue kept
    assert "routine_sandbox" in prompt and "exit 6" in prompt.lower()
    assert RD.RESULTS_COMMIT.startswith("research: results for {prereg}")
    assert 'git commit -qm "research: results for $PREREG' in wf                 # same subject as the publish job
    for p in RD.results_paths("<id>"):
        assert p in prompt, p
    assert "git add research/results research/trials.csv research/prereg_runs.csv" in wf
