"""Property tests for the money path from the morning plan to the post-open pass (2026-11-30 hunt).

`shadow.plan_engine_legs` (the morning's legs exactly as the live engine submits them) → a random opening auction
(each leg unfilled, partly or fully filled at a price inside its collar) → `shadow.plan_postopen_legs` (the
same-morning completion pass). Invariants (CLAUDE.md §4, execution/postopen.py):

- morning: the buys reserve (qty × limit) no more than the never-borrow budget, which never exceeds cash;
  sells never exceed holdings; (symbol, side, leg) is unique, so client ids are unique within a run;
- the pass never exceeds the morning plan: it buys only symbols the morning bought or clipped, sells only
  symbols the morning sold, never tops a position up past the (cash-buffered) target counting the fill day's
  still-open buys, never reserves more than its own budget (≤ cash after the auction − open buys), never sells
  more than is held minus open sells, and never pays more (or sells for less) than the morning's collar;
- its client ids never collide with the morning's;
- after a morning that filled every leg at the sizing price with nothing clipped, the pass is a no-op;
- `simulate_equity` (shadow / virtual-ledger simulator): with flat prices and zero slippage every rebalance
  leaves equity unchanged (cash + Σ shares × price is conserved by a trade), with slippage it never rises; with
  no decisions it is exactly cash + Σ (value / first close) × close.
"""
from __future__ import annotations

import math
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.core.types import Side
from alpha_bot.execution.live import BP_SAFETY
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, limit_price
from alpha_bot.execution.rebalance import RebalanceConfig, effective_weights
from alpha_bot.execution.safeguards import client_order_id
from alpha_bot.execution.shadow import clipped_symbols, plan_engine_legs, plan_postopen_legs, simulate_equity

SYMS = ["AAA", "BBB", "CCC", "DDD", "SPY"]
TOL = 1e-6
price = st.floats(1.0, 2_000, allow_nan=False, allow_infinity=False)
shares = st.one_of(st.just(0.0), st.integers(1, 500).map(float),
                   st.floats(0.0, 500, allow_nan=False).map(lambda q: round(q, 6)))


@st.composite
def mornings(draw):
    syms = draw(st.lists(st.sampled_from(SYMS), min_size=1, max_size=len(SYMS), unique=True))
    prices = {s: draw(price) for s in syms}
    positions = {s: draw(shares) for s in syms}
    targets = {s: draw(st.floats(0.0, 1.0, allow_nan=False)) for s in syms if draw(st.booleans())}
    cash = draw(st.floats(0.0, 300_000, allow_nan=False))
    equity = cash + sum(positions[s] * prices[s] for s in syms)
    assume(equity > 100.0)
    frac = {s: draw(st.booleans()) for s in syms}
    style = draw(st.sampled_from(["opg", "opg_whole"]))
    rcfg = RebalanceConfig(order_style=style, band=draw(st.sampled_from([0.0, 0.002, 0.02])),
                           min_notional=draw(st.sampled_from([0.0, 25.0])))
    policy = draw(st.sampled_from([OrderPolicy("collar", 0.02), OrderPolicy("collar", 0.005), MARKET]))
    obp = draw(st.one_of(st.none(), st.floats(0.0, 400_000, allow_nan=False)))
    return targets, positions, prices, equity, cash, frac, rcfg, policy, obp


def _reserve_px(o, spec) -> float:
    return float(spec.limit_price if spec.limit_price is not None else o.est_price)


