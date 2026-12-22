"""Post-open buy leg (execution/postopen.py): buys the never-borrow budget deferred are completed the SAME morning.

Before: a rotation's sell-funded buys (and the last ~1.5% of an all-in bootstrap) waited for the next session's
repair, a one-session lag. Now a second engine pass after the auction buys them from the filled sells' cash, as
collared ``day`` limits, never borrowing. These tests drive the real `LiveEngine` on a FakeBroker:

- the rotation completes the same day when the sells fill, and the next morning has nothing to repair;
- partial / unfilled sells fund only what filled (no borrow) and the rest stays deferred to the repair;
- no double buys: re-runs, a second runner with a stale state, the 13:50 / 14:45 UTC crons, explicit phases;
- gap moves inside and outside the collar; kill switch, holds, unsettled auctions, early closes;
- nothing deferred → exactly the old behaviour;
- the engine's pass == `shadow.plan_postopen_legs` (shared pure function), and the shadow simulator and the
  small-account model apply the same rule (end to end, the shadow test tracks paper to float precision).
"""
from __future__ import annotations

import json
import shutil
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
import pytest
from test_engine_budget_parity import (
    C2,
    C5,
    D1,
    D2,
    D3,
    D4,
    OCT20,
    OCT21,
    _legs_of,
    _panels,
    _set_gap,
    _sim,
)
from test_execution import NY, SESSIONS, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.backtest.small_account import SmallAccountConfig, simulate_small_account
from alpha_bot.core.types import Side
from alpha_bot.execution import postopen as po
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.live import BP_SAFETY, build_parser, config_from_args
from alpha_bot.execution.orders_policy import MARKET
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.safeguards import client_order_id
from alpha_bot.execution.shadow import (
    clipped_symbols,
    plan_engine_legs,
    plan_postopen_legs,
    simulate_equity,
    tracking,
)
from alpha_bot.execution.state import state_path

REPO = Path(__file__).resolve().parents[1]
ROT = dict(strategy="test_monthly_alternating", params={"w": 0.97}, symbols=["AAA", "BBB"])
AM, PO = time(9, 0), time(9, 45)


