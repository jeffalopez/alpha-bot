"""Simulator == engine (never-borrow budget, 2026-11-01). The live engine budgets buys at their LIMIT price within
min(order buying power, cash held before the auction) × (1 − BP_SAFETY): same-auction sells fund nothing, an all-in
bootstrap is trimmed ~1.5% (2% collar) and topped up by the next run's repair. The paper shadow test
(`execution/shadow.simulate_equity`, GO_LIVE G3 and the forward exam FX-2026-11 §5 A1–A3) and the small-account
study (`backtest/small_account.py`, G5) must model the same rules or they mis-score fidelity.

Both simulators plan through `shadow.plan_engine_legs`. These tests run the real `LiveEngine` on a FakeBroker and
check, run by run, that `plan_engine_legs` fed the same account / positions / prior closes returns exactly the
legs the engine submitted (symbol, side, qty, TIF, limit) and the same clip budget, for: bootstrap trim and the
next-day top-up, a rotation with a partial sell, a gap-up open and a normal (unclipped) day. End to end, the shadow
simulator replaying the engine's decision log tracks the paper account to float precision; the old simulator
(no budget) does not."""
from __future__ import annotations

from datetime import date, datetime, time

import pandas as pd
import pytest
from test_execution import NY, SESSIONS, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.backtest.small_account import SmallAccountConfig, simulate_small_account
from alpha_bot.backtest.vector import Panels
from alpha_bot.core.types import Side
from alpha_bot.execution import shadow
from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import BP_SAFETY, clip_buys_to_buying_power
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import engine_buy_budget, plan_engine_legs, simulate_equity, tracking

C2 = OrderPolicy("collar", 0.02)
C5 = OrderPolicy("collar", 0.05)
D1, D2, D3, D4 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5)
OCT20, OCT21 = date(2026, 10, 20), date(2026, 10, 21)


def _legs_of(orders) -> list[tuple]:
    return sorted((o.symbol, o.side.value, round(float(o.qty), 9), o.time_in_force,
                   None if o.limit_price is None else round(float(o.limit_price), 4)) for o in orders)


def _expected_legs(day) -> list[tuple]:
    return sorted((o.symbol, o.side.value, round(float(o.qty), 9), o.time_in_force,
                   None if s.limit_price is None else round(float(s.limit_price), 4)) for o, s in day.legs)


def run_and_compare(sim: Sim, d: date, policy: OrderPolicy) -> tuple[dict, shadow.EngineLegs]:
    """Run the engine for fill day `d` and assert `plan_engine_legs` on the same inputs gives the same legs."""
    prev = sim.prev_session(d)
    sim.broker.now = datetime.combine(d, time(9, 0), NY)
    if sim.broker.last_equity is None:
        sim.broker.set_close(sim.close_of(prev))
    acct = sim.broker.get_account()
    positions = {s: p.qty for s, p in sim.broker.get_positions().items()}
    n0 = len(sim.broker.submitted)
    rep = sim.run(d)
    assert rep["status"] == "ok", (rep.get("error"), rep["checks"])
    assert rep["trade_reason"] is not None, rep["notes"]
    targets = sim.state()["last_target"]["weights"]
    prices = sim.close_of(prev)
    fr = {s: a.fractionable for s, a in sim.broker.get_assets(sorted(set(targets) | set(positions))).items()}
    day = plan_engine_legs(targets, positions, prices, acct.equity, acct.cash, policy=policy,
                           rcfg=RebalanceConfig(**rep["rebalance_config"]), fractionable=fr,
                           buying_power=acct.buying_power, order_buying_power=acct.order_buying_power)
    assert _legs_of(sim.broker.submitted[n0:]) == _expected_legs(day), (rep["orders"], day.legs)
    assert day.clipped == ("bp_clipped" in rep)
    if day.clipped:
        assert day.budget == pytest.approx(rep["bp_clipped"]["available"], abs=1e-6)
        assert day.clip["reserve_after"] == pytest.approx(rep["bp_clipped"]["reserve_after"], abs=1e-6)
    return rep, day


