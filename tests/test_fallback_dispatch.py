"""Dispatch-first fallback (ops/fallback.py `dispatch`): when a GitHub cron didn't fire, the Mac asks GitHub to run the
job (workflow_dispatch) before its own local deadline, and runs locally only if that produced nothing.

Covers: dispatch windows in EST and EDT and the launchd times that hit them, what is dispatched with which inputs (and
that every input exists in the workflow), the once-per-day ledger, GitHub busy / gh failure / dry run / outside window,
the race of a dispatched run with the local run and a late cron, budget class (essential) and token isolation."""
from __future__ import annotations

import io
import json
import plistlib
import subprocess
import urllib.error
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml
from test_fallback import KEYS, _broker, _clone, _engine, _engine_runner, _git, bars, remote  # noqa: F401

from alpha_bot.execution.fake import FakeData
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import budget as B
from alpha_bot.ops import fallback as fb

NY = ZoneInfo("America/New_York")
LA = ZoneInfo("America/Los_Angeles")
REPO = Path(__file__).resolve().parents[1]
CFG = load_slots()
MON = date(2026, 11, 2)            # EST (the first trading day: no cron fired)
FRI = date(2026, 10, 30)
SUMMER = date(2026, 7, 15)         # EDT
SLOT1_ENV = {k: v for k, v in KEYS.items() if k.startswith("ALPACA_API") or k.startswith("ALPACA_SECRET")}
LAB_ENV = {**SLOT1_ENV, "ALPACA_PAPER4_API_KEY": "k4", "ALPACA_PAPER4_SECRET_KEY": "s4"}


def sess(d: date, close: time = time(16, 0)) -> fb.Session:
    return fb.Session(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, close, NY))


def at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture(autouse=True)
def _no_github_api(monkeypatch):
    """Never the real API: no run in progress, and any un-faked dispatch fails the test."""
    monkeypatch.setattr(fb, "github_checker", lambda *a, **k: (lambda workflow: False))
    monkeypatch.setattr(fb, "github_runs_gate", lambda *a, **k: (lambda workflow, since, done=False: (False, "")))
    monkeypatch.setattr(fb, "github_dispatcher", lambda *a, **k: (lambda wf, inputs: pytest.fail("real dispatch")))


