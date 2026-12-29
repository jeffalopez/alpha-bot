"""The generalized post-open pass (2026-11-03) on Alpaca PAPER's real opening behaviour.

Mon 2026-11-02, first execute day (research/topics/broker-alpaca-live.md, probe 2026-11-02, grade A): 229 of 238 OPG
LIMIT orders across 7 slots EXPIRED unfilled, most with the day's open inside their limit (paper has no real
auction). The post-open pass only topped up the buying-power-clipped remainder, so slot2 stayed ~96% cash and the
next morning's repair would send OPG again and expire again. Now the pass completes every leg the morning's orders
didn't fill. These tests drive the real `LiveEngine` on a `FakeBroker(opg_expire=...)`:

- bootstrap with every OPG leg expiring → the pass buys everything within cash, the next morning reconciles cleanly;
- partial OPG fills → only the remainder; a price beyond the original collar → the leg is skipped with its reason;
- a rotation with expired sells AND buys → sells first, cash never negative, the buys funded by the filled sells;
- reruns / a racing runner on a stale state → no duplicate orders;
- the pure pieces (`shadow.postopen_limit`, `live.current_price`, the fake's expiry modes) and the day lab's exit
  repair when its OPG sell expires.
"""
from __future__ import annotations

import shutil
from datetime import UTC, date, datetime, time

import pandas as pd
import pytest
from test_engine_budget_parity import C2, D1, D2, OCT20, OCT21
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import postopen as po
from alpha_bot.execution import telemetry
from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import BP_SAFETY, current_price
from alpha_bot.execution.orders_policy import limit_price
from alpha_bot.execution.shadow import postopen_limit
from alpha_bot.execution.state import state_path
from alpha_bot.strategies.signal import SignalStrategy, register_signal

AM, PO = time(9, 0), time(9, 45)
NY = po.NY


@register_signal
class _TestThreeWay(SignalStrategy):
    """Test-only: 32% each in AAA, BBB, SPY (monthly)."""
    name = "test_po_three_way"
    rebalance = "monthly"
    default_params = {"w": 0.32}

    def weights(self, data, fundamentals=None):
        return pd.DataFrame(self.params["w"], index=data.index, columns=data.symbols)


def _paper(world, tmp_path, strategy="test_po_three_way", symbols=("AAA", "BBB", "SPY"), params=None, m=4,  # noqa: F811
           expire=True, fill_now=True, quotes=True, overrides=None):
    sim = Sim(world, tmp_path, strategy=strategy, params=params or {}, order_policy=C2, slippage_bps=0.0,
              symbols=list(symbols))
    sim.broker = FakeBroker(cash=100_000.0, margin_multiplier=m, opg_expire=expire, fill_day_on_submit=fill_now,
                            assets={s: AssetInfo(s, True, True, f"{s} ETF") for s in world})
    sim.overrides = dict(overrides or {})
    if quotes:
        def latest_quotes(syms, **_kw):
            ts = sim.broker.now.astimezone(UTC).isoformat()
            out = {}
            for s in syms:
                p = sim.overrides.get(s, sim.broker.prices.get(s))
                if p:
                    out[s] = {"bid": p * 0.9999, "ask": p * 1.0001, "ts": ts}
            return out
        sim.data.latest_quotes = latest_quotes
    return sim


def _auction(sim: Sim, d: date, partial=None) -> None:
    sim.broker.now = datetime.combine(d, time(9, 30), NY)
    sim.broker.fill_at_open(sim.open_of(d), partial=partial)


def _po_orders(sim: Sim, side: Side | None = None) -> list[OrderRequest]:
    return [o for o in sim.broker.submitted if po.is_postopen_cid(o.client_order_id)
            and (side is None or o.side is side)]


def _invested(sim: Sim) -> float:
    b = sim.broker
    return sum(q * b.prices[s] for s, q in b.qty.items()) / b.equity()


def _flags(tmp_path) -> set[str]:
    d = tmp_path / "state"
    return {f for f in ("HALT_SAFE", "DEGRADE") if (d / f).exists()}


