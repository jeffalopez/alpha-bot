"""Keyless no-op pre-checks (src/alpha_bot/ops/precheck.py) and their workflow wiring. Offline.

The rule under test everywhere: a gate says "skip" only from positive evidence on paper-reports; anything missing,
unreadable or unknown -- and a gate job that failed or never ran -- means the gated jobs RUN (fail open toward
trading). The engines still decide everything themselves."""
from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import precheck as P

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
NY = ZoneInfo("America/New_York")
SLOTS = ["slot1", "slot2", "slot3", "slot5", "slot6", "slot8", "slot9"]
DAY = "2026-11-17"                                          # Tuesday, EST


def et(h, m, day=DAY):
    y, mo, d = (int(x) for x in day.split("-"))
    return datetime(y, mo, d, h, m, tzinfo=NY)


def _w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _state(root, slot, completed, name="strat.json"):
    _w(root, f"state/{slot}/{name}", json.dumps({"last_completed": completed}))


def _wf(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


# ====================================================================== paper-trade retry
def test_paper_retry_skips_only_when_every_slot_completed_today(tmp_path):
    src = P.DirSource(tmp_path)
    for s in SLOTS:
        _state(tmp_path, s, DAY)
        _w(tmp_path, f"state/{s}/monitor.json", "{}")
        _state(tmp_path, s, "2026-11-16", name="strat.dry-run.json")     # dry-run copies never count
    run, why = P.paper_gate(src, SLOTS, "retry", et(8, 50))
    assert not run and "every slot already completed" in why[0]
    _state(tmp_path, "slot6", "2026-11-16")                              # one slot halted / failed this morning
    run, why = P.paper_gate(src, SLOTS, "retry", et(8, 50))
    assert run and "slot6" in why[0]


@pytest.mark.parametrize("setup", ["missing_dir", "only_dry_run", "unreadable", "not_a_dict"])
def test_paper_retry_fails_open_on_missing_or_bad_state(tmp_path, setup):
    for s in SLOTS:
        _state(tmp_path, s, DAY)
    d = tmp_path / "state" / "slot5"
    if setup == "missing_dir":
        for f in d.iterdir():
            f.unlink()
        d.rmdir()
    elif setup == "only_dry_run":
        (d / "strat.json").rename(d / "strat.dry-run.json")
    elif setup == "unreadable":
        (d / "strat.json").write_text("{trunc")
    else:
        (d / "strat.json").write_text("[1, 2]")
    run, why = P.paper_gate(P.DirSource(tmp_path), SLOTS, "retry", et(8, 50))
    assert run and "slot5" in why[0]


def test_paper_retry_after_the_opg_window_is_a_no_op_and_unknown_inputs_run(tmp_path):
    src = P.DirSource(tmp_path)                                          # empty: nothing completed
    run, why = P.paper_gate(src, SLOTS, "retry", et(9, 50, "2026-07-14"))   # 13:50 UTC in EDT
    assert not run and "OPG window" in why[0]
    assert P.paper_gate(src, SLOTS, "retry", et(9, 24))[0]               # just inside the window: run
    assert P.paper_gate(src, [], "retry", et(8, 50))[0]                  # no slot list: run
    assert P.paper_gate(src, SLOTS, "other", et(8, 50))[0]               # unknown trigger: run


def test_paper_postopen_trigger_without_the_module_always_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "_postopen", lambda: None)
    assert P.paper_gate(P.DirSource(tmp_path), SLOTS, "postopen", et(9, 45))[0]


def test_paper_postopen_trigger_uses_the_engines_blocker(tmp_path, monkeypatch):
    class PO:
        @staticmethod
        def blocker(state, day):
            return None if state.get("due") else "nothing deferred"
    monkeypatch.setattr(P, "_postopen", lambda: PO)
    for s in SLOTS:
        _w(tmp_path, f"state/{s}/strat.json", json.dumps({"last_completed": DAY}))
    src = P.DirSource(tmp_path)
    assert not P.paper_gate(src, SLOTS, "postopen", et(9, 45))[0]
    _w(tmp_path, "state/slot2/strat.json", json.dumps({"last_completed": DAY, "due": True}))
    run, why = P.paper_gate(src, SLOTS, "postopen", et(9, 45))
    assert run and "slot2" in why[0]
    # summer: the 13:50 UTC retry lands after the open, where a due post-open pass makes it run
    assert P.paper_gate(src, SLOTS, "retry", et(9, 50, "2026-07-14"))[0] is True
    _w(tmp_path, "state/slot2/strat.json", json.dumps({"last_completed": "2026-07-14"}))
    assert P.paper_gate(src, SLOTS, "retry", et(9, 50, "2026-07-14"))[0] is False   # nothing due: engine no-op


