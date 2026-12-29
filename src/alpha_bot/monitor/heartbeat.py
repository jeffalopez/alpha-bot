"""Heartbeat / dead-man checks and the mapping of engine safeguard outcomes to tiers.

Evaluated once per session day, after the close (monitor.yml, 21:30 UTC):

| What happened today (records.classify) | Tier | Self-heal |
|---|---|---|
| no trace of an execute run (missed heartbeat) | LOG (HALT_SAFE until 2026-12-20) | RESYNC flag: next run catches up |
| only runs outside the order window (late cron) | LOG | RESYNC flag |
| run crashed (``error``), streak 1 / 2 / ≥3 sessions | LOG / DEGRADE / HALT_SAFE | engine retries next run |
| reconciliation ``halted``, streak 1 / ≥2 | LOG / HALT_SAFE | engine retries, re-baselines after 3 days |
| safeguard ``aborted``, streak 1–2 / ≥3 | LOG / HALT_SAFE | engine retries next run |
| any mix of the bad statuses above, streak ≥3 | HALT_SAFE | |
| engine alerts in today's report | LOG | engine repairs |
| kill switch active | LOG | none (operator action) |
| ``held`` (the monitor's own hold) | (alive; LOG ``session_not_traded``) | |
| the slot could not trade, whatever the reason (monitor/verdict.py) | LOG ``session_not_traded`` | none: never a hold |
| buys cut to the broker's buying power (``bp_clipped`` in the report) | LOG | repair buys the rest |

Streak = consecutive sessions (ending today) whose classification is aborted/halted/error; held
and missing days break it. Before the first execute run (or ``expect_from``) nothing is expected.

With a broker (paper keys present) after the close:
- own open orders (client id prefix ``ab-``) are canceled (they'd make tomorrow's reconciliation
  halt) → LOG ``stale_orders_canceled``;
- today's recorded orders not ``filled`` → LOG ``unfilled_orders`` (the engine repairs); collared
  limit legs that expired unfilled are expected and not reported (`is_collar_miss`);
- today's trade needed the post-open pass, it never completed (``last_target.postopen`` still due / waiting /
  submitting) and orders are left unfilled → LOG ``postopen_missed`` (`postopen_finding`, 2026-12-29);
- equity sanity → HALT_SAFE ``equity_sanity``: equity non-finite or ≤ 0; cash < −2% of equity (a
  smaller overdraft is LOG ``cash_overdraft``: the engine's next run sells to restore cash ≥ 0, F3);
  or an unexplained daily move, |r_equity − Σ wᵢ rᵢ − timing| > 3% when holdings' returns are known, else
  |r_equity| > 15%. ``timing`` (M6) = today's fills vs the prior close (`fill_timing`), so a gap-day entry
  or exit isn't read as an unexplained move.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from alpha_bot.execution.postopen import topped_up as po_topped_up
from alpha_bot.monitor import verdict as vd
from alpha_bot.monitor.records import BAD, PaperRecords, alerts_log_for, classify, retry
from alpha_bot.monitor.tiers import DEGRADE, HALT_SAFE, LOG, Finding

UNEXPLAINED_MOVE = 0.03
OVERDRAFT_LOG = 0.02            # F3: cash overdrafts up to 2% of equity are LOG (engine raises cash), larger halt
ABS_MOVE = 0.15
OWN_PREFIX = "ab-"

HEARTBEAT_CHECKS = {"missed_run", "late_run", "run_error", "reconciliation_halt", "safeguard_abort",
                    "engine_alerts", "kill_switch", "bp_clipped", vd.CHECK}
BROKER_CHECKS = {"unfilled_orders", "stale_orders_canceled", "equity_sanity", "cash_overdraft"}


def bad_streak(rec: PaperRecords, days: list[date], d: date) -> tuple[int, list[str]]:
    n, kinds = 0, []
    for x in reversed([x for x in days if x <= d]):
        c, _ = classify(rec, x)
        if c not in BAD:
            break
        n += 1
        kinds.append(c)
    return n, kinds


def postopen_finding(rec: PaperRecords, d: date, orders: list[dict]) -> Finding | None:
    """LOG: the morning's trade needed the post-open pass and the pass never completed (`orders` = today's orders at
    the broker after the close). On paper the opening-auction legs expire, so without the pass (almost) nothing of
    the trade happened, while the morning run reads "ok"."""
    lt = (rec.state or {}).get("last_target") or {}
    po = lt.get("postopen") or {}
    left = [o for o in orders if o.get("status") != "filled"]
    if lt.get("fill_date") != str(d) or po.get("status") not in ("due", "waiting", "submitting") or not left:
        return None
    return Finding("postopen_missed", LOG,
                   f"session {d}: {len(left)} of {len(orders)} orders of this morning's trade ({lt.get('reason')}) did "
                   f"not fill at the open and the post-open pass never completed (status {po['status']})",
                   {"postopen": po}, ["engine repairs an incomplete rebalance on up to 3 following runs"])


def heartbeat_findings(rec: PaperRecords, days: list[date], d: date, expect_from: date | None
                       ) -> tuple[list[Finding], set[str], dict[str, Any]]:
    """Findings for session `d`. Returns (findings, evaluated checks, info)."""
    start = expect_from or rec.first_execute_day()
    info: dict[str, Any] = {"session": str(d), "expected": bool(start and d >= start)}
    if not info["expected"]:
        info["classification"] = "not_started"
        return [], set(), info
    cls, ev = classify(rec, d)
    info["classification"] = cls
    ev["alerts_log"] = alerts_log_for(rec, d)
    out: list[Finding] = []
    if cls == "missing":
        # LOG since 2026-12-20 (was HALT_SAFE): the hold needed two clean checks, so one missed day cost three, and
        # with Actions blocked a sleeping Mac is the likely cause, not a broken engine. The RESYNC flag still makes
        # the next run catch up; `session_not_traded` (monitor/verdict.py) keeps the day visible; a job that died
        # mid-submit is the engine's own reconciliation's business (unknown orders halt there).
        out.append(Finding("missed_run", LOG, f"no execute run recorded for session {d} (no report, no "
                                              f"runs.log line)", ev))
    elif cls == "late":
        out.append(Finding("late_run", LOG, f"session {d}: runs only outside the order window "
                                            f"({len(ev['runs_log'])} runs.log lines); no orders possible", ev))
    elif cls in BAD:
        n, kinds = bad_streak(rec, days, d)
        ev["streak"], ev["streak_kinds"] = n, kinds
        if cls == "error":
            check, tier = "run_error", (LOG if n == 1 else DEGRADE if n == 2 else HALT_SAFE)
        elif cls == "halted":
            check, tier = "reconciliation_halt", (LOG if n == 1 else HALT_SAFE)
        else:
            check, tier = "safeguard_abort", (LOG if n < 3 else HALT_SAFE)
        if n >= 3:
            tier = HALT_SAFE
        fails = "; ".join(f"{c['name']}{'[' + c['symbol'] + ']' if c.get('symbol') else ''}: {c['detail']}"
                          for c in ev.get("failed_checks", [])) or ev.get("error", "")
        out.append(Finding(check, tier, f"session {d} {cls} (bad-run streak {n}): {fails}"[:900], ev))
    elif cls == "kill_switch":
        out.append(Finding("kill_switch", LOG, f"session {d}: kill switch = halt, nothing traded", ev))
    rep = rec.reports.get(str(d)) or {}
    if rep.get("alerts"):
        out.append(Finding("engine_alerts", LOG, "; ".join(rep["alerts"])[:900],
                           {"report": f"{rec.report_rel}/{d}.json", "alerts": rep["alerts"][:20],
                            "run_ids": ev.get("run_ids", [])}))
    if rep.get("bp_clipped") and not po_topped_up(rec.report_dir, str(d)):   # B2: the post-open pass bought it
        c = rep["bp_clipped"]
        out.append(Finding("bp_clipped", LOG, f"session {d}: buys cut by ${c.get('clipped_reserve', 0):,.0f} to fit "
                                              f"buying power ${c.get('available', 0):,.0f} (repair buys the rest)",
                           {"report": f"{rec.report_rel}/{d}.json", "bp_clipped": c,
                            "run_ids": ev.get("run_ids", [])}))
    if rep.get("kill_switch") and cls != "kill_switch":
        out.append(Finding("kill_switch", LOG, f"session {d}: kill switch = {rep['kill_switch']}", ev))
    # the one verdict: could the slot trade this session? (LOG, never a hold: monitor/verdict.py)
    v = vd.stock_verdict(rec, d)
    info["trade_verdict"] = {k: x for k, x in v.items() if k != "runs_log"}
    f = vd.finding(v)
    if f is not None:
        out.append(f)
    return out, set(HEARTBEAT_CHECKS), info

NY = ZoneInfo("America/New_York")


# ---------------------------------------------------------------------- broker checks (after close)
def cancel_stale_own_orders(broker, log: Callable[[str], None], wait_s: float = 2.0) -> list[dict]:
    """Cancel this bot's orders still open after the close. Only orders with our client-id prefix.

    Only AFTER today's close (or on a non-session day): before the open, the morning's opening-auction
    orders are legitimately open and must never be touched (audit 2026-11, heartbeat.py:104)."""
    clock = retry(broker.get_clock, what="get_clock", log=log, wait_s=wait_s)
    if clock.is_open:
        return []
    now = clock.timestamp
    today = now.astimezone(NY).date()
    sessions = retry(lambda: broker.get_calendar(today, today), what="get_calendar", log=log, wait_s=wait_s)
    todays = [s for s in sessions if s.date == today]
    if todays and now < todays[0].close:
        log("self-heal: before today's close; leaving open orders alone (pre-open auction orders)")
        return []
    done = []
    for o in retry(lambda: broker.get_orders(status="open"), what="get_orders", log=log, wait_s=wait_s):
        if not (o.client_order_id or "").startswith(OWN_PREFIX):
            continue
        try:
            retry(lambda o=o: broker.cancel_order(o.id), what=f"cancel {o.id}", log=log, wait_s=wait_s)
            done.append({"id": o.id, "client_order_id": o.client_order_id, "symbol": o.symbol, "status": o.status})
            log(f"self-heal: canceled stale own order {o.client_order_id} ({o.symbol} {o.side} {o.qty}, "
                f"{o.status})")
        except Exception as e:  # noqa: BLE001
            log(f"cancel {o.client_order_id} failed after retries: {e}")
    return done


def todays_order_status(rec: PaperRecords, broker, d: date, log, wait_s: float = 2.0) -> list[dict]:
    pend = (rec.state or {}).get("pending") or {}
    if pend.get("fill_date") != str(d):
        return []
    out = []
    for cid, o in pend.get("orders", {}).items():
        info = retry(lambda cid=cid: broker.get_order_by_client_id(cid), what="get_order", log=log, wait_s=wait_s)
        out.append({"client_order_id": cid, "symbol": o.get("symbol"), "side": o.get("side"), "qty": o.get("qty"),
                    "status": info.status if info else "missing", "filled_qty": info.filled_qty if info else 0.0,
                    "filled_avg_price": info.filled_avg_price if info else None,
                    "order_type": o.get("order_type") or (info.order_type if info else "market"),
                    "limit_price": o.get("limit_price"),
                    "submitted_at": _iso(getattr(info, "submitted_at", None)),
                    "filled_at": _iso(getattr(info, "filled_at", None))})
    return out


def _iso(t) -> str | None:
    return t.isoformat() if hasattr(t, "isoformat") else None


def is_collar_miss(o: dict) -> bool:
    """A collared limit leg that expired (partly) unfilled: expected, the engine's repair retries it and the
    engine alerts by itself after > 2 consecutive runs (execution/live.py)."""
    return o.get("order_type") == "limit" and o.get("status") in ("canceled", "expired", "done_for_day")


def fill_timing(orders: list[dict], prev_close: dict[str, float]) -> float | None:
    """M6 (pre-flight 2026-11-02): dollars by which today's fills move equity away from the close-to-close return
    of the end-of-day holdings. A buy filled at `f` earned close − f, not close − prior close: Σ q × (prior − f);
    a sell turned shares marked at the prior close into cash at `f`: Σ q × (f − prior). An accounting identity on
    the broker's own fills (an order missing from the record isn't counted, so it still shows as unexplained).
    None when a filled order's fill price or prior close is unknown (the caller then applies no correction)."""
    out = 0.0
    for o in orders:
        q = float(o.get("filled_qty") or 0.0)
        if q <= 0:
            continue
        f, p = o.get("filled_avg_price"), prev_close.get(o.get("symbol"))
        if f is None or p is None or not (math.isfinite(float(f)) and math.isfinite(float(p))):
            return None
        out += q * ((p - f) if str(o.get("side")).lower() == "buy" else (f - p))
    return out