@given(mornings())
def test_morning_legs_never_borrow_never_oversell_and_ids_are_unique(m):
    targets, positions, prices, equity, cash, frac, rcfg, policy, obp = m
    day = plan_engine_legs(targets, positions, prices, equity, cash, policy=policy, rcfg=rcfg, fractionable=frac,
                           order_buying_power=obp)
    reserve = sum(o.qty * _reserve_px(o, s) for o, s in day.legs if o.side is Side.BUY)
    assert day.budget <= cash * (1 - BP_SAFETY) + TOL
    assert reserve <= max(day.budget, 0.0) + TOL * max(1.0, equity), "morning buys reserve more than the budget"
    sold: dict[str, float] = {}
    for o, s in day.legs:
        assert o.qty > 0 and math.isfinite(o.qty) and s.qty == o.qty and s.side is o.side
        if o.side is Side.SELL:
            sold[o.symbol] = sold.get(o.symbol, 0.0) + o.qty
    for s, q in sold.items():
        assert q <= positions.get(s, 0.0) + 1e-12
    keys = [(o.symbol, o.side, o.leg) for o, _ in day.legs]
    assert len(set(keys)) == len(keys), f"two legs share (symbol, side, leg): {keys}"
    ids = [client_order_id(date(2026, 11, 30), "x", o.symbol, o.side, o.leg, "slot1") for o, _ in day.legs]
    assert len(set(ids)) == len(ids)


@st.composite
def auctions(draw):
    m = draw(mornings())
    targets, positions, prices, equity, cash, frac, rcfg, policy, obp = m
    day = plan_engine_legs(targets, positions, prices, equity, cash, policy=policy, rcfg=rcfg, fractionable=frac,
                           order_buying_power=obp)
    pos, c = dict(positions), cash
    open_buy: dict[str, float] = {}
    open_reserve = 0.0
    collar = policy.collar_pct if policy.mode == "collar" else 0.02
    for o, spec in day.legs:
        fate = draw(st.sampled_from(["none", "full", "part", "open"]))
        lim = _reserve_px(o, spec)
        # a fill price inside the order's limit (market legs: within ±collar of the sizing price)
        u = draw(st.floats(0.0, 1.0))
        if o.side is Side.BUY:
            fp = min(lim, o.est_price * (1 - collar + 2 * collar * u))
        else:
            fp = max(lim, o.est_price * (1 - collar + 2 * collar * u))
        if fate == "none":
            continue
        if fate == "open" and o.side is Side.BUY:               # morning day leg still working at the broker
            open_buy[o.symbol] = open_buy.get(o.symbol, 0.0) + o.qty
            open_reserve += o.qty * lim
            continue
        q = o.qty if fate in ("full", "open") else math.floor(o.qty * draw(st.floats(0.0, 1.0)) * 1e6) / 1e6
        if o.side is Side.BUY:
            c -= q * fp
            pos[o.symbol] = pos.get(o.symbol, 0.0) + q
        else:
            c += q * fp
            pos[o.symbol] = max(pos.get(o.symbol, 0.0) - q, 0.0)
    assume(c >= 0)
    buys = {o.symbol for o, _ in day.legs if o.side is Side.BUY} | set(clipped_symbols(day.clip))
    sells = {o.symbol for o, _ in day.legs if o.side is Side.SELL}
    ref = {s: prices[s] * (1 + draw(st.floats(-0.05, 0.05))) for s in prices if draw(st.booleans())}
    obp2 = draw(st.one_of(st.none(), st.floats(0.0, 400_000, allow_nan=False)))
    return m, day, pos, c, open_buy, open_reserve, buys, sells, ref, obp2


