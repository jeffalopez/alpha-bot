"""Paper shadow test: paper fills and equity vs. what the backtest simulator assumes (CLAUDE.md §4).

- `fill_slippage`: each actual fill vs. the official **open** of its fill day (raw bars). The
  backtest assumes a fill at that open plus `slippage_bps` (5) against us. Slippage here is signed
  so that positive = worse than the open (buys above it, sells below it).
- `simulate_equity`: replays the engine's own decision log through the backtest's rules. It starts
  from the paper account at the start session, fills each logged target at the next open with
  5 bps slippage, fractional shares, the same band, min notional, and cash buffer, then marks to
  the close. Split-adjusted (not dividend-adjusted) prices are used, because Alpaca paper doesn't
  pay dividends. The paper-minus-simulator gap is the tracking error.
- Order policy: with ``policy`` (or a decision's logged ``order_policy``) in ``collar`` mode the
  simulator does what the engine does: it sizes at the prior close, builds the same legs (``opg``
  whole shares + ``day`` fractional) collared around that close, prices each leg with
  `orders_policy.simulate_fill` on the day's open/high/low, and retries a target with unfilled legs on
  the following sessions (up to ``max_retries``). ``market`` (the default) keeps the original model
  (sized and filled at the open).
- **Never borrow (both modes)**: the simulator budgets buys exactly as the live engine does
  (`plan_engine_legs`, which calls the engine's own `live.clip_buys_to_buying_power`): the legs that
  `plan_rebalance` plans are cut so that the BUY legs, reserved at their limit price (the sizing price for a
  market leg), fit ``(1 − BP_SAFETY) ×`` the cash held before the auction. Same-auction sell proceeds don't
  count, so a rotation's buys that only those sells would fund, and the ~1.5% (2% collar; ~4.5% at 5%) of an
  all-in bootstrap that doesn't fit at the limit, wait one session: a clipped day is retried like a missed
  leg, and the engine's own ``repair`` decision (logged in the decision log) tops it up the next session.
- **Post-open buy leg** (`execution/postopen.py`; replayed only on days whose pass ran: it marks the day's
  decision ``"postopen": true``): when a day's buys were clipped, the same session's post-open pass re-plans
  toward the same target at the same prior close, from the positions and cash after the morning fills, BUY legs
  of the clipped symbols only (`plan_postopen_legs`: ``day`` limits collared around the prior close, the same
  never-borrow budget). Its legs are priced on the day's bar like any ``day`` limit (`simulate_fill`: at the open
  when the limit is marketable there, else at the limit if the range reaches it). Only a shortfall left after that
  pass waits for the next session. Residual vs paper: the real pass fills ~09:45 ET, not at the open.
  Since 2026-11-03 the LIVE pass also completes legs Alpaca PAPER let expire (paper has no real auction:
  research/topics/broker-alpaca-live.md; sells first, current-price collar capped at the original one). The
  simulator deliberately keeps the real-auction model (a collared leg fills at the official open when inside its
  limit), so paper-vs-simulator tracking error measures that paper-execution artifact instead of hiding it.
- Execution vehicles (execution/vehicles.py): the engine logs each decision's ``weights`` in TRADED symbols
  (plus ``signal_weights`` and the ``vehicles`` map it used), so the replay trades the same funds at their own
  prices. ``vehicles=`` maps decisions logged in signal symbols (no ``vehicles`` key) the same way, e.g. for
  replaying a paper decision log as the live account would trade it.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from alpha_bot.core.types import Side
from alpha_bot.execution import postopen as _po
from alpha_bot.execution.base import OrderInfo
from alpha_bot.execution.orders_policy import (
    MARKET,
    OrderPolicy,
    OrderSpec,
    limit_price,
    simulate_fill,
    to_order_spec,
)
from alpha_bot.execution.rebalance import PlannedOrder, RebalanceConfig, RebalancePlan, plan_rebalance


# ====================================================================== the engine's buy budget (never borrow)
def _engine_clip():
    """The live engine's own clip and safety margin. Imported lazily: live.py imports this module."""
    from alpha_bot.execution.live import BP_SAFETY, clip_buys_to_buying_power
    return clip_buys_to_buying_power, BP_SAFETY


def engine_buy_budget(cash_before_auction: float, order_buying_power: float | None = None,
                      open_buy_reserve: float = 0.0, offset: float = 0.0) -> float:
    """What new buy legs may reserve, as `LiveEngine._clip_to_buying_power` computes it: ``min(order buying
    power − offset, cash − offset − open buys already at the broker) × (1 − BP_SAFETY)``. `cash_before_auction`
    is the account's cash, which counts only sells that have already FILLED (H1: never borrow)."""
    _, safety = _engine_clip()
    cash_avail = float(cash_before_auction) - offset - open_buy_reserve
    effective = cash_avail if order_buying_power is None else min(order_buying_power - offset, cash_avail)
    return effective * (1 - safety)


