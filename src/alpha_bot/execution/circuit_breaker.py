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

External cash (review 2026-12-20). The implied value uses the cash NOW while the broker's equity is the last
close, so a $500 deposit after the close of a $10,000 account read as a 4.76% phantom loss and a $3,000 withdrawal
as a 30% one-day loss; the go-live plan is a deposit ladder. Deposits, withdrawals and cash journals
(`Broker.get_cash_flows`) are therefore netted out of BOTH comparisons, each on its own side of the close:

- cash that arrived AFTER this close is in the cash now but not in the broker's after-close equity: it is taken out
  of the implied value (``flows_after``);
- cash that arrived between the previous record's close and this one is in this equity but not in the previous
  record: it is taken out of the one-day comparison (``flows_before``).

The broker dates a flow but gives no time, so the side comes from the date (`split_flows`): before this close's
day → before, after it → after; a flow dated ON the close's day could be either, and is put on the side where the
books agree (`evaluate_flows`: the split of the same-day flows with the smallest |gap|; both checks then use it).
Each flow is netted once: its id is recorded with the day's history record (``flows`` in `HISTORY_FILE`), and what
was netted after one close is carried into the next record's one-day comparison. No such record for the previous
day (first run, or the last read failed) = no baseline: flows dated up to the previous record are assumed inside
it. Known limit: a same-day flow as large as a real phantom gap on that same day can hide the gap for that day (the
date alone can't tell them apart); the one-day-loss threshold is not affected. If the flows can't be read at all
nothing is netted and every comparison is exactly the pre-2026-12-20 one (fail closed: a deposit then trips).
"""
from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.monitor.flags import BREAKER_FILE  # a hold flag (monitor/flags.HOLD_FILES)

HISTORY_FILE = "circuit_breaker.json"   # after-close equity per decision date (one-day loss) + the flows netted
GAP_TOL = 0.02
HISTORY_KEEP = 30
FLOW_LOOKBACK_DAYS = 7      # flows are read this far before the previous record (late / back-dated postings)
FLOWS_KEEP = 5              # per-day flow records kept in HISTORY_FILE
MAX_AMBIGUOUS = 10          # same-day flows placed one by one (2^n comparisons); more are placed as one lump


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
             gap_tol: float = GAP_TOL, *, flows_after: float = 0.0, flows_before: float = 0.0) -> Verdict:
    """The after-close check for one session (pure). `flows_after`: net external cash (deposits − withdrawals) that
    arrived after this close (in `cash`, not in `broker_equity`); `flows_before`: net external cash between the
    previous record's close and this one (in `broker_equity`, not in `prev_equity`). Both 0 = the comparison as
    it always was. A pure deposit or withdrawal then moves neither figure; a real loss keeps its size."""
    implied, missing = implied_equity(positions, closes, cash)
    reasons: list[str] = []
    gap = loss = None
    if not (_finite(flows_after) and _finite(flows_before)):
        reasons.append("unverifiable: external cash flows are not finite")
        flows_after = flows_before = 0.0
    if implied is not None:
        implied -= float(flows_after)
    net = (f" − {float(flows_after):+,.2f} external cash since that close" if flows_after else "",
           f", net of {float(flows_before):+,.2f} external cash" if flows_before else "")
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
                               f"positions × closes + cash{net[0]} = {implied:,.2f} (limit {gap_tol:.0%})")
    if _finite(broker_equity) and _finite(prev_equity) and prev_equity > 0:
        loss = 1.0 - (float(broker_equity) - float(flows_before)) / float(prev_equity)
        if loss > loss_limit:
            reasons.append(f"one-day loss {loss:.1%} > {loss_limit:.0%} (after-close equity "
                           f"{float(prev_equity):,.2f} → {float(broker_equity):,.2f}{net[1]})")
    return Verdict(bool(reasons), reasons, implied, float(broker_equity) if _finite(broker_equity) else None, gap,
                   loss, loss_limit)


@dataclass(frozen=True)
class Flows:
    """External cash since the previous record, by its side of THIS close (`split_flows`)."""
    before: float = 0.0                 # in this after-close equity, not in the previous record's (incl. `carried`)
    after: float = 0.0                  # arrived after this close: in the cash now only
    ambiguous: tuple[float, ...] = ()   # dated on the close's own day: either side (`evaluate_flows` places them)
    rows: tuple[dict, ...] = ()         # evidence: id, day, amount, kind, where
    seen: Mapping[str, str] = field(default_factory=dict)   # id -> day of every flow read (never netted twice)
    carried: float = 0.0                # what the previous record netted after ITS close


def split_flows(flows: Iterable[Any], day: date, prev_day: date | None, base: Mapping[str, Any] | None) -> Flows:
    """Sort the broker's cash flows (`execution.base.CashFlow`) around the close of `day` (pure).

    `base` is the flow record stored with the previous after-close record `prev_day` (``{"seen", "after"}``). A
    flow whose id it has seen was already netted. A new one is before this close when dated before `day`, after
    it when dated later, and ambiguous on `day` itself. `base` None (no baseline): flows dated up to `prev_day`
    (or before `day` when there is no previous record) are assumed inside that record and only remembered.
    Raises on a malformed flow, so the caller fails closed."""
    seen0 = {str(k): str(v) for k, v in ((base or {}).get("seen") or {}).items()}
    carried = float((base or {}).get("after") or 0.0)
    if not math.isfinite(carried):
        raise ValueError("stored flow record is not finite")
    floor = None if base is not None else (prev_day if prev_day is not None else day - timedelta(days=1))
    keep_from = str(day - timedelta(days=FLOW_LOOKBACK_DAYS))
    seen = {k: v for k, v in seen0.items() if v >= keep_from}
    before, after, amb, rows, new = carried, 0.0, [], [], set()
    for f in flows:
        fid, amount = str(f.id), f.amount
        if not (fid and isinstance(f.day, date) and _finite(amount)):
            raise ValueError(f"malformed cash flow {f!r}")
        if fid in seen0 or fid in new:
            continue
        new.add(fid)
        if str(f.day) >= keep_from:
            seen[fid] = str(f.day)
        if floor is not None and f.day <= floor:
            continue
        where = "before_close" if f.day < day else "after_close" if f.day > day else "same_day"
        if where == "before_close":
            before += float(amount)
        elif where == "after_close":
            after += float(amount)
        else:
            amb.append(float(amount))
        rows.append({"id": fid, "day": str(f.day), "amount": float(amount), "kind": str(f.kind), "where": where})
    return Flows(before, after, tuple(amb), tuple(rows), seen, carried)


def evaluate_flows(positions: Mapping[str, float], closes: Mapping[str, float], cash: float,
                   broker_equity: float | None, prev_equity: float | None, loss_limit: float, flows: Flows,
                   gap_tol: float = GAP_TOL) -> tuple[Verdict, float]:
    """`evaluate` with the external cash netted out: (verdict, net cash placed AFTER this close).

    Same-day flows have no known side: each split of them is tried and the one where the books agree best
    (smallest |gap|; all-before on a tie) is used for BOTH comparisons, so the one-day-loss side is decided by
    the cash identity, never by what would avoid a trip. The verdict's ``flows`` is the evidence."""
    amb = list(flows.ambiguous)
    lumps = amb if len(amb) <= MAX_AMBIGUOUS else [sum(amb)]
    best: tuple[float, Verdict, float, float, int] | None = None
    for mask in range(1 << len(lumps)):
        aft = flows.after + sum(x for i, x in enumerate(lumps) if mask >> i & 1)
        bef = flows.before + sum(x for i, x in enumerate(lumps) if not mask >> i & 1)
        v = evaluate(positions, closes, cash, broker_equity, prev_equity, loss_limit, gap_tol,
                     flows_after=aft, flows_before=bef)
        key = abs(v.gap) if v.gap is not None else math.inf
        if best is None or key < best[0] - 1e-12:
            best = (key, v, aft, bef, mask)
    assert best is not None
    _, v, aft, bef, mask = best
    rows, j = [], 0
    for r in flows.rows:
        if r["where"] == "same_day":
            late = bool(mask >> (j if lumps is amb else 0) & 1)
            r = {**r, "where": "after_close" if late else "before_close", "same_day": True}
            j += 1
        rows.append(r)
    ev = {"before_close": bef, "after_close": aft, "carried_in": flows.carried, "rows": rows}
    return replace(v, detail={**v.detail, "flows": ev}), aft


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


def prev_record_day(history: Mapping[str, float], day: date) -> date | None:
    """The day of the record `prev_equity` compares against."""
    before = sorted(k for k in history if k < str(day))
    return date.fromisoformat(before[-1]) if before else None


def _flow_records(state_dir: Path | str) -> dict[str, dict]:
    try:
        v = json.loads((Path(state_dir) / HISTORY_FILE).read_text()).get("flows") or {}
        return {str(k): x for k, x in v.items() if isinstance(x, dict)}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def read_flow_base(state_dir: Path | str, prev_day: date | None) -> dict | None:
    """The flow record stored with the after-close record of `prev_day` (`split_flows`' baseline), or None."""
    rec = _flow_records(state_dir).get(str(prev_day)) if prev_day is not None else None
    ok = rec is not None and isinstance(rec.get("seen"), dict) and _finite(rec.get("after"))
    return rec if ok else None


def write_history(state_dir: Path | str, history: Mapping[str, float], day: date, equity: float,
                  flows: Mapping[str, Any] | None = None) -> None:
    """Record `day`'s after-close equity and, when the flows were read, its flow record (``seen`` ids, the net
    ``after`` this close, evidence ``rows``). `flows` None keeps whatever an earlier run stored for `day`."""
    h = dict(history)
    h[str(day)] = float(equity)
    keep = dict(sorted(h.items())[-HISTORY_KEEP:])
    recs = {k: v for k, v in _flow_records(state_dir).items() if k in keep}
    if flows is not None:
        recs[str(day)] = dict(flows)
    recs = dict(sorted(recs.items())[-FLOWS_KEEP:])
    p = Path(state_dir) / HISTORY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"after_close_equity": keep, **({"flows": recs} if recs else {})}, indent=1,
                              sort_keys=True))
    tmp.replace(p)