def test_paper_postopen_gate_with_the_real_postopen_module(tmp_path):
    from alpha_bot.execution import postopen

    assert P._postopen() is postopen
    for s in SLOTS:
        _state(tmp_path, s, DAY)                       # morning completed, nothing deferred
    src = P.DirSource(tmp_path)
    assert not P.paper_gate(src, SLOTS, "postopen", et(9, 45))[0]
    due = {"last_completed": DAY, "pending": {"fill_date": DAY},
           "last_target": {"fill_date": DAY, "bp_clipped": True, "postopen": {"status": "due"}}}
    assert postopen.blocker(due, DAY) is None
    _w(tmp_path, "state/slot8/strat.json", json.dumps(due))
    run, why = P.paper_gate(src, SLOTS, "postopen", et(9, 45))
    assert run and "slot8" in why[0]
    _w(tmp_path, "state/slot8/strat.json", json.dumps({**due, "last_target": {**due["last_target"],
                                                                              "postopen": {"status": "submitted"}}}))
    assert not P.paper_gate(src, SLOTS, "postopen", et(9, 45))[0]  # a finished pass is never repeated


# ====================================================================== day-trade labs
def _lab_log(root, slot, *lines):
    _w(root, f"reports/{slot}/runs.log", "".join(line + "\n" for line in lines))


def _line(h, m, status="ok", session=DAY, entry="-", exit_="-", mode="execute", day=DAY):
    t = et(h, m, day).isoformat(timespec="seconds")
    return f"{t} {mode} phase=auto status={status} session={session} orders=1 entry={entry} exit={exit_}"


def _lab_state(root, slot, orders=(), sessions=None):
    _w(root, f"state/{slot}/daylab.json", json.dumps({"orders": list(orders), "sessions": sessions or {}}))


def test_lab_primary_morning_run_is_never_gated(tmp_path):
    assert P.daylab_gate(P.DirSource(tmp_path), "slot4", "50 12 * * 1-5", et(7, 50))[0]


def test_lab_pre_open_retry_skips_after_an_ok_morning_run_with_every_order_sent(tmp_path):
    src = P.DirSource(tmp_path)
    trig = "15 13 * * 1-5"
    _lab_state(tmp_path, "slot4", [{"session": DAY, "kind": "exit", "submitted": True}])
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]                       # no runs.log yet: run
    _lab_log(tmp_path, "slot4", _line(7, 52, status="error"))
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]                       # the morning run failed: retry
    _lab_log(tmp_path, "slot4", _line(7, 52, mode="dry-run"))
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]                       # a dry run is no evidence
    _lab_log(tmp_path, "slot4", _line(7, 52))
    assert not P.daylab_gate(src, "slot4", trig, et(8, 15))[0]
    _lab_state(tmp_path, "slot4", [{"session": DAY, "kind": "exit", "submitted": False, "status": "error"}])
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]                       # a sell was not sent: retry
    _lab_state(tmp_path, "slot4")
    _lab_log(tmp_path, "slot4", _line(7, 52, exit_="cannot_sell_now"))
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]
    (tmp_path / "state/slot4/daylab.json").write_text("{trunc")
    _lab_log(tmp_path, "slot4", _line(7, 52))
    assert P.daylab_gate(src, "slot4", trig, et(8, 15))[0]                       # unreadable state: run


def test_lab_post_open_first_run_always_second_skips(tmp_path):
    src = P.DirSource(tmp_path)
    _lab_state(tmp_path, "slot7")
    _lab_log(tmp_path, "slot7", _line(7, 52))
    assert P.daylab_gate(src, "slot7", "45 14 * * 1-5", et(9, 45))[0]            # EST 14:45 UTC: the repair
    _lab_log(tmp_path, "slot7", _line(7, 52), _line(9, 51))
    assert not P.daylab_gate(src, "slot7", "45 14 * * 1-5", et(10, 45))[0]       # EDT: 13:50 already did it
    assert P.daylab_gate(src, "slot7", "45 14 * * 1-5", et(9, 28))[0]            # around the open: run


