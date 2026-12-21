"""One verdict per slot and session: "could this slot trade today?" (monitor/verdict.py), and the equity-log
back-fill (monitor/equity_log.py). Shapes are the real ones from December 2026 (paper-reports): 12-11 only a
01:12 run outside the window; 12-16..18 runs held by a DEGRADE flag, status ``ok`` or ``held``; 12-18 the day labs'
afternoon and close phases missing; no ``equity_log`` row for 12-10 (no run on 12-11) or 11-30 (12-01 aborted)."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor import equity_log as eqlog
from alpha_bot.monitor import verdict as vd
from alpha_bot.monitor.combined import complete_through, run_combined
from alpha_bot.monitor.heartbeat import heartbeat_findings
from alpha_bot.monitor.records import load_records, sessions
from alpha_bot.monitor.run import MonitorConfig, run_monitor
from alpha_bot.monitor.tiers import LOG

NY = ZoneInfo("America/New_York")
S = "spy_voltarget"
HOLD = {"alerts": ["selftest_tests"], "since": "2026-12-16", "tier": "DEGRADE"}
LATE = "01:12 ET is outside the OPG submission window [06:00, 09:25)"


def _line(d: str, status: str, detail: str, hh: str = "09:12") -> str:
    return f"{d}T{hh}:00-05:00 {S} execute {status}: {detail}"


def _rep(d: str, status: str = "ok", **kw) -> dict:
    return {"mode": "execute", "strategy": S, "fill_date": d, "status": status, "in_window": True,
            "now": f"{d}T09:12:46-05:00", "decision": {"rebalance": "daily", "is_decision_day": False,
                                                       "last_decision": "2026-12-09"},
            "trade_reason": None, "orders": [], "plan": {"turnover": 0.0}, **kw}


def _root(tmp: Path, reports: dict[str, dict], runs: list[str], state: dict | None = None) -> Path:
    rd, sd = tmp / "reports" / "paper", tmp / "state" / "paper"
    rd.mkdir(parents=True)
    sd.mkdir(parents=True)
    for k, r in reports.items():
        (rd / f"{k}.json").write_text(json.dumps(r))
    (rd / "runs.log").write_text("".join(x + "\n" for x in runs))
    if state is not None:
        (sd / f"{S}.json").write_text(json.dumps(state))
    return tmp


def _december(tmp: Path) -> Path:
    """12-10 ok; 12-11 one run at 01:12 (outside the window); 12-14 nothing at all; 12-15 ok; 12-16 a rebalance
    held by the DEGRADE flag (3 orders not sent); 12-17 status ok under the same flag, nothing due."""
    held = [{"symbol": x, "side": "buy", "qty": 1.0, "est_notional": 1000.0,
             "status": "not submitted (monitor DEGRADE)"} for x in ("SPY", "BIL", "IEF")]
    reports = {"2026-12-10": _rep("2026-12-10"), "2026-12-15": _rep("2026-12-15"),
               "2026-12-16": _rep("2026-12-16", "held", monitor_hold=HOLD, trade_reason="rebalance_day",
                                  orders=held, reason="monitor DEGRADE: selftest_tests"),
               "2026-12-17": _rep("2026-12-17", "ok", monitor_hold=HOLD)}
    runs = [_line("2026-12-10", "ok", "fill 2026-12-10, 0 orders, reason=None"),
            _line("2026-12-11", "noop", LATE, "01:12"),
            _line("2026-12-15", "ok", "fill 2026-12-15, 0 orders, reason=None"),
            _line("2026-12-16", "held", "fill 2026-12-16, 3 orders, reason=rebalance_day"),
            _line("2026-12-17", "ok", "fill 2026-12-17, 0 orders, reason=None")]
    return _root(tmp, reports, runs)


def test_verdict_says_why_a_slot_could_not_trade_and_what_was_due(tmp_path):
    rec = load_records(_december(tmp_path), S)
    v = {d: vd.stock_verdict(rec, date(2026, 12, d)) for d in (10, 11, 14, 15, 16, 17)}
    assert v[10]["could_trade"] and v[15]["could_trade"] and v[10]["why"] is None
    assert (v[11]["why"], v[14]["why"], v[16]["why"], v[17]["why"]) == ("late_only", "no_run", "held", "held")
    # held: by which alert, and what the hold cost
    assert v[16]["held_by"] == {"tier": "DEGRADE", "alerts": ["selftest_tests"], "since": "2026-12-16"}
    assert v[16]["due"]["orders_not_sent"] == 3 and v[16]["due"]["notional_not_sent"] == 3000.0
    assert "3 order(s) of about $3,000 were due (rebalance_day) and not sent" in v[16]["detail"]
    # a run that reported "ok" under the hold could not have traded either; it says nothing was due
    assert not v[17]["could_trade"] and v[17]["due"]["summary"].startswith("nothing was due")
    # no report: what was due is unknowable, and says so (with the last report's schedule as a hint)
    assert v[11]["due"]["known"] is False and "unknown" in v[11]["detail"] and "2026-12-10" in v[11]["detail"]
    assert v[14]["due"]["known"] is False and "no run at all" in v[14]["detail"]


def test_heartbeat_raises_session_not_traded_at_log_tier_for_every_reason(tmp_path):
    reports = {"2026-12-15": _rep("2026-12-15", "aborted", checks=[{"name": "turnover", "ok": False,
                                                                    "detail": "turnover 29.9% > limit 25.0%"}]),
               "2026-12-16": _rep("2026-12-16", "ok", monitor_hold=HOLD)}
    root = _root(tmp_path, reports, [_line("2026-12-14", "noop", LATE, "01:12")])
    rec = load_records(root, S)
    days, _ = sessions(date(2026, 12, 1), date(2026, 12, 18))
    got = {}
    for d in (14, 15, 16, 17):
        f, ev, info = heartbeat_findings(rec, days, date(2026, 12, d), date(2026, 12, 1))
        got[d] = {x.check: x for x in f}
        assert vd.CHECK in ev and info["trade_verdict"]["could_trade"] is False
        assert got[d][vd.CHECK].tier == LOG                   # visible, and never a hold
    assert set(got[14]) == {"late_run", vd.CHECK} and got[14][vd.CHECK].evidence["why"] == "late_only"
    assert set(got[15]) == {"safeguard_abort", vd.CHECK} and "turnover 29.9%" in got[15][vd.CHECK].detail
    assert set(got[16]) == {vd.CHECK} and got[16][vd.CHECK].evidence["held_by"]["alerts"] == ["selftest_tests"]
    assert set(got[17]) == {"missed_run", vd.CHECK} and got[17][vd.CHECK].evidence["why"] == "no_run"


def test_a_held_no_op_that_reported_ok_turns_health_yellow_and_sets_no_hold(tmp_path):
    root = _december(tmp_path)
    cfg = dict(root=root, strategy=S, wait_s=0.0, weekly="off", expect_from=date(2026, 12, 10))
    out = run_monitor(MonitorConfig(today=date(2026, 12, 17), now=datetime(2026, 12, 17, 17, 0, tzinfo=NY), **cfg))
    h = out["health"]
    assert h["health"] == "yellow" and h["tier"] == "LOG" and h["open_alerts"] == [vd.CHECK]
    assert h["today"]["heartbeat"]["classification"] == "ok"            # the engine's own word for the day
    assert h["today"]["heartbeat"]["trade_verdict"]["why"] == "held"     # the truth
    sd = root / "state" / "paper"
    assert not (sd / "HALT_SAFE").exists() and not (sd / "DEGRADE").exists()
    assert h["flags"]["halt_safe"] is False and h["flags"]["degrade"] is False
    # the alert clears after one tradable session, so the history is kept apart from it
    assert [(b["session"], b["why"]) for b in h["not_traded_recent"]] == [
        ("2026-12-11", "late_only"), ("2026-12-14", "no_run"), ("2026-12-16", "held"), ("2026-12-17", "held")]
    a = json.loads((root / "alerts" / "open" / f"{vd.CHECK}.json").read_text())
    assert a["evidence"]["why"] == "held" and a["evidence"]["held_by"]["alerts"] == ["selftest_tests"]
    assert "2026-12-17" in a["reproduce"]
    # next session trades: the alert resolves, the record of the missed days stays in health.json
    (root / "reports" / "paper" / "2026-12-18.json").write_text(json.dumps(_rep("2026-12-18")))
    out = run_monitor(MonitorConfig(today=date(2026, 12, 18), now=datetime(2026, 12, 18, 17, 0, tzinfo=NY), **cfg))
    assert out["health"]["health"] == "green" and out["health"]["open_alerts"] == []
    assert len(out["health"]["not_traded_recent"]) == 4
    assert out["health"]["today"]["heartbeat"]["trade_verdict"] == {
        "session": "2026-12-18", "could_trade": True, "why": None, "classification": "ok", "runs": 0}


def test_a_midday_monitor_run_already_says_the_morning_could_not_trade(tmp_path):
    """2026-12-11: the only run was at 01:12. The order window closes at 09:25, so from 10:00 the verdict is known;
    waiting for the after-close run (which did not happen that day) hid it. health.json shows it at once; before
    10:00 nothing is judged."""
    root = _december(tmp_path)
    cfg = dict(root=root, strategy=S, wait_s=0.0, weekly="off", expect_from=date(2026, 12, 10),
               today=date(2026, 12, 11))
    early = run_monitor(MonitorConfig(now=datetime(2026, 12, 11, 9, 40, tzinfo=NY), write=False, **cfg))
    assert early["findings"] == [] and "trade_verdict" not in early["health"]["today"]
    out = run_monitor(MonitorConfig(now=datetime(2026, 12, 11, 11, 57, tzinfo=NY), **cfg))
    h = out["health"]
    assert h["today"]["pre_close"] is True and h["today"]["trade_verdict"]["why"] == "late_only"
    assert h["not_traded_recent"][-1]["session"] == "2026-12-11" and h["not_traded_recent"][-1]["why"] == "late_only"
    # display only before the close: no alert, no flag (the after-close run owns the alert and the self-healing)
    assert h["open_alerts"] == [] and not (root / "state" / "paper" / "RESYNC").exists()


def test_weekly_digest_counts_tradable_days_not_runs(tmp_path):
    root = _december(tmp_path)
    out = run_monitor(MonitorConfig(root=root, strategy=S, wait_s=0.0, weekly="force", write=False,
                                    expect_from=date(2026, 12, 10), today=date(2026, 12, 18),
                                    now=datetime(2026, 12, 18, 17, 0, tzinfo=NY)))
    md = out["weekly"]
    assert "the bot could trade on 1 of 5 trading days this week" in md           # 12-15 only
    assert "**Wed Dec 16**: it could not trade: the bot's own safety pause made the run a no-op" in md
    assert "The offline test suite failed in the monitor's self-test" in md and "DEGRADE" not in md
    assert "**Mon Dec 14**: it could not trade: no run at all" in md


# ---------------------------------------------------------------------- day labs
def _lab_state(sessions_: dict, orders: list[dict], start: str = "2026-11-02") -> dict:
    return {"start": start, "sessions": sessions_, "orders": orders, "equity_log": {}}


def _lab_line(d: str, hh: str, phase: str = "auto", entry: str = "-", status: str = "ok") -> str:
    return f"{d}T{hh}:35-05:00 execute phase={phase} status={status} session={d} orders=1 entry={entry} exit=-"


DEC = {"decision": {"sleeves": {"l2_qqq": {"signal": True}}}, "sizing": {"qty": {"l2_qqq": 41}}}
ENTRY = {"kind": "entry", "sleeve": "l2_qqq", "session": "2026-12-17", "submitted": True, "status": "filled"}
MORNING = [_lab_line("2026-12-17", "09:12", entry="before_window"), _lab_line("2026-12-17", "10:00", "repair")]


def test_lab_verdict_names_the_missed_phase():
    d = date(2026, 12, 17)
    pm = [_lab_line("2026-12-17", "15:40", entry="decided_late_pending"), _lab_line("2026-12-17", "15:53", entry="ok")]
    full = vd.lab_verdict(_lab_state({"2026-12-17": DEC}, [ENTRY]), "\n".join(MORNING + pm), d)
    assert full["could_trade"] and full["phases"] == {"morning": True, "afternoon": True, "close": True}
    # 2026-12-18 on slots 4 and 7: the morning and repair runs only
    v = vd.lab_verdict(_lab_state({}, []), "\n".join(MORNING), d)
    assert (v["could_trade"], v["why"], v["missed"]) == (False, "afternoon_missed", ["afternoon"])
    assert "the afternoon decision never ran" in v["detail"] and v["due"]["known"] is False
    # decided at 15:40, the 15:50 close phase never came: nothing was bought
    v = vd.lab_verdict(_lab_state({"2026-12-17": DEC}, []), "\n".join(MORNING + pm[:1]), d)
    assert (v["why"], v["missed"]) == ("close_missed", ["close"]) and "l2_qqq x41" in v["due"]["summary"]
    # no morning run: the sells at the open were missed too
    v = vd.lab_verdict(_lab_state({}, []), _lab_line("2026-12-17", "10:00", "repair", status="error"), d)
    assert v["missed"] == ["morning", "afternoon"] and v["why"] == "morning_missed"
    assert vd.lab_verdict(_lab_state({}, []), "", d)["why"] == "no_run"
    # a refusal the lab recorded (still holding last night's lot) is a session without entries, by its own name
    v = vd.lab_verdict(_lab_state({"2026-12-17": {"blocked": ["not_flat"]}}, []), "\n".join(MORNING), d)
    assert (v["could_trade"], v["why"], v["missed"]) == (False, "entries_blocked", []) and "not_flat" in v["detail"]
    # an early close (13:00) has no afternoon or close phase by design
    v = vd.lab_verdict(_lab_state({}, []), _lab_line("2026-11-27", "08:06", entry="early_close"), date(2026, 11, 27))
    assert v["could_trade"] and v["phases"] == {"morning": True, "afternoon": None, "close": None}
    # a signal-free afternoon (nothing to buy) needs no close phase
    quiet = {"decision": {"sleeves": {"l1_spy": {"signal": False}}}, "sizing": {"qty": {}}}
    assert vd.lab_verdict(_lab_state({"2026-12-17": quiet}, []), "\n".join(MORNING + pm[:1]), d)["could_trade"]


def test_combined_health_is_not_green_for_a_lab_that_missed_its_afternoon(tmp_path):
    cfg, d = load_slots(), date(2026, 12, 18)
    (tmp_path / "health").mkdir()
    for s in cfg.slots:
        (tmp_path / "health" / f"{s}.json").write_text(json.dumps({
            "day": str(d), "health": "green", "tier": "OK", "open_alerts": [], "status": "ok",
            "not_traded_recent": [{"session": "2026-12-17", "why": "held", "held_by": ["selftest_tests"],
                                   "detail": "x", "due": "nothing was due"}] if s == "slot1" else []}))
    for s in ("slot4", "slot7"):
        (tmp_path / "state" / s).mkdir(parents=True)
        (tmp_path / "reports" / s).mkdir(parents=True)
        (tmp_path / "state" / s / "daylab.json").write_text(json.dumps(_lab_state({"2026-12-17": DEC}, [ENTRY],
                                                                                         "2026-12-17")))
        day17 = MORNING + [_lab_line("2026-12-17", "15:53", entry="ok")]
        day18 = [_lab_line("2026-12-18", "09:20", entry="before_window")]
        (tmp_path / "reports" / s / "runs.log").write_text("\n".join(day17 + day18) + "\n")
    # before the close the afternoon can't have been missed yet: the lab's own (green) health stands
    noon = run_combined(tmp_path, cfg, d, weekly="off", write=False, now=datetime(2026, 12, 18, 12, 0, tzinfo=NY))
    assert noon["health"]["slots"]["slot4"]["health"] == "green"
    assert noon["health"]["slots"]["slot4"]["not_traded_recent"] == []
    res = run_combined(tmp_path, cfg, d, weekly="force", write=False, now=datetime(2026, 12, 18, 16, 30, tzinfo=NY))
    h = res["health"]
    for s in ("slot4", "slot7"):
        x = h["slots"][s]
        assert x["health"] == "yellow" and x["tier"] == "LOG" and x["open_alerts"] == [vd.CHECK]
        assert x["trade_verdict"]["why"] == "afternoon_missed" and x["trade_verdict"]["phases"]["morning"] is True
        assert f"{s}:{vd.CHECK}" in h["open_alerts"]
        assert not (tmp_path / "state" / s / "HALT_SAFE").exists()
    assert h["health"] == "yellow" and h["tier"] == "LOG"
    assert [(b["slot"], b["session"], b["why"]) for b in h["sessions_not_traded"]] == [
        ("slot7", "2026-12-18", "afternoon_missed"), ("slot4", "2026-12-18", "afternoon_missed"),
        ("slot1", "2026-12-17", "held")]
    md = res["weekly"]
    assert "## Could every account trade every day?" in md
    assert "- **Fri Dec 18**, paper account 4: the afternoon decision never ran" in md
    assert "- **Thu Dec 17**, paper account 1: the bot's own safety pause made the run a no-op" in md
    assert complete_through(d, datetime(2026, 12, 18, 15, 59, tzinfo=NY)) == date(2026, 12, 17)
    assert complete_through(d, datetime(2026, 12, 19, 9, 0, tzinfo=NY)) == d


def test_a_left_over_dashboard_is_marked_retired_once_and_kept(tmp_path):
    """DASHBOARD.md on paper-reports stopped on 2026-11-17 (the dashboard was removed on 11-18) and still reads
    like today's page. Not restored (the owner's decision): marked, so it can't be mistaken for current."""
    from alpha_bot.monitor.combined import DASHBOARD_BANNER, retire_dashboard

    cfg, old = load_slots(), "# alpha-bot dashboard\n\n_Updated Tue 17 Nov, 4:49 pm ET._\n"
    run_combined(tmp_path, cfg, date(2026, 12, 18), weekly="off")
    assert not (tmp_path / "DASHBOARD.md").exists()                  # never created
    (tmp_path / "DASHBOARD.md").write_text(old)
    run_combined(tmp_path, cfg, date(2026, 12, 18), weekly="off", write=False)
    assert (tmp_path / "DASHBOARD.md").read_text() == old            # a dry run changes nothing
    run_combined(tmp_path, cfg, date(2026, 12, 18), weekly="off")
    text = (tmp_path / "DASHBOARD.md").read_text()
    assert text == DASHBOARD_BANNER + old and text.startswith("> ⛔ **RETIRED, NOT CURRENT.**")
    assert retire_dashboard(tmp_path) is False and (tmp_path / "DASHBOARD.md").read_text() == text   # once


