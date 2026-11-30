"""Catastrophic circuit breaker for the LIVE account (ISSUES.md Decisions 2026-11-19; live path only).

Design (Jeff 2026-11-19): **halt new orders, never liquidate**, when the after-close broker equity

- is more than ``GAP_TOL`` (2%) of equity BELOW the value implied by the held positions × that session's closes +
  cash (a "phantom" loss: the broker's figure and our own books disagree), or
- fell more than the book's one-day limit since the previous after-close record: 25% for unlevered books, 55% for
  the growth book (R7-1), or
- can't be checked (no broker equity, or a held symbol without a close): fail closed.

A trip writes the ``CIRCUIT_BREAKER`` flag in the state dir (monitor/flags.py reads it as a hold: the engine runs
reconciliation, data checks and validation but submits nothing, morning and post-open; the kill switch's
``flatten`` and the overdraft cure still sell, as under any hold). From the NEXT session on, every run re-checks
automatically; it resumes (flag removed, the skipped trade is caught up as ``resume``) only if explained:

1. this run's reconciliation passed (the engine got past it: broker positions = our expected positions);
2. a second, independent price source (Yahoo, `data/crosscheck.YahooRecent`) has today's close for every held
   symbol, and the positions × those closes + cash agree within ``GAP_TOL`` with both the broker's equity and our
   primary closes;
3. for a one-day-loss trip, the second source also confirms the trip day: the trip-day holdings × its trip-day
   closes + cash agree with the broker's trip-day equity (the loss was real prices, not a data or broker error).

Otherwise the flag stays, an alert is raised, and the next session re-checks again. Pure functions here; the engine
glue is `execution/live_mode.LiveModeEngine`. Paper never runs this (Jeff 2026-11-19: not worth it on paper).
"""
from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.monitor.flags import BREAKER_FILE  # a hold flag (monitor/flags.HOLD_FILES)

HISTORY_FILE = "circuit_breaker.json"   # after-close equity per decision date (one-day loss)
GAP_TOL = 0.02
HISTORY_KEEP = 30


@dataclass(frozen=True)
class Verdict:
    trip: bool
    reasons: list[str]
    implied: float | None
    broker_equity: float | None
    gap: float | None                   # (implied − broker) / implied; > 0 = broker below our books
    one_day_loss: float | None
    loss_limit: float
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"trip": self.trip, "reasons": list(self.reasons), "implied": self.implied,
                "broker_equity": self.broker_equity, "gap": self.gap, "one_day_loss": self.one_day_loss,
                "loss_limit": self.loss_limit, **self.detail}


def _finite(x: Any) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(float(x))


def implied_equity(positions: Mapping[str, float], closes: Mapping[str, float], cash: float
                   ) -> tuple[float | None, list[str]]:
    """cash + Σ qty × close; (None, missing symbols) when a held symbol has no usable close."""
    held = {s: q for s, q in positions.items() if abs(q) > 1e-12}
    missing = sorted(s for s in held if not (_finite(closes.get(s)) and closes[s] > 0))
    if missing or not _finite(cash):
        return None, missing
    return float(cash) + sum(q * float(closes[s]) for s, q in held.items()), []


def evaluate(positions: Mapping[str, float], closes: Mapping[str, float], cash: float,
             broker_equity: float | None, prev_equity: float | None, loss_limit: float,
             gap_tol: float = GAP_TOL) -> Verdict:
    """The after-close check for one session (pure)."""
    implied, missing = implied_equity(positions, closes, cash)
    reasons: list[str] = []
    gap = loss = None
    if not _finite(broker_equity):
        reasons.append("unverifiable: the broker returned no after-close equity")
    if missing:
        reasons.append(f"unverifiable: no close for held {', '.join(missing)}")
    if implied is not None and _finite(broker_equity):
        if implied <= 0:
            reasons.append(f"implied equity {implied:,.2f} ≤ 0")
        else:
            gap = (implied - float(broker_equity)) / implied
            if gap > gap_tol:
                reasons.append(f"phantom loss: broker equity {float(broker_equity):,.2f} is {gap:.2%} below "
                               f"positions × closes + cash = {implied:,.2f} (limit {gap_tol:.0%})")
    if _finite(broker_equity) and _finite(prev_equity) and prev_equity > 0:
        loss = 1.0 - float(broker_equity) / float(prev_equity)
        if loss > loss_limit:
            reasons.append(f"one-day loss {loss:.1%} > {loss_limit:.0%} (after-close equity "
                           f"{float(prev_equity):,.2f} → {float(broker_equity):,.2f})")
    return Verdict(bool(reasons), reasons, implied, float(broker_equity) if _finite(broker_equity) else None, gap,
                   loss, loss_limit)