class FakeRepo:
    """Just enough of fb.Repo for `dispatch` (no git): a checkout directory and an origin URL."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.branch = "paper-reports"
        path.mkdir(parents=True, exist_ok=True)
        self.synced = 0

    def sync(self) -> str:
        self.synced += 1
        return "up to date"

    def fetch(self) -> None:
        raise fb.GitError("offline (fake)")

    def git(self, *args, check=True):
        out = "git@github-jeff:jeffalopez/alpha-bot.git" if args[:2] == ("remote", "get-url") else ""
        return subprocess.CompletedProcess(args, 0, out, "")


def _paths(tmp_path: Path) -> fb.Paths:
    return fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                    env_file=tmp_path / ".env", code_dir=REPO)


def _disp(tmp_path, now, *, env=SLOT1_ENV, busy=False, ok=True, dry_run=False, phase="", sent=None, repo=None,
          days=(FRI, MON)):
    sent = [] if sent is None else sent

    def send(wf, inputs):
        sent.append((wf, inputs))
        return (True, "HTTP 204") if ok else (False, "HTTPError 503")
    f = fb.Fallback(_paths(tmp_path), phase, dry_run=dry_run, now=now, env=env, cfg=CFG,
                    calendar=lambda a, b: [sess(d) for d in days if a <= d <= b], repo=repo or FakeRepo(
                        tmp_path / "home/paper-reports"), runner=lambda *a: pytest.fail("dispatch never runs engines"),
                    github_active=(lambda wf: busy), github_dispatch=send)
    return f, f.dispatch(), sent


# ====================================================================== windows and launchd times
def test_dispatch_windows_est_and_edt():
    w = {ph: tuple(x.strftime("%H:%M") for x in fb.dispatch_window(ph, sess(MON))) for ph in fb.PHASES}
    assert w == {"morning": ("08:05", "09:08"), "postopen": ("09:42", "09:56"), "afternoon": ("15:30", "15:36"),
                 "close": ("15:46", "15:49"), "evening": ("16:45", "17:50")}
    s = {ph: tuple(x.strftime("%H:%M") for x in fb.dispatch_window(ph, sess(SUMMER))) for ph in fb.PHASES}
    assert s == {"morning": ("09:05", "09:08"), "postopen": ("09:42", "09:56"), "afternoon": ("15:30", "15:36"),
                 "close": ("15:46", "15:49"), "evening": ("17:45", "17:50")}


@pytest.mark.parametrize("d", [MON, SUMMER])
def test_each_dispatch_window_opens_after_its_cron_and_closes_before_the_local_deadline(d):
    s = sess(d)
    for ph in fb.PHASES:
        lo, hi = fb.dispatch_window(ph, s)
        deadline = min(w[0] for w in fb.windows(ph, s).values())
        assert lo < hi <= deadline - timedelta(minutes=4), ph     # a dispatched run has time before the local run
    # never before the cron it replaces + 15 min (a working, slightly late cron isn't doubled)
    assert fb.dispatch_window("morning", s)[0] == datetime.combine(d, time(12, 50), UTC).astimezone(NY) + \
        timedelta(minutes=15)
    assert fb.dispatch_window("evening", s)[0] == datetime.combine(d, time(21, 30), UTC).astimezone(NY) + \
        timedelta(minutes=15)


@pytest.mark.parametrize("d", [date(2026, 11, 9), date(2026, 6, 8)])     # Monday EST / Monday EDT
def test_postopen_dispatch_is_fixed_et_near_0945_in_both_dst_regimes(d):
    """2026-11-08: the post-open pass is dispatched at 09:42 ET in EST and EDT alike (no cron behind it), so the
    dispatched run's engine starts ~09:45, not 10:00-10:06; the Mac's local run is at 10:00 ET (open + 30). The
    window stays inside the engine's post-open window [open + 5, 11:00) and runs created from open + 5 on count
    as this phase's (the cloud routine's 09:43 dispatch stops the Mac's 09:43/09:48 ones)."""
    from alpha_bot.execution.postopen import window as po_window
    s = sess(d)
    lo, hi = fb.dispatch_window("postopen", s)
    assert (lo.astimezone(NY).time(), hi.astimezone(NY).time()) == (time(9, 42), time(9, 56))
    w = fb.windows("postopen", s)
    assert w["paper_postopen"][0].time() == w["daylab_repair"][0].time() == time(10, 0)
    po_lo, po_hi = po_window(s.open, s.close)
    assert po_lo < lo < hi < w["paper_postopen"][0] < po_hi
    assert fb.dispatch_since("postopen", s) == po_lo
    assert fb.dispatch_since("morning", s) == datetime.combine(d, time(12, 50), UTC).astimezone(NY)
    # close must not count the afternoon dispatch (15:31) as its own (bug 11-09..11-12: GitHub never got close)
    afternoon_lo, _ = fb.dispatch_window("afternoon", s)
    close_lo, _ = fb.dispatch_window("close", s)
    assert fb.dispatch_since("close", s) == close_lo - fb.CLOSE_SINCE_SLACK
    assert fb.dispatch_since("close", s) > afternoon_lo + timedelta(minutes=5)
    assert fb.dispatch_since("afternoon", s) == afternoon_lo - fb.CLOSE_SINCE_SLACK


def _plist_times() -> list[tuple[int, int]]:
    p = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.dispatch.plist").read_bytes())
    assert p["Label"] == "com.alphabot.fallback.dispatch"
    assert p["ProgramArguments"][-2:] == ["alpha_bot.ops.fallback", "dispatch"]
    cal = p["StartCalendarInterval"]
    assert {c["Weekday"] for c in cal} == {1, 2, 3, 4, 5}
    return sorted({(c["Hour"], c["Minute"]) for c in cal})


@pytest.mark.parametrize("d", [MON, SUMMER])
def test_every_dispatch_window_has_a_launchd_start_in_both_dst_regimes(d):
    """The plist is in Pacific time; ET and PT switch together, so one list covers EST and EDT."""
    s = sess(d)
    starts = [datetime.combine(d, time(h, m), LA).astimezone(NY) for h, m in _plist_times()]
    for ph in fb.PHASES:
        lo, hi = fb.dispatch_window(ph, s)
        assert any(lo <= t < hi for t in starts), (d, ph)
    if d == MON:      # the brief's 07:55-08:10 ET for the 12:50 UTC (07:50 EST) job
        assert any(time(7, 55) <= t.time() <= time(8, 10) for t in starts)