# ====================================================================== pure pieces
def test_postopen_limit_two_collars_and_the_gap_skip():
    prior = 100.0
    lim, why = postopen_limit(Side.BUY, prior, 99.0, 0.02)          # price fell: collar around the current price
    assert why is None and lim == limit_price(Side.BUY, 99.0, 0.02) < limit_price(Side.BUY, prior, 0.02)
    lim, why = postopen_limit(Side.BUY, prior, 101.5, 0.02)         # inside: capped at the original collar
    assert why is None and lim == limit_price(Side.BUY, prior, 0.02)
    lim, why = postopen_limit(Side.BUY, prior, 102.5, 0.02)         # beyond the original collar: never chase
    assert lim is None and "not chasing the gap" in why
    lim, why = postopen_limit(Side.SELL, prior, 101.0, 0.02)
    assert why is None and lim == limit_price(Side.SELL, 101.0, 0.02) > limit_price(Side.SELL, prior, 0.02)
    lim, why = postopen_limit(Side.SELL, prior, 99.0, 0.02)
    assert why is None and lim == limit_price(Side.SELL, prior, 0.02)
    assert postopen_limit(Side.SELL, prior, 97.5, 0.02)[0] is None
    for unknown in (None, 0.0, float("nan")):                       # no price: the original collar alone
        assert postopen_limit(Side.BUY, prior, unknown, 0.05) == (limit_price(Side.BUY, prior, 0.05), None)


def test_current_price_prefers_a_fresh_tight_quote_then_the_last_trade():
    o = datetime(2026, 11, 2, 9, 30, tzinfo=NY)
    fresh, stale = "2026-11-02T14:45:01.123456789Z", "2026-11-02T14:29:00Z"
    assert current_price({"quote_bid": 99.0, "quote_ask": 101.0, "quote_ts": fresh}, o) == pytest.approx(100.0)
    wide = {"quote_bid": 90.0, "quote_ask": 110.0, "quote_ts": fresh}
    assert current_price(wide, o) is None
    assert current_price({**wide, "last": 101.0, "last_ts": fresh}, o) == 101.0
    assert current_price({"quote_bid": 99.0, "quote_ask": 101.0, "quote_ts": stale}, o) is None
    assert current_price({"quote_bid": 0.0, "quote_ask": 101.0, "quote_ts": fresh}, o) is None    # one-sided
    assert current_price({"last": 5.0, "last_ts": stale}, o) is None
    assert current_price(None, o) is None and current_price({"quote_bid": "x"}, o) is None


def test_fake_broker_opg_expiry_modes():
    now = datetime(2026, 11, 2, 9, 0, tzinfo=NY)

    def run(**kw):
        b = FakeBroker(cash=1e6, prices={"A": 10.0, "B": 10.0}, now=now, **kw)
        for s in ("A", "B"):
            b.submit_order(OrderRequest(s, 10, Side.BUY, "opg", f"x-{s}-l", "limit", 10.2))
        b.submit_order(OrderRequest("A", 1, Side.BUY, "opg", "x-A-m"))
        b.fill_at_open({"A": 10.0, "B": 10.0})
        return {o["client_order_id"]: o["status"] for o in b.orders.values()}
    assert set(run().values()) == {"filled"}
    assert run(opg_expire=True) == {"x-A-l": "expired", "x-B-l": "expired", "x-A-m": "filled"}
    assert run(opg_expire={"B"}) == {"x-A-l": "filled", "x-B-l": "expired", "x-A-m": "filled"}
    assert run(opg_expire=True, opg_expire_market=True)["x-A-m"] == "expired"
    assert run(opg_expire=0.0) == run() and run(opg_expire=1.0) == run(opg_expire=True)
    b = FakeBroker(cash=1e6, prices={"A": 10.0}, now=datetime(2026, 11, 2, 9, 45, tzinfo=NY), fill_day_on_submit=True)
    b.submit_order(OrderRequest("A", 3, Side.BUY, "day", "y-1", "limit", 10.5))
    b.submit_order(OrderRequest("A", 3, Side.BUY, "day", "y-2", "limit", 9.5))     # not marketable: stays open
    assert [o["status"] for o in b.orders.values()] == ["filled", "accepted"] and b.qty["A"] == 3


def test_postopen_sells_are_postopen_in_telemetry_and_ids():
    assert po.is_postopen_cid("ab-20261102-x-SPY-bp") and po.is_postopen_cid("ab-20261102-x-SPY-sp")
    assert not po.is_postopen_cid("ab-20261102-x-SPY-sw") and not po.is_postopen_cid("ab-20261102-x-SPY-bf")
    assert telemetry.phase_of({"client_order_id": "ab-20261102-x-SPY-sp"}) == "postopen"


