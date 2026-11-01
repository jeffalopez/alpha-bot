"""Merge review 2026-11-02 (reports/preflight/2026-11-02_merge_review.md): failing tests that pin real
interaction bugs between the 2026-11-01 merges. Every test is ``xfail(strict=False)`` on purpose: the monitor's
self-test runs the whole suite and a hard failure (or an XPASS under strict) would DEGRADE every slot.
Remove the marker when the finding is fixed."""
from __future__ import annotations

from datetime import date

import pandas as pd
import pytest
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used
from test_monitor import RootSim, _monitor

from alpha_bot.core.types import Side
from alpha_bot.execution.live import clip_buys_to_buying_power
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, to_order_spec
from alpha_bot.execution.rebalance import PlannedOrder
from alpha_bot.monitor.flags import read_hold
from alpha_bot.ops.budget import AMBER, RED, decide


# ---------------------------------------------------------------------------------------------- MR-1
@pytest.mark.xfail(strict=False, reason="MR-1: a selftest DEGRADE can't clear while the budget guard skips the "
                                        "self-test (AMBER: Mondays only, RED: never); every slot stays held")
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
@pytest.mark.xfail(strict=False, reason="MR-3: persistent partial fills exhaust the repair retries without any "
                                        "alert (partials reset collar_misses; monitor hides partial limit legs)")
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
    assert reasons[:3] == ["bootstrap", "repair", "repair"] and reasons[3:] == [None, None]
    assert not st["last_target"]["complete"]                        # gave up, under-invested until next month
    assert alerts, "repairs exhausted on partial fills with no alert anywhere"


# ---------------------------------------------------------------------------------------------- MR-6
@pytest.mark.xfail(strict=False, reason="MR-6: the buying-power clip turns a whole-share `day` leg "
                                        "(order_style day, non-fractionable) into a fractional quantity")
def test_mr6_clip_keeps_whole_share_day_legs_whole():
    o = PlannedOrder("XYZ", Side.BUY, 10.0, "day", 100.0, "d")
    legs = [("cid-XYZ-d", o, to_order_spec("XYZ", Side.BUY, 10.0, "day", 100.0, MARKET, "d"))]
    out, info = clip_buys_to_buying_power(legs, 555.0)
    assert info is not None
    q = out[0][1].qty
    assert q == int(q), f"whole-share leg clipped to {q} shares"
