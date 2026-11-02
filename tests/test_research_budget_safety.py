"""Proof that enabling `research_run` (config/budget.yml) cannot hurt the essential jobs (paper trading, day labs,
monitors). Offline. Decision 2026-11-02 (ISSUES.md → Decisions): research_run is enabled, SURPLUS tier only.

What is shown:
1. Essential jobs are decided before any config or API is read: the research switch, the tier, an override, the
   API being down: nothing changes their answer (they always run).
2. A research run is admitted only in the SURPLUS tier and only when its worst case (1.6 x 25 = 40 min, the job's
   timeout) fits above the reserve (every essential minute of the rest of the month x 1.3 + 3.3 sigma + 30). Its
   follower publish job (timeout 5 min) fits inside the reserve's 30-minute hung-job pad.
3. A month walked day by day with the real guard (`run_check` -> `summarize`), the research agent asking every
   day and every admitted run billed at its worst case (40 + 5): the essential reserve is intact after every run,
   the month ends below the cap, and every essential decision is identical to the same month with research off.
"""
from __future__ import annotations

import copy
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.ops import budget as B

REPO = Path(__file__).resolve().parents[1]
ON = "optional_jobs:\n  research_run:\n    priority: 4\n    enabled: true\n"
OFF = ON.replace("enabled: true", "enabled: false")
RESEARCH_WORST = 40          # research job timeout-minutes
PUBLISH_WORST = 5            # publish job timeout-minutes
WF_OF = {"paper": ("paper-trade", "paper slot1"), "virtual": ("paper-trade", "virtual forward tests"),
         "prewarm": ("paper-trade", "prewarm slot2"), "lab": ("daylab", "day-trade lab (slot4)"),
         "monitor": ("monitor", "monitor slot1"), "selftest": ("monitor", "selftest")}


def _no_api(*_a):
    raise AssertionError("essential jobs must not call the API")


def _add_day(cache: dict, d: date, profile: dict[str, tuple[int, int]]) -> None:
    for cls, (n, m) in profile.items():
        wf, name = WF_OF[cls]
        for i in range(n):
            cache["runs"][f"{d}-{cls}-{i}"] = {"a": 1, "wf": wf, "ev": "schedule", "c": f"{d}T12:00:00Z",
                                               "jobs": [[name, cls, m, f"{d}T12:{i % 60:02d}:00Z", 0]]}


def _add_research(cache: dict, d: date) -> None:
    cache["runs"][f"{d}-research"] = {"a": 1, "wf": "research-run", "ev": "workflow_dispatch", "c": f"{d}T21:31:00Z",
                                      "jobs": [["research run", "research", RESEARCH_WORST, f"{d}T22:11:00Z", 0],
                                               ["commit results to the research branch", "research", PUBLISH_WORST,
                                                f"{d}T22:16:00Z", 0]]}


def _weekdays(a: date, b: date):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def _walk(profile: dict[str, tuple[int, int]], config: str) -> dict:
    """November 2026 with the given scheduled profile; from Nov 16 the research agent asks the guard daily."""
    cache = {"version": 1, "month": "2026-11", "runs": {}, "scan_from": None, "summary": None, "last_month": None}
    for d in _weekdays(date(2026, 11, 2), date(2026, 11, 13)):
        _add_day(cache, d, profile)
    api = B.GitHub("o/r", None, getter=lambda path, params: {"workflow_runs": []})
    out = {"research_days": [], "essential": [], "min_headroom_after_run": None, "tiers": []}
    for d in _weekdays(date(2026, 11, 16), date(2026, 11, 30)):
        _add_day(cache, d, profile)
        now = datetime(d.year, d.month, d.day, 21, 30, tzinfo=UTC)
        for job in B.ESSENTIAL:
            r = B.run_check(job, B.GitHub("o/r", None, getter=_no_api), now, None, config_text=config,
                            log=lambda _m: None)
            out["essential"].append((str(d), job, r["run"]))
        r = B.run_check("research", api, now, None, cache=copy.deepcopy(cache), cost=25, config_text=config,
                        log=lambda _m: None)
        out["tiers"].append(r["tier"])
        if r["run"]:
            assert r["tier"] == B.SURPLUS
            _add_research(cache, d)
            out["research_days"].append(str(d))
            s = B.summarize(cache, {}, now + timedelta(hours=1))
            # the reserve for every essential minute of the rest of the month is still there after the worst case
            assert s["headroom"] >= 0, s
            assert s["projected"]["essential"] <= B.CAP
            h = s["headroom"]
            out["min_headroom_after_run"] = h if out["min_headroom_after_run"] is None else min(
                out["min_headroom_after_run"], h)
    end = B.summarize(cache, {}, datetime(2026, 11, 30, 23, 59, tzinfo=UTC))
    out["used"] = end["used"]
    return out


