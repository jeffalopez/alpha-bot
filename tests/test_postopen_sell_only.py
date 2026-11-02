"""The post-open pass completes the SELLS of a kill-switch flatten and of an F3 raise_cash (2026-11-03).

Alpaca PAPER expires most opening-auction limit orders (Mon 2026-11-02: 229 of 238;
research/topics/broker-alpaca-live.md).
Before this, the post-open pass skipped both trade reasons and the kill switch stopped it outright, so on paper an
emergency flatten or an overdraft cure could expire every morning and never complete. Now (`LiveEngine._postopen`):

- only their SELL legs (never a buy): the flatten sells everything still held toward its empty target; raise_cash
  sells exactly the rest of the cure its morning planned (`shadow.plan_cure_sells`);
- the kill switch still blocks every buy and every strategy order: ``halt`` stops any pass, ``flatten`` lets only a
  sell-only pass run, a flatten pass stands down once the switch is no longer ``flatten``;
- limits: the slot's (flatten: 5%) collar around the current price, never worse than the original collar around the
  prior close; a flatten sell beyond it gets a protective limit floored at 2× the collar (never a market order),
  beyond that it is skipped and recorded (the next morning's flatten re-plans it);
- the same ids / settlement wait / racer adoption / next-morning reconciliation as every pass.
"""
from __future__ import annotations

import shutil
from datetime import time

import pytest
from test_engine_budget_parity import OCT20, OCT21
from test_execution import world  # noqa: F401 - pytest fixture re-used
from test_postopen_paper_opg import AM, PO, _auction, _flags, _paper, _po_orders

from alpha_bot.core.types import Side
from alpha_bot.execution import postopen as po
from alpha_bot.execution.orders_policy import OrderPolicy, limit_price
from alpha_bot.execution.shadow import plan_cure_sells, postopen_limit
from alpha_bot.execution.state import state_path

OCT22 = OCT21.replace(day=22)
FLAT_COLLAR = 0.05                      # LiveConfig.flatten_collar_pct (the slots' collar policy)


def _held(world, tmp_path, **kw):  # noqa: F811
    """A slot fully invested on Oct 20 (normal auction), ready for Oct 21's morning."""
    sim = _paper(world, tmp_path, expire=False, **kw)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    sim.run(OCT20, PO)
    sim.broker.set_close(sim.close_of(OCT20))
    assert all(q > 0 for q in sim.broker.qty.values()) and len(sim.broker.qty) == 3
    return sim


def _flatten_morning(sim, monkeypatch, expire=True):
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    n = len(sim.broker.submitted)
    rep = sim.run(OCT21, AM)
    assert rep["trade_reason"] == "kill_switch_flatten" and rep["status"] == "ok", rep["checks"]
    assert all(o.side is Side.SELL for o in sim.broker.submitted[n:])
    rec = sim.state()["last_target"]["postopen"]
    assert rec["status"] == po.DUE and rec["symbols"] == [] and rec["sell_only"] == "kill_switch_flatten"
    assert sorted(rec["sells"]) == ["AAA", "BBB", "SPY"]
    assert po.blocker(sim.state(), str(OCT21)) is None                # gate / precheck / Mac fallback: due
    sim.broker.opg_expire = expire
    _auction(sim, OCT21)
    return n


def _no_buys_after(sim, n):
    assert not [o for o in sim.broker.submitted[n:] if o.side is Side.BUY]