def test_lab_afternoon_outside_the_entry_window_skips_and_inside_runs(tmp_path):
    src = P.DirSource(tmp_path)
    _lab_state(tmp_path, "slot4")
    assert not P.daylab_gate(src, "slot4", "20 19 * * 1-5", et(14, 20))[0]       # EST 19:20 UTC
    assert not P.daylab_gate(src, "slot4", "36 19 * * 1-5", et(14, 36))[0]
    assert P.daylab_gate(src, "slot4", "20 19 * * 1-5", et(14, 52))[0]           # a very late start: run
    assert P.daylab_gate(src, "slot4", "20 20 * * 1-5", et(15, 20))[0]           # EST primary
    assert not P.daylab_gate(src, "slot4", "20 20 * * 1-5", et(16, 20, "2026-07-14"))[0]   # EDT: after close
    assert P.daylab_gate(src, "slot4", "36 20 * * 1-5", et(15, 49))[0]           # no decision: a late lab may act
    _lab_state(tmp_path, "slot4", sessions={DAY: {"decision": {"sleeves": {}}}})  # a CLS lab's decision (no style)
    assert not P.daylab_gate(src, "slot4", "36 20 * * 1-5", et(15, 49))[0]       # past the CLS cutoff


def test_lab_entry_retry_skips_only_after_the_decision_was_recorded_and_sent(tmp_path):
    src = P.DirSource(tmp_path)
    trig = "36 20 * * 1-5"
    _lab_state(tmp_path, "slot4", sessions={DAY: {"blocked": ["not_flat"]}})
    _lab_log(tmp_path, "slot4", _line(15, 21, entry="blocked:"))
    assert P.daylab_gate(src, "slot4", trig, et(15, 36))[0]                      # blocked can unblock: retry
    entry = {"session": DAY, "kind": "entry", "submitted": True}
    _lab_state(tmp_path, "slot4", [entry], {DAY: {"decision": {"sleeves": {}}}})
    assert not P.daylab_gate(src, "slot4", trig, et(15, 36))[0]
    _lab_state(tmp_path, "slot4", [{**entry, "submitted": False}], {DAY: {"decision": {"sleeves": {}}}})
    assert P.daylab_gate(src, "slot4", trig, et(15, 36))[0]                      # an entry wasn't sent: retry


def test_lab_holiday_seen_by_an_earlier_run_skips_the_rest(tmp_path):
    _lab_state(tmp_path, "slot4")
    _lab_log(tmp_path, "slot4", _line(7, 52, session="None"))
    assert not P.daylab_gate(P.DirSource(tmp_path), "slot4", "45 14 * * 1-5", et(9, 45))[0]


# ====================================================================== monitor
def _paper_log(root, slot, text):
    _w(root, f"reports/{slot}/runs.log", f"{et(7, 51).isoformat(timespec='seconds')} strat execute {text}\n")


def test_monitor_non_session_needs_positive_evidence_and_never_skips_a_friday(tmp_path):
    src = P.DirSource(tmp_path)
    assert P.monitor_gate(src, SLOTS, "", None, et(16, 30))["session"]          # no evidence: a session
    for s in SLOTS[:3]:
        _paper_log(tmp_path, s, "noop: 2026-11-26 is not a trading day run=1")
    thu = "2026-11-26"
    for s in SLOTS[:3]:
        _w(tmp_path, f"reports/{s}/runs.log",
           f"{et(7, 51, thu).isoformat(timespec='seconds')} strat execute noop: {thu} is not a trading day\n")
    g = P.monitor_gate(src, SLOTS, "", None, et(16, 30, thu))
    assert not g["session"] and "not a market session" in g["session_reason"]
    assert P.monitor_gate(src, SLOTS, "", None, et(16, 30, thu), weekly="force")["session"]
    _w(tmp_path, "reports/slot9/runs.log",
       f"{et(7, 51, thu).isoformat(timespec='seconds')} strat execute ok: fill {thu}, 2 orders\n")
    assert P.monitor_gate(src, SLOTS, "", None, et(16, 30, thu))["session"]     # any other run today: session
    fri = "2026-04-03"                                                          # Good Friday: weekly digest
    for s in SLOTS:
        _w(tmp_path, f"reports/{s}/runs.log",
           f"{et(7, 51, fri).isoformat(timespec='seconds')} strat execute noop: {fri} is not a trading day\n")
    assert P.monitor_gate(src, SLOTS, "", None, et(16, 30, fri))["session"]


