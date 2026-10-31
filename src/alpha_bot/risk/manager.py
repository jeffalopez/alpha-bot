"""Risk manager: the final gate between strategy targets and orders.

No target reaches execution without passing `RiskManager.apply`.
"""
from __future__ import annotations

from dataclasses import dataclass

from alpha_bot.core.types import TargetWeights


@dataclass(frozen=True)
class RiskLimits:
    max_position_weight: float = 0.20  # no single symbol above 20% of equity
    max_gross_exposure: float = 1.00   # sum of |weights|; 1.0 = no leverage
    allow_short: bool = False
    daily_loss_limit: float = 0.03     # halt for the day after a 3% drawdown from day open


class RiskManager:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()
        self.halted = False  # kill switch; once tripped, everything goes flat

    def kill(self) -> None:
        self.halted = True

    def check_daily_loss(self, day_open_equity: float, equity: float) -> None:
        """Trip the kill switch if today's loss exceeds the limit."""
        if day_open_equity > 0 and (day_open_equity - equity) / day_open_equity >= self.limits.daily_loss_limit:
            self.kill()

    def apply(self, targets: TargetWeights) -> TargetWeights:
        """Clamp strategy targets to the limits. Returns an empty dict (go flat) when halted."""
        if self.halted:
            return {}
        cap = self.limits.max_position_weight
        floor = -cap if self.limits.allow_short else 0.0
        clamped = {s: min(max(w, floor), cap) for s, w in targets.items()}
        clamped = {s: w for s, w in clamped.items() if w != 0.0}

        gross = sum(abs(w) for w in clamped.values())
        if gross > self.limits.max_gross_exposure:
            scale = self.limits.max_gross_exposure / gross
            clamped = {s: w * scale for s, w in clamped.items()}
        return clamped
