"""Cloud dispatcher (ops/cloud_dispatch.py): the Mac's dispatch-first check run from a cloud routine with only GH_TOKEN.

A fake GitHub API (runs list, dispatch POST, commits, paper-reports tarball) drives: dispatch when a job is missing,
skip when its trace is on paper-reports or a covering run exists on GitHub (stateless idempotency shared with the
Mac), dry run, no token, API errors fail safe (no dispatch, however often it is started), release + budget guard,
the kill switch file, and that the routine file's schedules hit every dispatch window in EST and EDT."""
from __future__ import annotations

import io
import json
import re
import tarfile
import urllib.error
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import budget as B
from alpha_bot.ops import cloud_dispatch as cd
from alpha_bot.ops import fallback as fb

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
CFG = load_slots()
TUE = date(2026, 11, 3)            # EST
MON = date(2026, 11, 2)
SUMMER = date(2026, 7, 15)         # EDT
TOKEN = "SECRET-TOKEN-xyz"


def at(d: date, hh: int, mm: int, tz=NY) -> datetime:
    return datetime.combine(d, time(hh, mm), tz)


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def z(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeGitHub:
    """runs per workflow file, POSTs recorded, commits by ref; `fail` makes every GET raise."""

    def __init__(self) -> None:
        self.runs: dict[str, list[dict]] = {}
        self.posts: list[tuple[str, dict]] = []
        self.commits = {"main": "aaa", "last-green": "bbb"}
        self.fail: Exception | None = None
        self.post_status = 204
        self.tokens: set[str] = set()

    def get(self, url: str, token: str) -> dict:
        self.tokens.add(token)
        if self.fail:
            raise self.fail
        m = re.search(r"/actions/workflows/([^/]+)/runs", url)
        if m:
            return {"workflow_runs": self.runs.get(m.group(1), [])}
        m = re.search(r"/commits/(.+)$", url)
        if m:
            return {"sha": self.commits[m.group(1)]}
        raise AssertionError(url)

    def post(self, url: str, token: str, body: dict) -> int:
        self.tokens.add(token)
        wf = re.search(r"/workflows/([^/]+)/dispatches", url).group(1)
        self.posts.append((wf, body))
        if isinstance(self.post_status, Exception):
            raise self.post_status
        return self.post_status

    def run(self, wf: str, event: str, created: datetime, status: str = "in_progress", title: str = "paper-trade",
            conclusion: str | None = None) -> None:
        self.runs.setdefault(wf, []).append({"event": event, "status": status, "created_at": z(created),
                                             "display_title": title, "conclusion": conclusion})


def _cd(tmp_path, now, gh, *, phase="morning", dry_run=False, token=TOKEN, reports=None, env=None, holidays=None):
    root = reports if reports is not None else tmp_path / "paper-reports"
    root.mkdir(parents=True, exist_ok=True)
    c = cd.CloudDispatch(phase, dry_run=dry_run, now=now, token=token, reports=root, cfg=CFG,
                         holidays=set() if holidays is None else holidays, env=env or {}, get=gh.get, post=gh.post)
    rc, line = c.run()
    assert TOKEN not in line
    return c, rc, line


def all_present(root: Path, d: date, prev: date) -> None:
    """Every morning job has its trace on paper-reports."""
    for s in CFG.trading_slots().values():
        write(root / f"state/{s.name}/x.json", json.dumps({"last_completed": str(d)}))
    for lab in CFG.lab_slots().values():
        write(root / f"reports/{lab.name}/runs.log", f"{d}T08:52:00-05:00 execute phase=auto status=ok session={d}\n")
    for n in CFG.virtual.strategies:
        write(root / f"state/virtual/{n}.json", json.dumps({"through": str(prev)}))


# ====================================================================== trading phases
def test_dispatches_the_missing_morning_runs_with_the_scheduled_inputs(tmp_path):
    gh = FakeGitHub()
    c, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh)
    assert rc == 0
    assert [wf for wf, _ in gh.posts] == ["paper-trade.yml", "daylab.yml"]
    assert gh.posts[0][1] == {"ref": "main", "inputs": {"execute": "true", "slot": "all", "virtual": "true",
                                                       "ref": "last-green"}}
    assert gh.posts[1][1]["inputs"] == {"execute": "true", "phase": "auto", "ref": "last-green"}
    assert "dispatched (HTTP 204)" in line and line.startswith("cloud-dispatch morning 2026-11-03 08:06 ET:")
    assert "\n" not in line and gh.tokens == {TOKEN}