@given(auctions())
def test_postopen_pass_never_exceeds_the_morning_plan_nor_borrows(a):
    (targets, positions, prices, equity, cash, frac, rcfg, policy, obp), day, pos, c, open_buy, open_reserve, \
        buys, sells, ref, obp2 = a
    eq_post = c + sum(q * prices[s] for s, q in pos.items())
    assume(eq_post > 1.0)
    p = plan_postopen_legs(targets, pos, prices, eq_post, c, policy=policy, rcfg=rcfg, symbols=buys,
                           sell_symbols=sells, fractionable=frac, order_buying_power=obp2,
                           open_buy_reserve=open_reserve, open_buy_qty=open_buy, ref_prices=ref)
    eff = effective_weights(targets, rcfg.cash_buffer)
    collar = policy.collar_pct if policy.mode == "collar" else 0.02
    assert p.budget <= (c - open_reserve) * (1 - BP_SAFETY) + TOL
    reserve = sum(o.qty * s.limit_price for o, s in p.legs if o.side is Side.BUY)
    assert reserve <= max(p.budget, 0.0) + TOL * max(1.0, eq_post), "pass reserves more than its budget"
    bought: dict[str, float] = {}
    for o, s in p.legs:
        assert o.qty > 0 and math.isfinite(o.qty)
        assert o.leg == "p" and o.time_in_force == "day" and s.order_type == "limit" and s.limit_price > 0
        orig = limit_price(o.side, prices[o.symbol], collar)
        if o.side is Side.BUY:
            assert o.symbol in buys, f"pass buys {o.symbol}, which the morning never bought"
            assert s.limit_price <= orig + 1e-9, "pass pays more than the morning's collar"
            bought[o.symbol] = bought.get(o.symbol, 0.0) + o.qty
        else:
            assert o.symbol in sells, f"pass sells {o.symbol}, which the morning never sold"
            assert s.limit_price >= orig - 1e-9, "pass sells below the morning's collar"
            assert o.qty <= pos.get(o.symbol, 0.0) + 1e-12, "pass sells more than held"
        if rcfg.order_style == "opg_whole" or not frac.get(o.symbol):
            assert o.qty == math.trunc(o.qty), f"fractional pass leg on a whole-share asset {o}"
    for s, q in bought.items():
        after = (pos.get(s, 0.0) + open_buy.get(s, 0.0) + q) * prices[s]
        assert after <= eff.get(s, 0.0) * eq_post + TOL * max(1.0, eq_post), \
            f"pass tops {s} up past its target: {after} > {eff.get(s, 0.0) * eq_post}"
    # its ids never collide with the morning's (leg "p" is reserved for the pass)
    d = date(2026, 11, 30)
    morning_ids = {client_order_id(d, "x", o.symbol, o.side, o.leg, "slot1") for o, _ in day.legs}
    pass_ids = [client_order_id(d, "x", o.symbol, o.side, o.leg, "slot1") for o, _ in p.legs]
    assert len(set(pass_ids)) == len(pass_ids) and not (set(pass_ids) & morning_ids)


@given(mornings())
def test_postopen_after_a_perfect_unclipped_morning_is_a_no_op(m):
    targets, positions, prices, equity, cash, frac, rcfg, policy, obp = m
    # production min_notional ($25 ≥ Alpaca's $1 fractional minimum): with min_notional < $1 the morning drops a
    # sub-$1 fractional remainder (opg split) that the single-`day`-order pass would then send.
    rcfg = replace(rcfg, min_notional=25.0)
    # the engine only ever plans targets the risk manager capped at gross ≤ 1 (no leverage, CLAUDE.md §4). With
    # gross 2.0 (found by the thorough profile, 2026-12-20: BBB 1.0 + DDD 1.0) the morning is cash-limited without
    # a recorded clip, so "perfect unclipped morning" doesn't describe it and the pass rightly finds a buy to make.
    assume(sum(targets.values()) <= 1.0 + 1e-9)
    day = plan_engine_legs(targets, positions, prices, equity, cash, policy=policy, rcfg=rcfg, fractionable=frac,
                           order_buying_power=obp)
    assume(day.clip is None and day.legs)
    pos, c = dict(positions), cash
    for o, _ in day.legs:                                        # every leg fills at the sizing price
        pos[o.symbol] = pos.get(o.symbol, 0.0) + o.signed_qty
        c -= o.signed_qty * prices[o.symbol]
    eq_post = c + sum(q * prices[s] for s, q in pos.items())
    buys = {o.symbol for o, _ in day.legs if o.side is Side.BUY}
    sells = {o.symbol for o, _ in day.legs if o.side is Side.SELL}
    p = plan_postopen_legs(targets, pos, prices, eq_post, c, policy=policy, rcfg=rcfg, symbols=buys,
                           sell_symbols=sells, fractionable=frac)
    assert not p.legs, f"completed morning gets post-open legs: {[(o.symbol, o.side, o.qty) for o, _ in p.legs]}"