def test_install_scripts_load_the_dispatch_agent():
    for name in ("install_fallback.sh", "uninstall_fallback.sh"):
        text = (REPO / "scripts" / name).read_text()
        assert "for phase in morning postopen afternoon close evening dispatch merge-scores prewarm; do" in text


# ====================================================================== what is dispatched
def _job(kind, slot=None, action="run"):
    j = fb.Job(f"{kind}:{slot}", kind, slot, (at(MON, 9, 12), at(MON, 9, 24)), None, (), "x")
    j.action = action
    return j


def test_dispatch_requests_mirror_the_scheduled_runs():
    am = [_job("paper", "slot1"), _job("paper", "slot2"), _job("daylab_am", "slot4"), _job("virtual")]
    assert fb.dispatch_requests("morning", am) == [
        ("paper-trade.yml", {"execute": "true", "slot": "all", "virtual": "true", "ref": "last-green"}),
        ("daylab.yml", {"execute": "true", "phase": "auto", "ref": "last-green"})]
    one = [_job("paper", "slot2"), _job("paper", "slot1", "present"), _job("virtual", action="present")]
    assert fb.dispatch_requests("morning", one) == [
        ("paper-trade.yml", {"execute": "true", "slot": "slot2", "virtual": "false", "ref": "last-green"})]
    po = [_job("paper_postopen", "slot1"), _job("daylab_repair", "slot4")]
    assert fb.dispatch_requests("postopen", po) == [
        ("paper-trade.yml", {"execute": "true", "slot": "slot1", "virtual": "false", "ref": "last-green"}),
        ("daylab.yml", {"execute": "true", "phase": "repair", "ref": "last-green"})]
    assert fb.dispatch_requests("afternoon", [_job("daylab_pm", "slot4")]) == [
        ("daylab.yml", {"execute": "true", "phase": "auto", "ref": "last-green"})]
    assert fb.dispatch_requests("evening", [_job("monitor", "slot1"), _job("combined")]) == [
        ("monitor.yml", {"fallback": "true", "ref": "last-green", "weekly": "auto", "selftest": "true"})]
    # nothing missing, a skipped job, or the virtual ledgers alone: no dispatch
    assert fb.dispatch_requests("morning", [_job("paper", "slot1", "present"), _job("paper", "slot3", "skip")]) == []
    assert fb.dispatch_requests("morning", [_job("virtual")]) == []


def _wf(name):
    return yaml.safe_load((REPO / ".github/workflows" / name).read_text())


def test_every_dispatched_input_exists_in_the_workflow_and_mirrors_the_schedule():
    """GitHub rejects unknown inputs (422) -- then the local run covers it, but it must not happen by design."""
    cases = [("morning", [_job("paper", "slot1"), _job("daylab_am", "slot4"), _job("virtual")]),
             ("postopen", [_job("paper_postopen", "slot1"), _job("daylab_repair", "slot4")]),
             ("afternoon", [_job("daylab_pm", "slot4")]), ("evening", [_job("monitor", "slot1")])]
    for ph, jobs in cases:
        for wf, inputs in fb.dispatch_requests(ph, jobs):
            declared = _wf(wf)[True]["workflow_dispatch"]["inputs"]
            assert set(inputs) <= set(declared), (wf, set(inputs) - set(declared))
            assert inputs["ref"] == declared["ref"]["default"] == "last-green"     # what a scheduled run resolves
            if "phase" in inputs:
                assert inputs["phase"] in declared["phase"]["description"]
    lab = (REPO / ".github/workflows/daylab.yml").read_text()
    assert 'PHASE: ${{ inputs.phase || \'auto\' }}' in lab
    paper = (REPO / ".github/workflows/paper-trade.yml").read_text()
    assert "PHASE=auto            # pre-open run; after the open" in paper       # dispatch after the open = post-open


