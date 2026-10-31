"""Risk manager: the final gate between strategy targets and orders.

No target reaches execution without passing `RiskManager.apply`.

Two different stops:
- **Daily loss limit**: once today's loss passes the limit, trading *pauses* for the rest of the
  day. Positions are held and no new orders go out. It resets at the next `new_day()`.
- **Kill switch** (`kill()`): manual and permanent. Everything goes flat.
"""
from __future__ import annotations

from dataclasses import dataclass

from alpha_bot.core.types import TargetWeights


@dataclass(frozen=True)
class RiskLimits:
    max_position_weight: float = 0.10  # no single stock above 10% of equity (raise per-strategy for broad ETFs)
    max_gross_exposure: float = 1.00   # sum of |weights|; 1.0 = no leverage
    allow_short: bool = False
    daily_loss_limit: float = 0.03     # pause trading for the day after a 3% loss from day open


class RiskManager:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()
        self.killed = False          # manual kill switch: permanent, go flat
        self.paused_today = False    # daily loss limit hit: hold, no new orders

    def kill(self) -> None:
        self.killed = True

    def new_day(self) -> None:
        self.paused_today = False

    def check_daily_loss(self, day_open_equity: float, equity: float) -> None:
        """Pause trading for the rest of the day if today's loss exceeds the limit."""
        if day_open_equity <= 0:
            return
        if (day_open_equity - equity) / day_open_equity >= self.limits.daily_loss_limit:
            self.paused_today = True

    def apply(self, targets: TargetWeights, current: TargetWeights | None = None) -> TargetWeights:
        """Clamp strategy targets to the limits.

        Killed → {} (go flat). Paused → `current` weights unchanged (no orders).
        """
        if self.killed:
            return {}
        if self.paused_today:
            return dict(current or {})
        cap = self.limits.max_position_weight
        floor = -cap if self.limits.allow_short else 0.0
        clamped = {s: min(max(w, floor), cap) for s, w in targets.items()}
        clamped = {s: w for s, w in clamped.items() if w != 0.0}

        gross = sum(abs(w) for w in clamped.values())
        if gross > self.limits.max_gross_exposure:
            scale = self.limits.max_gross_exposure / gross
            clamped = {s: w * scale for s, w in clamped.items()}
        return clamped