# ====================================================================== helpers
def _bars_hl(sim: Sim, d: date) -> tuple[dict, dict]:
    ts = pd.Timestamp(d)
    return ({s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
            {s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})


def _auction(sim: Sim, d: date, partial=None, reject=None) -> None:
    hi, lo = _bars_hl(sim, d)
    sim.broker.fill_at_open(sim.open_of(d), partial=partial, reject=reject, highs=hi, lows=lo)


def _postopen_fills(sim: Sim, d: date) -> None:
    """The post-open `day` limits trade on the day's bar like `simulate_fill` (marketable at the open, else at the
    limit if the range reaches it): the same model the simulators use."""
    hi, lo = _bars_hl(sim, d)
    sim.broker.fill_at_open(sim.open_of(d), tif="day", highs=hi, lows=lo)


def _close(sim: Sim, d: date) -> None:
    sim.broker.set_close(sim.close_of(d))


def _roll_to(sim: Sim, last: date, postopen: bool = True) -> None:
    """Bootstrap on Oct 20 and hold to (not including) `last`, morning + post-open + fills every day."""
    for d in [x for x in SESSIONS if OCT20 <= x < last]:
        rep = sim.run(d, AM)
        assert rep["status"] == "ok", rep["checks"]
        _auction(sim, d)
        if postopen:
            sim.run(d, PO)
            _postopen_fills(sim, d)
        _close(sim, d)


def _w(sim: Sim, sym: str, d: date) -> float:
    return sim.broker.qty.get(sym, 0.0) * sim.close_of(d)[sym] / sim.broker.equity()


def _po_orders(sim: Sim) -> list:
    return [o for o in sim.broker.submitted if po.is_postopen_cid(o.client_order_id)]


def _rotation(world, tmp_path, m=4, **kw):  # noqa: F811
    sim = _sim(world, tmp_path, m=m, **ROT, **kw)
    _roll_to(sim, D1)
    rep = sim.run(D1, AM)                                   # Nov 2: BBB 97% → AAA 97%
    assert rep["trade_reason"] == "rebalance_day" and "bp_clipped" in rep
    assert sim.state()["last_target"]["postopen"] == {"status": po.DUE, "symbols": ["AAA"], "sells": ["BBB"]}
    return sim


# ====================================================================== the pure pieces
def test_window_normal_and_early_close():
    o = datetime(2026, 11, 2, 9, 30, tzinfo=NY)
    assert po.window(o, datetime(2026, 11, 2, 16, 0, tzinfo=NY)) == (datetime(2026, 11, 2, 9, 35, tzinfo=NY),
                                                                      datetime(2026, 11, 2, 11, 0, tzinfo=NY))
    lo, hi = po.window(o, datetime(2026, 11, 2, 11, 30, tzinfo=NY))         # a very early close: close − 60 min
    assert hi == datetime(2026, 11, 2, 10, 30, tzinfo=NY)
    _, hi13 = po.window(o, datetime(2026, 11, 27, 13, 0, tzinfo=NY))       # half-day: 11:00 still binds
    assert hi13.time() == time(11, 0)
    utc = [datetime(2026, 1, 5, 14, 45, tzinfo=po.ZoneInfo("UTC")), datetime(2026, 7, 6, 13, 50,
                                                                             tzinfo=po.ZoneInfo("UTC")),
           datetime(2026, 7, 6, 14, 45, tzinfo=po.ZoneInfo("UTC"))]
    for u in utc:          # 14:45 UTC winter, 13:50 + 14:45 UTC summer: inside the window, even ~14 min late
        et = u.astimezone(NY)
        lo, hi = po.window(datetime.combine(et.date(), time(9, 30), NY), datetime.combine(et.date(), time(16), NY))
        assert lo <= et < hi and et + pd.Timedelta(minutes=14) < hi


def test_blocker_reasons():
    fd = "2026-11-02"
    base = {"last_completed": fd, "pending": {"fill_date": fd, "orders": {}},
            "last_target": {"fill_date": fd, "bp_clipped": True, "postopen": {"status": po.DUE, "symbols": ["AAA"]}}}
    assert po.blocker(base, fd) is None
    assert "no engine state" in po.blocker(None, fd)
    assert "no trade" in po.blocker({**base, "last_target": {"fill_date": "2026-10-30"}}, fd)
    assert "not completed" in po.blocker({**base, "last_completed": "2026-10-30"}, fd)
    assert "nothing to complete" in po.blocker({**base, "last_target": {"fill_date": fd}}, fd)
    done = {**base, "last_target": {**base["last_target"], "postopen": {"status": "submitted"}}}
    assert "already ran" in po.blocker(done, fd)
    wait = {**base, "last_target": {**base["last_target"], "postopen": {"status": po.WAITING}}}
    assert po.blocker(wait, fd) is None
    # the one top-up pass (2026-12-22): due (open) from its topup_after; the GitHub gate says so too
    t = datetime(2026, 11, 2, 10, 0, tzinfo=NY)
    top = {**base, "last_target": {**base["last_target"], "postopen": {"status": po.TOPUP,
                                                                      "topup_after": t.isoformat()}}}
    assert po.blocker(top, fd) is None and po.blocker(top, fd, t) is None
    assert "not before 10:00" in po.blocker(top, fd, t.replace(minute=0, hour=9))
    final = {**base, "last_target": {**base["last_target"], "postopen": {"status": "submitted", "round": 2}}}
    assert "already ran" in po.blocker(final, fd, t)
    assert po.topup_after(t, t.replace(hour=11)) == t + po.TOPUP_DELAY
    assert po.topup_after(t.replace(minute=50), t.replace(hour=11)) is None     # the window closes first


def test_plan_postopen_legs_buys_only_the_clipped_symbols_within_cash():
    pos = {"BBB": 10.0, "CCC": 5.0}
    prices = {"AAA": 50.0, "BBB": 80.0, "CCC": 20.0}
    cash = 1_200.0
    eq = cash + 10 * 80 + 5 * 20
    day = plan_postopen_legs({"AAA": 0.5, "BBB": 0.2, "CCC": 0.3}, pos, prices, eq, cash, policy=C2,
                             rcfg=RebalanceConfig(), symbols=["AAA"], fractionable={s: True for s in prices})
    assert [(o.symbol, o.side, o.leg, o.time_in_force) for o, _ in day.legs] == [("AAA", Side.BUY, "p", "day")]
    o, s = day.legs[0]
    assert s.order_type == "limit" and s.limit_price == pytest.approx(51.0)
    assert o.qty * s.limit_price <= cash * (1 - BP_SAFETY) + 1e-9
    for none in (None, {}, {"AAA": 0.0}):                          # no open legs: exactly the same plan
        again = plan_postopen_legs({"AAA": 0.5, "BBB": 0.2, "CCC": 0.3}, pos, prices, eq, cash, policy=C2,
                                   rcfg=RebalanceConfig(), symbols=["AAA"], fractionable={s: True for s in prices},
                                   open_buy_qty=none)
        assert again == day
    m = plan_postopen_legs({"AAA": 0.5}, {}, prices, 10_000.0, 10_000.0, policy=MARKET, rcfg=RebalanceConfig(),
                           symbols=["AAA"])
    assert m.legs[0][1].order_type == "limit"                     # market slots still get a protective limit
    w = plan_postopen_legs({"AAA": 0.5}, {}, {"AAA": 333.0}, 10_000.0, 10_000.0, policy=C2,
                           rcfg=RebalanceConfig(order_style="opg_whole"), symbols=["AAA"], fractionable={"AAA": True})
    assert [o.qty for o, _ in w.legs] == [15.0]                    # 5,000 / 333 = 15.02: whole shares only


def test_postopen_fills_are_kept_out_of_the_auction_cost_stats():
    from alpha_bot.execution import costlog
    from alpha_bot.execution.base import OrderInfo
    from alpha_bot.execution.shadow import fill_slippage, slippage_summary

    am = OrderInfo("1", "ab-20261102-x-SPY-bw", "SPY", "buy", 10, 10, 501.0, "filled", "opg")
    pm = OrderInfo("2", "ab-20261102-x-SPY-bp", "SPY", "buy", 2, 2, 505.0, "filled", "day")
    rows = fill_slippage([am, pm], {"SPY": 500.0}, "2026-11-02")
    assert [r.get("pass") for r in rows] == [None, "postopen"]
    assert slippage_summary(rows)["n"] == 1 and slippage_summary(rows, postopen=True)["n"] == 1
    assert slippage_summary(rows)["weighted_bps"] == pytest.approx(20.0)
    intents = {am.client_order_id: {"order_type": "limit"}, pm.client_order_id: {"pass": "postopen"}}
    assert [r["client_order_id"] for r in costlog.cost_rows([am, pm], intents, {"SPY": 500.0}, "2026-11-02")] == [
        am.client_order_id]


def test_whole_only_day_keeps_the_postopen_pass_whole(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    sp = state_path(tmp_path / "state", sim.strategy)
    st = json.loads(sp.read_text())
    st["whole_only"] = {"fill_date": "2026-11-02", "order": "x", "detail": "fractional refused"}
    sp.write_text(json.dumps(st))
    sim.run(D1, PO)
    assert _po_orders(sim) and all(o.qty == int(o.qty) for o in _po_orders(sim))


# ====================================================================== the engine on a FakeBroker
@pytest.mark.parametrize("m", [None, 1, 4])
def test_rotation_completes_the_same_day_when_the_sells_fill(world, tmp_path, m):  # noqa: F811
    sim = _rotation(world, tmp_path, m=m)
    _auction(sim, D1)
    assert _w(sim, "AAA", D1) < 0.05                       # only the pre-auction cash bought AAA
    acct = sim.broker.get_account()
    positions = dict(sim.broker.qty)
    prices = sim.close_of(sim.prev_session(D1))
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and rep["phase"] == "postopen", (rep.get("error"), rep["checks"])
    # the engine's pass is the shared pure function on the same inputs
    eq = acct.cash + sum(q * prices[s] for s, q in positions.items())
    exp = plan_postopen_legs(sim.state()["last_target"]["weights"], positions, prices, eq, acct.cash, policy=C2,
                             rcfg=RebalanceConfig(**rep["rebalance_config"]), symbols=["AAA"],
                             fractionable={"AAA": True, "BBB": True}, buying_power=acct.buying_power,
                             order_buying_power=acct.order_buying_power)
    assert _legs_of(_po_orders(sim)) == sorted((o.symbol, o.side.value, round(o.qty, 9), "day",
                                                round(s.limit_price, 4)) for o, s in exp.legs)
    assert [o.client_order_id for o in _po_orders(sim)] == [
        client_order_id(D1, sim.strategy, "AAA", Side.BUY, po.LEG)]
    reserve = sum(o.qty * o.limit_price for o in _po_orders(sim))
    assert reserve <= acct.cash * (1 - BP_SAFETY) + 1e-6           # never borrow, at the limit
    _postopen_fills(sim, D1)
    _close(sim, D1)
    assert _w(sim, "AAA", D1) > 0.95 and "BBB" not in sim.broker.qty and sim.broker.cash >= 0
    st = sim.state()
    assert st["last_target"]["postopen"]["status"] == "submitted" and st["last_target"]["bp_clipped"] is False
    assert (tmp_path / "reports" / "2026-11-02.postopen.json").exists()
    assert "post-open pass" in (tmp_path / "reports" / "2026-11-02.postopen.md").read_text().lower()
    morning = json.loads((tmp_path / "reports" / "2026-11-02.json").read_text())
    assert morning.get("phase") is None and morning["trade_reason"] == "rebalance_day"   # never overwritten
    runs = (tmp_path / "reports" / "runs.log").read_text().splitlines()
    assert not any("postopen" in x for x in runs)                   # the monitor's morning evidence is untouched
    assert "ok: fill 2026-11-02" in (tmp_path / "reports" / po.LOG_NAME).read_text()
    rep2 = sim.run(D2, AM)                                         # nothing left to repair
    assert rep2["status"] == "ok" and rep2["trade_reason"] is None, rep2["notes"]
    assert st["decisions"][-1]["postopen"] is True


def test_partial_sell_funds_only_what_filled_and_the_rest_waits_for_the_repair(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1, partial={"BBB": 0.5})
    cash = sim.broker.cash
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok"
    buys = [o for o in _po_orders(sim) if o.side is Side.BUY]          # the rest of BBB is sold first (-sp)
    assert buys and sum(o.qty * o.limit_price for o in buys) <= cash * (1 - BP_SAFETY) + 1e-6
    assert [o.symbol for o in _po_orders(sim) if o.side is Side.SELL] == ["BBB"]
    _postopen_fills(sim, D1)                    # the -sp sell fills after the buys were budgeted: funds nothing today
    _close(sim, D1)
    assert sim.broker.cash >= 0 and 0.4 < _w(sim, "AAA", D1) < 0.6 and "BBB" not in sim.broker.qty
    lt = sim.state()["last_target"]
    assert lt["postopen"]["clipped"] is True and lt["bp_clipped"] is True
    rep = sim.run(D2, AM)
    assert rep["trade_reason"] == "repair"                          # BBB is gone: the repair buys AAA from cash
    _auction(sim, D2)
    rep = sim.run(D2, PO)
    assert rep["status"] == "ok" and rep["postopen"]["status"] in ("submitted", "none")
    _postopen_fills(sim, D2)
    _close(sim, D2)
    assert _w(sim, "AAA", D2) > 0.95 and "BBB" not in sim.broker.qty and sim.broker.cash >= 0


def test_sell_that_never_fills_leaves_the_buys_deferred(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1, reject={"BBB"})                               # the sell never fills
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok"
    assert sum(o.qty * o.limit_price for o in _po_orders(sim) if o.side is Side.BUY) < 0.01 * sim.broker.equity()
    _postopen_fills(sim, D1)
    _close(sim, D1)
    assert sim.broker.cash >= 0 and _w(sim, "AAA", D1) < 0.05
    assert sim.state()["last_target"]["bp_clipped"] is True
    assert sim.run(D2, AM)["trade_reason"] == "repair"


def test_no_double_buys_on_reruns_crons_and_explicit_phases(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    sim.run(D1, PO)
    n = len(sim.broker.submitted)
    for at in (time(9, 50), time(10, 45), time(10, 59)):            # 13:50 / 14:45 UTC in summer, a late retry
        rep = sim.run(D1, at)
        assert rep["status"] == "noop" and len(sim.broker.submitted) == n
    rep = sim.run(D1, time(10, 0), phase="postopen")
    assert rep["status"] == "noop" and "already ran" in rep["reason"] and len(sim.broker.submitted) == n
    rep = sim.run(D1, time(9, 10), phase="postopen")               # explicit post-open before the open: nothing
    assert rep["status"] == "noop" and len(sim.broker.submitted) == n
    assert len(_po_orders(sim)) == 1


def test_second_runner_on_a_stale_state_adds_nothing(world, tmp_path):  # noqa: F811
    """GitHub ran the pass but its push was lost; the Mac fallback starts from the state before it."""
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    sp = state_path(tmp_path / "state", sim.strategy)
    stale = sp.with_name("stale.json")
    shutil.copy(sp, stale)
    sim.run(D1, PO)
    n = len(sim.broker.submitted)
    shutil.copy(stale, sp)                                         # the other runner's view
    rep = sim.run(D1, time(10, 20))
    # B1 (rehearsal 2026-11-02): the pass's order is unknown to this state. It used to halt here (reconciliation's
    # unknown_order, saved with an alert: if this runner's push won, the next morning halted too). Now its own
    # post-open ids are adopted into the pending record and nothing is submitted.
    assert rep["status"] == "ok" and len(sim.broker.submitted) == n, (rep["status"], rep.get("checks"))
    assert not any(c["name"] == "unknown_order" for c in rep["checks"])
    st = json.loads(sp.read_text())
    bp = [c for c in st["pending"]["orders"] if po.is_postopen_cid(c)]
    assert bp and st["last_target"]["postopen"]["status"] == "submitted" and not st.get("mismatch")
    _postopen_fills(sim, D1)
    _close(sim, D1)
    nxt = sim.run(D2, AM)
    assert nxt["status"] == "ok" and not nxt["reconciliation"]["unknown_orders"], nxt["checks"]


def test_failed_submission_is_retried_once_by_the_next_run(world, tmp_path):  # noqa: F811
    """The broker fails (5xx) after the intent was saved: a later run (14:45 UTC, the fallback) sends it once."""
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    sim.broker.fail["submit_order"] = [BrokerError("upstream 503", 503) for _ in range(3)]
    rep = sim.run(D1, PO)
    assert rep["status"] == "error" and not _po_orders(sim)
    lt = sim.state()["last_target"]
    assert lt["postopen"]["status"] == po.SUBMITTING and lt["bp_clipped"] is True
    rep = sim.run(D1, time(10, 45))
    assert rep["status"] == "ok" and rep["postopen"]["status"] == "submitted" and len(_po_orders(sim)) == 1
    assert sim.run(D1, time(10, 50))["status"] == "noop" and len(_po_orders(sim)) == 1


def test_rerun_with_the_order_already_at_the_broker_skips_its_id(world, tmp_path):  # noqa: F811
    """A run died after the broker accepted the order but before the state said "submitted": the re-run finds the
    id at the broker and sends nothing new for it."""
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    sim.run(D1, PO)
    sp = state_path(tmp_path / "state", sim.strategy)
    st = json.loads(sp.read_text())
    st["last_target"]["postopen"]["status"] = po.SUBMITTING
    sp.write_text(json.dumps(st))
    rep = sim.run(D1, time(10, 0))
    assert rep["status"] == "ok" and len(_po_orders(sim)) == 1


def test_postopen_crash_never_touches_the_morning_record(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    morning = (tmp_path / "reports" / "2026-11-02.json").read_text()
    runs = (tmp_path / "reports" / "runs.log").read_text()
    sim.broker.fail["get_account"] = [RuntimeError("boom")]
    rep = sim.run(D1, PO)
    assert rep["status"] == "error" and not _po_orders(sim)
    assert (tmp_path / "reports" / "2026-11-02.json").read_text() == morning
    assert (tmp_path / "reports" / "runs.log").read_text() == runs
    assert "error" in (tmp_path / "reports" / po.LOG_NAME).read_text()
    assert json.loads((tmp_path / "reports" / "2026-11-02.postopen.json").read_text())["status"] == "error"
    rep = sim.run(D1, time(10, 45))                                   # still due: the next run does the pass
    assert rep["status"] == "ok" and len(_po_orders(sim)) == 1
    assert sim.state()["decisions"][-1]["postopen"] is True


def test_auction_not_settled_waits_then_acts(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    rep = sim.run(D1, PO)                                           # orders still open (auction not played yet)
    assert rep["status"] == "ok" and rep["postopen"]["status"] == po.WAITING and not _po_orders(sim)
    _auction(sim, D1)
    rep = sim.run(D1, time(10, 5))
    assert rep["postopen"]["status"] == "submitted" and len(_po_orders(sim)) == 1


def test_before_and_after_the_window(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    rep = sim.run(D1, time(9, 32))                                  # due, but before 09:35: wait (no fall-through)
    assert rep["status"] == "noop" and "post-open window" in rep["reason"] and not _po_orders(sim)
    rep = sim.run(D1, time(11, 5))                                  # too late: the old out-of-window no-op
    assert rep["status"] == "noop" and "outside" in rep["reason"] and not _po_orders(sim)
    assert sim.state()["last_target"]["postopen"]["status"] == po.DUE   # the repair still covers it tomorrow
    assert sim.run(D2, AM)["trade_reason"] == "repair"


@pytest.mark.parametrize("gap, fills", [(0.015, True), (0.03, False)])
def test_gap_moves_inside_and_outside_the_collar(world, tmp_path, gap, fills):  # noqa: F811
    sim = _sim(world, tmp_path, m=4, **ROT)
    _roll_to(sim, D1)
    _set_gap({"AAA": sim.bars["AAA"]}, D1, gap)                       # AAA gaps; BBB opens as usual
    sim.run(D1, AM)
    _auction(sim, D1)
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok"
    _postopen_fills(sim, D1)
    _close(sim, D1)
    assert sim.broker.cash >= 0                                       # buys filled at most at the limit
    if fills:
        assert _w(sim, "AAA", D1) > 0.95
    else:                                                             # gap > collar: nothing chases it
        assert _w(sim, "AAA", D1) < 0.05
        assert sim.run(D2, AM)["trade_reason"] == "repair"


def test_bootstrap_trim_is_topped_up_the_same_morning(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path, m=1)
    rep = sim.run(D1, AM)
    assert rep["trade_reason"] == "bootstrap" and "bp_clipped" in rep
    _auction(sim, D1)
    sim.run(D1, PO)
    _postopen_fills(sim, D1)
    _close(sim, D1)
    assert _w(sim, "SPY", D1) > 0.975 and sim.broker.cash >= 0
    rep2 = sim.run(D2, AM)                                          # buy_and_hold: a daily decision day ...
    assert not [o for o in rep2["orders"] if o["side"] == "buy"]   # ... with nothing left to top up


@pytest.mark.parametrize("flag", ["kill", "halt_safe"])
def test_kill_switch_and_monitor_hold_buy_nothing(world, tmp_path, flag, monkeypatch):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    _auction(sim, D1)
    if flag == "kill":
        monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    else:
        (tmp_path / "state" / "HALT_SAFE").write_text("{}")
    rep = sim.run(D1, PO)
    assert rep["status"] == "noop" and not _po_orders(sim)


def test_every_leg_filled_makes_the_pass_a_noop(world, tmp_path):  # noqa: F811
    """2026-11-03: the pass is due whenever the morning sent legs (Alpaca paper lets OPG limits expire); when every
    leg filled in the auction it submits nothing (status ``none``) and the next morning has nothing to repair."""
    sim = _sim(world, tmp_path, m=4, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])   # 10% rotation
    _roll_to(sim, D1)
    rep = sim.run(D1, AM)
    assert "bp_clipped" not in rep
    assert sim.state()["last_target"]["postopen"]["status"] == po.DUE
    _auction(sim, D1)
    n = len(sim.broker.submitted)
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and rep["phase"] == "postopen" and len(sim.broker.submitted) == n
    st = sim.state()
    assert st["last_target"]["postopen"]["status"] == "none" and st["last_target"]["bp_clipped"] is False
    assert sim.run(D1, PO)["status"] == "noop"                       # finished: never repeated
    dry = sim.run(D1, time(12, 0), execute=False)                    # after the window a dry run plans the next day
    assert dry["fill_date"] == "2026-11-03" and dry.get("phase") is None
    _close(sim, D1)
    rep = sim.run(D2, AM)
    assert rep["trade_reason"] is None and sim.state()["last_target"]["complete"] is True


def test_postopen_disabled_is_the_old_next_day_repair(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path, m=4, postopen=False, **ROT)
    _roll_to(sim, D1, postopen=False)
    sim.run(D1, AM)
    assert "postopen" not in sim.state()["last_target"]
    _auction(sim, D1)
    assert sim.run(D1, PO)["status"] == "noop" and not _po_orders(sim)
    _close(sim, D1)
    assert sim.run(D2, AM)["trade_reason"] == "repair"
    assert "postopen" not in sim.state()["decisions"][-2]


def test_early_close_day_runs_the_pass(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    sim.broker.early_closes = {D1: time(13, 0)}
    _auction(sim, D1)
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and _po_orders(sim)
    assert rep["postopen_window"][1].endswith("11:00-05:00")


def test_cli_phase_flags():
    a = build_parser().parse_args(["--strategy", "buy_and_hold", "--phase", "postopen"])
    assert config_from_args(a).phase == "postopen" and config_from_args(a).postopen is True
    a = build_parser().parse_args(["--strategy", "buy_and_hold", "--no-postopen"])
    assert config_from_args(a).phase == "auto" and config_from_args(a).postopen is False


# ====================================================================== the GitHub gate (stdlib)
def test_gate_reads_the_slot_state(world, tmp_path, capsys):  # noqa: F811
    sim = _rotation(world, tmp_path, m=4)
    sd = tmp_path / "state"
    out = tmp_path / "gh_out"
    assert po.gate(sd, datetime.combine(D1, PO, NY), str(out)) is True
    assert out.read_text().strip() == "run=true"
    assert po.gate(sd, datetime.combine(D2, PO, NY), str(out)) is False      # another day
    _auction(sim, D1)
    sim.run(D1, PO)
    assert po.gate(sd, datetime.combine(D1, time(10, 45), NY), None) is False  # done
    assert po.main(["gate", "--state-dir", str(sd), "--now", "2026-11-02T10:45:00"]) == 0
    assert po.gate(tmp_path / "missing", datetime.combine(D1, PO, NY)) is False


# ====================================================================== simulators apply the same rule
def _drive(sim: Sim, days: list[date], postopen: bool = True) -> RebalanceConfig:
    for d in days:
        rep = sim.run(d, AM)
        assert rep["status"] == "ok", rep["checks"]
        _auction(sim, d)
        if postopen:
            r2 = sim.run(d, PO)
            assert r2["status"] in ("ok", "noop"), r2.get("checks")
            _postopen_fills(sim, d)
        _close(sim, d)
    return RebalanceConfig(**rep["rebalance_config"])


def _shadow(sim: Sim, final: date, rc: RebalanceConfig, postopen=None) -> dict:
    st = sim.state()
    t = pd.Timestamp(final)
    s0 = pd.Timestamp(st["start"]["session"])
    sessions = pd.DatetimeIndex([pd.Timestamp(x) for x in SESSIONS if s0 <= pd.Timestamp(x) <= t])
    decs = [d for d in st["decisions"] if pd.Timestamp(d["fill_date"]) <= t]
    eq = simulate_equity(st["start"], decs, sim.bars, sessions, rc, slippage_bps=0.0, policy=C2, postopen=postopen)
    paper = pd.Series({pd.Timestamp(k): v for k, v in st["equity_log"].items()}).sort_index()
    return tracking(paper, eq)


@pytest.mark.parametrize("scenario", ["bootstrap", "rotation", "gap_up"])
def test_shadow_simulator_tracks_paper_with_the_postopen_pass(world, tmp_path, scenario):  # noqa: F811
    sim = _sim(world, tmp_path, **(ROT if scenario == "rotation" else {}))
    if scenario == "gap_up":
        _set_gap(sim.bars, D1, 0.015)
    days = [x for x in SESSIONS if (OCT20 if scenario == "rotation" else D1) <= x <= D4]
    rc = _drive(sim, days)
    tr = _shadow(sim, D4, rc)
    assert tr["days"] >= 3 and abs(tr["cumulative_gap"]) < 1e-6 and tr["te_annualized"] < 1e-5, tr
    if scenario == "gap_up":                                        # the gapped fills used the cash: no pass buy
        return
    old = _shadow(sim, D4, rc, postopen=False)                      # a simulator without the pass mis-scores it
    assert abs(old["cumulative_gap"]) > 50 * max(abs(tr["cumulative_gap"]), 1e-9), old


def test_shadow_simulator_ignores_decisions_logged_before_the_pass(world, tmp_path):  # noqa: F811
    """Decisions without the flag (logged by the pre-post-open engine) replay with the next-day repair."""
    sim = _sim(world, tmp_path, postopen=False, **ROT)
    days = [x for x in SESSIONS if OCT20 <= x <= D4]
    rc = _drive(sim, days, postopen=False)
    st = sim.state()
    for d in st["decisions"]:
        d.pop("postopen", None)
    sp = state_path(tmp_path / "state", sim.strategy)
    sp.write_text(json.dumps(st))
    tr = _shadow(sim, D4, rc)
    assert abs(tr["cumulative_gap"]) < 1e-6, tr


def test_shadow_engine_clip_and_postopen_share_the_symbol_rule():
    day = plan_engine_legs({"SPY": 1.0}, {}, {"SPY": 500.0}, 100_000.0, 100_000.0, policy=C5,
                           rcfg=RebalanceConfig(), fractionable={"SPY": True})
    assert clipped_symbols(day.clip) == ["SPY"]
    assert clipped_symbols(None) == []


def test_small_account_rotation_completes_the_same_day(world, tmp_path):  # noqa: F811
    p = _panels(world)
    idx = p.index[(p.index >= pd.Timestamp(OCT21)) & (p.index <= pd.Timestamp(D4))]
    w = pd.DataFrame({"AAA": 0.0, "BBB": 0.97}, index=idx)
    w.loc[w.index >= pd.Timestamp(date(2026, 10, 30)), ["AAA", "BBB"]] = [0.97, 0.0]
    reb = pd.DatetimeIndex([idx[0], pd.Timestamp(date(2026, 10, 30))])
    new = simulate_small_account(w, p, capital=100_000.0, rebalance=reb, start=idx[0], end=D4,
                                 cfg=SmallAccountConfig(policy=C2, slippage_bps=0.0))
    old = simulate_small_account(w, p, capital=100_000.0, rebalance=reb, start=idx[0], end=D4,
                                 cfg=SmallAccountConfig(policy=C2, slippage_bps=0.0, postopen=False))
    o = new.orders
    d1 = o[o["date"] == pd.Timestamp(D1)]
    assert set(d1[d1["phase"] == "postopen"]["symbol"]) == {"AAA"} and new.events["postopen_passes"] >= 1
    assert not ((o["date"] == pd.Timestamp(D2)) & (o["symbol"] == "AAA")).any()   # nothing left for Nov 3
    assert ((old.orders["date"] == pd.Timestamp(D2)) & (old.orders["symbol"] == "AAA")).any()
    assert (new.cash >= -1e-9).all() and (old.cash >= -1e-9).all()
    held = new.orders[(new.orders["date"] == pd.Timestamp(D1)) & (new.orders["symbol"] == "AAA")]["filled"].sum()
    assert held * float(p.close.at[pd.Timestamp(D1), "AAA"]) / new.equity.loc[pd.Timestamp(D1)] > 0.95


def test_postopen_orders_are_reconciled_the_next_morning(world, tmp_path):  # noqa: F811
    """The pass's orders are in the pending record (so the next run counts their fills, never "unknown"), and an
    expired post-open limit makes the trade incomplete → repair."""
    sim = _rotation(world, tmp_path, m=4)
    _set_gap({"AAA": sim.bars["AAA"]}, D1, 0.03)       # AAA opens above every limit: the pass's limit expires
    _auction(sim, D1)
    sim.run(D1, PO)
    cid = _po_orders(sim)[0].client_order_id
    assert sim.state()["pending"]["orders"][cid]["pass"] == "postopen"
    _postopen_fills(sim, D1)
    _close(sim, D1)
    rep = sim.run(D2, AM)
    assert rep["status"] == "ok" and rep["trade_reason"] == "repair"
    assert any(o["client_order_id"] == cid and o["status"] == "expired" for o in rep["previous_orders"])
    sim.broker.fill_at_open(sim.open_of(D2))
    sim.run(D2, PO)
    _postopen_fills(sim, D2)
    _close(sim, D2)
    rep = sim.run(D3, AM)
    assert rep["status"] == "ok" and not any(c["name"] == "unknown_order" for c in rep["checks"])


def test_open_morning_fractional_leg_counts_toward_the_held_quantity(world, tmp_path):  # noqa: F811
    """Review 2026-11-02 (2): a morning ``f`` buy leg (a ``day`` limit) still open after the auction (e.g. the open
    gapped past its collar; it may fill later) is counted as held: the pass buys only the rest, so if both fill
    the position ends at the target, not up to one fractional leg over it."""
    from alpha_bot.core.types import OrderRequest
    sim = _rotation(world, tmp_path, m=4)
    aaa_w = next(o for o in sim.broker.orders.values() if o["symbol"] == "AAA" and o["side"] == "buy")
    cid_f = client_order_id(D1, sim.strategy, "AAA", Side.BUY, "f")
    sim.broker.submit_order(OrderRequest("AAA", 0.5, Side.BUY, "day", cid_f, "limit", aaa_w["limit_price"]))
    sp = state_path(tmp_path / "state", sim.strategy)
    st = json.loads(sp.read_text())
    st["pending"]["orders"][cid_f] = {"symbol": "AAA", "side": "buy", "qty": 0.5, "tif": "day", "leg": "f",
                                      "order_type": "limit", "limit_price": aaa_w["limit_price"]}
    sp.write_text(json.dumps(st))
    hi, lo = _bars_hl(sim, D1)
    sim.broker.fill_at_open(sim.open_of(D1), tif="opg", highs=hi, lows=lo)   # the auction; the day legs stay open
    assert sim.broker.orders[next(k for k, o in sim.broker.orders.items()
                                  if o["client_order_id"] == cid_f)]["status"] in ("new", "accepted")
    acct = sim.broker.get_account()
    positions = dict(sim.broker.qty)
    prices = sim.close_of(sim.prev_session(D1))
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and rep["postopen"]["status"] == "submitted", (rep.get("error"), rep["checks"])
    eq = acct.cash + sum(q * prices[s] for s, q in positions.items())
    kw = dict(policy=C2, rcfg=RebalanceConfig(**rep["rebalance_config"]), symbols=["AAA"],
              fractionable={"AAA": True, "BBB": True}, buying_power=acct.buying_power,
              order_buying_power=acct.order_buying_power, open_buy_reserve=0.5 * aaa_w["limit_price"])
    w = sim.state()["last_target"]["weights"]
    with_open = plan_postopen_legs(w, positions, prices, eq, acct.cash, open_buy_qty={"AAA": 0.5}, **kw)
    ignoring = plan_postopen_legs(w, positions, prices, eq, acct.cash, **kw)
    assert not with_open.clipped and not ignoring.clipped
    (got,) = _po_orders(sim)
    assert got.qty == pytest.approx(with_open.legs[0][0].qty, abs=1e-9)
    assert got.qty == pytest.approx(ignoring.legs[0][0].qty - 0.5, abs=1e-5)       # the open leg's 0.5 not bought
    # the planner with the open quantity == the planner on positions that already hold it (one rule, one place)
    held = {**positions, "AAA": positions.get("AAA", 0.0) + 0.5}
    same = plan_postopen_legs(w, held, prices, eq, acct.cash, **kw)
    assert [(o.symbol, o.qty, s.limit_price) for o, s in same.legs] == [
        (o.symbol, o.qty, s.limit_price) for o, s in with_open.legs]


def test_unsettled_auction_waits_before_reconciling(world, tmp_path):  # noqa: F811
    """Review 2026-11-02 (3): opening-auction fills landing while the pass runs (after its positions read) must not
    look like a reconciliation mismatch. Settlement is checked first: not settled → wait (no halt, no alert, no
    reconciliation); once settled the pass reconciles and runs."""
    sim = _rotation(world, tmp_path, m=4)
    real = sim.broker.get_order_by_client_id
    landed = []

    def lookup(cid):                     # the auction prints between the pass's first reads and its order lookups
        if not landed:
            landed.append(cid)
            _auction(sim, D1)
        return real(cid)
    sim.broker.get_order_by_client_id = lookup
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and rep["postopen"]["status"] == po.WAITING, (rep.get("error"), rep["checks"])
    assert not rep["alerts"] and not any(c["action"] in ("halt", "abort") for c in rep["checks"])
    assert "reconciliation" not in rep and not _po_orders(sim)
    st = sim.state()
    assert not st.get("mismatch") and st["last_target"]["postopen"]["status"] == po.WAITING
    sim.broker.get_order_by_client_id = real
    if not landed:
        _auction(sim, D1)
    rep = sim.run(D1, time(10, 5))                                  # settled: reconcile, then the pass
    assert rep["status"] == "ok" and rep["postopen"]["status"] == "submitted", (rep.get("error"), rep["checks"])
    assert "reconciliation" in rep and not rep["alerts"] and len(_po_orders(sim)) == 1


# ====================================================================== the GitHub workflow
def test_workflow_runs_the_gated_postopen_leg():
    import yaml

    wf = yaml.safe_load((REPO / ".github/workflows/paper-trade.yml").read_text())
    assert {"cron": "45 14 * * 1-5"} not in wf[True]["schedule"]   # 2026-11-08: dispatched 09:42 ET instead
    job = wf["jobs"]["paper"]
    assert job["env"]["SCHEDULE"] == "${{ github.event.schedule }}"
    names = [s.get("name") or s.get("uses", "") for s in job["steps"]]
    due = next(s for s in job["steps"] if s.get("id") == "due")
    assert names.index("Post-open pass due?") < names.index("Install")         # stdlib gate before any install
    assert "python3 -m alpha_bot.execution.postopen gate" in due["run"] and due["continue-on-error"] is True
    assert '"45 14 * * 1-5"' in due["run"]                                   # other triggers: run=true
    for s in job["steps"][names.index("Post-open pass due?") + 1:]:          # every later step obeys the gate
        assert "steps.due.outputs.run != 'false'" in s["if"], s.get("name")
    eng = next(s for s in job["steps"] if str(s.get("name", "")).startswith("Run the paper engine"))
    assert 'PHASE=postopen' in eng["run"] and '--phase "$PHASE"' in eng["run"]
    assert "github.event.schedule != '45 14 * * 1-5'" in wf["jobs"]["virtual"]["if"]
    assert "!= '30 5 27-31,1-4 * *'" in job["if"]                            # the paper job runs on 14:45
    # ... behind the keyless paper gate (ops/precheck.py --trigger postopen, postopen.blocker; fail open)
    assert "github.event.schedule == '45 14 * * 1-5'" in wf["jobs"]["gate"]["if"]
    assert "needs.gate.outputs.run != 'false'" in job["if"]
    # a release from before the post-open leg (no execution/postopen.py, no --phase): the 14:45 job is a no-op
    assert "[ ! -f src/alpha_bot/execution/postopen.py ]" in due["run"] and "run=false" in due["run"]
    assert "[ ! -f src/alpha_bot/execution/postopen.py ]" in eng["run"] and "set --\n" in eng["run"]
    names_all = [s.get("name") or s.get("uses", "") for s in job["steps"]]
    assert names_all.index("Release ref") < names_all.index("Post-open pass due?")   # gate reads the release's code


# ====================================================================== telemetry of the post-open pass
def _telemetry_day(world, tmp, telemetry: bool):  # noqa: F811
    from test_execution_telemetry import QuoteData

    sim = _sim(world, tmp, m=4, **ROT, telemetry=telemetry)
    sim.data = QuoteData(world, sim.broker)
    sim.data.fixed_ts = datetime(2026, 10, 1, 12, 0, tzinfo=NY)
    _roll_to(sim, D1)
    reps = [sim.run(D1, AM)]
    _auction(sim, D1)
    reps.append(sim.run(D1, PO))
    _postopen_fills(sim, D1)
    _close(sim, D1)
    reps.append(sim.run(D2, AM))                # the engine's join (fallback when the monitor didn't run)
    return sim, reps


def test_postopen_orders_are_recorded_by_telemetry_and_judged_vs_the_mid(world, tmp_path):  # noqa: F811
    """Telemetry gap found by the Monday rehearsal: the `-bp` orders were never recorded. Now: a submission record
    (phase ``postopen``, quote at submission) and, after the fills, an execution.csv row judged against the quote
    MID at submission (a 09:45 ET order's arrival price; the 09:30 official open is 15 minutes stale, and the
    drift since the open is not an execution cost). The official-open aliases stay empty, so "fills vs the open"
    (dashboard, A4) stays the opening auction's."""
    from alpha_bot.execution import telemetry as tm

    sim, _ = _telemetry_day(world, tmp_path, True)
    cid = _po_orders(sim)[0].client_order_id
    rec = tm.load(tmp_path / "reports")["orders"][cid]
    assert rec["phase"] == "postopen" and rec["submitted"] and rec["quote_mid"] and rec["submit_ts"]
    rows = {r["client_order_id"]: r for r in tm.read_rows(tmp_path / "reports")}
    row = rows[cid]
    assert row["phase"] == "postopen" and row["is_vs_mid_bps"] is not None and row["vs_open_bps"] in (None, "")
    assert row["needs_explanation"] == (row["is_vs_mid_bps"] > tm.A5_BPS)
    auction = [r for r in rows.values() if r["phase"] == "preopen" and r["fill_date"] == str(D1)]
    assert auction and all(r["vs_open_bps"] not in (None, "") for r in auction if r["filled_qty"])
    s = tm.summary(list(rows.values()))
    assert s["postopen"]["filled"] == 1 and s["postopen"]["shortfall_vs_mid_bps"] is not None
    judged = [r for r in rows.values() if r["phase"] != "postopen" and r["submitted"] and r["filled_qty"]]
    assert s["filled"] == len(judged)            # A4 (vs the official open) counts the auction fills only


def test_postopen_telemetry_keeps_orders_and_state_identical(world, tmp_path):  # noqa: F811
    on, r_on = _telemetry_day(world, tmp_path / "on", True)
    off, r_off = _telemetry_day(world, tmp_path / "off", False)
    assert _po_orders(on) and _legs_of(on.broker.submitted) == _legs_of(off.broker.submitted)
    assert [o.client_order_id for o in on.broker.submitted] == [o.client_order_id for o in off.broker.submitted]
    assert [r["orders"] for r in r_on] == [r["orders"] for r in r_off]
    assert (tmp_path / "on" / "state" / f"{ROT['strategy']}.json").read_text() == \
        (tmp_path / "off" / "state" / f"{ROT['strategy']}.json").read_text()


def test_a_crashing_postopen_telemetry_never_fails_the_pass(world, tmp_path, monkeypatch):  # noqa: F811
    from alpha_bot.execution import telemetry as tm

    monkeypatch.setattr(tm, "record_submissions", lambda *a, **k: 1 / 0)
    sim, reps = _telemetry_day(world, tmp_path, True)
    assert reps[1]["status"] == "ok" and _po_orders(sim)
    assert any("telemetry" in n for n in reps[1]["notes"])


# ====================================================================== post-open buys sized from a settled account
class _LaggingBroker:
    """An account whose cash / buying power catch up with the sells' fills a few reads late (virtual clock)."""

    def __init__(self, reads):
        self.reads, self.elapsed, self.n = list(reads), 0.0, 0

    def get_account(self):
        from types import SimpleNamespace
        cash, bp = self.reads[min(self.n, len(self.reads) - 1)]
        self.n += 1
        return SimpleNamespace(cash=cash, buying_power=bp)

    def sleep(self, s):
        self.elapsed += s

    def monotonic(self):
        return self.elapsed


def _funded(reads, wait=45.0, now=None, open_sells=()):
    from types import SimpleNamespace

    from alpha_bot.execution.live import LiveEngine
    broker = _LaggingBroker(reads)
    eng = SimpleNamespace(broker=broker, cfg=SimpleNamespace(postopen_funds_wait_s=wait, now=now),
                          _lookup=lambda c: SimpleNamespace(is_terminal=c not in open_sells))
    rep: dict = {}
    before = SimpleNamespace(cash=12_746.14, buying_power=161_685.49)
    acct = LiveEngine._funded_account(eng, before, ["s1", "s2"], rep)
    return acct, rep["postopen_funding"], broker


def test_postopen_buys_wait_for_cash_and_buying_power_to_settle():
    """slot5 2026-11-06: the sells filled in 7 s but the buys were sized from a buying power still catching up, cut
    to 80%, and the rest waited for the next open. The pass now reads until two reads agree."""
    acct, f, broker = _funded([(476_000.0, 300_000.0), (476_000.0, 378_000.0), (476_000.0, 472_000.0),
                               (476_000.0, 472_000.0), (476_000.0, 999_999.0)])
    assert (acct.cash, acct.buying_power) == (476_000.0, 472_000.0)      # the settled figure, not the first read
    assert f["reads"] == 4 and f["waited_s"] == 9.0 and f["sells_still_open"] == 0
    assert f["buying_power_before_sells"] == 161_685.49 and f["buying_power"] == 472_000.0


def test_postopen_funding_wait_is_bounded_and_reports_what_it_saw():
    drifting = [(1_000.0 + i, 1_000.0 + i) for i in range(100)]             # never two equal reads
    acct, f, broker = _funded(drifting, wait=12.0, open_sells=("s2",))
    assert broker.elapsed == 12.0 and f["reads"] == 5 and f["sells_still_open"] == 1
    assert acct.cash == drifting[4][0]                                        # the last read is used, never stale


def test_postopen_funding_reads_once_with_a_fixed_clock():
    from datetime import datetime
    acct, f, broker = _funded([(5.0, 5.0), (9.0, 9.0)], now=datetime(2026, 11, 6, 10, 3))
    assert f["reads"] == 1 and broker.elapsed == 0.0 and acct.cash == 5.0
