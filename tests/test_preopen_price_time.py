"""Pre-open sizing uses ONE price time (ISSUES.md "Pre-open sizing mixes two price times", fixed 2026-11-18).

Before the open Alpaca marks `acct.equity` at the extended-hours price, while `plan_rebalance` values holdings at
the decision close (`prices`). Mixing the two made a slot's weight read low after an up evening (high after a down
one) and sent needless top-ups: slot9 (buy-and-hold SPY, band 1% around 0.99) sent ~$14-15k SPY buys on 11-04,
11-09 and 11-11 at a real ~98.4% (11-11: equity 993,273 vs last_equity 984,847 = cash + qty × close). The engine
now plans on ``cash + Σ qty × decision close`` (`decision_marks`), the same basis as the post-open pass
(`_postopen_snapshot`) and the shadow simulator (`simulate_equity`, collar branch: ``equity_ref``)."""
from __future__ import annotations

import math
from datetime import date

import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import decision_marks
from alpha_bot.execution.orders_policy import OrderPolicy

C2 = OrderPolicy("collar", 0.02)
D1, D2 = date(2026, 11, 10), date(2026, 11, 11)
E_LAST, E_BROKER = 984_847.0, 993_273.0          # slot9, 2026-11-11 pre-open


def _at_weight(world, tmp_path, w: float, evening: float):  # noqa: F811
    """slot9-like: bootstrap SPY on D1, then on D2's pre-open hold SPY at weight `w` of the decision-close equity
    (cash set so that it is; shares untouched, so reconciliation is clean), with the broker marking SPY `evening`
    above the close (extended hours). Returns (sim, decision-close equity)."""
    sim = Sim(world, tmp_path, order_policy=C2)
    sim.broker = FakeBroker(cash=1_000_000.0)
    assert sim.run(D1)["status"] == "ok"
    sim.trade_day(D1)
    close = sim.close_of(D1)["SPY"]
    v = sim.broker.qty["SPY"] * close
    sim.broker.cash = v / w - v
    sim.broker.set_close({"SPY": close})          # last_equity = cash + qty × close
    sim.broker.prices["SPY"] = close * (1 + evening)
    return sim, v / w


def test_slot9_2026_11_11_in_band_after_an_up_evening_sends_nothing(world, tmp_path):  # noqa: F811
    evening = (E_BROKER - E_LAST) / (E_LAST * 0.984)          # +0.87% on SPY: slot9's 993,273 / 984,847
    sim, e = _at_weight(world, tmp_path, 0.984, evening)
    acct = sim.broker.get_account()
    assert acct.last_equity == pytest.approx(e)
    assert acct.equity / acct.last_equity == pytest.approx(E_BROKER / E_LAST)
    n = len(sim.broker.submitted)
    rep = sim.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    assert rep["trade_reason"] == "rebalance_day"
    # the bug: equity_used = 993,273, weight read 97.6% < 98% -> a ~$14k SPY buy
    assert rep["plan"]["equity_used"] == pytest.approx(e, rel=1e-9)
    assert rep["plan"]["equity_basis"]["basis"] == "decision_close"
    assert rep["plan"]["equity_basis"]["broker_equity"] == pytest.approx(acct.equity, rel=1e-9)
    assert rep["orders"] == [] and len(sim.broker.submitted) == n


def test_down_evening_in_band_sends_no_sell(world, tmp_path):  # noqa: F811
    sim, e = _at_weight(world, tmp_path, 0.995, -0.012)       # mixed basis would read 100.7% > 100%: a sell
    rep = sim.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    assert rep["plan"]["equity_used"] == pytest.approx(e, rel=1e-9)
    assert rep["orders"] == []


def test_out_of_band_still_trades_to_the_close_based_target(world, tmp_path):  # noqa: F811
    sim, e = _at_weight(world, tmp_path, 0.95, 0.01)
    rep = sim.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    buys = [o for o in rep["orders"] if o["side"] == "buy"]
    assert buys
    close = sim.close_of(D1)["SPY"]
    bought = sum(o["qty"] for o in buys) * close
    assert bought == pytest.approx((0.99 - 0.95) * e, rel=0.01)          # sized at the close, not the evening


