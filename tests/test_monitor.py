"""Offline tests for monitor/: tier lifecycle, heartbeat, engine hold/resume hooks, drift, digest."""
from __future__ import annotations

import json
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.core.types import Account, Position
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import LiveConfig
from alpha_bot.monitor import drift
from alpha_bot.monitor.digest import render_weekly, spy_levels
from alpha_bot.monitor.flags import HALT_FILE, RESYNC_FILE, read_hold, request_resync, write_flag
from alpha_bot.monitor.heartbeat import cancel_stale_own_orders, equity_findings, heartbeat_findings
from alpha_bot.monitor.records import classify, load_records, retry, sessions
from alpha_bot.monitor.run import MonitorConfig, run_monitor
from alpha_bot.monitor.tiers import (
    DEGRADE,
    HALT_SAFE,
    LOG,
    Finding,
    apply_findings,
    new_monitor_state,
    overall_tier,
    sync_flags,
    write_alert_files,
)
from alpha_bot.monitor.verdict import CHECK as NOT_TRADED

NY = ZoneInfo("America/New_York")
CTX = {"strategy": "spy_voltarget", "symbols": "--symbols SPY,BIL"}


# ====================================================================== tiers
def test_halt_safe_needs_two_clean_checks_and_flags_follow(tmp_path):
    ms = new_monitor_state()
    sd = tmp_path / "state" / "paper"
    tr = apply_findings(ms, [Finding("missed_run", HALT_SAFE, "no run")], {"missed_run"}, date(2026, 11, 3),
                        context=CTX)
    assert tr[0]["action"] == "open" and overall_tier(ms["alerts"]) == HALT_SAFE
    sync_flags(sd, ms["alerts"], date(2026, 11, 3))
    assert read_hold(sd)["tier"] == HALT_SAFE and read_hold(sd)["alerts"] == ["missed_run"]
    # same day again: no double counting
    apply_findings(ms, [], {"missed_run"}, date(2026, 11, 3), context=CTX)
    assert ms["alerts"]["missed_run"]["clean_checks"] == 0
    # not evaluated (e.g. holiday): neither fails nor clears
    apply_findings(ms, [], set(), date(2026, 11, 4), context=CTX)
    assert ms["alerts"]["missed_run"]["clean_checks"] == 0
    apply_findings(ms, [], {"missed_run"}, date(2026, 11, 5), context=CTX)
    assert ms["alerts"]["missed_run"]["status"] == "open" and ms["alerts"]["missed_run"]["clean_checks"] == 1
    tr = apply_findings(ms, [], {"missed_run"}, date(2026, 11, 6), context=CTX)
    assert tr[0]["action"] == "resolve" and overall_tier(ms["alerts"]) == "OK"
    acts = sync_flags(sd, ms["alerts"], date(2026, 11, 6))
    assert acts == [{"action": "clear_HALT_SAFE", "detail": "trigger cleared; trading resumes next run"}]
    assert read_hold(sd) is None
    write_alert_files(tmp_path, ms["alerts"])
    assert (tmp_path / "alerts" / "resolved" / "missed_run-2026-11-06.json").exists()
    assert not list((tmp_path / "alerts" / "open").glob("*.json")) and ms["alerts"] == {}


def test_failure_resets_clean_count_escalates_never_downgrades():
    ms = new_monitor_state()
    d = [date(2026, 11, x) for x in (2, 3, 4, 5)]
    apply_findings(ms, [Finding("run_error", LOG, "1")], {"run_error"}, d[0], context=CTX)
    tr = apply_findings(ms, [Finding("run_error", DEGRADE, "2")], {"run_error"}, d[1], context=CTX)
    assert tr[0]["action"] == "escalate" and ms["alerts"]["run_error"]["tier"] == DEGRADE
    apply_findings(ms, [Finding("run_error", LOG, "3")], {"run_error"}, d[2], context=CTX)
    a = ms["alerts"]["run_error"]
    assert a["tier"] == DEGRADE and a["consecutive"] == 3 and a["occurrences"] == 3
    apply_findings(ms, [], {"run_error"}, d[3], context=CTX)
    assert ms["alerts"]["run_error"]["status"] == "resolved"      # DEGRADE clears after 1 clean check


def test_alert_file_is_diagnosable(tmp_path):
    ms = new_monitor_state()
    ev = {"run_ids": ["123"], "runs_log": ["2026-11-03T08:51:00-05:00 spy_voltarget execute error: boom run=123"]}
    apply_findings(ms, [Finding("run_error", LOG, "session crashed", ev, ["retried"])], {"run_error"},
                   date(2026, 11, 3), context=CTX)
    write_alert_files(tmp_path, ms["alerts"])
    a = json.loads((tmp_path / "alerts" / "open" / "run_error.json").read_text())
    for k in ("id", "tier", "check", "first_seen", "last_seen", "consecutive", "occurrences", "evidence",
              "suggested_cause", "reproduce", "clear_after", "title", "self_heal"):
        assert k in a, k
    assert a["evidence"]["run_ids"] == ["123"]
    assert "--strategy spy_voltarget --symbols SPY,BIL --dry-run" in a["reproduce"]


# ====================================================================== records / heartbeat
def _root(tmp_path: Path, reports: dict[str, dict], runs: list[str], state: dict | None = None) -> Path:
    rd = tmp_path / "reports" / "paper"
    rd.mkdir(parents=True)
    for k, r in reports.items():
        (rd / f"{k}.json").write_text(json.dumps({"mode": "execute", "strategy": "spy_voltarget", "fill_date": k,
                                                  **r}))
    (rd / "runs.log").write_text("".join(x + "\n" for x in runs))
    sd = tmp_path / "state" / "paper"
    sd.mkdir(parents=True)
    if state is not None:
        (sd / "spy_voltarget.json").write_text(json.dumps(state))
    return tmp_path


