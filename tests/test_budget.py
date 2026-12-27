"""GitHub Actions minute budget guard (src/alpha_bot/ops/budget.py), its workflow wiring and config. Offline."""
from __future__ import annotations

import base64
import copy
import json
import math
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from alpha_bot.ops import budget as B

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
UTC = UTC


def _job(name, start, secs, conclusion="success", labels=("ubuntu-latest",), steps=None, status="completed"):
    st = datetime.fromisoformat(start).replace(tzinfo=UTC)
    return {"name": name, "status": status, "conclusion": conclusion, "labels": list(labels),
            "started_at": st.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "completed_at": (st + timedelta(seconds=secs)).strftime("%Y-%m-%dT%H:%M:%SZ") if status == "completed"
            else None, "steps": steps or []}


class FakeAPI:
    """Serves runs/jobs/contents like the REST API and counts requests."""

    def __init__(self, runs: list[dict], jobs: dict[int, list[dict]], cache: dict | None = None):
        self.runs, self.jobs, self.cache, self.calls = runs, jobs, cache, []

    def __call__(self, path, params):
        self.calls.append(path)
        if path.endswith("/actions/runs"):
            lo = params["created"][2:]
            sel = [r for r in self.runs if r["created_at"] >= lo]
            page = params["page"]
            return {"workflow_runs": sel[(page - 1) * 100: page * 100]}
        if "/contents/" in path:
            if self.cache is None:
                raise FileNotFoundError(path)
            return {"content": base64.b64encode(json.dumps(self.cache).encode()).decode()}
        rid = int(path.split("/runs/")[1].split("/")[0])
        return {"jobs": self.jobs[rid]}


def _run(rid, wf, created, event="schedule", attempt=1, status="completed"):
    return {"id": rid, "name": wf, "event": event, "created_at": created, "run_attempt": attempt, "status": status}


# ====================================================================== minutes
@pytest.mark.parametrize("secs, want", [(0.5, 1), (59, 1), (60, 1), (61, 2), (119, 2), (120, 2), (3601, 61)])
def test_job_minutes_round_up_per_job(secs, want):
    j = _job("paper slot1", "2026-11-02T12:50:00", 0)
    j["completed_at"] = (B._ts(j["started_at"]) + timedelta(seconds=secs)).isoformat()
    assert B.job_minutes(j) == want


def test_skipped_never_started_and_os_multipliers():
    assert B.job_minutes(_job("x", "2026-11-02T12:50:00", 30, conclusion="skipped")) == 0
    j = _job("x", "2026-11-02T12:50:00", 30)
    j["started_at"] = None
    assert B.job_minutes(j) == 0
    assert B.job_minutes(_job("x", "2026-11-02T12:50:00", 0)) == 0                       # zero-length
    assert B.job_minutes(_job("x", "2026-11-02T12:50:00", 61, labels=["windows-latest"])) == 4
    assert B.job_minutes(_job("x", "2026-11-02T12:50:00", 61, labels=["macos-14"])) == 20
    running = _job("x", "2026-11-02T12:50:00", 0, status="in_progress", conclusion=None)
    assert B.job_minutes(running, now=datetime(2026, 11, 2, 12, 52, 30, tzinfo=UTC)) == 3


def test_classify_jobs_and_budget_skip_detection():
    assert B.classify("paper-trade", "paper slot3") == "paper"
    assert B.classify("paper-trade", "prewarm slot6") == "prewarm"
    assert B.classify("paper-trade", "virtual forward tests") == "virtual"
    assert B.classify("daylab", "day-trade lab (slot4)") == "lab"
    assert B.classify("monitor", "selftest") == "selftest"
    assert B.classify("monitor", "monitor slot4 (day-trade lab) + combined") == "monitor"
    assert B.classify("monitor", "combined") == "monitor"
    assert B.classify("optional", "optional intraday slot1") == "optional"
    assert B.classify("research-run", "research run") == "research"
    assert B.classify("live-trade", "live run") == "paper"         # real trading: the essential class
    assert B.classify("live-trade", "live gate (keyless)") == "paper"
    assert B.classify("ci", "lint") == "other"
    steps = [{"name": n, "conclusion": c} for n, c in [
        ("Set up job", "success"), ("Run actions/checkout@v4", "success"), ("Budget guard", "success"),
        ("Install", "skipped"), ("Update the virtual forward tests", "skipped"),
        ("Post Run actions/checkout@v4", "success"), ("Complete job", "success")]]
    assert B.budget_skipped({"steps": steps})
    ran = copy.deepcopy(steps)
    ran[3]["conclusion"] = "success"
    assert not B.budget_skipped({"steps": ran})
    assert not B.budget_skipped({"steps": [s for s in steps if s["name"] != "Budget guard"]})


# ====================================================================== month boundary + cache
def test_month_boundary_counts_jobs_by_completion_and_rolls_the_cache():
    runs = [_run(1, "monitor", "2026-10-31T23:58:00Z"), _run(2, "paper-trade", "2026-10-30T12:50:00Z"),
            _run(3, "daylab", "2026-11-02T19:20:00Z")]
    jobs = {1: [_job("selftest", "2026-10-31T23:58:30", 50), _job("monitor slot1", "2026-10-31T23:59:30", 90)],
            2: [_job("paper slot1", "2026-10-30T12:50:10", 60)],
            3: [_job("day-trade lab (slot4)", "2026-11-02T19:21:00", 70)]}
    api = B.GitHub("o/r", None, getter=FakeAPI(runs, jobs))
    now = datetime(2026, 11, 2, 20, 0, tzinfo=UTC)
    cache, live = B.refresh(api, None, now)
    s = B.summarize(cache, live, now)
    # selftest finished Oct 31 (October); monitor slot1 finished Nov 1 00:01 (November, 2 min); lab 2 min
    assert s["month"] == "2026-11" and s["used"] == 2 + 2
    assert s["used_by_class"] == {"lab": 2, "monitor": 2}
    # at the next month the cache restarts and keeps last month's measured profile as the prior
    cache["summary"] = s
    rolled = B.roll_month(cache, datetime(2026, 12, 1, 6, tzinfo=UTC))
    assert rolled["month"] == "2026-12" and rolled["runs"] == {} and rolled["last_month"]["used"] == 4


def test_refresh_caches_completed_runs_and_refetches_reruns():
    runs = [_run(i, "daylab", f"2026-11-02T19:{i:02d}:00Z") for i in range(1, 6)]
    jobs = {i: [_job("day-trade lab (slot4)", f"2026-11-02T19:{i:02d}:10", 30)] for i in range(1, 6)}
    fake = FakeAPI(runs, jobs)
    now = datetime(2026, 11, 2, 21, tzinfo=UTC)
    cache, _ = B.refresh(B.GitHub("o/r", None, getter=fake), None, now)
    assert len(cache["runs"]) == 5 and len(fake.calls) == 1 + 5
    fake.calls.clear()
    cache, _ = B.refresh(B.GitHub("o/r", None, getter=fake), cache, now)
    assert len(fake.calls) == 1                                        # only the runs list: everything cached
    runs[2]["run_attempt"] = 2                                         # a re-run bills again
    jobs[3].append(_job("day-trade lab (slot4)", "2026-11-02T20:30:00", 130))
    fake.calls.clear()
    cache, _ = B.refresh(B.GitHub("o/r", None, getter=fake), cache, now, full=True)
    assert len(fake.calls) == 2 and B.summarize(cache, {}, now)["used"] == 5 + 3