def _fill(sim: Sim, d: date, gap: float | None = None, partial: dict | None = None) -> None:
    """Open auction of `d` (at the bar's open, or the prior close × (1 + gap) for every symbol), then the close."""
    ts = pd.Timestamp(d)
    if gap is None:
        sim.broker.fill_at_open(sim.open_of(d), partial=partial,
                                highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                                lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
    else:
        sim.broker.fill_at_open({s: p * (1 + gap) for s, p in sim.close_of(sim.prev_session(d)).items()},
                                partial=partial)
    sim.broker.set_close(sim.close_of(d))


def _sim(world, tmp_path, policy=C2, m=4, **kw):  # noqa: F811
    sim = Sim(world, tmp_path, order_policy=policy, slippage_bps=0.0, **kw)
    # every symbol is an ETF (cap 100%), so the 97% rotation between AAA and BBB passes validation
    sim.broker = FakeBroker(cash=100_000.0, margin_multiplier=m,
                            assets={s: AssetInfo(s, True, True, f"{s} ETF") for s in world})
    return sim


def _set_gap(bars: dict, d: date, gap: float) -> None:
    """Make the bars agree with a `gap` open on `d` (open = prior close × (1 + gap), range = [open, close])."""
    ts = pd.Timestamp(d)
    for df in bars.values():
        prev = float(df["close"].loc[:ts].iloc[-2])
        op = prev * (1 + gap)
        df.at[ts, "open"] = op
        df.at[ts, "high"] = max(op, float(df.at[ts, "close"]))
        df.at[ts, "low"] = min(op, float(df.at[ts, "close"]))


def _shadow_gap(sim: Sim, final_day: date, rc: RebalanceConfig) -> dict:
    """Shadow test as the engine's report computes it, from the state the engine wrote."""
    st = sim.state()
    t = pd.Timestamp(final_day)
    s0 = pd.Timestamp(st["start"]["session"])
    sessions = pd.DatetimeIndex([pd.Timestamp(x) for x in SESSIONS if s0 <= pd.Timestamp(x) <= t])
    decs = [d for d in st["decisions"] if pd.Timestamp(d["fill_date"]) <= t]
    sim_eq = simulate_equity(st["start"], decs, sim.bars, sessions, rc, slippage_bps=0.0, policy=sim.cfg_kw.get(
        "order_policy"))
    paper = pd.Series({pd.Timestamp(k): v for k, v in st["equity_log"].items()}).sort_index()
    return tracking(paper, sim_eq)


# ====================================================================== the shared pieces
def test_simulator_uses_the_engines_own_clip_and_safety():
    fn, safety = shadow._engine_clip()
    assert fn is clip_buys_to_buying_power and safety == BP_SAFETY
    assert engine_buy_budget(100_000.0) == pytest.approx(100_000.0 * (1 - BP_SAFETY))
    assert engine_buy_budget(100_000.0, order_buying_power=50_000.0) == pytest.approx(50_000.0 * (1 - BP_SAFETY))
    assert engine_buy_budget(100_000.0, open_buy_reserve=10_000.0, offset=5_000.0) == \
        pytest.approx(85_000.0 * (1 - BP_SAFETY))


@pytest.mark.parametrize("pol, trim", [(C2, 0.015), (C5, 0.045)])
def test_all_in_bootstrap_trim_size(pol, trim):
    """99% target at the prior close, reserved at close × (1 + collar), must fit 99.5% of cash."""
    day = plan_engine_legs({"SPY": 1.0}, {}, {"SPY": 500.0}, 100_000.0, 100_000.0, policy=pol,
                           rcfg=RebalanceConfig(), fractionable={"SPY": True})
    bought = sum(o.qty * o.est_price for o, _ in day.legs if o.side is Side.BUY) / 100_000.0
    assert day.clipped and bought == pytest.approx(0.99 - trim, abs=0.003)
    reserve = sum(o.qty * s.limit_price for o, s in day.legs if o.side is Side.BUY)
    assert reserve <= 100_000.0 * (1 - BP_SAFETY) + 1e-6


# ====================================================================== engine-on-FakeBroker parity, run by run
@pytest.mark.parametrize("m", [None, 1, 4])
def test_bootstrap_trim_then_next_day_top_up(world, tmp_path, m):  # noqa: F811
    sim = _sim(world, tmp_path, m=m)
    rep, day = run_and_compare(sim, D1, C2)
    assert rep["trade_reason"] == "bootstrap" and day.clipped
    _fill(sim, D1)
    w1 = sim.broker.qty["SPY"] * sim.close_of(D1)["SPY"] / sim.broker.equity()
    assert 0.965 < w1 < 0.98                                     # ~1.5% short of the 99% target
    rep, day = run_and_compare(sim, D2, C2)                      # repair: the top-up
    assert rep["trade_reason"] in ("repair", "rebalance_day") and any(o.side is Side.BUY for o, _ in day.legs)
    _fill(sim, D2)
    w2 = sim.broker.qty["SPY"] * sim.close_of(D2)["SPY"] / sim.broker.equity()
    assert w2 > 0.975 and sim.broker.cash >= 0


def test_rotation_with_partial_sell_waits_for_the_repair(world, tmp_path):  # noqa: F811
    """BBB 97% → AAA 97% on the Nov 2 rebalance: the sell's proceeds can't fund the same-auction buy, so the buy is
    clipped to the ~3% cash held before the auction; the sell half-fills; the repair buys what the filled half
    funds, and the next repair finishes the sell and the buy."""
    sim = _sim(world, tmp_path, strategy="test_monthly_alternating", params={"w": 0.97}, symbols=["AAA", "BBB"])
    rep, day = run_and_compare(sim, OCT20, C2)
    assert rep["trade_reason"] == "bootstrap" and not day.clipped      # 0.97 × 1.02 < 0.995: fits
    _fill(sim, OCT20)
    for d in [x for x in SESSIONS if OCT21 <= x < D1]:
        sim.run(d)
        _fill(sim, d)
    rep, day = run_and_compare(sim, D1, C2)
    assert rep["trade_reason"] == "rebalance_day" and day.clipped
    buy = sum(o.qty * s.limit_price for o, s in day.legs if o.side is Side.BUY)
    assert buy <= sim.broker.cash * (1 - BP_SAFETY) + 1e-6 < 0.05 * sim.broker.equity()
    _fill(sim, D1, partial={"BBB": 0.5})
    assert sim.broker.cash >= 0 and sim.broker.qty.get("BBB", 0) > 0
    rep, day = run_and_compare(sim, D2, C2)
    assert rep["trade_reason"] == "repair"
    assert {(o.symbol, o.side) for o, _ in day.legs} == {("AAA", Side.BUY), ("BBB", Side.SELL)}
    _fill(sim, D2)
    assert sim.broker.cash >= 0
    rep, day = run_and_compare(sim, D3, C2)
    assert rep["trade_reason"] == "repair"
    _fill(sim, D3)
    w = sim.broker.qty["AAA"] * sim.close_of(D3)["AAA"] / sim.broker.equity()
    assert w > 0.9 and "BBB" not in sim.broker.qty and sim.broker.cash >= 0


@pytest.mark.parametrize("pol", [C2, C5])
def test_gap_up_open_inside_the_collar_never_borrows(world, tmp_path, pol):  # noqa: F811
    gap = 0.015 if pol is C2 else 0.04
    sim = _sim(world, tmp_path, policy=pol, m=4)
    _set_gap(sim.bars, D1, gap)
    rep, day = run_and_compare(sim, D1, pol)
    assert day.clipped
    _fill(sim, D1)
    assert sim.broker.cash >= 0                                         # buys filled above the close, inside cash
    run_and_compare(sim, D2, pol)
    _fill(sim, D2)
    assert sim.broker.cash >= 0


def test_normal_day_nothing_clipped_identical_plan(world, tmp_path):  # noqa: F811
    """10% rotation: cash-funded, the budget doesn't bind, engine and simulator agree and nothing waits."""
    sim = _sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    rep, day = run_and_compare(sim, OCT20, C2)
    assert not day.clipped
    _fill(sim, OCT20)
    for d in [x for x in SESSIONS if OCT21 <= x < D1]:
        sim.run(d)
        _fill(sim, d)
    rep, day = run_and_compare(sim, D1, C2)
    assert rep["trade_reason"] == "rebalance_day" and not day.clipped
    assert {(o.symbol, o.side) for o, _ in day.legs} == {("AAA", Side.BUY), ("BBB", Side.SELL)}


def test_market_policy_parity(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path, policy=MARKET, strategy="test_monthly_alternating", params={"w": 0.97},
               symbols=["AAA", "BBB"])
    run_and_compare(sim, OCT20, MARKET)
    _fill(sim, OCT20)
    for d in [x for x in SESSIONS if OCT21 <= x < D1]:
        sim.run(d)
        _fill(sim, d)
    rep, day = run_and_compare(sim, D1, MARKET)
    assert day.clipped                                                 # rotation: sell-funded buy waits


# ====================================================================== end to end: the shadow test's score
def _drive(sim: Sim, days: list[date], gaps: dict[date, float] | None = None) -> RebalanceConfig:
    gaps = gaps or {}
    for d, g in gaps.items():
        _set_gap(sim.bars, d, g)
    for d in days:
        rep = sim.run(d)
        assert rep["status"] == "ok", rep["checks"]
        _fill(sim, d)
    return RebalanceConfig(**rep["rebalance_config"])


@pytest.mark.parametrize("scenario", ["bootstrap", "rotation", "gap_up"])
def test_shadow_simulator_tracks_paper_exactly(world, tmp_path, scenario, monkeypatch):  # noqa: F811
    """The exam's A1–A3 measured on a FakeBroker paper account that fills exactly like `simulate_fill`: with the
    engine's budget in the simulator the gap is float noise; with the old simulator (no budget) it is not.
    Pre-open runs only, so the engine runs with ``postopen=False`` (next-day repair); with the same-morning pass:
    tests/test_postopen.py::test_shadow_simulator_tracks_paper_with_the_postopen_pass."""
    kw = {} if scenario != "rotation" else dict(strategy="test_monthly_alternating", params={"w": 0.97},
                                                symbols=["AAA", "BBB"])
    sim = _sim(world, tmp_path, postopen=False, **kw)
    days = [x for x in SESSIONS if (OCT20 if scenario == "rotation" else D1) <= x <= D4]
    rc = _drive(sim, days, {D1: 0.015} if scenario == "gap_up" else None)
    tr = _shadow_gap(sim, D4, rc)
    assert tr["days"] >= 3 and abs(tr["cumulative_gap"]) < 1e-6, tr
    assert tr["te_annualized"] < 1e-5, tr
    monkeypatch.setattr(shadow, "_engine_clip", lambda: ((lambda legs, available, **k: (legs, None)), BP_SAFETY))
    old = _shadow_gap(sim, D4, rc)
    assert abs(old["cumulative_gap"]) > 1e-5 and abs(old["cumulative_gap"]) > 50 * abs(tr["cumulative_gap"]), old


# ====================================================================== small-account study uses the same rules
def _panels(sim_bars: dict) -> Panels:
    f = {k: pd.DataFrame({s: df[k] for s, df in sim_bars.items()}) for k in ("open", "high", "low", "close", "volume")}
    return Panels(**f)


def test_small_account_bootstrap_matches_the_engine(world, tmp_path):  # noqa: F811
    """small_account plans with the same legs as the engine for an all-in bootstrap and (next-day rule,
    ``postopen=False``) buys the rest a day later; the same-morning pass: tests/test_postopen.py."""
    p = _panels(world)
    idx = p.index[(p.index >= pd.Timestamp(date(2026, 10, 30))) & (p.index <= pd.Timestamp(D4))]
    w = pd.DataFrame({"SPY": 1.0}, index=idx)
    cfg = SmallAccountConfig(policy=C2, slippage_bps=0.0, postopen=False)
    r = simulate_small_account(w, p, capital=100_000.0, rebalance=pd.DatetimeIndex([idx[0]]), start=idx[0], end=D4,
                               cfg=cfg)
    assert r.events["bp_clipped"] >= 1 and r.events["retries"] >= 1
    o = r.orders
    d1 = o[o["date"] == pd.Timestamp(D1)]
    day = plan_engine_legs({"SPY": 1.0}, {}, {"SPY": float(p.close.at[idx[0], "SPY"])}, 100_000.0, 100_000.0,
                           policy=C2, rcfg=RebalanceConfig(), fractionable={"SPY": True})
    assert sorted(d1["qty"].round(9)) == sorted(round(o_.qty, 9) for o_, _ in day.legs)
    assert (o["date"] == pd.Timestamp(D2)).any()                       # the top-up
    assert (r.cash >= -1e-9).all()
    legacy = simulate_small_account(w, p, capital=100_000.0, rebalance=pd.DatetimeIndex([idx[0]]), start=idx[0],
                                    end=D4, cfg=SmallAccountConfig(policy=C2, slippage_bps=0.0, engine_budget=False))
    assert legacy.events["bp_clipped"] == 0 and not (legacy.orders["date"] == pd.Timestamp(D2)).any()
