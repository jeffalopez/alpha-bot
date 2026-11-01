"""Property tests for the monitor's self-heal lifecycle (`monitor/tiers.py`, `monitor/flags.py`).

Invariants over any sequence of monitor days (findings, evaluated checks, same-day re-runs):
- an open alert's tier never goes down; it has to clear first;
- an alert resolves only after CLEAR_AFTER[tier] consecutive *evaluated* clean days since its last failure
  (HALT_SAFE: 2), and a check that wasn't evaluated never counts as clean;
- re-running the monitor on the same day with the same inputs changes nothing;
- after `sync_flags`, the HALT_SAFE / DEGRADE files exist iff an open alert of that tier exists, and the
  engine's `read_hold` reports the strongest one.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.monitor.flags import DEGRADE_FILE, HALT_FILE, read_hold
from alpha_bot.monitor.tiers import (
    CLEAR_AFTER,
    DEGRADE,
    HALT_SAFE,
    LOG,
    RANK,
    Finding,
    apply_findings,
    new_monitor_state,
    overall_tier,
    sync_flags,
)

CHECKS = ["missed_run", "run_error", "safeguard_abort", "custom_check"]
day_events = st.lists(
    st.tuples(st.dictionaries(st.sampled_from(CHECKS), st.sampled_from([LOG, DEGRADE, HALT_SAFE]), max_size=3),
              st.sets(st.sampled_from(CHECKS)),       # evaluated (passing) checks
              st.booleans()),                         # monitor re-run the same day
    min_size=1, max_size=15)


def _run(days, state_dir=None):
    m = new_monitor_state()
    d0 = date(2026, 1, 5)
    trace = []
    for i, (fails, evaluated, rerun) in enumerate(days):
        d = d0 + timedelta(days=i)
        findings = [Finding(c, t, f"{c} failed") for c, t in fails.items()]
        ev = set(evaluated) | set(fails)
        before = {k: dict(v) for k, v in m["alerts"].items()}
        apply_findings(m, findings, ev, d, context={"strategy": "s", "symbols": ""})
        if rerun:
            snap = copy.deepcopy(m)
            apply_findings(m, findings, ev, d, context={"strategy": "s", "symbols": ""})
            assert m == snap, "a same-day monitor re-run changed the alert state"
        trace.append((d, fails, ev, before, copy.deepcopy(m["alerts"])))
        if state_dir is not None:
            sync_flags(state_dir, m["alerts"], d)
            opened = {a["tier"] for a in m["alerts"].values() if a.get("status") == "open"}
            assert (state_dir / HALT_FILE).exists() == (HALT_SAFE in opened)
            assert (state_dir / DEGRADE_FILE).exists() == (DEGRADE in opened)
            hold = read_hold(state_dir)
            expect = HALT_SAFE if HALT_SAFE in opened else DEGRADE if DEGRADE in opened else None
            assert (hold or {}).get("tier") == expect
        # resolved alerts are archived by write_alert_files in production; mimic that
        for k in [k for k, a in m["alerts"].items() if a.get("status") == "resolved"]:
            del m["alerts"][k]
    return trace


@given(day_events)
def test_open_alert_tier_never_downgrades(days):
    for _d, _fails, _ev, before, after in _run(days):
        for k, a in after.items():
            b = before.get(k)
            if b and b.get("status") == "open" and a.get("status") in ("open", "resolved"):
                assert RANK[a["tier"]] >= RANK[b["tier"]]


@given(day_events)
def test_resolves_only_after_enough_consecutive_evaluated_clean_days(days):
    trace = _run(days)
    for i, (_d, _fails, _ev, _before, after) in enumerate(trace):
        for k, a in after.items():
            if a.get("status") != "resolved":
                continue
            need = CLEAR_AFTER[a["tier"]]
            # walk back: the last `need` monitor days must have evaluated k cleanly, the one before failed it
            clean = 0
            for _d2, fails2, ev2, _b2, _a2 in reversed(trace[:i + 1]):
                if k in fails2:
                    break
                if k in ev2:
                    clean += 1
            assert clean >= need, f"{k} ({a['tier']}) resolved after {clean} clean day(s), needs {need}"


@given(day_events)
def test_unevaluated_days_never_count_as_clean(days):
    for _d, fails, ev, before, after in _run(days):
        for k, b in before.items():
            if b.get("status") == "open" and k not in ev and k not in fails:
                assert after[k]["clean_checks"] == b["clean_checks"]
                assert after[k]["status"] == "open"


@given(day_events)
def test_flag_files_follow_open_alerts(tmp_path_factory, days):
    _run(days, state_dir=tmp_path_factory.mktemp("flags"))


@given(st.dictionaries(st.sampled_from(CHECKS), st.fixed_dictionaries(
    {"status": st.sampled_from(["open", "resolved"]), "tier": st.sampled_from([LOG, DEGRADE, HALT_SAFE])})))
def test_overall_tier_is_the_worst_open(alerts):
    opened = [a["tier"] for a in alerts.values() if a["status"] == "open"]
    assert overall_tier(alerts) == (max(opened, key=RANK.get) if opened else "OK")