def _line(d: str, status: str, detail: str, hh: str = "08:51", run: str | None = "77") -> str:
    return f"{d}T{hh}:00-05:00 spy_voltarget execute {status}: {detail}" + (f" run={run}" if run else "")


def test_classify_and_streak_tiers(tmp_path):
    reports = {"2026-11-02": {"status": "ok"}, "2026-11-03": {"status": "aborted", "checks": [
        {"name": "stale_data", "ok": False, "action": "abort", "detail": "old", "symbol": "SPY"}]},
        "2026-11-04": {"status": "aborted"}, "2026-11-05": {"status": "aborted"},
        "2026-11-09": {"status": "halted"}, "2026-11-10": {"status": "halted"}}
    runs = [_line("2026-11-06", "noop", "08:50 ET is outside the OPG submission window [06:00, 09:25)", "09:50")]
    root = _root(tmp_path, reports, runs)
    rec = load_records(root, "spy_voltarget")
    days, _ = sessions(date(2026, 11, 2), date(2026, 11, 12))
    assert classify(rec, date(2026, 11, 6))[0] == "late"
    assert classify(rec, date(2026, 11, 11))[0] == "missing"
    tiers = {}
    for d in (date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 9),
              date(2026, 11, 10), date(2026, 11, 11)):
        f, _, _ = heartbeat_findings(rec, days, d, None)
        # every one of these sessions placed no order: each also carries the one LOG verdict (monitor/verdict.py)
        assert [(x.check, x.tier) for x in f][-1] == (NOT_TRADED, LOG)
        tiers[d.day] = [(x.check, x.tier) for x in f if x.check != NOT_TRADED]
    assert tiers[3] == [("safeguard_abort", LOG)] and tiers[4] == [("safeguard_abort", LOG)]
    assert tiers[5] == [("safeguard_abort", HALT_SAFE)]          # 3 sessions in a row
    assert tiers[6] == [("late_run", LOG)]
    assert tiers[9] == [("reconciliation_halt", LOG)] and tiers[10] == [("reconciliation_halt", HALT_SAFE)]
    assert tiers[11] == [("missed_run", LOG)]                    # LOG since 2026-12-20: never a hold


def test_holiday_and_not_started_expect_nothing(tmp_path, world):  # noqa: F811
    root = _root(tmp_path, {}, [])
    rec = load_records(root, "spy_voltarget")
    b = FakeBroker(holidays={date(2026, 11, 26)})
    days, src = sessions(date(2026, 11, 20), date(2026, 11, 27), b)
    assert src == "broker" and date(2026, 11, 26) not in days
    f, ev, info = heartbeat_findings(rec, days, date(2026, 11, 25), None)
    assert f == [] and ev == set() and info["classification"] == "not_started"
    f, _, _ = heartbeat_findings(rec, days, date(2026, 11, 25), date(2026, 11, 2))
    assert [x.check for x in f] == ["missed_run", NOT_TRADED]
    # fallback calendar knows Thanksgiving too
    days2, src2 = sessions(date(2026, 11, 20), date(2026, 11, 27), None)
    assert src2 == "fallback" and date(2026, 11, 26) not in days2


def test_retry_backoff_then_success():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise BrokerError("503", 503)
        return "ok"

    logs: list[str] = []
    assert retry(flaky, attempts=3, wait_s=0.0, log=logs.append) == "ok" and len(logs) == 2
    with pytest.raises(BrokerError):
        retry(lambda: (_ for _ in ()).throw(BrokerError("down")), attempts=2, wait_s=0.0)


def test_cancel_only_own_open_orders_after_close():
    from alpha_bot.core.types import OrderRequest, Side
    b = FakeBroker(cash=10_000, prices={"SPY": 500.0}, now=datetime(2026, 11, 2, 9, 0, tzinfo=NY))
    b.submit_order(OrderRequest("SPY", 1, Side.BUY, "day", "ab-20261102-abc-SPY-bw"))
    b.submit_order(OrderRequest("SPY", 1, Side.BUY, "day", "manual-1"))
    b.now = datetime(2026, 11, 2, 17, 0, tzinfo=NY)
    logs: list[str] = []
    done = cancel_stale_own_orders(b, logs.append, wait_s=0.0)
    assert [d["client_order_id"] for d in done] == ["ab-20261102-abc-SPY-bw"]
    st = {o["client_order_id"]: o["status"] for o in b.orders.values()}
    assert st == {"ab-20261102-abc-SPY-bw": "canceled", "manual-1": "accepted"}
    b.now = datetime(2026, 11, 3, 11, 0, tzinfo=NY)               # market open: never cancel
    assert cancel_stale_own_orders(b, logs.append, wait_s=0.0) == []


def test_never_cancels_pre_open_auction_orders():
    from alpha_bot.core.types import OrderRequest, Side
    b = FakeBroker(cash=10_000, prices={"SPY": 500.0}, now=datetime(2026, 11, 2, 8, 50, tzinfo=NY))
    b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "ab-20261102-abc-SPY-bw"))
    logs: list[str] = []
    assert cancel_stale_own_orders(b, logs.append, wait_s=0.0) == []       # 08:50 on a session day
    assert {o["status"] for o in b.orders.values()} == {"accepted"}
    b.now = datetime(2026, 11, 2, 16, 30, tzinfo=NY)                       # after the close: cancel
    assert len(cancel_stale_own_orders(b, logs.append, wait_s=0.0)) == 1


