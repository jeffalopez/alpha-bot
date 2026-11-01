"""Chaos drills for the Actions minute budget guard (ops/budget.py): missing / corrupt ops/budget.json,
GitHub API 403 / 500 / garbage, month rollover in the middle of a run. Offline (urllib is patched).

The rule under test: the guard never fails its job, never crashes the daily refresh, and a broken cache
leads to a fresh scan (the true tier), not to a blind GREEN."""
from __future__ import annotations

import base64
import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from alpha_bot.ops import budget as B

NOW = datetime(2026, 11, 17, 12, 55, tzinfo=UTC)


def _job(name, start, secs):
    st = datetime.fromisoformat(start).replace(tzinfo=UTC)
    return {"name": name, "status": "completed", "conclusion": "success", "labels": ["ubuntu-latest"],
            "started_at": st.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "completed_at": (st + timedelta(seconds=secs)).strftime("%Y-%m-%dT%H:%M:%SZ"), "steps": []}


def _run(rid, wf, created, event="schedule"):
    return {"id": rid, "name": wf, "event": event, "created_at": created, "run_attempt": 1, "status": "completed"}


def _heavy_month():
    """Nov 2-16: 11 weekdays at ~170 billed minutes a day = a month that must be RED / AMBER, never GREEN."""
    runs, jobs, rid = [], {}, 0
    d = datetime(2026, 11, 2, tzinfo=UTC)
    while d.day <= 16:
        if d.weekday() < 5:
            for k in range(17):
                rid += 1
                c = d.replace(hour=12, minute=k)
                runs.append(_run(rid, "paper-trade", c.strftime("%Y-%m-%dT%H:%M:%SZ")))
                jobs[rid] = [_job(f"paper slot{k % 7 + 1}", c.strftime("%Y-%m-%dT%H:%M:%S"), 590)]
        d += timedelta(days=1)
    return runs, jobs


class API:
    """REST stand-in. `content` is what the contents API returns for ops/budget.json (raw bytes or None)."""

    def __init__(self, runs, jobs, content: bytes | None = None, fail: dict | None = None):
        self.runs, self.jobs, self.content, self.fail, self.calls = runs, jobs, content, fail or {}, []

    def __call__(self, path, params):
        self.calls.append(path)
        for key, exc in self.fail.items():
            if key in path:
                raise exc
        if "/contents/" in path:
            if self.content is None:
                raise FileNotFoundError(path)
            return {"content": base64.b64encode(self.content).decode()}
        if path.endswith("/actions/runs"):
            lo = params["created"][2:]
            sel = [r for r in self.runs if r["created_at"] >= lo]
            return {"workflow_runs": sel[(params["page"] - 1) * 100: params["page"] * 100]}
        return {"jobs": self.jobs[int(path.split("/runs/")[1].split("/")[0])]}


def _check(api, job="virtual", **kw):
    return B.run_check(job, B.GitHub("o/r", None, getter=api), kw.pop("now", NOW), None, log=lambda _m: None, **kw)


def _truth():
    runs, jobs = _heavy_month()
    return _check(API(runs, jobs))


# ====================================================================== ops/budget.json missing / corrupt
def test_missing_cache_file_means_a_full_scan_not_a_guess():
    t = _truth()
    assert t["source"] == "api" and t["tier"] in (B.AMBER, B.RED)


@pytest.mark.parametrize("content", [
    b'{"version": 1, "month": "2026-11", "runs": {"1": {"a": 1, "jo',      # truncated mid-write
    b"\x00\xff\xfe garbage",                                                  # not JSON, not UTF-8
    b"[]",                                                                    # valid JSON, wrong shape
    b'"just a string"',
    b'{"version": 1, "month": "2026-11", "runs": null}',                     # right version, broken fields
    b'{"version": 1, "month": "2026-11", "runs": [1, 2]}',
    b'{"version": 1, "month": "2026-11", "runs": {"9": {"a": 1}}}',          # a run record without jobs
])
def test_corrupt_cache_on_paper_reports_rescans_instead_of_falling_back_to_green(content):
    runs, jobs = _heavy_month()
    r = _check(API(runs, jobs, content=content))
    t = _truth()
    assert r["source"] == "api", r["source"]
    assert (r["tier"], r["run"], r["used"]) == (t["tier"], t["run"], t["used"])


def test_refresh_cli_survives_a_corrupt_local_cache_and_rewrites_it(tmp_path, capsys):
    runs, jobs = _heavy_month()
    p = tmp_path / B.CACHE_PATH
    for bad in ('{"version": 1, "runs": ', "[1, 2, 3]", '{"version": 1, "month": "2026-11", "runs": null}'):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(bad)
        with patch.object(B, "_api", lambda a: B.GitHub("o/r", None, getter=API(runs, jobs))), \
                patch.object(B, "SIM_N", 200):
            assert B.main(["refresh", "--root", str(tmp_path), "--now", "2026-11-17T21:30:00Z"]) == 0
        doc = json.loads(p.read_text())
        assert doc["month"] == "2026-11" and doc["summary"]["used"] == _truth()["used"]
    assert "wrote" in capsys.readouterr().out


def test_check_cli_with_a_corrupt_local_cache_never_fails_the_job(tmp_path, monkeypatch, capsys):
    p = tmp_path / B.CACHE_PATH
    p.parent.mkdir(parents=True)
    p.write_text('["not", "a", "cache"]')
    out = tmp_path / "gh_out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))

    def down(*_a):
        raise RuntimeError("API down")
    with patch.object(B, "_api", lambda a: B.GitHub("o/r", None, getter=down)):
        assert B.main(["check", "--job", "selftest", "--root", str(tmp_path), "--github-output",
                       "--now", "2026-11-17T21:30:00Z"]) == 0
    assert "run=true" in out.read_text()