# ------------------------------------------------------------------ simulator equity identity
@st.composite
def flat_markets(draw):
    syms = draw(st.lists(st.sampled_from(SYMS), min_size=1, max_size=4, unique=True))
    n = draw(st.integers(3, 15))
    idx = pd.bdate_range("2026-01-05", periods=n)
    px = {s: draw(st.floats(1.0, 1_000.0)) for s in syms}
    bars = {s: pd.DataFrame({"open": px[s], "high": px[s], "low": px[s], "close": px[s], "volume": 1e6},
                            index=idx) for s in syms}
    decisions = []
    for i in range(1, n):
        if draw(st.booleans()):
            w = {s: draw(st.floats(0.0, 1.0)) for s in syms if draw(st.booleans())}
            decisions.append({"fill_date": str(idx[i].date()), "weights": w, "trade": True})
    cash = draw(st.floats(100.0, 1e6))
    pv = {s: draw(st.floats(0.0, 1e5)) for s in syms if draw(st.booleans())}
    policy = draw(st.sampled_from([None, OrderPolicy("collar", 0.02)]))
    po = draw(st.sampled_from([None, True, False]))
    return syms, idx, bars, decisions, cash, pv, policy, po


@given(flat_markets())
def test_simulated_equity_is_conserved_by_costless_trades_and_never_rises_with_costs(mk):
    syms, idx, bars, decisions, cash, pv, policy, po = mk
    start = {"session": str(idx[0].date()), "cash": cash, "positions_value": pv}
    e0 = cash + sum(pv.values())
    rcfg = RebalanceConfig(min_notional=0.0, band=0.0)
    free = simulate_equity(start, decisions, bars, idx, rcfg, 0.0, policy=policy, postopen=po)
    assert np.isfinite(free.to_numpy()).all()
    np.testing.assert_allclose(free.to_numpy(), e0, rtol=1e-9, atol=1e-6)
    costly = simulate_equity(start, decisions, bars, idx, rcfg, 10.0, policy=policy, postopen=po)
    x = costly.to_numpy()
    assert (np.diff(x) <= 1e-9 * e0).all() and abs(x[0] - e0) <= 1e-9 * e0 and (x > 0).all()


@given(st.integers(0, 2**32 - 1), st.integers(2, 30), st.lists(st.floats(0.0, 1e5), min_size=1, max_size=4),
       st.floats(0.0, 1e6))
def test_simulated_equity_without_decisions_is_cash_plus_marked_shares(seed, n, values, cash):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2026-01-05", periods=n)
    syms = SYMS[: len(values)]
    bars = {}
    for s in syms:
        c = 50 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
        bars[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6}, index=idx)
    pv = dict(zip(syms, values, strict=True))
    eq = simulate_equity({"session": str(idx[0].date()), "cash": cash, "positions_value": pv}, [], bars, idx,
                         RebalanceConfig())
    want = cash + sum(v / bars[s]["close"].iloc[0] * bars[s]["close"] for s, v in pv.items())
    np.testing.assert_allclose(eq.to_numpy(), np.asarray(want, dtype=float), rtol=1e-12, atol=1e-6)


# ------------------------------------------------------------------ the never-borrow clip itself
@given(mornings(), st.floats(-1_000, 300_000, allow_nan=False))
def test_buy_clip_fits_any_budget_never_increases_and_keeps_whole_legs_whole(m, available):
    from alpha_bot.execution.live import clip_buys_to_buying_power
    targets, positions, prices, equity, cash, frac, rcfg, policy, obp = m
    day = plan_engine_legs(targets, positions, prices, equity, 1e9, policy=policy, rcfg=rcfg, fractionable=frac)
    legs = [(f"id{i}", o, s) for i, (o, s) in enumerate(day.legs)]
    out, info = clip_buys_to_buying_power(legs, available)
    before = {cid: o for cid, o, _ in legs}
    reserve = sum(o.qty * _reserve_px(o, s) for _, o, s in out if o.side is Side.BUY)
    assert reserve <= max(available, 0.0) + 1e-6 * max(1.0, abs(available)), "clipped buys still exceed the budget"
    for cid, o, s in out:
        b = before[cid]
        assert 0 < o.qty <= b.qty and s.qty == o.qty
        if b.side is Side.SELL:
            assert o.qty == b.qty, "the clip touched a sell"
        if b.qty == math.trunc(b.qty):
            assert o.qty == math.trunc(o.qty), f"a whole-share leg became fractional: {b.qty} -> {o.qty}"
    assert info is None or out != legs or not info["legs"]   # negative budget, no buys: info but no clipped leg