def test_equity_sanity():
    pos = {"SPY": Position("SPY", 100, 50_000.0)}
    assert equity_findings(Account(100_000, 50_000, 50_000, 99_500), pos, {"SPY": 0.01}) == []
    f = equity_findings(Account(100_000, 50_000, 50_000, 90_000), pos, {"SPY": 0.01})
    assert f and f[0].tier == HALT_SAFE and "holdings explain" in f[0].detail
    assert equity_findings(Account(float("nan"), 0, 0, 1), {}, None)[0].tier == HALT_SAFE
    assert "cash" in equity_findings(Account(100_000, -500, 0, 100_000), {}, None)[0].detail
    assert equity_findings(Account(80_000, 0, 0, 100_000), {}, None)[0].tier == HALT_SAFE   # −20%, no returns


# ====================================================================== engine hooks
class RootSim(Sim):
    """Sim with the paper-reports layout (state/paper, reports/paper) under tmp."""

    def cfg(self, execute=True, **kw):
        return LiveConfig(strategy=self.strategy, params=self.params, execute=execute,
                          state_dir=self.tmp / "state" / "paper", report_dir=self.tmp / "reports" / "paper",
                          retry_wait_s=0.0, **{**self.cfg_kw, **kw})

    def state(self) -> dict:
        return json.loads((self.tmp / "state" / "paper" / f"{self.strategy}.json").read_text())


def test_halt_safe_flag_holds_then_resume_catches_up(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sd = tmp_path / "state" / "paper"
    sim.run(date(2026, 10, 30))
    sim.trade_day(date(2026, 10, 30))
    write_flag(sd, HALT_FILE, {"alerts": ["missed_run"]})
    n = len(sim.broker.submitted)
    rep = sim.run(date(2026, 11, 2))                               # rebalance day, but held
    assert rep["status"] == "held" and "HALT_SAFE" in rep["reason"] and len(sim.broker.submitted) == n
    assert rep["orders"] and all("not submitted (monitor HALT_SAFE)" in o["status"] for o in rep["orders"])
    assert any(c["name"] == "reconciliation" and c["ok"] for c in rep["checks"])   # checks still ran
    assert sim.state()["held"]["skipped_reason"] == "rebalance_day"
    sim.trade_day(date(2026, 11, 2))
    (sd / HALT_FILE).unlink()
    rep = sim.run(date(2026, 11, 3))
    assert rep["trade_reason"] == "resume" and rep["status"] == "ok"
    assert {(o["symbol"], o["side"]) for o in rep["orders"]} >= {("AAA", "buy"), ("BBB", "sell")}
    assert "held" not in sim.state()


def test_resync_flag_is_consumed_by_next_run(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sd = tmp_path / "state" / "paper"
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20))
    request_resync(sd, "missed_run", "2026-10-21")
    rep = sim.run(date(2026, 10, 22))
    assert rep["trade_reason"] == "resume" and rep["status"] == "ok"
    assert not (sd / RESYNC_FILE).exists() and "monitor RESYNC flag consumed" in rep["notes"]
    rep = sim.run(date(2026, 10, 23))
    assert rep["trade_reason"] is None