# ====================================================================== bootstrap, every OPG leg expiring
def test_bootstrap_with_every_opg_leg_expired_is_bought_after_the_open(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path)
    rep = sim.run(OCT20, AM)
    assert rep["trade_reason"] == "bootstrap" and "bp_clipped" not in rep
    rec = sim.state()["last_target"]["postopen"]
    assert rec == {"status": po.DUE, "symbols": ["AAA", "BBB", "SPY"], "sells": []}
    assert po.blocker(sim.state(), str(OCT20)) is None               # the gate says due without any clip
    _auction(sim, OCT20)
    assert all(q < 1 for q in sim.broker.qty.values())             # only the fractional `day` legs filled
    assert all(o["status"] == "expired" for o in sim.broker.orders.values() if o["tif"] == "opg")
    cash = sim.broker.cash
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok" and rep["phase"] == "postopen", (rep.get("error"), rep["checks"])
    buys = _po_orders(sim, Side.BUY)
    assert sorted(o.symbol for o in buys) == ["AAA", "BBB", "SPY"] and not _po_orders(sim, Side.SELL)
    assert sum(o.qty * o.limit_price for o in buys) <= cash * (1 - BP_SAFETY) + 1e-6       # never borrow
    prior = sim.close_of(sim.prev_session(OCT20))
    assert all(o.limit_price <= limit_price(Side.BUY, prior[o.symbol], 0.02) + 1e-9 for o in buys)
    assert all(o["status"] == "filled" for o in sim.broker.orders.values() if o["tif"] == "day")
    assert sim.broker.cash >= 0 and _invested(sim) > 0.94
    st = sim.state()
    assert st["last_target"]["postopen"]["status"] == "submitted" and st["last_target"]["bp_clipped"] is False
    sup = [c for c, it in st["pending"]["orders"].items() if it.get("superseded_by")]
    assert len(sup) == len([o for o in sim.broker.orders.values() if o["tif"] == "opg"])
    rows = [r for r in telemetry.load(tmp_path / "reports")["orders"].values() if r.get("phase") == "postopen"]
    assert len(rows) == 3                                            # telemetry: one postopen row per order
    sim.broker.set_close(sim.close_of(OCT20))
    rep = sim.run(OCT21, AM)                                         # the next morning reconciles cleanly
    assert rep["status"] == "ok" and rep["trade_reason"] is None, (rep["trade_reason"], rep["notes"])
    assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"]
    assert len(rep["reconciliation"]["superseded_by_postopen"]) == len(sup)
    assert not rep["reconciliation"]["collar_unfilled"] and not rep["alerts"]
    assert sim.state()["last_target"]["complete"] is True and sim.state()["collar_misses"] == 0
    assert not _flags(tmp_path)


def test_partial_opg_fills_buy_only_the_remainder(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path, expire={"BBB"})
    sim.run(OCT20, AM)
    planned = {o.symbol: o.qty for o in sim.broker.submitted if o.time_in_force == "opg"}
    _auction(sim, OCT20, partial={"AAA": 0.4})                         # AAA 40% filled, BBB expired, SPY filled
    held = dict(sim.broker.qty)
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok"
    buys = {o.symbol: o.qty for o in _po_orders(sim, Side.BUY)}
    assert set(buys) == {"AAA", "BBB"}, buys                            # SPY filled: nothing to do
    assert buys["AAA"] == pytest.approx(planned["AAA"] - held["AAA"], abs=1.01)
    assert buys["BBB"] == pytest.approx(planned["BBB"], abs=1.01)
    sim.broker.set_close(sim.close_of(OCT20))
    rep = sim.run(OCT21, AM)
    assert rep["trade_reason"] is None and sim.state()["last_target"]["complete"] is True
    assert not rep["reconciliation"]["collar_unfilled"]