# ---------------------------------------------------------------------- equity log
def _state(log: dict) -> dict:
    return {"version": 1, "strategy": S, "equity_log": log, "alerts": [], "start": None}


def test_equity_log_gap_is_filled_from_the_next_sessions_report_or_monitor_file(tmp_path):
    """11-30: the 12-01 run aborted before logging (its report still has the broker's last_equity). 12-10: no run
    on 12-11 at all, but the 06:01 monitor that morning recorded last_equity."""
    log = {"2026-11-27": 100.0, "2026-12-01": 102.0, "2026-12-02": 103.0, "2026-12-03": 104.0,
           "2026-12-04": 104.0, "2026-12-07": 104.0, "2026-12-08": 104.0, "2026-12-09": 105.0, "2026-12-11": 98.0}
    reports = {"2026-12-01": _rep("2026-12-01", "aborted", account={"equity": 101.5, "last_equity": 101.0})}
    root = _root(tmp_path, reports, [], _state(log))
    md = root / "reports" / "monitor"
    md.mkdir(parents=True)
    (md / "2026-12-11.json").write_text(json.dumps({"generated_at": "2026-12-11T06:01:07-05:00",
                                                    "today_broker": {"equity": 97.5, "last_equity": 97.0}}))
    rec = load_records(root, S)
    days, _ = sessions(date(2026, 11, 20), date(2026, 12, 14))
    assert eqlog.missing_sessions(log, days, date(2026, 12, 14)) == [date(2026, 11, 30), date(2026, 12, 10)]
    # a dry run changes nothing and says what it would do
    f, info = eqlog.backfill(rec, days, date(2026, 12, 14), write=False)
    assert f == [] and [x["session"] for x in info["would_fill"]] == ["2026-11-30", "2026-12-10"]
    assert "2026-12-10" not in json.loads((root / "state" / "paper" / f"{S}.json").read_text())["equity_log"]
    f, info = eqlog.backfill(rec, days, date(2026, 12, 14))
    assert f == [] and info["missing"] == []
    assert [(x["session"], x["equity"]) for x in info["filled"]] == [("2026-11-30", 101.0), ("2026-12-10", 97.0)]
    assert "account.last_equity" in info["filled"][0]["source"] and "monitor" in info["filled"][1]["source"]
    on_disk = json.loads((root / "state" / "paper" / f"{S}.json").read_text())
    assert on_disk["equity_log"] == {**log, "2026-11-30": 101.0, "2026-12-10": 97.0} == rec.state["equity_log"]
    assert on_disk["strategy"] == S and on_disk["version"] == 1          # nothing else touched
    assert eqlog.backfill(load_records(root, S), days, date(2026, 12, 14))[1] == {"filled": [], "missing": []}