def _close_on(series: pd.Series | None, day: date) -> float | None:
    if series is None or len(series) == 0:
        return None
    s = series.copy()
    s.index = pd.DatetimeIndex(s.index).normalize()
    v = s.get(pd.Timestamp(day))
    if isinstance(v, pd.Series):
        v = v.iloc[-1]
    return float(v) if v is not None and _finite(float(v)) and float(v) > 0 else None


def recheck(trip: Mapping[str, Any], *, today: date, reconciled: bool, positions: Mapping[str, float],
            closes: Mapping[str, float], cash: float, broker_equity: float | None,
            second: Mapping[str, pd.Series] | None, gap_tol: float = GAP_TOL) -> tuple[bool, list[str]]:
    """(explained, notes) for a recorded trip, on a LATER session (`today` = this run's decision date)."""
    notes: list[str] = []
    snap = trip.get("snapshot") or {}
    since = date.fromisoformat(str(trip.get("since")))
    if today <= since:
        return False, [f"same session as the trip ({since}); the re-check runs from the next session"]
    if not reconciled:
        return False, ["reconciliation did not pass"]
    if second is None:
        return False, ["second price source unavailable"]
    held = sorted(s for s, q in positions.items() if abs(q) > 1e-12)
    sec_today = {s: _close_on(second.get(s), today) for s in held}
    imp2, miss2 = implied_equity(positions, sec_today, cash)
    imp1, miss1 = implied_equity(positions, closes, cash)
    if miss2:
        return False, [f"second source has no {today} close for {', '.join(miss2)}"]
    if imp1 is None:
        return False, [f"no primary close for {', '.join(miss1)}"]
    if not _finite(broker_equity) or imp2 is None or imp2 <= 0:
        return False, ["no broker equity to compare"]
    d_broker = abs(imp2 - float(broker_equity)) / imp2
    d_primary = abs(imp2 - imp1) / imp2
    notes.append(f"{today}: second-source implied {imp2:,.2f}, primary {imp1:,.2f}, broker {float(broker_equity):,.2f}")
    if d_broker > gap_tol:
        return False, notes + [f"broker equity still {d_broker:.2%} from the second-source value"]
    if d_primary > gap_tol:
        return False, notes + [f"primary closes {d_primary:.2%} from the second source (data problem)"]
    if any(str(r).startswith("one-day loss") for r in trip.get("reasons") or []):
        pos0 = {s: float(q) for s, q in (snap.get("positions") or {}).items()}
        sec0 = {s: _close_on(second.get(s), since) for s in pos0}
        imp0, miss0 = implied_equity(pos0, sec0, float(snap.get("cash", float("nan"))))
        eq0 = snap.get("broker_equity")
        if miss0 or imp0 is None or not _finite(eq0) or imp0 <= 0:
            return False, notes + [f"second source can't confirm the trip day {since} "
                                   f"({', '.join(miss0) or 'no snapshot'})"]
        d0 = abs(imp0 - float(eq0)) / imp0
        if d0 > gap_tol:
            return False, notes + [f"trip day {since}: second-source value {imp0:,.2f} vs broker {float(eq0):,.2f} "
                                   f"({d0:.2%}): the loss isn't explained by prices"]
        notes.append(f"trip day {since} confirmed by the second source ({imp0:,.2f} vs broker {float(eq0):,.2f})")
    return True, notes


# ---------------------------------------------------------------------- files (state dir)
def read_trip(state_dir: Path | str) -> dict[str, Any] | None:
    p = Path(state_dir) / BREAKER_FILE
    if not p.exists():
        return None
    try:
        v = json.loads(p.read_text() or "{}")
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}                       # unreadable: still a hold (monitor/flags.read_hold), never auto-cleared


def read_history(state_dir: Path | str) -> dict[str, float]:
    p = Path(state_dir) / HISTORY_FILE
    try:
        v = json.loads(p.read_text())
        return {str(k): float(x) for k, x in (v.get("after_close_equity") or {}).items() if _finite(x)}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def first_funded_session(history: Mapping[str, float], broker_equity: float | None) -> bool:
    """No after-close history yet AND the broker reports no prior equity (0 / missing): the account was funded after
    the last close, so there is nothing to compare against. The check is skipped (not evaluable), never tripped and
    never silently passed; with any history, a 0 equity is real and still trips (review R4, 2026-11-30)."""
    return not history and (broker_equity is None or not _finite(broker_equity) or float(broker_equity) <= 0)


def prev_equity(history: Mapping[str, float], day: date) -> float | None:
    before = sorted(k for k in history if k < str(day))
    return history[before[-1]] if before else None


def write_history(state_dir: Path | str, history: Mapping[str, float], day: date, equity: float) -> None:
    h = dict(history)
    h[str(day)] = float(equity)
    keep = dict(sorted(h.items())[-HISTORY_KEEP:])
    p = Path(state_dir) / HISTORY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"after_close_equity": keep}, indent=1, sort_keys=True))
    tmp.replace(p)