@pytest.mark.parametrize("gap, skipped", [(0.015, False), (0.03, True)])
def test_a_price_beyond_the_original_collar_is_skipped_with_its_reason(world, tmp_path, gap, skipped):  # noqa: F811
    sim = _paper(world, tmp_path)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    prior = sim.close_of(sim.prev_session(OCT20))
    sim.overrides["BBB"] = prior["BBB"] * (1 + gap)
    sim.broker.prices["BBB"] = prior["BBB"] * (1 + gap)
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "ok"
    syms = {o.symbol for o in _po_orders(sim, Side.BUY)}
    reasons = {x["symbol"]: x["reason"] for x in rep["postopen"]["skipped"]}
    if skipped:
        assert syms == {"AAA", "SPY"} and "not chasing the gap" in reasons["BBB"]
        assert any("BBB skipped" in n for n in rep["notes"])
        assert not sim.state()["pending"]["orders"][next(c for c in sim.state()["pending"]["orders"]
                                                         if c.endswith("BBB-bw"))].get("superseded_by")
        sim.broker.set_close(sim.close_of(OCT20))
        rep = sim.run(OCT21, AM)                                     # repaired the next morning, as before
        assert rep["trade_reason"] == "repair" and "BBB" in {o["symbol"] for o in rep["orders"]}
    else:
        assert syms == {"AAA", "BBB", "SPY"} and not reasons
        bbb = next(o for o in _po_orders(sim, Side.BUY) if o.symbol == "BBB")
        assert bbb.limit_price == limit_price(Side.BUY, prior["BBB"], 0.02)       # capped at the original collar


def test_no_quotes_falls_back_to_the_prior_close_collar(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path, quotes=False)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    sim.run(OCT20, PO)
    prior = sim.close_of(sim.prev_session(OCT20))
    assert {o.symbol: o.limit_price for o in _po_orders(sim)} == {
        s: limit_price(Side.BUY, prior[s], 0.02) for s in ("AAA", "BBB", "SPY")}


# ====================================================================== a rotation day: sells first
def _rotation(world, tmp_path, fill_now=True):  # noqa: F811
    sim = _paper(world, tmp_path, strategy="test_monthly_alternating", symbols=("AAA", "BBB"), params={"w": 0.97},
                 expire=False, fill_now=fill_now)
    sim.run(OCT20, AM)                                               # bootstrap BBB with a normal auction
    _auction(sim, OCT20)
    sim.run(OCT20, PO)
    for d in (OCT21, *[x for x in pd.bdate_range(OCT21, D1, inclusive="neither").date]):
        sim.broker.set_close(sim.close_of(sim.prev_session(d)))
        sim.run(d, AM)
        _auction(sim, d)
        sim.run(d, PO)
    sim.broker.set_close(sim.close_of(sim.prev_session(D1)))
    rep = sim.run(D1, AM)                                            # Nov 2: BBB 97% → AAA 97%
    assert rep["trade_reason"] == "rebalance_day"
    sim.broker.opg_expire = True                                     # paper: every OPG leg expires
    _auction(sim, D1)
    assert "AAA" not in sim.broker.qty and sim.broker.qty["BBB"] > 0
    return sim


def test_rotation_with_expired_sells_and_buys_sells_first_and_never_borrows(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path)
    seen = []
    real = sim.broker.submit_order

    def spy(order):
        oid = real(order)
        seen.append((order.side, order.symbol, sim.broker.cash))
        assert sim.broker.cash >= -1e-6 and min(sim.broker.qty.values(), default=0.0) >= 0
        return oid
    sim.broker.submit_order = spy
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    assert [(s.value, x) for s, x, _ in seen] == [("sell", "BBB"), ("buy", "AAA")]       # sells first
    assert "BBB" not in sim.broker.qty and _invested(sim) > 0.93 and sim.broker.cash >= 0
    st = sim.state()
    assert st["last_target"]["postopen"]["status"] == "submitted"
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM)
    assert rep["status"] == "ok" and not rep["reconciliation"]["unknown_orders"]
    assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"] and not _flags(tmp_path)


def test_rotation_whose_sell_does_not_fill_in_time_buys_only_from_cash(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, fill_now=False)
    cash = sim.broker.cash
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok"
    sells, buys = _po_orders(sim, Side.SELL), _po_orders(sim, Side.BUY)
    assert [o.symbol for o in sells] == ["BBB"] and sells[0].qty <= sim.broker.qty["BBB"] + 1e-9   # no short
    assert sum(o.qty * o.limit_price for o in buys) <= cash * (1 - BP_SAFETY) + 1e-6           # unfilled sell funds 0
    assert sim.state()["last_target"]["bp_clipped"] is True                                  # rest: the repair