@dataclass
class EngineLegs:
    """One run's order legs exactly as the live engine would submit them (before submission)."""
    plan: RebalancePlan
    legs: list[tuple[PlannedOrder, OrderSpec]]
    budget: float
    clip: dict | None                  # `clip_buys_to_buying_power` info; None = the buys fitted
    skipped: list[dict] = field(default_factory=list)   # post-open legs left out (price beyond the collar)

    @property
    def clipped(self) -> bool:
        """Buys were cut: the engine marks the trade incomplete and its repair run buys the rest."""
        return self.clip is not None


def plan_engine_legs(targets: dict[str, float], positions: dict[str, float], prices: dict[str, float],
                     equity: float, cash: float, *, policy: OrderPolicy, rcfg: RebalanceConfig,
                     fractionable: dict[str, bool] | None = None, buying_power: float | None = None,
                     order_buying_power: float | None = None, frozen: frozenset[str] = frozenset()) -> EngineLegs:
    """The live engine's order pipeline as one pure function: `plan_rebalance` at the sizing `prices` (the prior
    close) → `to_order_spec` under `policy` (collared around those prices) → the never-borrow clip against
    `engine_buy_budget(cash, order_buying_power)`. The shadow simulator and `backtest/small_account.py` use it;
    tests/test_engine_budget_parity.py proves it equals what `LiveEngine` submits on a FakeBroker."""
    clip_fn, _ = _engine_clip()
    plan = plan_rebalance(targets, positions, prices, equity, cash, fractionable=fractionable, cfg=rcfg,
                          frozen=frozen, buying_power=buying_power)
    legs = [(i, o, to_order_spec(o.symbol, o.side, o.qty, o.time_in_force, prices.get(o.symbol, o.est_price),
                                 policy, o.leg)) for i, o in enumerate(plan.orders)]
    budget = engine_buy_budget(cash, order_buying_power)
    out, info = clip_fn(legs, budget)
    return EngineLegs(plan, [(o, spec) for _, o, spec in out], budget, info)


def postopen_policy(policy: OrderPolicy) -> OrderPolicy:
    """The post-open pass always sends protective limits: the slot's collar, or `postopen.DEFAULT_COLLAR`."""
    if policy.mode == "collar":
        return policy
    return OrderPolicy("collar", _po.DEFAULT_COLLAR, policy.max_retries, policy.gap_skip_pct, policy.slippage_bps)


def postopen_limit(side: Side, prior_close: float, current: float | None, collar: float,
                   gap_collar: float | None = None) -> tuple[float | None, str | None]:
    """Limit of one post-open ``day`` leg, or (None, why) when the leg must be skipped. Pure.

    Two collars, the tighter one wins: the slot's collar around the CURRENT price (quote mid / last trade at
    submission), so the order is a marketable limit that fills at a sane price now, AND the morning's original
    collar around the prior close, so the pass never pays more (or sells for less) than the opening order could
    have. When the current price is already beyond the original collar (a gap the morning's limit would not have
    filled either) the leg is skipped: the pass never chases a gap. Unknown current price → the original collar
    alone (the pre-2026-11-03 rule: never worse, possibly unfilled).

    `gap_collar` (the kill-switch flatten's SELLS only, `FLATTEN_GAP_MULT` × its collar): an emergency exit does not
    wait for a gap to close. A price beyond the original collar but inside `gap_collar` around the prior close gets
    the slot's collar around the current price, floored at the `gap_collar` limit (a protective limit, never a
    market order); a price beyond even that is skipped like any gap (the next morning's flatten re-plans it)."""
    orig = limit_price(side, prior_close, collar)
    if current is None or not (math.isfinite(current) and current > 0):
        return orig, None
    if side is Side.BUY:
        if current > orig + 1e-9:
            return None, (f"price {current:.4f} is above the original collar limit {orig:.4f} "
                          f"(prior close {prior_close:.4f} + {collar:.1%}): not chasing the gap")
        return min(limit_price(side, current, collar), orig), None
    if current < orig - 1e-9:
        if gap_collar is not None and gap_collar > collar:
            floor = limit_price(side, prior_close, gap_collar)
            if current >= floor - 1e-9:
                return max(limit_price(side, current, collar), floor), None
            return None, (f"price {current:.4f} is below even the widened flatten limit {floor:.4f} "
                          f"(prior close {prior_close:.4f} - {gap_collar:.1%}): not chasing the gap")
        return None, (f"price {current:.4f} is below the original collar limit {orig:.4f} "
                      f"(prior close {prior_close:.4f} - {collar:.1%}): not chasing the gap")
    return max(limit_price(side, current, collar), orig), None