# ====================================================================== API 403 / 500 / garbage (real urllib path)
def _http_error(code):
    return urllib.error.HTTPError("https://api.github.com/x", code, "err", {}, io.BytesIO(b"{}"))


@pytest.mark.parametrize("code, attempts", [(403, 1), (401, 1), (500, 3), (502, 3), (429, 3)])
def test_http_errors_retry_only_when_transient(code, attempts):
    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        raise _http_error(code)
    with patch("urllib.request.urlopen", urlopen), patch("time.sleep", lambda s: None):
        with pytest.raises(RuntimeError, match=str(code)):
            B.GitHub("o/r", "t").get("/repos/o/r/actions/runs")
    assert len(calls) == attempts


@pytest.mark.parametrize("code", [403, 500])
def test_guard_with_api_403_or_500_falls_back_and_never_fails(code):
    def urlopen(req, timeout):
        raise _http_error(code)
    with patch("urllib.request.urlopen", urlopen), patch("time.sleep", lambda s: None):
        r = B.run_check("selftest", B.GitHub("o/r", "t"), NOW, None, log=lambda _m: None)
    assert r["run"] and r["tier"] == B.GREEN and "fallback" in r["source"]


def test_runs_api_500_after_a_good_cache_read_uses_the_cached_red_tier():
    cache = {"version": 1, "month": "2026-11", "runs": {}, "scan_from": None, "summary": {
        "month": "2026-11", "tier": B.RED, "headroom": -10}}
    api = API([], {}, content=json.dumps(cache).encode(), fail={"/actions/runs": RuntimeError("500")})
    r = _check(api)
    assert not r["run"] and r["tier"] == B.RED and r["source"].startswith("cached")


def test_essential_jobs_never_touch_the_api_even_when_it_is_down():
    api = API([], {}, fail={"": RuntimeError("down")})
    for job in B.ESSENTIAL:
        r = _check(api, job=job)
        assert r["run"] and r["requests"] == 0
    assert api.calls == []


def test_api_returns_html_instead_of_json():
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    with patch("urllib.request.urlopen", lambda req, timeout: Resp(b"<html>unicorn</html>")):
        r = B.run_check("virtual", B.GitHub("o/r", "t"), NOW, None, log=lambda _m: None)
    assert r["run"] and "fallback" in r["source"]


# ====================================================================== month rollover mid-run
def test_rollover_between_cache_write_and_guard_starts_the_new_month_clean():
    """Refresh wrote October's cache (RED at month-end) at 23:58 UTC Oct 31; a guard at 00:05 Nov 1 must not
    inherit October's RED, and must count a job that started in October but finished in November."""
    oct_cache = {"version": 1, "month": "2026-10", "runs": {}, "scan_from": "2026-10-31T23:40:00Z",
                 "summary": {"month": "2026-10", "tier": B.RED, "headroom": -20, "used": 1990, "profile": {}}}
    runs = [_run(1, "monitor", "2026-10-31T23:57:00Z")]
    jobs = {1: [_job("monitor slot1", "2026-10-31T23:57:30", 240)]}            # finishes 00:01:30 Nov 1
    now = datetime(2026, 11, 1, 0, 5, tzinfo=UTC)
    api = API(runs, jobs, content=json.dumps(oct_cache).encode())
    r = _check(api, now=now)
    assert r["tier"] != B.RED and r["used"] == 4
    # with the API down at the same moment: October's cached RED is not applied to November either
    r2 = _check(API([], {}, content=None, fail={"/actions/runs": RuntimeError("down")}), now=now, cache=oct_cache)
    assert r2["run"] and r2["tier"] == B.GREEN


def test_job_running_across_midnight_counts_once_in_the_month_it_completes():
    runs = [{**_run(1, "monitor", "2026-10-31T23:50:00Z"), "status": "in_progress"}]
    running = {"name": "monitor slot1", "status": "in_progress", "conclusion": None, "labels": ["ubuntu-latest"],
               "started_at": "2026-10-31T23:55:00Z", "completed_at": None, "steps": []}
    api = API(runs, {1: [running]})
    oct_now = datetime(2026, 10, 31, 23, 59, tzinfo=UTC)
    c, live = B.refresh(B.GitHub("o/r", None, getter=api), None, oct_now)
    assert B.summarize(c, live, oct_now)["used"] == 4                          # counted live in October
    runs[0]["status"] = "completed"
    api.jobs[1] = [{**running, "status": "completed", "conclusion": "success", "completed_at": "2026-11-01T00:02:00Z"}]
    nov_now = datetime(2026, 11, 1, 0, 10, tzinfo=UTC)
    c2, live2 = B.refresh(B.GitHub("o/r", None, getter=api), c, nov_now)
    s = B.summarize(c2, live2, nov_now)
    assert s["month"] == "2026-11" and s["used"] == 7 and c2["last_month"]["month"] == "2026-10"


def test_cache_from_a_future_month_clock_skew_is_not_trusted():
    """A runner with a skewed clock wrote December's cache; November's guard must rebuild, not crash."""
    runs, jobs = _heavy_month()
    dec = {"version": 1, "month": "2026-12", "runs": {}, "scan_from": "2026-12-01T00:00:00Z",
           "summary": {"month": "2026-12", "tier": B.SURPLUS, "headroom": 999}}
    r = _check(API(runs, jobs, content=json.dumps(dec).encode()))
    assert r["source"] == "api" and r["tier"] == _truth()["tier"]