# ====================================================================== idempotency: reruns and racers
def test_reruns_and_a_racer_on_a_stale_state_add_no_duplicates(world, tmp_path):  # noqa: F811
    sim = _paper(world, tmp_path, fill_now=False)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    sp = state_path(tmp_path / "state", sim.strategy)
    stale = tmp_path / "stale.json"
    shutil.copy(sp, stale)                                            # a checkout taken before the pass pushed
    assert sim.run(OCT20, PO)["status"] == "ok"
    n = len(sim.broker.submitted)
    assert n > 0 and sim.run(OCT20, PO)["status"] == "noop"           # finished: never repeated
    assert sim.run(OCT20, time(10, 15))["status"] == "noop"           # the Mac fallback / a late cron
    winner = sp.read_text()
    shutil.copy(stale, sp)                                           # the racer runs on the stale state
    rep = sim.run(OCT20, time(10, 16))
    assert rep["status"] == "ok" and len(sim.broker.submitted) == n   # adopted, nothing submitted
    assert "adopted" in rep["postopen"]["why"]
    ids = [o.client_order_id for o in sim.broker.submitted]
    assert len(ids) == len(set(ids))
    for text in (winner, sp.read_text()):                             # whichever push wins, Tuesday reconciles
        sp.write_text(text)
        sim.broker.fill_at_open(sim.open_of(OCT20), tif="day")
        sim.broker.set_close(sim.close_of(OCT20))
        rep = sim.run(OCT21, AM, execute=False)
        assert rep["status"] == "ok" and not rep["reconciliation"]["unknown_orders"], rep["checks"]


# ====================================================================== day lab: an expired OPG exit
def test_daylab_expired_opg_exit_is_sold_at_market_by_the_repair_run(tmp_path):
    from datetime import timedelta

    from test_daylab import EST_DAY, FakeLabData, _enter_and_fill, history, make_lab, ny, utc

    nxt = EST_DAY + timedelta(days=1)
    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(EST_DAY, 15, 20))
    data = FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": 0.01}))
    lab = make_lab(tmp_path, b, data)
    _enter_and_fill(b, lab)
    held = b.qty["QQQ"]
    b.now = utc(nxt, 13, 50)                                          # 08:50 EST: OPG sells (market)
    lab.run()
    assert sum(o.qty for o in b.submitted if o.side is Side.SELL and o.time_in_force == "opg") == held
    b.opg_expire, b.opg_expire_market = True, True                    # paper: the OPG exit expires unfilled
    b.now = ny(nxt, 9, 30)
    b.fill_auction({"QQQ": 101.0}, "opg")
    assert b.qty["QQQ"] == held
    b.now = utc(nxt, 14, 45)                                          # the 09:45 EST repair run
    rep = lab.run("repair")
    assert rep["status"] == "ok"
    mk = [o for o in b.submitted if o.side is Side.SELL and o.time_in_force == "day"]
    assert sum(o.qty for o in mk) == pytest.approx(held)
    kinds = {e["kind"]: e["level"] for e in rep["events"]}
    assert kinds.get("opg_unfilled_exit") == "info" and "held_past_open" not in kinds, kinds
    b.fill_auction({"QQQ": 101.2}, "day")
    assert "QQQ" not in b.qty


def test_buys_scaled_to_cash_without_a_limit_clip_still_leave_the_trade_for_repair(world, tmp_path):  # noqa: F811
    """Review 2026-11-02: the planner scales the buys to the cash at hand (the rotation's sell hasn't filled yet)
    and, with the current price ~3% under the prior close, the smaller limit reserve fits the budget, so the
    limit clip reports nothing. The scaled buy still supersedes the expired morning leg: without counting the
    scale as a clip the next morning saw every order filled, called the trade complete and never bought the rest."""
    sim = _rotation(world, tmp_path, fill_now=False)
    prior = sim.close_of(sim.prev_session(D1))
    sim.overrides["AAA"] = prior["AAA"] * 0.97
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok"
    buys = _po_orders(sim, Side.BUY)
    assert [o.symbol for o in buys] == ["AAA"] and rep["plan"]["clip"] is None      # no limit clip ...
    assert any("scaled" in n for n in rep["plan"]["notes"])                         # ... but scaled to cash
    assert sim.state()["last_target"]["bp_clipped"] is True
    sim.broker.fill_at_open({"AAA": sim.overrides["AAA"], "BBB": sim.broker.prices["BBB"]}, tif="day")  # fills later
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM, execute=False)
    assert rep["trade_reason"] == "repair" and "AAA" in {o["symbol"] for o in rep["orders"] if o["side"] == "buy"}


