"""Property tests for the local fallback runner's planner and child environment (`ops/fallback.py`).

Invariants:
- a job is planned to *run* only when there is no evidence GitHub ran it, its keys are set, its slot has
  started, and the clock is inside its act window. Any evidence → never run (no double run);
- the evening phase plans one monitor per trading slot, the lab monitor and `combined`;
- the child environment never carries anything but the allow-listed variables plus that job's own two keys,
  and TRADING_MODE is always paper, whatever the parent environment holds.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb

NY = ZoneInfo("America/New_York")
CFG = load_slots()
MON, FRI = date(2026, 11, 2), date(2026, 10, 30)
ALL_ENV = sorted({e for s in CFG.slots.values() for e in (s.key_env, s.secret_env)}
                 | {CFG.virtual.data_key_env, CFG.virtual.data_secret_env})
SAFE = {"PATH", "HOME", "LANG", "PYTHONUNBUFFERED", "PYTHONPATH", "TRADING_MODE", "TMPDIR",
        "ALPHA_BOT_KILL_SWITCH", "PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS"}


def _sess(d: date, close: time = time(16, 0)) -> fb.Session:
    return fb.Session(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, close, NY))


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@given(st.sampled_from(["morning", "afternoon", "evening"]), st.integers(6 * 60, 23 * 60 + 59),
       st.sets(st.sampled_from(ALL_ENV)), st.sets(st.sampled_from(sorted(CFG.slots))), st.booleans())
def test_run_only_when_missing_keyed_started_and_in_window(tmp_path_factory, phase, minute, keyed, evidenced,
                                                            early):
    root = tmp_path_factory.mktemp("pr")
    for name in evidenced:                                  # GitHub left a trace for these slots today
        _write(root / f"reports/{name}/runs.log", f"{MON}T08:51:00-05:00 x execute ok: fill {MON}\n")
        _write(root / f"state/{name}/daylab.json", json.dumps({"sessions": {str(MON): {"decision": {"x": 1}}}}))
        _write(root / f"health/{name}.json", json.dumps({"day": str(MON)}))
    now = datetime.combine(MON, time(0, 0), NY) + timedelta(minutes=minute)
    env = {k: "v" for k in keyed}
    sess = _sess(MON, time(13, 0) if early else time(16, 0))
    jobs = fb.plan(phase, now, sess, FRI, CFG, root, env)
    if phase == "evening":
        names = {j.name for j in jobs}
        assert {f"monitor:{s}" for s in CFG.trading_slots()} <= names and "combined" in names
        assert {f"monitor_lab:{s}" for s in CFG.lab_slots()} <= names
    labs_planned = {j.slot for j in jobs if j.kind in ("daylab_am", "daylab_pm", "monitor_lab")}
    assert labs_planned == set(CFG.lab_slots()), \
        "every day-trade lab needs fallback coverage (slot7 had none before 2026-11)"
    for j in jobs:
        assert j.action in ("run", "present", "skip")
        if j.action != "run":
            continue
        lo, hi = j.window
        assert lo <= now < hi, f"{j.name} planned outside its window"
        assert j.slot not in evidenced, f"{j.name} planned although GitHub already ran it"
        if j.keys and j.kind != "monitor_lab":     # the lab monitor runs keyless to write "not_configured"
            assert all(env.get(k) for k in j.keys), f"{j.name} planned without its keys"
        if j.slot:
            since = CFG.slots[j.slot].since
            assert since is None or MON >= since


@given(st.dictionaries(st.one_of(st.sampled_from(ALL_ENV + ["FRED_API_KEY", "GH_TOKEN", "AWS_SECRET_ACCESS_KEY",
                                                            "TRADING_MODE", "LIVE_TRADING_APPROVED",
                                                            "ALPHA_BOT_KILL_SWITCH", "PAPER_STRATEGY"]),
                                 st.text("ABCDEFGHIJKLMNOPQRSTUVWXYZ_", min_size=1, max_size=12)),
                       st.text(min_size=1, max_size=6)),
       st.one_of(st.none(), st.sampled_from([(s.key_env, s.secret_env) for s in CFG.slots.values()])),
       st.booleans())
def test_child_env_is_an_allow_list(env, keys, ks):
    paths = fb.Paths(home=Path("/h"), python=Path("/py"), log_file=Path("/l"), env_file=Path("/e"))
    out = fb.job_env(paths, env, keys, kill_switch=ks)
    allowed = SAFE | set(keys or ())
    assert set(out) <= allowed, f"leaked {set(out) - allowed}"
    assert out["TRADING_MODE"] == "paper" and "LIVE_TRADING_APPROVED" not in out
    for k in keys or ():
        assert out[k] == env.get(k, "")
    assert ("ALPHA_BOT_KILL_SWITCH" in out) == ks


def test_evidence_ignores_dry_run_and_monitor_state_and_corrupt_files(tmp_path):
    s1 = CFG.slot("slot1")
    _write(tmp_path / "state/slot1/x.dry-run.json", json.dumps({"last_completed": str(MON)}))
    _write(tmp_path / "state/slot1/monitor.json", json.dumps({"last_completed": str(MON)}))
    _write(tmp_path / "state/slot1/broken.json", "{")
    _write(tmp_path / "state/slot1/list.json", "[1, 2]")
    assert fb.paper_ran(tmp_path, s1, MON) is None
    _write(tmp_path / "state/slot1/spy.json", json.dumps({"last_completed": str(MON)}))
    assert "last_completed" in fb.paper_ran(tmp_path, s1, MON)
    lab = CFG.slot("slot4")
    _write(tmp_path / "reports/slot4/runs.log", f"{MON}T15:41:00-05:00 execute phase=auto entry=-\n")
    assert fb.daylab_afternoon_ran(tmp_path, lab, MON) is None      # "entry=-" means no entry decision
    _write(tmp_path / "state/virtual/a.json", "{")
    assert fb.virtual_ran(tmp_path, ["a"], FRI) is None             # unreadable ledger = behind