def test_skips_when_the_traces_are_on_paper_reports(tmp_path):
    gh = FakeGitHub()
    all_present(tmp_path / "paper-reports", TUE, MON)
    _, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh)
    assert rc == 0 and gh.posts == [] and "nothing missing" in line


def test_only_the_missing_slot_is_dispatched(tmp_path):
    gh = FakeGitHub()
    root = tmp_path / "paper-reports"
    all_present(root, TUE, MON)
    (root / "state/slot3/x.json").unlink()
    _cd(tmp_path, at(TUE, 8, 30), gh)
    assert gh.posts == [("paper-trade.yml", {"ref": "main", "inputs": {"execute": "true", "slot": "slot3",
                                                                       "virtual": "false", "ref": "last-green"}})]


def test_skips_when_github_already_has_a_covering_run(tmp_path):
    """Any dispatcher's run (the Mac's, an earlier cloud start's) or a running cron since the phase's cron: no second
    dispatch. A run from before the phase's cron, a practice run, a push run or a stale queued cron don't count."""
    gh = FakeGitHub()
    gh.run("paper-trade.yml", "workflow_dispatch", at(TUE, 8, 6), status="completed", conclusion="failure")
    gh.run("daylab.yml", "schedule", at(TUE, 8, 5), status="in_progress")
    _, rc, line = _cd(tmp_path, at(TUE, 9, 1), gh)
    assert rc == 0 and gh.posts == []
    assert "already covers this phase" in line and "is in_progress" in line

    gh = FakeGitHub()
    gh.run("paper-trade.yml", "workflow_dispatch", at(MON, 8, 6))                       # yesterday
    gh.run("paper-trade.yml", "workflow_dispatch", at(TUE, 8, 7), title="paper-trade (practice run)")
    gh.run("paper-trade.yml", "push", at(TUE, 8, 7))
    gh.run("daylab.yml", "schedule", at(TUE, 7, 40), status="queued")                   # before the 07:50 cron
    gh.run("daylab.yml", "schedule", at(TUE, 7, 51), status="queued")                   # stuck 20 min: not running
    gh.run("daylab.yml", "schedule", at(TUE, 7, 52), status="completed", conclusion="success")   # left no trace
    _cd(tmp_path, at(TUE, 8, 12), gh)
    assert [wf for wf, _ in gh.posts] == ["paper-trade.yml", "daylab.yml"]


def test_a_second_start_sees_the_first_dispatch_and_does_not_repeat_it(tmp_path):
    gh = FakeGitHub()
    real_post = gh.post

    def post(url, token, body):          # GitHub lists a dispatched run right away
        st = real_post(url, token, body)
        gh.run(re.search(r"/workflows/([^/]+)/dispatches", url).group(1), "workflow_dispatch", at(TUE, 8, 6), "queued")
        return st
    gh.post = post
    _cd(tmp_path, at(TUE, 8, 6), gh)
    _cd(tmp_path, at(TUE, 9, 1), gh)
    assert len(gh.posts) == 2            # paper-trade + daylab once each


def test_dry_run_never_posts(tmp_path):
    gh = FakeGitHub()
    c, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh, dry_run=True)
    assert rc == 0 and gh.posts == [] and line.count("dry-run: would dispatch") == 2
    assert line.startswith("cloud-dispatch morning [dry-run]")


def test_no_token_dispatches_nothing(tmp_path):
    gh = FakeGitHub()
    _, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh, token=None)
    assert rc == 1 and gh.posts == [] and "no GH_TOKEN/GITHUB_TOKEN" in line
    assert cd.env_token({"GITHUB_TOKEN": " t "}) == "t" and cd.env_token({"GH_TOKEN": "a", "GITHUB_TOKEN": "b"}) == "a"
    assert cd.env_token({}) is None


@pytest.mark.parametrize("err", [urllib.error.HTTPError("u", 503, "down", {}, io.BytesIO(TOKEN.encode())),
                                 OSError("network down"), ValueError("bad json")])
