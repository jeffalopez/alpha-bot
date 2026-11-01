"""Protective order policy: collared limit orders instead of plain market-on-open. Pure, no I/O.

Why: the crash rehearsal (`reports/stress/spy_voltarget.md`, research/topics/results-audit-holdouts.md → Stress
rehearsals) showed
that a plain market-on-open order on a B1 fill day sells the traded slice at a crashed open: a
−20% flash crash at the open costs B1 −2.3% to −3.2% of equity, while SPY buy-and-hold is untouched.

Policy (`OrderPolicy`):
- ``mode="market"``: today's behavior (market OPG whole-share leg + market ``day`` fractional leg).
- ``mode="collar"``: every leg becomes a **marketable limit** order collared to the sizing price,
  which is the prior session's close: buy limit = prior close × (1 + collar), sell limit = prior
  close × (1 − collar), rounded to the tick *inside* the collar (buys round down, sells round up).
  - The whole-share leg is a **limit-on-open** (TIF ``opg``). It fills in the opening auction when the
    open is inside the collar and is canceled unfilled otherwise. That *is* the "skip" part of
    skip-and-retry: nothing trades into a gap larger than the collar.
  - The fractional leg is a ``day`` limit order (fractional orders only take TIF ``day``). It fills at
    the open when the open is inside the collar, otherwise only if the session later trades back to
    the limit (filled at the limit). The live engine's after-close cleanup cancels leftovers.
  - **Retry:** an unfilled leg is re-planned by the next run (the engine's existing ``repair`` path,
    up to `max_retries` times), with a fresh collar around the new prior close. A real, persistent gap
    is therefore traded one session late at the new level. A flash crash that recovers is skipped.
- ``gap_skip_pct`` (optional, pre-open indication): if an indicative open (e.g. a pre-market quote)
  is already further than this from the prior close, `pre_open_action` says ``"skip"`` and the run
  submits nothing for that symbol (the next run retries). Without an indication the limit itself
  enforces the same rule at the auction, so this is a belt-and-braces check, not a requirement.

`simulate_fill` is the matching fill model used by the backtests (`backtest/small_account.py`), so the
paper shadow test and the research numbers price these orders the same way.

Selected default: ``collar_pct=0.02``, by a rule fixed before the run (`scripts/live_readiness_study.py`:
the tightest collar in {1, 2, 3, 5}% costing B1 ≤ 2 bps/yr on normal days with ≤ 5% of order days missing a
leg, 1993–2022). Results: `reports/live_readiness/small_account_and_order_policy.md` and
research/topics/broker-alpaca-live.md → Live readiness.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from alpha_bot.core.types import Side

MODES = ("market", "collar")


@dataclass(frozen=True)
class OrderPolicy:
    mode: str = "market"
    collar_pct: float = 0.02
    max_retries: int = 3
    gap_skip_pct: float | None = None
    slippage_bps: float = 5.0          # backtest cost model applied to fills at the open

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        if not (0.0 < self.collar_pct < 0.5):
            raise ValueError(f"collar_pct must be in (0, 0.5), got {self.collar_pct}")
        if self.max_retries < 0:
            raise ValueError("max_retries must be ≥ 0")
        if self.gap_skip_pct is not None and not (0.0 < self.gap_skip_pct < 0.5):
            raise ValueError("gap_skip_pct must be in (0, 0.5)")


MARKET = OrderPolicy("market")
COLLAR_DEFAULT = OrderPolicy("collar", 0.02)


@dataclass(frozen=True)
class OrderSpec:
    """What to send to the broker for one planned leg."""
    symbol: str
    side: Side
    qty: float
    time_in_force: str                 # "opg" | "day"
    order_type: str                    # "market" | "limit"
    limit_price: float | None
    ref_price: float                   # prior close the collar is built around
    leg: str = "w"


def tick_size(price: float) -> float:
    """US equities: $0.01 at or above $1, $0.0001 below (Reg NMS Rule 612)."""
    return 0.01 if price >= 1.0 else 0.0001


def limit_price(side: Side, ref_price: float, collar_pct: float) -> float:
    """Collared limit, rounded to the tick on the protective side (never looser than the collar)."""
    if not (ref_price > 0 and math.isfinite(ref_price)):
        raise ValueError(f"ref_price must be positive and finite, got {ref_price}")
    raw = ref_price * (1 + collar_pct) if side is Side.BUY else ref_price * (1 - collar_pct)
    t = tick_size(raw)
    n = raw / t
    steps = math.floor(n + 1e-9) if side is Side.BUY else math.ceil(n - 1e-9)
    return round(steps * t, 4)


def to_order_spec(symbol: str, side: Side, qty: float, time_in_force: str, ref_price: float,
                  policy: OrderPolicy, leg: str = "w") -> OrderSpec:
    """Turn one planned leg (e.g. a `rebalance.PlannedOrder`) into a broker order under `policy`."""
    if qty <= 0:
        raise ValueError(f"qty must be > 0, got {qty}")
    if policy.mode == "market":
        return OrderSpec(symbol, side, qty, time_in_force, "market", None, ref_price, leg)
    return OrderSpec(symbol, side, qty, time_in_force, "limit", limit_price(side, ref_price, policy.collar_pct),
                     ref_price, leg)


def pre_open_action(ref_price: float, indicative_open: float | None, policy: OrderPolicy) -> str:
    """"submit" or "skip" for a symbol, given an optional pre-open indication."""
    if policy.gap_skip_pct is None or indicative_open is None or not math.isfinite(indicative_open):
        return "submit"
    return "skip" if abs(indicative_open / ref_price - 1) > policy.gap_skip_pct else "submit"


def simulate_fill(spec: OrderSpec, open_: float, high: float, low: float, slippage_bps: float = 5.0) -> float | None:
    """Fill price for `spec` on one session's bar, or None if it doesn't fill.

    Market orders fill at the open with `slippage_bps` against us. A limit order whose limit is
    marketable at the open fills at the open with slippage, capped at the limit. An ``opg`` limit
    that isn't marketable at the open is canceled (None). A ``day`` limit that isn't marketable at
    the open fills at the limit if the session's range reaches it, else None.
    """
    if not (open_ > 0 and math.isfinite(open_)):
        return None
    s = slippage_bps / 1e4
    buy = spec.side is Side.BUY
    at_open = open_ * (1 + s) if buy else open_ * (1 - s)
    if spec.order_type == "market":
        return at_open
    lim = spec.limit_price
    assert lim is not None
    if (buy and open_ <= lim) or (not buy and open_ >= lim):
        return min(at_open, lim) if buy else max(at_open, lim)
    if spec.time_in_force == "opg":
        return None
    reached = (buy and math.isfinite(low) and low <= lim) or (not buy and math.isfinite(high) and high >= lim)
    return lim if reached else None
