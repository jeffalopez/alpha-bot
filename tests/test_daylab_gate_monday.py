# ruff: noqa: F811 - fixtures imported from the suite they extend
"""Pre-trade review of the day-trade labs for the first live paper session (Mon 2026-11-02, EST = UTC−5).

End to end: the real engine (FakeBroker, fake lab data) writes state/<slot>/daylab.json and reports/<slot>/runs.log
into one paper-reports directory, and the keyless gate (ops/precheck.py) reads exactly those files at every winter
cron of daylab.yml -- so the gate's runs.log parser is tested against what the engine really writes, not
hand-written lines. Also: a delayed primary entry run lands before the cutoffs or aborts cleanly, a CLS buy is
never sent after the cutoff even if the decision is slow, the early close of 2026-11-27 and the Thanksgiving
holiday, and a CLS buy accepted then rejected/canceled is visible to the monitor. Offline."""
from __future__ import annotations

import json
from datetime import date, time, timedelta

import pytest
from test_daylab import FakeLabData, history, make_lab, ny, utc

from alpha_bot.execution import daylab as dl
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.ops import precheck as PC

MON, TUE = date(2026, 11, 2), date(2026, 11, 3)
WED, THANKS, FRI = date(2026, 11, 25), date(2026, 11, 26), date(2026, 11, 27)
PX = {"QQQ": 100.0, "SPY": 100.0}


def _world(tmp_path, today, **kw):
    b = FakeBroker(cash=100_000.0, prices=dict(PX), now=utc(today, 12, 50), **kw)
    data = FakeLabData(history(today, {"QQQ": -0.02, "SPY": 0.01}))
    return b, data, make_lab(tmp_path, b, data)


def gate(tmp_path, cron, now):
    return PC.daylab_gate(PC.DirSource(tmp_path), "slot4", cron, now)


def _buys(b, day):
    return [o for o in b.submitted if o.side.value == "buy" and o.client_order_id.startswith(f"ab-{day:%Y%m%d}")]


def test_monday_from_an_empty_state_through_every_winter_cron(tmp_path):
    b, data, lab = _world(tmp_path, MON)
    assert not lab.state_path.exists()                                # first session: nothing on paper-reports
    assert gate(tmp_path, "50 12 * * 1-5", utc(MON, 12, 50))[0]       # 07:50 EST, never gated
    rep = lab.run()
    assert rep["status"] == "ok" and rep["orders"] == [] and rep["entry_status"] == "before_window"
    st = json.loads(lab.state_path.read_text())
    assert st["start"] == str(MON)
    for cron, h, m in (("15 13 * * 1-5", 13, 15), ("50 13 * * 1-5", 13, 50)):   # 08:15 / 08:50 EST retries
        run, why = gate(tmp_path, cron, utc(MON, h, m))
        assert not run, why
    assert gate(tmp_path, "45 14 * * 1-5", utc(MON, 14, 45))[0]       # 09:45 EST repair: the first post-open run
    b.now = utc(MON, 14, 45)
    assert lab.run("repair")["status"] == "ok"
    assert not gate(tmp_path, "45 14 * * 1-5", utc(MON, 14, 50))[0]   # a second post-open run would skip
    for cron, h, m in (("20 19 * * 1-5", 19, 20), ("36 19 * * 1-5", 19, 36)):   # 14:20 / 14:36 EST
        assert not gate(tmp_path, cron, utc(MON, h, m))[0]
    assert gate(tmp_path, "20 20 * * 1-5", utc(MON, 20, 20))[0]       # 15:20 EST: the primary entry run
    b.now = utc(MON, 20, 21)
    rep = lab.run()
    assert rep["entry_status"] == "ok" and [o.time_in_force for o in _buys(b, MON)] == ["cls", "cls"]
    assert all(o["submitted_at"] < f"{MON}T15:50" for o in rep["orders"])          # Alpaca's CLS cutoff
    assert not gate(tmp_path, "36 20 * * 1-5", utc(MON, 20, 36))[0]   # decided and sent: the retry skips
    # Tuesday morning: the CLS buys filled; OPG sells at 07:50, retries skip, the repair run sells a partial rest
    b.now = ny(MON, 16, 0)
    b.fill_auction({"QQQ": 100.5}, "cls")
    b.set_close({"QQQ": 100.5})
    held = b.qty["QQQ"]
    b.now = utc(TUE, 12, 50)
    rep = lab.run()
    assert sum(o["qty"] for o in rep["orders"] if o["tif"] == "opg") == held
    assert all(o["submitted_at"] < f"{TUE}T09:28" for o in rep["orders"])          # Alpaca's OPG cutoff
    assert not gate(tmp_path, "15 13 * * 1-5", utc(TUE, 13, 15))[0]
    b.now = ny(TUE, 9, 30)
    b.fill_auction({"QQQ": 101.0}, "opg", partial={"QQQ": 0.5})
    assert gate(tmp_path, "45 14 * * 1-5", utc(TUE, 14, 45))[0]
    b.now = utc(TUE, 14, 45)
    rep = lab.run("repair")
    assert {o["tif"] for o in rep["orders"]} == {"day"}               # one market sell per lot (two QQQ sleeves)
    assert sum(o["qty"] for o in rep["orders"]) == pytest.approx(b.qty["QQQ"])