def test_api_errors_fail_safe_no_dispatch_storm(tmp_path, err):
    gh = FakeGitHub()
    gh.fail = err
    for minute in range(6, 66, 5):       # started again and again through the window: never a dispatch
        _, rc, line = _cd(tmp_path, at(TUE, 8, 0) + timedelta(minutes=minute), gh)
        assert rc == 1 and "fail safe" in line
    assert gh.posts == []


def test_a_failed_post_is_reported_and_the_unexpected_is_one_line(tmp_path):
    gh = FakeGitHub()
    gh.post_status = urllib.error.HTTPError("u", 403, "Resource not accessible", {}, io.BytesIO(b""))
    _, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh)
    assert rc == 1 and "dispatch failed (HTTPError 403)" in line
    c = cd.CloudDispatch("morning", now=at(TUE, 8, 6), token=TOKEN, reports=tmp_path / "nope", cfg=object(),
                         holidays=set(), get=gh.get, post=gh.post)
    rc, line = c.run()                   # a broken config: one line, exit 1, nothing sent
    assert rc == 1 and line.count("\n") == 0 and "error" in line


def test_outside_window_weekend_holiday_and_disabled(tmp_path):
    gh = FakeGitHub()
    assert "outside the dispatch window" in _cd(tmp_path, at(TUE, 7, 59), gh)[2]       # before the cron + 15
    assert "outside the dispatch window" in _cd(tmp_path, at(TUE, 9, 8), gh)[2]        # the Mac's local run is next
    assert "not a trading session" in _cd(tmp_path, at(date(2026, 11, 7), 8, 6), gh)[2]
    assert "not a trading session" in _cd(tmp_path, at(date(2026, 11, 26), 8, 6), gh,
                                          holidays={date(2026, 11, 26)})[2]
    assert "disabled" in _cd(tmp_path, at(TUE, 8, 6), gh, env={"ALPHA_BOT_DISPATCH_DISABLE": "1"})[2]
    write(tmp_path / "paper-reports" / cd.DISABLE_FILE, "off\n")
    _, rc, line = _cd(tmp_path, at(TUE, 8, 6), gh)
    assert rc == 0 and "disabled (ops/DISPATCH_DISABLE" in line
    assert gh.posts == []


def test_other_phases_use_the_macs_windows_and_inputs(tmp_path):
    gh = FakeGitHub()
    _cd(tmp_path, at(TUE, 9, 43), gh, phase="postopen")   # the 09:43 ET routine
    lab = [b for wf, b in gh.posts if wf == "daylab.yml"]
    assert lab and lab[0]["inputs"]["phase"] == "repair"
    gh = FakeGitHub()
    _cd(tmp_path, at(TUE, 16, 50), gh, phase="evening")
    assert [wf for wf, _ in gh.posts] == ["monitor.yml"] and gh.posts[0][1]["inputs"]["fallback"] == "true"
    gh = FakeGitHub()
    _cd(tmp_path, at(TUE, 15, 47), gh, phase="auto")
    assert [wf for wf, _ in gh.posts] == ["daylab.yml"]
    early = cd.session_for(date(2026, 11, 27), set())
    assert early.early_close and not cd.session_for(TUE, set()).early_close


def test_holidays_come_from_the_shared_list():
    from alpha_bot.monitor.records import NYSE_HOLIDAYS
    assert cd._holidays() == NYSE_HOLIDAYS
    assert cd.prev_session(date(2026, 11, 27), NYSE_HOLIDAYS) == date(2026, 11, 25)


def test_paper_reports_from_the_tarball_api(tmp_path):
    src = tmp_path / "src" / "jeffalopez-alpha-bot-abc123"
    all_present(src, TUE, MON)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        tf.add(src, arcname=src.name)
    gh = FakeGitHub()
    got = []
    c = cd.CloudDispatch("morning", now=at(TUE, 8, 6), token=TOKEN, cfg=CFG, holidays=set(), get=gh.get,
                         post=gh.post, get_bytes=lambda url, tok: got.append(url) or buf.getvalue())
    rc, line = c.run()
    assert rc == 0 and "nothing missing" in line and gh.posts == []
    assert got == ["https://api.github.com/repos/jeffalopez/alpha-bot/tarball/paper-reports"]

    def broken(url, tok):
        raise urllib.error.HTTPError(url, 404, "nope", {}, io.BytesIO(b""))
    c = cd.CloudDispatch("morning", now=at(TUE, 8, 6), token=TOKEN, cfg=CFG, holidays=set(), get=gh.get,
                         post=gh.post, get_bytes=broken)
    rc, line = c.run()
    assert rc == 1 and "paper-reports unavailable" in line and gh.posts == []


