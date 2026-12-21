"""One honest answer per slot and session: could this slot trade today?

The December 2026 post-mortem found three ways a slot "ran" without being able to place an order, none of which
was reported as such: only runs outside the order window (2026-12-11, ``late_run`` LOG), every in-window run made a
no-op by the monitor's own HALT_SAFE / DEGRADE flag (2026-12-16..18: status ``ok`` or ``held``), and a day lab that
missed its afternoon or close phase (2026-12-18, ``missed_afternoon_run`` LOG). This module turns all of them, and
the cases that already had their own alert (no run, crash, safeguard abort, reconciliation halt, kill switch), into
one verdict and one finding, ``session_not_traded``.

**Tier: LOG, on purpose.** The finding must be visible (health yellow, ``health.json``, the weekly digest), and it
must never stop trading: a session that was not traded is no reason not to trade the next one. DEGRADE or HALT_SAFE
would also feed itself: the hold makes the next run a no-op, that no-op is again "not traded", and the alert could
never clear. The cause keeps its own alert and tier (``missed_run``, ``run_error``, ``selftest_tests``, ...); this
one only says what the cause cost. It clears after one session that could trade, so the history is kept apart from
the alert: `recent` lists the last sessions that could not trade (``not_traded_recent`` in health.json), and the
weekly digest prints the week's.

A stock slot's verdict comes from the engine's daily report (``status``, ``monitor_hold``, ``trade_reason``,
``plan``, ``orders``) and ``runs.log`` (records.classify). **What was due** is known only when a run got far enough
to plan (a report exists); without one it is reported as unknown, with the last report's schedule as a hint.

A day lab's verdict (`lab_verdict`) is read from its state (``sessions[day].decision`` / ``blocked`` and the entry
orders) and its ``runs.log``: the morning phase (exits), the afternoon decision and the closing-entry submission.
On an early-close day (``entry=early_close`` in the morning line) no afternoon or close phase is expected.

Read-only: no broker, no flags, no state changes.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from alpha_bot.monitor.records import BAD, PaperRecords, classify
from alpha_bot.monitor.tiers import CATALOG, LOG, Finding

CHECK = "session_not_traded"
TIER = LOG
RECENT_SESSIONS = 10
WHY_WORDS = {"no_run": "no run at all",
             "late_only": "it only ran outside the order window",
             "held": "the bot's own safety pause made the run a no-op",
             "kill_switch": "the kill switch was set",
             "aborted": "a safeguard stopped the run before any order",
             "halted": "broker positions did not match the bot's record, so no orders were sent",
             "error": "the run crashed",
             "afternoon_missed": "the afternoon decision never ran",
             "close_missed": "the buys were decided but never sent (the close phase did not run)",
             "morning_missed": "the morning run (the sells at the open) never ran",
             "entries_blocked": "the lab refused to buy"}


def _due(rep: dict | None, last: dict | None) -> dict[str, Any]:
    """What the session should have traded, from the report of a run that got far enough to plan."""
    if rep is None or rep.get("decision") is None:
        hint = ""
        d = (last or {}).get("decision") or {}
        if d:
            hint = (f" (the last report, {last.get('fill_date')}: rebalance schedule {d.get('rebalance')}, last "
                    f"decision {d.get('last_decision')})")
        return {"known": False, "summary": "unknown: no run got far enough to plan the day" + hint}
    dec, plan = rep.get("decision") or {}, rep.get("plan") or {}
    held_back = [o for o in rep.get("orders") or [] if str(o.get("status", "")).startswith("not submitted")]
    sent = [o for o in rep.get("orders") or [] if str(o.get("status", "")).startswith(("submitted", "already"))]
    notional = sum(abs(float(o.get("est_notional") or 0.0)) for o in held_back)
    reason = rep.get("trade_reason")
    if held_back:
        summary = f"{len(held_back)} order(s) of about ${notional:,.0f} were due ({reason}) and not sent"
    elif reason and sent:
        summary = f"a trade was due ({reason}); {len(sent)} order(s) were sent"
    elif reason:
        summary = f"a trade day ({reason}), but the plan needed no orders"
    else:
        summary = "nothing was due (not a rebalance day, nothing pending)"
    return {"known": True, "summary": summary, "trade_reason": reason,
            "is_decision_day": dec.get("is_decision_day"), "rebalance": dec.get("rebalance"),
            "orders_not_sent": len(held_back), "notional_not_sent": notional, "orders_sent": len(sent),
            "turnover": plan.get("turnover")}


def stock_verdict(rec: PaperRecords, d: date) -> dict[str, Any]:
    """Could the slot's engine place orders on session `d`? {"could_trade", "why", "detail", "held_by", "due", ...}.

    Yes only when a run inside the order window got through its checks with no monitor hold. `why` is one of
    no_run | late_only | held | kill_switch | aborted | halted | error (None when it could trade)."""
    cls, ev = classify(rec, d)
    rep = rec.reports.get(str(d))
    hold = (rep or {}).get("monitor_hold") or None
    why = None
    if cls == "missing":
        why = "no_run"
    elif cls == "late":
        why = "late_only"
    elif cls in BAD or cls == "kill_switch":
        why = cls
    elif cls == "held" or hold:
        why = "held"
    out: dict[str, Any] = {"session": str(d), "could_trade": why is None, "why": why, "classification": cls,
                           "runs": len(ev.get("runs_log", []))}
    if why is None:
        return out
    before = sorted(k for k in rec.reports if k < str(d))
    out["due"] = _due(rep, rec.reports[before[-1]] if before else None)
    detail = WHY_WORDS[why]
    if why == "held":
        hold = hold or {}
        out["held_by"] = {"tier": hold.get("tier"), "alerts": list(hold.get("alerts") or []),
                          "since": hold.get("since")}
        detail += (f" ({hold.get('tier') or 'hold'}: {', '.join(hold.get('alerts') or []) or 'flag set'}"
                   f"{', since ' + str(hold['since']) if hold.get('since') else ''})")
    elif why == "late_only":
        detail += f" ({out['runs']} runs.log line(s))"
    elif why in BAD:
        fails = "; ".join(str(c.get("detail", ""))[:120] for c in ev.get("failed_checks", [])[:3]) or ev.get("error")
        if fails:
            detail += f" ({fails})"
    out["detail"] = f"{detail}. Due: {out['due']['summary']}"[:700]
    if rep is not None:
        out["report"] = f"{rec.report_rel}/{d}.json"
    out["runs_log"] = ev.get("runs_log", [])[-4:]
    return out


def finding(v: dict[str, Any]) -> Finding | None:
    """The LOG finding for a verdict that says the session could not trade (None when it could)."""
    if v.get("could_trade", True):
        return None
    return Finding(CHECK, TIER, f"session {v['session']}: the slot could not trade: {v['detail']}"[:900],
                   {k: v[k] for k in ("session", "why", "held_by", "due", "report", "runs_log", "phases", "missed",
                                      "blocked") if k in v},
                   ["no hold from this alert: the next session trades normally if its own cause has cleared"])


def brief(v: dict[str, Any]) -> dict[str, Any]:
    """The few fields health.json keeps per not-traded session."""
    out = {"session": v["session"], "why": v.get("why"), "detail": v.get("detail")}
    if v.get("held_by"):
        out["held_by"] = v["held_by"].get("alerts")
    if v.get("missed"):
        out["missed"] = v["missed"]
    if v.get("due"):
        out["due"] = v["due"].get("summary")
    return out


def plain(b: dict[str, Any]) -> str:
    """A `brief` in plain English for the weekly digest (no tier names)."""
    if b.get("missed") or b.get("why") == "entries_blocked":
        words = str(b.get("detail") or b.get("why"))
    else:
        words = WHY_WORDS.get(b.get("why"), str(b.get("why")))
        if b.get("held_by"):
            words += " (" + "; ".join(CATALOG.get(a, {}).get("title", a) for a in b["held_by"]) + ")"
    due = b.get("due")
    return f"{words}. What was due: {due}" if due else words


def recent(rec: PaperRecords, days: list[date], d: date, start: date | None, n: int = RECENT_SESSIONS) -> list[dict]:
    """The sessions among the last `n` expected ones (ending at `d`) on which the slot could not trade."""
    if start is None:
        return []
    out = []
    for x in [x for x in days if start <= x <= d][-n:]:
        v = stock_verdict(rec, x)
        if not v["could_trade"]:
            out.append(brief(v))
    return out


# ---------------------------------------------------------------------- day labs (slot4, slot7)
def _lab_lines(runs_log: str, d: date) -> list[str]:
    return [x for x in runs_log.splitlines() if x.startswith(str(d)) and " execute " in x]


def lab_verdict(state: dict | None, runs_log: str, d: date) -> dict[str, Any]:
    """Did the day lab get through every phase of session `d`? Phases: ``morning`` (a run before noon: the sells
    at the open), ``afternoon`` (a decision or a recorded refusal for the day) and ``close`` (the decided buys were
    actually sent). `why`: no_run | morning_missed | afternoon_missed | close_missed | entries_blocked."""
    lines = _lab_lines(runs_log, d)
    sess = ((state or {}).get("sessions") or {}).get(str(d)) or {}
    early = any(" entry=early_close" in x for x in lines)
    morning = any(x[11:13] < "12" and " status=ok" in x for x in lines)
    phases: dict[str, bool | None] = {"morning": morning, "afternoon": None, "close": None}
    out: dict[str, Any] = {"session": str(d), "phases": phases, "runs": len(lines), "early_close": early}
    blocked = list(sess.get("blocked") or [])
    missed: list[str] = []
    if not lines and not sess:
        out.update(could_trade=False, why="no_run", missed=["morning", "afternoon", "close"],
                   detail="no run at all: the morning sells, the afternoon decision and the closing buys were "
                          "all missed")
        phases.update(morning=False, afternoon=False, close=False)
        return out
    if not morning:
        missed.append("morning")
    if not early:
        dec = sess.get("decision")
        phases["afternoon"] = bool(dec) or bool(blocked)
        if not phases["afternoon"]:
            missed.append("afternoon")
        elif dec:
            qty = {k: q for k, q in ((sess.get("sizing") or {}).get("qty") or {}).items() if q and float(q) > 0}
            if qty:
                sent = {o.get("sleeve") for o in (state or {}).get("orders") or []
                        if o.get("kind") == "entry" and o.get("session") == str(d) and o.get("submitted")}
                phases["close"] = set(qty) <= sent
                if not phases["close"]:
                    missed.append("close")
                    left = ", ".join(f"{k} x{float(qty[k]):g}" for k in sorted(set(qty) - sent))
                    out["due"] = {"known": True, "summary": f"buys decided and never sent: {left}"}
    if blocked and not sess.get("decision"):
        out["blocked"] = blocked
    why = (f"{missed[0]}_missed" if missed else "entries_blocked" if out.get("blocked") else None)
    out.update(could_trade=why is None, why=why, missed=missed)
    if why is None:
        return out
    parts = [WHY_WORDS[f"{m}_missed"] for m in missed]
    if out.get("blocked"):
        parts.append(f"{WHY_WORDS['entries_blocked']} ({', '.join(map(str, blocked))})")
    if "afternoon" in missed:
        out.setdefault("due", {"known": False, "summary": "unknown: the afternoon decision was never made"})
    out["detail"] = "; ".join(parts)[:700]
    out["runs_log"] = lines[-4:]
    return out
