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
- Execution vehicles (execution/vehicles.py): the engine logs each decision's ``weights`` in TRADED symbols
  (plus ``signal_weights`` and the ``vehicles`` map it used), so the replay trades the same funds at their own
  prices. ``vehicles=`` maps decisions logged in signal symbols (no ``vehicles`` key) the same way, e.g. for
  replaying a paper decision log as the live account would trade it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from alpha_bot.core.types import Side
from alpha_bot.execution.base import OrderInfo
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, OrderSpec, simulate_fill, to_order_spec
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


def fill_slippage(orders: list[OrderInfo], opens: dict[str, float], fill_date: str) -> list[dict]:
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
                     "client_order_id": o.client_order_id})
    return rows


def slippage_summary(rows: list[dict]) -> dict:
    ok = [r for r in rows if r.get("slippage_bps") is not None]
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


def simulate_equity(start: dict, decisions: list[dict], bars: dict[str, pd.DataFrame], sessions: pd.DatetimeIndex,
                    rcfg: RebalanceConfig, slippage_bps: float = 5.0,
                    policy: OrderPolicy | None = None, vehicles: dict[str, str] | None = None) -> pd.Series:
    """Simulated equity at each close in `sessions` (start session first).

    start = {"session", "cash", "positions_value": {sym: $}}; decisions = [{"fill_date", "weights",
    "trade": bool, optional "order_policy": {"mode", "collar_pct", "max_retries"}}]; bars =
    split-adjusted OHLC by symbol (session-date index). `policy` applies to decisions that don't log
    their own (None = market). `vehicles` maps signal-symbol decisions to traded symbols (see module doc).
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
    retry: tuple[dict, OrderPolicy, int] | None = None     # collar: target with unfilled legs, retries left
    eq = []
    for i, d in enumerate(sessions):
        todo = None
        if i > 0 and d in by_date:
            pol = _entry_policy(by_date[d], default)
            todo = (by_date[d]["weights"], pol, pol.max_retries)
        elif i > 0 and retry is not None:
            todo = retry
        retry = None
        if todo is not None and todo[1].mode == "collar":
            w, pol, left = todo
            ref = {s: float(close[s].iloc[i - 1]) for s in close if not math.isnan(close[s].iloc[i - 1])}
            equity_ref = cash + sum(q * ref.get(s, 0.0) for s, q in shares.items())
            if equity_ref > 0:
                day = plan_engine_legs(w, shares, ref, equity_ref, cash, policy=pol,
                                       fractionable={s: True for s in ref},
                                       rcfg=RebalanceConfig(min_notional=rcfg.min_notional, band=rcfg.band,
                                                            cash_buffer=rcfg.cash_buffer,
                                                            order_style=rcfg.order_style))
                missed = day.clipped                     # clipped buys: the engine's repair buys the rest
                for o, spec in day.legs:
                    fp = simulate_fill(spec, _at(opn, d, o.symbol), _at(hi, d, o.symbol), _at(lo, d, o.symbol),
                                       slippage_bps)
                    if fp is None:
                        missed = True
                        continue
                    cash += o.qty * fp if o.side is Side.SELL else -o.qty * fp
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
                if missed and left > 0:
                    retry = (w, pol, left - 1)
        elif todo is not None:
            w, pol, left = todo
            px = {s: (opn.at[d, s] if not math.isnan(opn.at[d, s]) else close[s].iloc[i - 1]) for s in close}
            px = {s: p for s, p in px.items() if p and not math.isnan(p)}
            equity_open = cash + sum(q * px.get(s, 0.0) for s, q in shares.items())
            if equity_open > 0:
                day = plan_engine_legs(w, shares, px, equity_open, cash, policy=MARKET,
                                       fractionable={s: True for s in px}, rcfg=sim_cfg)
                for o, _spec in day.legs:
                    if o.side is Side.SELL:
                        cash += o.qty * o.est_price * (1 - slip)
                    else:
                        cash -= o.qty * o.est_price * (1 + slip)
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
                if day.clipped and left > 0:
                    retry = (w, pol, left - 1)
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