def test_the_mac_sees_a_cloud_dispatch_and_does_not_double_it(tmp_path):
    """Fallback.dispatch (the Mac) uses the same runs gate: the cloud's earlier dispatch blocks it."""
    from test_fallback_dispatch import FakeRepo, _paths, sess

    sent = []
    calls = []
    f = fb.Fallback(_paths(tmp_path), "", now=at(MON, 8, 6), env={}, cfg=CFG,
                    calendar=lambda a, b: [sess(d) for d in (date(2026, 10, 30), MON) if a <= d <= b],
                    repo=FakeRepo(tmp_path / "home/paper-reports"), runner=lambda *a: pytest.fail("no engines"),
                    github_active=lambda wf: False, github_dispatch=lambda wf, i: sent.append(wf) or (True, "204"),
                    github_runs=lambda wf, since, done=False: calls.append((wf, since)) or
                    (True, "a cloud dispatch created 13:06Z (queued) already covers this phase"))
    res = f.dispatch()
    assert res["status"] == "ok" and sent == []
    assert {wf for wf, _ in calls} == {"paper-trade.yml", "daylab.yml"}
    assert all(s == at(MON, 7, 50) for _, s in calls)          # since the 12:50 UTC cron


# ====================================================================== release
def test_release_dispatches_when_the_cron_is_late(tmp_path):
    gh = FakeGitHub()
    gh.run("release.yml", "schedule", datetime(2026, 11, 2, 15, 4, tzinfo=UTC), "completed", conclusion="success")
    gh.run("release.yml", "push", datetime(2026, 11, 3, 7, 30, tzinfo=UTC), "completed", conclusion="success")
    _, rc, line = _cd(tmp_path, datetime(2026, 11, 3, 8, 5, tzinfo=UTC), gh, phase="release")
    assert rc == 0 and gh.posts[0] == ("release.yml", {"ref": "main", "inputs": {}}) and "dispatched" in line
    assert [wf for wf, _ in gh.posts[1:]] == ["paper-trade.yml"]          # Nov 3 is a month-edge night: + prewarm


def test_release_skips_covered_already_green_budget_red_and_outside(tmp_path):
    t = datetime(2026, 11, 3, 8, 5, tzinfo=UTC)
    gh = FakeGitHub()
    gh.run("release.yml", "schedule", datetime(2026, 11, 3, 7, 20, tzinfo=UTC), "completed", conclusion="failure")
    assert "already ran (failure)" in _cd(tmp_path, t, gh, phase="release")[2]
    gh = FakeGitHub()
    gh.run("release.yml", "workflow_dispatch", datetime(2026, 11, 3, 7, 59, tzinfo=UTC), "in_progress")
    assert "already covers" in _cd(tmp_path, t, gh, phase="release")[2]
    gh = FakeGitHub()
    gh.commits["last-green"] = "aaa"
    assert "already last-green" in _cd(tmp_path, t, gh, phase="release")[2]
    gh = FakeGitHub()
    cache = B.empty_cache("2026-11")
    cache["summary"] = {"month": "2026-11", "tier": B.RED, "headroom": 0}
    write(tmp_path / "paper-reports" / B.CACHE_PATH, json.dumps(cache))
    _, rc, line = _cd(tmp_path, t, gh, phase="release")
    assert rc == 0 and "budget guard says no" in line and "red" in line
    cache["summary"] = {"month": "2026-11", "tier": B.GREEN, "headroom": 5}     # reserve floor
    write(tmp_path / "paper-reports" / B.CACHE_PATH, json.dumps(cache))
    assert "budget guard says no" in _cd(tmp_path, t, gh, phase="release")[2]
    assert "outside" in _cd(tmp_path, datetime(2026, 11, 3, 12, 20, tzinfo=UTC), gh, phase="release")[2]
    assert "not a weekday" in _cd(tmp_path, datetime(2026, 11, 7, 8, 5, tzinfo=UTC), gh, phase="release")[2]
    gh.fail = OSError("down")
    write(tmp_path / "paper-reports" / B.CACHE_PATH, "{}")
    _, rc, line = _cd(tmp_path, t, gh, phase="release")
    assert rc == 1 and "fail safe" in line
    # Nov 3 is November's 2nd weekday: the night routine's month-edge prewarm is essential (2026-12-01), never a release
    assert [p for p in gh.posts if p[0] != "paper-trade.yml" or p[1]["inputs"].get("prewarm") != "true"] == []