def equity_findings(acct, positions: dict[str, Any], day_returns: dict[str, float] | None,
                    timing: float | None = None) -> list[Finding]:
    """Equity sanity on the broker account after the close (bug detection, never loss-based). `timing`: today's
    fills' entry-timing dollars (`fill_timing`), added to the explained return (M6)."""
    eq, cash, last = acct.equity, acct.cash, acct.last_equity
    ev = {"equity": eq, "cash": cash, "last_equity": last}
    if eq is None or not math.isfinite(eq) or eq <= 0:
        return [Finding("equity_sanity", HALT_SAFE, f"equity is {eq}", ev)]
    if cash is not None and math.isfinite(cash) and cash < -1.0:
        if cash >= -OVERDRAFT_LOG * eq:
            # F3 (rehearsal 2026-11-01): a small overdraft (fills above the budget) is explained and self-healing:
            # the engine's next run is a sell-only raise_cash run (allowed under any hold). LOG, never a hold
            return [Finding("cash_overdraft", LOG, f"cash is {cash:,.2f} ({cash / eq:+.2%} of equity): the next "
                                                   f"run sells just enough to restore it", ev,
                            ["engine raise_cash run next morning"])]
        return [Finding("equity_sanity", HALT_SAFE, f"cash is {cash:,.2f} ({cash / eq:+.2%} of equity) < "
                                                    f"-{OVERDRAFT_LOG:.0%}: unexplained leverage", ev,
                        ["engine still runs raise_cash sells under the hold; clears after 2 clean checks"])]
    if not last or last <= 0:
        return []
    r = eq / last - 1
    ev["equity_return"] = r
    if day_returns is not None:
        # no broker mark (a delisted / halted name): its weight is unknown, like a missing return
        w = {s: p.market_value / eq for s, p in positions.items() if p.market_value is not None}
        missing = [s for s in positions if s not in w or s not in day_returns]
        if not missing:
            expl = sum(w[s] * day_returns[s] for s in w)
            if timing:
                expl += timing / last
                ev["entry_timing"] = timing
            ev.update(explained_return=expl, weights=w)
            if abs(r - expl) > UNEXPLAINED_MOVE:
                return [Finding("equity_sanity", HALT_SAFE, f"equity moved {r:+.2%} but holdings explain "
                                                            f"{expl:+.2%} (limit ±{UNEXPLAINED_MOVE:.0%})", ev)]
            return []
    if abs(r) > ABS_MOVE:
        return [Finding("equity_sanity", HALT_SAFE, f"equity moved {r:+.2%} in a day (> ±{ABS_MOVE:.0%}, "
                                                    f"holdings' returns unknown)", ev)]
    return []