ROOMY = {"paper": (10, 2), "virtual": (1, 2), "prewarm": (3, 2), "lab": (7, 1), "monitor": (6, 1), "selftest": (1, 4)}
TIGHT = {**ROOMY, "paper": (10, 5)}           # ~75 min/weekday: about 230 spare minutes, like November 2026
FULL = {**ROOMY, "paper": (10, 7)}            # ~95 min/weekday: no spare minutes at all


def test_essential_jobs_ignore_the_research_switch_tier_override_and_api():
    d = date(2026, 11, 17)
    now = datetime(2026, 11, 17, 21, 30, tzinfo=UTC)
    for job in B.ESSENTIAL:
        for tier in B.TIERS:
            assert B.decide(job, tier, d, headroom=-500.0, cost=99.0, surplus_left_today=0.0)[0]
        for cfg in (ON, OFF, "", None):
            for override in (None, "red", "amber", "surplus", "garbage"):
                r = B.run_check(job, B.GitHub("o/r", None, getter=_no_api), now, override, config_text=cfg,
                                log=lambda _m: None)
                assert r["run"] and r["source"] == "essential" and r["requests"] == 0


@given(tier=st.sampled_from(B.TIERS), headroom=st.one_of(st.none(), st.floats(-500, 2000)),
       left=st.one_of(st.none(), st.floats(-100, 500)), cost=st.floats(0, 60))
def test_research_is_admitted_only_with_surplus_minutes_above_the_reserve(tier, headroom, left, cost):
    run, _ = B.decide("research", tier, date(2026, 11, 17), headroom=headroom, cost=cost, surplus_left_today=left)
    if run:
        assert tier == B.SURPLUS
        assert headroom is not None and headroom >= cost * B.OVERRUN       # CAP - used - reserve >= worst case
        assert left is None or left >= cost * B.OVERRUN


def test_research_worst_case_including_publish_fits_the_reserve_pad():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "research-run.yml").read_text())
    research, publish = wf["jobs"]["research"]["timeout-minutes"], wf["jobs"]["publish"]["timeout-minutes"]
    assert (research, publish) == (RESEARCH_WORST, PUBLISH_WORST)
    task = next(t for t in B.load_tasks(REPO / "config" / "budget.yml") if t["name"] == B.RESEARCH_TASK)
    assert research <= task["cost_minutes"] * B.OVERRUN                       # the guard charges the timeout
    # the publish follower is not charged by the guard; it fits inside the reserve's hung-job pad
    assert publish <= B.STUCK_MINUTES and publish <= B.RESERVE_PAD
    # the surplus planner never dispatches research, even when enabled (only the research agent does)
    tasks = [{**t, "enabled": True} for t in B.load_tasks(REPO / "config" / "budget.yml")]
    summ = {"tier": B.SURPLUS, "surplus": {"per_day": 1000.0, "spendable": 10000.0}}
    picks, _ = B.plan_surplus(summ, tasks, [], datetime(2026, 11, 17, 21, 30, tzinfo=UTC), "after_close", 7)
    assert B.RESEARCH_TASK not in [p["name"] for p in picks]


@pytest.mark.parametrize("profile", [ROOMY, TIGHT, FULL], ids=["roomy", "tight", "full"])
def test_month_walk_research_on_never_changes_essential_decisions_or_breaches_the_reserve(profile):
    on, off = _walk(profile, ON), _walk(profile, OFF)
    assert all(run for _d, _j, run in on["essential"])
    assert on["essential"] == off["essential"]
    assert off["research_days"] == []
    assert on["used"] <= B.CAP and off["used"] <= B.CAP
    assert on["used"] - off["used"] == (RESEARCH_WORST + PUBLISH_WORST) * len(on["research_days"])
    if profile is ROOMY:
        assert len(on["research_days"]) >= 3          # not vacuous: research does run when minutes are spare
    if profile is FULL:
        assert on["research_days"] == []              # no spare minutes: research never runs
    assert len(on["research_days"]) <= len(list(_weekdays(date(2026, 11, 16), date(2026, 11, 30))))


def test_the_shipped_switch_is_on_and_still_read_from_the_default_branch_only():
    assert B.task_enabled((REPO / "config" / "budget.yml").read_text(), B.RESEARCH_TASK)
    wf = (REPO / ".github" / "workflows" / "research-run.yml").read_text()
    assert "ref: ${{ github.event.repository.default_branch }}" in wf and "--config config/budget.yml" in wf
    assert "working-directory: trusted" in wf