def plan_postopen_legs(targets: dict[str, float], positions: dict[str, float], prices: dict[str, float],
                       equity: float, cash: float, *, policy: OrderPolicy, rcfg: RebalanceConfig,
                       symbols: set[str] | frozenset[str] | list[str], fractionable: dict[str, bool] | None = None,
                       buying_power: float | None = None, order_buying_power: float | None = None,
                       open_buy_reserve: float = 0.0, offset: float = 0.0,
                       frozen: frozenset[str] = frozenset(),
                       open_buy_qty: dict[str, float] | None = None,
                       sell_symbols: set[str] | frozenset[str] | list[str] = (),
                       open_sell_qty: dict[str, float] | None = None,
                       ref_prices: dict[str, float] | None = None,
                       gap_collar: float | None = None,
                       guard_prices: dict[str, float] | None = None,
                       sell_caps: dict[str, float] | None = None) -> EngineLegs:
    """The post-open pass (`execution/postopen.py`) as one pure function, shared by the engine and both simulators.

    `positions` / `cash` are AFTER the morning auction; `prices` are the morning's sizing prices (the prior close)
    and `equity` = cash + positions marked at them. `plan_rebalance` toward `targets` with one ``day`` order per
    symbol; only the BUY legs of `symbols` and the SELL legs of `sell_symbols` (what the morning sent or clipped)
    are kept, as ``day`` limits collared around the prior close (`postopen_policy`), leg `postopen.LEG`; then the
    never-borrow clip of the BUYS against `engine_buy_budget(cash, order_buying_power, open_buy_reserve, offset)`
    (sells are never clipped; their proceeds count only once FILLED, i.e. in `cash`). Buy legs the clip leaves under
    ``rcfg.min_notional`` are dropped. ``clip`` is None only when every wanted buy fitted.

    `open_buy_qty` / `open_sell_qty`: shares this fill day's orders still OPEN at the broker may yet buy / sell
    (a morning ``f`` ``day`` leg, this pass's own sells), counted as already traded so the pass never tops up past
    the target nor sells twice (an open buy's cash is `open_buy_reserve`; an open sell's proceeds count for
    nothing). `ref_prices` (live engine: the current quote mid / last trade): each limit is `postopen_limit`, and a
    leg whose price is beyond the original collar is left out and listed in ``skipped``. `gap_collar` (the live
    kill-switch flatten's sell-only pass): sells beyond the original collar get `postopen_limit`'s widened
    protective limit instead (listed in ``plan.notes``). `guard_prices` (live engine's spread guard,
    `live.spread_guard`): per symbol, a buy's limit is at most / a sell's at least this price (tighter only).

    The simulators model a REAL opening auction (legs fill at the official open), so they call this exactly as
    before 2026-11-03: buys of the clipped symbols, no sells, no `ref_prices`, no open legs: the same plans. The
    live engine's wider pass (legs Alpaca PAPER let expire, research/topics/broker-alpaca-live.md) is a paper
    execution artifact the simulators deliberately don't copy, so paper-vs-research tracking stays measurable."""
    clip_fn, _ = _engine_clip()
    if rcfg.order_style == "opg_whole":                 # whole-shares-only stays whole in the post-open pass too
        fractionable = {}
    if open_buy_qty or open_sell_qty:
        positions = dict(positions)
        for s, q in (open_buy_qty or {}).items():
            if q > 0:
                positions[s] = positions.get(s, 0.0) + q
        for s, q in (open_sell_qty or {}).items():
            if q > 0:
                positions[s] = max(positions.get(s, 0.0) - q, 0.0)
    if sell_caps:                                        # paper split view: the broker's shares minus open sells
        sell_caps = {s: max(float(q) - max((open_sell_qty or {}).get(s, 0.0), 0.0), 0.0) for s, q in sell_caps.items()}
    plan = plan_rebalance(targets, positions, prices, equity, cash, fractionable=fractionable,
                          cfg=replace(rcfg, order_style="day"), frozen=frozen, buying_power=buying_power,
                          sell_caps=sell_caps)
    pol = postopen_policy(policy)
    want = {Side.BUY: set(symbols), Side.SELL: set(sell_symbols)}
    legs, skipped = [], []
    for i, o in enumerate(plan.orders):
        if o.symbol not in want[o.side]:
            continue
        prior = prices.get(o.symbol, o.est_price)
        spec = to_order_spec(o.symbol, o.side, o.qty, "day", prior, pol, _po.LEG)
        if ref_prices is not None:
            cur = ref_prices.get(o.symbol)
            gc = gap_collar if o.side is Side.SELL else None
            lim, why = postopen_limit(o.side, prior, cur, pol.collar_pct, gc)
            if why is not None:
                skipped.append({"symbol": o.symbol, "side": o.side.value, "qty": o.qty, "prior_close": prior,
                                "current": cur, "collar_pct": pol.collar_pct, "reason": why})
                continue
            if gc is not None and lim is not None and lim < spec.limit_price - 1e-9:
                plan.notes.append(f"flatten {o.symbol}: price {cur:.4f} beyond the {pol.collar_pct:.1%} collar; "
                                  f"protective limit {lim:.4f} (floor: prior close - {gc:.1%})")
            g = (guard_prices or {}).get(o.symbol)
            if lim is not None and g is not None and g > 0:
                lim = min(lim, g) if o.side is Side.BUY else max(lim, g)
            spec = replace(spec, limit_price=lim)
        legs.append((i, replace(o, leg=_po.LEG, time_in_force="day"), spec))
    budget = engine_buy_budget(cash, order_buying_power, open_buy_reserve, offset)
    out, info = clip_fn(legs, budget, rcfg.min_fractional_notional)
    kept = [(o, s) for _, o, s in out if o.side is Side.SELL or o.notional >= rcfg.min_notional - 1e-9]
    if len(kept) < len(out) and info is None:          # can't happen unclipped (the plan respects min_notional)
        info = {"reserve_before": 0.0, "reserve_after": 0.0, "clipped_reserve": 0.0, "legs": []}
    sub = RebalancePlan(orders=[o for o, _ in kept], skipped=plan.skipped, effective_targets=plan.effective_targets,
                        equity=equity, buy_notional=sum(o.notional for o, _ in kept if o.side is Side.BUY),
                        sell_notional=sum(o.notional for o, _ in kept if o.side is Side.SELL),
                        buy_scale=plan.buy_scale, notes=list(plan.notes))
    return EngineLegs(sub, kept, budget, info, skipped)


