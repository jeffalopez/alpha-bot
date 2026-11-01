"""Chaos drill: many jobs pushing to `paper-reports` at the same time (local bare repo, no network).

The workflows' own shell is executed: the "Check out the paper-reports branch" and "Commit ... to
paper-reports" steps are read from the YAML and run with bash, so a drift between the workflows and the
tested script can't hide. Every drilled job writes JSON state + a runs.log line; afterwards the remote
must hold every job's commit and every JSON file must parse to exactly what its job wrote.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WF = REPO / ".github" / "workflows"
SCRIPT = REPO / "scripts" / "push_paper_reports.sh"
GIT = shutil.which("git") or "/usr/bin/git"
pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
# The three 9-job drills take ~18 s each. They run on every local `pytest -q` (required before every push) and
# in the weekly optional thorough job, but not in the daily monitor self-test on Actions (budget: ~25 billed
# minutes a month for no extra safety, since the workflow text they execute can only change through a push).
heavy = pytest.mark.skipif(os.environ.get("GITHUB_ACTIONS") == "true"
                           and os.environ.get("HYPOTHESIS_PROFILE") != "thorough",
                           reason="9-job drill: local runs and the weekly thorough job only")


def _git(cwd: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run([GIT, "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError(f"git {args}: {p.stderr}")
    return p.stdout


def _wf(name: str) -> dict:
    return yaml.safe_load((WF / name).read_text())


def _step(wf: str, job: str, prefix: str) -> str:
    for s in _wf(wf)["jobs"][job]["steps"]:
        if s.get("name", "").startswith(prefix):
            return s["run"]
    raise KeyError(f"{wf}:{job}: no step {prefix!r}")


# (workflow, job, slot env, files the job's engine writes) — the 9 jobs that push in the same minutes
PAPER_SLOTS = ["slot1", "slot2", "slot3", "slot5", "slot6", "slot8", "slot9"]
MORNING = [("paper-trade.yml", "paper", s) for s in PAPER_SLOTS] + \
          [("daylab.yml", "lab", "slot4"), ("daylab.yml", "lab7", "slot7")]
EVENING = [("monitor.yml", "slot", s) for s in PAPER_SLOTS] + [("monitor.yml", "daylab7", "slot7")]
COMMIT_PREFIX = "Commit"


def _env(job_dir: Path, slot: str, **extra) -> dict[str, str]:
    return {"PATH": os.environ["PATH"], "HOME": str(job_dir), "SLOT": slot,
            "OUT": str(job_dir / "paper-out"), "GITHUB_WORKSPACE": str(job_dir / "ws"),
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
            "PUSH_SLEEP_S": "0.3", **extra}


@pytest.fixture
def origin(tmp_path):
    """A bare 'GitHub' with main (the code: the push script) and, unless fresh, a seeded paper-reports."""
    bare = tmp_path / "origin.git"
    subprocess.run([GIT, "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    seed = tmp_path / "seed"
    subprocess.run([GIT, "init", "-q", "-b", "main", str(seed)], check=True)
    (seed / "scripts").mkdir()
    shutil.copy(SCRIPT, seed / "scripts" / SCRIPT.name)
    (seed / "README").write_text("code\n")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "code")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-q", "origin", "main")
    return bare, seed


def _seed_reports(bare: Path, seed: Path) -> None:
    _git(seed, "checkout", "-q", "--orphan", "paper-reports")
    _git(seed, "rm", "-rfq", ".")
    for s in PAPER_SLOTS + ["slot4", "slot7"]:
        d = seed / "state" / s
        d.mkdir(parents=True, exist_ok=True)
        (d / "seed.json").write_text(json.dumps({"slot": s, "n": 0}))
        (seed / "reports" / s).mkdir(parents=True, exist_ok=True)
        (seed / "reports" / s / "runs.log").write_text(f"seed {s}\n")
        (seed / "alerts" / s / "resolved").mkdir(parents=True, exist_ok=True)        # as on the real branch
        (seed / "alerts" / s / "resolved" / "x-2026-10-30.json").write_text("{}")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "seed")
    _git(seed, "push", "-q", "origin", "paper-reports")


def _prepare(bare: Path, root: Path, wf: str, job: str, slot: str) -> tuple[Path, dict]:
    """A runner: clone main (actions/checkout), then the workflow's own paper-reports checkout step."""
    jd = root / f"{job}-{slot}"
    jd.mkdir(parents=True)
    subprocess.run([GIT, "clone", "-q", str(bare), str(jd / "ws")], check=True)
    env = _env(jd, slot)
    checkout = next(s["run"] for s in _wf(wf)["jobs"][job]["steps"]
                    if s.get("name", "").startswith("Check out the paper-reports branch"))
    subprocess.run(["bash", "-e", "-c", checkout], cwd=jd / "ws", env=env, check=True, capture_output=True)
    return jd, env


