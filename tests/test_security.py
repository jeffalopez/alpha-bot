"""Security invariants of the workflows and the repo (security review 2026-11, reports/security/2026-11_review.md).

Offline. Each test pins one rule so a later edit can't silently undo it:
- no `${{ ... }}` expression inside a shell `run:` block (script injection: inputs go through env vars);
- every action pinned to a full commit SHA;
- read-only token by default; only jobs that push get `contents: write`, only jobs that dispatch get `actions: write`;
- secrets only ever appear as env values, never in `run:` / `with:`;
- no pull_request_target / pull_request / issue_comment / workflow_run triggers (no fork- or comment-driven runs);
- research-branch code never runs next to a push-capable token;
- only a future live-trade.yml may name the live keys;
- no Alpaca key-shaped strings in tracked files; Settings never prints its keys.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
WF_FILES = sorted(p.name for p in WORKFLOWS.glob("*.yml"))
SHA_PIN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
FORBIDDEN_TRIGGERS = {"pull_request", "pull_request_target", "issue_comment", "workflow_run"}


def _wf(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text())


def _jobs():
    for name in WF_FILES:
        for jid, job in _wf(name)["jobs"].items():
            yield name, jid, job


def test_there_are_workflows_to_check():
    assert {"paper-trade.yml", "monitor.yml", "daylab.yml", "optional.yml"} <= set(WF_FILES)


@pytest.mark.parametrize("name", WF_FILES)
def test_no_expressions_inside_run_blocks(name):
    for jid, job in _wf(name)["jobs"].items():
        for s in job.get("steps", []):
            assert "${{" not in s.get("run", ""), f"{name}:{jid}:{s.get('name')}: pass it through env instead"


@pytest.mark.parametrize("name", WF_FILES)
def test_every_action_is_pinned_to_a_commit_sha(name):
    for jid, job in _wf(name)["jobs"].items():
        for s in job.get("steps", []):
            if "uses" in s:
                assert SHA_PIN.match(s["uses"]), f"{name}:{jid}: {s['uses']} is not pinned to a 40-hex commit SHA"


@pytest.mark.parametrize("name", WF_FILES)
def test_no_untrusted_triggers(name):
    on = _wf(name)[True]                       # PyYAML reads `on:` as True
    assert not FORBIDDEN_TRIGGERS & set(on if isinstance(on, dict) else [on])


@pytest.mark.parametrize("name", WF_FILES)
def test_least_privilege_token(name):
    wf = _wf(name)
    assert wf["permissions"] == {"contents": "read"}, "workflow default must be read-only"
    for jid, job in wf["jobs"].items():
        perms = job.get("permissions")
        assert isinstance(perms, dict), f"{name}:{jid} must declare its own permissions"
        runs = " ".join(s.get("run", "") for s in job.get("steps", []))
        # the shared push scripts run git push (paper-reports; release.yml's tag-only promote)
        pushes = "git push" in runs or "push_paper_reports.sh" in runs or "promote_release.sh" in runs
        assert (perms.get("contents") == "write") == pushes, f"{name}:{jid}: contents: write iff it pushes"
        assert perms.get("actions") != "write" or "--dispatch" in runs, f"{name}:{jid}: actions: write only to dispatch"
        assert set(perms) <= {"contents", "actions"}, f"{name}:{jid}: unexpected scopes {perms}"


def _strings(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, (*path, k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _strings(v, (*path, i))
    elif isinstance(x, str):
        yield path, x


@pytest.mark.parametrize("name", WF_FILES)
def test_secrets_only_as_env_values(name):
    for path, s in _strings(_wf(name)):
        if "secrets." in s or "secrets[" in s:
            assert len(path) >= 2 and path[-2] == "env", f"{name}: secret used outside an env mapping at {path}"


def test_research_branch_code_never_runs_with_a_push_token():
    if "research-run.yml" not in WF_FILES:
        pytest.skip("no research-run.yml")
    jobs = _wf("research-run.yml")["jobs"]
    for jid, job in jobs.items():
        steps = job["steps"]
        branch_checkout = [s for s in steps if "inputs.ref" in str(s.get("with", {}).get("ref", ""))]
        runs_code = any("pip install" in s.get("run", "") or "python -m" in s.get("run", "") for s in steps)
        if branch_checkout and runs_code:
            assert job["permissions"].get("contents") == "read", jid
            for s in steps:
                if s.get("uses", "").startswith("actions/checkout"):
                    assert s["with"].get("persist-credentials") is False, f"{jid}: checkout must not persist the token"
        if job["permissions"].get("contents") == "write":
            assert not runs_code and not any("pip install" in s.get("run", "") for s in steps), jid


def test_only_live_trade_workflow_may_name_live_keys():
    for name in WF_FILES:
        if name != "live-trade.yml":
            assert "ALPACA_LIVE_" not in (WORKFLOWS / name).read_text(), name


def test_paper_workflows_hardcode_paper_mode():
    for name in WF_FILES:
        if name != "live-trade.yml":
            assert _wf(name)["env"]["TRADING_MODE"] == "paper", name


KEY_SHAPE = re.compile(rb"\b(?:PK|AK)[A-Z0-9]{16,}\b")


def test_no_alpaca_key_shaped_strings_in_tracked_files():
    try:
        files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True,
                               timeout=60).stdout.split(b"\0")
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git not available")
    hits = []
    for f in files:
        p = REPO / f.decode()
        if not f or not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        if KEY_SHAPE.search(p.read_bytes()):
            hits.append(f.decode())                     # the path only, never the matched value
    assert not hits, f"key-shaped strings in {hits}"


def test_settings_repr_never_shows_keys():
    from alpha_bot.config import load_settings

    s = load_settings({"ALPACA_API_KEY": "KEYVALUE123", "ALPACA_SECRET_KEY": "SECRETVALUE456"})
    for text in (repr(s), str(s), f"{s}"):
        assert "KEYVALUE123" not in text and "SECRETVALUE456" not in text
    assert s.api_key == "KEYVALUE123"                   # still usable