def test_one_rejected_postopen_order_does_not_block_the_pass_and_is_retried(world, tmp_path):  # noqa: F811
    """Review 2026-12-20 (bug C): a 422 about ONE post-open order stopped the legs after it. The others now go out;
    the pass still ends as an error ("submitting"), so the next run retries that leg once, with no duplicates."""
    from alpha_bot.execution.base import BrokerError

    sim = _paper(world, tmp_path)
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    plan = sim.run(OCT20, PO, execute=False)
    bad = plan["orders"][0]["symbol"]                    # the first leg of the pass
    real, on = sim.broker.submit_order, [True]

    def submit(order):
        if on[0] and order.symbol == bad:
            raise BrokerError('{"code":42210000,"message":"invalid limit_price: sub-penny increment"}', 422)
        return real(order)

    sim.broker.submit_order = submit
    rep = sim.run(OCT20, PO)
    assert rep["status"] == "error" and list(rep["order_rejected"]) == [bad]
    assert sorted(o.symbol for o in _po_orders(sim, Side.BUY)) == sorted({"AAA", "BBB", "SPY"} - {bad})
    lt = sim.state()["last_target"]
    assert lt["postopen"]["status"] == po.SUBMITTING and lt["bp_clipped"] is True
    on[0] = False
    rep = sim.run(OCT20, time(10, 45))
    assert rep["status"] == "ok" and rep["postopen"]["status"] == "submitted"
    assert sorted(o.symbol for o in _po_orders(sim, Side.BUY)) == ["AAA", "BBB", "SPY"]
    assert sim.broker.cash >= 0


# ====================================================================== the top-up pass (2026-12-22)
# 2026-11-30 slot2 (a switch, sells filling up to 304 s late): the pass's buys were scaled x0.54 and 43% of the
# account sat in cash overnight. A pass that clipped its buys or left its own sells open now makes the slot due for
# ONE top-up pass (leg "q") from its start + po.TOPUP_DELAY, buys only, within the cash then at hand.
def _target_qty(sim: Sim, sym: str) -> float:
    lt = sim.state()["last_target"]
    prior = sim.close_of(sim.prev_session(D1))
    return lt["weights"][sym] * sim.broker.equity() / prior[sym]


def _late_fills(sim: Sim) -> None:
    """The pass's day orders (its late sell, its scaled buy) trade after it ended, at the current prices."""
    sim.broker.fill_at_open(dict(sim.broker.prices), tif="day")


def test_late_sells_then_one_topup_pass_ends_the_day_fully_invested(world, tmp_path):  # noqa: F811
    """The slot2-like case: the first pass's sell fills after its buys were budgeted (cash idle); the top-up pass
    re-reads the account and buys the rest; the next morning reconciles and has nothing to repair."""
    sim = _rotation(world, tmp_path, fill_now=False)
    rep = sim.run(D1, PO)                                              # 09:45: sell BBB, buy AAA from cash only
    assert rep["status"] == "ok"
    rec = sim.state()["last_target"]["postopen"]
    assert rec["status"] == po.TOPUP and rec["pass1"]["clipped"] is True and rec["pass1"]["sells_open"]
    assert datetime.fromisoformat(rec["topup_after"]) == datetime.combine(D1, PO, NY) + po.TOPUP_DELAY
    assert po.blocker(sim.state(), str(D1)) is None                    # due (an open status) ...
    assert "not before 10:00" in po.blocker(sim.state(), str(D1), datetime.combine(D1, time(9, 55), NY))
    first = [o.client_order_id for o in sim.broker.submitted]
    _late_fills(sim)                                                   # the sell fills late: the cash is there now
    assert "BBB" not in sim.broker.qty and _invested(sim) < 0.5
    early = sim.run(D1, time(9, 55))                                   # ... not before its time
    assert early["status"] == "noop" and len(sim.broker.submitted) == len(first)
    cash = sim.broker.cash
    rep = sim.run(D1, time(10, 5))                                     # the top-up pass
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    new = [o for o in sim.broker.submitted if o.client_order_id not in first]
    assert new and all(o.side is Side.BUY and o.client_order_id.endswith(f"-b{po.TOPUP_LEG}") for o in new)
    assert {o.symbol for o in new} == {"AAA"}
    assert sum(o.qty * o.limit_price for o in new) <= cash * (1 - BP_SAFETY) + 1e-6           # never borrow
    ids = [o.client_order_id for o in sim.broker.submitted]
    assert len(ids) == len(set(ids))                                   # never collides with the first pass
    st = sim.state()
    rec = st["last_target"]["postopen"]
    assert rec["status"] == "submitted" and rec["round"] == 2 and st["last_target"]["bp_clipped"] is False
    assert set(rec["pass1"]["orders"]) < set(rec["orders"])
    assert all(st["pending"]["orders"][o.client_order_id]["leg"] == po.TOPUP_LEG for o in new)
    tq = _target_qty(sim, "AAA")
    _late_fills(sim)
    assert sim.broker.cash >= 0 and min(sim.broker.qty.values()) >= 0 and _invested(sim) > 0.93
    assert sim.broker.qty["AAA"] <= tq * 1.001                         # never above the target
    for at in (time(10, 20), time(10, 40)):                            # at most one extra pass per fill day
        assert sim.run(D1, at)["status"] == "noop"
    assert len(sim.broker.submitted) == len(ids)
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM)                                              # the next morning accepts the q fills
    assert rep["status"] == "ok" and not rep["reconciliation"]["unknown_orders"], rep["checks"]
    assert next(c for c in rep["checks"] if c["name"] == "reconciliation")["ok"] and not _flags(tmp_path)
    assert rep["trade_reason"] is None, rep["notes"]                  # nothing left to repair