def test_capital_cap_offset_uses_the_same_basis(world, tmp_path):  # noqa: F811
    """Cap below equity: the slot plans cap dollars; its cash is the cap minus its holdings at the SAME close
    prices, so an up evening neither shrinks the cash it may spend nor moves its weight."""
    sim, e = _at_weight(world, tmp_path, 0.4, 0.02)
    sim.cfg_kw["capital_cap"] = e * 0.404
    rep = sim.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    assert rep["plan"]["equity_used"] == pytest.approx(e * 0.404)
    # 0.4 / 0.404 = 99.0% of the cap at the close: in band, nothing to do (the old basis gave the same weight,
    # but cash = acct.cash − (broker equity − cap) was short by the evening gain)
    assert rep["orders"] == []


# ====================================================================== the pure valuation
def test_decision_marks_values_at_the_close_and_keeps_the_broker_mark_where_it_must():
    pos = {"SPY": 10.0, "DEAD": 5.0, "EX": 4.0, "NOPX": 3.0, "BAD": 2.0}
    prices = {"SPY": 500.0, "DEAD": 9.0, "EX": 100.0, "BAD": float("nan")}
    broker = {"SPY": 5_050.0, "DEAD": 40.0, "EX": 410.0, "NOPX": 33.0, "BAD": 21.0}
    m = decision_marks(pos, prices, broker, keep={"DEAD", "EX"})
    assert m == {"SPY": 5_000.0, "DEAD": 40.0, "EX": 410.0, "NOPX": 33.0, "BAD": 21.0}
    # no broker mark and no usable close: worth nothing to the planner (it never sizes on a guess)
    assert decision_marks({"X": 1.0}, {}, {}, keep=set()) == {"X": 0.0}


@settings(max_examples=max(10, settings().max_examples // 10), deadline=None,
          suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow])
@given(w=st.floats(0.90, 1.0), evening=st.floats(-0.05, 0.05))
def test_orders_do_not_depend_on_the_extended_hours_mark(world, tmp_path_factory, w, evening):  # noqa: F811
    """Property: the pre-open plan is a function of positions, cash and the decision close only. The same book
    with the broker marking at the close or anywhere ±5% around it gives the same orders and equity_used."""
    out = []
    for ev in (0.0, evening):
        sim, e = _at_weight(world, tmp_path_factory.mktemp("p"), w, ev)
        rep = sim.run(D2, execute=False)
        assert rep["status"] == "ok", rep["checks"]
        out.append(([(o["symbol"], o["side"], o["qty"]) for o in rep["orders"]], rep["plan"]["equity_used"]))
    assert out[0][0] == out[1][0]
    assert math.isclose(out[0][1], out[1][1], rel_tol=1e-12)
    assert out[0][1] == pytest.approx(e, rel=1e-9)
    assert pd.notna(out[0][1])


def test_report_paper_return_uses_the_decision_close_like_its_spy_return(world, tmp_path):  # noqa: F811
    """The report's `performance.paper_return` is compared with `spy_return` (SPY close-to-close through the
    decision date) in health.json's leaderboard and the control's paper-noise line. It must be on the same
    price time: last_equity (the decision close), not `acct.equity` marked at the extended-hours price. Before the
    fix, slot9's 2026-11-20 pre-open report read -6.73% (932,679 at 08:08) against a -5.92% close-based return
    (940,846), so the control's "paper-execution noise" showed -1.46% instead of -0.65%."""
    sim, e = _at_weight(world, tmp_path, 0.984, -0.0087)       # a down evening, like 2026-11-20
    acct = sim.broker.get_account()
    assert acct.equity < acct.last_equity
    rep = sim.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    perf = rep["performance"]
    assert perf["paper_return"] == pytest.approx(acct.last_equity / perf["start_equity"] - 1, rel=1e-12)
    assert perf["equity"] == pytest.approx(acct.equity)        # the broker's own mark stays reported