def test_execute_dispatches_skip_the_gate_and_the_practice_guard():
    for wf in ("paper-trade.yml", "daylab.yml"):
        w = _wf(wf)
        assert "!inputs.execute" in w["jobs"]["gate"]["if"] and "!inputs.execute" in w["run-name"]
    m = _wf("monitor.yml")
    assert m[True]["workflow_dispatch"]["inputs"]["fallback"] == {
        "description": m[True]["workflow_dispatch"]["inputs"]["fallback"]["description"], "type": "boolean",
        "default": False}
    guard = next(s for s in m["jobs"]["selftest"]["steps"] if s.get("id") == "practice")
    assert guard["if"] == "github.event_name == 'workflow_dispatch' && !inputs.fallback"
    assert "!inputs.fallback" in m["run-name"]


def test_dispatched_runs_are_essential_in_the_budget_scan():
    for title in ("paper-trade", "daylab", "monitor"):          # run names of execute / fallback dispatches
        assert not B.is_practice({"event": "workflow_dispatch", "display_title": title})
    assert B.is_practice({"event": "workflow_dispatch", "display_title": "monitor (practice run)"})
    assert {"paper", "lab", "monitor"} <= set(B.ESSENTIAL)
    assert B.decide("paper", B.RED, MON)[0] and B.decide("lab", B.RED, MON)[0] and B.decide("monitor", B.RED, MON)[0]


# ====================================================================== the dispatch command
def test_morning_dispatch_at_0806_est_sends_paper_and_lab_once(tmp_path):
    f, res, sent = _disp(tmp_path, at(MON, 8, 6), env=LAB_ENV)
    assert res["status"] == "ok"
    assert [wf for wf, _ in sent] == ["paper-trade.yml", "daylab.yml"]
    assert sent[0][1]["execute"] == "true" and sent[0][1]["slot"] == "all" and sent[0][1]["ref"] == "last-green"
    led = json.loads(_paths(tmp_path).ledger.read_text())
    assert set(led["2026-11-02"]) == {"morning/paper-trade.yml", "morning/daylab.yml"}
    # the 05:20 / 06:06 PT starts: already dispatched → not again
    f2, res2, sent2 = _disp(tmp_path, at(MON, 8, 20), env=LAB_ENV)
    assert sent2 == [] and all("already dispatched" in d["result"] for d in res2["dispatches"])


def _all_ran(root: Path) -> None:
    for s in [*CFG.trading_slots(), *CFG.lab_slots()]:
        write(root / f"reports/{s}/runs.log", "2026-11-02T07:58:00-05:00 x execute ok: fill 2026-11-02\n")


def test_no_dispatch_when_github_already_ran_or_is_running(tmp_path):
    _all_ran(tmp_path / "home/paper-reports")
    _, res, sent = _disp(tmp_path, at(MON, 8, 6))
    assert sent == [] and res["dispatches"] == []                # the cron ran: nothing missing
    _, res, sent = _disp(tmp_path / "b", at(MON, 8, 6), busy=True)
    assert sent == [] and all("queued/in progress" in d["result"] for d in res["dispatches"])
    _, res, sent = _disp(tmp_path / "c", at(MON, 8, 6), busy=None)   # status unknown: dispatch (idempotent anyway)
    assert [wf for wf, _ in sent] == ["paper-trade.yml", "daylab.yml"]


def test_slots_without_keys_on_the_mac_are_still_dispatched(tmp_path):
    """GitHub holds every slot's secrets: the Mac's missing .env keys (it can't run them locally) don't narrow the
    dispatch; slot1 alone missing → slot=slot1."""
    _, _, sent = _disp(tmp_path, at(MON, 8, 6), env={})
    assert sent[0] == ("paper-trade.yml", {"execute": "true", "slot": "all", "virtual": "true", "ref": "last-green"})
    root = tmp_path / "b/home/paper-reports"
    _all_ran(root)
    (root / "reports/slot2/runs.log").write_text("")
    _, _, sent = _disp(tmp_path / "b", at(MON, 8, 6), env={})
    assert sent == [("paper-trade.yml", {"execute": "true", "slot": "slot2", "virtual": "true", "ref": "last-green"})]


def test_gh_failure_is_retried_by_the_next_start_and_never_recorded(tmp_path):
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), ok=False)
    assert len(sent) == 2 and all(d["result"].startswith("dispatch failed") for d in res["dispatches"])
    assert not _paths(tmp_path).ledger.exists()
    _, res, sent = _disp(tmp_path, at(MON, 8, 20))
    assert len(sent) == 2 and all(d["result"].startswith("dispatched") for d in res["dispatches"])