def _engine_writes(out: Path, wf: str, job: str, slot: str, tag: str) -> dict:
    """What the job's engine would leave in its own paths (big enough JSON to notice truncation)."""
    payload = {"slot": slot, "job": job, "tag": tag, "positions": {f"S{i}": i * 1.5 for i in range(200)}}
    if wf == "monitor.yml" and job == "slot":
        p = out / "health" / f"{slot}.json"
    elif wf == "monitor.yml":
        p = out / "health" / f"{slot}.json"
    else:
        p = out / "state" / slot / ("daylab.json" if wf == "daylab.yml" else "strategy.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=1))
    rl = out / "reports" / slot / "runs.log"
    rl.parent.mkdir(parents=True, exist_ok=True)
    with rl.open("a") as fh:
        fh.write(f"{tag} {slot} execute ok\n")
    return {"path": str(p.relative_to(out)), "payload": payload, "line": f"{tag} {slot} execute ok"}


def _run_concurrently(jobs: list[tuple[str, str, str]], bare: Path, root: Path, tag: str,
                      extra_env: dict | None = None) -> tuple[list[dict], list[subprocess.CompletedProcess]]:
    prepared = []
    for wf, job, slot in jobs:
        jd, env = _prepare(bare, root, wf, job, slot)
        wrote = _engine_writes(Path(env["OUT"]), wf, job, slot, tag)
        commit = next(s["run"] for s in _wf(wf)["jobs"][job]["steps"] if s.get("name", "").startswith(COMMIT_PREFIX))
        prepared.append((jd, {**env, **(extra_env or {})}, commit, wrote))
    go = root / f"go-{tag}"
    procs = [subprocess.Popen(["bash", "-c", f'while [ ! -f "{go}" ]; do sleep 0.01; done\n{c}'],
                              cwd=jd / "ws", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
             for jd, env, c, _ in prepared]
    time.sleep(0.2)
    go.write_text("")
    results = []
    for p in procs:
        out, _ = p.communicate(timeout=240)
        results.append(subprocess.CompletedProcess(p.args, p.returncode, out, ""))
    return [w for *_, w in prepared], results


def _check_remote(bare: Path, root: Path, wrote: list[dict], n_commits: int) -> Path:
    v = root / "verify"
    if v.exists():
        _git(v, "fetch", "-q", "origin")
        _git(v, "reset", "-q", "--hard", "origin/paper-reports")
    else:
        subprocess.run([GIT, "clone", "-q", "--branch", "paper-reports", str(bare), str(v)], check=True)
    subjects = _git(v, "log", "--format=%s").splitlines()
    assert len([s for s in subjects if s.split(":")[0] in ("paper", "daylab", "monitor")]) >= n_commits, subjects
    for w in wrote:
        assert json.loads((v / w["path"]).read_text()) == w["payload"], w["path"]      # parses, not truncated
        assert w["line"] in (v / "reports" / w["payload"]["slot"] / "runs.log").read_text()
    for p in v.rglob("*.json"):
        if ".git" not in p.parts:
            json.loads(p.read_text())                                                    # nothing corrupt anywhere
    assert not _git(v, "ls-files", "-u")                                                 # no conflict leftovers
    return v


# ====================================================================== the drills
def test_every_workflow_commit_step_uses_the_tested_script():
    """One push loop, the one drilled below: no inline `git push` loops left in any workflow."""
    for name in ("paper-trade.yml", "daylab.yml", "monitor.yml", "optional.yml"):
        for job, spec in _wf(name)["jobs"].items():
            for s in spec.get("steps", []):
                run = s.get("run", "")
                if "git push" in run or "git commit" in run:
                    pytest.fail(f"{name}:{job}:{s.get('name')} pushes inline instead of scripts/{SCRIPT.name}")
                if "paper-reports" in s.get("name", "") and s.get("name", "").startswith(("Commit", "Record")):
                    assert f'"$GITHUB_WORKSPACE/scripts/{SCRIPT.name}"' in run, (name, job, s.get("name"))


@heavy
def test_nine_morning_jobs_push_at_once_and_no_commit_is_lost(origin, tmp_path):
    bare, seed = origin
    _seed_reports(bare, seed)
    wrote, res = _run_concurrently(MORNING, bare, tmp_path / "jobs", "am1")
    assert all(r.returncode == 0 for r in res), [r.stdout for r in res if r.returncode]
    _check_remote(bare, tmp_path, wrote, len(MORNING))


@heavy
def test_evening_monitor_jobs_push_at_once(origin, tmp_path):
    bare, seed = origin
    _seed_reports(bare, seed)
    wrote, res = _run_concurrently(EVENING, bare, tmp_path / "jobs", "pm1")
    assert all(r.returncode == 0 for r in res), [r.stdout for r in res if r.returncode]
    _check_remote(bare, tmp_path, wrote, len(EVENING))


@heavy
def test_paper_reports_branch_missing_entirely_fresh_repo(origin, tmp_path):
    """No paper-reports branch at all: every job creates an orphan, the first push creates the branch,
    the others rebase their root commits onto it. Nothing may be lost, including state written by a paper
    job whose run created no alerts/ directory (a missing path used to void the whole `git add`)."""
    bare, _ = origin
    assert not _git(bare, "branch", "--list", "paper-reports")
    wrote, res = _run_concurrently(MORNING, bare, tmp_path / "jobs", "fresh")
    assert all(r.returncode == 0 for r in res), [r.stdout for r in res if r.returncode]
    v = _check_remote(bare, tmp_path, wrote, len(MORNING))
    assert not (v / "README").exists()                       # main's files never leak onto paper-reports


def test_single_paper_job_on_a_fresh_branch_commits_its_state(origin, tmp_path):
    bare, _ = origin
    wrote, res = _run_concurrently([("paper-trade.yml", "paper", "slot1")], bare, tmp_path / "jobs", "one")
    assert res[0].returncode == 0, res[0].stdout
    assert "nothing to commit" not in res[0].stdout
    _check_remote(bare, tmp_path, wrote, 1)


def test_push_survives_more_rejections_than_the_old_five_attempt_loop(origin, tmp_path):
    """Deterministic contention: the remote rejects the job's first 5 pushes (as if 5 other jobs won the race
    each time). The old inline loop made 5 pushes and never pushed after its last rebase: commit lost."""
    bare, seed = origin
    _seed_reports(bare, seed)
    hook = bare / "hooks" / "pre-receive"
    counter = tmp_path / "rejections"
    counter.write_text("0")
    hook.write_text(f'#!/usr/bin/env bash\nn=$(cat "{counter}")\nif [ "$n" -lt 5 ]; then echo $((n+1)) > "{counter}"; '
                    'echo "simulated race" >&2; exit 1; fi\nexit 0\n')
    hook.chmod(0o755)
    wrote, res = _run_concurrently([("paper-trade.yml", "paper", "slot2")], bare, tmp_path / "jobs", "hammer",
                                   extra_env={"PUSH_SLEEP_S": "0.05"})
    assert res[0].returncode == 0, res[0].stdout
    assert "pushed (attempt 6)" in res[0].stdout
    _check_remote(bare, tmp_path, wrote, 1)


def test_rebase_conflict_fails_loudly_and_never_overwrites_the_remote(origin, tmp_path):
    bare, seed = origin
    _seed_reports(bare, seed)
    jd, env = _prepare(bare, tmp_path / "jobs", "paper-trade.yml", "paper", "slot1")
    out = Path(env["OUT"])
    (out / "state/slot1/seed.json").write_text(json.dumps({"slot": "slot1", "n": "mine"}))
    # someone else changes the same file first
    other = tmp_path / "other"
    subprocess.run([GIT, "clone", "-q", "--branch", "paper-reports", str(bare), str(other)], check=True)
    (other / "state/slot1/seed.json").write_text(json.dumps({"slot": "slot1", "n": "theirs"}))
    _git(other, "commit", "-qam", "paper: slot1 (theirs)")
    _git(other, "push", "-q", "origin", "HEAD:paper-reports")
    commit = _step("paper-trade.yml", "paper", COMMIT_PREFIX)
    r = subprocess.run(["bash", "-c", commit], cwd=jd / "ws", env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "conflicted" in r.stdout
    v = tmp_path / "v"
    subprocess.run([GIT, "clone", "-q", "--branch", "paper-reports", str(bare), str(v)], check=True)
    assert json.loads((v / "state/slot1/seed.json").read_text())["n"] == "theirs"
    assert not (out / ".git").is_file() or "rebase" not in _git(out, "status")      # rebase aborted cleanly