def plan_cure_sells(cure: dict[str, float], filled: dict[str, float], positions: dict[str, float],
                    prices: dict[str, float], equity: float, *, policy: OrderPolicy,
                    open_sell_qty: dict[str, float] | None = None,
                    ref_prices: dict[str, float] | None = None) -> EngineLegs:
    """The live post-open pass of a ``raise_cash`` morning (F3 overdraft cure; Alpaca PAPER lets its OPG sells
    expire: research/topics/broker-alpaca-live.md). Pure; SELLS only, never a buy.

    `cure` = the shares the morning's `rebalance.raise_cash_plan` decided to sell per symbol; `filled` = what the
    morning's legs of those sells already filled. Each symbol sells exactly the rest, ``cure − filled``, capped at
    the shares held minus the shares open sells may still sell (never short), whole shares (the cure is whole
    shares). Limits as every post-open leg (`postopen_limit`: the slot's collar around the current price, never
    worse than the original collar around the prior close; a price beyond it → skipped with its reason)."""
    pol = postopen_policy(policy)
    orders, legs, skipped = [], [], []
    for s in sorted(cure):
        held = max(positions.get(s, 0.0) - max((open_sell_qty or {}).get(s, 0.0), 0.0), 0.0)
        q = float(math.floor(min(float(cure[s]) - float(filled.get(s, 0.0)), held) + 1e-9))
        prior = prices.get(s)
        if q < 1 or not prior or prior <= 0:
            continue
        o = PlannedOrder(s, Side.SELL, q, "day", prior, _po.LEG)
        spec = to_order_spec(s, Side.SELL, q, "day", prior, pol, _po.LEG)
        if ref_prices is not None:
            cur = ref_prices.get(s)
            lim, why = postopen_limit(Side.SELL, prior, cur, pol.collar_pct)
            if why is not None:
                skipped.append({"symbol": s, "side": "sell", "qty": q, "prior_close": prior, "current": cur,
                                "collar_pct": pol.collar_pct, "reason": why})
                continue
            spec = replace(spec, limit_price=lim)
        orders.append(o)
        legs.append((o, spec))
    plan = RebalancePlan(orders=orders, skipped=[], effective_targets={}, equity=equity,
                         sell_notional=sum(o.notional for o in orders),
                         notes=[f"raise_cash post-open: sell the rest of the cure {dict(sorted(cure.items()))}"])
    return EngineLegs(plan, legs, 0.0, None, skipped)


