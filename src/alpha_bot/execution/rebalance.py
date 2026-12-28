"""Target weights + current positions → order list. Pure function, no I/O.

Rules (`plan_rebalance`):
- **Cash buffer:** if the targets' gross exceeds `1 − cash_buffer` (default 1%), every weight is
  scaled down so that much stays in cash. That covers overnight gaps between the close we size at
  and the opening auction we fill in.
- **Target cash buffer** (`target_cash_buffer`, live only; None = `cash_buffer`): when it is smaller than
  `cash_buffer`, buys go up to the `cash_buffer` weights but a sell only brings a symbol down to the
  `target_cash_buffer` weights; in between nothing trades. Live (audit 2 N3, 2026-12-28): pre-open buys reserve cash at
  their collar LIMIT, so the morning sizes with a buffer that covers the collar (~2.5%), and the post-open top-up
  invests what the fills left down to the configured 1%; without this band the next rebalance would sell that back.
- **Drift band:** a symbol trades only if |target − current weight| ≥ `band`. A held symbol whose
  target is 0 is always sold in full (same rule as both backtest engines).
- **Min trade notional:** trades smaller than `min_notional` (default $25) are skipped, except
  full exits.
- **Share rounding:** fractionable assets trade to 1e-6 shares. Others round toward zero to whole
  shares, so a buy never overshoots its target and a sell never oversells.
- **Order legs:** `order_style="opg"` (default) sends the whole-share part as a market-on-open
  order (TIF `opg`: fills in the opening auction, matching the backtest's "fill at open t+1").
  Alpaca doesn't accept fractional OPG orders, so any fractional remainder of a fractionable
  asset goes as a TIF `day` market order (queued, filled at the open). Remainders under
  `min_fractional_notional` ($1, Alpaca's minimum) are dropped. `"opg_whole"`: whole shares
  only. `"day"`: one day order per symbol (used by the simulator).
- **Never short:** a sell never exceeds the shares held. Negative targets raise.
- **Never lever:** buys are capped at cash + estimated sell proceeds (and at the broker's
  non-margin buying power plus sells). If over, buys are scaled down pro rata.
- Sells are listed before buys.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from alpha_bot.core.types import Side

EPS = 1e-9


@dataclass(frozen=True)
class RebalanceConfig:
    min_notional: float = 25.0
    band: float = 0.002
    cash_buffer: float = 0.01
    target_cash_buffer: float | None = None    # live: sells stop at this (smaller) buffer's weights (module doc)
    min_fractional_notional: float = 1.0
    order_style: str = "opg"           # "opg" | "opg_whole" | "day"
    qty_decimals: int = 6


@dataclass(frozen=True)
class PlannedOrder:
    symbol: str
    side: Side
    qty: float
    time_in_force: str                 # "opg" | "day"
    est_price: float
    leg: str = "w"                     # "w" whole-share leg, "f" fractional remainder, "d" single day order

    @property
    def notional(self) -> float:
        return self.qty * self.est_price

    @property
    def signed_qty(self) -> float:
        return self.qty if self.side is Side.BUY else -self.qty


@dataclass(frozen=True)
class Skipped:
    symbol: str
    reason: str
    target_weight: float
    current_weight: float


@dataclass
class RebalancePlan:
    orders: list[PlannedOrder]
    skipped: list[Skipped]
    effective_targets: dict[str, float]
    equity: float
    buy_notional: float = 0.0
    sell_notional: float = 0.0
    buy_scale: float = 1.0
    notes: list[str] = field(default_factory=list)

    @property
    def turnover(self) -> float:
        """Traded notional / equity (sells + buys)."""
        return (self.buy_notional + self.sell_notional) / self.equity if self.equity > 0 else 0.0


def _round_qty(q: float, fractional: bool, decimals: int) -> float:
    """Round toward zero: whole shares, or `decimals` places for fractional assets."""
    if fractional:
        f = 10 ** decimals
        return math.trunc(q * f) / f
    return float(math.trunc(q))


def _trunc_frac(x: float, decimals: int) -> float:
    """`x` truncated toward zero to `decimals` places, tolerating float noise just below a step
    (0.29999999999999982 → 0.3): the result exceeds `x` by at most 1e-6 of one step."""
    f = 10 ** decimals
    return math.floor(x * f + 1e-6) / f if x > 0 else 0.0


def config_dict(cfg: RebalanceConfig) -> dict:
    """The config as a report records it (``rebalance_config``): every field, ``target_cash_buffer`` only when set
    (paper reports stay byte-identical to the ones before it existed)."""
    d = dict(cfg.__dict__)
    if d.get("target_cash_buffer") is None:
        d.pop("target_cash_buffer", None)
    return d


def effective_weights(targets: dict[str, float], cash_buffer: float) -> dict[str, float]:
    bad = {s: w for s, w in targets.items() if not (isinstance(w, int | float) and math.isfinite(w)) or w < 0}
    if bad:
        raise ValueError(f"targets must be finite and ≥ 0 (no shorts): {bad}")
    gross = sum(targets.values())
    cap = 1.0 - cash_buffer
    scale = cap / gross if gross > cap else 1.0
    return {s: w * scale for s, w in targets.items() if w > 0}


LIVE_MIN_NOTIONAL_SHARE = 0.005     # small live accounts: smallest trade = 0.5% of the capital (2026-12-28)
FRACTIONAL_MIN_NOTIONAL = 1.0       # Alpaca's minimum notional for a fractional order


def scaled_min_notional(capital: float | None, base: float = 25.0) -> float:
    """The smallest trade for an account of `capital`: `base` ($25) at $5,000 and up, 0.5% of the capital below that,
    never under Alpaca's $1 fractional minimum. 2026-12-28 small-account check: the fixed $25 left core_portfolio
    1-4 pp off target at $500-$1,000 (a $25 floor is 2.5-5% of such an account); scaled, it tracks within ~0.3 pp."""
    if capital is None or not math.isfinite(capital) or capital <= 0:
        return base
    return max(FRACTIONAL_MIN_NOTIONAL, min(base, LIVE_MIN_NOTIONAL_SHARE * capital))


def plan_rebalance(
    targets: dict[str, float],
    positions: dict[str, float],
    prices: dict[str, float],
    equity: float,
    cash: float,
    *,
    fractionable: dict[str, bool] | None = None,
    cfg: RebalanceConfig | None = None,
    frozen: set[str] | frozenset[str] = frozenset(),
    buying_power: float | None = None,
    sell_caps: dict[str, float] | None = None,
) -> RebalancePlan:
    """Orders that move `positions` (symbol → shares) toward `targets` (symbol → weight of equity).

    `prices` are the sizing prices (latest close). `frozen` symbols are never traded (data problems);
    their current weight is left alone. `fractionable` defaults to False (whole shares). `sell_caps`
    (symbol → shares the broker really holds; execution/corpactions.py paper split view): a sell never exceeds it.
    """
    cfg = cfg or RebalanceConfig()
    fractionable = fractionable or {}
    if not (equity > 0 and math.isfinite(equity)):
        raise ValueError(f"equity must be positive and finite, got {equity}")
    tw_all = effective_weights(targets, cfg.cash_buffer)
    tcb = cfg.target_cash_buffer
    tw_hold = effective_weights(targets, tcb) if tcb is not None and tcb < cfg.cash_buffer else None
    plan = RebalancePlan(orders=[], skipped=[], effective_targets=tw_all, equity=equity)

    deltas: list[tuple[str, float, float, bool]] = []   # symbol, shares delta, price, full exit
    for sym in sorted(set(tw_all) | {s for s, q in positions.items() if abs(q) > EPS}):
        cq = float(positions.get(sym, 0.0))
        tw = tw_all.get(sym, 0.0)
        px = prices.get(sym)
        has_px = px is not None and math.isfinite(px) and px > 0
        cw = cq * px / equity if has_px else float("nan")
        if sym in frozen:
            plan.skipped.append(Skipped(sym, "frozen (data/asset check failed)", tw, cw))
            continue
        if cq < -EPS:
            plan.skipped.append(Skipped(sym, "short position held: not managed (never shorts)", tw, cw))
            continue
        if not has_px:
            plan.skipped.append(Skipped(sym, "no valid price", tw, cw))
            continue
        frac = bool(fractionable.get(sym, False)) and cfg.order_style != "opg_whole"
        full_exit = tw == 0.0 and cq > EPS
        if tw_hold is not None and not full_exit and cw > tw:
            hi = tw_hold.get(sym, tw)
            if cw <= hi + EPS:
                plan.skipped.append(Skipped(sym, f"within drift band (cash-buffer band: {cw:.4f} between the "
                                                 f"buy target {tw:.4f} and the hold target {hi:.4f})", tw, cw))
                continue
            tw = hi                                          # a sell stops at the hold target
        if not full_exit and abs(tw - cw) < cfg.band:
            plan.skipped.append(Skipped(sym, f"within drift band (|Δw| {abs(tw - cw):.4f} < {cfg.band})", tw, cw))
            continue
        if full_exit:
            dq = -cq if frac or cq == math.trunc(cq) else -float(math.trunc(cq))
        else:
            dq = _round_qty(tw * equity / px - cq, frac, cfg.qty_decimals)
        dq = max(dq, -cq)                                    # never sell more than held
        if sell_caps and sym in sell_caps:                   # paper split view: never more than the broker holds
            dq = max(dq, -max(float(sell_caps[sym]), 0.0))
        if abs(dq) < EPS:
            plan.skipped.append(Skipped(sym, "rounds to zero shares", tw, cw))
            continue
        notional = abs(dq) * px
        if not full_exit and notional < cfg.min_notional:
            plan.skipped.append(Skipped(sym, f"below min notional (${notional:,.2f} < ${cfg.min_notional:,.0f})",
                                        tw, cw))
            continue
        if full_exit and notional < cfg.min_fractional_notional:
            plan.skipped.append(Skipped(sym, f"dust exit below ${cfg.min_fractional_notional:.0f}", tw, cw))
            continue
        deltas.append((sym, dq, px, full_exit))

    sells = [(s, dq, px, fe) for s, dq, px, fe in deltas if dq < 0]
    buys = [(s, dq, px, fe) for s, dq, px, fe in deltas if dq > 0]

    def emit(s: str, dq: float, px: float, fe: bool) -> None:
        side = Side.BUY if dq > 0 else Side.SELL
        q = abs(dq)
        if cfg.order_style == "day":
            if abs(q - math.trunc(q)) > EPS and q * px < cfg.min_fractional_notional:   # Alpaca rejects < $1 fractional
                plan.notes.append(f"{s}: fractional day leg {q} (${q * px:.2f}) below "
                                  f"${cfg.min_fractional_notional:.0f}, dropped")
                return
            plan.orders.append(PlannedOrder(s, side, q, "day", px, "d"))
            return
        whole = float(math.floor(q + EPS))
        if side is Side.SELL and whole > q + 1e-12:     # 2.999999999 held: EPS must not round a sell up to 3
            whole -= 1.0
        # Never round() up: rounding a full exit of a 7+-decimal position (Alpaca reports 9) sold more than
        # held (1.9609375 → 1 + 0.960938), which the broker rejects. A full exit sends the exact remainder
        # (q is the held qty; the broker adapter rounds to Alpaca's 9 decimals), so no dust is left behind.
        rem = max(q - whole, 0.0) if fe else _trunc_frac(q - whole, cfg.qty_decimals)
        if whole >= 1:
            plan.orders.append(PlannedOrder(s, side, whole, "opg", px, "w"))
        if rem > EPS:
            if rem * px >= cfg.min_fractional_notional:
                plan.orders.append(PlannedOrder(s, side, rem, "day", px, "f"))
            else:
                plan.notes.append(f"{s}: fractional remainder {rem} (${rem * px:.2f}) below "
                                  f"${cfg.min_fractional_notional:.0f}, dropped")

    # Sell legs first: buys are budgeted against the sell legs actually emitted, not the planned deltas
    # (a dropped sub-$1 fractional sell remainder otherwise funded buys that check_orders then rejected
    # as leverage, aborting the whole run).
    for x in sells:
        emit(*x)
    sell_notional = sum(o.notional for o in plan.orders if o.side is Side.SELL)
    buy_notional = sum(dq * px for _, dq, px, _ in buys)
    available = cash + sell_notional
    if buying_power is not None:
        available = min(available, buying_power + sell_notional)
    available = max(available, 0.0)
    if buy_notional > available + EPS:
        scale = available / buy_notional if buy_notional > 0 else 0.0
        plan.buy_scale = scale
        plan.notes.append(f"buys scaled ×{scale:.4f} to stay within cash (no leverage)")
        scaled = []
        for s, dq, px, fe in buys:
            q = _round_qty(dq * scale, bool(fractionable.get(s, False)) and cfg.order_style != "opg_whole",
                           cfg.qty_decimals)
            if q * px < cfg.min_notional or q < EPS:
                plan.skipped.append(Skipped(s, "dropped when buys were scaled to available cash",
                                            tw_all.get(s, 0.0), positions.get(s, 0.0) * px / equity))
                continue
            scaled.append((s, q, px, fe))
        buys = scaled
    for x in buys:
        emit(*x)
    plan.sell_notional = sum(o.notional for o in plan.orders if o.side is Side.SELL)
    plan.buy_notional = sum(o.notional for o in plan.orders if o.side is Side.BUY)
    return plan


def raise_cash_plan(positions: dict[str, float], prices: dict[str, float], cash: float, equity: float,
                    buffer: float = 0.005, haircut: float = 0.05) -> RebalancePlan:
    """F3 (rehearsal 2026-11-01): a sell-only plan that brings negative cash back to ≥ `buffer` × equity.

    Whole-share OPG sells of the largest holdings first, sized at ``price × (1 − haircut)`` so a sell filling at
    its collar limit (or a gap down) still covers the overdraft. Never sells more than is held, never buys.
    A holding without a finite positive price is skipped (the others cover; any shortfall is noted).
    Empty when cash is already ≥ 0."""
    plan = RebalancePlan(orders=[], skipped=[], effective_targets={}, equity=equity)
    need = buffer * equity - cash
    if cash >= 0 or need <= 0:
        return plan
    def usable(sym: str) -> float:      # a NaN / inf / ≤ 0 close can't size a sell (`nan <= 0` is False)
        px = prices.get(sym)
        return float(px) if px is not None and math.isfinite(px) and px > 0 else 0.0

    unpriced = sorted(s for s in positions if positions[s] >= 1 and usable(s) <= 0)
    for s in sorted(positions, key=lambda x: -positions[x] * usable(x)):
        px, held = usable(s), positions[s]
        if need <= EPS or px <= 0 or held < 1:
            continue
        q = float(min(math.floor(held + EPS), math.ceil(need / (px * (1 - haircut)))))
        if q >= 1:
            plan.orders.append(PlannedOrder(s, Side.SELL, q, "opg", px, "w"))
            need -= q * px * (1 - haircut)
    if need > EPS:
        plan.notes.append(f"raise_cash: holdings can't cover the overdraft (short by ${need:,.0f})")
        if unpriced:
            plan.notes.append(f"raise_cash: {unpriced} have no usable close and were not sold")
    plan.sell_notional = sum(o.notional for o in plan.orders)
    return plan
