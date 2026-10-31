"""Risk manager: the final gate between strategy targets and orders.

No target reaches execution without passing `RiskManager.apply`.

Hands-off design (see CLAUDE.md §4). There are no loss-based pauses: in working code a bad
market day is not an emergency. Protection targets *bugs* instead:
- invalid weights (NaN, inf, non-numeric) are dropped, never traded;
- position, gross-exposure, and short caps are always enforced;
- `kill()` is the emergency stop: permanent, everything goes flat.
Data-integrity checks and broker reconciliation live in the execution layer.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from alpha_bot.core.types import TargetWeights


@dataclass(frozen=True)
class RiskLimits:
    max_position_weight: float = 0.10  # no single stock above 10% of equity (raise per-strategy for broad ETFs)
    max_gross_exposure: float = 1.00   # sum of |weights|; 1.0 = no leverage
    allow_short: bool = False


class RiskManager:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()
        self.killed = False
        self.rejected: list[tuple[str, object]] = []  # invalid targets seen (for logging/alerts)

    def kill(self) -> None:
        self.killed = True

    def apply(self, targets: TargetWeights) -> TargetWeights:
        """Validate and clamp strategy targets. Killed → {} (go flat)."""
        if self.killed:
            return {}
        cap = self.limits.max_position_weight
        floor = -cap if self.limits.allow_short else 0.0
        clamped: TargetWeights = {}
        for s, w in targets.items():
            if not isinstance(w, int | float) or isinstance(w, bool) or not math.isfinite(w):
                self.rejected.append((s, w))
                continue
            w = min(max(float(w), floor), cap)
            if w != 0.0:
                clamped[s] = w

        gross = sum(abs(w) for w in clamped.values())
        if gross > self.limits.max_gross_exposure:
            scale = self.limits.max_gross_exposure / gross
            clamped = {s: w * scale for s, w in clamped.items()}
        return clamped