def test_outside_window_dry_run_and_non_session(tmp_path):
    for now in (at(MON, 7, 59), at(MON, 9, 8), at(MON, 12, 0), at(MON, 17, 50)):
        _, res, sent = _disp(tmp_path, now)
        assert res["status"] == "outside_window" and sent == [], now
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), dry_run=True)
    assert sent == [] and all(d["result"].startswith("dry-run: would dispatch") for d in res["dispatches"])
    assert not _paths(tmp_path).ledger.exists()
    _, res, sent = _disp(tmp_path, at(date(2026, 11, 26), 8, 6), days=(date(2026, 11, 25),))
    assert res["status"] == "not_session" and sent == []
    # --phase limits it to that phase
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), phase="evening")
    assert res["status"] == "outside_window" and sent == []


def test_unknown_calendar_and_unreadable_branch_dispatch_nothing(tmp_path):
    def boom(a, b):
        raise RuntimeError("alpaca down")
    f = fb.Fallback(_paths(tmp_path), "", now=at(MON, 8, 6), env=SLOT1_ENV, cfg=CFG, calendar=boom,
                    github_dispatch=lambda *a: pytest.fail("no dispatch"))
    assert f.dispatch()["status"] == "no_calendar"

    class Broken(FakeRepo):
        def sync(self):
            raise fb.GitError("no branch")
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), repo=Broken(tmp_path / "x"))
    assert res["status"] == "git_unavailable" and sent == []


def test_disable_file_and_lock(tmp_path):
    p = _paths(tmp_path)
    write(p.home / "DISABLE", "")
    _, res, sent = _disp(tmp_path, at(MON, 8, 6))
    assert res["status"] == "disabled" and sent == []
    (p.home / "DISABLE").unlink()
    with fb.instance_lock(p.lock):
        _, res, sent = _disp(tmp_path, at(MON, 8, 6))
    assert res["status"] == "busy" and sent == []


def test_other_phases_dispatch_in_their_windows(tmp_path):
    root = tmp_path / "home/paper-reports"
    # post-open: slot1's morning sent legs and no pass finished → due
    write(root / "state/slot1/spy_voltarget.json", json.dumps(
        {"last_completed": "2026-11-02", "pending": {"fill_date": "2026-11-02", "orders": {}},
         "last_target": {"fill_date": "2026-11-02", "bp_clipped": True, "postopen": {"status": "due",
                                                                                     "symbols": ["SPY"]}}}))
    _, res, sent = _disp(tmp_path, at(MON, 9, 43), env=LAB_ENV)     # the 06:43 PT start
    assert sent == [("paper-trade.yml", {"execute": "true", "slot": "slot1", "virtual": "false", "ref": "last-green"}),
                    ("daylab.yml", {"execute": "true", "phase": "repair", "ref": "last-green"})]
    _, res, sent = _disp(tmp_path, at(MON, 15, 31), env=LAB_ENV)
    assert sent == [("daylab.yml", {"execute": "true", "phase": "auto", "ref": "last-green"})]
    _, res, sent = _disp(tmp_path, at(MON, 16, 46), env=SLOT1_ENV)
    assert [wf for wf, _ in sent] == ["monitor.yml"] and sent[0][1]["fallback"] == "true"


def test_early_close_day_dispatches_no_lab_entry(tmp_path):
    d = date(2026, 11, 27)
    f = fb.Fallback(_paths(tmp_path), "afternoon", now=at(d, 12, 31), env=LAB_ENV, cfg=CFG,
                    calendar=lambda a, b: [sess(d - timedelta(days=1)), sess(d, time(13, 0))],
                    repo=FakeRepo(tmp_path / "home/paper-reports"), github_active=lambda wf: False,
                    github_dispatch=lambda *a: pytest.fail("no lab entries on an early close"))
    assert f.dispatch()["dispatches"] == []


