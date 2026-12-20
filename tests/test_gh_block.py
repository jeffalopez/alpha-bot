"""GitHub Actions billing block (ops/gh_block.py): recognised from the newest completed run, never guessed."""
from datetime import UTC, datetime

from alpha_bot.ops import fallback as fb
from alpha_bot.ops.gh_block import actions_blocked

NOW = datetime(2026, 12, 18, 14, 0, tzinfo=UTC)
MSG = ("The job was not started because recent account payments have failed or your spending limit needs to be "
       "increased. Please check the 'Billing & plans' section in your settings")


def api(run=None, jobs=None, notes=None, fail=None):
    run = {"id": 7, "conclusion": "failure", "created_at": "2026-12-18T13:06:22Z", "event": "workflow_dispatch",
           "status": "completed"} if run is None else run
    jobs = [{"id": 70, "conclusion": "failure", "steps": []}] if jobs is None else jobs
    calls = []

    def get(url, token):
        calls.append(url)
        if fail and fail in url:
            raise OSError("boom")
        if "/annotations" in url:
            return [{"message": MSG}] if notes is None else notes
        if "/jobs" in url:
            return {"jobs": jobs}
        return {"workflow_runs": [run] if run else []}
    get.calls = calls
    return get


def test_a_refused_run_with_the_billing_note_is_a_block():
    blocked, why = actions_blocked("o/r", "t", api(), NOW)
    assert blocked is True and "billing" in why and "12-18 13:06Z" in why


def test_skipped_jobs_are_ignored_but_one_started_job_means_not_blocked():
    skipped = {"id": 71, "conclusion": "skipped", "steps": []}
    assert actions_blocked("o/r", "t", api(jobs=[{"id": 70, "conclusion": "failure", "steps": []}, skipped]),
                           NOW)[0] is True
    started = {"id": 72, "conclusion": "failure", "steps": [{"name": "Set up job"}]}
    assert actions_blocked("o/r", "t", api(jobs=[{"id": 70, "conclusion": "failure", "steps": []}, started]),
                           NOW) == (False, "")


def test_an_ordinary_failure_or_a_success_is_not_a_block():
    assert actions_blocked("o/r", "t", api(notes=[{"message": "Process completed with exit code 1."}]),
                           NOW) == (False, "")
    ok = {"id": 8, "conclusion": "success", "created_at": "2026-12-18T13:06:22Z"}
    get = api(run=ok)
    assert actions_blocked("o/r", "t", get, NOW) == (False, "") and len(get.calls) == 1


def test_unknown_is_never_blocked():
    assert actions_blocked(None, "t", api(), NOW)[0] is None
    assert actions_blocked("o/r", None, api(), NOW)[0] is None
    assert actions_blocked("o/r", "t", api(run={}), NOW)[0] is None                 # no run at all
    assert actions_blocked("o/r", "t", api(fail="/jobs"), NOW)[0] is None           # API error mid-way
    old = {"id": 7, "conclusion": "failure", "created_at": "2026-12-10T13:06:22Z"}
    assert actions_blocked("o/r", "t", api(run=old), NOW)[0] is None                # stale: probe again


def test_a_friday_refusal_still_counts_on_monday_morning():
    fri = {"id": 7, "conclusion": "failure", "created_at": "2026-12-19T00:47:00Z"}
    assert actions_blocked("o/r", "t", api(run=fri), datetime(2026, 12, 21, 13, 6, tzinfo=UTC))[0] is True


def test_the_dispatch_gate_reports_a_block_as_covered_and_judges_it_once():
    get = api()
    gate = fb.github_runs_gate("o/r", token_fn=lambda: "t", get=get, clock=lambda: NOW)
    since = datetime(2026, 12, 18, 12, 50, tzinfo=UTC)
    covered, why = gate("paper-trade.yml", since)
    assert covered is True and "billing" in why
    n = len(get.calls)
    assert gate("daylab.yml", since)[0] is True and len(get.calls) == n            # cached: no second look


def test_the_dispatch_gate_is_unchanged_when_nothing_is_blocked():
    ok = {"id": 8, "conclusion": "success", "created_at": "2026-12-18T10:00:00Z", "event": "schedule",
          "status": "completed"}
    gate = fb.github_runs_gate("o/r", token_fn=lambda: "t", get=api(run=ok), clock=lambda: NOW)
    assert gate("paper-trade.yml", datetime(2026, 12, 18, 12, 50, tzinfo=UTC)) == (False, "")