def test_dry_run_never_consumes_resync(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sd = tmp_path / "state" / "paper"
    request_resync(sd, "missed_run", "2026-10-21")
    sim.run(date(2026, 10, 22), execute=False)
    assert (sd / RESYNC_FILE).exists()


# ====================================================================== end-to-end monitor
@pytest.fixture(autouse=True)
def _engine_wall_clock_before_the_test_sessions(monkeypatch):
    """runs.log lines carry the real wall-clock time; on a real date that equals a test session (2026-11-03) the
    monitor read the sim's own lines as that session's late runs (found 2026-11-03). Pin it to a fixed past day."""
    from alpha_bot.execution import live as live_mod

    class _Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            t = datetime(2026, 10, 1, 12, 0, tzinfo=ZoneInfo("America/New_York"))
            return t.astimezone(tz) if tz else t.replace(tzinfo=None)

    monkeypatch.setattr(live_mod, "datetime", _Fixed)


def _monitor(sim, root, d: date, **kw):
    sim.broker.now = datetime.combine(d, time(17, 0), NY)
    cfg = MonitorConfig(root=root, strategy=sim.strategy, symbols="SPY", today=d, wait_s=0.0, run_id="m1", **kw)
    return run_monitor(cfg, sim.broker, None)


def test_missed_run_is_logged_caught_up_next_run_and_in_the_weekly_digest(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    out = _monitor(sim, tmp_path, date(2026, 11, 2), tests_rc=0, dryrun_rc=0)
    assert out["health"]["health"] == "green", out["findings"]
    assert json.loads((tmp_path / "health.json").read_text())["last_successful_run"]["session"] == "2026-11-02"
    tb = out["health"]["today_broker"]        # display-only after-close broker view
    assert tb["equity"] > 0 and tb["last_equity"] > 0 and set(tb) == {"equity", "last_equity", "cash", "orders",
                                                                      "day_returns"}
    assert tb["orders"] and all(o["status"] == "filled" and o["filled_qty"] == o["qty"] for o in tb["orders"])
    # Nov 3: the paper run never happened
    sim.broker.set_close(sim.close_of(date(2026, 11, 3)))
    out = _monitor(sim, tmp_path, date(2026, 11, 3))
    # LOG since 2026-12-20 (was HALT_SAFE, which held Wednesday and Thursday too: one missed day cost three)
    assert out["health"]["health"] != "red" and "missed_run" in out["health"]["open_alerts"]
    assert not (sd / HALT_FILE).exists() and (sd / RESYNC_FILE).exists()
    alert = json.loads((tmp_path / "alerts" / "open" / "missed_run.json").read_text())
    assert alert["tier"] == LOG and "gh run list" in alert["reproduce"]
    log = (tmp_path / "reports" / "monitor" / "selfheal.log").read_text()
    assert "set_RESYNC" in log and "set_HALT_SAFE" not in log and "run=m1" in log
    # Nov 4: the very next run trades (no hold) and consumes the RESYNC; the alert clears by itself
    rep = sim.run(date(2026, 11, 4))
    assert rep["status"] == "ok" and not (sd / RESYNC_FILE).exists()
    sim.trade_day(date(2026, 11, 4))
    out = _monitor(sim, tmp_path, date(2026, 11, 4))
    assert "missed_run" not in out["health"]["open_alerts"]
    for d in (date(2026, 11, 5), date(2026, 11, 6)):
        assert sim.run(d)["status"] == "ok"
        sim.trade_day(d)
    out = _monitor(sim, tmp_path, date(2026, 11, 6), tests_rc=0, dryrun_rc=0)
    wk = (tmp_path / "reports" / "weekly" / "2026-11-06.md").read_text()
    assert wk.startswith("# Weekly bot report 2026-11-06")
    # the missed Tuesday costs one session, and the digest says so in plain words (monitor/verdict.py)
    assert "could trade on 4 of 5 trading days" in wk and "S&P 500" in wk
    assert "**Tue Nov 03**: it could not trade: no run at all" in wk
    assert "**Wed Nov 04**" not in wk and "HALT_SAFE" not in wk


def test_selftest_dryrun_failure_degrades_until_it_passes(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    logf = tmp_path / "dry.log"
    logf.write_text("Traceback ...\nBrokerError: 401 unauthorized\n")
    out = _monitor(sim, tmp_path, date(2026, 11, 2), tests_rc=0, dryrun_rc=1, dryrun_log=logf)
    assert out["health"]["tier"] == DEGRADE and read_hold(sd)["tier"] == DEGRADE
    a = json.loads((tmp_path / "alerts" / "open" / "selftest_dryrun.json").read_text())
    assert "401 unauthorized" in "\n".join(a["evidence"]["log_excerpt"])
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "held"
    sim.trade_day(date(2026, 11, 3))
    out = _monitor(sim, tmp_path, date(2026, 11, 3), tests_rc=0, dryrun_rc=0)
    # the hold is gone; the day it cost is said plainly (LOG, yellow) and sets no hold of its own
    assert read_hold(sd) is None and out["health"]["open_alerts"] == [NOT_TRADED], out["findings"]
    assert out["health"]["health"] == "yellow" and out["health"]["tier"] == LOG
    v = out["health"]["today"]["heartbeat"]["trade_verdict"]
    assert v["why"] == "held" and v["held_by"]["alerts"] == ["selftest_dryrun"]


def test_same_day_rerun_with_passing_selftest_clears_degrade(world, tmp_path):  # noqa: F811
    """2026-11-01: a monitor run whose pytest failed set DEGRADE on every slot; the fix was on main the same
    day, but a re-run that day could not clear it (``last_eval`` == today), so the next morning's first
    execute runs would all have been held. A self-test re-run is fresh evidence: it clears the same day."""
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    sun = date(2026, 11, 1)                           # a non-session day, as on 2026-11-01
    out = _monitor(sim, tmp_path, sun, tests_rc=1, dryrun_rc=0)
    assert read_hold(sd)["tier"] == DEGRADE and "selftest_tests" in out["health"]["open_alerts"]
    out = _monitor(sim, tmp_path, sun, tests_rc=0, dryrun_rc=0)
    assert read_hold(sd) is None, out["findings"]
    assert "selftest_tests" not in out["health"]["open_alerts"]
    # non-selftest alerts keep the once-per-day rule (no double-counted clean checks)
    ms = new_monitor_state()
    apply_findings(ms, [Finding("missed_run", HALT_SAFE, "x")], {"missed_run"}, date(2026, 11, 3), context=CTX)
    apply_findings(ms, [], {"missed_run"}, date(2026, 11, 4), context=CTX)
    apply_findings(ms, [], {"missed_run"}, date(2026, 11, 4), context=CTX)
    assert ms["alerts"]["missed_run"]["status"] == "open" and ms["alerts"]["missed_run"]["clean_checks"] == 1


def test_broker_down_is_log_only(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    sim.broker.fail = {"get_account": [BrokerError("down")] * 5}
    out = _monitor(sim, tmp_path, date(2026, 11, 2))
    assert [(f.check, f.tier) for f in out["findings"]] == [("broker_unreachable", LOG)]
    assert read_hold(tmp_path / "state" / "paper") is None


def test_monitor_dry_run_writes_nothing(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    out = _monitor(sim, tmp_path, date(2026, 11, 3), write=False, weekly="force")
    assert "missed_run" in out["health"]["open_alerts"] and out["weekly"]
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before


# ====================================================================== drift
def test_ks_and_psi():
    rng = np.random.default_rng(0)
    a, b = rng.normal(0, 1, 500), rng.normal(0, 1, 500)
    d, p = drift.ks_2samp(a, b)
    assert p > 0.05 and d < 0.1
    d2, p2 = drift.ks_2samp(a, rng.normal(1, 1, 500))
    assert p2 < 1e-6 and d2 > 0.3
    assert drift.psi(a, b) < 0.1 and drift.psi(a, rng.normal(1.5, 1, 500)) > 0.25
    f, vals = drift.score_input_drift({"gp": list(a)}, {"gp": list(rng.normal(2, 1, 300))})
    assert f and f[0].check == "score_input_drift" and vals["gp"] > 0.25


def _rep(k, gap=None, positions=None, plan=None, orders=None, account=None):
    r = {"status": "ok", "decision_date": k, "performance": {"tracking": {"cumulative_gap": gap, "days": 5,
                                                                          "te_annualized": 0.005}}}
    if positions is not None:
        r["positions"] = positions
        r["account"] = account or {"equity": 100_000, "cash": 1_000}
    if plan:
        r["plan"] = plan
    r["orders"] = orders or []
    return r


def test_tracking_break_fill_slippage_turnover_and_weights(tmp_path):
    state = {"strategy": "spy_voltarget", "params": {}, "last_target": {"weights": {"SPY": 0.6, "BIL": 0.4}},
             "shadow_fills": [{"fill_date": "2026-11-02", "symbol": "SPY", "side": "buy", "qty": 100,
                               "slippage_bps": 80.0, "notional": 50_000.0}],
             "equity_log": {}}
    reports = {"2026-11-02": _rep("2026-11-02", 0.0, plan={"turnover": 0.99, "equity_used": 100_000}),
               "2026-11-03": _rep("2026-11-03", 0.004), "2026-11-04": _rep("2026-11-04", 0.031,
               positions={"SPY": {"weight": 0.85, "value": 85_000}, "BIL": {"weight": 0.14, "value": 14_000}})}
    root = _root(tmp_path, reports, [], state)
    f, ev, m = drift.compute(load_records(root, "spy_voltarget"))
    got = {x.check: x.tier for x in f}
    assert got["tracking_break"] == HALT_SAFE and got["tracking_gap"] == LOG
    assert got["fill_slippage"] == LOG and got["turnover_mismatch"] == LOG    # 50% traded vs 99% planned
    assert got["weight_drift"] == LOG and "cash_drag" not in got              # SPY +25 pts > 15 pt limit
    assert m["holdings"]["drift_limit"] == pytest.approx(0.15)
    assert {"tracking_break", "fill_slippage", "weight_drift"} <= ev


def test_model_vol_and_exposure_reference(tmp_path):
    rng = np.random.default_rng(1)
    eq = 100_000 * np.cumprod(1 + rng.normal(0, 0.03, 30))       # ~48% annualized vs 16% target
    days, _ = sessions(date(2026, 9, 1), date(2026, 11, 30))
    log = {str(d): float(v) for d, v in zip(days, eq, strict=False)}
    state = {"strategy": "spy_voltarget", "params": {}, "equity_log": log}
    reports = {str(d): _rep(str(d), positions={"SPY": {"weight": 0.2, "value": 0}}) for d in days[:45]}
    root = _root(tmp_path, reports, [], state)
    f, ev, m = drift.compute(load_records(root, "spy_voltarget"))
    got = {x.check: x.tier for x in f}
    assert got["model_vol"] == LOG and m["model_vol"]["realized"] > 0.24
    assert got["exposure_drift"] == LOG and m["exposure"]["ref_mean"] > 0.7   # DEV B1 is mostly ~1.0
    assert drift.load_reference("spy_voltarget")["n"] > 1000


# ====================================================================== digest
def test_weekly_digest_plain_english(tmp_path):
    state = {"strategy": "spy_voltarget", "start": {"session": "2026-10-30", "equity": 100_000.0},
             "equity_log": {"2026-10-30": 100_000.0, "2026-11-02": 100_500.0, "2026-11-05": 101_000.0},
             "shadow_fills": [{"fill_date": "2026-11-02", "symbol": "SPY", "side": "buy", "qty": 126,
                               "slippage_bps": 2.0, "notional": 95_000.0}]}
    reports = {"2026-11-02": {"status": "ok", "trade_reason": "bootstrap", "decision_date": "2026-10-30",
                              "performance": {"spy_return": 0.0},
                              "orders": [{"symbol": "SPY", "side": "buy", "qty": 126, "est_notional": 95_220.0,
                                          "status": "submitted"}]},
               "2026-11-06": {"status": "ok", "decision_date": "2026-11-05", "performance": {"spy_return": 0.012},
                              "orders": []}}
    root = _root(tmp_path, reports, [], state)
    rec = load_records(root, "spy_voltarget")
    days, _ = sessions(date(2026, 10, 26), date(2026, 11, 6))
    health = {"health": "yellow", "open_alerts_detail": [
        {"id": "late_run", "tier": "LOG", "title": "The paper run started outside the 06:00-09:25 ET order window",
         "first_seen": "2026-11-04", "self_heal": ["set_RESYNC: next run catches up"]}],
        "selftest": {"tests_rc": 0, "dryrun_rc": 0}}
    import pandas as pd
    eq = drift.equity_series(rec, "2026-11-06", 101_200.0)
    md = render_weekly(rec, date(2026, 11, 6), days, health=health, equity=eq, spy=spy_levels(rec),
                       holdings={"SPY": 96_000.0, "BIL": 4_000.0}, cash=1_200.0, total_equity=101_200.0,
                       holdings_asof="the close of 2026-11-06 (broker)",
                       metrics={"tracking": {"cumulative_gap": 0.0004, "days": 4},
                                "fills": {"n": 1, "weighted_bps": 2.0}}, resolved=[])
    assert "# Weekly bot report 2026-11-06" in md and "🟡 **YELLOW**" in md
    # SPY is known through 11-05 only, so both rows end there (the bot's 11-06 figure is not set against SPY's 11-05)
    assert "| The bot | +1.00% | +1.00% |" in md and "| S&P 500 (SPY) | +1.20% | +1.20% |" in md
    assert "first day: the bot bought its starting mix" in md and "Bought 126 shares of SPY" in md
    assert "S&P 500 fund (SPY)" in md and "Treasury bills" in md
    assert "0.02% worse than the opening price" in md and "within ±1%" in md
    assert "What the bot already did" in md and "You don't need to do anything" in md
    assert "bps" not in md and "HALT_SAFE" not in md                          # no jargon for Jeff
    assert isinstance(eq, pd.Series)


# ====================================================================== M4: before the close, today isn't evaluable
def test_monitor_before_the_close_never_declares_todays_run_missed(world, tmp_path):  # noqa: F811
    """Pre-flight 2026-11-02 M4: a manual dispatch on a session morning, before the engine's run, used to classify
    today as `missing` → missed_run HALT_SAFE + RESYNC. Before the close today is not evaluable."""
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    mon, tue = date(2026, 11, 2), date(2026, 11, 3)
    sim.run(mon)
    sim.trade_day(mon)
    out = _monitor(sim, tmp_path, mon, tests_rc=0, dryrun_rc=0)
    assert out["health"]["health"] == "green", out["findings"]
    for at in (time(0, 30), time(7, 0), time(12, 0)):      # Tuesday morning / midday, no run yet / market open
        sim.broker.now = datetime.combine(tue, at, NY)
        cfg = MonitorConfig(root=tmp_path, strategy=sim.strategy, symbols="SPY", wait_s=0.0, run_id="m-am")
        out = run_monitor(cfg, sim.broker, None)
        assert out["health"]["today"]["pre_close"] is True and out["health"]["today"]["session"] is False
        assert not any(f.check == "missed_run" for f in out["findings"]), out["findings"]
        assert not (sd / HALT_FILE).exists() and not (sd / RESYNC_FILE).exists()
    rep = sim.run(tue)                                        # the engine runs normally
    assert rep["status"] == "ok"
    sim.trade_day(tue)
    out = _monitor(sim, tmp_path, tue)                        # 17:00: after the close, evaluated as usual
    assert "pre_close" not in out["health"]["today"] and out["health"]["health"] == "green", out["findings"]


def test_monitor_after_the_close_still_catches_a_missed_run(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    mon, tue = date(2026, 11, 2), date(2026, 11, 3)
    sim.run(mon)
    sim.trade_day(mon)
    _monitor(sim, tmp_path, mon, tests_rc=0, dryrun_rc=0)
    sim.broker.set_close(sim.close_of(tue))
    out = _monitor(sim, tmp_path, tue, now=datetime.combine(tue, time(16, 30), NY))
    assert "missed_run" in out["health"]["open_alerts"]
    # an explicit `now` before the close wins over the broker clock (17:00)
    out = _monitor(sim, tmp_path / "x", tue, now=datetime.combine(tue, time(9, 0), NY))
    assert out["health"]["today"].get("pre_close") is True


# ====================================================================== M3: self-test DEGRADE scope and staleness
def test_selftest_failure_outside_the_trading_path_is_log_not_degrade(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    other = ["tests/test_crosscheck.py::test_x", "tests/test_fallback.py::test_y[1]", "tests/test_round7.py::t"]
    out = _monitor(sim, tmp_path, date(2026, 11, 2), tests_rc=1, tests_failed=other, dryrun_rc=0)
    assert read_hold(sd) is None, out["findings"]
    f = {x.check: x.tier for x in out["findings"]}
    assert f.get("selftest_tests_other") == LOG and "selftest_tests" not in f
    assert out["health"]["selftest"]["failed_other"] == other
    # a trading-critical failure (execution/) DEGRADEs, whatever else failed alongside it
    crit = ["tests/test_execution.py::test_z", *other]
    out = _monitor(sim, tmp_path, date(2026, 11, 2), tests_rc=1, tests_failed=crit, dryrun_rc=0)
    assert read_hold(sd)["tier"] == DEGRADE and out["health"]["selftest"]["failed_critical"] == crit[:1]
    # unknown failures (rc != 0, no ids: a crash or collection error) stay DEGRADE
    out = _monitor(sim, tmp_path / "u", date(2026, 11, 2), tests_rc=2, dryrun_rc=0)
    assert any(x.check == "selftest_tests" and x.tier == DEGRADE for x in out["findings"])


def test_selftest_degrade_clears_when_stale_and_the_selftest_was_skipped(world, tmp_path):  # noqa: F811
    """M3: the budget guard skips the self-test (tests_rc/dryrun_rc absent): an open self-test DEGRADE must not
    hold trading indefinitely. It clears once its last failing result is SELFTEST_STALE_SESSIONS sessions old."""
    from alpha_bot.monitor.run import SELFTEST_STALE_SESSIONS

    assert SELFTEST_STALE_SESSIONS == 2
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    days = [date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)]
    sim.run(days[0])
    sim.trade_day(days[0])
    _monitor(sim, tmp_path, days[0], tests_rc=1, tests_failed=["tests/test_execution.py::t"], dryrun_rc=1)
    assert read_hold(sd)["tier"] == DEGRADE
    sim.run(days[1])
    sim.trade_day(days[1])
    out = _monitor(sim, tmp_path, days[1])                    # skipped, 1 session old: still held
    assert read_hold(sd)["tier"] == DEGRADE, out["findings"]
    sim.run(days[2])
    sim.trade_day(days[2])
    out = _monitor(sim, tmp_path, days[2])                    # skipped, 2 sessions old: cleared
    assert read_hold(sd) is None, out["health"]["open_alerts"]
    assert sorted(out["health"]["selftest"]["stale_cleared"]) == ["selftest_dryrun", "selftest_tests"]
    assert "clear_stale_selftest" in (tmp_path / "reports" / "monitor" / "selfheal.log").read_text()


def test_trading_critical_test_set_is_explicit_and_complete():
    """Every test file importing a trading module is classified (critical or reviewed non-critical), and every
    listed file exists, so a renamed or new test can't silently fall out of the DEGRADE set."""
    from alpha_bot.monitor import selftest as st

    root = Path(__file__).resolve().parent
    files = {f"tests/{p.relative_to(root).as_posix()}" for p in root.rglob("test_*.py")}
    assert st.TRADING_CRITICAL <= files and st.REVIEWED_NON_CRITICAL <= files
    assert not st.TRADING_CRITICAL & st.REVIEWED_NON_CRITICAL
    touching = {f for f in files if st.TRADING_IMPORT.search((root.parent / f).read_text())}
    assert touching <= st.TRADING_CRITICAL | st.REVIEWED_NON_CRITICAL, sorted(
        touching - st.TRADING_CRITICAL - st.REVIEWED_NON_CRITICAL)
    assert st.is_trading_critical("tests/test_execution.py::test_a[x-1]")
    assert not st.is_trading_critical("tests/test_crosscheck.py::test_b")
    log = "....\nFAILED tests/test_bp_clip.py::test_c - AssertionError\nERROR tests/test_round7.py - ImportError\n"
    assert st.parse_failed(log) == ["tests/test_bp_clip.py::test_c", "tests/test_round7.py"]
    assert st.parse_failed("tests/a.py::x, tests/b.py::y") == ["tests/a.py::x", "tests/b.py::y"]


# ====================================================================== M6: equity sanity accounts for entry timing
def test_equity_sanity_accounts_for_todays_fills_on_a_gap_day():
    """Pre-flight 2026-11-02 M6: bought at today's open after a +4.9% gap and flat from open to close, the
    account made 0% while the close-to-close holding return says +4.6%: a false HALT_SAFE. The session's fills
    (buy at 104.9 vs prior close 100) explain the gap; a genuinely unexplained move still halts."""
    from alpha_bot.monitor.heartbeat import fill_timing

    pos = {"UPRO": Position("UPRO", 900, 900 * 104.9)}
    acct = Account(100_000.0, 100_000.0 - 900 * 104.9, 0.0, 100_000.0)
    rets = {"UPRO": 0.049}
    f = equity_findings(acct, pos, rets)                              # without the fills: the false halt
    assert f and f[0].tier == HALT_SAFE and "holdings explain" in f[0].detail
    orders = [{"symbol": "UPRO", "side": "buy", "filled_qty": 900.0, "filled_avg_price": 104.9, "status": "filled"}]
    t = fill_timing(orders, {"UPRO": 100.0})
    assert t == pytest.approx(900 * (100.0 - 104.9))
    assert equity_findings(acct, pos, rets, timing=t) == []
    # a sell at the open after a gap down is explained the same way (cash at the fill, not the prior close)
    assert fill_timing([{"symbol": "X", "side": "sell", "filled_qty": 10, "filled_avg_price": 95.0}],
                       {"X": 100.0}) == pytest.approx(-50.0)
    # real money missing on the same day still halts: equity 5% below what the holdings and fills explain
    bad = Account(95_000.0, acct.cash - 5_000.0, 0.0, 100_000.0)
    g = equity_findings(bad, pos, rets, timing=t)
    assert g and g[0].tier == HALT_SAFE and g[0].evidence["entry_timing"] == pytest.approx(t)
    # fail safe: a filled order whose prior close or fill price is unknown gives no correction (old behaviour)
    assert fill_timing(orders, {}) is None
    assert fill_timing([{**orders[0], "filled_avg_price": None}], {"UPRO": 100.0}) is None
    assert fill_timing([{**orders[0], "filled_qty": 0.0, "filled_avg_price": None}], {}) == 0.0


def test_monitor_entry_timing_reads_prior_closes_of_filled_symbols():
    import pandas as pd

    from alpha_bot.monitor.run import _entry_timing

    d = date(2026, 11, 2)

    class Data:
        def daily_bars(self, symbols, start, end, adjustment="all"):
            idx = pd.DatetimeIndex([pd.Timestamp(d) - pd.Timedelta(days=3), pd.Timestamp(d)])
            return {s: pd.DataFrame({"close": [100.0, 104.9]}, index=idx) for s in symbols if s != "GONE"}

    orders = [{"symbol": "UPRO", "side": "buy", "filled_qty": 900.0, "filled_avg_price": 104.9},
              {"symbol": "BIL", "side": "sell", "filled_qty": 0.0, "filled_avg_price": None}]
    assert _entry_timing(Data(), orders, d) == pytest.approx(900 * (100.0 - 104.9))
    assert _entry_timing(Data(), [{**orders[0], "symbol": "GONE"}], d) is None     # no bar: no correction
    assert _entry_timing(None, orders, d) is None and _entry_timing(Data(), [], d) == 0.0


def test_weekly_digest_compares_bot_and_spy_over_the_same_days(tmp_path):
    """Maintenance 2026-11-13: the SPY series ends at the last decision date (yesterday) while the bot's equity
    includes today's close, so "ahead/behind the S&P 500" mixed two end dates (slot1: -1.43% shown, -0.61% on the
    same days). The sentence must compare both over the days they share."""
    state = {"strategy": "spy_voltarget", "start": {"session": "2026-10-30", "equity": 100_000.0},
             "equity_log": {"2026-10-30": 100_000.0, "2026-11-02": 100_500.0, "2026-11-05": 101_000.0}}
    reports = {"2026-11-02": {"status": "ok", "decision_date": "2026-10-30", "performance": {"spy_return": 0.0},
                              "orders": []},
               "2026-11-06": {"status": "ok", "decision_date": "2026-11-05", "performance": {"spy_return": 0.012},
                              "orders": []}}
    rec = load_records(_root(tmp_path, reports, [], state), "spy_voltarget")
    days, _ = sessions(date(2026, 10, 26), date(2026, 11, 6))
    eq = drift.equity_series(rec, "2026-11-06", 101_200.0)      # today's close: +1.20%, SPY known through 11-05
    md = render_weekly(rec, date(2026, 11, 6), days, health={"health": "green", "open_alerts_detail": []},
                       equity=eq, spy=spy_levels(rec), holdings=None, cash=None, total_equity=None,
                       holdings_asof="n/a", metrics={}, resolved=[])
    # same days (through 11-05): bot +1.00% vs SPY +1.20% → behind by 0.20%, not "even with" (+1.20% vs +1.20%)
    assert "**behind** the S&P 500 (-0.20% difference over the same days, through 2026-11-05)" in md


def test_a_selftest_that_timed_out_is_no_result_never_a_hold(world, tmp_path):  # noqa: F811
    """2026-12-16..18: the Mac slept through its self-test (exit 124) three evenings in a row; "failed tests
    unknown" put a DEGRADE hold on all 7 slots, on code release.yml had already verified. A timeout is no result:
    LOG only, it opens no hold, and it does not clear a real failure's hold either."""
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    sun = date(2026, 11, 1)
    out = _monitor(sim, tmp_path, sun, tests_rc=124, dryrun_rc=0)
    assert read_hold(sd) is None, out["findings"]
    assert "selftest_tests" not in out["health"]["open_alerts"]
    assert "selftest_incomplete" in out["health"]["open_alerts"]
    assert out["health"]["selftest"]["incomplete"] is True
    out = _monitor(sim, tmp_path, sun, tests_rc=1, dryrun_rc=0)               # a real failure still holds
    assert read_hold(sd)["tier"] == DEGRADE
    out = _monitor(sim, tmp_path, sun, tests_rc=124, dryrun_rc=0)             # a timeout doesn't release it
    assert read_hold(sd)["tier"] == DEGRADE and "selftest_tests" in out["health"]["open_alerts"]
    out = _monitor(sim, tmp_path, sun, tests_rc=0, dryrun_rc=0)               # a finished, passing run does
    assert read_hold(sd) is None and "selftest_incomplete" not in out["health"]["open_alerts"]


def test_fill_slippage_judges_paper_postopen_fills_on_their_fill_time_reference(tmp_path):
    """Paper has no opening auction: a post-open fill (~09:45 ET) 80 bps above the 09:30 open but 1 bp above the
    pass's own quote mid is timing, not execution: no finding; both benchmarks stay in the metrics. A post-open fill
    with no recorded reference is reported, not judged; an opening order is still judged vs the open."""
    from alpha_bot.execution import telemetry as tm

    po = {"fill_date": "2026-11-02", "symbol": "SPY", "side": "buy", "qty": 100, "fill_price": 100.81,
          "slippage_bps": 81.0, "notional": 10_081.0, "pass": "postopen", "client_order_id": "ab-20261102-SPY-bp"}
    state = {"strategy": "spy_voltarget", "params": {}, "equity_log": {}, "shadow_fills": [po]}
    root = _root(tmp_path, {"2026-11-02": _rep("2026-11-02")}, [], state)
    rec = load_records(root, "spy_voltarget")
    f, ev, m = drift.compute(rec)                            # no execution.json: reported, not judged
    assert "fill_slippage" not in {x.check for x in f} and "fill_slippage" in ev
    assert m["fills"]["weighted_bps"] == pytest.approx(81.0) and m["fills"]["n_judged"] == 0
    tm.record_submissions(rec.report_dir, [{"client_order_id": "ab-20261102-SPY-bp", "phase": "postopen",
                                            "symbol": "SPY", "side": "buy", "fill_date": "2026-11-02",
                                            **tm.quote_fields(100.79, 100.81, None, None)}])
    f, ev, m = drift.compute(load_records(root, "spy_voltarget"))
    assert "fill_slippage" not in {x.check for x in f}
    assert m["fills"]["weighted_ref_bps"] == pytest.approx(1.0, abs=0.01) and m["fills"]["weighted_bps"] == 81.0
    assert m["fills"]["last"][0]["ref_slippage_bps"] == pytest.approx(1.0, abs=0.01)
    assert json.loads((root / "state/paper/spy_voltarget.json").read_text()) == state       # state untouched
    # the same fill 60 bps worse than its own reference IS an execution problem
    tm.record_submissions(rec.report_dir, [])
    doc = tm.load(rec.report_dir)
    doc["orders"]["ab-20261102-SPY-bp"].update(tm.quote_fields(100.19, 100.21, None, None))
    tm.save(rec.report_dir, doc)
    f, _, _ = drift.compute(load_records(root, "spy_voltarget"))
    fs = {x.check: x for x in f}
    assert "fill_slippage" in fs and "vs its fill-time reference" in fs["fill_slippage"].detail
    # an opening (auction) fill keeps the official-open benchmark
    am = {**po, "pass": None, "client_order_id": "ab-20261102-SPY-bw"}
    am.pop("pass")
    root2 = _root(tmp_path / "b", {"2026-11-02": _rep("2026-11-02")}, [], {**state, "shadow_fills": [am]})
    f, _, m = drift.compute(load_records(root2, "spy_voltarget"))
    assert "fill_slippage" in {x.check for x in f} and m["fills"]["n_judged"] == 1