# ====================================================================== the GitHub calls
def test_github_dispatcher_posts_the_scheduled_inputs_and_never_leaks_the_token(monkeypatch):
    monkeypatch.undo()
    posts: list = []
    monkeypatch.setattr(fb, "_gh_token", lambda: "SECRET-TOKEN")
    monkeypatch.setattr(fb, "_github_post", lambda url, token, body: posts.append((url, token, body)) or 204)
    send = fb.github_dispatcher("jeffalopez/alpha-bot")
    ok, detail = send("paper-trade.yml", {"execute": "true", "ref": "last-green"})
    assert ok and detail == "HTTP 204"
    url, token, body = posts[0]
    assert url == "https://api.github.com/repos/jeffalopez/alpha-bot/actions/workflows/paper-trade.yml/dispatches"
    assert body == {"ref": "main", "inputs": {"execute": "true", "ref": "last-green"}}
    monkeypatch.setattr(fb, "_github_post", lambda *a: 200)            # newer API: 200 with the run id
    assert send("daylab.yml", {})[0]

    def http_422(url, token, body):
        raise urllib.error.HTTPError(url, 422, "Unexpected inputs provided", {}, io.BytesIO(b"SECRET-TOKEN"))
    monkeypatch.setattr(fb, "_github_post", http_422)
    ok, detail = send("monitor.yml", {"fallback": "true"})
    assert not ok and "422" in detail and "SECRET" not in detail

    def down(url, token, body):
        raise OSError("network down")
    monkeypatch.setattr(fb, "_github_post", down)
    assert send("daylab.yml", {}) == (False, "OSError")
    monkeypatch.setattr(fb, "_gh_token", lambda: None)
    assert send("daylab.yml", {}) == (False, "no gh token")
    assert fb.github_dispatcher(None)("daylab.yml", {})[0] is False


def test_checker_ignores_a_run_stuck_in_the_queue(monkeypatch):
    """A dispatched (or late cron) run still waiting for a runner after 10 min isn't running anything: the local run
    must not wait for it (when it starts later it finds today's state and order ids)."""
    monkeypatch.undo()
    now = datetime(2026, 11, 2, 14, 13, tzinfo=UTC)
    payload = {"workflow_runs": [{"status": "queued", "created_at": "2026-11-02T13:06:00Z"}]}   # dispatched 08:06
    monkeypatch.setattr(fb, "_gh_token", lambda: "tok")
    monkeypatch.setattr(fb, "_github_get", lambda url, token: payload)
    check = fb.github_checker("jeffalopez/alpha-bot", clock=lambda: now)
    assert check("paper-trade.yml") is False
    payload["workflow_runs"].append({"status": "queued", "created_at": "2026-11-02T14:08:00Z"})    # 5 min: wait
    assert check("paper-trade.yml") is True
    payload["workflow_runs"] = [{"status": "in_progress", "created_at": "2026-11-02T13:06:00Z"}]   # running: wait
    assert check("paper-trade.yml") is True


def test_child_env_never_gets_the_github_token(tmp_path):
    env = {**SLOT1_ENV, "GH_TOKEN": "tok-xyz", "GITHUB_TOKEN": "tok-xyz"}
    out = fb.job_env(_paths(tmp_path), env, ("ALPACA_API_KEY", "ALPACA_SECRET_KEY"), kill_switch=True)
    assert "tok-xyz" not in json.dumps(out) and "GH_TOKEN" not in out


def test_cli_dispatch_needs_no_phase(monkeypatch, tmp_path):
    seen = {}

    def fake(self):
        seen.update(phase=self.phase, dry=self.dry_run)
        return {"status": "ok", "dispatches": [{"result": "dispatch failed (OSError)"}]}
    monkeypatch.setattr(fb.Fallback, "dispatch", fake)
    assert fb.main(["dispatch", "--dry-run", "--home", str(tmp_path), "--log-file", str(tmp_path / "l.log")]) == 1
    assert seen == {"phase": "", "dry": True}