def test_refresh_records_each_runs_outcome_and_failed_jobs_without_extra_requests():
    runs = [{**_run(1, "release", "2026-11-03T07:15:00Z"), "conclusion": "failure"},
            {**_run(2, "daylab", "2026-11-03T19:20:00Z"), "conclusion": "success"}]
    jobs = {1: [_job("release workflow check", "2026-11-03T07:15:10", 90),
                _job("tests", "2026-11-03T07:17:00", 400, conclusion="failure"),
                _job("promote", "2026-11-03T07:25:00", 0, conclusion="skipped")],
            2: [_job("day-trade lab (slot4)", "2026-11-03T19:21:00", 70)]}
    fake = FakeAPI(runs, jobs)
    cache, _ = B.refresh(B.GitHub("o/r", None, getter=fake), None, datetime(2026, 11, 3, 21, 30, tzinfo=UTC))
    assert len(fake.calls) == 1 + 2                                   # same requests as before
    assert (cache["runs"]["1"]["k"], cache["runs"]["1"]["fj"]) == ("failure", ["tests"])
    assert (cache["runs"]["2"]["k"], cache["runs"]["2"]["fj"]) == ("success", [])
    assert B.valid_cache(cache) is cache


def test_in_progress_runs_count_but_are_not_cached():
    runs = [_run(1, "paper-trade", "2026-11-02T12:50:00Z", status="in_progress")]
    jobs = {1: [_job("paper slot1", "2026-11-02T12:50:10", 70),
                _job("virtual forward tests", "2026-11-02T12:52:00", 0, status="in_progress", conclusion=None)]}
    now = datetime(2026, 11, 2, 12, 53, 30, tzinfo=UTC)
    cache, live = B.refresh(B.GitHub("o/r", None, getter=FakeAPI(runs, jobs)), None, now)
    assert cache["runs"] == {} and "1" in live
    assert B.summarize(cache, live, now)["used"] == 2 + 2


# ====================================================================== projection + tiers
def _sched_month(n_days: int, minutes_per_day: dict[str, tuple[int, int]], start=date(2026, 11, 2)):
    """A cache with `n_days` weekdays of scheduled runs: class -> (jobs per day, minutes per job)."""
    wf_of = {"paper": ("paper-trade", "paper slot1"), "virtual": ("paper-trade", "virtual forward tests"),
             "prewarm": ("paper-trade", "prewarm slot3"), "lab": ("daylab", "day-trade lab (slot4)"),
             "monitor": ("monitor", "monitor slot1"), "selftest": ("monitor", "selftest")}
    runs, d, k = {}, start, 0
    while k < n_days:
        if d.weekday() < 5:
            for cls, (n, m) in minutes_per_day.items():
                wf, name = wf_of[cls]
                for i in range(n):
                    rid = f"{d}-{cls}-{i}"
                    runs[rid] = {"a": 1, "wf": wf, "ev": "schedule", "c": f"{d}T12:00:00Z",
                                 "jobs": [[name, cls, m, f"{d}T12:{i % 60:02d}:00Z", 0]]}
            k += 1
        d += timedelta(days=1)
    return {"version": 1, "month": "2026-11", "runs": runs, "scan_from": None, "summary": None, "last_month": None}


NORMAL = {"paper": (10, 2), "virtual": (1, 2), "prewarm": (3, 2), "lab": (7, 1), "monitor": (6, 1), "selftest": (1, 4)}


def test_projection_uses_measured_profile_and_month_edge_extras():
    cache = _sched_month(10, NORMAL)                       # Nov 2-13 (Nov 2-3 are month-edge days)
    now = datetime(2026, 11, 16, 6, tzinfo=UTC)            # Monday, nothing run yet today
    s = B.summarize(cache, {}, now)
    per_day = 20 + 2 + 6 + 7 + 6 + 4
    assert s["used"] == 10 * per_day
    p = s["profile"]
    assert p["paper"]["jobs_per_weekday"] == pytest.approx(10) and p["paper"]["avg_minutes"] == pytest.approx(2)
    assert "measured" in p["selftest"]["source"]
    assert s["daily"]["full"] == pytest.approx(per_day)
    future = B.weekdays_between(date(2026, 11, 17), date(2026, 11, 30))     # 10
    extras = sum(B.EXTRAS["last_session"].values())        # Nov 30 is the last weekday; the 1st is past
    assert s["projected"]["full"] == pytest.approx(s["used"] + per_day + future * per_day + extras)
    ess = 20 + 7 + 6 + (1 + 1 + 3) * B.SKIP_COST
    assert s["daily"]["essential"] == pytest.approx(ess)
    assert s["projected"]["essential"] < s["projected"]["amber"] < s["projected"]["full"]
    assert s["reserve"] == pytest.approx(B.reserve_for(future + 1, ess, s["profile_stats"]["cv"]))


def test_budget_skipped_jobs_do_not_lower_the_projection():
    cache = _sched_month(10, NORMAL)
    for run in cache["runs"].values():                     # AMBER skipped the virtual job on alternate days
        for j in run["jobs"]:
            if j[1] == "virtual" and int(run["c"][8:10]) % 2:
                j[2], j[4] = 1, 1
    s = B.summarize(cache, {}, datetime(2026, 11, 16, 6, tzinfo=UTC))
    assert s["profile"]["virtual"]["avg_minutes"] == pytest.approx(2)
    assert s["skipped_jobs"] and all(x["class"] == "virtual" for x in s["skipped_jobs"])