def test_fully_funded_first_pass_has_no_topup(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, fill_now=True)                   # the sell fills at once: buys unclipped
    assert sim.run(D1, PO)["status"] == "ok"
    rec = sim.state()["last_target"]["postopen"]
    assert rec["status"] == "submitted" and "pass1" not in rec and "topup_after" not in rec
    n = len(sim.broker.submitted)
    for at in (time(10, 5), time(10, 20)):
        rep = sim.run(D1, at, phase="postopen")
        assert rep["status"] == "noop" and "already ran" in rep["reason"]
    assert len(sim.broker.submitted) == n
    assert not any(o.client_order_id.endswith(f"-b{po.TOPUP_LEG}") for o in sim.broker.submitted)


def test_topup_that_still_lacks_cash_is_final_and_left_for_the_repair(world, tmp_path):  # noqa: F811
    """The sell never fills: the top-up finds no new cash, buys only within what there is, and ends final (one
    extra pass at most); the trade stays clipped for the next morning's repair."""
    sim = _rotation(world, tmp_path, fill_now=False)
    sim.run(D1, PO)
    assert sim.state()["last_target"]["postopen"]["status"] == po.TOPUP
    cash = sim.broker.cash
    rep = sim.run(D1, time(10, 5))
    assert rep["status"] == "ok"
    new = [o for o in sim.broker.submitted if o.client_order_id.endswith(f"-b{po.TOPUP_LEG}")]
    assert sum(o.qty * o.limit_price for o in new) <= cash * (1 - BP_SAFETY) + 1e-6
    lt = sim.state()["last_target"]
    assert lt["postopen"]["status"] in ("submitted", "none") and lt["postopen"]["round"] == 2
    assert lt["bp_clipped"] is True
    n = len(sim.broker.submitted)
    assert sim.run(D1, time(10, 30))["status"] == "noop" and len(sim.broker.submitted) == n
    assert sim.broker.cash >= 0 and min(sim.broker.qty.values()) >= 0
    for oid in list(sim.broker.orders):                               # day orders expire at the close
        sim.broker.cancel_order(oid)
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM, execute=False)
    assert rep["status"] == "ok" and rep["trade_reason"] == "repair", rep["checks"]


def test_a_buy_the_topup_skips_is_repaired_the_next_morning(world, tmp_path):  # noqa: F811
    """2026-12-29: pass 1 bought a little AAA (its filled order supersedes the morning's leg), AAA then ran past the
    collar and the top-up skipped the rest: the trade was called complete at ~3% invested until the next decision."""
    sim = _rotation(world, tmp_path, fill_now=False)
    sim.run(D1, PO)
    _late_fills(sim)
    sim.overrides["AAA"] = sim.close_of(sim.prev_session(D1))["AAA"] * 1.03
    rep = sim.run(D1, time(10, 5))
    lt = sim.state()["last_target"]
    assert rep["status"] == "ok" and lt["postopen"]["short"] == ["AAA"] and lt["bp_clipped"] is True
    assert not po.topped_up(tmp_path / "reports", str(D1))             # the monitor must not call it bought
    sim.overrides.clear()
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM)
    assert rep["trade_reason"] == "repair" and {(o["symbol"], o["side"]) for o in rep["orders"]} == {("AAA", "buy")}


