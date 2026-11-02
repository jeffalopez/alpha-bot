"""The suite sees the same environment on Actions as on the Mac (tests/conftest.py strips the workflow env)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_probe_sees_a_clean_env(tmp_path):
    """Runs inside the child pytest below (PARITY_PROBE=1); trivially true in a plain local run."""
    from alpha_bot.execution.live import kill_switch

    assert kill_switch(tmp_path) is None                       # a kill-switch repo variable must not halt the tests
    leaked = sorted(k for k in os.environ if (k.startswith("GITHUB_") and k != "GITHUB_ACTIONS")
                    or k.startswith("RUNNER_") or k in ("ALPHA_BOT_KILL_SWITCH", "TRADING_MODE", "BUDGET_OVERRIDE"))
    assert leaked == []
    if os.environ.get("PARITY_PROBE") == "1":
        assert os.environ.get("GITHUB_ACTIONS") == "true"      # kept: test_chaos_push skips its heavy drills on it


def test_workflow_env_does_not_reach_the_tests(tmp_path):
    summary, out = tmp_path / "summary", tmp_path / "out"
    env = {**os.environ, "PARITY_PROBE": "1", "GITHUB_ACTIONS": "true", "CI": "true",
           "ALPHA_BOT_KILL_SWITCH": "1", "TRADING_MODE": "paper", "BUDGET_OVERRIDE": "red",
           "GITHUB_RUN_ID": "18999999999", "GITHUB_EVENT_NAME": "schedule", "GITHUB_REPOSITORY": "x/y",
           "GITHUB_STEP_SUMMARY": str(summary), "GITHUB_OUTPUT": str(out), "RUNNER_TEMP": str(tmp_path)}
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        f"{Path(__file__).name}::test_probe_sees_a_clean_env"],
                       cwd=ROOT / "tests", env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