def test_a_missed_or_failed_morning_run_never_lets_the_retries_skip(tmp_path):
    b, data, lab = _world(tmp_path, TUE)
    assert gate(tmp_path, "15 13 * * 1-5", utc(TUE, 13, 15))[0]       # the 12:50 cron never fired
    b.fail = {"get_calendar": [dl.BrokerError("boom")]}
    assert lab.run()["status"] == "error"
    assert gate(tmp_path, "15 13 * * 1-5", utc(TUE, 13, 15))[0]       # it failed: retry
    assert gate(tmp_path, "50 13 * * 1-5", utc(TUE, 13, 50))[0]


@pytest.mark.parametrize("delay, gate_runs, submits", [
    (0, True, True), (20, True, True), (26, True, True),               # gate 15:46: engine still in its window
    # gate from 15:48 with no decision recorded: runs (fail open: a day_limit_late lab can still decide and send
    # until 15:57); this CLS lab's engine then aborts cleanly past its cutoff
    (28, True, False), (30, True, False),
])
def test_a_delayed_primary_entry_run_lands_before_the_cutoff_or_aborts_cleanly(tmp_path, delay, gate_runs, submits):
    b, data, lab = _world(tmp_path, MON)
    t = utc(MON, 20, 20) + timedelta(minutes=delay)
    assert gate(tmp_path, "20 20 * * 1-5", t)[0] is gate_runs
    if not gate_runs:
        return
    b.now = t + timedelta(minutes=1, seconds=30)                       # gate job + checkout + install
    rep = lab.run()
    assert bool(_buys(b, MON)) is submits and rep["status"] == "ok"
    for o in rep["orders"]:
        assert o["submitted_at"] < f"{MON}T15:48"                      # ours; Alpaca's is 15:50
        assert o["decision_time"][:16] <= f"{MON}T15:44"


def test_the_engine_aborts_cleanly_past_the_cutoff(tmp_path):
    b, data, lab = _world(tmp_path, MON)
    b.now = ny(MON, 15, 48, 30)
    rep = lab.run()
    assert rep["entry_status"] == "after_cutoff" and b.submitted == [] and rep["status"] == "ok"


class SlowData(FakeLabData):
    """The decision's data fetch takes `lag` minutes (cold cache, slow API)."""

    def __init__(self, broker, lag, *a, **kw):
        super().__init__(*a, **kw)
        self.broker, self.lag = broker, lag

    def window_bars(self, symbol, sessions, minutes, until, feed):
        self.broker.now = self.broker.now + timedelta(minutes=self.lag)
        return super().window_bars(symbol, sessions, minutes, until, feed)


def test_a_cls_buy_is_never_sent_after_the_cutoff_even_when_the_decision_is_slow(tmp_path):
    b = FakeBroker(cash=100_000.0, prices=dict(PX), now=ny(MON, 15, 46))
    lab = make_lab(tmp_path, b, SlowData(b, 1, history(MON, {"QQQ": -0.02, "SPY": 0.01})))
    rep = lab.run()                                                    # 4 fetches: decided at 15:46, ready 15:50
    assert b.submitted == [] and rep["entry_status"] == "after_cutoff_before_submit" and rep["status"] == "ok"
    assert {e["kind"]: e["level"] for e in rep["events"]}["entry_cutoff_passed"] == "alert"
    st = json.loads(lab.state_path.read_text())
    assert st["sessions"][str(MON)]["decision"] and not [o for o in st["orders"] if o["kind"] == "entry"]
    # the 15:36 retry has nothing to resend, and from 15:48 the gate skips anyway
    assert not gate(tmp_path, "36 20 * * 1-5", ny(MON, 15, 50))[0]


def test_slow_decision_still_inside_the_window_sends(tmp_path):
    b = FakeBroker(cash=100_000.0, prices=dict(PX), now=ny(MON, 15, 20))
    lab = make_lab(tmp_path, b, SlowData(b, 1, history(MON, {"QQQ": -0.02, "SPY": 0.01})))
    assert lab.run()["entry_status"] == "ok" and len(_buys(b, MON)) == 2


