"""Property tests for the Actions minute budget guard (`ops/budget.py`).

Invariants:
- essential jobs (paper trading, day labs, monitors) run under every tier, day, headroom, and cost;
- a guarded job never spends into the reserve (headroom < cost → skip), and nothing guarded runs in RED;
- RED whenever used ≥ 1,940 or used + reserve ≥ 2,000, whatever the projections;
- the surplus planner never commits more than today's allowance at the worst-case (1.6x) cost;
- the `check` CLI (what the workflows call) never fails its step, whatever the API does.
"""
from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.ops import budget as B

tiers = st.sampled_from(B.TIERS)
days = st.dates(date(2026, 1, 1), date(2027, 12, 31))
minutes = st.floats(-100, 3000, allow_nan=False)


@given(st.sampled_from(B.ESSENTIAL), tiers, days, st.one_of(st.none(), minutes), st.one_of(st.none(), minutes))
def test_essential_jobs_always_run(job, tier, d, headroom, cost):
    run, _ = B.decide(job, tier, d, headroom, cost)
    assert run


@given(st.sampled_from(B.GUARDED), tiers, days, minutes, st.floats(0, 100, allow_nan=False))
def test_guarded_jobs_never_spend_into_the_reserve_or_run_in_red(job, tier, d, headroom, cost):
    run, _ = B.decide(job, tier, d, headroom, cost)
    if (tier == B.RED or headroom < cost) and not (job == "prewarm" and B.month_start_prewarm(d)):
        assert not run      # the month-start prewarm is essential (2026-12-01): a new month's budget


@given(minutes, minutes, minutes, minutes, st.booleans())
def test_red_floor(used, reserve, full, sched, measured):
    tier, _ = B.compute_tier(used, reserve, full, sched, measured)
    if used >= B.RED_USED or used + reserve >= B.CAP:
        assert tier == B.RED
    if tier == B.SURPLUS:
        assert measured and sched < B.SURPLUS_BELOW and full < B.TARGET


task = st.fixed_dictionaries({
    "name": st.sampled_from(["a", "b", "c", "d"]), "priority": st.integers(1, 9), "enabled": st.booleans(),
    "workflow": st.just("optional.yml"), "window": st.sampled_from(["intraday", "after_close"]),
    "cadence": st.sampled_from(["daily", "weekly"]), "cost_minutes": st.floats(0, 60, allow_nan=False),
    "cost_per_slot": st.floats(0, 5, allow_nan=False), "what": st.just("")})


@given(st.lists(task, max_size=6, unique_by=lambda t: t["name"]), st.floats(0, 300, allow_nan=False),
       st.lists(st.fixed_dictionaries({"day": st.sampled_from(["2026-11-16", "2026-11-17"]),
                                       "task": st.sampled_from(["a", "b", "c", "d"]),
                                       "cost": st.floats(0, 50, allow_nan=False)}), max_size=4),
       tiers, st.sampled_from(["intraday", "after_close"]), st.integers(0, 9))
def test_surplus_plan_fits_todays_allowance_at_worst_case_cost(tasks, per_day, dispatched, tier, window, n_slots):
    now = datetime(2026, 11, 17, 21, 35, tzinfo=UTC)
    summary = {"tier": tier, "surplus": {"per_day": per_day}}
    picks, _ = B.plan_surplus(summary, tasks, dispatched, now, window, n_slots)
    if tier != B.SURPLUS:
        assert picks == []
        return
    spent_today = sum(x["cost"] for x in dispatched if x["day"] == "2026-11-17")
    if picks:      # (today's earlier dispatches may already exceed the allowance: then nothing is picked)
        assert sum(p["cost"] * B.OVERRUN for p in picks) <= per_day - spent_today + 1e-9
    for p in picks:
        assert p["enabled"] and p["window"] == window
        if p["cadence"] == "daily":
            assert not any(x["task"] == p["name"] and x["day"] == "2026-11-17" for x in dispatched)


@pytest.mark.parametrize("job", list(B.ESSENTIAL + B.GUARDED))
@pytest.mark.parametrize("failure", [RuntimeError("API down"), TimeoutError("slow"), ValueError("bad json"),
                                     KeyError("workflow_runs")])
def test_check_cli_never_fails_its_step(job, failure, monkeypatch, tmp_path, capsys):
    def boom(self, path, params=None):
        self.requests += 1
        raise failure

    monkeypatch.setattr(B.GitHub, "get", boom)
    out = tmp_path / "gh_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.delenv("BUDGET_OVERRIDE", raising=False)
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "budget.json").write_text("{not json")          # a corrupt cache must not matter either
    rc = B.main(["check", "--job", job, "--now", "2026-11-17T21:30:00Z", "--root", str(tmp_path),
                 "--github-output"])
    assert rc == 0
    text = out.read_text()
    if job == "research":     # research runs only on measured surplus: it fails CLOSED when the API is down
        assert "run=false" in text
    else:
        assert "run=true" in text, "with no API and no cache the guard falls back to GREEN: everything runs"
        printed = capsys.readouterr().out
        assert f"job={job}" in printed


def test_check_cli_uses_a_fresh_cached_red_tier_when_the_api_is_down(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(B.GitHub, "get", lambda self, path, params=None: (_ for _ in ()).throw(RuntimeError("x")))
    monkeypatch.delenv("BUDGET_OVERRIDE", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "budget.json").write_text(json.dumps(
        {"version": 1, "month": "2026-11", "runs": {}, "summary": {"month": "2026-11", "tier": B.RED,
                                                                     "headroom": -5}}))
    for job, want in (("virtual", "run=false"), ("paper", "run=true")):
        assert B.main(["check", "--job", job, "--now", "2026-11-17T21:30:00Z", "--root", str(tmp_path)]) == 0
        assert want in capsys.readouterr().out
    # last month's RED never carries into a new month
    later = (datetime(2026, 12, 1, 15, 0, tzinfo=UTC) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert B.main(["check", "--job", "virtual", "--now", later, "--root", str(tmp_path)]) == 0
    assert "run=true" in capsys.readouterr().out