# ====================================================================== pure pieces
def test_postopen_limit_flatten_gap_collar():
    prior, c = 100.0, FLAT_COLLAR
    inside = postopen_limit(Side.SELL, prior, 98.0, c, 2 * c)
    assert inside == postopen_limit(Side.SELL, prior, 98.0, c)        # inside the collar: unchanged
    lim, why = postopen_limit(Side.SELL, prior, 93.0, c, 2 * c)       # 7% gap down: widened protective limit
    assert why is None and lim == max(limit_price(Side.SELL, 93.0, c), limit_price(Side.SELL, prior, 2 * c))
    assert limit_price(Side.SELL, prior, 2 * c) <= lim < limit_price(Side.SELL, prior, c) and lim <= 93.0
    assert postopen_limit(Side.SELL, prior, 93.0, c)[0] is None       # without the widening: skipped
    lim, why = postopen_limit(Side.SELL, prior, 88.0, c, 2 * c)       # beyond even 2× the collar: skipped
    assert lim is None and "widened flatten limit" in why
    assert postopen_limit(Side.BUY, prior, 107.0, c, 2 * c)[0] is None   # the widening is never used for buys


def test_plan_cure_sells_sells_exactly_the_rest_never_short():
    pol = OrderPolicy("collar", 0.02)
    prices = {"A": 50.0, "B": 80.0}
    out = plan_cure_sells({"A": 10.0, "B": 5.0}, {"A": 4.0}, {"A": 20.0, "B": 3.0}, prices, 1e4, policy=pol,
                          open_sell_qty={"B": 1.0}, ref_prices={"A": 50.5, "B": 80.0})
    assert {o.symbol: o.qty for o, _ in out.legs} == {"A": 6.0, "B": 2.0}     # B: held 3 minus 1 open sell
    assert all(o.side is Side.SELL and s.limit_price >= limit_price(Side.SELL, prices[o.symbol], 0.02)
               for o, s in out.legs) and out.budget == 0.0 and not out.clipped
    gap = plan_cure_sells({"A": 10.0}, {}, {"A": 20.0}, prices, 1e4, policy=pol, ref_prices={"A": 45.0})
    assert not gap.legs and "not chasing the gap" in gap.skipped[0]["reason"]
    assert not plan_cure_sells({"A": 10.0}, {"A": 10.0}, {"A": 20.0}, prices, 1e4, policy=pol).legs