def test_thanksgiving_and_the_early_close_after_it(tmp_path):
    hol, half = {THANKS}, {FRI: time(13, 0)}
    b, data, lab = _world(tmp_path, WED, holidays=hol, early_closes=half)
    data.r = history(WED, {"QQQ": -0.02, "SPY": 0.01})
    b.now = ny(WED, 15, 20)
    assert len(_buys(lab.broker, WED)) == 0 and lab.run()["entry_status"] == "ok" and len(_buys(b, WED)) == 2
    b.now = ny(WED, 16, 0)
    b.fill_auction({"QQQ": 100.5}, "cls")
    b.set_close({"QQQ": 100.5})
    held = b.qty["QQQ"]
    # Thanksgiving: the 07:50 run finds no session; every later trigger skips
    b.now = utc(THANKS, 12, 50)
    rep = lab.run()
    assert rep["session"] is None and rep["orders"] == []
    for cron, h, m in (("15 13 * * 1-5", 13, 15), ("45 14 * * 1-5", 14, 45), ("20 20 * * 1-5", 20, 20)):
        assert not gate(tmp_path, cron, utc(THANKS, h, m))[0]
    assert b.qty["QQQ"] == held                                        # Wednesday's lot is held over the holiday
    # Friday 13:00 close: the lot is sold in the normal 09:30 opening auction; no entry that day
    b.now = utc(FRI, 12, 50)
    rep = lab.run()
    assert rep["entry_status"] == "early_close"
    assert sum(o["qty"] for o in rep["orders"] if o["tif"] == "opg") == held
    assert not gate(tmp_path, "15 13 * * 1-5", utc(FRI, 13, 15))[0]
    assert gate(tmp_path, "45 14 * * 1-5", utc(FRI, 14, 45))[0]        # the repair run still runs (open 09:30)
    for cron, h, m in (("20 19 * * 1-5", 19, 20), ("20 20 * * 1-5", 20, 20), ("36 20 * * 1-5", 20, 36)):
        run, why = gate(tmp_path, cron, utc(FRI, h, m))
        assert not run and ("early close" in why or "before the entry window" in why), why
    b.now = utc(FRI, 20, 20)                                           # had it run: a no-op after the close
    rep = lab.run()
    assert rep["entry_status"] == "early_close" and rep["orders"] == []


def test_early_close_evidence_needs_a_real_engine_line(tmp_path):
    (tmp_path / "reports/slot4").mkdir(parents=True)
    t = ny(FRI, 7, 51).isoformat(timespec="seconds")
    (tmp_path / "reports/slot4/runs.log").write_text(
        f"{t} dry-run phase=auto status=ok session={FRI} orders=0 entry=early_close exit=-\n"
        f"{t} execute phase=auto status=error session={FRI} orders=0 entry=early_close exit=-\n")
    assert gate(tmp_path, "20 20 * * 1-5", ny(FRI, 15, 20))[0]         # dry run / failed run: no evidence


def test_a_cls_buy_accepted_then_rejected_or_partly_canceled_shows_in_the_monitor(tmp_path):
    b, data, lab = _world(tmp_path, MON)
    b.now = ny(MON, 15, 20)
    lab.run()
    b.now = ny(MON, 16, 0)
    b.fill_auction({"QQQ": 100.5}, "cls", partial={"QQQ": 0.5})
    for o in b.orders.values():                                       # Alpaca cancels the rest after the close
        if o["status"] == "partially_filled":
            o["status"] = "canceled"
    b.set_close({"QQQ": 100.5})
    b.now = utc(TUE, 12, 50)
    lab.run()                                                          # refreshes the CLS buys' final status
    st = json.loads(lab.state_path.read_text())
    entries = [o for o in st["orders"] if o["kind"] == "entry"]
    assert entries and all(0 < o["filled_qty"] < o["qty"] for o in entries)
    sold = sum(o["qty"] for o in st["orders"] if o["kind"] == "exit")
    assert sold == pytest.approx(sum(o["filled_qty"] for o in entries))   # only what was bought is sold
    today = dl.SessionInfo(TUE, ny(TUE, 9, 30), ny(TUE, 16, 0))
    f = dl.monitor_checks(st, today, {}, ny(TUE, 16, 30), MON, lab.report_dir)
    hit = [x for x in f if x["id"] == "entry_not_filled"]
    assert [x["tier"] for x in hit] == ["LOG"] and "canceled, filled" in hit[0]["detail"]
    st["orders"] = [{**o, "status": "rejected", "filled_qty": 0.0} if o["kind"] == "entry" else o
                    for o in st["orders"]]
    f = dl.monitor_checks(st, today, None, ny(TUE, 16, 30), MON, lab.report_dir)
    assert [x["tier"] for x in f if x["id"] == "entry_not_filled"] == ["LOG"]