def test_profile_counts_dispatched_routine_runs_over_the_recent_window():
    """2026-11-18: the trading / lab / monitor runs are dispatched on time (cloud dispatcher, Mac fallback) while the
    crons fire hours late as 1-minute no-ops, so the profile counts non-practice dispatches too (practice ones are
    class `manual`), only over the last PROFILE_WINDOW weekdays (a schedule change shows within a week), and never a
    job that billed nothing (skipped matrix legs / gates)."""
    cache = _sched_month(10, NORMAL)                       # Nov 2-13, cron-driven
    for rid, run in list(cache["runs"].items()):           # from Nov 9: the same work arrives by dispatch, + 0-min legs
        if run["c"] >= "2026-11-09":
            run["ev"] = "workflow_dispatch"
            cache["runs"][f"{rid}-skipped"] = {**run, "jobs": [[run["jobs"][0][0], run["jobs"][0][1], 0,
                                                                run["jobs"][0][3], 0]]}
        if run["c"] >= "2026-11-09" and run["jobs"][0][1] == "monitor":   # the shape change: 6 x 1 -> 2 x 3
            run["jobs"][0][2] = 3 if rid.endswith(("-0", "-1")) else 0
    d = date(2026, 11, 13)
    cache["runs"]["practice"] = {"a": 1, "wf": "paper-trade", "ev": "workflow_dispatch", "c": f"{d}T15:00:00Z",
                                 "jobs": [["paper slot1", "manual", 13, f"{d}T15:10:00Z", 0]]}
    s = B.summarize(cache, {}, datetime(2026, 11, 16, 6, tzinfo=UTC))
    p = s["profile"]
    assert B.window_start(date(2026, 11, 16)) == date(2026, 11, 5)          # 7 weekdays back
    assert p["paper"]["jobs_per_weekday"] == pytest.approx(10)              # dispatched runs count, 0-min ones don't
    assert p["monitor"]["jobs_per_weekday"] < 6 and p["monitor"]["avg_minutes"] > 1   # the new shape shows already
    assert p["paper"]["avg_minutes"] == pytest.approx(2)                    # the practice run is `manual`
    assert B.is_routine({"ev": "workflow_dispatch", "cls": "lab"}) and B.is_routine({"ev": "schedule", "cls": "x"})
    assert not B.is_routine({"ev": "workflow_dispatch", "cls": "manual"})
    assert not B.is_routine({"ev": "workflow_dispatch", "cls": "release"})  # releases are surplus spending
    assert not B.is_routine({"ev": "push", "cls": "release"})


def test_prior_profile_until_three_weekdays_are_measured():
    s = B.summarize(B.empty_cache("2026-11"), {}, datetime(2026, 11, 1, 18, tzinfo=UTC))
    assert all(v["source"] == "prior" for v in s["profile"].values())
    assert s["tier"] == B.GREEN                            # never SURPLUS on priors alone


@pytest.mark.parametrize("used, reserve, full, sched, measured, want", [
    (1940, 10, 1950, 1950, True, B.RED),                   # used >= 1,940
    (1500, 520, 1700, 1700, True, B.RED),                  # used + reserve >= 2,000 (hard floor)
    (1000, 600, 1860, 1860, True, B.AMBER),                # scheduled projection > 1,850
    (1000, 600, 1960, 1700, True, B.AMBER),                # above the 1,950 target (after surplus spending)
    (1000, 600, 1790, 1790, True, B.SURPLUS),
    (1000, 600, 1790, 1790, False, B.GREEN),               # priors only: no surplus spending
    (1000, 600, 1820, 1820, True, B.GREEN),
    (1000, 600, 1900, 1700, True, B.SURPLUS),              # optional minutes don't count against "scheduled"
])
def test_tiers(used, reserve, full, sched, measured, want):
    assert B.compute_tier(used, reserve, full, sched, measured)[0] == want


def test_reserve_is_the_owner_floor_or_a_variance_floor():
    assert B.reserve_for(10, 40, cv=0.0) == pytest.approx(10 * 40 * 1.3 + 30)
    hi = B.reserve_for(10, 40, cv=1.0)
    assert hi == pytest.approx(400 + 3.3 * 40 * math.sqrt(10) + 30) and hi > 10 * 40 * 1.3 + 30
    assert B.reserve_for(0, 40) == pytest.approx(30)


# ====================================================================== policy
ESS_DAYS = [date(2026, 11, 2) + timedelta(days=i) for i in range(14)]


@pytest.mark.parametrize("tier", B.TIERS)
def test_essential_jobs_are_never_skipped(tier):
    for job in B.ESSENTIAL:
        for d in ESS_DAYS:
            assert B.decide(job, tier, d, headroom=-500, cost=99)[0]
    api = B.GitHub("o/r", None, getter=lambda *_: (_ for _ in ()).throw(AssertionError("no API for essentials")))
    for job in B.ESSENTIAL:
        res = B.run_check(job, api, datetime(2026, 11, 3, tzinfo=UTC), "red", log=lambda _m: None)
        assert res["run"] and api.requests == 0


def test_amber_policy_selftest_mondays_prewarm_before_rebalance_virtual_alternate():
    mon, tue = date(2026, 11, 16), date(2026, 11, 17)
    assert B.decide("selftest", B.AMBER, mon)[0] and not B.decide("selftest", B.AMBER, tue)[0]
    # prewarm: the night before the first sessions of a month; Saturday's run prepares Monday
    assert B.decide("prewarm", B.AMBER, date(2026, 12, 1))[0]          # Tue Dec 1 (first session)
    assert B.decide("prewarm", B.AMBER, date(2026, 12, 2))[0]          # 2nd weekday (holiday cover)
    assert not B.decide("prewarm", B.AMBER, date(2026, 12, 3))[0]
    assert not B.decide("prewarm", B.AMBER, date(2026, 11, 21))[0]     # Sat -> Mon Nov 23: mid-month
    assert B.prewarm_target(date(2027, 1, 30)) == date(2027, 2, 1)
    # virtual: alternate weekdays, across weekends too
    wk = [d for d in ESS_DAYS if d.weekday() < 5]
    flags = [B.decide("virtual", B.AMBER, d)[0] for d in wk]
    assert all(a != b for a, b in zip(flags, flags[1:], strict=False)) and sum(flags) == len(wk) // 2
    for job in B.SCHEDULED_GUARDED:
        assert all(B.decide(job, B.GREEN, d)[0] for d in ESS_DAYS)
        # RED skips them all, except the month-edge prewarm (essential since 2026-12-01, test below)
        assert not any(B.decide(job, B.RED, d)[0] for d in ESS_DAYS
                       if not (job == "prewarm" and B.month_start_prewarm(d)))


def test_prewarm_saturday_before_a_monday_first_session():
    # Mon 2027-02-01 is February's first weekday: the Saturday 2027-01-30 05:30 UTC run prepares it
    assert B.decide("prewarm", B.AMBER, date(2027, 1, 30))[0] is True


def test_guarded_jobs_never_spend_into_the_reserve():
    d = date(2026, 11, 17)
    assert not B.decide("virtual", B.GREEN, d, headroom=1.0, cost=2.0)[0]
    assert B.decide("virtual", B.GREEN, d, headroom=5.0, cost=2.0)[0]
    assert not B.decide("optional", B.SURPLUS, d, headroom=10.0, cost=12.0)[0]
    assert B.decide("optional", B.SURPLUS, d, headroom=50.0, cost=12.0)[0]
    assert not B.decide("optional", B.AMBER, d, headroom=500.0, cost=1.0)[0]


