"""Buying-power clip (pre-flight 2026-11-02 / scaling playbook): with Alpaca's ``max_margin_multiplier=1`` a
collared limit BUY reserves buying power at its LIMIT price (prior close × (1 + collar)), so an all-in plan
(99% of equity at the prior close) reserves ~101% of cash and the broker rejects the last legs. The engine
clips the not-yet-submitted buy legs to the broker's order buying power (fractional legs first, then whole
legs pro rata, never increasing an order), records ``bp_clipped``, and the repair path buys the rest after
the fills. It must be a no-op when buying power is ample (multiplier ≥ 2)."""
from __future__ import annotations

import math
from datetime import date

import pandas as pd
import pytest
from test_execution import SESSIONS, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import BP_SAFETY, clip_buys_to_buying_power
from alpha_bot.execution.orders_policy import OrderPolicy, to_order_spec
from alpha_bot.execution.rebalance import PlannedOrder

C2 = OrderPolicy("collar", 0.02)
D1, D2, D3 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)


def _trade(sim: Sim, d: date) -> None:
    ts = pd.Timestamp(d)
    sim.broker.fill_at_open(sim.open_of(d), highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                            lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
    sim.broker.set_close(sim.close_of(d))


def _reserve(orders) -> float:
    return sum(o.qty * (o.limit_price if o.limit_price is not None else 0.0) for o in orders if o.side is Side.BUY)


# ====================================================================== FakeBroker reservation model
def test_fake_broker_multiplier_1_reserves_at_the_limit_and_rejects_overreservation():
    b = FakeBroker(cash=10_000.0, prices={"SPY": 100.0}, margin_multiplier=1)
    assert b.get_account().order_buying_power == pytest.approx(10_000.0)
    b.submit_order(OrderRequest("SPY", 90, Side.BUY, "opg", "a", "limit", 102.0))          # reserves 9,180
    assert b.get_account().order_buying_power == pytest.approx(10_000.0 - 90 * 102.0)
    with pytest.raises(BrokerError) as ei:
        b.submit_order(OrderRequest("SPY", 9, Side.BUY, "opg", "b", "limit", 102.0))       # 918 > 820
    assert ei.value.status_code == 403
    b.submit_order(OrderRequest("SPY", 8, Side.BUY, "opg", "c", "limit", 102.0))           # 816 fits
    # ample (multiplier 2) and legacy (no model) brokers accept the same order
    for m in (2, None):
        b2 = FakeBroker(cash=10_000.0, prices={"SPY": 100.0}, margin_multiplier=m)
        b2.submit_order(OrderRequest("SPY", 99, Side.BUY, "opg", "a", "limit", 102.0))


# ====================================================================== the pure clip
def _legs(specs):
    out = []
    for sym, qty, tif, leg, px in specs:
        o = PlannedOrder(sym, Side.BUY if qty > 0 else Side.SELL, abs(qty), tif, px, leg)
        out.append((f"cid-{sym}-{leg}", o, to_order_spec(sym, o.side, o.qty, tif, px, C2, leg)))
    return out


def test_clip_trims_fractional_first_then_whole_pro_rata_never_increases():
    legs = _legs([("SPY", 190, "opg", "w", 500.0), ("SPY", 0.6, "day", "f", 500.0),
                  ("BIL", 20, "opg", "w", 90.0), ("BIL", 0.5, "day", "f", 90.0), ("QQQ", -3, "opg", "w", 400.0)])
    before = {cid: o.qty for cid, o, _ in legs}
    total = _reserve([s for _, _, s in legs])
    # a small shortfall: covered by the fractional legs alone
    out, info = clip_buys_to_buying_power(legs, total - 100.0)
    q = {cid: o.qty for cid, o, _ in out}
    assert q["cid-SPY-w"] == 190 and q["cid-BIL-w"] == 20 and q["cid-QQQ-w"] == 3   # whole legs and sells kept
    assert _reserve([s for _, _, s in out]) <= total - 100.0 + 1e-6
    assert info and info["clipped_reserve"] >= 100.0 - 1e-6
    # a large shortfall: fractional legs go, then whole buy legs shrink pro rata (floored)
    out, info = clip_buys_to_buying_power(legs, 0.9 * total)
    q = {cid: o.qty for cid, o, _ in out}
    assert "cid-SPY-f" not in q and "cid-BIL-f" not in q
    assert q["cid-QQQ-w"] == 3                                                        # sells untouched
    assert all(q[c] <= before[c] and q[c] == math.floor(q[c]) for c in ("cid-SPY-w", "cid-BIL-w"))
    assert q["cid-SPY-w"] / 190 == pytest.approx(q["cid-BIL-w"] / 20, abs=0.06)
    assert _reserve([s for _, _, s in out]) <= 0.9 * total + 1e-6
    for _, o, s in out:                                                               # spec and plan agree
        assert o.qty == s.qty
    # ample buying power: identical legs, no info
    same, none = clip_buys_to_buying_power(legs, total * 2)
    assert none is None and same == legs


# ====================================================================== the engine at multiplier 1
def _sim(world, tmp_path, m):  # noqa: F811
    sim = Sim(world, tmp_path, order_policy=C2)
    sim.broker = FakeBroker(cash=100_000.0, margin_multiplier=m)
    return sim


def test_multiplier_1_bootstrap_fits_buying_power_and_repair_buys_the_rest(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path, 1)
    rep = sim.run(D1)
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    assert not any(str(o["status"]).startswith("error") for o in rep["orders"]), rep["orders"]
    clip = rep["bp_clipped"]
    assert clip["clipped_reserve"] > 0 and clip["reserve_after"] <= clip["available"] + 1e-6
    assert clip["available"] == pytest.approx(100_000.0 * (1 - BP_SAFETY))
    assert any("bp_clipped" in n for n in rep["notes"]) and not rep["alerts"]
    assert _reserve(sim.broker.submitted) <= 100_000.0 * (1 - BP_SAFETY) + 1e-6
    assert sim.state()["last_target"]["bp_clipped"] is True
    _trade(sim, D1)
    assert sim.broker.cash >= 0
    rep2 = sim.run(D2)                                    # reconciles cleanly, then repairs the remainder
    assert rep2["status"] == "ok", rep2["checks"]
    assert any(c["name"] == "reconciliation" and c["ok"] for c in rep2["checks"])
    assert not rep2["reconciliation"].get("collar_unfilled") and not rep2["alerts"]
    assert rep2["trade_reason"] in ("repair", "rebalance_day")
    assert any(o["side"] == "buy" for o in rep2["orders"])
    _trade(sim, D2)
    w = sim.broker.qty["SPY"] * sim.close_of(D2)["SPY"] / sim.broker.equity()
    assert w > 0.975 and sim.broker.cash >= 0


def test_without_the_clip_multiplier_1_rejects_the_last_legs(world, tmp_path, monkeypatch):  # noqa: F811
    """Reproduces the failure the clip prevents (the scaling study: B1 sat 56% in cash)."""
    import alpha_bot.execution.live as live
    monkeypatch.setattr(live, "clip_buys_to_buying_power", lambda legs, available, **kw: (legs, None))
    sim = _sim(world, tmp_path, 1)
    rep = sim.run(D1)
    assert rep["status"] == "error" and any("insufficient buying power" in str(o["status"]) for o in rep["orders"])


@pytest.mark.parametrize("m", [2, 4])
def test_ample_order_buying_power_never_binds_only_cash_does(world, tmp_path, m):  # noqa: F811
    """With multiplier ≥ 2 the broker's order buying power is ample: the clip is the cash term alone (H1), so the
    orders are identical to the no-model broker (cash term only) at any multiplier."""
    ref = _sim(world, tmp_path / "ref", None)
    ref_rep = ref.run(D1)
    sim = _sim(world, tmp_path / "x", m)
    rep = sim.run(D1)
    assert rep["bp_clipped"]["binding"] == "cash" and ref_rep["bp_clipped"]["binding"] == "cash"
    assert [(o.symbol, o.qty, o.time_in_force, o.limit_price) for o in sim.broker.submitted] == \
        [(o.symbol, o.qty, o.time_in_force, o.limit_price) for o in ref.broker.submitted]
    assert [o["status"] for o in rep["orders"]] == [o["status"] for o in ref_rep["orders"]]


def test_monitor_logs_bp_clipped_as_log_tier(world, tmp_path):  # noqa: F811
    import shutil

    from alpha_bot.monitor.heartbeat import heartbeat_findings
    from alpha_bot.monitor.records import load_records
    from alpha_bot.monitor.tiers import LOG

    sim = _sim(world, tmp_path, 1)
    sim.run(D1)
    root = tmp_path / "pr"                                  # paper-reports layout: state/paper, reports/paper
    shutil.copytree(tmp_path / "state", root / "state" / "paper")
    shutil.copytree(tmp_path / "reports", root / "reports" / "paper")
    rec = load_records(root, sim.strategy)
    assert rec.reports[str(D1)]["bp_clipped"]["clipped_reserve"] > 0
    f, ev, _ = heartbeat_findings(rec, [d for d in SESSIONS if d <= D1], D1, D1)
    bp = [x for x in f if x.check == "bp_clipped"]
    assert bp and bp[0].tier == LOG and "bp_clipped" in ev


# ====================================================================== H1: never borrow at any multiplier
def _gap_trade(sim: Sim, d: date, gap: float) -> None:
    """Every symbol opens `gap` above the prior close (inside the collar) and closes there."""
    prev = sim.close_of(sim.prev_session(d))
    px = {s: p * (1 + gap) for s, p in prev.items()}
    sim.broker.fill_at_open(px)
    sim.broker.set_close(px)


@pytest.mark.parametrize("m", [None, 1, 4])
def test_gap_up_inside_the_collar_never_drives_cash_negative(world, tmp_path, m):  # noqa: F811
    """H1 (pre-flight 2026-11-02): at multiplier 4 the broker's buying power is ample, but the buys reserve ~101%
    of cash at their limits; a +1.5% gap fills them above cash. The cash term of the clip prevents that."""
    from alpha_bot.monitor.heartbeat import equity_findings

    sim = _sim(world, tmp_path, m)
    rep = sim.run(D1)
    assert rep["status"] == "ok" and not rep["alerts"], (rep.get("error"), rep["alerts"])
    clip = rep["bp_clipped"]
    assert clip["available"] == pytest.approx(100_000.0 * (1 - BP_SAFETY))
    assert clip["cash_available"] == pytest.approx(100_000.0)
    assert _reserve(sim.broker.submitted) <= 100_000.0 + 1e-6
    _gap_trade(sim, D1, 0.015)
    assert sim.broker.cash >= 0
    acct = sim.broker.get_account()
    assert not [f for f in equity_findings(acct, sim.broker.get_positions(), None) if f.tier != "LOG"]
    # whatever remains is bought within cash. `_gap_trade` closes the broker at the gapped price, above the bars'
    # close; since 2026-11-18 the engine weighs the book at the decision close only (one price time), where the
    # gapped fills already sit at the 0.99 target, so D2 may have nothing to buy (the old mixed basis read the
    # weight ~1% low and bought; ISSUES.md "Pre-open sizing mixes two price times")
    rep2 = sim.run(D2)
    assert rep2["status"] == "ok" and not rep2["alerts"], rep2["checks"]
    assert rep2["trade_reason"] in ("repair", "rebalance_day")
    assert all(o["side"] == "buy" for o in rep2["orders"])
    _gap_trade(sim, D2, 0.015)
    assert sim.broker.cash >= 0
    w = sim.broker.qty["SPY"] * sim.broker.prices["SPY"] / sim.broker.equity()
    assert w > 0.975


def test_without_the_cash_term_multiplier_4_gap_up_borrows(world, tmp_path, monkeypatch):  # noqa: F811
    """Reproduces H1: the old clip only looked at the broker's order buying power (4 × cash)."""
    import alpha_bot.execution.live as live
    monkeypatch.setattr(live, "_cash_for_buys", lambda acct, existing, prices, offset: math.inf)
    sim = _sim(world, tmp_path, 4)
    rep = sim.run(D1)
    assert "bp_clipped" not in rep
    _gap_trade(sim, D1, 0.015)
    assert sim.broker.cash < -1.0


def test_cash_term_nets_open_buys_already_at_the_broker(world, tmp_path):  # noqa: F811
    """A same-day rerun: the legs already submitted reserve cash too, so the remaining legs fit what is left."""
    sim = _sim(world, tmp_path, 4)
    sim.run(D1)
    first = list(sim.broker.submitted)
    rep = sim.run(D1, at=pd.Timestamp("2026-11-02 09:05").time())
    assert [o for o in sim.broker.submitted if o not in first] == []          # nothing new: everything is there
    assert all(str(o["status"]).startswith("already submitted") for o in rep["orders"])


@pytest.mark.parametrize("m", [None, 1, 2, 4])
def test_market_policy_days_are_unchanged_when_the_clip_does_not_bind(world, tmp_path, m):  # noqa: F811
    """Normal days: market legs reserve at the sizing price (99% < 99.5% of cash), so nothing is clipped and the
    orders are byte-identical to the legacy (no buying-power model) broker."""
    from alpha_bot.execution.orders_policy import MARKET
    ref = Sim(world, tmp_path / "ref", order_policy=MARKET)
    ref_rep = ref.run(D1)
    sim = Sim(world, tmp_path / "x", order_policy=MARKET)
    sim.broker = FakeBroker(cash=100_000.0, margin_multiplier=m)
    rep = sim.run(D1)
    assert "bp_clipped" not in rep and "bp_clipped" not in ref_rep
    assert [(o.symbol, o.qty, o.time_in_force, o.limit_price) for o in sim.broker.submitted] == \
        [(o.symbol, o.qty, o.time_in_force, o.limit_price) for o in ref.broker.submitted]
    assert [o["status"] for o in rep["orders"]] == [o["status"] for o in ref_rep["orders"]]


# ====================================================================== F3: an overdraft heals itself
def _overdrawn(world, tmp_path, frac):  # noqa: F811
    sim = _sim(world, tmp_path, 4)
    sim.run(D1)
    _trade(sim, D1)
    sim.run(D2)                                   # the repair after the clip
    _trade(sim, D2)
    sim.broker.cash = -frac * sim.broker.equity()          # force an overdraft (any cause: market legs, a bug)
    return sim


def test_small_overdraft_is_log_and_the_next_run_raises_cash(world, tmp_path):  # noqa: F811
    from alpha_bot.monitor.heartbeat import equity_findings

    sim = _overdrawn(world, tmp_path, 0.01)
    f = equity_findings(sim.broker.get_account(), sim.broker.get_positions(), None)
    assert [(x.check, x.tier) for x in f] == [("cash_overdraft", "LOG")]
    rep = sim.run(D3)
    assert rep["trade_reason"] == "raise_cash" and rep["status"] == "ok", rep["checks"]
    assert rep["orders"] and all(o["side"] == "sell" for o in rep["orders"])
    _trade(sim, D3)
    assert sim.broker.cash >= 0
    assert sim.state()["last_target"]["complete"] is False   # the target trade resumes as a repair


def test_large_overdraft_halts_but_the_held_engine_still_raises_cash(world, tmp_path):  # noqa: F811
    from alpha_bot.monitor.flags import HALT_FILE, write_flag
    from alpha_bot.monitor.heartbeat import equity_findings

    sim = _overdrawn(world, tmp_path, 0.05)
    f = equity_findings(sim.broker.get_account(), sim.broker.get_positions(), None)
    assert [(x.check, x.tier) for x in f] == [("equity_sanity", "HALT_SAFE")]
    write_flag(tmp_path / "state", HALT_FILE, {"since": str(D2), "alerts": ["equity_sanity"]})
    rep = sim.run(D3)
    assert rep["trade_reason"] == "raise_cash" and rep["status"] == "ok" and rep["monitor_hold"], rep["checks"]
    assert rep["orders"] and all(o["side"] == "sell" for o in rep["orders"])
    _trade(sim, D3)
    assert sim.broker.cash >= 0                                # so the monitor's clean checks can clear the hold
    assert not equity_findings(sim.broker.get_account(), sim.broker.get_positions(), None)