# ====================================================================== night prewarm (2026-11-18)
PREWARM_BODY = {"ref": "main", "inputs": {"prewarm": "true", "execute": "false", "virtual": "false",
                                          "ref": "last-green"}}


def test_the_release_start_also_dispatches_the_month_edge_prewarm_before_the_morning(tmp_path):
    """Tue 2026-12-01 (first session): the 08:05 UTC release start (03:05 EST) dispatches the prewarm too."""
    gh = FakeGitHub()
    gh.commits["last-green"] = "aaa"                                            # nothing to verify
    t = datetime(2026, 12, 1, 8, 5, tzinfo=UTC)
    _, rc, line = _cd(tmp_path, t, gh, phase="release")
    assert rc == 0 and "already last-green" in line and "prewarm paper-trade.yml: dispatched" in line
    assert gh.posts == [("paper-trade.yml", PREWARM_BODY)]
    # EDT: the same start is 04:05 ET, still inside the window (and the job ends before 06:00 ET)
    gh2 = FakeGitHub()
    gh2.commits["last-green"] = "aaa"
    _cd(tmp_path, datetime(2027, 6, 1, 8, 5, tzinfo=UTC), gh2, phase="release")
    assert gh2.posts == [("paper-trade.yml", PREWARM_BODY)]
    lo, hi = cd.PREWARM_WINDOW
    assert time(0, 0) < lo and hi <= time(5, 30)                    # 30-min job + start-up ends before 06:00 ET


def test_prewarm_skips_mid_month_non_sessions_covered_outside_and_budget(tmp_path):
    t = datetime(2026, 12, 1, 8, 5, tzinfo=UTC)
    gh = FakeGitHub()
    assert "mid-month" in _cd(tmp_path, datetime(2026, 11, 17, 8, 5, tzinfo=UTC), gh, phase="prewarm")[2]
    assert "not a trading session" in _cd(tmp_path, datetime(2026, 11, 28, 8, 5, tzinfo=UTC), gh, phase="prewarm")[2]
    assert "outside" in _cd(tmp_path, datetime(2026, 12, 1, 13, 6, tzinfo=UTC), gh, phase="prewarm")[2]   # 08:06 ET
    gh.run("paper-trade.yml", "workflow_dispatch", datetime(2026, 12, 1, 8, 0, tzinfo=UTC), "completed")
    assert "already covers" in _cd(tmp_path, t, gh, phase="prewarm")[2]
    gh = FakeGitHub()       # yesterday's post-open dispatch doesn't count (since 00:00 ET)
    gh.run("paper-trade.yml", "workflow_dispatch", datetime(2026, 11, 30, 14, 43, tzinfo=UTC), "completed")
    cache = B.empty_cache("2026-12")
    cache["summary"] = {"month": "2026-12", "tier": B.RED, "headroom": 0}
    write(tmp_path / "paper-reports" / B.CACHE_PATH, json.dumps(cache))
    t3 = datetime(2026, 12, 3, 8, 5, tzinfo=UTC)     # Dec 3: a guarded month-edge night (not the last/first two)
    _, rc, line = _cd(tmp_path, t3, gh, phase="prewarm")
    assert rc == 0 and "budget guard says no" in line and gh.posts == []
    _, rc, line = _cd(tmp_path, t, gh, phase="prewarm")      # Dec 1, RED: the month-start prewarm is essential
    assert rc == 0 and "dispatched" in line and "red" in line and len(gh.posts) == 1
    gh.posts.clear()
    cache["summary"] = {"month": "2026-12", "tier": B.AMBER, "headroom": 500}   # amber: first sessions only -> ok
    write(tmp_path / "paper-reports" / B.CACHE_PATH, json.dumps(cache))
    assert "dispatched" in _cd(tmp_path, t, gh, phase="prewarm")[2]
    gh.fail = OSError("down")
    _, rc, line = _cd(tmp_path, t, gh, phase="prewarm")
    assert rc == 1 and "fail safe" in line