def test_research_runs_only_on_surplus_minutes_and_only_when_enabled_on_main():
    d = date(2026, 11, 17)
    assert B.decide("research", B.SURPLUS, d, headroom=500.0, cost=25.0, surplus_left_today=60.0)[0]
    assert not B.decide("research", B.GREEN, d, headroom=500.0, cost=25.0, surplus_left_today=60.0)[0]
    assert not B.decide("research", B.SURPLUS, d, headroom=39.0, cost=25.0)[0]          # charged at 1.6 x 25 = 40
    assert not B.decide("research", B.SURPLUS, d, headroom=500.0, cost=25.0, surplus_left_today=30.0)[0]
    assert not B.decide("research", B.SURPLUS, d, headroom=None, cost=25.0)[0]           # unknown budget: no
    on = "optional_jobs:\n  research_run:\n    priority: 4\n    enabled: true   # on\n  other:\n    enabled: false\n"
    off = on.replace("enabled: true", "enabled: false")
    assert B.task_enabled(on, "research_run") and not B.task_enabled(off, "research_run")
    assert not B.task_enabled("optional_jobs:\n  thorough_tests:\n    priority: 2\n", "research_run")   # missing
    api = B.GitHub("o/r", None, getter=lambda *_: (_ for _ in ()).throw(AssertionError("no API when disabled")))
    now = datetime(2026, 11, 17, 21, 30, tzinfo=UTC)
    r = B.run_check("research", api, now, "surplus", config_text=off, log=lambda _m: None)
    assert not r["run"] and "disabled" in r["reason"] and api.requests == 0
    # enabled but the API is down: research fails closed (optional jobs would fall back to GREEN)
    boom = B.GitHub("o/r", None, getter=lambda *_: (_ for _ in ()).throw(OSError("down")))
    assert not B.run_check("research", boom, now, None, config_text=on, cost=25, log=lambda _m: None)["run"]
    # the real config ships it enabled since 2026-11-02 (SURPLUS only: tests/test_research_budget_safety.py), and
    # the surplus counter includes research minutes
    assert B.task_enabled((REPO / "config" / "budget.yml").read_text(), "research_run")
    assert "research" in B.SURPLUS_CLASSES and "research" in B.GUARDED


def test_override_forces_a_tier_and_bad_values_are_ignored():
    cache = _sched_month(10, NORMAL)
    runs = []
    api = B.GitHub("o/r", None, getter=FakeAPI(runs, {}))
    now = datetime(2026, 11, 17, 21, 30, tzinfo=UTC)                  # Tuesday
    assert B.run_check("selftest", api, now, None, cache=copy.deepcopy(cache), log=lambda _m: None)["run"]
    r = B.run_check("selftest", api, now, "RED", cache=copy.deepcopy(cache), log=lambda _m: None)
    assert r["tier"] == B.RED and not r["run"]
    r = B.run_check("selftest", api, now, "amber", cache=copy.deepcopy(cache), log=lambda _m: None)
    assert r["tier"] == B.AMBER and not r["run"]                       # Tuesday
    r = B.run_check("selftest", api, now, "purple", cache=copy.deepcopy(cache), log=lambda _m: None)
    assert r["tier"] != "purple" and r["run"]
    assert B.parse_override(" Surplus ") == B.SURPLUS and B.parse_override("") is None


def test_guard_falls_back_when_the_api_fails():
    def boom(*_a):
        raise RuntimeError("API down")
    now = datetime(2026, 11, 17, 21, 30, tzinfo=UTC)
    r = B.run_check("virtual", B.GitHub("o/r", None, getter=boom), now, None, log=lambda _m: None)
    assert r["run"] and r["tier"] == B.GREEN and r["source"].startswith("fallback")
    cached = {"version": 1, "month": "2026-11", "runs": {}, "summary": {"month": "2026-11", "tier": B.RED,
                                                                          "headroom": -5}}
    r = B.run_check("virtual", B.GitHub("o/r", None, getter=boom), now, None, cache=cached, log=lambda _m: None)
    assert not r["run"] and r["tier"] == B.RED and r["source"].startswith("cached")


def test_guard_reads_the_cache_from_paper_reports_and_stays_cheap():
    cache = _sched_month(10, NORMAL)
    cache["scan_from"] = "2026-11-16T00:00:00Z"
    runs = [_run(99, "daylab", "2026-11-16T19:20:00Z")]
    fake = FakeAPI(runs, {99: [_job("day-trade lab (slot4)", "2026-11-16T19:20:10", 40)]}, cache=cache)
    r = B.run_check("virtual", B.GitHub("o/r", None, getter=fake), datetime(2026, 11, 17, 12, 55, tzinfo=UTC),
                    None, log=lambda _m: None)
    assert r["run"] and r["requests"] == 3 and r["used"] == 10 * 45 + 1   # contents + runs list + 1 new run


# ====================================================================== simulation
def test_simulation_odds_are_tiny_in_a_normal_month_and_certain_past_the_cap():
    prof = copy.deepcopy(B.DEFAULT_PROFILE)
    o = B.simulate(155, 0, datetime(2026, 11, 2, 6, tzinfo=UTC), prof, 0.25, True, n=4000)
    assert o["p_cap"] < 0.001 and 1700 < o["p50"] < 1990            # spends spare minutes, stays clear
    o = B.simulate(155, 0, datetime(2026, 11, 2, 6, tzinfo=UTC), prof, 0.25, False, n=2000)
    assert o["p50"] < 1650             # no surplus spending on priors (9 slots + gated post-open jobs ~1,590)
    o = B.simulate(2010, 0, datetime(2026, 11, 20, 6, tzinfo=UTC), prof, 0.25, True, n=500)
    assert o["p_cap"] == 1.0
    a = B.simulate(500, 0, datetime(2026, 11, 9, 6, tzinfo=UTC), prof, 0.3, True, n=1000)
    b = B.simulate(500, 0, datetime(2026, 11, 9, 6, tzinfo=UTC), prof, 0.3, True, n=1000)
    assert a == b                                                   # seeded: reproducible


# ====================================================================== surplus planner
def _tasks():
    return B.load_tasks(REPO / "config" / "budget.yml")


def _surplus_summary(per_day=40.0, tier=B.SURPLUS):
    return {"tier": tier, "surplus": {"per_day": per_day, "spendable": per_day * 10}}


def test_budget_config_parses_and_every_enabled_task_has_a_job_with_a_bounded_timeout():
    tasks = _tasks()
    assert [t["name"] for t in tasks] == ["intraday_check", "thorough_tests", "research_rerun", "research_run"]
    wf = yaml.safe_load((WORKFLOWS / "optional.yml").read_text())
    by_task = {}
    for job in wf["jobs"].values():
        for t in tasks:
            if f"'{t['name']}'" in job["if"]:
                by_task[t["name"]] = job
    n_slots = B.trading_slot_count()
    for t in tasks:
        if t.get("workflow") not in (None, "optional.yml"):     # own workflow (research_run: research-run.yml,
            assert t["name"] not in by_task                     # timeout checked in tests/test_research_runner.py)
            continue
        if not t["enabled"]:
            assert t["name"] not in by_task
            continue
        job = by_task[t["name"]]
        n_jobs = len(job.get("strategy", {}).get("matrix", {}).get("include", [None]))
        # the planner charges cost x OVERRUN: the jobs' timeouts must not allow more
        assert n_jobs * job["timeout-minutes"] <= B.OVERRUN * B.task_cost(t, n_slots) + 1e-9, t["name"]
    assert "schedule" not in wf[True] and "workflow_dispatch" in wf[True]