# ------------------------------------------------------------------ the top-up pass (2026-12-22)
@given(auctions(), st.data())
def test_topup_pass_after_late_sells_never_borrows_nor_exceeds_the_target(a, data):
    """First pass (buys budgeted before its sells fill) → its legs fill / stay open / don't fill, its sells fill
    late → the top-up pass (BUYS only, the first pass's open buys counted as held): never above the target, never
    beyond cash, never a sell, and its ids (leg "q") never collide with the morning's nor the first pass's."""
    from alpha_bot.execution import postopen as po

    (targets, positions, prices, equity, cash, frac, rcfg, policy, obp), day, pos, c, open_buy, open_reserve, \
        buys, sells, ref, obp2 = a
    eq_post = c + sum(q * prices[s] for s, q in pos.items())
    assume(eq_post > 1.0)
    p1 = plan_postopen_legs(targets, pos, prices, eq_post, c, policy=policy, rcfg=rcfg, symbols=buys,
                            sell_symbols=sells, fractionable=frac, open_buy_reserve=open_reserve,
                            open_buy_qty=open_buy, ref_prices=ref)
    pos2, c2, ob2, res2 = dict(pos), c, dict(open_buy), open_reserve
    for o, s in p1.legs:
        fate = data.draw(st.sampled_from(["full", "open", "none"]))
        if fate == "none":
            continue
        if o.side is Side.SELL or fate == "full":                 # the late sell fills; a buy fills at its limit
            pos2[o.symbol] = max(pos2.get(o.symbol, 0.0) + o.signed_qty, 0.0)
            c2 -= o.signed_qty * s.limit_price
        else:
            ob2[o.symbol] = ob2.get(o.symbol, 0.0) + o.qty
            res2 += o.qty * s.limit_price
    assume(c2 >= 0)
    eq2 = c2 + sum(q * prices[s] for s, q in pos2.items())
    assume(eq2 > 1.0)
    p2 = plan_postopen_legs(targets, pos2, prices, eq2, c2, policy=policy, rcfg=rcfg, symbols=buys,
                            sell_symbols=[], fractionable=frac, open_buy_reserve=res2, open_buy_qty=ob2,
                            ref_prices=ref)
    eff = effective_weights(targets, rcfg.cash_buffer)
    assert all(o.side is Side.BUY for o, _ in p2.legs), "the top-up sells"
    assert p2.budget <= (c2 - res2) * (1 - BP_SAFETY) + TOL
    reserve = sum(o.qty * s.limit_price for o, s in p2.legs)
    assert reserve <= max(p2.budget, 0.0) + TOL * max(1.0, eq2), "top-up reserves more than its budget"
    for o, _ in p2.legs:
        assert o.symbol in buys
        after = (pos2.get(o.symbol, 0.0) + ob2.get(o.symbol, 0.0) + o.qty) * prices[o.symbol]
        assert after <= eff.get(o.symbol, 0.0) * eq2 + TOL * max(1.0, eq2), f"top-up past {o.symbol}'s target"
    d = date(2026, 11, 30)
    morning = {client_order_id(d, "x", o.symbol, o.side, o.leg, "slot1") for o, _ in day.legs}
    first = {client_order_id(d, "x", o.symbol, o.side, po.LEG, "slot1") for o, _ in p1.legs}
    top = [client_order_id(d, "x", o.symbol, o.side, po.TOPUP_LEG, "slot1") for o, _ in p2.legs]
    assert len(set(top)) == len(top) and not (set(top) & (morning | first))
    assert all(po.is_postopen_cid(x) for x in first | set(top))
