"""The LIVE (real-money) account's monitor: the paper monitor's checks + live-only checks + the Part G shadow test.

    python -m alpha_bot.monitor.live --root <live-reports checkout> [--repo .] [--today YYYY-MM-DD]
        [--weekly auto|force|off] [--dry-run]

**Fail-soft.** No ``config/live.json`` in the code checkout = no live account: it prints so and does nothing else
(writes nothing). It never builds a broker and never reads a key: the live keys exist only inside the
``live-trade`` workflow (docs/GO_LIVE.md Part C). Everything comes from what the live engine
(`execution/live_mode.py`) writes on the ``live-reports`` branch: ``state/live/<strategy>.json`` (equity log,
decisions, fills, cost log), ``reports/live/YYYY-MM-DD.json`` + ``runs.log`` + ``alerts.log``, and the circuit
breaker's ``state/live/circuit_breaker.json`` and ``CIRCUIT_BREAKER`` flag.

The run is `monitor/run.run_monitor` on that root with slot ``live`` (so the paper slots' heartbeat, "could this
slot trade?" verdict, missed / late / held runs, reconciliation and safeguard streaks, equity log, fills and drift
checks, alert tiers, lifecycle, RESYNC / HALT_SAFE / DEGRADE flags in ``state/live`` (the live engine obeys them),
``health/live.json``, ``alerts/live/``, ``reports/monitor/live/`` and the Friday ``reports/weekly/live/``) plus
`LiveChecks`:

- HALT_SAFE ``live_impossible_state``: cash < 0 (borrowed), a short position, or margin buying power above cash;
  impossible in a cash-only account, so a bug, a manual trade or an account-config change.
- HALT_SAFE ``live_order_outside_plan``: a fill / order whose client id is not ``L-`` or that no run planned.
- DEGRADE ``live_hard_cap``: a final-order hard cap or the per-order gate refused an order (nothing sent: a
  planning bug); HALT_SAFE when an order was SENT and post-trade holdings exceed ``capital_cap`` × 1.10.
- LOG ``live_capital_cap``: holdings > ``capital_cap`` × 1.10 from market gains (allowed to sit, Part D.3 as built).
- LOG ``live_circuit_breaker`` with health **red**: the breaker's own hold flag is set. The breaker holds and
  re-checks itself; a monitor hold (2 clean checks) would only delay its automatic resume.
- LOG ``live_cash_flow``: a deposit / withdrawal the breaker saw (netted out of it and of the shadow test), or
  flows it could not read.
- LOG ``live_run_refused``: the live run stopped before the engine (a lock, the account check); the next run
  re-checks, and the missed session is the heartbeat's.
- LOG ``live_config_invalid``: ``config/live.json`` exists but does not validate (the engine refuses every run).
- The Part G shadow bar (`monitor/live_shadow.py`): LOG / HALT_SAFE per GO_LIVE Part G, D1, D2.

The paper ``tracking_gap`` / ``tracking_break`` are replaced by the shadow test (the engine's own tracking does
not net deposits, so a deposit would read as a tracking break), and ``cash_drag`` / ``weight_drift`` by
``live_cash_drag`` / ``live_weight_drift`` (LOG, the same bounds) on the book the engine sizes: min(equity,
``active_cap``); cash held above the cap is never invested by design. The Part G files: ``reports/monitor/live/shadow/
<session>.json`` (one per complete session) and ``reports/monitor/live/shadow/summary.json``.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from alpha_bot.monitor import live_shadow as ls
from alpha_bot.monitor.digest import TIER_WORDS
from alpha_bot.monitor.records import Layout, PaperRecords, week_start
from alpha_bot.monitor.tiers import CATALOG, DEGRADE, HALT_SAFE, HEALTH, LOG, OK, RANK, Finding, save_json

NY = ZoneInfo("America/New_York")
LIVE = "live"                           # = execution/live_locks.LIVE_SLOT: state/live, reports/live, L- client ids
CONFIG = Path("config") / "live.json"
CAP_TOL = 1.10                          # = execution/live_mode.EXPOSURE_TOL (Part D.3)
LABEL = "LIVE account (real money)"
HARD_CAP_CHECKS = {"live_order_type", "live_client_id", "live_qty", "live_long_only", "live_never_borrow",
                   "live_capital_cap"}
LIVE_CHECKS = {"live_impossible_state", "live_order_outside_plan", "live_hard_cap", "live_capital_cap",
               "live_circuit_breaker", "live_cash_flow", "live_run_refused", "live_config_invalid",
               "live_cash_drag", "live_weight_drift"} | ls.CHECKS
REPLACED = {"tracking_gap", "tracking_break", "cash_drag", "weight_drift"}
REFUSED_LINE = re.compile(r"^(?P<ts>\S+) live (?P<status>refused|halted): (?P<detail>.*)$")
SHADOW_DIR = "shadow"

_R = ("PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor.live --root <live-reports> --today {day} --dry-run")
CATALOG.update({
    "live_impossible_state": {
        "title": "LIVE: the account shows something a cash-only account can't have",
        "cause": "Cash below 0 (borrowed), a short position, or margin buying power above cash. The engine refuses "
                 "shorts and borrowing and halts on a margin multiplier above 1, so this is a bug, a manual trade or "
                 "an account-setting change at the broker. New orders are held until two clean checks.",
        "reproduce": "jq '.account, .positions' <live-reports>/reports/live/{day}.json ; " + _R},
    "live_order_outside_plan": {
        "title": "LIVE: an order or fill the bot never planned",
        "cause": "A fill whose client id is not the bot's 'L-' id, or an 'L-' id no run planned: a manual trade, "
                 "another program with the keys, or an id bug. New orders are held; reconciliation also halts.",
        "reproduce": "jq .shadow_fills <live-reports>/state/live/{strategy}.json ; " + _R},
    "live_hard_cap": {
        "title": "LIVE: the plan broke a hard cap (capital cap, long-only, never-borrow, limit orders)",
        "cause": "The final-order checks or the per-order gate refused an order (nothing was sent), or an order went "
                 "out and post-trade holdings exceed the capital cap: a planning bug either way.",
        "reproduce": "jq '.live_caps, .live_gate_refused, .checks' <live-reports>/reports/live/{day}.json"},
    "live_capital_cap": {
        "title": "LIVE: holdings are above the capital cap × 1.10 (market gains)",
        "cause": "Prices rose; no buy caused it (Part D.3 as built: gains may sit until the next rebalance sizes "
                 "to the cap). LOG only.",
        "reproduce": "jq '.positions' <live-reports>/reports/live/{day}.json"},
    "live_circuit_breaker": {
        "title": "LIVE: the circuit breaker is holding new orders",
        "cause": "Broker equity disagreed with positions × closes + cash by > 2%, a one-day loss beyond the book's "
                 "limit, or it couldn't check. Nothing was sold. It re-checks every morning against Yahoo and resumes "
                 "by itself once explained (execution/circuit_breaker.py).",
        "reproduce": "cat <live-reports>/state/live/CIRCUIT_BREAKER ; jq .circuit_breaker "
                     "<live-reports>/reports/live/{day}.json"},
    "live_cash_flow": {
        "title": "LIVE: money moved in or out of the account",
        "cause": "A deposit, withdrawal or journal the circuit breaker read from the broker; netted out of its checks "
                 "and of the live-vs-simulator comparison. If flows were unreadable nothing was netted (fail closed).",
        "reproduce": "jq .circuit_breaker.flows <live-reports>/reports/live/{day}.json"},
    "live_run_refused": {
        "title": "LIVE: the live run stopped before trading (a lock or the account check)",
        "cause": "A lock failed (LIVE_ENABLED, config/live.json, the approval line, the cap agreement, the keys) or "
                 "the account check found margin / not active / trading blocked. Nothing was sent; the next run "
                 "re-checks.",
        "reproduce": "grep ^{day} <live-reports>/reports/live/runs.log"},
    "live_config_invalid": {
        "title": "LIVE: config/live.json does not validate",
        "cause": "The live engine refuses every run until it does (execution/live_locks.parse_live_file).",
        "reproduce": "PYTHONPATH=src .venv/bin/python -c \"import json; from datetime import date; from "
                     "alpha_bot.execution.live_locks import parse_live_file; parse_live_file(json.load(open("
                     "'config/live.json')), date.today())\""},
    "live_shadow_gap": {
        "title": "LIVE: results drift from the simulator (Part G: investigate before the next rebalance)",
        "cause": "Cumulative live − simulator gap beyond ±0.50%, deposits netted. See the attribution in "
                 "reports/monitor/live/shadow/summary.json (fill prices, timing, idle cash, fees).",
        "reproduce": "jq . <live-reports>/reports/monitor/live/shadow/summary.json"},
    "live_shadow_break": {
        "title": "LIVE: results broke away from the simulator (D1: halt until explained)",
        "cause": "Cumulative gap beyond ±1.0%, or tracking error > 150 bps/yr over 63 sessions: a missed or duplicate "
                 "trade, a cost model that is wrong, or a simulator bug. Fix the bug, or drop one rung of active_cap.",
        "reproduce": "jq . <live-reports>/reports/monitor/live/shadow/summary.json"},
    "live_fill_worse": {
        "title": "LIVE: a fill was more than 25 bps worse than the open",
        "cause": "An auction fill far from the official open (thin auction, wide spread, a gap the collar allowed). "
                 "Part G: investigate before the next rebalance.",
        "reproduce": "ls <live-reports>/reports/monitor/live/shadow/ | tail -3"},
    "live_fees_high": {
        "title": "LIVE: fees are more than twice the model",
        "cause": "Fees charged above SEC + FINRA TAF on the sells (a new fee, a wrong schedule).",
        "reproduce": "jq .fees_measured,.fees_model <live-reports>/reports/monitor/live/shadow/summary.json"},
    "live_clip_unfinished": {
        "title": "LIVE: clipped buys were not completed within 2 runs",
        "cause": "Buys cut to the buying power should be bought by the post-open pass or the next repair. "
                 "Part G: a bug.",
        "reproduce": "jq .bp_clipped <live-reports>/reports/live/{day}.json"},
    "live_slippage_demotion": {
        "title": "LIVE: fills cost more than twice the model two months running (D2)",
        "cause": "The cost model is too optimistic at this size: lower active_cap one rung (Part D ladder).",
        "reproduce": "jq .months <live-reports>/reports/monitor/live/shadow/summary.json"},
    "live_cash_drag": {
        "title": "LIVE: more idle cash than the strategy intends (capped book)",
        "cause": "Unfilled buys, a held rebalance, or a deposit not yet invested (the next trade invests it up to "
                 "active_cap). Cash above active_cap is excluded by design.",
        "reproduce": "jq '.account, .positions' <live-reports>/reports/live/{day}.json"},
    "live_weight_drift": {
        "title": "LIVE: holdings drifted far from the target weights (capped book)",
        "cause": "A held / skipped rebalance, partial fills, or a large market move inside the band.",
        "reproduce": "jq '.positions' <live-reports>/reports/live/{day}.json"},
    "live_monitor_error": {
        "title": "LIVE: the live checks crashed",
        "cause": "A bug in monitor/live.py or an unexpected file shape; the paper checks still ran.",
        "reproduce": _R},
})


@dataclass(frozen=True)
class LiveSetup:
    configured: bool
    strategy: str | None = None
    capital_cap: float | None = None
    active_cap: float | None = None
    paper_slot: str | None = None
    account_type: str | None = None
    problem: str | None = None


def live_setup(repo: Path | str, today: date) -> LiveSetup:
    """Is a live account configured in this code checkout? (`config/live.json`, validated like the engine does.)"""
    p = Path(repo) / CONFIG
    if not p.exists():
        return LiveSetup(False)
    from alpha_bot.execution.live_locks import parse_live_file

    try:
        doc = json.loads(p.read_text())
    except (OSError, ValueError) as e:
        return LiveSetup(True, problem=f"config/live.json unreadable: {type(e).__name__}: {e}"[:300])
    try:
        f = parse_live_file(doc, today)
    except ValueError as e:
        d = doc if isinstance(doc, dict) else {}
        return LiveSetup(True, d.get("strategy") if isinstance(d.get("strategy"), str) else None,
                         _num(d.get("capital_cap")), _num(d.get("active_cap")), d.get("paper_slot"),
                         d.get("account_type"), problem=f"config/live.json: {e}"[:300])
    return LiveSetup(True, f.strategy, f.capital_cap, f.active_cap, f.paper_slot, f.account_type)


def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _planned_ids(rec: PaperRecords) -> set[str]:
    ids: set[str] = set()
    for r in rec.reports.values():
        for o in r.get("orders") or []:
            if o.get("client_order_id"):
                ids.add(str(o["client_order_id"]))
        for o in (r.get("postopen") or {}).get("orders") or []:
            if isinstance(o, dict) and o.get("client_order_id"):
                ids.add(str(o["client_order_id"]))
    pend = (rec.state or {}).get("pending") or {}
    ids |= {str(c) for c in pend.get("orders") or []}
    # post-open reports (<day>.postopen.json) plan their own legs
    for p in sorted(rec.report_dir.glob("*.postopen.json")) if rec.report_dir.exists() else []:
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        for o in (r.get("orders") or []) + ((r.get("postopen") or {}).get("orders") or []):
            if isinstance(o, dict) and o.get("client_order_id"):
                ids.add(str(o["client_order_id"]))
    return ids


def capped_drift(rec: PaperRecords, rep: dict, cap: float | None) -> tuple[list[Finding], set[str], dict]:
    """`monitor/drift.py`'s cash-drag and weight-drift checks on the book the live engine sizes (min(equity, cap)),
    from the latest report (positions at the prior close, before that day's trades)."""
    from alpha_bot.monitor.drift import VOL_TARGET_STRATEGIES, DriftThresholds

    th = DriftThresholds()
    acct, pos = rep.get("account") or {}, rep.get("positions")
    lt = ((rec.state or {}).get("last_target") or {}).get("weights")
    eq, cash = _num(acct.get("equity")), _num(acct.get("cash"))
    if pos is None or lt is None or not eq or cash is None:
        return [], set(), {}
    if any(str(o.get("status", "")).startswith(("submitted", "already")) for o in rep.get("orders") or []):
        return [], set(), {"note": "today's orders changed the holdings; checked on the next report"}
    excluded = max(0.0, eq - cap) if cap else 0.0
    book = eq - excluded
    if book <= 0:
        return [], set(), {}
    w = {s: float((p or {}).get("value") or 0.0) / book for s, p in pos.items()}
    cash_w = (cash - excluded) / book
    rc = rep.get("rebalance_config") or {}       # live: the post-open top-up invests down to the target buffer
    buf = _num(rc.get("target_cash_buffer") or rc.get("cash_buffer"))
    exp_cash = max(0.0, 1.0 - sum(float(x) for x in lt.values())) + (buf if buf is not None else 0.01)
    drag = cash_w - exp_cash
    drift = {s: w.get(s, 0.0) - float(lt.get(s, 0.0)) for s in set(w) | set(lt)}
    mx = max(drift.items(), key=lambda kv: abs(kv[1])) if drift else ("", 0.0)
    band = float(((rec.state or {}).get("params") or {}).get("band", 0.10 if rec.strategy in VOL_TARGET_STRATEGIES
                                                                 else 0.0))
    lim = max(th.weight_drift_min, band + th.weight_drift_extra)
    m = {"book": book, "above_cap_cash": excluded, "weights": w, "cash_weight": cash_w, "intended_cash": exp_cash,
         "cash_drag": drag, "max_drift": {"symbol": mx[0], "drift": mx[1]}, "drift_limit": lim}
    out = []
    if drag > th.cash_drag:
        out.append(Finding("live_cash_drag", LOG, f"cash {cash_w:.1%} of the capped book vs intended {exp_cash:.1%} "
                                                  f"(+{drag:.1%} > {th.cash_drag:.0%})", {"holdings": m}))
    if abs(mx[1]) > lim:
        out.append(Finding("live_weight_drift", LOG, f"{mx[0]} weight off target by {mx[1]:+.1%} (limit ±{lim:.0%})",
                           {"holdings": m}))
    return out, {"live_cash_drag", "live_weight_drift"}, m


def clip_streak(rec: PaperRecords) -> int:
    from alpha_bot.execution.postopen import topped_up

    n = 0
    for k in sorted(rec.reports, reverse=True):
        if rec.reports[k].get("bp_clipped") and not topped_up(rec.report_dir, k):
            n += 1
        else:
            break
    return n


def live_twr(rec: PaperRecords) -> dict[str, Any]:
    """Time-weighted return of the live account from its start to the latest recorded close, deposits netted."""
    st = rec.state or {}
    eq = {str(k): _num(v) for k, v in (st.get("equity_log") or {}).items()}
    eq = {k: v for k, v in sorted(eq.items()) if v is not None and v > 0}
    flows: dict[str, float] = {}
    for r in rec.reports.values():
        cb = r.get("circuit_breaker") or {}
        fl = cb.get("flows") if isinstance(cb.get("flows"), dict) else {}
        if cb.get("decision_date") and _num(fl.get("before_close")):
            flows[str(cb["decision_date"])] = float(fl["before_close"])
    start = str(((st.get("start") or {}).get("session")) or (next(iter(eq)) if eq else ""))
    days = [d for d in eq if d >= start]
    g = 1.0
    for a, b in zip(days, days[1:], strict=False):
        g *= (eq[b] - flows.get(b, 0.0)) / eq[a]
    deposits = sum(v for k, v in flows.items() if start < k <= (days[-1] if days else ""))
    return {"start": days[0] if days else None, "through": days[-1] if days else None,
            "return": g - 1 if len(days) > 1 else None, "net_deposits": deposits}


class LiveChecks:
    """The `extra` hook of `run_monitor` for the live account (module doc)."""

    def __init__(self, setup: LiveSetup) -> None:
        self.setup = setup
        self.block: dict[str, Any] = {}
        self.rec: PaperRecords | None = None
        self.shadow: dict[str, Any] = {}

    # ------------------------------------------------------------------ checks
    def checks(self, ctx: dict[str, Any]) -> dict[str, Any]:
        rec: PaperRecords = ctx["rec"]
        self.rec = rec
        today: date = ctx["today"]
        lay: Layout = ctx["layout"]
        out: list[Finding] = []
        ev: set[str] = set()
        su = self.setup
        latest = rec.reports.get(str(today)) or rec.latest_report(today) or {}
        rep_path = f"{rec.report_rel}/{latest.get('fill_date')}.json" if latest else None
        block: dict[str, Any] = {"label": LABEL, "configured": True, "strategy": su.strategy,
                                 "capital_cap": su.capital_cap, "active_cap": su.active_cap,
                                 "paper_slot": su.paper_slot, "account_type": su.account_type,
                                 "latest_report": rep_path}
        ev.add("live_config_invalid")
        if su.problem:
            out.append(Finding("live_config_invalid", LOG, su.problem))

        # impossible states (report: morning before trades; broker after the close when the monitor has one)
        bad: list[str] = []
        acct = latest.get("account") or {}
        pos = {s: _num((p or {}).get("qty")) for s, p in (latest.get("positions") or {}).items()}
        sources = [("report", _num(acct.get("cash")), _num(acct.get("buying_power")), _num(acct.get("equity")), pos)]
        if ctx.get("acct") is not None:
            a = ctx["acct"]
            sources.append(("broker", _num(a.cash), _num(a.buying_power), _num(a.equity),
                            {s: _num(p.qty) for s, p in (ctx.get("positions") or {}).items()}))
        for src, cash, bp, eq, ps in sources:
            if cash is not None and cash < -0.005:
                bad.append(f"{src}: cash {cash:,.2f} < 0 (the account borrowed)")
            for s, q in sorted(ps.items()):
                if q is not None and q < -1e-9:
                    bad.append(f"{src}: short position {s} {q:g}")
            if bp is not None and cash is not None and bp > max(cash, 0.0) + max(1.0, 0.01 * (eq or 0.0)):
                bad.append(f"{src}: buying power {bp:,.2f} > cash {cash:,.2f} (margin available: not cash-only)")
        if latest or ctx.get("acct") is not None:
            ev.add("live_impossible_state")
        if bad:
            out.append(Finding("live_impossible_state", HALT_SAFE, "; ".join(bad)[:900],
                               {"report": rep_path, "account": acct}))

        # orders outside the plan
        planned = _planned_ids(rec)
        foreign = []
        for f in (rec.state or {}).get("shadow_fills", []) or []:
            cid = str(f.get("client_order_id") or "")
            if not cid.startswith("L-") or cid not in planned:
                foreign.append(f"fill {cid or '(no id)'} {f.get('symbol')} {f.get('side')} {f.get('qty')} "
                               f"on {f.get('fill_date')}")
        for o in latest.get("orders") or []:
            cid = str(o.get("client_order_id") or "")
            if str(o.get("status", "")).startswith("submitted") and not cid.startswith("L-"):
                foreign.append(f"order {cid or '(no id)'} {o.get('symbol')} submitted without an 'L-' id")
        for o in ctx.get("today_orders") or []:
            cid = str(o.get("client_order_id") or "")
            if cid and not cid.startswith("L-"):
                foreign.append(f"broker order {cid} {o.get('symbol')} is not the bot's")
        if rec.state is not None:
            ev.add("live_order_outside_plan")
        if foreign:
            out.append(Finding("live_order_outside_plan", HALT_SAFE, "; ".join(foreign)[:900],
                               {"orders": foreign[:20]}))

        # hard caps / capital cap
        caps = latest.get("live_caps") or {}
        cap = _num(caps.get("capital_cap")) or su.capital_cap
        hard: list[str] = []
        sent = any(str(o.get("status", "")).startswith("submitted") for o in latest.get("orders") or [])
        post = _num(caps.get("post_trade_holdings"))
        if cap and post is not None and post > cap * CAP_TOL + 0.01:
            hard.append(f"post-trade holdings ${post:,.2f} > capital_cap ${cap:,.2f} × {CAP_TOL}"
                        + (" and orders were SENT" if sent else " (nothing sent)"))
        for c in latest.get("checks") or []:
            if c.get("name") in HARD_CAP_CHECKS and not c.get("ok"):
                hard.append(f"{c['name']}: {c.get('detail')}")
        for g in latest.get("live_gate_refused") or []:
            hard.append(f"per-order gate refused {g.get('client_order_id')}: {g.get('why')}")
        if latest:
            ev |= {"live_hard_cap", "live_capital_cap"}
        if hard:
            tier = HALT_SAFE if (sent and post is not None and cap and post > cap * CAP_TOL) else DEGRADE
            out.append(Finding("live_hard_cap", tier, "; ".join(hard)[:900], {"live_caps": caps, "report": rep_path}))
        held = sum(float((p or {}).get("value") or 0.0) for p in (latest.get("positions") or {}).values()
                   if _num((p or {}).get("value")) is not None)
        if ctx.get("positions"):
            held = sum(float(p.market_value or 0.0) for p in ctx["positions"].values())
        block["holdings_value"] = held
        if cap and held > cap * CAP_TOL and not hard:
            out.append(Finding("live_capital_cap", LOG, f"holdings ${held:,.2f} > capital_cap ${cap:,.2f} × {CAP_TOL} "
                                                        f"from market gains; the next rebalance sizes to the cap",
                               {"report": rep_path}))

        # idle cash and weight drift on the CAPPED book (the paper checks would read cash held above active_cap,
        # which the engine never invests, as drag)
        f3, ev3, hold_m = capped_drift(rec, latest, su.active_cap)
        out += f3
        ev |= ev3
        block["holdings"] = hold_m

        # circuit breaker
        from alpha_bot.execution import circuit_breaker as cb

        trip = cb.read_trip(lay.state_dir)
        cbi = latest.get("circuit_breaker") or {}
        block["breaker"] = {"holding": trip is not None, "status": cbi.get("status"),
                            "since": (trip or {}).get("since"), "reasons": (trip or {}).get("reasons"),
                            "last_recheck": ((trip or {}).get("rechecks") or [None])[-1]}
        ev.add("live_circuit_breaker")
        if trip is not None:
            why = "; ".join(trip.get("reasons") or []) or "unreadable breaker record (holds until reviewed)"
            rc = block["breaker"]["last_recheck"]
            out.append(Finding("live_circuit_breaker", LOG,
                               f"holding new orders since {trip.get('since')}: {why}"
                               + (f"; last re-check {rc.get('day')}: {'; '.join(rc.get('notes') or [])}" if rc else
                                  "; automatic re-check from the next session"),
                               {"trip": {k: trip.get(k) for k in ("since", "reasons", "snapshot")}},
                               ["the engine holds new orders (nothing liquidated) and re-checks every morning; it "
                                "resumes by itself once a second price source explains the numbers"]))

        # deposits / withdrawals the breaker saw (today's run only: fresh evidence)
        fl = cbi.get("flows") if isinstance(cbi.get("flows"), dict) else None
        if str(today) in rec.reports:
            ev.add("live_cash_flow")
            if fl and fl.get("status") == "unreadable":
                out.append(Finding("live_cash_flow", LOG, f"cash flows unreadable ({fl.get('error')}): nothing netted, "
                                                          f"the breaker compared unadjusted (fail closed)",
                                   {"flows": fl}))
            elif fl and fl.get("rows"):
                rows = fl["rows"]
                words = "; ".join(f"{'deposit' if r.get('amount', 0) > 0 else 'withdrawal'} "
                                  f"${abs(float(r.get('amount') or 0)):,.2f} ({r.get('kind')}) dated {r.get('day')}"
                                  for r in rows)
                out.append(Finding("live_cash_flow", LOG, f"{words}: netted out of the circuit breaker's checks and "
                                                          f"the live-vs-simulator comparison", {"flows": fl}))
                block["cash_flows"] = rows

        # live runs refused before the engine (locks / account check)
        ev.add("live_run_refused")
        rl = rec.report_dir / "runs.log"
        refused = []
        if rl.exists():
            for line in rl.read_text(errors="replace").splitlines():
                m = REFUSED_LINE.match(line.strip())
                if m and m["ts"][:10] == str(today):
                    refused.append(f"{m['status']}: {m['detail']}")
        if refused:
            out.append(Finding("live_run_refused", LOG, "; ".join(refused)[:900], {"runs_log": refused[-5:]}))

        # Part G shadow comparison
        rows = ls.sessions_table(rec, cap=su.active_cap)
        summ = ls.summarize(rows, today, clip_streak(rec))
        f2, ev2 = ls.findings(summ)
        out += f2
        if ctx.get("is_session"):
            ev |= ev2
        self.shadow = summ
        block["shadow"] = {k: summ.get(k) for k in ("verdict", "sessions", "start", "through", "live_return",
                                                     "sim_return", "cumulative_gap", "te_annualized", "attribution",
                                                     "residual", "worst_fill", "part_g_day", "in_part_g",
                                                     "fees_model", "fees_measured", "fees_model_measured_sessions",
                                                     "fees_sessions_measured", "flows_unknown", "breaches")}
        block["shadow"]["files"] = f"{(lay.monitor_dir / SHADOW_DIR).relative_to(lay.root)}/"
        block["performance"] = {**live_twr(rec), "spy_return": (latest.get("performance") or {}).get("spy_return")}
        if ctx.get("write"):
            d = lay.monitor_dir / SHADOW_DIR
            for r in rows:
                save_json(d / f"{r['session']}.json", r)
            save_json(d / "summary.json", {**summ, "generated_for": str(today)})
        if not ctx.get("is_session"):          # no fresh evidence on a holiday: count no clean check
            ev &= {"live_config_invalid"}
        self.block = block
        extra_health: dict[str, Any] = {"live": block, "account_label": LABEL}
        if trip is not None:
            extra_health["health"] = "red"     # the account can't trade: red, whatever the alert tier
        return {"findings": out, "evaluated": ev, "drop": REPLACED, "health": extra_health}

    # ------------------------------------------------------------------ weekly
    def weekly(self, health: dict[str, Any], text: str | None) -> str:
        details = _drop_sections(_demote(text or ""), PAPER_ONLY_SECTIONS)
        head = "\n".join(weekly_section(health, self.rec, self.shadow, health.get("day")))
        if not details:
            return head + "\n"
        return head + "\n\n## Technical details (the same checks the paper accounts get)\n\n" + details + "\n"


# the paper digest's return tables read the raw equity log: a deposit would show as a gain (the live section's
# "Compared with ..." paragraphs net deposits instead)
PAPER_ONLY_SECTIONS = ("How did it do?", "Return per unit of risk", "Does real trading match the simulation?")


def _drop_sections(md: str, titles: tuple[str, ...]) -> str:
    out, skip = [], False
    for line in md.splitlines():
        m = re.match(r"^(#{2,6}) (.*)$", line)
        if m:
            skip = m.group(2).strip() in titles
        if not skip:
            out.append(line)
    return "\n".join(out).strip()


def _demote(md: str) -> str:
    out = []
    for line in md.splitlines():
        if line.startswith("# "):
            continue
        out.append(("#" + line) if re.match(r"^#{2,5} ", line) else line)
    return "\n".join(out).strip()


def _pct(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def weekly_section(health: dict[str, Any], rec: PaperRecords | None, shadow: dict[str, Any],
                   day: str | None) -> list[str]:
    """The live account's weekly page in plain English (what it held, did, vs SPY, vs its model, problems)."""
    blk = health.get("live") or {}
    today = date.fromisoformat(day) if day else datetime.now(NY).date()
    ws = week_start(today)
    L = [f"# {LABEL}: week of {ws}", ""]
    word = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(health.get("health"), "⚪")
    L += [f"{word} This is the real-money account (`{blk.get('strategy')}`, cap "
          f"${(blk.get('capital_cap') or 0):,.0f}). Its trades copy the paper account `{blk.get('paper_slot')}`.", ""]
    latest = (rec.latest_report(today) if rec else None) or {}
    L += ["## What it held", ""]
    pos = latest.get("positions") or {}
    acct = latest.get("account") or {}
    if pos or acct:
        for s, p in sorted(pos.items(), key=lambda kv: -float((kv[1] or {}).get("value") or 0)):
            L.append(f"- {s}: ${float(p.get('value') or 0):,.2f} ({float(p.get('weight') or 0):.1%})")
        if _num(acct.get("cash")) is not None:
            L.append(f"- cash: ${float(acct['cash']):,.2f}")
        L += ["", f"_As of the morning of {latest.get('fill_date')}, before that day's trades._", ""]
    else:
        L += ["No report yet.", ""]
    L += ["## What it did this week", ""]
    fills = [f for f in ((rec.state or {}).get("shadow_fills") or [] if rec else [])
             if str(ws) <= str(f.get("fill_date")) <= str(today)]
    if fills:
        for f in fills:
            d = date.fromisoformat(str(f["fill_date"]))
            L.append(f"- {d:%a %b %d}: {'bought' if f.get('side') == 'buy' else 'sold'} {float(f['qty']):g} "
                     f"{f['symbol']} at ${float(f['fill_price']):,.2f}")
        L.append("")
    else:
        L += ["No trades recorded this week (a day's fills are recorded the next morning).", ""]
    perf = blk.get("performance") or {}
    L += ["## Compared with simply holding the S&P 500", ""]
    if perf.get("return") is not None:
        L.append(f"Since {perf.get('start')} (through {perf.get('through')}) the account made "
                 f"{_pct(perf['return'])} after all costs; deposits and withdrawals don't count as gains. Holding the "
                 f"S&P 500 over the same days: {_pct(perf.get('spy_return'))}.")
    else:
        L.append("Not enough history yet (it needs two recorded closes).")
    L += ["", "## Compared with its own model (the simulator)", ""]
    v = shadow.get("verdict")
    if shadow.get("sessions"):
        words = {"pass": "on track: within every limit", "investigate": "outside a limit the bot investigates before "
                 "the next rebalance (trading continues)", "fail": "too far from the model: new orders are paused "
                 "until the cause is found and fixed"}[v]
        L.append(f"Over {shadow['sessions']} trading days the real account returned {_pct(shadow.get('live_return'))} "
                 f"and the simulator, making the same decisions, {_pct(shadow.get('sim_return'))}: a difference of "
                 f"{_pct(shadow.get('cumulative_gap'))} (allowed ±{ls.GAP_INVESTIGATE:.2%}). Verdict: {words}.")
        L.append(f"Where the difference came from: {ls.plain_attribution(shadow.get('attribution') or {})}.")
        if shadow.get("in_part_g"):
            L.append(f"_This is day {shadow.get('part_g_day')} of the first {ls.PART_G_DAYS} days, when every day is "
                     "compared closely (docs/GO_LIVE.md Part G)._")
    else:
        L.append("No complete trading day to compare yet.")
    L += ["", "## Problems and what the bot did", ""]
    probs = [a for a in health.get("open_alerts_detail") or []]
    if not probs:
        L.append("None this week.")
    for a in probs:
        did = TIER_WORDS.get(a.get("tier"), "")
        if a.get("id") == "live_circuit_breaker":
            did = ("The circuit breaker paused new orders (nothing was sold). It re-checks every morning and resumes "
                   "by itself once a second price source explains the numbers")
        L.append(f"- **{a.get('title') or a.get('id')}** (since {a.get('first_seen')}): {a.get('detail')}. "
                 f"What the bot did: {did}.")
    L.append("")
    return L


# ====================================================================== combined page
def combined_block(repo: Path | str, live_root: Path | str, today: date) -> dict[str, Any]:
    """The live account's entry for the combined health.json / weekly page (monitor/combined.py)."""
    su = live_setup(repo, today)
    if not su.configured:
        return {"configured": False, "label": LABEL, "health": HEALTH[OK], "tier": OK,
                "note": "no live account configured (config/live.json absent): paper only"}
    lay = Layout(Path(live_root), LIVE)
    try:
        h = json.loads(lay.health_path.read_text()) if lay.health_path.exists() else None
    except ValueError:
        h = None
    out: dict[str, Any] = {"configured": True, "label": LABEL, "strategy": su.strategy,
                           "health_file": str(lay.health_path)}
    if h is None or h.get("day") != str(today):
        tier = LOG if h is None else max(LOG, h.get("tier") or OK, key=RANK.get)
        return {**out, "tier": tier, "health": "red" if (h or {}).get("health") == "red" else HEALTH[tier],
                "open_alerts": ["monitor_missing", *((h or {}).get("open_alerts") or [])],
                "note": f"no live monitor result for {today}" + (f" (last {h.get('day')})" if h else "")}
    return {**out, "tier": h.get("tier"), "health": h.get("health"), "open_alerts": h.get("open_alerts") or [],
            "open_alerts_detail": h.get("open_alerts_detail") or [], "flags": h.get("flags"),
            "not_traded_recent": h.get("not_traded_recent") or [], "live": h.get("live")}


def weekly_block(live_root: Path | str, today: date, blk: dict[str, Any]) -> list[str]:
    """The live section of the combined weekly page."""
    if not blk.get("configured"):
        return ["_No real-money account is configured yet: every account on this page is paper._", ""]
    L = [f"## {LABEL}", ""]
    if blk.get("note"):
        L += [f"(The live monitor's result is missing: {blk['note']}.)", ""]
    p = Layout(Path(live_root), LIVE).weekly_dir / f"{today}.md"
    if p.exists():
        L += [_demote(p.read_text()), ""]
    else:
        L += ["(The live account's weekly section wasn't produced today; its monitor may not have run.)", ""]
    return L


# ====================================================================== run + CLI
def run_live_monitor(repo: Path | str, root: Path | str, *, today: date | None = None, now: datetime | None = None,
                     weekly: str = "auto", write: bool = True, broker=None, data=None) -> dict[str, Any]:
    """One live monitor run. {"status": "not_configured"} and nothing else when no live account exists."""
    from alpha_bot.monitor.run import MonitorConfig, run_monitor

    today = today or (now.astimezone(NY).date() if now else datetime.now(NY).date())
    su = live_setup(repo, today)
    if not su.configured:
        return {"status": "not_configured", "detail": "no live account configured (config/live.json absent): the "
                                                      "live monitor does nothing"}
    cfg = MonitorConfig(root=Path(root), strategy=su.strategy or "unknown", slot=LIVE, role="live", today=today,
                        now=now, weekly=weekly, write=write, crosscheck=False, bar_guard=False)
    out = run_monitor(cfg, broker, data, extra=LiveChecks(su))
    return {"status": "ran", **out}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="checkout of the live-reports branch")
    p.add_argument("--repo", default=".", help="code checkout holding config/live.json")
    p.add_argument("--today", default=None)
    p.add_argument("--weekly", default="auto", choices=["auto", "force", "off"])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    out = run_live_monitor(a.repo, a.root, today=date.fromisoformat(a.today) if a.today else None,
                           weekly=a.weekly, write=not a.dry_run)
    if out["status"] == "not_configured":
        print(f"[monitor] live: {out['detail']}")
        return 0
    h = out["health"]
    print(f"[monitor] {h['day']} LIVE {h['strategy']}: health={h['health']} tier={h['tier']} open={h['open_alerts']}"
          f" shadow={((h.get('live') or {}).get('shadow') or {}).get('verdict')}")
    for f in out["findings"]:
        print(f"[monitor]   {f.tier:9s} {f.check}: {f.detail}")
    if a.dry_run and out["weekly"]:
        print("\n" + out["weekly"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