def test_plan_surplus_priority_cadence_and_allowance():
    tasks = _tasks()
    now = datetime(2026, 11, 17, 21, 35, tzinfo=UTC)           # Tue after close
    picks, _ = B.plan_surplus(_surplus_summary(60), tasks, [], now, "after_close", 5)
    assert [p["name"] for p in picks] == ["thorough_tests"]    # research_rerun disabled; intraday is another window
    on = [{**t, "enabled": True} for t in tasks]                # research_run is agent-dispatched, never planned
    assert "research_run" not in [p["name"] for p in B.plan_surplus(_surplus_summary(500), on, [], now,
                                                                       "after_close", 5)[0]]
    picks, _ = B.plan_surplus(_surplus_summary(60), tasks, [], now.replace(hour=19, minute=25), "intraday", 5)
    assert [p["name"] for p in picks] == ["intraday_check"] and picks[0]["cost"] == 10
    # weekly cadence: already ran this ISO week
    done = [{"day": "2026-11-16", "task": "thorough_tests", "cost": 25}]
    assert B.plan_surplus(_surplus_summary(60), tasks, done, now, "after_close", 5)[0] == []
    # not enough spare minutes (charged at 1.6x)
    assert B.plan_surplus(_surplus_summary(39), tasks, [], now, "after_close", 5)[0] == []
    # never outside SURPLUS
    for tier in (B.GREEN, B.AMBER, B.RED):
        assert B.plan_surplus(_surplus_summary(500, tier), tasks, [], now, "after_close", 5)[0] == []


def test_plan_surplus_subtracts_research_minutes_already_spent_today():
    """BACKLOG_LATER (2026-11-18): research-run.yml minutes (agent-dispatched, not in ops/dispatched/) come off the
    planner's share of the day too, so planner + research can never spend more than one day's share."""
    now = datetime(2026, 11, 17, 21, 35, tzinfo=UTC)
    s = _surplus_summary(60)
    assert [p["name"] for p in B.plan_surplus(s, _tasks(), [], now, "after_close", 5)[0]] == ["thorough_tests"]
    assert B.plan_surplus({**s, "research_today": 25}, _tasks(), [], now, "after_close", 5)[0] == []   # 35 < 40


def test_dispatch_records_are_read_back_for_cadence(tmp_path):
    t = {"name": "intraday_check", "cost": 10.0, "window": "intraday"}
    now = datetime(2026, 11, 17, 19, 25, tzinfo=UTC)
    B.record_dispatch(tmp_path, t, now, ok=True)
    got = B.read_dispatched(tmp_path, "2026-11")
    assert got[0]["task"] == "intraday_check" and got[0]["day"] == "2026-11-17"
    picks, _ = B.plan_surplus(_surplus_summary(60), _tasks(), got, now, "intraday", 5)
    assert picks == []                                         # daily cadence: once a day