# ====================================================================== flatten
def test_flatten_with_every_opg_sell_expired_is_sold_after_the_open(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _held(world, tmp_path)
    n = _flatten_morning(sim, monkeypatch)
    assert all(q >= 1 for q in sim.broker.qty.values())              # the OPG sells all expired
    held = dict(sim.broker.qty)
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok" and rep["phase"] == "postopen", (rep.get("error"), rep["checks"])
    assert rep["postopen_sell_only"] == "kill_switch_flatten" and rep["kill_switch"] == "flatten"
    sells = _po_orders(sim, Side.SELL)
    assert {o.symbol: o.qty for o in sells} == pytest.approx(held)    # everything still held, no more (no short)
    _no_buys_after(sim, n)
    prior = sim.close_of(OCT20)
    assert all(o.limit_price >= limit_price(Side.SELL, prior[o.symbol], FLAT_COLLAR) - 1e-9 for o in sells)
    assert not sim.broker.qty and sim.broker.cash > 0
    st = sim.state()
    assert st["last_target"]["postopen"]["status"] == "submitted"
    assert not any(d.get("postopen") for d in st["decisions"] if d.get("fill_date") == str(OCT21))
    sim.broker.set_close(sim.close_of(OCT21))
    rep = sim.run(OCT22, AM)                                          # still flatten: nothing left to sell, clean
    assert rep["status"] == "ok" and rep["trade_reason"] == "kill_switch_flatten"
    assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"], rep["checks"]
    assert not rep["reconciliation"]["unknown_orders"] and not rep["orders"] and not _flags(tmp_path)
    assert len(rep["reconciliation"]["superseded_by_postopen"]) >= 3
    _no_buys_after(sim, n)


@pytest.mark.parametrize("gap, outcome", [(0.03, "plain"), (0.07, "widened"), (0.12, "skipped")])
def test_flatten_gap_beyond_the_collar(world, tmp_path, monkeypatch, gap, outcome):  # noqa: F811
    sim = _held(world, tmp_path)
    n = _flatten_morning(sim, monkeypatch)
    prior = sim.close_of(OCT20)
    px = prior["BBB"] * (1 - gap)
    sim.overrides["BBB"] = px
    sim.broker.prices["BBB"] = px
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok", rep["checks"]
    _no_buys_after(sim, n)
    bbb = [o for o in _po_orders(sim, Side.SELL) if o.symbol == "BBB"]
    floor2 = limit_price(Side.SELL, prior["BBB"], 2 * FLAT_COLLAR)
    if outcome == "skipped":
        assert not bbb and sim.broker.qty.get("BBB", 0) > 0
        reasons = {x["symbol"]: x["reason"] for x in rep["postopen"]["skipped"]}
        assert "widened flatten limit" in reasons["BBB"] and any("BBB skipped" in x for x in rep["notes"])
        sim.broker.set_close(sim.close_of(OCT21))
        rep = sim.run(OCT22, AM)                                      # the next flatten re-plans BBB, cleanly
        assert rep["trade_reason"] == "kill_switch_flatten" and rep["status"] == "ok", rep["checks"]
        assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"]
        assert [o["symbol"] for o in rep["orders"] if o["side"] == "sell"] == ["BBB"]
    else:
        assert len(bbb) == 1 and bbb[0].limit_price <= px + 1e-9 and bbb[0].limit_price >= floor2 - 1e-9
        assert bbb[0].order_type == "limit" and "BBB" not in sim.broker.qty     # a protective limit, not market
        widened = [x for x in rep["plan"]["notes"] if x.startswith("flatten BBB")]
        assert bool(widened) == (outcome == "widened")
        if outcome == "plain":
            assert bbb[0].limit_price >= limit_price(Side.SELL, prior["BBB"], FLAT_COLLAR) - 1e-9


def test_flatten_pass_reruns_and_a_racer_add_no_duplicates(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _held(world, tmp_path, fill_now=False)
    n = _flatten_morning(sim, monkeypatch)
    sp = state_path(tmp_path / "state", sim.strategy)
    stale = tmp_path / "stale.json"
    shutil.copy(sp, stale)
    assert sim.run(OCT21, PO)["status"] == "ok"
    k = len(sim.broker.submitted)
    assert k > n and sim.run(OCT21, PO)["status"] == "noop"          # finished: never repeated
    assert sim.run(OCT21, time(10, 15))["status"] == "noop"
    shutil.copy(stale, sp)                                            # a racer on the stale state
    rep = sim.run(OCT21, time(10, 16))
    assert rep["status"] == "ok" and len(sim.broker.submitted) == k and "adopted" in rep["postopen"]["why"]
    ids = [o.client_order_id for o in sim.broker.submitted]
    assert len(ids) == len(set(ids))
    _no_buys_after(sim, n)
    sim.broker.fill_at_open(sim.open_of(OCT21), tif="day")
    sim.broker.set_close(sim.close_of(OCT21))
    rep = sim.run(OCT22, AM, execute=False)
    assert rep["status"] == "ok" and not rep["reconciliation"]["unknown_orders"], rep["checks"]


# ====================================================================== the kill switch still blocks every buy
def test_kill_switch_halt_stops_a_flatten_pass(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _held(world, tmp_path)
    _flatten_morning(sim, monkeypatch)
    n = len(sim.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "noop" and "kill switch = halt" in rep["reason"]
    assert len(sim.broker.submitted) == n


def test_flatten_pass_stands_down_once_the_switch_is_cleared(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _held(world, tmp_path)
    _flatten_morning(sim, monkeypatch)
    n = len(sim.broker.submitted)
    monkeypatch.delenv("ALPHA_BOT_KILL_SWITCH")
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok" and rep["postopen"]["status"] == "skipped" and len(sim.broker.submitted) == n
    assert po.blocker(sim.state(), str(OCT21)) is not None           # final: the gate stops calling it due


def test_kill_switch_flatten_blocks_a_normal_pass_no_buys(world, tmp_path, monkeypatch):  # noqa: F811
    sim = _paper(world, tmp_path)                                     # bootstrap, every OPG buy expires
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    n = len(sim.broker.submitted)
    for ks in ("flatten", "halt"):
        monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", ks)
        rep = sim.run(OCT20, PO)
        assert rep["status"] == "noop" and f"kill switch = {ks}" in rep["reason"]
        assert len(sim.broker.submitted) == n
    # a forged record can't turn a normal pass into a sell-only one: the trade reason must match too
    st = sim.state()
    st["last_target"]["postopen"]["sell_only"] = "kill_switch_flatten"
    state_path(tmp_path / "state", sim.strategy).write_text(__import__("json").dumps(st))
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    assert sim.run(OCT20, PO)["status"] == "noop" and len(sim.broker.submitted) == n


# ====================================================================== raise_cash: exactly the cure
def test_raise_cash_with_expired_sells_sells_exactly_the_cure(world, tmp_path):  # noqa: F811
    sim = _held(world, tmp_path)
    sim.broker.cash = -0.01 * sim.broker.equity()                     # an overdraft (any cause)
    n = len(sim.broker.submitted)
    rep = sim.run(OCT21, AM)
    assert rep["trade_reason"] == "raise_cash" and rep["status"] == "ok", rep["checks"]
    cure = {o.symbol: o.qty for o in sim.broker.submitted[n:]}
    assert cure and all(o.side is Side.SELL for o in sim.broker.submitted[n:])
    rec = sim.state()["last_target"]["postopen"]
    assert rec["sell_only"] == "raise_cash" and rec["cure"] == cure and rec["symbols"] == []
    sim.broker.opg_expire = True
    _auction(sim, OCT21)
    held = dict(sim.broker.qty)
    assert sim.broker.cash < 0                                        # the cure expired: still overdrawn
    rep = sim.run(OCT21, PO)
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    assert {o.symbol: o.qty for o in _po_orders(sim)} == cure          # exactly the cure, sells only
    _no_buys_after(sim, n)
    assert all(sim.broker.qty[s] == pytest.approx(held[s] - q) for s, q in cure.items())
    assert sim.broker.cash >= 0
    sim.broker.set_close(sim.close_of(OCT21))
    rep = sim.run(OCT22, AM)            # reconciles cleanly, exactly as if the auction had filled the cure
    assert rep["status"] == "ok" and rep["trade_reason"] is None, (rep["trade_reason"], rep["checks"])
    assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"]
    assert not rep["reconciliation"]["unknown_orders"] and not rep["reconciliation"]["collar_unfilled"]
    assert len(rep["reconciliation"]["superseded_by_postopen"]) == len(cure) and not _flags(tmp_path)
    assert sim.state()["last_target"]["complete"] is True


def test_raise_cash_partial_fill_sells_only_the_rest(world, tmp_path):  # noqa: F811
    sim = _held(world, tmp_path)
    sim.broker.cash = -0.01 * sim.broker.equity()
    n = len(sim.broker.submitted)
    sim.run(OCT21, AM)
    cure = {o.symbol: o.qty for o in sim.broker.submitted[n:]}
    s0 = next(iter(cure))
    sim.broker.opg_expire = True
    _auction(sim, OCT21, partial={s0: 0.5})
    morning = sum(o["filled_qty"] for o in sim.broker.orders.values()
                  if o["symbol"] == s0 and o["side"] == "sell" and o["tif"] == "opg")
    sim.run(OCT21, PO)
    got = {o.symbol: o.qty for o in _po_orders(sim)}
    assert got[s0] == pytest.approx(cure[s0] - morning) and morning + got[s0] == pytest.approx(cure[s0])
    _no_buys_after(sim, n)
