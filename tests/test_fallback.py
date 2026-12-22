"""Local fallback runner (ops/fallback.py): detection, windows (DST, early close), lock, kill switch,
idempotent order ids when GitHub ran meanwhile, push retry, non-session no-op, dry run."""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys as _sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.safeguards import client_order_id
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb

# The fallback runs only on Jeff's Mac (launchd). These git-race tests pass on macOS but not on GitHub's
# Linux runners (git push/rev-list behaviour differs there); run them where the feature runs.
MAC_ONLY = pytest.mark.skipif(_sys.platform != "darwin", reason="fallback git-race drill: macOS only")

NY = ZoneInfo("America/New_York")
LA = ZoneInfo("America/Los_Angeles")
REPO = Path(__file__).resolve().parents[1]
CFG = load_slots()
MON = date(2026, 11, 2)          # first session every slot is expected (since: 2026-11-02)
FRI = date(2026, 10, 30)


def sess(d: date, close: time = time(16, 0)) -> fb.Session:
    return fb.Session(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, close, NY))


def at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


KEYS = {"ALPACA_API_KEY": "k1", "ALPACA_SECRET_KEY": "s1", "ALPACA_PAPER2_API_KEY": "k2",
        "ALPACA_PAPER2_SECRET_KEY": "s2", "ALPACA_PAPER4_API_KEY": "k4", "ALPACA_PAPER4_SECRET_KEY": "s4"}


def by_name(jobs):
    return {j.name: j for j in jobs}


@pytest.fixture(autouse=True)
def _no_github_api(monkeypatch):
    """Tests never call the real GitHub API: no workflow run is in progress unless a test says so."""
    monkeypatch.setattr(fb, "github_checker", lambda *a, **k: (lambda workflow: False))


# ====================================================================== detection
def test_paper_detection_present_vs_missing(tmp_path):
    s1 = CFG.slot("slot1")
    assert fb.paper_ran(tmp_path, s1, MON) is None
    # a dry-run line or yesterday's execute line is not evidence
    write(tmp_path / "reports/slot1/runs.log",
          "2026-11-02T08:51:00-05:00 spy_voltarget dry-run ok: fill 2026-11-02\n"
          "2026-10-30T08:51:00-04:00 spy_voltarget execute ok: fill 2026-10-30\n")
    assert fb.paper_ran(tmp_path, s1, MON) is None
    write(tmp_path / "reports/slot1/runs.log", "2026-11-02T08:52:00-05:00 spy_voltarget execute noop: kill switch\n")
    assert "runs.log" in fb.paper_ran(tmp_path, s1, MON)
    # state alone is evidence too
    write(tmp_path / "state/slot2/engine.json", json.dumps({"last_completed": "2026-11-02"}))
    assert "last_completed" in fb.paper_ran(tmp_path, CFG.slot("slot2"), MON)


def test_paper_detection_ignores_pre_window_noop(tmp_path):
    """2026-12-11: GitHub's 12:50 UTC backup cron fired ~17 h late, at 01:12 ET of the next session. The engine
    logged ``execute noop: 01:12 ET is outside the OPG submission window`` dated that session, and the dispatcher
    and the morning fallback took it as evidence: the whole 12-11 session went untraded. A window no-op is not
    evidence that the morning run happened."""
    s1 = CFG.slot("slot1")
    write(tmp_path / "reports/slot1/runs.log",
          "2026-11-02T01:12:29-05:00 spy_voltarget execute noop: 01:12 ET is outside the OPG submission window "
          "[06:00, 09:25) run=48726400425\n")
    assert fb.paper_ran(tmp_path, s1, MON) is None
    write(tmp_path / "reports/slot1/runs.log",
          "2026-11-02T01:12:29-05:00 spy_voltarget execute noop: 01:12 ET is outside the OPG submission window "
          "[06:00, 09:25) run=1\n2026-11-02T08:07:00-05:00 spy_voltarget execute ok: fill 2026-11-02, 0 orders\n")
    assert "execute ok" in fb.paper_ran(tmp_path, s1, MON)


