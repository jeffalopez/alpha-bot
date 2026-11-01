"""Merge review 2026-11-02 (reports/preflight/2026-11-02_merge_review.md): failing tests that pin real
interaction bugs between the 2026-11-01 merges. The tests were ``xfail(strict=False)`` until fixed
(a hard failure in the monitor's self-test would DEGRADE every slot); MR-1, MR-3 and MR-6 are fixed and unmarked.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used
from test_monitor import RootSim, _monitor

from alpha_bot.core.types import Side
from alpha_bot.execution.live import clip_buys_to_buying_power
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, to_order_spec
from alpha_bot.execution.rebalance import PlannedOrder
from alpha_bot.monitor.flags import read_hold
from alpha_bot.ops.budget import AMBER, RED, decide


# ---------------------------------------------------------------------------------------------- MR-1
def test_mr1_selftest_degrade_is_not_stuck_when_the_selftest_is_budget_skipped(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    sd = tmp_path / "state" / "paper"
    mon, tue, wed, thu, fri = (date(2026, 11, d) for d in (2, 3, 4, 5, 6))
    sim.run(mon)
    sim.trade_day(mon)
    _monitor(sim, tmp_path, mon, tests_rc=1, dryrun_rc=0)          # one bad merge on main
    assert read_hold(sd)["tier"] == "DEGRADE"
    # AMBER from Tuesday: the guard skips the selftest job -> the slot monitor gets no --tests-rc / --dryrun-rc
    assert not decide("selftest", AMBER, tue)[0] and not decide("selftest", RED, mon)[0]
    held = []
    for d in (tue, wed, thu, fri):
        rep = sim.run(d)
        held.append(rep["status"] == "held")
        sim.trade_day(d)
        _monitor(sim, tmp_path, d)                                   # tests_rc=None, dryrun_rc=None
    # desired: the fix on main (tests pass again) can be observed, or the guard runs the selftest while a
    # selftest_* alert is open. Today the slot is held Tue..Fri with nothing able to clear it.
    assert not all(held), "slot held all week: selftest DEGRADE never re-evaluated"


# ---------------------------------------------------------------------------------------------- MR-3
def test_mr3_persistent_partial_fills_on_a_monthly_slot_raise_an_alert(world, tmp_path):  # noqa: F811
    days = [date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 26)]
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
              order_policy=OrderPolicy("collar", 0.02, max_retries=2))
    reasons, alerts = [], []
    for d in days:
        rep = sim.run(d)
        assert rep["status"] == "ok", rep["checks"]
        reasons.append(rep["trade_reason"])
        alerts += rep["alerts"]
        ts = pd.Timestamp(d)
        sim.broker.fill_at_open(sim.open_of(d), partial={"AAA": 0.5, "BBB": 0.5},
                                highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                                lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
        sim.broker.set_close(sim.close_of(d))
    st = sim.state()
    # fixed: partial-only shortfalls don't use the retry budget (max_retries=2), so repair keeps buying the rest
    assert reasons == ["bootstrap", "repair", "repair", "repair", "repair"], reasons
    assert st["last_target"]["repair_attempts"] == 0 and st["last_target"]["partial_repairs"] == 4
    assert any("not fully filled on 3 consecutive runs" in a for a in alerts), alerts


def test_mr3_repairs_exhausted_raise_an_alert_once(world, tmp_path):  # noqa: F811
    """Zero fills (real collar misses) do use the retry budget; when it runs out with the target still
    incomplete, the engine says so once instead of silently sitting under target until next month."""
    from test_execution_collar import _gap, _trade

    days = [date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 26)]
    for d in days[:4]:
        _gap(world, "BBB", d, +0.05)
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
              order_policy=OrderPolicy("collar", 0.02, max_retries=2))
    exhausted = []
    for d in days:
        rep = sim.run(d)
        exhausted.append([a for a in rep["alerts"] if "repairs exhausted" in a])
        _trade(sim, d)
    assert [bool(a) for a in exhausted] == [False, False, False, True, False], exhausted
    assert sim.state()["last_target"]["exhausted_alerted"] is True


# ---------------------------------------------------------------------------------------------- MR-6
def test_mr6_clip_keeps_whole_share_day_legs_whole():
    o = PlannedOrder("XYZ", Side.BUY, 10.0, "day", 100.0, "d")
    legs = [("cid-XYZ-d", o, to_order_spec("XYZ", Side.BUY, 10.0, "day", 100.0, MARKET, "d"))]
    out, info = clip_buys_to_buying_power(legs, 555.0)
    assert info is not None
    q = out[0][1].qty
    assert q == int(q), f"whole-share leg clipped to {q} shares"


# ---------------------------------------------------------------------------------------------- MR-7
def test_mr7_cost_log_quotes_are_fetched_before_the_last_clock_check(world, tmp_path, monkeypatch):  # noqa: F811
    import alpha_bot.execution.live as live

    calls = []
    real_cost, real_win = live.LiveEngine._cost_info, live.LiveEngine._still_in_window
    monkeypatch.setattr(live.LiveEngine, "_cost_info", lambda self, *a: calls.append("quotes") or real_cost(self, *a))
    monkeypatch.setattr(live.LiveEngine, "_still_in_window", lambda self: calls.append("clock") or real_win(self))
    sim = Sim(world, tmp_path, cost_log=True)
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "ok" and sim.broker.submitted
    assert calls == ["quotes", "clock"], calls
    # a quote fetch that runs past the cutoff makes the run abort cleanly: nothing is submitted
    monkeypatch.setattr(live.LiveEngine, "_still_in_window", lambda self: False)
    sim2 = Sim(world, tmp_path / "late", cost_log=True)
    rep = sim2.run(date(2026, 11, 2))
    assert rep["status"] == "aborted" and sim2.broker.submitted == []
