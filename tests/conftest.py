"""Shared pytest config. Hypothesis profiles for the property suite (tests/property/):

- "ci" (default): 50 examples per property, fast enough for every `pytest -q`.
- "thorough": thousands of examples. Run before merging engine/risk changes:
  `HYPOTHESIS_PROFILE=thorough pytest -q tests/property`.
"""
from __future__ import annotations

import os

import pytest
from hypothesis import HealthCheck, settings

_COMMON = dict(deadline=None, print_blob=True,
               suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large, HealthCheck.filter_too_much])
settings.register_profile("ci", max_examples=50, **_COMMON)
settings.register_profile("thorough", max_examples=3000, **_COMMON)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

# Excess-of-T-bill Sharpe: never download recent T-bill rates during tests (data/riskfree.py).
os.environ.setdefault("ALPHA_BOT_RF_OFFLINE", "1")

# The suite must see the same environment on Actions as on the Mac (a Mac pass = a release pass). The workflows
# that run pytest (release.yml tests, monitor.yml self-test, optional.yml thorough) export per-run and repo-variable
# values the code under test reads: with ALPHA_BOT_KILL_SWITCH set as a repo variable every engine test saw a
# halted engine and the release could never promote a fix while trading was halted; GITHUB_STEP_SUMMARY / _OUTPUT
# made CLI tests append fake budget verdicts to the real run's summary; GITHUB_EVENT_NAME=schedule changed the
# budget guard's release branch; GITHUB_RUN_ID leaked into reports (2026-11-02). Tests that need one set it with
# monkeypatch. GITHUB_ACTIONS / CI stay: tests/test_chaos_push.py uses them on purpose to skip its heavy drills.
CI_ENV_STRIPPED = ("ALPHA_BOT_KILL_SWITCH", "TRADING_MODE", "OUT", "WEEKLY", "COST", "LIVE_TRADING_APPROVED",
                   "BUDGET_OVERRIDE", "BUDGET_FORCE", "GH_TOKEN", "PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS",
                   "LIVE_ENABLED", "LIVE_CAPITAL_CAP", "ALPACA_LIVE_API_KEY", "ALPACA_LIVE_SECRET_KEY",
                   "ACCOUNT_ACTIONS_TOKEN", "BUDGET_ACCOUNT_REPOS", "BUDGET_OTHER_REPOS_MINUTES")
for _k in list(os.environ):
    if _k in CI_ENV_STRIPPED or ((_k.startswith("GITHUB_") or _k.startswith("RUNNER_"))
                                 and _k not in ("GITHUB_ACTIONS",)):
        del os.environ[_k]

# The budget guard counts the other repos sharing the account's minutes (ops/budget.py refresh_others). The suite
# models alpha-bot alone, as before 2026-12-14; tests/test_budget_account.py unsets this to test the account-wide path.
os.environ["BUDGET_ACCOUNT_REPOS"] = "none"


@pytest.fixture(autouse=True)
def _restore_research_only_flag(monkeypatch):
    """Scripts' main() sets ALPHA_BOT_RESEARCH_ONLY=1 for their whole process (correct in production: no order can
    leave a research run). In the shared pytest worker it leaked into later tests (2026-12-28: forward_bench's tests
    made 8 order-path tests fail depending on xdist order). Every test starts from the environment it was given and
    any change is undone afterwards."""
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", os.environ.get("ALPHA_BOT_RESEARCH_ONLY", ""))
    yield