def _used(sha, at, source="last-green"):
    return {"source": source, "record": {"sha": sha, "at": at, "run_id": 42, "name": "release/history/x-run42"}}


def test_selftest_reuses_a_fresh_verified_release_of_the_same_commit_only(tmp_path):
    src = P.DirSource(tmp_path)
    sha, now = "a" * 40, datetime(2026, 11, 17, 21, 30, tzinfo=UTC)
    ok, why = P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00"), now)
    assert ok and "run 42" in why and "full pytest" in why
    assert not P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-13T07:31:00+00:00"), now)[0]   # > 72 h
    assert not P.selftest_reuse(src, SLOTS, sha, _used("b" * 40, "2026-11-17T07:31:00+00:00"), now)[0]
    assert not P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00", "manual"), now)[0]
    assert not P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00", "main-fallback"), now)[0]
    assert not P.selftest_reuse(src, SLOTS, "", _used(sha, "2026-11-17T07:31:00+00:00"), now)[0]
    assert not P.selftest_reuse(src, SLOTS, sha, None, now)[0]
    # MR-1: an open self-test hold (or an unreadable DEGRADE flag) is cleared only by a real run
    _w(tmp_path, "state/slot2/DEGRADE", json.dumps({"alerts": ["selftest_tests"]}))
    ok, why = P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00"), now)
    assert not ok and "hold" in why
    _w(tmp_path, "state/slot2/DEGRADE", "{trunc")
    assert not P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00"), now)[0]
    _w(tmp_path, "state/slot2/DEGRADE", json.dumps({"alerts": ["fill_drift"]}))
    assert P.selftest_reuse(src, SLOTS, sha, _used(sha, "2026-11-17T07:31:00+00:00"), now)[0]


def test_selftest_runs_once_a_weekday_a_recorded_pass_is_reused_a_failure_is_not(tmp_path):
    src = P.DirSource(tmp_path)
    sha, now = "c" * 40, datetime(2026, 11, 17, 22, 30, tzinfo=UTC)
    P.record_selftest(tmp_path, sha, 0, "", datetime(2026, 11, 17, 21, 40, tzinfo=UTC), "7")
    ok, why = P.selftest_reuse(src, SLOTS, sha, None, now)
    assert ok and "already passed" in why
    assert not P.selftest_reuse(src, SLOTS, "d" * 40, None, now)[0]                      # another commit
    assert not P.selftest_reuse(src, SLOTS, sha, None, datetime(2026, 11, 18, 21, 40, tzinfo=UTC))[0]   # next day
    P.record_selftest(tmp_path, sha, 1, "tests/test_x.py::t", now, "8")
    assert not P.selftest_reuse(src, SLOTS, sha, None, now)[0]


# ====================================================================== CLI + git source (as the workflows call it)
def _git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout


def test_cli_reads_a_fetched_ref_and_writes_github_outputs(tmp_path, monkeypatch):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "paper-reports")
    _git(repo, "config", "user.email", "t@e")
    _git(repo, "config", "user.name", "t")
    for s in SLOTS:
        _state(repo, s, DAY)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "s")
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.chdir(repo)
    assert P.main(["paper", "--trigger", "retry", "--slots", " ".join(SLOTS), "--ref", "paper-reports",
                   "--now", et(8, 50).isoformat()]) == 0
    assert out.read_text() == "run=false\n"
    out.unlink()
    P.main(["paper", "--trigger", "retry", "--slots", " ".join(SLOTS), "--ref", "no-such-ref",
            "--now", et(8, 50).isoformat()])
    assert out.read_text() == "run=true\n"                              # unreadable source: run
    out.unlink()
    P.main(["daylab", "--trigger", "20 19 * * 1-5", "--slots", "slot4 slot7", "--ref", "paper-reports",
            "--now", et(14, 20).isoformat()])
    assert out.read_text() == "slot4=false\nslot7=false\n"