def test_plan_runs_only_missing_slots_with_keys(tmp_path):
    write(tmp_path / "reports/slot1/runs.log", "2026-11-02T08:52:00-05:00 spy_voltarget execute ok: x\n")
    jobs = by_name(fb.plan("morning", at(MON, 9, 13), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["paper:slot1"].action == "present"
    assert jobs["paper:slot2"].action == "run"
    assert jobs["paper:slot3"].action == "skip" and "keys not set" in jobs["paper:slot3"].reason
    assert jobs["daylab_am:slot4"].action == "run"
    assert jobs["virtual"].action == "run"                      # no ledgers through Friday
    assert jobs["paper:slot2"].keys == ("ALPACA_PAPER2_API_KEY", "ALPACA_PAPER2_SECRET_KEY")


def test_before_since_is_not_expected(tmp_path):
    jobs = by_name(fb.plan("morning", at(FRI, 9, 13), sess(FRI), date(2026, 10, 29), CFG, tmp_path, KEYS))
    assert jobs["paper:slot1"].action == "skip" and "not started" in jobs["paper:slot1"].reason


def test_daylab_and_virtual_and_monitor_detection(tmp_path):
    lab = CFG.slot("slot4")
    write(tmp_path / "reports/slot4/runs.log",
          "2026-11-02T08:51:00-05:00 execute phase=auto status=ok session=2026-11-02 orders=0 entry=- exit=none\n"
          "2026-11-02T14:20:00-05:00 execute phase=auto status=ok session=2026-11-02 orders=0 "
          "entry=before_window exit=none\n")
    assert fb.daylab_morning_ran(tmp_path, lab, MON)
    assert fb.daylab_afternoon_ran(tmp_path, lab, MON) is None   # a 14:20 EST run is before the window
    write(tmp_path / "state/slot4/daylab.json", json.dumps({"sessions": {"2026-11-02": {"blocked": ["x"]}}}))
    assert "blocked" in fb.daylab_afternoon_ran(tmp_path, lab, MON)
    names = sorted(CFG.virtual.strategies)
    for n in names:
        write(tmp_path / f"state/virtual/{n}.json", json.dumps({"through": "2026-10-30"}))
    assert fb.virtual_ran(tmp_path, names, FRI)
    assert fb.virtual_ran(tmp_path, names, MON) is None
    write(tmp_path / "health/slot1.json", json.dumps({"day": "2026-11-02"}))
    assert fb.monitor_ran(tmp_path, "slot1", MON) and fb.monitor_ran(tmp_path, "slot2", MON) is None
    assert fb.monitor_ran(tmp_path, None, MON) is None


def test_monitor_detection_ignores_a_pre_close_run(tmp_path):
    """2026-12-08..11: GitHub's 17:30 ET monitor cron fired after midnight (00:59-06:00 ET), so each run saw the new
    day before its close (``today.pre_close``: nothing evaluated). Its health file, dated that day, made the evening
    dispatcher skip the real after-close monitor: no session of that week was evaluated after its close."""
    write(tmp_path / "health/slot1.json",
          json.dumps({"day": "2026-11-02", "today": {"session": False, "pre_close": True}}))
    assert fb.monitor_ran(tmp_path, "slot1", MON) is None
    write(tmp_path / "health/slot1.json", json.dumps({"day": "2026-11-02", "today": {"session": True}}))
    assert fb.monitor_ran(tmp_path, "slot1", MON)


# ====================================================================== windows, DST, early close
@pytest.mark.parametrize("d", [date(2026, 7, 15), date(2026, 12, 15)])      # EDT and EST
def test_deadlines_same_et_and_pt_in_summer_and_winter(d):
    w = fb.windows("morning", sess(d))
    lo, hi = w["paper"]
    assert (lo.time(), hi.time()) == (time(9, 12), time(9, 24))
    # ET and PT change offset on the same dates, so one Pacific launchd time covers both
    assert lo.astimezone(LA).time() == time(6, 12)
    utc = lo.astimezone(ZoneInfo("UTC")).time()
    assert utc == (time(13, 12) if d.month == 7 else time(14, 12))
    assert fb.windows("afternoon", sess(d))["daylab_pm"][0].astimezone(LA).time() == time(12, 40)
    assert fb.windows("evening", sess(d))["monitor"][0].astimezone(LA).time() == time(15, 0)


def test_deadline_and_cutoff_decide(tmp_path):
    early = by_name(fb.plan("morning", at(MON, 9, 5), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert early["paper:slot2"].action == "skip" and "before the deadline" in early["paper:slot2"].reason
    late = by_name(fb.plan("morning", at(MON, 9, 25), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert late["paper:slot2"].action == "skip" and "too late" in late["paper:slot2"].reason
    assert late["daylab_am:slot4"].action == "run"          # lab exits still sell after the OPG cutoff
    pm = by_name(fb.plan("afternoon", at(MON, 15, 41), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert pm["daylab_pm:slot4"].action == "run"
    pm2 = by_name(fb.plan("afternoon", at(MON, 15, 48), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert pm2["daylab_pm:slot4"].action == "skip"


def test_early_close_day_no_afternoon_entries(tmp_path):
    d = date(2026, 11, 27)                                  # day after Thanksgiving, 13:00 close
    s = sess(d, time(13, 0))
    lo, hi = fb.windows("afternoon", s)["daylab_pm"]
    assert (lo.time(), hi.time()) == (time(12, 40), time(12, 48))
    jobs = by_name(fb.plan("afternoon", at(d, 12, 41), s, date(2026, 11, 25), CFG, tmp_path, KEYS))
    assert jobs["daylab_pm:slot4"].action == "skip" and "early-close" in jobs["daylab_pm:slot4"].reason
    # the morning still runs as usual on an early-close day
    am = by_name(fb.plan("morning", at(d, 9, 13), s, date(2026, 11, 25), CFG, tmp_path, KEYS))
    assert am["paper:slot2"].action == "run"


# ====================================================================== lock
def test_lock_blocks_a_second_instance(tmp_path):
    p = tmp_path / "fallback.lock"
    with fb.instance_lock(p):
        with pytest.raises(fb.LockBusy), fb.instance_lock(p):
            pass
        paths = fb.Paths(home=tmp_path, python=Path("python"), log_file=tmp_path / "logs/f.log",
                         env_file=tmp_path / ".env")
        assert fb.Fallback(paths, "morning", env={}, cfg=CFG).run()["status"] == "busy"
    with fb.instance_lock(p):              # released afterwards
        pass


def test_disable_file(tmp_path):
    (tmp_path / "DISABLE").write_text("")
    paths = fb.Paths(home=tmp_path, python=Path("python"), log_file=tmp_path / "f.log", env_file=tmp_path / ".env")
    assert fb.Fallback(paths, "morning", env={}, cfg=CFG).run()["status"] == "disabled"


# ====================================================================== commands and env
def test_commands_match_the_workflows():
    paper = (REPO / ".github/workflows/paper-trade.yml").read_text()
    lab = (REPO / ".github/workflows/daylab.yml").read_text()
    mon = (REPO / ".github/workflows/monitor.yml").read_text()
    assert ('python -m alpha_bot.execution.live --slot "$SLOT" --root "$OUT" $MODE --cache-dir data/cache/live'
            in paper)
    assert 'python -m alpha_bot.execution.virtual --all --root "$OUT" --cache-dir data/cache/live' in paper
    assert 'python -m alpha_bot.execution.daylab run --slot "$SLOT" --root "$OUT" $MODE' in lab
    assert '--phase "$PHASE" --cache-dir data/cache/daylab' in lab and "PHASE: ${{ inputs.phase || 'auto' }}" in lab
    assert 'python -m alpha_bot.execution.daylab monitor --slot "$SLOT" --root "$W"' in mon   # slot4, slot7
    assert 'python -m alpha_bot.monitor.combined --root "$OUT"' in mon
    paths = fb.Paths(home=Path("/h"), python=Path("/py"), log_file=Path("/l"), env_file=Path("/e"))
    j = fb.Job("paper:slot2", "paper", "slot2", (at(MON, 9, 12), at(MON, 9, 24)), None, (), "paper slot2")
    assert fb.commands(j, paths, Path("/out"), dry_run=False, now_arg=None)[0] == [
        "/py", "-m", "alpha_bot.execution.live", "--slot", "slot2", "--root", "/out", "--execute",
        "--cache-dir", "data/cache/live"]
    dry = fb.commands(j, paths, Path("/out"), dry_run=True, now_arg="2026-11-02T09:12:00-05:00")[0]
    assert "--dry-run" in dry and "--execute" not in dry and dry[-2:] == ["--now", "2026-11-02T09:12:00-05:00"]
    # combined: monitor.yml sets ALPHA_BOT_PAPER_ADJUST=1 on that step; a child here inherits nothing, so job_env
    # names it. Without it the paper-adjustment ledgers stopped on 2026-12-15 while the Mac carried the monitor
    assert 'ALPHA_BOT_PAPER_ADJUST: "1"' in mon
    assert fb.job_env(paths, {}, None, kill_switch=False, kind="combined")["ALPHA_BOT_PAPER_ADJUST"] == "1"
    assert "ALPHA_BOT_PAPER_ADJUST" not in fb.job_env(paths, {}, None, kill_switch=False, kind="paper")
    j4 = fb.Job("daylab_pm:slot4", "daylab_pm", "slot4", (at(MON, 15, 40), at(MON, 15, 48)), None, (), "x")
    assert fb.commands(j4, paths, Path("/out"), dry_run=False, now_arg=None)[0][2:] == [
        "alpha_bot.execution.daylab", "run", "--slot", "slot4", "--root", "/out", "--execute", "--phase", "auto",
        "--cache-dir", "data/cache/daylab"]


def test_the_combined_job_runs_with_the_paper_adjust_switch(tmp_path):
    seen = {}
    f = fb.Fallback(_paths(tmp_path), "evening", now=at(MON, 17, 0), env=KEYS, cfg=CFG,
                    runner=lambda argv, env, cwd, timeout, out: seen.update(argv=argv, env=env) or 0)
    jc = fb.Job("combined", "combined", None, (at(MON, 16, 30), at(MON, 18, 0)), None,
                ("health.json", "reports/weekly", "reports/paper_adjust"), "monitor combined")
    f._one(jc, tmp_path / "out", KEYS, None)
    assert jc.rc == 0 and "alpha_bot.monitor.combined" in seen["argv"]
    assert seen["env"]["ALPHA_BOT_PAPER_ADJUST"] == "1" and not any(k.startswith("ALPACA") for k in seen["env"])
    plan = fb.plan("evening", at(MON, 17, 0), sess(MON), None, CFG, tmp_path / "none", KEYS)
    assert "reports/paper_adjust" in by_name(plan)["combined"].commit_paths       # the ledgers are committed too


def test_child_env_holds_only_its_slots_keys(tmp_path):
    paths = fb.Paths(home=tmp_path, python=Path("py"), log_file=tmp_path / "l", env_file=tmp_path / "e")
    env = {**KEYS, "FRED_API_KEY": "f", "ALPHA_BOT_KILL_SWITCH": "halt", "TRADING_MODE": "live"}
    e = fb.job_env(paths, env, ("ALPACA_PAPER2_API_KEY", "ALPACA_PAPER2_SECRET_KEY"), kill_switch=True)
    assert e["ALPACA_PAPER2_API_KEY"] == "k2" and e["ALPACA_PAPER2_SECRET_KEY"] == "s2"
    assert not {"ALPACA_API_KEY", "ALPACA_SECRET_KEY", "ALPACA_PAPER4_API_KEY", "FRED_API_KEY"} & set(e)
    assert e["TRADING_MODE"] == "paper" and e["ALPHA_BOT_KILL_SWITCH"] == "halt"
    assert e["HOME"] == str(tmp_path / "envhome")         # the engine's ~/alpha-bot/.env loading finds nothing


def test_load_env_reads_dotenv_without_exporting(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("ALPACA_PAPER9_API_KEY=abc\n")
    monkeypatch.delenv("ALPACA_PAPER9_API_KEY", raising=False)
    paths = fb.Paths(home=tmp_path, python=Path("py"), log_file=tmp_path / "l", env_file=tmp_path / ".env")
    assert fb.load_env(paths)["ALPACA_PAPER9_API_KEY"] == "abc"
    assert "ALPACA_PAPER9_API_KEY" not in os.environ


# ====================================================================== engine-level guarantees (FakeBroker)
SESSIONS = weekday_sessions(date(2025, 6, 2), date(2026, 11, 13))


@pytest.fixture
def bars():
    idx = pd.DatetimeIndex(SESSIONS)
    out = {}
    for i, s in enumerate(["SPY", "AAA", "BBB"]):
        rng = np.random.default_rng(i)
        c = pd.Series([500.0, 50.0, 80.0][i] * np.cumprod(1 + 0.0003 + 0.01 * rng.standard_normal(len(idx))),
                      index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * 1.001
        out[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                               "volume": 1e6})
    return out


def _engine(broker, data, root: Path, slot: str, when: datetime, execute=True, ks=""):
    cfg = LiveConfig(strategy="buy_and_hold", params={}, execute=execute, state_dir=root / "state" / slot,
                     report_dir=root / "reports" / slot, slot=slot, retry_wait_s=0.0)
    broker.now = when
    with patch.dict(os.environ, {"ALPHA_BOT_KILL_SWITCH": ks}):
        return LiveEngine(cfg, broker, data, log=None).run()


def _broker(bars) -> FakeBroker:
    b = FakeBroker(cash=100_000.0)
    b.set_close({s: float(df["close"].loc[:pd.Timestamp(FRI)].iloc[-1]) for s, df in bars.items()})
    return b


def test_client_order_ids_do_not_depend_on_who_runs():
    a = client_order_id(MON, "spy_voltarget", "SPY", "buy", "w", "slot1")
    assert a == client_order_id(MON, "spy_voltarget", "SPY", "buy", "w", "slot1") == "ab-20261102-slot1-" \
        + a.split("slot1-")[1]
    assert "github" not in a.lower() and "fallback" not in a.lower()


def test_fallback_after_github_ran_places_zero_new_orders(bars, tmp_path):
    """GitHub ran and submitted, but its commit isn't on paper-reports yet (the race): the fallback's
    engine works from the stale state and must not add a single order."""
    broker, data = _broker(bars), FakeData(bars)
    gh = _engine(broker, data, tmp_path / "github", "slot1", at(MON, 9, 0))
    n = len(broker.submitted)
    assert gh["status"] == "ok" and n >= 1
    rep = _engine(broker, data, tmp_path / "local", "slot1", at(MON, 9, 13))
    assert len(broker.submitted) == n
    assert rep["orders"] and all(o["status"].startswith("already submitted") for o in rep["orders"])


def test_fallback_after_github_ran_next_day_halts_on_unknown_orders(bars, tmp_path):
    """Day 2: GitHub traded (a kill-switch flatten) from the shared state; the fallback, still on the
    state before GitHub's run, finds orders it doesn't know and halts: zero new orders."""
    broker, data = _broker(bars), FakeData(bars)
    root = tmp_path / "shared"
    _engine(broker, data, root, "slot1", at(MON, 9, 0))
    broker.fill_at_open({s: float(df.at[pd.Timestamp(MON), "open"]) for s, df in bars.items()})
    broker.set_close({s: float(df.at[pd.Timestamp(MON), "close"]) for s, df in bars.items()})
    import shutil
    stale = tmp_path / "stale"
    shutil.copytree(root, stale)
    tue = date(2026, 11, 3)
    gh = _engine(broker, data, root, "slot1", at(tue, 9, 0), ks="flatten")
    n = len(broker.submitted)
    assert gh["trade_reason"] == "kill_switch_flatten" and gh["orders"]
    rep = _engine(broker, data, stale, "slot1", at(tue, 9, 13), ks="flatten")
    assert len(broker.submitted) == n
    assert rep["status"] == "halted" or all(o["status"].startswith("already") for o in rep["orders"])


def test_kill_switch_and_halt_safe_respected(bars, tmp_path):
    broker, data = _broker(bars), FakeData(bars)
    rep = _engine(broker, data, tmp_path, "slot1", at(MON, 9, 13), ks="halt")
    assert rep["status"] == "noop" and broker.submitted == []
    write(tmp_path / "state/slot1/KILL_SWITCH", "halt")         # the file on paper-reports, no env
    rep = _engine(broker, data, tmp_path, "slot1", at(MON, 9, 13))
    assert rep["status"] == "noop" and broker.submitted == []
    (tmp_path / "state/slot1/KILL_SWITCH").unlink()
    write(tmp_path / "state/slot1/HALT_SAFE", json.dumps({"alerts": ["x"]}))
    rep = _engine(broker, data, tmp_path, "slot1", at(MON, 9, 13))
    assert rep["status"] == "held" and broker.submitted == []


# ====================================================================== git: push retry, conflicts
def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True).stdout


@pytest.fixture
def remote(tmp_path):
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "-b", "paper-reports", str(seed)], check=True)
    write(seed / "reports/slot1/runs.log", "2026-10-30T08:50:00-04:00 spy_voltarget dry-run ok: x\n")
    write(seed / "health.json", "{}")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "init")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-q", "origin", "paper-reports")
    return bare


def _clone(bare: Path, dst: Path) -> Path:
    subprocess.run(["git", "clone", "-q", "--branch", "paper-reports", str(bare), str(dst)], check=True)
    return dst


@MAC_ONLY
def test_push_retries_after_a_concurrent_push(remote, tmp_path):
    local = fb.Repo(_clone(remote, tmp_path / "local"), sleep=lambda s: None, rejected_dir=tmp_path / "rej")
    gh = _clone(remote, tmp_path / "gh")
    write(gh / "health/slot2.json", "{}")          # GitHub pushes something unrelated first
    _git(gh, "add", "-A")
    _git(gh, "commit", "-qm", "monitor: slot2")
    _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
    write(local.path / "reports/slot3/runs.log", "x\n")
    assert local.commit(("reports/slot3",), "fallback: paper slot3")
    assert local.push() == "pushed (attempt 2)"
    log = _git(gh, "fetch", "-q") or _git(gh, "log", "--format=%s", "origin/paper-reports")
    assert log.splitlines()[:2] == ["fallback: paper slot3", "monitor: slot2"]


@MAC_ONLY
def test_conflict_drops_only_the_conflicting_job_and_keeps_github_record(remote, tmp_path):
    local = fb.Repo(_clone(remote, tmp_path / "local"), sleep=lambda s: None, rejected_dir=tmp_path / "rej")
    gh = _clone(remote, tmp_path / "gh")
    with (gh / "reports/slot1/runs.log").open("a") as f:      # GitHub ran slot1 late, meanwhile
        f.write("2026-11-02T09:14:00-05:00 spy_voltarget execute ok: fill 2026-11-02\n")
    _git(gh, "commit", "-qam", "paper: slot1")
    _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
    with (local.path / "reports/slot1/runs.log").open("a") as f:
        f.write("2026-11-02T09:13:00-05:00 spy_voltarget execute ok: fill 2026-11-02 (all already submitted)\n")
    write(local.path / "reports/slot2/runs.log", "slot2 line\n")
    assert local.commit(("reports/slot1",), "fallback: paper slot1")
    assert local.commit(("reports/slot2",), "fallback: paper slot2")
    assert local.push() == "pushed (attempt 2)"
    assert local.dropped == ["fallback: paper slot1"]
    assert list((tmp_path / "rej").rglob("*.patch"))
    _git(gh, "pull", "-q", "origin", "paper-reports")
    assert "09:14" in (gh / "reports/slot1/runs.log").read_text()
    assert "09:13" not in (gh / "reports/slot1/runs.log").read_text()
    assert (gh / "reports/slot2/runs.log").exists()


@MAC_ONLY
def test_sync_commits_leftovers_of_an_interrupted_run(remote, tmp_path):
    local = fb.Repo(_clone(remote, tmp_path / "local"), sleep=lambda s: None)
    write(local.path / "state/slot2/x.json", "{}")            # a run died before its commit
    assert "pushed" in local.sync()
    _git(local.path, "fetch", "-q", "origin")     # refresh the tracking ref (some git versions don't on push)
    assert "recovered" in _git(local.path, "log", "-1", "--format=%s", "origin/paper-reports")


# ====================================================================== end to end (fake calendar + runner)
def _fake_calendar(sessions_: list[fb.Session]):
    return lambda start, end: [s for s in sessions_ if start <= s.date <= end]


def _paths(tmp_path: Path) -> fb.Paths:
    return fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                    env_file=tmp_path / ".env", code_dir=REPO)


def test_non_session_is_a_noop(tmp_path):
    calls = []
    f = fb.Fallback(_paths(tmp_path), "morning", now=at(date(2026, 11, 26), 9, 13), env=KEYS, cfg=CFG,
                    calendar=_fake_calendar([sess(date(2026, 11, 25))]), runner=lambda *a: calls.append(a) or 0)
    assert f.run()["status"] == "not_session" and calls == []


def test_unknown_calendar_fails_closed(tmp_path):
    def boom(a, b):
        raise RuntimeError("alpaca down")
    f = fb.Fallback(_paths(tmp_path), "morning", now=at(MON, 9, 13), env=KEYS, cfg=CFG, calendar=boom,
                    runner=lambda *a: pytest.fail("must not run"))
    assert f.run()["status"] == "no_calendar"


def test_calendar_is_retried_then_served_from_a_fresh_cache_that_covers_the_dates(tmp_path):
    """2026-12-04: the Alpaca calendar call failed three times (DNS) and three phases did nothing. A short retry,
    then the last good calendar; a date the cache does not cover, or an old cache, still fails closed."""
    cache, slept, calls = tmp_path / "home" / "calendar.json", [], []
    clock = {"now": at(MON, 8, 0)}
    state = {"fail": 0}

    def fetch(a, b):
        calls.append((a, b))
        if state["fail"]:
            state["fail"] -= 1
            raise OSError("nodename nor servname provided")
        return [sess(d) for d in (MON, MON + timedelta(days=1), MON + timedelta(days=2)) if a <= d <= b]

    cal = fb.resilient_calendar(fetch, cache, sleep=slept.append, clock=lambda: clock["now"])
    # two failures, then it answers: no cache needed; the caller gets only the range it asked for
    state["fail"] = 2
    assert [s.date for s in cal(MON - timedelta(days=10), MON)] == [MON] and slept == [3.0, 8.0]
    assert calls[-1] == (MON - timedelta(days=10), MON + timedelta(days=fb.CAL_AHEAD_DAYS))
    saved = json.loads(cache.read_text())
    assert saved["end"] == str(MON + timedelta(days=14)) and len(saved["sessions"]) == 3
    # next morning Alpaca is unreachable all three times: yesterday's calendar covers today
    tue = MON + timedelta(days=1)
    clock["now"], state["fail"] = at(tue, 8, 0), 99
    rows = cal(tue - timedelta(days=10), tue)
    assert [s.date for s in rows] == [MON, tue] and rows[-1].open == sess(tue).open
    # a range the cache does not cover (it started 10 days before Monday) fails closed with the real error
    with pytest.raises(OSError, match="nodename"):
        cal(MON - timedelta(days=30), tue)
    # so does a date past its end, and a cache older than a week
    with pytest.raises(OSError):
        cal(MON, MON + timedelta(days=15))
    clock["now"] = at(MON + timedelta(days=8), 8, 0)
    with pytest.raises(OSError):
        cal(MON - timedelta(days=2), MON + timedelta(days=8))
    # a corrupt cache is no calendar
    cache.write_text("{not json")
    clock["now"] = at(tue, 8, 0)
    with pytest.raises(OSError):
        cal(tue - timedelta(days=10), tue)


def test_run_uses_the_cached_calendar_when_alpaca_is_down_and_fails_closed_without_one(tmp_path, monkeypatch):
    paths = _paths(tmp_path)

    def down(cfg, env):
        def get(a, b):
            raise OSError("dns")
        return get

    monkeypatch.setattr(fb, "alpaca_sessions", down)
    f = fb.Fallback(paths, "morning", now=at(date(2026, 11, 26), 9, 13), env=KEYS, cfg=CFG, sleep=lambda s: None,
                    runner=lambda *a: pytest.fail("must not run"))
    assert f.run()["status"] == "no_calendar"                       # no cache yet: unknown calendar, nothing runs
    # a cache from the day before that knows 11-26 is Thanksgiving: the run sees a non-session, not an error
    paths.calendar_cache.parent.mkdir(parents=True, exist_ok=True)
    paths.calendar_cache.write_text(json.dumps(fb._calendar_to_json(
        date(2026, 11, 15), date(2026, 12, 9), [sess(date(2026, 11, 25)), sess(date(2026, 11, 27))],
        at(date(2026, 11, 25), 9, 0))))
    f = fb.Fallback(paths, "morning", now=at(date(2026, 11, 26), 9, 13), env=KEYS, cfg=CFG, sleep=lambda s: None,
                    runner=lambda *a: pytest.fail("must not run"))
    assert f.run()["status"] == "not_session"


def test_fallback_log_rotates_and_the_launchd_log_is_trimmed_to_its_tail(tmp_path, monkeypatch):
    from logging.handlers import RotatingFileHandler

    paths = _paths(tmp_path)
    monkeypatch.setattr(fb.log, "handlers", [])
    fb._setup_logging(paths, verbose=False)
    h = fb.log.handlers[0]
    assert isinstance(h, RotatingFileHandler) and (h.maxBytes, h.backupCount) == (fb.LOG_MAX_BYTES, fb.LOG_BACKUPS)
    h.maxBytes = 2_000
    for i in range(100):
        fb.log.info("line %03d %s", i, "x" * 60)
    h.close()
    files = sorted(p.name for p in paths.log_file.parent.iterdir())
    assert files == ["fallback.log", "fallback.log.1", "fallback.log.2", "fallback.log.3"]      # bounded
    assert "line 099" in paths.log_file.read_text()
    # launchd's stdout file: our stdout is that file, in append mode
    lf = paths.log_file.with_name(fb.LAUNCHD_LOG_NAME)
    lf.write_text("".join(f"old {i:05d}\n" for i in range(1000)))
    fd = os.open(lf, os.O_WRONLY | os.O_APPEND)
    try:
        os.write(fd, b"this run, line 1\n")
        assert fb.trim_appended_log(lf, fd, max_bytes=100_000, keep=500) == 0         # under the limit: untouched
        removed = fb.trim_appended_log(lf, fd, max_bytes=5_000, keep=500)
        os.write(fd, b"this run, line 2\n")
    finally:
        os.close(fd)
    text = lf.read_text()
    assert removed > 9_000 and len(text) < 1_000 and "\x00" not in text
    lines = text.splitlines()
    assert "older lines dropped" in lines[0] and lines[1].startswith("old 00") and len(lines[1]) == 9   # whole lines
    assert lines[-2:] == ["this run, line 1", "this run, line 2"]                  # nothing of this run is lost
    # not our stdout (another file), or not append mode: never touched
    other = tmp_path / "other.log"
    other.write_text("y" * 10_000)
    fd = os.open(other, os.O_WRONLY | os.O_APPEND)
    try:
        assert fb.trim_appended_log(lf, fd, max_bytes=10, keep=5) == 0
    finally:
        os.close(fd)
    lf.write_text("z\n" * 5_000)
    fd = os.open(lf, os.O_WRONLY)
    try:
        assert fb.trim_appended_log(lf, fd, max_bytes=10, keep=5) == 0 and lf.stat().st_size == 10_000
    finally:
        os.close(fd)
    assert fb.trim_appended_log(tmp_path / "missing.log") == 0


def _engine_runner(broker, data, when, calls):
    def run(argv, env, cwd, timeout, out):
        calls.append(argv)
        if "alpha_bot.execution.live" not in argv:
            return 0
        root = Path(argv[argv.index("--root") + 1])
        slot = argv[argv.index("--slot") + 1]
        rep = _engine(broker, data, root, slot, when, execute="--execute" in argv,
                      ks=env.get("ALPHA_BOT_KILL_SWITCH", ""))
        return 1 if rep["status"] == "error" else 0
    return run


def test_end_to_end_github_ran_unseen_then_fallback_commits_with_zero_new_orders(remote, tmp_path, bars):
    broker, data = _broker(bars), FakeData(bars)
    _engine(broker, data, tmp_path / "gh-runner", "slot1", at(MON, 8, 52))    # GitHub's run; push never landed
    n = len(broker.submitted)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    calls: list = []
    env = {k: v for k, v in KEYS.items() if "PAPER4" not in k and "PAPER2" not in k}
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=env, cfg=CFG, calendar=_fake_calendar([sess(FRI),
                    sess(MON)]), runner=_engine_runner(broker, data, at(MON, 9, 13), calls), repo=repo,
                    update_code=False)
    res = f.run()
    assert "paper:slot1" in res["ran"] and len(broker.submitted) == n
    jobs = by_name(f.jobs)
    assert jobs["paper:slot1"].pushed == "pushed" and jobs["paper:slot1"].rc == 0
    assert all("--execute" in c for c in calls if "alpha_bot.execution.live" in c)
    subjects = _git(repo.path, "log", "--format=%s", "origin/paper-reports")
    assert "fallback: paper slot1" in subjects
    assert "job=paper:slot1" in (repo.path / "reports/fallback/runs.log").read_text()
    assert json.loads((repo.path / "state/slot1/buy_and_hold.json").read_text())["last_completed"] == str(MON)
    # second trigger the same morning: its own run is now evidence → nothing runs again
    calls.clear()
    f2 = fb.Fallback(paths, "morning", now=at(MON, 9, 20), env=env, cfg=CFG, calendar=_fake_calendar(
        [sess(FRI), sess(MON)]), runner=_engine_runner(broker, data, at(MON, 9, 20), calls), repo=repo,
        update_code=False)
    f2.run()
    assert by_name(f2.jobs)["paper:slot1"].action == "present"
    assert not [c for c in calls if "alpha_bot.execution.live" in c]


def test_github_pushes_mid_run_its_record_wins_and_no_order_is_doubled(remote, tmp_path, bars):
    broker, data = _broker(bars), FakeData(bars)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    gh = _clone(remote, tmp_path / "gh")
    inner = _engine_runner(broker, data, at(MON, 9, 13), [])
    state: dict = {}

    def runner(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" in argv and not state:
            # GitHub's late run lands first: orders at the broker and its commit on origin
            _engine(broker, data, gh, "slot1", at(MON, 9, 12))
            state["n"] = len(broker.submitted)
            with (gh / "reports/slot1/runs.log").open("a") as f:
                f.write("2026-11-02T09:12:30-05:00 spy_voltarget execute ok: fill 2026-11-02\n")
            _git(gh, "add", "-A")
            _git(gh, "commit", "-qm", "paper: slot1")
            # a release without leases (or a run that outlived its lease): push_paper_reports.sh rebases onto the
            # fallback's lease commit and lands
            _git(gh, "pull", "-q", "--rebase", "origin", "paper-reports")
            _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
        return inner(argv, env, cwd, timeout, out)
    env = {k: v for k, v in KEYS.items() if k.startswith("ALPACA_API") or k.startswith("ALPACA_SECRET")}
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=env, cfg=CFG,
                    calendar=_fake_calendar([sess(FRI), sess(MON)]), runner=runner, repo=repo, update_code=False)
    f.run()
    j = by_name(f.jobs)["paper:slot1"]
    assert len(broker.submitted) == state["n"]
    assert j.pushed.startswith("discarded: GitHub ran meanwhile")
    assert "09:12:30" in (repo.path / "reports/slot1/runs.log").read_text()
    assert list(paths.rejected.rglob("*.patch"))


def test_github_already_ran_means_no_local_run(remote, tmp_path):
    paths = _paths(tmp_path)
    gh = _clone(remote, tmp_path / "gh")
    with (gh / "reports/slot1/runs.log").open("a") as f:
        f.write("2026-11-02T08:53:00-05:00 spy_voltarget execute ok: fill 2026-11-02\n")
    _git(gh, "commit", "-qam", "paper: slot1")
    _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    calls: list = []
    env = {k: v for k, v in KEYS.items() if k.startswith("ALPACA_API") or k.startswith("ALPACA_SECRET")}
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=env, cfg=CFG,
                    calendar=_fake_calendar([sess(FRI), sess(MON)]), runner=lambda *a: calls.append(a[0]) or 0,
                    repo=repo, update_code=False)
    f.run()
    assert by_name(f.jobs)["paper:slot1"].action == "present"
    assert not [c for c in calls if "alpha_bot.execution.live" in c]


def test_dry_run_never_commits_and_uses_a_copy(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    head = _git(repo.path, "rev-parse", "HEAD")
    seen: list = []

    def runner(argv, env, cwd, timeout, out):
        seen.append(argv)
        root = Path(argv[argv.index("--root") + 1])
        write(root / "reports/slot1/runs.log", "touched\n")
        return 0
    env = {k: v for k, v in KEYS.items() if k.startswith("ALPACA_API") or k.startswith("ALPACA_SECRET")}
    f = fb.Fallback(paths, "morning", dry_run=True, now=at(MON, 9, 13), env=env, cfg=CFG,
                    calendar=_fake_calendar([sess(FRI), sess(MON)]), runner=runner, repo=repo)
    f.run()
    assert seen and all("--execute" not in a for a in seen)
    assert all(str(repo.path) not in a for a in seen)            # engines got a throwaway copy
    assert _git(repo.path, "rev-parse", "HEAD") == head
    assert "touched" not in (repo.path / "reports/slot1/runs.log").read_text()


@MAC_ONLY
def test_code_update_restarts_on_the_new_code_before_planning(remote, tmp_path, monkeypatch):
    """The launchd process imports fallback.py and reads paper_slots.yml from the code clone BEFORE the run
    updates it. A clone last updated before slots 7-9 existed would plan Monday without them, so a run that
    moves the clone restarts itself (once, after releasing the lock) instead of planning on the old code."""
    code_bare = tmp_path / "code.git"
    subprocess.run(["git", "init", "-q", "--bare", str(code_bare)], check=True)
    dev = tmp_path / "dev"
    subprocess.run(["git", "init", "-q", "-b", "main", str(dev)], check=True)
    write(dev / "README", "v1\n")
    _git(dev, "add", "-A")
    _git(dev, "commit", "-qm", "v1")
    _git(dev, "remote", "add", "origin", str(code_bare))
    _git(dev, "push", "-q", "origin", "main")
    paths = fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                     env_file=tmp_path / ".env")
    subprocess.run(["git", "clone", "-q", "--branch", "main", str(code_bare), str(paths.code)], check=True)
    write(dev / "README", "v2\n")                          # main moves on after the clone was made
    _git(dev, "commit", "-qam", "v2")
    _git(dev, "push", "-q", "origin", "main")
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    monkeypatch.delenv(fb.REEXEC_ENV, raising=False)
    calls: list = []
    restarts: list = []

    def reexec():
        with fb.instance_lock(paths.lock):                 # the lock is free when the restart happens
            restarts.append(_git(paths.code, "rev-parse", "HEAD").strip())

    def make():
        return fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=KEYS, cfg=CFG,
                           calendar=_fake_calendar([sess(FRI), sess(MON)]),
                           runner=lambda *a: calls.append(a[0]) or 0, repo=repo, reexec=reexec)
    f = make()
    assert f.run()["status"] == "reexec"
    assert restarts == [_git(dev, "rev-parse", "HEAD").strip()]    # restarted, on v2
    assert calls == [] and f.jobs == []                            # nothing planned or run on the old code
    # the restarted process (flag set by _reexec_self) finds the clone current and plans normally
    monkeypatch.setenv(fb.REEXEC_ENV, "1")
    f2 = make()
    f2.run()
    assert len(restarts) == 1 and by_name(f2.jobs)["paper:slot1"].action == "run"
    # an up-to-date clone without the flag doesn't restart either
    monkeypatch.delenv(fb.REEXEC_ENV)
    f3 = make()
    f3.run()
    assert len(restarts) == 1 and f3.jobs


# ====================================================================== GitHub run still in progress (MR-5)
# A GitHub run still running (or about to be killed at its step timeout) has left no trace on paper-reports
# yet. The fallback asks the Actions API before acting: a run in progress → wait for it and re-check the
# branch; API unknown (no token, network) → wait until open − 10 (09:20 ET) before acting.
SLOT1_ENV = {k: v for k, v in KEYS.items() if k.startswith("ALPACA_API") or k.startswith("ALPACA_SECRET")}


def _gate_fallback(paths, repo, checks, *, mm=13, dry_run=False):
    """A Fallback whose GitHub check replays `checks` (a function of the call number, or a constant)."""
    calls: list = []
    slept: list = []
    seen: list = []

    def check(workflow):
        seen.append(workflow)
        return checks(len(seen)) if callable(checks) else checks
    f = fb.Fallback(paths, "morning", dry_run=dry_run, now=at(MON, 9, mm), env=SLOT1_ENV, cfg=CFG,
                    calendar=_fake_calendar([sess(FRI), sess(MON)]), runner=lambda *a: calls.append(a[0]) or 0,
                    repo=repo, update_code=False, sleep=slept.append, github_active=check)
    return f, calls, slept, seen


def _live_calls(calls):
    return [c for c in calls if "alpha_bot.execution.live" in c and "slot1" in c]


@MAC_ONLY
def test_github_run_in_progress_is_waited_for_and_its_record_wins(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)

    def checks(n):
        if n == 3:                       # GitHub's run finishes and pushes while the fallback waits
            gh = _clone(remote, tmp_path / "gh")
            with (gh / "reports/slot1/runs.log").open("a") as fh:
                fh.write("2026-11-02T09:14:00-05:00 spy_voltarget execute ok: fill 2026-11-02, 4 orders\n")
            _git(gh, "commit", "-qam", "paper: slot1")
            _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
        return n < 3
    f, calls, slept, seen = _gate_fallback(paths, repo, checks)
    f.run()
    assert slept and set(seen) == {"paper-trade.yml"}
    assert by_name(f.jobs)["paper:slot1"].action == "present"
    assert not _live_calls(calls)


@MAC_ONLY
def test_github_run_still_in_progress_at_the_cutoff_is_not_doubled(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    f, calls, slept, _ = _gate_fallback(paths, repo, True)
    f.run()
    j = by_name(f.jobs)["paper:slot1"]
    assert j.action == "skip" and "in progress" in j.reason
    assert not _live_calls(calls)
    assert "at 09:22 ET" in j.reason                       # gave up inside the window, not past it
    assert f.clock() <= at(MON, 9, 13) + fb.MAX_GH_WAIT + pd.Timedelta(seconds=fb.POLL_S)   # lock not held all day


@MAC_ONLY
def test_github_run_killed_without_a_trace_then_fallback_acts(remote, tmp_path):
    """In progress, then gone (cancelled at its timeout) with nothing on the branch: the fallback runs it."""
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    f, calls, slept, _ = _gate_fallback(paths, repo, lambda n: n < 3)
    f.run()
    assert slept and by_name(f.jobs)["paper:slot1"].rc == 0 and _live_calls(calls)


@MAC_ONLY
def test_github_status_unknown_waits_until_0920_then_acts(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    f, calls, slept, _ = _gate_fallback(paths, repo, None)
    f.run()
    assert at(MON, 9, 20) <= f.clock() < at(MON, 9, 24)
    assert _live_calls(calls)


@MAC_ONLY
def test_github_status_unknown_after_0920_acts_at_once(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    f, calls, slept, _ = _gate_fallback(paths, repo, None, mm=21)
    f.run()
    assert slept == [] and _live_calls(calls)


@MAC_ONLY
def test_github_in_progress_dry_run_reports_without_waiting(remote, tmp_path):
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    f, calls, slept, _ = _gate_fallback(paths, repo, True, dry_run=True)
    f.run()
    assert slept == [] and "in progress" in by_name(f.jobs)["paper:slot1"].reason


def test_github_checker_reads_actions_runs(monkeypatch):
    """The real checker: token from `gh auth token`; a recent run not completed → True; no token/API error → None."""
    monkeypatch.undo()                                     # the autouse stub replaced github_checker itself
    now = datetime(2026, 11, 2, 14, 13, tzinfo=ZoneInfo("UTC"))
    payload = {"workflow_runs": [
        {"status": "completed", "created_at": "2026-11-02T13:50:10Z"},
        {"status": "in_progress", "created_at": "2026-11-02T05:30:00Z"},      # prewarm, 9 h old: ignored
    ]}
    urls: list = []
    monkeypatch.setattr(fb, "_gh_token", lambda: "tok")
    monkeypatch.setattr(fb, "_github_get", lambda url, token: urls.append(url) or payload)
    check = fb.github_checker("jeffalopez/alpha-bot", clock=lambda: now)
    assert check("paper-trade.yml") is False
    assert "repos/jeffalopez/alpha-bot/actions/workflows/paper-trade.yml/runs" in urls[0]
    payload["workflow_runs"].append({"status": "queued", "created_at": "2026-11-02T14:05:40Z"})    # fresh in the queue
    assert check("paper-trade.yml") is True

    def boom(url, token):
        raise OSError("network down")
    monkeypatch.setattr(fb, "_github_get", boom)
    assert check("paper-trade.yml") is None
    monkeypatch.setattr(fb, "_gh_token", lambda: None)
    assert check("paper-trade.yml") is None
    assert fb.github_checker(None, clock=lambda: now)("paper-trade.yml") is None


@pytest.mark.parametrize("url,slug", [("git@github-jeff:jeffalopez/alpha-bot.git", "jeffalopez/alpha-bot"),
                                      ("https://github.com/jeffalopez/alpha-bot.git", "jeffalopez/alpha-bot"),
                                      ("https://github.com/jeffalopez/alpha-bot", "jeffalopez/alpha-bot"),
                                      ("/tmp/remote.git", None), ("", None)])
def test_repo_slug_from_origin_url(url, slug):
    assert fb.repo_slug(url) == slug


# ====================================================================== launchd files
@pytest.mark.parametrize("phase,first", [("morning", (6, 12)), ("postopen", (7, 0)), ("afternoon", (12, 40)),
                                         ("close", (12, 53)), ("evening", (15, 0))])
def test_launchd_plists(phase, first):
    p = plistlib.loads((REPO / f"ops/launchd/com.alphabot.fallback.{phase}.plist").read_bytes())
    assert p["Label"] == f"com.alphabot.fallback.{phase}"
    args = p["ProgramArguments"]
    assert args[-2:] == ["--phase", phase] and "--execute" not in args and "alpha_bot.ops.fallback" in args
    cal = p["StartCalendarInterval"]
    assert {c["Weekday"] for c in cal} == {1, 2, 3, 4, 5}
    assert min((c["Hour"], c["Minute"]) for c in cal) == first


# ====================================================================== post-open phase (execution/postopen.py)
def _po_state(status: str | None, day: str = "2026-11-02") -> str:
    lt = {"fill_date": day, "bp_clipped": status is not None}
    if status:
        lt["postopen"] = {"status": status, "symbols": ["SPY"]}
    return json.dumps({"last_completed": day, "pending": {"fill_date": day, "orders": {}}, "last_target": lt})


@pytest.mark.parametrize("d", [date(2026, 7, 15), date(2026, 12, 15)])      # EDT and EST
def test_postopen_window_same_et_and_pt(d):
    lo, hi = fb.windows("postopen", sess(d))["paper_postopen"]
    assert (lo.time(), hi.time()) == (time(10, 0), time(11, 0)) and lo.astimezone(LA).time() == time(7, 0)
    lo_e, hi_e = fb.windows("postopen", sess(d, time(13, 0)))["paper_postopen"]      # half-day: same window
    assert (lo_e.time(), hi_e.time()) == (time(10, 0), time(11, 0))


def test_postopen_plan_runs_only_slots_with_a_due_pass(tmp_path):
    write(tmp_path / "state/slot1/spy_voltarget.json", _po_state("due"))
    write(tmp_path / "state/slot2/engine.json", _po_state(None))          # nothing deferred
    jobs = by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["postopen:slot1"].action == "run" and jobs["postopen:slot1"].kind == "paper_postopen"
    assert jobs["postopen:slot2"].action == "present" and "nothing to complete" in jobs["postopen:slot2"].reason
    assert jobs["postopen:slot3"].action == "skip" and "keys not set" in jobs["postopen:slot3"].reason
    assert not any(j.kind in ("paper", "daylab_am", "daylab_pm", "virtual") for j in jobs.values())
    write(tmp_path / "state/slot1/spy_voltarget.json", _po_state("submitted"))       # GitHub's pass finished
    jobs = by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["postopen:slot1"].action == "present" and "already ran" in jobs["postopen:slot1"].reason
    write(tmp_path / "state/slot1/spy_voltarget.json", _po_state("waiting"))
    late = by_name(fb.plan("postopen", at(MON, 11, 1), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert late["postopen:slot1"].action == "skip" and "too late" in late["postopen:slot1"].reason
    early = by_name(fb.plan("postopen", at(MON, 9, 50), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert early["postopen:slot1"].action == "skip" and "before the deadline" in early["postopen:slot1"].reason


def test_postopen_plan_runs_the_one_topup_pass_from_its_time(tmp_path):
    """execution/postopen.py top-up: a first pass that left buys unfunded (``topup_due``) is due again from its
    ``topup_after``; before it the slot is present (nothing to do yet); once the top-up ran it is final."""
    from alpha_bot.execution import postopen as po

    st = json.loads(_po_state(po.TOPUP))
    st["last_target"]["postopen"]["topup_after"] = at(MON, 10, 15).isoformat()
    write(tmp_path / "state/slot1/spy_voltarget.json", json.dumps(st))
    jobs = by_name(fb.plan("postopen", at(MON, 10, 10), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["postopen:slot1"].action == "present" and "not before 10:15" in jobs["postopen:slot1"].reason
    for hh, mm in ((10, 15), (10, 40)):
        jobs = by_name(fb.plan("postopen", at(MON, hh, mm), sess(MON), FRI, CFG, tmp_path, KEYS))
        assert jobs["postopen:slot1"].action == "run", jobs["postopen:slot1"].reason
    assert fb.postopen_not_due(tmp_path, CFG.slot("slot1"), MON) is None          # no clock: due (fail open)
    st["last_target"]["postopen"].update(status="submitted", round=2)
    write(tmp_path / "state/slot1/spy_voltarget.json", json.dumps(st))
    jobs = by_name(fb.plan("postopen", at(MON, 10, 40), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["postopen:slot1"].action == "present" and "already ran" in jobs["postopen:slot1"].reason


def test_postopen_launchd_starts_cover_the_topup_pass():
    """10:00 ET (first pass), 10:15 (top-up after a ~09:45 / 10:00 pass), 10:20 (retry), 10:40 (top-up after a
    10:20 pass); Pacific = ET - 3 h in both DST regimes, all inside the 11:00 window end."""
    p = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.postopen.plist").read_bytes())
    cal = p["StartCalendarInterval"]
    starts = sorted({(c["Hour"], c["Minute"]) for c in cal})
    assert starts == [(7, 0), (7, 15), (7, 20), (7, 40)]
    assert all({c["Weekday"] for c in cal if (c["Hour"], c["Minute"]) == s} == {1, 2, 3, 4, 5} for s in starts)
    for d in (date(2026, 7, 15), date(2026, 12, 15)):                              # EDT and EST
        lo, hi = fb.windows("postopen", sess(d))["paper_postopen"]
        for hh, mm in starts:
            t = datetime.combine(d, time(hh, mm), LA).astimezone(fb.NY)
            assert lo <= t < hi
    from alpha_bot.execution import postopen as po
    assert (7, 0 + int(po.TOPUP_DELAY.total_seconds() // 60)) in starts     # a 10:00 Mac pass's top-up start


def test_postopen_command_matches_the_workflow():
    paper = (REPO / ".github/workflows/paper-trade.yml").read_text()
    assert 'set -- --phase "$PHASE"' in paper and "PHASE=postopen" in paper
    paths = fb.Paths(home=Path("/h"), python=Path("/py"), log_file=Path("/l"), env_file=Path("/e"))
    j = fb.Job("postopen:slot2", "paper_postopen", "slot2", (at(MON, 10, 15), at(MON, 11, 0)), None, (), "x")
    assert fb.commands(j, paths, Path("/out"), dry_run=False, now_arg=None)[0] == [
        "/py", "-m", "alpha_bot.execution.live", "--slot", "slot2", "--root", "/out", "--execute",
        "--cache-dir", "data/cache/live", "--phase", "postopen"]
    assert fb.WORKFLOWS["paper_postopen"] == "paper-trade.yml" and "paper_postopen" in fb.TRADING_KINDS
    env = fb.job_env(paths, {"ALPHA_BOT_KILL_SWITCH": "halt"}, None, kill_switch="paper_postopen" in fb.TRADING_KINDS)
    assert env["ALPHA_BOT_KILL_SWITCH"] == "halt"                    # the kill switch reaches the post-open run


def test_postopen_phase_covers_the_lab_exit_repair(tmp_path):
    """The post-open daylab run (`--phase repair`, dispatched ~09:42 ET) has a fallback too: run unless an execute run
    of the lab is logged after the open; a pre-open morning run doesn't count; window [10:00, 11:30) ET."""
    w = fb.windows("postopen", sess(MON))["daylab_repair"]
    assert (w[0].time(), w[1].time()) == (time(10, 0), time(11, 30))
    jobs = by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["daylab_repair:slot4"].action == "run" and jobs["daylab_repair:slot4"].kind == "daylab_repair"
    assert jobs["daylab_repair:slot7"].action == "skip" and "keys not set" in jobs["daylab_repair:slot7"].reason
    log = tmp_path / "reports/slot4/runs.log"
    write(log, "2026-11-02T08:51:02-05:00 execute phase=auto status=ok session=2026-11-02 orders=1 entry=- exit=opg\n")
    jobs = by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["daylab_repair:slot4"].action == "run"                     # the pre-open run is not the repair
    with log.open("a") as fh:
        fh.write("2026-11-02T09:31:00-05:00 dry-run phase=repair status=ok session=2026-11-02 orders=0\n")
    assert by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS)
                   )["daylab_repair:slot4"].action == "run"                 # a dry run is no evidence
    with log.open("a") as fh:
        fh.write("2026-11-02T10:02:11-05:00 execute phase=repair status=ok session=2026-11-02 orders=1\n")
    jobs = by_name(fb.plan("postopen", at(MON, 10, 16), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert jobs["daylab_repair:slot4"].action == "present" and "10:02" in jobs["daylab_repair:slot4"].reason
    log.write_text("")
    late = by_name(fb.plan("postopen", at(MON, 11, 30), sess(MON), FRI, CFG, tmp_path, KEYS))
    assert late["daylab_repair:slot4"].action == "skip" and "too late" in late["daylab_repair:slot4"].reason


def test_lab_repair_command_matches_the_workflow():
    lab = (REPO / ".github/workflows/daylab.yml").read_text()
    assert "PHASE=repair" in lab and '--phase "$PHASE" --cache-dir data/cache/daylab' in lab
    paths = fb.Paths(home=Path("/h"), python=Path("/py"), log_file=Path("/l"), env_file=Path("/e"))
    j = fb.Job("daylab_repair:slot4", "daylab_repair", "slot4", (at(MON, 10, 15), at(MON, 11, 30)), None, (), "x")
    assert fb.commands(j, paths, Path("/out"), dry_run=False, now_arg=None)[0] == [
        "/py", "-m", "alpha_bot.execution.daylab", "run", "--slot", "slot4", "--root", "/out", "--execute",
        "--phase", "repair", "--cache-dir", "data/cache/daylab"]
    assert fb.WORKFLOWS["daylab_repair"] == "daylab.yml" and "daylab_repair" in fb.TRADING_KINDS
    assert "daylab_repair" in fb.TIMEOUTS


def test_keep_awake_holds_an_idle_sleep_assertion_for_the_run(monkeypatch):
    calls = []
    monkeypatch.setattr(fb.sys, "platform", "darwin")
    monkeypatch.setattr(fb, "CAFFEINATE", _sys.executable)      # any existing file stands in for caffeinate
    assert fb.keep_awake(4242, popen=lambda argv, **kw: calls.append((argv, kw)) or "proc") == "proc"
    assert calls[0][0] == [_sys.executable, "-i", "-s", "-w", "4242"] and calls[0][1]["start_new_session"]

    def boom(*a, **k):
        raise OSError("no caffeinate")
    assert fb.keep_awake(1, popen=boom) is None                    # best effort: the run goes on
    monkeypatch.setattr(fb.sys, "platform", "linux")
    assert fb.keep_awake(1, popen=lambda *a, **k: pytest.fail("not on Linux")) is None


def test_install_scripts_load_every_phase():
    for name in ("install_fallback.sh", "uninstall_fallback.sh"):
        text = (REPO / "scripts" / name).read_text()
        assert "for phase in morning postopen afternoon close evening dispatch merge-scores prewarm; do" in text
    assert set(fb.PHASES) == {"morning", "postopen", "afternoon", "close", "evening"}


def test_repo_git_retries_transient_network_failures(tmp_path, monkeypatch):
    import subprocess as sp

    from alpha_bot.ops import fallback as fb

    calls, slept = [], []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        if cmd[3] == "fetch" and len([c for c in calls if c[3] == "fetch"]) < 3:
            return sp.CompletedProcess(cmd, 128, "", "Read from remote host github.com: Connection reset by peer")
        if cmd[3] == "status":
            return sp.CompletedProcess(cmd, 1, "", "fatal: Connection reset by peer")   # local: never retried
        return sp.CompletedProcess(cmd, 0, "ok", "")

    monkeypatch.setattr(fb.subprocess, "run", fake_run)
    repo = fb.Repo(tmp_path, git="git", sleep=slept.append)
    assert repo.git("fetch", "-q", "origin").returncode == 0
    assert len([c for c in calls if c[3] == "fetch"]) == 3 and slept == [5.0, 15.0]
    assert repo.git("status", check=False).returncode == 1
    assert len([c for c in calls if c[3] == "status"]) == 1


def test_repo_git_does_not_retry_a_real_rejection(tmp_path, monkeypatch):
    import subprocess as sp

    from alpha_bot.ops import fallback as fb

    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return sp.CompletedProcess(cmd, 1, "", "! [rejected] paper-reports -> paper-reports (fetch first)")

    monkeypatch.setattr(fb.subprocess, "run", fake_run)
    repo = fb.Repo(tmp_path, git="git", sleep=lambda _s: None)
    assert repo.git("push", "-q", "origin", "HEAD", check=False).returncode == 1
    assert len(calls) == 1                         # the existing rebase/retry loop handles rejections


# ====================================================================== recheck: release a self-test hold (2026-12-20)
def _recheck_fallback(remote, tmp_path, flags, runner_rc=0):
    from alpha_bot.monitor.flags import write_flag

    seed = _clone(remote, tmp_path / "seed2")
    for slot, alerts in flags.items():
        write_flag(seed / "state" / slot, "DEGRADE", {"tier": "DEGRADE", "alerts": alerts, "since": "2026-10-30"})
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "monitor: holds")
    _git(seed, "push", "-q", "origin", "HEAD:paper-reports")
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    calls: list = []
    envs: list = []
    sun = date(2026, 11, 1)
    f = fb.Fallback(paths, "evening", now=at(sun, 12, 0), env=KEYS, cfg=CFG,
                    runner=lambda *a: calls.append(a[0]) or envs.append(a[1]) or runner_rc,
                    calendar=_fake_calendar([sess(FRI)]), repo=repo, update_code=False)
    f.envs = envs
    return f, calls


@MAC_ONLY
def test_recheck_reruns_the_selftest_and_only_the_held_slots_monitors_on_a_sunday(remote, tmp_path):
    f, calls = _recheck_fallback(remote, tmp_path, {"slot1": ["selftest_tests"]})
    res = f.recheck()
    assert res["status"] == "ok"
    tests = [c for c in calls if "pytest" in c]
    mons = [c for c in calls if "alpha_bot.monitor" in c]
    assert len(tests) == 1 and len(mons) == 1
    assert tests[0][-2:] == ["-n", "auto"]                       # xdist: minutes inside the limit, not 13 of 15
    assert f.envs[0]["PATH"].split(":")[0] == str(f.paths.python.parent)   # `python3` in tests = this interpreter
    m = mons[0]
    assert m[m.index("--slot") + 1] == "slot1" and m[m.index("--tests-rc") + 1] == "0"
    # the fake monitor released nothing, so the hold is reported as left: the monitor decides, never recheck itself
    assert res["released"] == [] and res["left"] == ["slot1"]


@MAC_ONLY
def test_recheck_leaves_other_holds_and_healthy_slots_alone(remote, tmp_path):
    f, calls = _recheck_fallback(remote, tmp_path, {"slot1": ["selftest_tests", "reconciliation_halt"]})
    assert f.recheck()["status"] == "no_selftest_hold" and calls == []


def test_a_trading_phase_waits_for_the_lock_instead_of_skipping_the_phase(tmp_path):
    """2026-12-18: `dispatch` held fallback.lock when the afternoon and close runs started; both exited at once and
    the day-lab phases were missed. A phase now retries the lock for LOCK_WAIT_S."""
    lock = tmp_path / "fallback.lock"
    slept: list[float] = []
    held = fb.instance_lock(lock)
    held.__enter__()

    def sleep(s):                       # the holder (a dispatch) finishes while the phase waits
        slept.append(s)
        if len(slept) == 2:
            held.__exit__(None, None, None)
    with fb.instance_lock(lock, wait_s=60, sleep=sleep):
        assert len(slept) == 2
    with fb.instance_lock(lock), pytest.raises(fb.LockBusy, match="waited 10s"):
        with fb.instance_lock(lock, wait_s=10, sleep=lambda s: None):
            pass
    assert fb.LOCK_WAIT_S >= 120


def test_morning_acts_from_0805_when_github_is_blocked_and_only_then(tmp_path):
    """12-16..12-18: with Actions blocked the Mac was the only runner but still waited for open − 18 min; its runs
    finished 5-13 minutes before the cutoff. Known-blocked mornings act from 08:05 ET; the cutoff never moves."""
    s = sess(MON)
    normal, early = fb.windows("morning", s), fb.windows("morning", s, early=True)
    assert normal["paper"][0].time() == time(9, 12) and early["paper"][0].time() == time(8, 5)
    assert early["paper"][1] == normal["paper"][1]
    assert fb.windows("evening", s, early=True) == fb.windows("evening", s)
    root = tmp_path / "pr"
    root.mkdir()
    a = by_name(fb.plan("morning", at(MON, 8, 10), s, FRI, CFG, root, KEYS))["paper:slot1"]
    b = by_name(fb.plan("morning", at(MON, 8, 10), s, FRI, CFG, root, KEYS, early=True))["paper:slot1"]
    assert a.action == "skip" and "before the deadline" in a.reason and b.action == "run"