def test_equity_log_gap_without_a_source_is_reported_and_never_invented(tmp_path):
    log = {"2026-12-08": 104.0, "2026-12-09": 105.0, "2026-12-11": 98.0}
    root = _root(tmp_path, {}, [], _state(log))
    md = root / "reports" / "monitor"
    md.mkdir(parents=True)
    # a monitor file written at 22:30 (last_equity may already be the new day's) or on another day is no source
    (md / "2026-12-11.json").write_text(json.dumps({"generated_at": "2026-12-11T22:30:00-05:00",
                                                    "today_broker": {"last_equity": 97.0}}))
    rec = load_records(root, S)
    days, _ = sessions(date(2026, 12, 1), date(2026, 12, 14))
    f, info = eqlog.backfill(rec, days, date(2026, 12, 14))
    assert [x.check for x in f] == [eqlog.CHECK] and f[0].tier == LOG and info["missing"] == ["2026-12-10"]
    assert "2026-12-10" in f[0].detail and "2026-12-10" not in rec.state["equity_log"]
    # an existing row is never overwritten, a zero / non-finite figure never written
    assert eqlog.write_fills(root / "state" / "paper" / f"{S}.json",
                             [{"session": "2026-12-09", "equity": 1.0, "source": "x"}]) == []
    assert eqlog._good(0) is None and eqlog._good(float("nan")) is None and eqlog._good("x") is None