# ====================================================================== workflows
def _wf(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


GUARDED_JOBS = [("paper-trade.yml", "prewarm", "prewarm"), ("paper-trade.yml", "virtual", "virtual"),
                ("monitor.yml", "selftest", "selftest"), ("optional.yml", "intraday", "optional"),
                ("optional.yml", "thorough", "optional"), ("research-run.yml", "research", "research"),
                ("release.yml", "tests", "release"), ("branch-check.yml", "check", "manual")]
# release.yml `workflows`: the workflow-structure check of every push to main is never budget-skipped (~2 min):
# GitHub runs main's workflow YAML at trigger time whatever the release tag says.
ESSENTIAL_JOBS = [("paper-trade.yml", "paper"), ("daylab.yml", "lab"), ("daylab.yml", "lab7"),
                  ("monitor.yml", "slots"), ("monitor.yml", "combined"),
                  ("release.yml", "workflows"),
                  # real-money trading (GO_LIVE Part H): never budget-skipped; unarmed, both jobs are skipped by
                  # their `if:` (0 billed minutes)
                  ("live-trade.yml", "gate"), ("live-trade.yml", "live"), ("monitor.yml", "live")]
# Jobs that run only after a guarded job said yes (they `need` it and check its `run` output).
FOLLOWER_JOBS = [("research-run.yml", "publish", "research")]
# release.yml's dry runs and promote: they need the guarded `tests` job and run only if it said yes.
RELEASE_FOLLOWERS = [("release.yml", j) for j in ("dryrun", "rest", "promote", "promote_scores")]


@pytest.mark.parametrize("wf_name, job_id, guard_job", GUARDED_JOBS)
def test_every_non_essential_job_is_behind_the_guard(wf_name, job_id, guard_job):
    wf = _wf(wf_name)
    steps = wf["jobs"][job_id]["steps"]
    gi = next(i for i, s in enumerate(steps) if s.get("name") == B.GUARD_STEP)
    g = steps[gi]
    assert f"alpha_bot.ops.budget check --job {guard_job}" in g["run"] and "--github-output" in g["run"]
    assert g["run"].startswith("PYTHONPATH=src python3 ")           # system python, stdlib only: no install first
    assert not any("pip install" in s.get("run", "") or "setup-python" in s.get("uses", "") for s in steps[:gi])
    assert g["env"]["BUDGET_OVERRIDE"] == "${{ vars.BUDGET_OVERRIDE }}" and "github.token" in g["env"]["GITHUB_TOKEN"]
    for s in steps[gi + 1:]:
        assert "steps.budget.outputs.run == 'true'" in str(s.get("if", "")), s.get("name", s.get("uses"))
    assert wf["jobs"][job_id]["permissions"].get("actions") in ("read", "write")   # per-job (least privilege)


def test_every_job_in_every_workflow_is_classified_essential_or_guarded():
    guarded = {(w, j) for w, j, _ in GUARDED_JOBS} | {(w, j) for w, j, _ in FOLLOWER_JOBS} | set(RELEASE_FOLLOWERS)
    essential = set(ESSENTIAL_JOBS) | set(GATE_JOBS)
    for p in sorted(WORKFLOWS.glob("*.yml")):
        for jid in _wf(p.name)["jobs"]:
            assert (p.name, jid) in guarded | essential, f"{p.name}:{jid} must be essential or budget-guarded"


# Keyless gate jobs (src/alpha_bot/ops/precheck.py; tests/test_precheck.py): part of the essential schedule (their
# minutes are classified with the jobs they gate), but they call the guard for PRACTICE dispatches only.
GATE_JOBS = [("paper-trade.yml", "gate"), ("daylab.yml", "gate")]
PRACTICE_GUARDS = [("paper-trade.yml", "gate"), ("daylab.yml", "gate"), ("monitor.yml", "selftest")]


@pytest.mark.parametrize("wf_name, job_id", PRACTICE_GUARDS)
def test_practice_dispatches_ask_the_guard_and_scheduled_runs_never_do(wf_name, job_id):
    wf = _wf(wf_name)
    steps = wf["jobs"][job_id]["steps"]
    g = next(s for s in steps if s.get("id") == "practice")
    # monitor: a fallback=true dispatch (the Mac's dispatch-first trigger, ops/fallback.py) is the real monitor
    want = "github.event_name == 'workflow_dispatch'" + (" && !inputs.fallback" if wf_name == "monitor.yml" else "")
    assert g["name"].startswith(B.GUARD_STEP) and g["if"] == want
    assert "alpha_bot.ops.budget check --job manual --cost" in g["run"]
    assert g["run"].startswith("PYTHONPATH=src python3 ")
    assert g["env"]["BUDGET_FORCE"] == "${{ inputs.force }}" and g.get("continue-on-error") is True
    assert wf[True]["workflow_dispatch"]["inputs"]["force"]["default"] is False
    rn = wf["run-name"]                                  # the marker the budget scan classifies as `manual`
    assert B.PRACTICE_MARK in rn and "github.event_name == 'workflow_dispatch'" in rn
    if wf_name != "monitor.yml":                         # monitor never trades: every dispatch is practice
        assert "!inputs.execute" in rn and "!inputs.execute" in wf["jobs"][job_id]["if"]


def test_manual_practice_runs_are_generous_and_force_always_runs():
    d = date(2026, 11, 17)
    # owner 2026-11-01: use minutes when they're needed; refuse only into the reserve (or RED)
    assert B.decide("manual", B.GREEN, d, headroom=200, cost=13, manual_today=0, days_left=10)[0]
    assert B.decide("manual", B.AMBER, d, headroom=200, cost=13, manual_today=40, days_left=10)[0]   # 53 <= 60
    assert not B.decide("manual", B.GREEN, d, headroom=10, cost=13, manual_today=0, days_left=10)[0]  # reserve
    assert not B.decide("manual", B.RED, d, headroom=500, cost=3, manual_today=0, days_left=10)[0]
    # the daily even share: max(60, headroom / days left) -- 900 / 5 = 180 here
    assert B.decide("manual", B.GREEN, d, headroom=900, cost=13, manual_today=160, days_left=5)[0]
    assert not B.decide("manual", B.GREEN, d, headroom=900, cost=13, manual_today=170, days_left=5)[0]
    assert not B.decide("manual", B.GREEN, d, headroom=200, cost=13, manual_today=50, days_left=10)[0]  # 63 > 60
    for tier in B.TIERS:                                 # force=true: always (logged), whatever the budget says
        ok, why = B.decide("manual", tier, d, headroom=-50, cost=13, manual_today=999, days_left=1, force=True)
        assert ok and "force" in why
    assert B.decide("manual", B.GREEN, d)[0]             # API down, no numbers: like the other optional jobs, run
    assert "manual" in B.GUARDED and "manual" in B.SURPLUS_CLASSES and "manual" not in B.ESSENTIAL


def test_practice_runs_are_classified_manual_and_counted_per_day():
    now = datetime(2026, 11, 17, 20, 0, tzinfo=UTC)
    runs = [_run(1, "paper-trade", "2026-11-17T15:00:00Z", event="workflow_dispatch"),
            _run(2, "paper-trade", "2026-11-17T16:00:00Z", event="workflow_dispatch"),
            _run(3, "monitor", "2026-11-17T17:00:00Z", event="workflow_dispatch"),
            _run(4, "paper-trade", "2026-11-17T12:50:00Z")]
    runs[0]["display_title"] = "paper-trade (practice run)"
    runs[1]["display_title"] = "paper-trade"                 # execute=true dispatch: real trading, essential
    runs[2]["display_title"] = "monitor (practice run)"
    runs[3]["display_title"] = "paper-trade (practice run)"  # a schedule event is never practice
    jobs = {1: [_job("paper gate", "2026-11-17T15:00:10", 20), _job("paper slot1", "2026-11-17T15:01:00", 70)],
            2: [_job("paper slot1", "2026-11-17T16:00:10", 50)],
            3: [_job("selftest", "2026-11-17T17:00:10", 200), _job("monitor slot2", "2026-11-17T17:04:00", 50)],
            4: [_job("paper slot1", "2026-11-17T12:50:10", 50)]}
    cache, live = B.refresh(B.GitHub("o/r", None, getter=FakeAPI(runs, jobs)), None, now)
    s = B.summarize(cache, live, now)
    assert s["used_by_class"] == {"manual": 1 + 2 + 4 + 1, "paper": 2}
    assert s["manual_today"] == 8 and s["optional_used"] == 8          # surplus spending, never "scheduled"
    assert s["pct_used"] == pytest.approx(100 * 10 / 2000)


def test_a_job_with_two_guards_counts_as_skipped_when_either_skipped_the_rest():
    def steps(*pairs):
        return {"steps": [{"name": n, "conclusion": c} for n, c in pairs]}
    # practice refused: the gate's practice guard ran, everything after it skipped
    assert B.budget_skipped(steps(("Budget guard (practice run)", "success"), ("Pre-check", "skipped"),
                                  ("Gate result", "skipped")))
    # scheduled self-test in AMBER: practice guard skipped (not a dispatch), the class guard skipped pytest
    assert B.budget_skipped(steps(("Budget guard (practice run)", "skipped"), ("Pre-check", "success"),
                                  ("Budget guard", "success"), ("Offline tests", "skipped")))
    # pytest reused (the class guard itself skipped): not a budget skip
    assert not B.budget_skipped(steps(("Budget guard (practice run)", "skipped"), ("Pre-check", "success"),
                                      ("Budget guard", "skipped"), ("Offline tests", "skipped")))
    # practice allowed: the gate's later steps ran
    assert not B.budget_skipped(steps(("Budget guard (practice run)", "success"), ("Pre-check", "skipped"),
                                      ("Gate result", "success")))


@pytest.mark.parametrize("wf_name, job_id, leader", FOLLOWER_JOBS)
def test_follower_jobs_run_only_after_their_guarded_job_said_yes(wf_name, job_id, leader):
    job = _wf(wf_name)["jobs"][job_id]
    assert job["needs"] == leader and f"needs.{leader}.outputs.run == 'true'" in job["if"]
    assert _wf(wf_name)["jobs"][leader]["outputs"]["run"] == "${{ steps.budget.outputs.run }}"
    assert job["timeout-minutes"] <= 5                              # bookkeeping only: at most a few billed minutes


@pytest.mark.parametrize("wf_name, job_id", RELEASE_FOLLOWERS)
def test_release_followers_run_only_after_the_guarded_tests_said_yes(wf_name, job_id):
    jobs = _wf(wf_name)["jobs"]
    job = jobs[job_id]
    needs = job["needs"] if isinstance(job["needs"], list) else [job["needs"]]
    # promote_scores (owner 2026-11-10): runs on a score-only change, which never reaches the guard; ~2 billed min
    # (the tests job's validation + one tag push), bookkeeping-sized like the other followers
    gate = "needs.tests.outputs.scores == 'true'" if job_id == "promote_scores" else "needs.tests.outputs.run == 'true'"
    assert "tests" in needs and gate in job["if"]
    assert jobs["tests"]["outputs"]["run"] == "${{ steps.budget.outputs.run }}"
    if job_id == "promote_scores":
        assert job["timeout-minutes"] <= 5


def test_release_policy_daily_cap_by_tier_reserve_and_nightly_catch_up():
    d = date(2026, 11, 17)
    assert B.classify("release", "release tests") == "release"
    assert B.classify("release", "release dry run slot3") == "release"
    assert "release" in B.GUARDED and "release" in B.SURPLUS_CLASSES and "release" not in B.ESSENTIAL
    for tier, cap in B.RELEASE_MAX_PER_DAY.items():
        if tier == B.RED:
            assert not B.decide("release", tier, d, releases_today=0)[0]
            assert not B.decide("release", tier, d, catch_up=True)[0]          # the nightly obeys RED too
            continue
        assert B.decide("release", tier, d, headroom=500, cost=16, releases_today=cap - 1)[0]
        assert not B.decide("release", tier, d, headroom=500, cost=16, releases_today=cap)[0]   # batched
        assert B.decide("release", tier, d, headroom=500, cost=16, releases_today=cap + 5, catch_up=True)[0]
        assert not B.decide("release", tier, d, headroom=10, cost=16, catch_up=True)[0]       # never the reserve
    assert B.RELEASE_MAX_PER_DAY[B.SURPLUS] > B.RELEASE_MAX_PER_DAY[B.GREEN] > B.RELEASE_MAX_PER_DAY[B.AMBER] > 0


def test_release_runs_today_count_verified_runs_not_no_ops():
    now = datetime(2026, 11, 17, 20, 0, tzinfo=UTC)
    runs = [_run(i, "release", f"2026-11-17T1{i}:00:00Z", event="push") for i in range(1, 5)]
    jobs = {1: [_job("release tests", "2026-11-17T11:00:10", 200),
                _job("release dry run slot1", "2026-11-17T11:04:00", 70)],
            2: [_job("release tests", "2026-11-17T12:00:10", 230)],      # cancelled after its tests: counts
            3: [_job("release tests", "2026-11-17T13:00:10", 40)],       # already released / skipped: 1 min
            4: [_job("release workflow check", "2026-11-17T14:00:10", 100)]}
    cache, live = B.refresh(B.GitHub("o/r", None, getter=FakeAPI(runs, jobs)), None, now)
    s = B.summarize(cache, live, now)
    assert s["releases_today"] == 2
    assert s["used_by_class"]["release"] == 4 + 2 + 4 + 1 + 2


@pytest.mark.parametrize("wf_name, job_id", ESSENTIAL_JOBS)
def test_essential_jobs_never_call_the_guard(wf_name, job_id):
    steps = _wf(wf_name)["jobs"][job_id]["steps"]
    assert not any("budget check" in s.get("run", "") for s in steps)
    # budget bookkeeping inside an essential job can never fail it
    for s in steps:
        if "alpha_bot.ops.budget" in s.get("run", ""):
            assert s.get("continue-on-error") is True and s.get("timeout-minutes", 99) <= 3


def test_slot_dry_run_follows_the_selftest_guard_and_virtual_runs_once_a_day():
    mon = _wf("monitor.yml")
    assert mon["jobs"]["selftest"]["outputs"]["run"] == "${{ steps.budget.outputs.run }}"
    # each slot step's self-test dry run runs only when SELFTEST_DRYRUN (the guard said yes) is true
    assert "needs.selftest.outputs.run != 'false'" in mon["jobs"]["slots"]["env"]["SELFTEST_DRYRUN"]
    keyed = [s for s in mon["jobs"]["slots"]["steps"] if "alpha_bot.execution.live" in s.get("run", "")]
    assert keyed and all('if [ "$SELFTEST_DRYRUN" = "true" ]; then' in s["run"] for s in keyed)
    v = _wf("paper-trade.yml")["jobs"]["virtual"]
    assert "github.event.schedule != '50 13 * * 1-5'" in v["if"]
    lab = _wf("daylab.yml")["jobs"]["lab"]
    disp = next(s for s in lab["steps"] if "budget surplus" in s.get("run", ""))
    assert "--window intraday" in disp["run"] and "'20 19 * * 1-5'" in disp["if"]
    assert lab["permissions"]["actions"] == "write"                    # the jobs that dispatch
    assert mon["jobs"]["combined"]["permissions"]["actions"] == "write"


def test_optional_intraday_matrix_matches_the_trading_slots():
    from alpha_bot.execution.slots import load_slots

    mx = _wf("optional.yml")["jobs"]["intraday"]["strategy"]["matrix"]["include"]
    cfg = load_slots()
    assert [(m["slot"], m["key_env"], m["secret_env"]) for m in mx] == [
        (s.name, s.key_env, s.secret_env) for s in cfg.trading_slots().values()]
    assert B.trading_slot_count() == len(cfg.trading_slots())
    text = (WORKFLOWS / "optional.yml").read_text()
    assert "--execute" not in text and "--dry-run" in text


# ====================================================================== health + digest
def test_health_and_weekly_digest_report_the_budget(tmp_path):
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor.combined import run_combined

    cache = _sched_month(10, NORMAL)
    now = datetime(2026, 11, 20, 21, 40, tzinfo=UTC)
    s = B.summarize(cache, {}, now, sim_n=300)
    cache["summary"] = s
    B.save_local(tmp_path, cache)
    B.record_dispatch(tmp_path, {"name": "thorough_tests", "cost": 25.0, "window": "after_close"}, now, ok=True)
    out = run_combined(tmp_path, load_slots(), date(2026, 11, 20), weekly="force")
    b = out["health"]["budget"]
    assert b["tier"] == s["tier"] and b["used"] == s["used"] and b["p_cap"] is not None
    assert b["optional_dispatched"][0]["task"] == "thorough_tests"
    w = out["weekly"]
    pct = f"{100 * s['used'] / 2000:.0f}%"
    assert "## GitHub Actions minutes" in w and f"{s['used']:,} of 2,000 ({pct}) used" in w and "thorough_tests" in w
    assert b["usage"] == f"{s['used']:,} of 2,000 ({pct})" and next(iter(b)) == "usage"   # usage first (Jeff)
    saved = json.loads((tmp_path / "health.json").read_text())
    assert saved["budget"]["month"] == "2026-11"


def test_health_without_budget_data_says_so(tmp_path):
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor.combined import run_combined

    out = run_combined(tmp_path, load_slots(), date(2026, 11, 20), weekly="force", write=False)
    assert out["health"]["budget"] is None and "no budget data yet" in out["weekly"]


# ====================================================================== MR-1: never skip the self-test while it holds
class HoldAPI(FakeAPI):
    """FakeAPI plus a paper-reports `state/` tree: {slot: DEGRADE flag payload or None}."""

    def __init__(self, flags: dict[str, dict | str | None], **kw):
        super().__init__([], {}, **kw)
        self.flags = flags

    def __call__(self, path, params):
        if path.endswith("/contents/state"):
            self.calls.append(path)
            return [{"name": s, "type": "dir"} for s in self.flags] + [{"name": "README", "type": "file"}]
        if "/contents/state/" in path:
            self.calls.append(path)
            slot = path.split("/contents/state/")[1].split("/")[0]
            f = self.flags.get(slot)
            if f is None:
                raise FileNotFoundError(path)
            raw = f if isinstance(f, str) else json.dumps(f)
            return {"content": base64.b64encode(raw.encode()).decode()}
        return super().__call__(path, params)


def test_selftest_runs_whatever_the_tier_while_a_selftest_hold_is_open():
    now = datetime(2026, 11, 17, 21, 30, tzinfo=UTC)                  # Tuesday: AMBER would skip it
    cache = _sched_month(10, NORMAL)
    held = {"slot1": {"alerts": ["selftest_tests"], "since": "2026-11-16"}, "slot2": None}
    for tier in ("amber", "red"):
        r = B.run_check("selftest", B.GitHub("o/r", None, getter=HoldAPI(held)), now, tier,
                        cache=copy.deepcopy(cache), log=lambda _m: None)
        assert r["run"] and "self-test hold" in r["reason"] and r["selftest_holds"] == ["slot1"], r
    # a DEGRADE for another reason, or none: the tier decides as before
    other = {"slot1": {"alerts": ["fill_drift"]}, "slot2": None}
    r = B.run_check("selftest", B.GitHub("o/r", None, getter=HoldAPI(other)), now, "amber",
                    cache=copy.deepcopy(cache), log=lambda _m: None)
    assert not r["run"]
    # an unreadable flag still holds (flags.py): run the self-test so it can clear
    r = B.run_check("selftest", B.GitHub("o/r", None, getter=HoldAPI({"slot3": "{trunc"})), now, "red",
                    cache=copy.deepcopy(cache), log=lambda _m: None)
    assert r["run"]
    # other guarded jobs never look
    api = HoldAPI(held)
    B.run_check("virtual", B.GitHub("o/r", None, getter=api), now, "red", cache=copy.deepcopy(cache),
                log=lambda _m: None)
    assert not any("/contents/state" in c for c in api.calls)
    assert B.decide("selftest", B.RED, now.date(), selftest_hold=True)[0]


def test_release_count_exemption_is_for_the_pre_market_run_and_deliberate_dispatches_only():
    """Review 2026-11-02: an urgent fix dispatched by hand must not be refused by the daily count (the tier and
    the reserve still bind it); a push-triggered run (workflow edits) stays capped."""
    assert B.release_catch_up("schedule") and B.release_catch_up("workflow_dispatch")
    assert not B.release_catch_up("push") and not B.release_catch_up(None) and not B.release_catch_up("")


def test_plain_english_names_the_jobs_actually_skipped():
    """2026-11-02: five skipped `release tests` runs were described as "self-tests, data prewarm or virtual
    forward tests"; the sentence must name what was really skipped."""
    from alpha_bot.ops.budget import plain_english

    s = {"tier": "green", "projected": {"full": 1384.2}, "used": 525, "cap": 2000, "month": "2026-11",
         "reserve": 1040.6,
         "skipped_jobs": [{"class": "release", "job": "release tests"}] * 5 + [{"class": "virtual", "job": "v"}]}
    words = " ".join(plain_english(s))
    assert "6 non-essential job run(s) were skipped" in words
    assert "(5 release test runs, 1 virtual forward test run)" in words
    assert "self-tests, data prewarm" not in words


def test_release_force_runs_only_on_a_dispatch(monkeypatch):
    """Owner 2026-11-10: BUDGET_OVERRIDE=force_release verifies a dispatched release whatever the budget says;
    schedule/push runs ignore the value (it is no tier, so nothing is forced for them)."""
    d = date(2026, 11, 10)
    for tier in B.TIERS:
        ok, why = B.decide("release", tier, d, headroom=-700, cost=16, releases_today=9, force=True)
        assert ok and "force_release" in why
    assert not B.decide("release", B.RED, d, headroom=-700, cost=16)[0]
    assert B.parse_override("force_release") is None
    seen = {}

    def fake(job, api, now, override_raw, **kw):
        seen.update(job=job, override=override_raw, force=kw.get("force"))
        return {"job": job, "run": True, "tier": B.GREEN, "reason": "x", "source": "test"}

    monkeypatch.setattr(B, "run_check", fake)
    monkeypatch.setattr(B, "_api", lambda a: None)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setenv("BUDGET_OVERRIDE", "force_release")
    for event, forced in (("workflow_dispatch", True), ("schedule", False), ("push", False)):
        monkeypatch.setenv("GITHUB_EVENT_NAME", event)
        B.main(["check", "--job", "release"])
        assert seen["force"] is forced and (seen["override"] is None) is forced
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    B.main(["check", "--job", "virtual"])                # other jobs: never forced by this value
    assert seen["force"] is False


def test_month_edge_prewarm_is_essential_even_red_or_under_the_reserve():
    """2026-12-01 incident: RED (11-27) and the reserve floor (11-30) skipped the month-end prewarms; the month-start
    build then ran cold and slot6 never traded. The nights before a month's first two weekdays always run (a new
    budget month: never the old month's reserve); the month-end nights stay guarded."""
    for d in (date(2026, 12, 1), date(2026, 12, 2), date(2027, 1, 30)):   # Sat 2027-01-30 prepares Mon Feb 1
        assert B.month_start_prewarm(d), d
        ok, why = B.decide("prewarm", B.RED, d, headroom=-12.8, cost=6.0)
        assert ok and "essential" in why, d
    for d in (date(2026, 11, 27), date(2026, 11, 30), date(2026, 12, 3), date(2026, 11, 21)):   # other nights: guarded
        assert not B.month_start_prewarm(d), d
        assert not B.decide("prewarm", B.RED, d)[0]
        assert not B.decide("prewarm", B.GREEN, d, headroom=1.1, cost=6.0)[0]   # 11-30's reserve-floor skip
