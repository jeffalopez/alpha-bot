"""Property tests for the order path: `execution/rebalance.py` (planner), `execution/safeguards.py`
(pre-trade checks, reconciliation, client ids) and `execution/state.py` (persistence).

Invariants (CLAUDE.md §4: no leverage, no shorts, idempotent submission):
- the planner never buys more than cash + sell proceeds, nor more than buying power + sell proceeds;
- it never sells more than is held, never trades a frozen symbol, never emits a non-positive quantity,
  and only whole shares for non-fractionable assets (and for every OPG leg);
- every plan it emits passes the safeguard's own leverage / oversell / quantity checks (the planner and
  the checker agree, so a correct plan is never aborted as a "bug");
- client ids are unique per (fill day, slot, strategy, symbol, side, leg) and deterministic;
- engine state round-trips through save/load and alerts are capped.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.core.types import Side
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance
from alpha_bot.execution.safeguards import (
    CLEAN_SPLITS,
    check_orders,
    client_order_id,
    mismatch_signature,
    reconcile_positions,
)
from alpha_bot.execution.state import MAX_ALERTS, load_state, new_state, save_state

SYMS = ["AAA", "BBB", "CCC", "BRK.B", "DDD-W", "SPY"]
price = st.floats(0.01, 5_000, allow_nan=False, allow_infinity=False)
shares = st.one_of(st.just(0.0), st.integers(1, 2_000).map(float),
                   st.floats(0.0, 2_000, allow_nan=False).map(lambda q: round(q, 9)))
weight = st.one_of(st.just(0.0), st.floats(0.0, 1.0, allow_nan=False))


@st.composite
def books(draw):
    syms = draw(st.lists(st.sampled_from(SYMS), min_size=1, max_size=len(SYMS), unique=True))
    prices = {s: draw(price) for s in syms}
    positions = {s: draw(shares) for s in syms}
    # a target gross anywhere from 0 to 3 (the planner's cash buffer must rescale it)
    targets = {s: draw(weight) for s in syms if draw(st.booleans())}
    cash = draw(st.one_of(st.just(0.0), st.floats(-5_000, 500_000, allow_nan=False)))
    held = sum(positions[s] * prices[s] for s in syms)
    equity = held + cash
    assume(equity > 1.0 and math.isfinite(equity))
    bp = draw(st.one_of(st.none(), st.floats(0, 500_000, allow_nan=False)))
    fractionable = {s: draw(st.booleans()) for s in syms}
    frozen = set(draw(st.lists(st.sampled_from(syms), max_size=2, unique=True)))
    style = draw(st.sampled_from(["opg", "opg_whole", "day"]))
    cfg = RebalanceConfig(order_style=style, band=draw(st.sampled_from([0.0, 0.002, 0.05])),
                          min_notional=draw(st.sampled_from([0.0, 25.0])))
    return targets, positions, prices, equity, cash, bp, fractionable, frozen, cfg


@given(books())
def test_planner_never_levers_shorts_or_trades_frozen(book):
    targets, positions, prices, equity, cash, bp, frac, frozen, cfg = book
    plan = plan_rebalance(targets, positions, prices, equity, cash, fractionable=frac, cfg=cfg, frozen=frozen,
                          buying_power=bp)
    sells = sum(o.notional for o in plan.orders if o.side is Side.SELL)
    buys = sum(o.notional for o in plan.orders if o.side is Side.BUY)
    tol = 1e-6 * max(1.0, equity)
    assert buys <= max(cash + sells, 0.0) + tol, "buys exceed cash + sell proceeds (leverage)"
    if bp is not None:
        assert buys <= max(bp + sells, 0.0) + tol, "buys exceed buying power + sell proceeds"
    sold: dict[str, float] = {}
    for o in plan.orders:
        assert o.qty > 0 and math.isfinite(o.qty)
        assert o.symbol not in frozen
        if o.time_in_force == "opg" or not (frac.get(o.symbol) and cfg.order_style != "opg_whole"):
            assert o.qty == math.trunc(o.qty), f"non-whole qty {o.qty} on a whole-share leg {o}"
        if o.side is Side.SELL:
            sold[o.symbol] = sold.get(o.symbol, 0.0) + o.qty
    for s, q in sold.items():
        assert q <= positions.get(s, 0.0) + 1e-12, f"sells {q} {s} but holds {positions.get(s)}"
    # sells are listed before buys
    sides = [o.side for o in plan.orders]
    assert sides == sorted(sides, key=lambda x: x is Side.BUY)


@given(books())
def test_every_plan_passes_the_safeguard_leverage_and_oversell_checks(book):
    targets, positions, prices, equity, cash, bp, frac, frozen, cfg = book
    assume(cash >= 0)
    plan = plan_rebalance(targets, positions, prices, equity, cash, fractionable=frac, cfg=cfg, frozen=frozen,
                          buying_power=bp)
    checks = check_orders(plan, positions, cash, etfs=set(SYMS), turnover_cap=10.0)
    bad = [c for c in checks if not c.ok and c.name in ("leverage", "oversell", "order_qty")]
    assert not bad, f"the planner produced a plan its own safeguard rejects: {bad}"


@given(st.dictionaries(st.sampled_from(SYMS), st.floats(-1, 1, allow_nan=False), min_size=1))
def test_planner_refuses_negative_targets(t):
    assume(any(w < 0 for w in t.values()))
    with pytest.raises(ValueError):
        plan_rebalance(t, {}, {s: 10.0 for s in t}, 1e5, 1e5)


@given(st.sampled_from([0.0, -1.0, math.nan, math.inf]))
def test_planner_refuses_bad_equity(eq):
    with pytest.raises(ValueError):
        plan_rebalance({"AAA": 0.1}, {}, {"AAA": 10.0}, eq, 1e5)


# ------------------------------------------------------------------ client ids
symbol = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ.-", min_size=1, max_size=6)
legs = st.one_of(st.sampled_from(["w", "f", "d", "cls"]),
                 st.builds(lambda p, d, k: f"{p}{d:%m%d}{k}", st.sampled_from("om"),
                           st.dates(date(2026, 1, 1), date(2026, 12, 31)), st.integers(1, 30)),
                 st.builds(lambda p, k: f"{p}r{k}", st.sampled_from("om"), st.integers(1, 30)))
cid_key = st.tuples(st.dates(date(2020, 1, 1), date(2035, 12, 31)),
                    st.one_of(st.none(), st.sampled_from([f"slot{i}" for i in range(1, 10)])),
                    st.sampled_from(["b1_spy", "smallmid_value", "daylab_L1", "daylab_L2", "daylab_residual"]),
                    symbol, st.sampled_from([Side.BUY, Side.SELL]), legs)


@given(st.lists(cid_key, min_size=2, max_size=40, unique=True))
def test_client_ids_unique_per_key(keys):
    ids = [client_order_id(d, strat, sym, side, leg, slot) for d, slot, strat, sym, side, leg in keys]
    assert len(set(ids)) == len(ids), "two different (day, slot, strategy, symbol, side, leg) share an id"
    assert all(len(i) <= 128 for i in ids), "Alpaca caps client_order_id at 128 chars"


@given(cid_key)
def test_client_id_deterministic_and_side_str_equivalent(k):
    d, slot, strat, sym, side, leg = k
    a = client_order_id(d, strat, sym, side, leg, slot)
    assert a == client_order_id(d, strat, sym, side, leg, slot) == client_order_id(d, strat, sym, side.value, leg,
                                                                                    slot)
    assert a != client_order_id(d + timedelta(days=1), strat, sym, side, leg, slot)


# ------------------------------------------------------------------ reconciliation
positions_st = st.dictionaries(st.sampled_from(SYMS), st.floats(0, 1e5, allow_nan=False), max_size=6)


@given(positions_st)
def test_reconcile_identical_books_never_halts(p):
    checks, bad = reconcile_positions(p, dict(p))
    assert not bad and all(c.ok for c in checks)


_SPLIT_ASYMMETRY = ("ISSUES.md Known Bugs (P10, 2026-11-01): execution/safeguards._is_clean_split's 0.1% ratio "
                    "tolerance is asymmetric, so reconcile_positions(e, a) and (a, e) can disagree near a clean ratio")


@given(positions_st, positions_st)
def test_reconcile_is_symmetric_and_halts_iff_mismatch(e, a):
    checks, bad = reconcile_positions(e, a)
    checks2, bad2 = reconcile_positions(a, e)
    assert set(bad) == set(bad2)
    assert any(c.action == "halt" for c in checks) == bool(bad)
    assert mismatch_signature(bad) == mismatch_signature(dict(bad))


def test_reconcile_split_tolerance_is_symmetric_at_the_edge():
    """Hypothesis found it (2026-11-01): 21003 vs 3497 is 6 × 1.0010 one way and (1/6) × 0.9990 the other, so the
    old one-sided |r/c − 1| < 1e-3 accepted the split in one direction only."""
    _, bad = reconcile_positions({"DDD-W": 3497.0}, {"DDD-W": 21003.0})
    _, bad2 = reconcile_positions({"DDD-W": 21003.0}, {"DDD-W": 3497.0})
    assert set(bad) == set(bad2) == {"DDD-W"}
    _, bad = reconcile_positions({"DDD-W": 3270.0}, {"DDD-W": 39263.0})     # 12.007: 1/12 was listed, 12 not
    _, bad2 = reconcile_positions({"DDD-W": 39263.0}, {"DDD-W": 3270.0})
    assert set(bad) == set(bad2)


@given(st.sampled_from(SYMS), st.integers(1, 10_000), st.sampled_from(CLEAN_SPLITS))
def test_reconcile_accepts_clean_split_ratios(s, q, r):
    checks, bad = reconcile_positions({s: float(q)}, {s: q * r})
    assert not bad


@given(st.sampled_from(SYMS), st.integers(1, 10_000), st.floats(0.1, 60).filter(
    lambda r: all(abs(r / c - 1) >= 2e-3 for c in CLEAN_SPLITS) and abs(r - 1) > 1e-3))
def test_reconcile_halts_on_unclean_ratio(s, q, r):
    checks, bad = reconcile_positions({s: float(q)}, {s: q * r})
    assert s in bad


# ------------------------------------------------------------------ state persistence
json_leaf = st.one_of(st.none(), st.booleans(), st.integers(-10**9, 10**9),
                      st.floats(allow_nan=False, allow_infinity=False), st.text(max_size=8))
json_val = st.recursive(json_leaf, lambda c: st.one_of(st.lists(c, max_size=4),
                                                       st.dictionaries(st.text(max_size=5), c, max_size=4)),
                        max_leaves=20)


@given(st.text(min_size=1, max_size=12).filter(lambda s: "/" not in s and "\x00" not in s),
       st.dictionaries(st.text(max_size=5), json_leaf, max_size=4),
       st.dictionaries(st.sampled_from(["baseline", "pending", "last_target", "mismatch", "runs", "extra"]),
                       json_val, max_size=6),
       st.lists(st.text(max_size=10), max_size=150))
def test_state_round_trip(tmp_path_factory, strategy, params, fields, alerts):
    path = tmp_path_factory.mktemp("st") / "s.json"
    s = new_state(strategy, params)
    s.update(fields)
    s["alerts"] = alerts
    before = json.loads(json.dumps(s))
    save_state(path, s)
    assert s == before, "save_state mutated its input"
    loaded = load_state(path, strategy, {})
    expect = dict(before, alerts=alerts[-MAX_ALERTS:])
    assert loaded == expect
    assert not path.with_suffix(".json.tmp").exists()
    save_state(path, loaded)
    assert load_state(path, strategy, {}) == expect     # idempotent


def test_state_refuses_wrong_strategy_or_version(tmp_path):
    p = tmp_path / "s.json"
    save_state(p, new_state("a", {}))
    with pytest.raises(ValueError):
        load_state(p, "b", {})
    s = json.loads(p.read_text())
    s["version"] = 99
    p.write_text(json.dumps(s))
    with pytest.raises(ValueError):
        load_state(p, "a", {})
    assert load_state(tmp_path / "missing.json", "a", {"x": 1}) == new_state("a", {"x": 1})


# ------------------------------------------------------------------ regressions found by the properties above
@pytest.mark.parametrize("held", [1.9609375, 2.999999999, 0.123456789, 7.0025])
def test_full_exit_of_a_nine_decimal_position_never_oversells(held):
    """Bug (2026-11): the fractional leg of a full exit was round()ed to 6 decimals, so 1.9609375 shares
    became sells of 1 + 0.960938 > held; and floor(q + 1e-9) turned 2.999999999 into a 3-share OPG sell.
    Alpaca rejects both (insufficient qty), leaving the position stuck."""
    plan = plan_rebalance({}, {"SPY": held}, {"SPY": 500.0}, held * 500 + 1_000, 1_000, fractionable={"SPY": True})
    sold = sum(o.qty for o in plan.orders if o.side is Side.SELL)
    assert sold <= held + 1e-12
    assert sold == pytest.approx(held, abs=1e-12), "a full exit must leave no dust"
    assert all(o.qty == int(o.qty) for o in plan.orders if o.time_in_force == "opg")