def clipped_symbols(clip: dict | None) -> list[str]:
    """The symbols whose buy legs a clip cut (or dropped): what the post-open pass may still buy."""
    return sorted({r["symbol"] for r in (clip or {}).get("legs", []) if r["qty_after"] < r["qty_before"]})


# ====================================================================== the LIVE account's trade day
@dataclass(frozen=True)
class LiveSteps:
    """The live engine's planner settings for one account: the morning's, the post-open pass's, the top-up's."""
    morning: RebalanceConfig
    postopen: RebalanceConfig
    topup: RebalanceConfig
    policy: OrderPolicy


def live_steps_of(morning: RebalanceConfig, policy: OrderPolicy) -> LiveSteps:
    """`LiveSteps` from the live engine's morning settings (`live_mode.live_rebalance_config`'s output, which
    `LiveModeEngine._rebalance_config` returns): the post-open pass and the top-up come from the engine's own
    `live_mode.live_postopen_config` (imported lazily: live_mode imports this module). Never restated (lesson L9)."""
    from alpha_bot.execution.live_mode import live_postopen_config
    return LiveSteps(morning, live_postopen_config(morning, topup=False), live_postopen_config(morning, topup=True),
                     policy)


@dataclass
class LiveDay:
    """What one simulated live trade day did."""
    morning: EngineLegs
    orders: int = 0
    unfilled: bool = False          # a leg did not fill (collar beyond the day's range)
    clipped: bool = False           # buys still cut after the last buy pass: the next run's repair buys the rest
    notes: list[str] = field(default_factory=list)


Fill = Callable[[PlannedOrder, OrderSpec, str], bool]


def live_trade_day(targets: dict[str, float], positions: dict[str, float], prices: dict[str, float],
                   cash: Callable[[], float], *, steps: LiveSteps, fractionable: dict[str, bool] | None,
                   fill: Fill) -> LiveDay:
    """One trade day of the LIVE engine (`LiveModeEngine`), shared by the simulators that model the live account
    (the shadow simulator in live mode, `backtest/small_account.py`'s G5 run, the small-account fidelity check):

    1. morning (pre-open): `plan_engine_legs` with ``steps.morning`` (the collar-covering cash buffer) at the sizing
       `prices` (the prior close); only the whole-share legs are sent (``PREMARKET_FRACTIONAL`` False, audit M2),
       sells first; every fractional remainder is left to the post-open pass;
    2. the post-open pass (``steps.postopen``) for the morning's symbols: its sells, then its buys re-planned from
       the account after the sells (the engine waits for them, then re-reads the account);
    3. the leftover-cash top-up (``steps.topup``: the target cash buffer, ``INVEST_LEFTOVER``) for the same buys.

    `fill(order, spec, phase)` fills one leg (phase ``open`` / ``postopen``) and updates the caller's book:
    `positions` (this dict, mutated) and the cash `cash()` reads. False = the leg did not fill."""
    def equity() -> float:
        return cash() + sum(q * prices[k] for k, q in positions.items() if k in prices)

    m = plan_engine_legs(targets, positions, prices, equity(), cash(), policy=steps.policy, rcfg=steps.morning,
                         fractionable=fractionable, order_buying_power=cash())
    day = LiveDay(m, clipped=m.clipped, notes=list(m.plan.notes))
    for o, spec in sorted((x for x in m.legs if x[0].leg != "f"), key=lambda x: x[0].side is Side.BUY):
        day.orders += 1
        day.unfilled |= not fill(o, spec, "open")
    buys = sorted({o.symbol for o in m.plan.orders if o.side is Side.BUY})
    sells = sorted({o.symbol for o in m.plan.orders if o.side is Side.SELL})
    for rcfg, syms, sell_syms in ((steps.postopen, [], sells), (steps.postopen, buys, []), (steps.topup, buys, [])):
        if not (syms or sell_syms):
            continue
        p = plan_postopen_legs(targets, positions, prices, equity(), cash(), policy=steps.policy, rcfg=rcfg,
                               symbols=syms, sell_symbols=sell_syms, fractionable=fractionable,
                               order_buying_power=cash())
        day.notes += p.plan.notes
        if syms:
            day.clipped = p.clipped
        for o, spec in p.legs:
            day.orders += 1
            day.unfilled |= not fill(o, spec, "postopen")
    return day