def test_a_skipped_buy_the_morning_clip_cut_to_nothing_is_repaired(world, tmp_path):  # noqa: F811
    """No cash before the sells fill: the clip drops the AAA buy entirely, so nothing is pending for it; the pass then
    skips it (gap). Only the skip says the trade is short."""
    sim = _paper(world, tmp_path, strategy="test_monthly_alternating", symbols=("AAA", "BBB"), params={"w": 0.97},
                 expire=False)
    prev = sim.prev_session(D1)
    for d in (OCT20, OCT21, prev):
        sim.broker.set_close(sim.close_of(sim.prev_session(d)))
        sim.run(d, AM)
        _auction(sim, d)
        sim.run(d, PO)
    sim.broker.set_close(sim.close_of(prev))
    sim.broker.cash = 0.5
    rep = sim.run(D1, AM)
    assert {o["side"] for o in rep["orders"]} == {"sell"} and rep["bp_clipped"]
    _auction(sim, D1)
    sim.overrides["AAA"] = sim.close_of(prev)["AAA"] * 1.03
    rep = sim.run(D1, PO)
    assert rep["status"] == "ok" and rep["orders"] == [] and _invested(sim) == 0
    assert sim.state()["last_target"]["bp_clipped"] is True
    sim.overrides.clear()
    sim.broker.set_close(sim.close_of(D1))
    assert sim.run(D2, AM)["trade_reason"] == "repair"


def test_a_filled_buy_halted_after_the_open_needs_no_repair(world, tmp_path):  # noqa: F811
    """AAA filled in the auction and is halted (frozen) by 09:45: nothing is short, so no repair."""
    sim = _paper(world, tmp_path, expire={"BBB"})
    sim.run(OCT20, AM)
    _auction(sim, OCT20)
    sim.broker.assets["AAA"] = AssetInfo("AAA", False, True, "AAA ETF")
    assert sim.run(OCT20, PO)["status"] == "ok"
    lt = sim.state()["last_target"]
    assert lt["bp_clipped"] is False and "short" not in lt["postopen"]
    sim.broker.set_close(sim.close_of(OCT20))
    rep = sim.run(OCT21, AM)
    assert rep["trade_reason"] is None and rep["orders"] == []


def test_topup_reruns_and_a_racer_on_a_stale_state_add_no_duplicates(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, fill_now=False)
    sim.run(D1, PO)
    _late_fills(sim)
    sp = state_path(tmp_path / "state", sim.strategy)
    stale = tmp_path / "stale.json"
    shutil.copy(sp, stale)                                            # taken before the top-up pushed
    assert sim.run(D1, time(10, 5))["status"] == "ok"
    n = len(sim.broker.submitted)
    assert sim.run(D1, time(10, 6))["status"] == "noop"
    shutil.copy(stale, sp)                                            # a racer on the stale (TOPUP) state
    rep = sim.run(D1, time(10, 16))
    assert rep["status"] == "ok" and len(sim.broker.submitted) == n and "adopted" in rep["postopen"]["why"]
    ids = [o.client_order_id for o in sim.broker.submitted]
    assert len(ids) == len(set(ids))
    assert sim.state()["last_target"]["postopen"]["status"] == "submitted"
    _late_fills(sim)
    sim.broker.set_close(sim.close_of(D1))
    rep = sim.run(D2, AM, execute=False)
    assert rep["status"] == "ok" and not rep["reconciliation"]["unknown_orders"], rep["checks"]


def test_no_topup_when_the_window_closes_first(world, tmp_path):  # noqa: F811
    sim = _rotation(world, tmp_path, fill_now=False)
    rep = sim.run(D1, time(10, 50))                                    # 10:50 + 15 min is past 11:00
    assert rep["status"] == "ok"
    lt = sim.state()["last_target"]
    assert lt["postopen"]["status"] == "submitted" and lt["bp_clipped"] is True and "pass1" not in lt["postopen"]


def test_topup_ids_and_telemetry_phase():
    from alpha_bot.execution.safeguards import client_order_id

    cid = client_order_id(D1, "s", "AAA", Side.BUY, po.TOPUP_LEG, "slot2")
    assert cid.endswith("-bq") and po.is_postopen_cid(cid)
    assert telemetry.phase_of({"client_order_id": cid}) == "postopen"
    assert po.TOPUP_LEG != po.LEG and po.LEGS == ("p", "q")
    assert not po.is_postopen_cid(client_order_id(D1, "s", "AAA", Side.BUY, "w", "slot2"))
    assert po.pass_round({"status": po.TOPUP}) == 2 and po.leg_of({"status": po.DUE}) == "p"
    assert po.leg_of({"status": po.SUBMITTING, "round": 2}) == "q"
