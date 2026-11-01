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
import numbers
from dataclasses import dataclass

from alpha_bot.core.types import TargetWeights


@dataclass(frozen=True)
class RiskLimits:
    max_position_weight: float = 0.10  # no single stock above 10% of equity (raise per-strategy for broad ETFs)
    max_gross_exposure: float = 1.00   # sum of |weights|; 1.0 = no leverage
    allow_short: bool = False

    def __post_init__(self) -> None:
        # A NaN/negative/inf limit would silently disable a cap (NaN comparisons are False) or flip
        # the long-only floor, so a misconfigured limit fails loudly instead.
        for name in ("max_position_weight", "max_gross_exposure"):
            v = getattr(self, name)
            if not _is_number(v) or not math.isfinite(v) or v < 0:
                raise ValueError(f"RiskLimits.{name} must be a finite number ≥ 0, got {v!r}")


def _is_number(w: object) -> bool:
    """A real number (python or numpy scalar), not a bool."""
    return isinstance(w, numbers.Real) and not isinstance(w, bool)   # numpy bools aren't numbers.Real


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
        for s, raw in targets.items():
            try:
                w = float(raw) if _is_number(raw) else math.nan
            except OverflowError:          # e.g. an int beyond float range
                w = math.nan
            if not math.isfinite(w):
                self.rejected.append((s, raw))
                continue
            w = min(max(w, floor), cap)
            if w != 0.0:
                clamped[s] = w

        gross = sum(abs(w) for w in clamped.values())
        if gross > self.limits.max_gross_exposure:
            scale = self.limits.max_gross_exposure / gross
            clamped = {s: w * scale for s, w in clamped.items() if w * scale != 0.0}
        return clamped