def fill_slippage(orders: list[OrderInfo], opens: dict[str, float], fill_date: str) -> list[dict]:
    """Each fill vs the official open of its fill day (``slippage_bps``: what a live opening order faces)."""
    rows = []
    for o in orders:
        if o.filled_qty <= 0 or not o.filled_avg_price:
            continue
        op = opens.get(o.symbol)
        sign = 1.0 if o.side == "buy" else -1.0
        bps = sign * (o.filled_avg_price / op - 1) * 1e4 if op and op > 0 else None
        rows.append({"fill_date": fill_date, "symbol": o.symbol, "side": o.side, "qty": o.filled_qty,
                     "fill_price": o.filled_avg_price, "open": op, "slippage_bps": bps,
                     "notional": o.filled_qty * o.filled_avg_price, "tif": o.time_in_force,
                     "client_order_id": o.client_order_id,
                     **({"pass": "postopen"} if _po.is_postopen_cid(o.client_order_id) else {})})
    return rows


def with_fill_refs(fills: list[dict], refs: dict[str, tuple[float | None, str | None]] | None) -> list[dict]:
    """Copies of `fills` (``shadow_fills`` rows) where each post-open fill with a fill-time reference in `refs`
    (client order id → (price, kind), `telemetry.fill_refs`: the pass's quote mid at submission, ~09:45 ET) also
    carries ``ref_price`` / ``ref_kind`` / ``ref_slippage_bps`` (positive = worse). Pure execution quality: on paper,
    with no opening auction and fills 14+ minutes late, the open benchmark is mostly timing. An opening order's
    fill-time reference IS the open, so it gets nothing. Never mutates `fills` (the engine state stays as it was)."""
    out = []
    for f in fills:
        ref, kind = (refs or {}).get(str(f.get("client_order_id") or "")) or (None, None)
        px = f.get("fill_price")
        if f.get("pass") == "postopen" and ref and ref > 0 and px and float(px) > 0:
            sign = 1.0 if f.get("side") == "buy" else -1.0
            f = {**f, "ref_price": ref, "ref_kind": kind, "ref_slippage_bps": sign * (float(px) / ref - 1) * 1e4}
        out.append(f)
    return out


def fill_ref_summary(rows: list[dict]) -> dict:
    """Post-open fills vs their fill-time reference (``ref_slippage_bps``); n=0 when none has one."""
    ok = [r for r in rows if r.get("ref_slippage_bps") is not None]
    if not ok:
        return {"n": 0, "weighted_bps": None, "mean_bps": None}
    n = np.array([r["notional"] for r in ok])
    b = np.array([r["ref_slippage_bps"] for r in ok])
    return {"n": len(ok), "weighted_bps": float((n * b).sum() / n.sum()) if n.sum() > 0 else None,
            "mean_bps": float(b.mean()), "max_abs_bps": float(np.abs(b).max())}


def slippage_summary(rows: list[dict], *, postopen: bool = False) -> dict:
    """Fill vs the official open. Post-open fills (``pass == "postopen"``, ~09:45 ET) are measured apart
    (`postopen=True`): against the open they carry the first minutes' move, which is not auction slippage."""
    ok = [r for r in rows if r.get("slippage_bps") is not None and (r.get("pass") == "postopen") == postopen]
    if not ok:
        return {"n": 0, "weighted_bps": None, "mean_bps": None}
    n = np.array([r["notional"] for r in ok])
    b = np.array([r["slippage_bps"] for r in ok])
    return {"n": len(ok), "weighted_bps": float((n * b).sum() / n.sum()) if n.sum() > 0 else None,
            "mean_bps": float(b.mean()), "max_abs_bps": float(np.abs(b).max())}


def _at(df: pd.DataFrame, d: pd.Timestamp, s: str) -> float:
    return float(df.at[d, s]) if s in df else float("nan")


def _entry_policy(d: dict, default: OrderPolicy) -> OrderPolicy:
    p = d.get("order_policy")
    if not p:
        return default
    if p.get("mode") != "collar":
        return MARKET
    return OrderPolicy("collar", float(p.get("collar_pct") or default.collar_pct),
                       int(p.get("max_retries", default.max_retries)))


def _record(fills: list[dict] | None, d: pd.Timestamp, o, price: float) -> None:
    if fills is not None and o.qty > 0:
        fills.append({"date": str(pd.Timestamp(d).date()), "symbol": o.symbol,
                      "side": "sell" if o.side is Side.SELL else "buy", "qty": float(o.qty), "price": float(price)})