def test_monitor_backfills_yesterdays_row_from_the_broker_after_a_missed_run(tmp_path):
    """The live path: today's morning run never happened, so yesterday's close has no row; after today's close
    the broker's last_equity IS yesterday's close."""
    broker = FakeBroker(cash=96.0, now=datetime(2026, 12, 11, 17, 0, tzinfo=NY))
    broker.last_equity = 97.0
    log = {"2026-12-08": 104.0, "2026-12-09": 105.0}
    root = _root(tmp_path, {"2026-12-10": _rep("2026-12-10")}, [], _state(log))
    cfg = MonitorConfig(root=root, strategy=S, wait_s=0.0, weekly="off", today=date(2026, 12, 11),
                        now=datetime(2026, 12, 11, 17, 0, tzinfo=NY), expect_from=date(2026, 12, 8))
    out = run_monitor(cfg, broker)
    assert out["health"]["today"]["equity_log"]["filled"] == [
        {"session": "2026-12-10", "equity": 97.0, "source": "broker last_equity after the close"}]
    st = json.loads((root / "state" / "paper" / f"{S}.json").read_text())
    assert st["equity_log"]["2026-12-10"] == 97.0
    assert eqlog.CHECK not in out["health"]["open_alerts"]
    assert "equity_log_backfill" in (root / "reports" / "monitor" / "selfheal.log").read_text()
    ms = json.loads((root / "state" / "paper" / "monitor.json").read_text())
    assert ms["equity_backfill"][0]["session"] == "2026-12-10"