# ====================================================================== races (dispatched run, local run, late cron)
def test_dispatched_run_then_local_run_then_late_cron_place_each_order_once(bars, tmp_path):  # noqa: F811
    """08:06 dispatched GitHub run trades; its push never lands, so the 09:13 local run works from stale state; the
    scheduled cron then arrives hours late. Deterministic client ids: one set of orders in total."""
    broker, data = _broker(bars), FakeData(bars)
    gh = _engine(broker, data, tmp_path / "dispatched", "slot1", at(MON, 8, 8))
    n = len(broker.submitted)
    assert gh["status"] == "ok" and n >= 1
    local = _engine(broker, data, tmp_path / "local", "slot1", at(MON, 9, 13))
    assert len(broker.submitted) == n and all(o["status"].startswith("already") for o in local["orders"])
    late = _engine(broker, data, tmp_path / "local", "slot1", at(MON, 16, 50))     # the 12:50 cron at 21:50 UTC
    assert len(broker.submitted) == n and late["status"] in ("noop", "ok")
    early_dup = _engine(broker, data, tmp_path / "dispatched", "slot1", at(MON, 9, 0))   # a second dispatch / retry
    assert len(broker.submitted) == n and early_dup["status"] in ("noop", "ok")


def test_failed_dispatch_then_local_run_acts_as_today(remote, tmp_path, bars):  # noqa: F811
    """gh fails at 08:06 → nothing on GitHub → the 09:13 local run trades exactly as before the dispatch step."""
    broker, data = _broker(bars), FakeData(bars)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), ok=False, repo=repo)
    assert sent and not paths.ledger.exists()
    calls: list = []
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_ENV, cfg=CFG,
                    calendar=lambda a, b: [sess(d) for d in (FRI, MON) if a <= d <= b],
                    runner=_engine_runner(broker, data, at(MON, 9, 13), calls), repo=repo, update_code=False,
                    github_active=lambda wf: False)
    out = f.run()
    assert "paper:slot1" in out["ran"] and broker.submitted
    assert "fallback: paper slot1" in _git(repo.path, "log", "--format=%s", "origin/paper-reports")


def test_dispatched_run_record_means_the_local_run_does_nothing(remote, tmp_path):  # noqa: F811
    """Dispatched at 08:06; GitHub's run pushes its record; at 09:13 the local run finds it: present, nothing runs."""
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    _, res, sent = _disp(tmp_path, at(MON, 8, 6), repo=repo)
    assert "paper-trade.yml" in [wf for wf, _ in sent] and paths.ledger.exists()
    gh = _clone(remote, tmp_path / "gh")
    with (gh / "reports/slot1/runs.log").open("a") as fh:
        fh.write("2026-11-02T08:09:00-05:00 spy_voltarget execute ok: fill 2026-11-02, 3 orders\n")
    _git(gh, "commit", "-qam", "paper: slot1")
    _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
    calls: list = []
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_ENV, cfg=CFG,
                    calendar=lambda a, b: [sess(d) for d in (FRI, MON) if a <= d <= b],
                    runner=lambda argv, *a: calls.append(argv) or 0, repo=repo, update_code=False,
                    github_active=lambda wf: False)
    f.run()
    assert {j.name: j for j in f.jobs}["paper:slot1"].action == "present"
    assert not [c for c in calls if "alpha_bot.execution.live" in c]      # only the (non-trading) virtual ledgers


# ====================================================================== self-update before parsing (ISSUES 2026-11-02)
def _self_update_env(monkeypatch, tmp_path, changed=True, boom=None):
    (tmp_path / "code" / ".git").mkdir(parents=True)
    calls = {"update": 0, "reexec": 0}

    def update(self):
        calls["update"] += 1
        if boom:
            raise boom
        return changed

    def reexec():
        calls["reexec"] += 1
        raise SystemExit(99)                 # the real one replaces the process: nothing after it runs
    monkeypatch.setattr(fb.Fallback, "_update_code", update)
    monkeypatch.setattr(fb, "_reexec_self", reexec)
    monkeypatch.delenv(fb.REEXEC_ENV, raising=False)
    monkeypatch.setattr(fb.Fallback, "dispatch", lambda self: {"status": "disabled"})
    return calls


@pytest.mark.parametrize("cmd", ["dispatch", "status", "brand-new-subcommand"])
def test_dispatch_and_status_self_update_then_restart_before_parsing(monkeypatch, tmp_path, cmd):
    calls = _self_update_env(monkeypatch, tmp_path)
    with pytest.raises(SystemExit) as e:
        fb.main([cmd, "--home", str(tmp_path), "--log-file", str(tmp_path / "l.log")])
    assert e.value.code == 99 and calls == {"update": 1, "reexec": 1}     # restarted on the new code


