"""Post-open pass (2026-11): same-morning completion of every leg the morning's orders left unfilled. Stdlib only.

Why (two causes, one pass):
1. Never borrow: the live engine budgets buys at their LIMIT price within ``min(buying power, cash)`` held before
   the opening auction (`live.LiveEngine._clip_to_buying_power`). Same-auction sell proceeds fund nothing, so the
   buy side of a rotation and the last ~1.5% of an all-in bootstrap waited for the next session's ``repair``.
2. Alpaca PAPER has no real opening auction (research/topics/broker-alpaca-live.md, probe 2026-11-02, grade A):
   on Mon 2026-11-02, 229 of 238 OPG LIMIT orders across 7 slots expired unfilled, most with the day's open inside
   their limit. The next morning's repair would send OPG again and expire again: accounts stuck in cash. A real
   auction would have filled them; it is a paper-execution artifact, not a strategy result.

The rule (live engine `live.LiveEngine._postopen`; shared pure planner `shadow.plan_postopen_legs`):

- Due on every fill day whose morning run completed and SENT or clipped any leg: the morning records
  ``last_target.postopen = {"status": "due", "symbols": <buy symbols>, "sells": <sell symbols>}``. The pass decides
  after settlement; when every leg filled it is a no-op (status ``none``).
- In the ET window `window` = [open + 5 min, min(11:00, close − 60 min)) (early closes included). Before it the
  run waits; after it, nothing.
- Every OPG order of the morning must be terminal (auction settled); else the pass waits for a later run. This is
  checked BEFORE the reconciliation (fills still landing mid-run would look like a mismatch).
- Re-plan toward the SAME target (the morning's approved weights) at the SAME sizing prices (the prior close),
  from the positions and cash after the auction, for the morning's symbols and sides only. Orders still open at
  the broker count as done (their limit is the original collar, so a replacement could only be skipped). SELLS
  first, then BUYS from the cash the filled sells added (the pass waits up to ``LiveConfig.postopen_sell_wait_s``
  for its sells). One ``day`` limit per symbol and side: the slot's collar around the CURRENT price (quote mid /
  last trade) and never worse than the original collar around the prior close (`shadow.postopen_limit`); a price
  already beyond the original collar → the leg is skipped with its reason (never chase a gap). Spread guard
  (2026-11-03, `live.spread_guard`): an IEX quote wider than 50 bps caps the limit at the last trade ± 25 bps
  (normal passes only); a leg that then doesn't fill is repaired as any unfilled leg.
- Never borrow: the buys' budget is ``min(order buying power, cash − open buy orders) × (1 − BP_SAFETY)``, reserved
  at the limit price; cash counts only sells that have FILLED. Never short: a sell never exceeds the shares held
  minus open sells. Whole shares only on a ``whole_only`` day or an ``opg_whole`` slot.
- Idempotent: client ids ``…-<SYM>-bp`` / ``…-<SYM>-sp`` (leg ``p``) per (fill day, slot, strategy, symbol, side),
  recorded in the state's pending orders before they are sent; a second runner skips ids already at the broker,
  defers everything when the broker holds orders its state doesn't know (racing runner; its own pass ids are
  adopted), and a finished pass (``status`` submitted / none / skipped) is never repeated.
- Each morning leg the pass completed is marked ``superseded_by`` (the pass order's id, or ``in_band`` when nothing
  was left to trade), so the next morning's reconciliation counts it done once that order filled; a leg the pass
  skipped or couldn't fund stays incomplete and is repaired as before.

Kill-switch flatten and raise_cash (`SELL_ONLY`, 2026-11-03): their pass completes SELLS only, never a buy (the
record carries ``sell_only`` and, for raise_cash, the morning's ``cure`` shares). Flatten: everything still held
(target empty) at the flatten collar; a sell past it gets a protective limit floored at `FLATTEN_GAP_MULT` × the
collar below the prior close (never a market order), past that it is skipped and the next morning's flatten
re-plans it. raise_cash: exactly ``cure − morning fills`` per symbol (`shadow.plan_cure_sells`), normal collar,
never short. Kill switch: ``halt`` stops every pass; ``flatten`` stops every pass but a sell-only one; a flatten
pass whose switch was cleared stands down (``skipped``). A monitor hold doesn't stop a sell-only pass (as in the
morning). Sell-only passes don't mark the decision ``postopen`` (the simulators' real auction fills those sells).

Top-up pass (2026-12-22): one more buy pass the same morning when the first left cash idle. 2026-11-30 slot2 (a
switch, 79 sells, some filling up to 304 s late): the pass's buys were scaled x0.54 and 43% of the account sat in
cash overnight (~12 bp); 2026-11-06 slot5: x0.80 (-15 bp). When a pass ends having clipped its buys (``clipped``)
or with its own sells still open, its record is set to ``status = TOPUP`` (open) with ``topup_after`` = the pass's
start + `TOPUP_DELAY` (only if that is still inside the window) instead of ``submitted``; the first pass's outcome is
kept under ``pass1``. A run from ``topup_after`` on re-reads the account and buys, from what the cash then covers,
toward the same target at the same collars (BUYS only, never a sell; the first pass's still-open orders count as
done), with client ids of leg `TOPUP_LEG` (``…-<SYM>-bq``), which never collide with the first pass's ``p``. It
sets ``round = 2`` and always ends final (``submitted`` / ``none``): at most one extra pass per fill day. Never for
a sell-only pass. `blocker(state, fill_date, now)` says "not before HH:MM" until ``topup_after``.

`blocker(state, fill_date)` is the pure eligibility test used by the engine, the GitHub gate step (``python3 -m
alpha_bot.execution.postopen gate``, before any install), the keyless precheck (`ops/precheck.py`) and the Mac
fallback (`ops/fallback.py`, phase ``postopen``).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
LEG = "p"                                  # client-id leg tag of a post-open order (…-<SYM>-bp)
START_AFTER_OPEN = timedelta(minutes=5)    # 09:35 ET: the auction's partial remainders are canceled by then
END_ET = time(11, 0)                       # latest start: a fill this late is too far from the simulator's open
END_BEFORE_CLOSE = timedelta(minutes=60)   # early closes (13:00): still well before the close
DEFAULT_COLLAR = 0.02                      # market-policy slots: the post-open buy still has a protective limit
FLATTEN_GAP_MULT = 2.0                     # flatten pass: a sell past its collar still gets a limit, ≤ 2× the collar
SELL_ONLY = ("kill_switch_flatten", "raise_cash")   # trade reasons whose pass completes SELLS only, never a buy
TOPUP_LEG = "q"                            # client-id leg tag of a top-up pass order (…-<SYM>-bq); never "p"
LEGS = (LEG, TOPUP_LEG)
TOPUP_DELAY = timedelta(minutes=15)        # the top-up acts from the first pass's start + this (late sells settle)
DUE, WAITING, SUBMITTING = "due", "waiting", "submitting"   # a (later) run may act; any other status is final
TOPUP = "topup_due"                        # the first pass left buys unfunded: one top-up pass is due
OPEN_STATUSES = (DUE, WAITING, SUBMITTING, TOPUP)
LOG_NAME = "postopen.log"                  # own log file: runs.log is the monitor's / fallback's morning evidence
REPORT_SUFFIX = ".postopen"                # reports/<slot>/<fill day>.postopen.{json,md}; never the morning report


def window(open_dt: datetime, close_dt: datetime) -> tuple[datetime, datetime]:
    """[act from, act until) in ET for the post-open pass of the session that opens at `open_dt`."""
    o, c = open_dt.astimezone(NY), close_dt.astimezone(NY)
    end = min(datetime.combine(o.date(), END_ET, NY), c - END_BEFORE_CLOSE)
    return o + START_AFTER_OPEN, end


def is_postopen_cid(cid: str) -> bool:
    """A post-open pass order (first pass ``…-bp`` / ``…-sp`` or top-up ``…-bq``)."""
    return str(cid).endswith(tuple(f"-{sd}{leg}" for leg in LEGS for sd in "bs"))


def pass_round(rec: dict | None) -> int:
    """1 = the first pass, 2 = the top-up (a TOPUP record, or a top-up that died mid-submission)."""
    rec = rec or {}
    return 2 if rec.get("status") == TOPUP or int(rec.get("round") or 1) >= 2 or rec.get("pass1") else 1


def leg_of(rec: dict | None) -> str:
    return TOPUP_LEG if pass_round(rec) == 2 else LEG


def topup_after(start: datetime, hi: datetime) -> datetime | None:
    """When a top-up pass may act after a first pass that started at `start`; None if the window closes first."""
    t = start + TOPUP_DELAY
    return t if t < hi else None


def blocker(state: dict | None, fill_date: str, now: datetime | None = None) -> str | None:
    """None when a post-open pass is due for `fill_date` (ISO date), else why not. Pure. With `now`, a top-up pass
    (`TOPUP`) is due only from its ``topup_after``."""
    if not state:
        return "no engine state"
    lt = state.get("last_target") or {}
    if lt.get("fill_date") != fill_date:
        return f"no trade for {fill_date}"
    if state.get("last_completed") != fill_date:
        return f"the morning run for {fill_date} has not completed"
    pend = state.get("pending") or {}
    if pend.get("fill_date") != fill_date:
        return f"no orders recorded for {fill_date}"
    po = lt.get("postopen")
    if not po:
        return "nothing to complete (the morning sent no legs, or the pass is off for this trade)" \
            if not lt.get("bp_clipped") else \
            "the morning run recorded no post-open pass (clip without a pass: repair next run)"
    st = po.get("status")
    if st not in OPEN_STATUSES:
        return f"post-open pass already ran ({st})"
    if st == TOPUP and now is not None and po.get("topup_after"):
        try:
            at = datetime.fromisoformat(str(po["topup_after"]))
        except ValueError:
            return None
        if now < at:
            return f"top-up pass not before {at.astimezone(NY):%H:%M} ET"
    return None


def topped_up(report_dir: Path | str, fill_date: str) -> bool:
    """True when the post-open pass of `fill_date` placed every buy the morning clip deferred, unclipped (its
    report ``<fill date>.postopen.json``: status ok, pass ``submitted``, not clipped, no skipped buy left ``short``).
    The monitor then doesn't report the morning's clip as left for the next session (rehearsal 2026-11-02, B2). Never
    raises."""
    try:
        r = json.loads((Path(report_dir) / f"{fill_date}{REPORT_SUFFIX}.json").read_text())
    except (OSError, ValueError):
        return False
    rec = r.get("postopen") if isinstance(r, dict) else None
    return bool(isinstance(rec, dict) and r.get("status") == "ok" and r.get("mode") == "execute"
                and rec.get("status") == "submitted" and not rec.get("clipped")
                and not rec.get("short"))


def state_files(state_dir: Path) -> list[Path]:
    d = Path(state_dir)
    return [p for p in sorted(d.glob("*.json")) if d.is_dir()
            and not p.name.endswith(".dry-run.json") and p.name not in ("monitor.json", "daylab.json")]


def due_in(state_dir: Path, fill_date: str, now: datetime | None = None) -> list[tuple[str, str | None]]:
    """(state file name, blocker) for every engine state in `state_dir`."""
    out = []
    for p in state_files(state_dir):
        try:
            st = json.loads(p.read_text())
        except (OSError, ValueError):
            out.append((p.name, "unreadable state"))
            continue
        out.append((p.name, blocker(st if isinstance(st, dict) else None, fill_date, now)))
    return out


def gate(state_dir: Path, now: datetime, github_output: str | None = None) -> bool:
    """GitHub step: is a post-open pass due in `state_dir` today (ET)? Writes ``run=true|false``."""
    day = now.astimezone(NY).date()
    rows = due_in(state_dir, str(day), now) if day.weekday() < 5 else []
    run = any(b is None for _, b in rows)
    for name, b in rows:
        print(f"{name}: {'due' if b is None else b}")
    if not rows:
        print(f"no engine state in {state_dir} for {day}")
    print(f"post-open pass due: {run}")
    if github_output:
        with open(github_output, "a") as fh:
            fh.write(f"run={'true' if run else 'false'}\n")
    return run


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate", help="is a post-open pass due for a slot's state dir today?")
    g.add_argument("--state-dir", required=True)
    g.add_argument("--now", default=None, help="ISO time (tests)")
    g.add_argument("--github-output", action="store_true", help="append run=true|false to $GITHUB_OUTPUT")
    a = p.parse_args(argv)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(NY)
    now = now if now.tzinfo else now.replace(tzinfo=NY)
    gate(Path(a.state_dir), now, os.environ.get("GITHUB_OUTPUT") if a.github_output else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