def test_cli_monitor_and_record_selftest(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    sha = "e" * 40
    used = tmp_path / "used.json"
    used.write_text(json.dumps(_used(sha, "2026-11-17T07:31:00+00:00")))
    P.main(["monitor", "--sha", sha, "--slots", " ".join(SLOTS), "--root", str(tmp_path / "pr"),
            "--release-used", str(used), "--now", "2026-11-17T21:30:00Z"])
    assert out.read_text() == "session=true\nreuse=true\ntests_rc=0\n"
    out.unlink()
    P.main(["monitor", "--sha", sha, "--root", str(tmp_path / "pr"), "--release-used", str(tmp_path / "missing"),
            "--now", "2026-11-17T21:30:00Z"])
    assert out.read_text() == "session=true\nreuse=false\n"
    assert P.main(["record-selftest", "--root", str(tmp_path / "pr"), "--sha", sha, "--rc", ""]) == 0
    assert not (tmp_path / "pr" / P.SELFTEST_PATH).exists()            # pytest didn't run: nothing recorded
    P.main(["record-selftest", "--root", str(tmp_path / "pr"), "--sha", sha, "--rc", "0", "--now",
            "2026-11-17T21:40:00Z"])
    assert json.loads((tmp_path / "pr" / P.SELFTEST_PATH).read_text())["rc"] == 0


def test_precheck_module_is_stdlib_only():
    src = (REPO / "src/alpha_bot/ops/precheck.py").read_text()
    imports = [line for line in src.splitlines() if line.startswith(("import ", "from ")) or "    from " in line]
    assert all("alpha_bot" not in line or "execution import postopen" in line for line in imports), imports
    p = subprocess.run(["python3", "-I", str(REPO / "src/alpha_bot/ops/precheck.py"), "--help"], capture_output=True,
                       text=True, timeout=60)
    assert p.returncode == 0 and "paper" in p.stdout


# ====================================================================== workflow wiring
GATES = {"paper-trade.yml": ("gate", ["paper", "virtual"]), "daylab.yml": ("gate", ["lab", "lab7"]),
         "monitor.yml": ("selftest", ["slots", "combined"])}


@pytest.mark.parametrize("name", sorted(GATES))
def test_gates_are_keyless_read_only_and_their_jobs_fail_open(name):
    wf = _wf(name)
    gid, gated = GATES[name]
    g = wf["jobs"][gid]
    text = yaml.safe_dump(g)
    # the one allowed secret: the read-only Actions-usage token of the minute guard (its placement is enforced by
    # tests/test_security.py::test_account_actions_token_reaches_only_the_budget_guard); no broker key may ever reach a gate
    keys = text.replace("${{ secrets.ACCOUNT_ACTIONS_TOKEN }}", "")
    assert "secrets" not in keys, f"{name}:{gid} must never hold a key"
    assert g["permissions"]["contents"] == "read" and "push_paper_reports" not in text
    pre = next(s for s in g["steps"] if s.get("id") == "pre")
    assert pre.get("continue-on-error") is True and "|| exit 0" in pre["run"]          # fetch failure: no verdict
    assert pre["run"].count("PYTHONPATH=src python3 -m alpha_bot.ops.precheck") == 1    # stdlib, before any install
    gi = g["steps"].index(pre)
    assert not any("pip install" in s.get("run", "") or "setup-python" in s.get("uses", "") for s in g["steps"][:gi])
    for jid in gated:
        cond = wf["jobs"][jid]["if"]
        assert "!= 'false'" in cond and ("!cancelled()" in cond or "always()" in cond), (jid, cond)
        needs = wf["jobs"][jid]["needs"]
        assert gid in (needs if isinstance(needs, list) else [needs])


def test_gate_slot_lists_match_the_matrices_and_config():
    cfg = load_slots()
    trading = [s.name for s in cfg.trading_slots().values()]
    pt = _wf("paper-trade.yml")
    assert pt["jobs"]["gate"]["env"]["SLOTS"].split() == trading == \
        [m["slot"] for m in pt["jobs"]["paper"]["strategy"]["matrix"]["include"]]
    mon = next(s for s in _wf("monitor.yml")["jobs"]["selftest"]["steps"] if s.get("id") == "pre")
    assert mon["env"]["SLOTS"].split() == trading
    dl = _wf("daylab.yml")
    pre = next(s for s in dl["jobs"]["gate"]["steps"] if s.get("id") == "pre")
    assert pre["env"]["SLOTS"].split() == list(cfg.lab_slots()) == ["slot4", "slot7"]
    assert set(dl["jobs"]["gate"]["outputs"]) >= {"slot4", "slot7"}


def test_gates_run_on_the_right_triggers_and_never_on_the_primary_ones():
    pt = _wf("paper-trade.yml")
    cond = pt["jobs"]["gate"]["if"]
    assert "github.event.schedule == '50 13 * * 1-5'" in cond and "github.event.schedule == '50 12 * * 1-5'" in cond
    late = next(s for s in pt["jobs"]["gate"]["steps"] if s.get("id") == "late")   # 2026-11-08: late crons no-op
    assert late["if"] == "github.event_name == 'schedule'" and late["continue-on-error"] is True
    assert "steps.late.outputs.run" in pt["jobs"]["gate"]["outputs"]["run"]
    assert "!inputs.execute" in cond                                    # an execute dispatch is never gated
    assert "github.event.schedule == '45 14 * * 1-5'" in cond           # the pending post-open buy-leg cron
    pre = next(s for s in pt["jobs"]["gate"]["steps"] if s.get("id") == "pre")
    assert pre["env"]["TRIGGER"] == "${{ github.event.schedule == '45 14 * * 1-5' && 'postopen' || 'retry' }}"
    dl = _wf("daylab.yml")["jobs"]["gate"]["if"]
    assert "github.event.schedule != '50 12 * * 1-5'" in dl and "!inputs.execute" in dl
    assert "schedule" not in _wf("daylab.yml")[True] and P.LAB_PRIMARY == ("50 12 * * 1-5",)   # 2026-11-08
    # slot4's job still runs on the 19:20 trigger in SURPLUS (the intraday surplus dispatch lives there)
    assert "needs.gate.outputs.tier == 'surplus'" in _wf("daylab.yml")["jobs"]["lab"]["if"]


def test_monitor_selftest_reuse_and_once_a_day_record_are_wired():
    mon = _wf("monitor.yml")
    st = mon["jobs"]["selftest"]
    assert "steps.pre.outputs.tests_rc" in st["outputs"]["tests_rc"]
    guard = next(s for s in st["steps"] if s.get("name") == "Budget guard")
    assert "steps.pre.outputs.reuse != 'true'" in guard["if"]
    rec = next(s for s in mon["jobs"]["combined"]["steps"] if "precheck record-selftest" in s.get("run", ""))
    assert rec.get("continue-on-error") is True and "needs.selftest.outputs.ran == 'true'" in rec["if"]
    names = [s.get("name") for s in mon["jobs"]["combined"]["steps"]]
    commit = next(i for i, s in enumerate(mon["jobs"]["combined"]["steps"]) if "push_paper_reports" in s.get("run", ""))
    assert names.index(rec["name"]) < commit and " ops " in mon["jobs"]["combined"]["steps"][commit]["run"]


def _late_step_output(tmp_path, now: str) -> str:
    import os
    import subprocess

    step = next(s for s in _wf("paper-trade.yml")["jobs"]["gate"]["steps"] if s.get("id") == "late")
    out = tmp_path / "out.txt"
    out.write_text("")
    env = {**os.environ, "LATE_NOW": now, "GITHUB_OUTPUT": str(out)}
    r = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out.read_text()


@pytest.mark.parametrize("now,skip", [
    ("2026-11-06T14:42:00-05:00", True),     # 2026-11-06: the 12:50 cron fired at 14:42 ET (13 billed min of no-ops)
    ("2026-11-06T11:00:00-05:00", True),     # post-open window closed
    ("2026-11-06T10:59:00-05:00", False),    # post-open pass may still be due: the pre-check decides
    ("2026-11-06T07:50:00-05:00", False),    # on time
])
def test_late_scheduled_paper_runs_skip_the_slot_jobs(tmp_path, now, skip):
    assert ("run=false" in _late_step_output(tmp_path, now)) is skip