def test_self_update_unchanged_or_failing_carries_on(monkeypatch, tmp_path):
    calls = _self_update_env(monkeypatch, tmp_path, changed=False)
    assert fb.main(["dispatch", "--home", str(tmp_path), "--log-file", str(tmp_path / "l.log")]) == 0
    assert calls == {"update": 1, "reexec": 0}
    calls = _self_update_env(monkeypatch, tmp_path / "b", boom=RuntimeError("update blew up"))
    assert fb.main(["dispatch", "--home", str(tmp_path / "b"), "--log-file", str(tmp_path / "l.log")]) == 0
    assert calls == {"update": 1, "reexec": 0}                              # fail safe: the existing code runs


@pytest.mark.parametrize("off_hours", [True, False])
def test_dispatch_tick_rechecks_only_off_hours_and_a_failing_recheck_never_breaks_it(monkeypatch, tmp_path,
                                                                                      off_hours):
    """2026-12-20: the tick's `recheck` ran (and crashed) only after 17:00 ET, so two tests passed by day and failed
    by night. Whatever the clock: it runs only off hours, without a second code update, and can't fail the tick."""
    calls = _self_update_env(monkeypatch, tmp_path, changed=False)
    seen = []

    def recheck(self):
        seen.append(self.update_code)
        raise RuntimeError("recheck blew up")
    monkeypatch.setattr(fb, "_off_hours", lambda et: off_hours)
    monkeypatch.setattr(fb.Fallback, "recheck", recheck)
    assert fb.main(["dispatch", "--home", str(tmp_path), "--log-file", str(tmp_path / "l.log")]) == 0
    assert seen == ([False] if off_hours else []) and calls["update"] == 1


def test_off_hours_is_outside_0830_to_1700_et():
    d = date(2026, 12, 21)
    assert [fb._off_hours(datetime.combine(d, t, NY)) for t in (time(8, 6), time(8, 30), time(16, 59), time(17, 46))] \
        == [True, False, False, True]


@pytest.mark.parametrize("extra,env", [(["--dry-run"], False), (["--as-of", "2026-11-02T09:00"], False),
                                       ([], True)])
def test_self_update_skipped_on_dry_run_and_after_a_reexec(monkeypatch, tmp_path, extra, env):
    calls = _self_update_env(monkeypatch, tmp_path)
    if env:
        monkeypatch.setenv(fb.REEXEC_ENV, "1")
    fb.main(["dispatch", *extra, "--home", str(tmp_path), "--log-file", str(tmp_path / "l.log")])
    assert calls["update"] == 0


def test_self_update_skips_when_a_run_holds_the_lock(monkeypatch, tmp_path):
    calls = _self_update_env(monkeypatch, tmp_path)
    paths = fb.Paths.default(str(tmp_path))
    with fb.instance_lock(paths.lock):
        fb.self_update(["dispatch", "--home", str(tmp_path)])
    assert calls["update"] == 0


def test_live_trade_is_dispatched_morning_and_postopen_only_when_a_live_account_exists(tmp_path):
    """GO_LIVE switch-on: the paper dispatchers (cloud + Mac) also trigger live-trade.yml (its crons fire hours late),
    with inputs the workflow declares, and never while config/live.json is absent (this repository: absent)."""
    assert not fb.live_armed()                                            # nothing armed in the repository
    assert fb.live_armed(tmp_path / "missing.json") is False
    (tmp_path / "live.json").write_text("{}")
    assert fb.live_armed(tmp_path / "live.json") is True
    done = [_job("paper", "slot1", "present")]                           # paper already ran: live is still asked
    assert fb.dispatch_requests("morning", done) == []
    assert fb.dispatch_requests("morning", done, live=True) == [
        ("live-trade.yml", {"execute": "true", "phase": "auto"})]
    assert fb.dispatch_requests("postopen", [], live=True) == [
        ("live-trade.yml", {"execute": "true", "phase": "postopen"})]
    for ph in ("afternoon", "close", "evening"):
        assert fb.dispatch_requests(ph, [], live=True) == []
    declared = _wf("live-trade.yml")[True]["workflow_dispatch"]["inputs"]
    for ph in ("morning", "postopen"):
        reqs = fb.dispatch_requests(ph, [], live=True)
        assert len(reqs) == 1
        inputs = reqs[0][1]
        assert set(inputs) <= set(declared) and inputs["phase"] in declared["phase"]["options"]
