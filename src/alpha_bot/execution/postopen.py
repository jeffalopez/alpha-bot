"""Post-open buy leg (2026-11): same-morning completion of buys the never-borrow budget deferred. Stdlib only.

Why: the live engine budgets buys at their LIMIT price within ``min(buying power, cash)`` held before the opening
auction (`live.LiveEngine._clip_to_buying_power`, never borrow). Same-auction sell proceeds fund nothing, so the
buy side of a rotation (BIL → SPY, AAA → BBB) and the last ~1.5% of an all-in bootstrap waited for the next
session's ``repair``: a one-session ROTATION LAG that is most of B1's small-account tracking error
(scripts/scaling_playbook.py). After the auction the sells have FILLED and their proceeds are cash, so a second
engine pass the same morning can buy what was deferred, still without borrowing.

The rule (one rule, three implementations that must agree: `live.LiveEngine._postopen`, the shadow simulator
`shadow.simulate_equity` and `backtest/small_account.py`, all planning through `shadow.plan_postopen_legs`):

- Only on a fill day whose morning run completed and CLIPPED buys (``last_target.postopen.status == "due"``,
  recorded by the morning run with the clipped symbols). Nothing deferred → no pass; behaviour is unchanged.
- In the ET window `window` = [open + 5 min, min(11:00, close − 60 min)) (early closes included). Before it the
  run waits (the auction's partial-fill remainders are canceled ~30 s after the open); after it, nothing.
- Every OPG order of the morning must be terminal (auction settled); else the pass waits for a later run. This
  is checked BEFORE the reconciliation (fills still landing mid-run would look like a mismatch).
- Re-plan toward the SAME target (the morning's approved weights) at the SAME sizing prices (the prior close),
  from the positions and cash after the auction (plus what this day's still-open buy orders, e.g. a morning
  ``f`` leg, may yet buy), BUY legs only, for the clipped symbols only; one ``day`` limit
  order per symbol collared around the prior close (the slot's collar; 2% if the slot trades at market).
- Never borrow: the same budget, ``min(order buying power, cash − open buy orders) × (1 − BP_SAFETY)``, reserved
  at the limit price. A sell that never filled (collar miss) or filled in part funds nothing / only its filled
  part, so its buys stay (partly) deferred to the next run's repair, as before.
- Idempotent: client ids ``…-<SYM>-bp`` (leg ``p`` = post-open pass) per (fill day, slot, strategy, symbol),
  recorded in the state's pending orders before they are sent; a second runner (13:50 / 14:45 UTC, the Mac
  fallback) skips ids already at the broker, defers everything when the broker holds orders its state doesn't
  know (racing runner), and a finished pass (``status`` submitted / none / skipped) is never repeated.
- If the pass placed every deferred buy unclipped, the trade no longer counts as clipped; whether it is complete
  is decided as before at the next run's reconciliation (all orders filled), and a shortfall is repaired.

`blocker(state, fill_date)` is the pure eligibility test used by the engine, the GitHub gate step (``python3 -m
alpha_bot.execution.postopen gate``, before any install) and the Mac fallback (`ops/fallback.py`, phase
``postopen``).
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
DUE, WAITING, SUBMITTING = "due", "waiting", "submitting"   # a (later) run may act; any other status is final
OPEN_STATUSES = (DUE, WAITING, SUBMITTING)
LOG_NAME = "postopen.log"                  # own log file: runs.log is the monitor's / fallback's morning evidence
REPORT_SUFFIX = ".postopen"                # reports/<slot>/<fill day>.postopen.{json,md}; never the morning report


def window(open_dt: datetime, close_dt: datetime) -> tuple[datetime, datetime]:
    """[act from, act until) in ET for the post-open pass of the session that opens at `open_dt`."""
    o, c = open_dt.astimezone(NY), close_dt.astimezone(NY)
    end = min(datetime.combine(o.date(), END_ET, NY), c - END_BEFORE_CLOSE)
    return o + START_AFTER_OPEN, end


def is_postopen_cid(cid: str) -> bool:
    return str(cid).endswith(f"-b{LEG}")


def blocker(state: dict | None, fill_date: str) -> str | None:
    """None when a post-open pass is due for `fill_date` (ISO date), else why not. Pure."""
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
        return "nothing deferred (the morning's buys fitted the budget)" if not lt.get("bp_clipped") else \
            "the morning run recorded no post-open pass (clip without a pass: repair next run)"
    st = po.get("status")
    if st not in OPEN_STATUSES:
        return f"post-open pass already ran ({st})"
    return None


def topped_up(report_dir: Path | str, fill_date: str) -> bool:
    """True when the post-open pass of `fill_date` placed every buy the morning clip deferred, unclipped (its
    report ``<fill date>.postopen.json``: status ok, pass ``submitted``, not clipped). The monitor and the dashboard
    then don't report the morning's clip as left for the next session (rehearsal 2026-11-02, B2). Never raises."""
    try:
        r = json.loads((Path(report_dir) / f"{fill_date}{REPORT_SUFFIX}.json").read_text())
    except (OSError, ValueError):
        return False
    rec = r.get("postopen") if isinstance(r, dict) else None
    return bool(isinstance(rec, dict) and r.get("status") == "ok" and r.get("mode") == "execute"
                and rec.get("status") == "submitted" and not rec.get("clipped"))


def state_files(state_dir: Path) -> list[Path]:
    d = Path(state_dir)
    return [p for p in sorted(d.glob("*.json")) if d.is_dir()
            and not p.name.endswith(".dry-run.json") and p.name not in ("monitor.json", "daylab.json")]


def due_in(state_dir: Path, fill_date: str) -> list[tuple[str, str | None]]:
    """(state file name, blocker) for every engine state in `state_dir`."""
    out = []
    for p in state_files(state_dir):
        try:
            st = json.loads(p.read_text())
        except (OSError, ValueError):
            out.append((p.name, "unreadable state"))
            continue
        out.append((p.name, blocker(st if isinstance(st, dict) else None, fill_date)))
    return out


def gate(state_dir: Path, now: datetime, github_output: str | None = None) -> bool:
    """GitHub step: is a post-open pass due in `state_dir` today (ET)? Writes ``run=true|false``."""
    day = now.astimezone(NY).date()
    rows = due_in(state_dir, str(day)) if day.weekday() < 5 else []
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