def test_prewarm_dispatch_never_covers_the_morning_or_trades():
    """The morning gate counts runs from the 12:50 UTC cron on, so a 03:05 ET prewarm never hides a missing morning
    run; and the dispatched inputs select only the prewarm job (paper/virtual/gate are `!inputs.prewarm`)."""
    s = cd.session_for(date(2026, 12, 1), set())
    assert fb.dispatch_since("morning", s) > datetime.combine(date(2026, 12, 1), cd.PREWARM_WINDOW[1], NY)
    assert cd.PREWARM_INPUTS["prewarm"] == "true" and cd.PREWARM_INPUTS["execute"] == "false"


def test_release_window_is_after_the_cron_and_before_trading():
    lo, hi = cd.RELEASE_WINDOW
    assert time(7, 15) < lo and hi <= time(12, 50) and cd.RELEASE_SINCE <= time(7, 15)
    text = (REPO / ".github/workflows/release.yml").read_text()
    assert '- cron: "15 7 * * 1-5"' in text and "workflow_dispatch:" in text


# ====================================================================== token check
def test_check_token_uses_a_ref_that_cannot_exist():
    def req(code):
        def r(url, token, data=None, method="GET"):
            if method == "POST":
                assert json.loads(data) == {"ref": cd.TOKEN_CHECK_REF}
                raise urllib.error.HTTPError(url, code, "x", {}, io.BytesIO(b""))
            return 200, b"{}"
        return r
    assert cd.check_token("o/r", "t", req(422))[0] == 0
    rc, line = cd.check_token("o/r", "t", req(403))
    assert rc == 1 and "Actions: Read and write" in line
    assert cd.check_token("o/r", None)[0] == 1


# ====================================================================== the routine file
ROUTINE = REPO / "ops/routines/cloud_dispatcher.md"


def _routine_crons() -> dict[str, list[tuple[int, int]]]:
    text = ROUTINE.read_text()
    out: dict[str, list[tuple[int, int]]] = {}
    for row in text.splitlines():
        m = re.search(r"--phase (\w+)", row)
        if row.startswith("|") and m:
            out.setdefault(m.group(1), []).extend(
                (int(h), int(mi)) for mi, h in re.findall(r"`(\d+) (\d+) \* \* 1-5`", row))
    return out


def test_routine_prompt_has_the_hard_rules():
    text = ROUTINE.read_text()
    assert "PROMPT START" in text and "PROMPT END" in text
    prompt = text.split("\nPROMPT START\n", 1)[1].split("\nPROMPT END", 1)[0]
    assert "python3 -m alpha_bot.ops.cloud_dispatch --phase <PHASE>" in prompt
    for rule in ("never trade", "never edit", "one line"):
        assert rule in prompt.lower(), rule


@pytest.mark.parametrize("d", [TUE, SUMMER])
def test_every_routine_schedule_hits_its_dispatch_window_in_est_and_edt(d):
    crons = _routine_crons()
    assert set(crons) == set(cd.PHASES)
    s = cd.session_for(d, set())
    for ph, times in crons.items():
        starts = [datetime.combine(d, time(h, m), UTC) for h, m in times]
        if ph == "release":
            lo, hi = (datetime.combine(d, t, UTC) for t in cd.RELEASE_WINDOW)
        else:
            lo, hi = fb.dispatch_window(ph, s)
        assert any(lo <= t < hi for t in starts), (d, ph, times)


def test_dispatch_token_is_preferred_over_the_environment_gh_token():
    from alpha_bot.ops.cloud_dispatch import env_token
    assert env_token({"GH_DISPATCH_TOKEN": "d", "GH_TOKEN": "g"}) == "d"
    assert env_token({"GH_TOKEN": "g"}) == "g"
    assert env_token({"GH_DISPATCH_TOKEN": "  "}) is None