def simulate_equity(start: dict, decisions: list[dict], bars: dict[str, pd.DataFrame], sessions: pd.DatetimeIndex,
                    rcfg: RebalanceConfig, slippage_bps: float = 5.0,
                    policy: OrderPolicy | None = None, vehicles: dict[str, str] | None = None,
                    postopen: bool | None = None, fills: list[dict] | None = None,
                    live: bool = False) -> pd.Series:
    """Simulated equity at each close in `sessions` (start session first).

    start = {"session", "cash", "positions_value": {sym: $}}; decisions = [{"fill_date", "weights",
    "trade": bool, optional "order_policy": {"mode", "collar_pct", "max_retries"}, optional "postopen": bool}];
    bars = split-adjusted OHLC by symbol (session-date index). `policy` applies to decisions that don't log
    their own (None = market). `vehicles` maps signal-symbol decisions to traded symbols (see module doc).
    `postopen` None = each decision's own flag (decisions logged before the post-open pass existed have none: no
    pass), True / False forces it. `fills`: if a list is given, every simulated fill is appended to it as
    {date, symbol, side, qty, price} (the after-tax ledger reads them; measurement only).
    `live` (the LIVE account, `LiveModeEngine`; collared decisions): each trade day is `live_trade_day` with the
    engine's own settings from `rcfg` (its `live_rebalance_config`) via `live_steps_of`: whole shares at the open,
    then the post-open pass and the leftover-cash top-up to the target buffer, priced on the day's bar. Off (paper,
    the forward exam, virtual entries): unchanged, byte for byte.
    """
    if vehicles:
        from alpha_bot.execution.vehicles import map_weights
        decisions = [d if "vehicles" in d else {**d, "weights": map_weights(d.get("weights", {}), vehicles)}
                     for d in decisions]
    sessions = pd.DatetimeIndex(sessions).sort_values()
    t0 = pd.Timestamp(start["session"])
    sessions = sessions[sessions >= t0]
    if len(sessions) == 0:
        return pd.Series(dtype=float)
    syms = sorted(set(start.get("positions_value", {})) | {s for d in decisions for s in d.get("weights", {})})
    close = pd.DataFrame({s: bars[s]["close"] for s in syms if s in bars}).reindex(sessions).ffill()
    opn = pd.DataFrame({s: bars[s]["open"] for s in syms if s in bars}).reindex(sessions)
    shares: dict[str, float] = {}
    for s, v in start.get("positions_value", {}).items():
        px = close[s].iloc[0] if s in close and not math.isnan(close[s].iloc[0]) else float("nan")
        shares[s] = v / px if px and not math.isnan(px) else 0.0
    cash = float(start["cash"])
    by_date = {pd.Timestamp(d["fill_date"]): d for d in decisions if d.get("trade")}
    slip = slippage_bps / 1e4
    sim_cfg = RebalanceConfig(min_notional=rcfg.min_notional, band=rcfg.band, cash_buffer=rcfg.cash_buffer,
                              order_style="day")
    default = policy or MARKET
    hi = pd.DataFrame({s: bars[s]["high"] for s in syms if s in bars and "high" in bars[s]}).reindex(sessions)
    lo = pd.DataFrame({s: bars[s]["low"] for s in syms if s in bars and "low" in bars[s]}).reindex(sessions)
    retry: tuple[dict, OrderPolicy, int, bool] | None = None   # target with unfilled legs, retries left, post-open
    eq = []
    for i, d in enumerate(sessions):
        todo = None
        if i > 0 and d in by_date:
            pol = _entry_policy(by_date[d], default)
            po = bool(by_date[d].get("postopen")) if postopen is None else postopen
            todo = (by_date[d]["weights"], pol, pol.max_retries, po)
        elif i > 0 and retry is not None:
            todo = retry
        retry = None
        if todo is not None and todo[1].mode == "collar":
            w, pol, left, po = todo
            ref = {s: float(close[s].iloc[i - 1]) for s in close if not math.isnan(close[s].iloc[i - 1])}
            equity_ref = cash + sum(q * ref.get(s, 0.0) for s, q in shares.items())
            if equity_ref > 0 and live:
                def fill(o, spec, _phase, d=d) -> bool:
                    nonlocal cash
                    fp = simulate_fill(spec, _at(opn, d, o.symbol), _at(hi, d, o.symbol), _at(lo, d, o.symbol),
                                       slippage_bps)
                    if fp is None:
                        return False
                    cash += o.qty * fp if o.side is Side.SELL else -o.qty * fp
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
                    _record(fills, d, o, fp)
                    return True

                lday = live_trade_day(w, shares, ref, lambda: cash, steps=live_steps_of(rcfg, pol),  # noqa: B023
                                      fractionable={s: True for s in ref}, fill=fill)
                if (lday.unfilled or lday.clipped) and left > 0:
                    retry = (w, pol, left - 1, po)
            elif equity_ref > 0:
                rc = RebalanceConfig(min_notional=rcfg.min_notional, band=rcfg.band, cash_buffer=rcfg.cash_buffer,
                                     order_style=rcfg.order_style)
                day = plan_engine_legs(w, shares, ref, equity_ref, cash, policy=pol,
                                       fractionable={s: True for s in ref}, rcfg=rc)
                unfilled = False
                for o, spec in day.legs:
                    fp = simulate_fill(spec, _at(opn, d, o.symbol), _at(hi, d, o.symbol), _at(lo, d, o.symbol),
                                       slippage_bps)
                    if fp is None:
                        unfilled = True
                        continue
                    cash += o.qty * fp if o.side is Side.SELL else -o.qty * fp
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
                    _record(fills, d, o, fp)
                clipped = day.clipped                    # clipped buys: the post-open pass / the repair buys the rest
                if clipped and po:
                    eq_post = cash + sum(q * ref.get(s, 0.0) for s, q in shares.items())
                    post = plan_postopen_legs(w, shares, ref, eq_post, cash, policy=pol, rcfg=rc,
                                              symbols=clipped_symbols(day.clip),
                                              fractionable={s: True for s in ref})
                    clipped = post.clipped
                    for o, spec in post.legs:
                        fp = simulate_fill(spec, _at(opn, d, o.symbol), _at(hi, d, o.symbol), _at(lo, d, o.symbol),
                                           slippage_bps)
                        if fp is None:
                            unfilled = True
                            continue
                        cash -= o.qty * fp
                        shares[o.symbol] = shares.get(o.symbol, 0.0) + o.qty
                        _record(fills, d, o, fp)
                if (unfilled or clipped) and left > 0:
                    retry = (w, pol, left - 1, po)
        elif todo is not None:
            w, pol, left, po = todo
            px = {s: (opn.at[d, s] if not math.isnan(opn.at[d, s]) else close[s].iloc[i - 1]) for s in close}
            px = {s: p for s, p in px.items() if p and not math.isnan(p)}
            equity_open = cash + sum(q * px.get(s, 0.0) for s, q in shares.items())
            if equity_open > 0:
                day = plan_engine_legs(w, shares, px, equity_open, cash, policy=MARKET,
                                       fractionable={s: True for s in px}, rcfg=sim_cfg)
                legs = list(day.legs)
                for o, _spec in legs:
                    if o.side is Side.SELL:
                        cash += o.qty * o.est_price * (1 - slip)
                    else:
                        cash -= o.qty * o.est_price * (1 + slip)
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
                    _record(fills, d, o, o.est_price * (1 - slip if o.side is Side.SELL else 1 + slip))
                clipped = day.clipped
                if clipped and po:                       # post-open legs: market model, filled at the open
                    eq_post = cash + sum(q * px.get(s, 0.0) for s, q in shares.items())
                    post = plan_postopen_legs(w, shares, px, eq_post, cash, policy=MARKET, rcfg=sim_cfg,
                                              symbols=clipped_symbols(day.clip), fractionable={s: True for s in px})
                    clipped = post.clipped
                    for o, _spec in post.legs:
                        cash -= o.qty * o.est_price * (1 + slip)
                        shares[o.symbol] = shares.get(o.symbol, 0.0) + o.qty
                        _record(fills, d, o, o.est_price * (1 + slip))
                if clipped and left > 0:
                    retry = (w, pol, left - 1, po)
        mark = sum(q * (close.at[d, s] if s in close and not math.isnan(close.at[d, s]) else 0.0)
                   for s, q in shares.items())
        eq.append(cash + mark)
    return pd.Series(eq, index=sessions, name="sim_equity")


def tracking(paper: pd.Series, sim: pd.Series) -> dict:
    """Cumulative return gap and annualized daily tracking error (paper − sim) on common dates."""
    both = pd.concat([paper.rename("paper"), sim.rename("sim")], axis=1).dropna()
    if len(both) < 2:
        return {"days": max(len(both) - 1, 0), "paper_return": None, "sim_return": None, "cumulative_gap": None,
                "te_annualized": None}
    pr = both["paper"].iloc[-1] / both["paper"].iloc[0] - 1
    sr = both["sim"].iloc[-1] / both["sim"].iloc[0] - 1
    diff = both["paper"].pct_change() - both["sim"].pct_change()
    diff = diff.dropna()
    te = float(diff.std(ddof=1) * math.sqrt(252)) if len(diff) > 1 else None
    return {"days": len(both) - 1, "paper_return": float(pr), "sim_return": float(sr),
            "cumulative_gap": float(pr - sr), "te_annualized": te,
            "last_day_gap": float(diff.iloc[-1]) if len(diff) else None}
