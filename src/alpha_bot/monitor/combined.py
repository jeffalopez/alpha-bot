"""Combined health and weekly digest over every paper slot and the virtual forward tests.

    python -m alpha_bot.monitor.combined --root <paper-reports> [--today YYYY-MM-DD] [--weekly auto|force|off]

Runs after the per-slot monitors (``python -m alpha_bot.monitor --slot NAME``, which write
``health/<slot>.json``, ``alerts/<slot>/`` and on Fridays ``reports/weekly/<slot>/<day>.md``) and the
virtual runner (``reports/virtual/leaderboard.json``). It writes:

- ``health.json``: the worst tier over all slots, each slot's health, every open alert tagged with
  its slot, and a leaderboard of paper slots + virtual strategies. A slot whose monitor didn't
  report today counts as yellow (``monitor_missing``), except a slot that has never run and has no
  ``since`` date yet (or one in the future): it is "not started" and counts as green. This is what
  the maintenance agent reads.
- ``reports/weekly/YYYY-MM-DD.md`` (Fridays, or ``--weekly force``): one page for Claude's weekly
  review: which strategy is doing best and what that means, then each account's own digest and
  the virtual leaderboard.

``health.json`` also carries ``budget``: the GitHub Actions minute budget (src/alpha_bot/ops/budget.py's
summary in ``ops/budget.json``: tier, used / projected / reserve, odds of reaching the 2,000-minute cap,
budget-skipped jobs, optional jobs dispatched), and the weekly page says it in plain English.

The day-trade lab slots (role ``daylab``: slot4, slot7; execution/daylab.py) are summarised from their own
``health/<slot>.json`` (written by ``python -m alpha_bot.execution.daylab monitor --slot <slot>``). They are
learning tracks: they never enter the leaderboard, and each weekly section is "Day-trade lab (paper account
N, learning track)". If a lab's keys aren't configured its health says ``not_configured`` and it counts as
green; a lab with no health file before its ``since`` date is "not started" (green).

**Control slot** (role ``control``: slot9, buy-and-hold SPY on paper). Every paper slot's row gets
``vs_control`` = its return minus the control's return over the dates both equity logs share, which takes out
what every paper book has in common (the market, Alpaca's paper fill model, no dividends on paper). The
control's own ``control`` block compares it with SPY's split-adjusted price return and SPY's official total
return over the same sessions: the first gap is paper-execution noise (fills, collar, cash buffer), the
second adds the dividends paper accounts never receive.

**Expected ranges** (monitor/bands.py, config/expected_bands.json): ``health.json`` ``bands`` places each slot's
trailing-window return, return minus SPY, worst drop, volatility, turnover and invested share in its pre-2023
backtest band (percentile); outside 5-95 is a LOG-tier note in ``bands.notes`` that changes no tier. The weekly
page says it in plain English ("slot5 is at the 30th percentile of what we expected: normal").

**Release in use** (``release``; ops/release.py): every trading job writes which commit it ran to
``release/used/<job>.json`` on paper-reports. ``release`` lists them (last ``RELEASE_FRESH_DAYS`` days), the
commit(s) in use, and LOG-tier alerts (``release:<id>`` in ``open_alerts``; they change no tier): a job that ran
untested main (``no_green_release``), a missing or hand-moved tag, or ``release_stuck`` (the release in use is
older than 3 days while main has moved on). Same day (review M4): ``release_hold`` while a rollback hold is on
(from the tag each job just fetched) and ``release_failed`` when the newest ``release.yml`` run in the minute-budget
cache (``ops/budget.json``, refreshed by this job just before) did not pass; ``release.last_run`` has that run.

**Paper adjustments** (monitor/paper_adjust.py; ``--paper-adjust`` or ``ALPHA_BOT_PAPER_ADJUST=1``, set in monitor.yml):
before the summary, every
slot (control and labs included) gets ``reports/paper_adjust/<slot>.json``: cash dividends the paper broker never
pays, live regulatory fees it never charges, splits it never applies, auction orders it expired. Each slot entry
carries ``paper_adjustments`` (totals + a plain line); ``performance.adjusted_return`` and every ``vs_control`` use
the adjusted equity of BOTH sides when both ledgers exist (else raw vs raw), and the control block adds the
adjusted control vs SPY's total return. Raw broker equity is never changed and stays in ``performance.return``.

**slot5 fund-closure watch** (``fund_watch``; scripts/fund_closure_watch.py, run Fridays by monitor.yml's combined
job into ``reports/fund_watch/<day>.json`` = {day, exit_code, result}): the newest record of the last
``FUND_WATCH_FRESH_DAYS`` days. Exit 1 (filings to READ) gives the LOG-tier alert ``fund_watch:fund_watch_hits``,
exit 2 or any other failure (query failed, timeout, crash) ``fund_watch:fund_watch_failed``; neither changes a tier.
A hit is a filing to read, not a closure (prospectuses carry generic "may liquidate" text).

It only reads and summarizes: no broker calls, no flags, no trading decisions.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.monitor import bands as expected_bands
from alpha_bot.monitor import paper_adjust
from alpha_bot.monitor.digest import HEALTH_WORDS
from alpha_bot.monitor.records import Layout, load_records
from alpha_bot.monitor.tiers import HEALTH, LOG, OK, RANK, save_json
from alpha_bot.ops import budget as ops_budget

NY = ZoneInfo("America/New_York")
# Words follow the 2026-11 literature audits (docs/GO_LIVE.md → "How each book is judged"): the role *keys* stay
# (they are identifiers in config, reports and tests); only what a reader sees says what the evidence supports.
ROLE_WORDS = {"champion": "drawdown-control book B1 (main paper account; judged on drawdowns vs SPY, not Sharpe)",
              "challenger_a": "challenger A (paper account 2)",
              "challenger_b": "challenger B (paper account 3)",
              "daylab": "day-trade lab ({acct}, learning track)",
              "growth": "growth (core x 20% vol via leveraged ETFs, paper account 5; evidence grade C, "
                        "backtest-only until its own forward record)",
              "challenger_core": "core portfolio shadow test ({acct})",
              "control": "control: buy-and-hold SPY ({acct}, measures paper-execution noise)",
              "flagship": "flagship SB-3 superbot_growth ({acct}; core + gold + small-cap value at 20% vol via "
                          "leveraged ETFs; learning record, not in the forward exam)",
              "learning_stmom": "learning test only: short-term momentum stocks ({acct}; never promoted on its "
                                "paper record)",
              "learning_largecap": "learning test: quality large caps ({acct})",
              "learning_smallmid": "learning test: small/mid caps ({acct})"}
CONTROL_ROLE = "control"
# Printed under every day-lab section (intraday/alt-data audit 2026-11, follow-ups 1 and 3).
LAB_NOTE = ("_Measurement only: every lab sleeve grades C as an edge (the overnight drift is about 0 since 2021), so "
            "lab P&L is not evidence. Weekly = execution quality only; rules change at most once a lab quarter, "
            "through a committed pre-registration._")
RELEASE_WORKFLOW = "release"          # release.yml `name:` (the runs-list `name` field in ops/budget.json)
RELEASE_FRESH_DAYS = 3            # release/used/<job>.json older than this is a job that no longer runs
FUND_WATCH_DIR = "reports/fund_watch"
FUND_WATCH_FRESH_DAYS = 10        # a weekly (Friday) record; older = the watch stopped running (no alert from it)
SHORT_HISTORY_DAYS = 126         # ~6 months: below this, rankings are mostly luck


def _read(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text()) if p.exists() else None
    except ValueError:
        return None


def account_word(slot: str) -> str:
    n = "".join(ch for ch in slot if ch.isdigit())
    return f"paper account {n}" if n else slot


def role_words(role: str, slot: str) -> str:
    return ROLE_WORDS.get(role, role).format(acct=account_word(slot))


def _pct(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def lab_summary(root: Path, slot, today: date) -> dict[str, Any]:
    lay = Layout(root, slot.name)
    h = _read(lay.health_path)
    out = {"slot": slot.name, "role": slot.role, "strategy": slot.strategy, "account": slot.account,
           "health_file": str(lay.health_path.relative_to(root)), "performance": {}, "lab": True}
    if h is None and (slot.since is None or slot.since > today):
        return out | {"health": HEALTH[OK], "tier": OK, "open_alerts": [], "not_started": True,
                      "note": "not started: no lab monitor result yet and its `since` date is in the future"}
    if h is None or h.get("day") != str(today):
        return out | {"health": HEALTH[LOG], "tier": LOG, "monitor_missing": True, "open_alerts": ["monitor_missing"],
                      "note": f"no lab monitor result for {today}" + (f" (last {h.get('day')})" if h else "")}
    note = (f"not set up yet (no {account_word(slot.name)} keys)" if h.get("status") == "not_configured"
            else None)
    return out | {"health": h.get("health"), "tier": h.get("tier"), "open_alerts": list(h.get("open_alerts", [])),
                  "open_alerts_detail": h.get("open_alerts_detail", []), "status": h.get("status"),
                  "lab_summary": h.get("lab"), **({"note": note} if note else {})}


def slot_summary(root: Path, slot, today: date) -> dict[str, Any]:
    if slot.role == "daylab":
        return lab_summary(root, slot, today)
    lay = Layout(root, slot.name)
    h = _read(lay.health_path)
    rec = load_records(root, slot.strategy, slot.name)
    rep = rec.latest_report() or {}
    perf = rep.get("performance") or {}
    eq = pd.Series({pd.Timestamp(k): v for k, v in ((rec.state or {}).get("equity_log") or {}).items()},
                   dtype=float).sort_index()
    mdd = float((eq / eq.cummax() - 1).min()) if len(eq) >= 2 else None
    days = max(len(eq) - 1, 0)
    out = {"slot": slot.name, "role": slot.role, "strategy": slot.strategy, "account": slot.account,
           "health": None, "tier": None, "open_alerts": [], "flags": None, "last_successful_run": None,
           "health_file": str(lay.health_path.relative_to(root)),
           "performance": {"start": perf.get("start_session"), "days": days, "return": perf.get("paper_return"),
                           "spy_return": perf.get("spy_return"), "spy_total_return": perf.get("spy_total_return"),
                           "max_drawdown": mdd, "as_of": rep.get("fill_date")}}
    if h is None and not rec.state and (slot.since is None or slot.since > today):
        # configured but not started (e.g. slot5 before its paper keys exist): nothing to monitor yet
        out.update(health=HEALTH[OK], tier=OK, not_started=True,
                   note="not started: no paper keys or no first session yet (set `since` when it starts)")
        return out
    if h is None or h.get("day") != str(today):
        out.update(health=HEALTH[LOG], tier=LOG, monitor_missing=True,
                   open_alerts=["monitor_missing"],
                   note=f"no monitor result for {today}" + (f" (last {h.get('day')})" if h else ""))
        if h:
            out["open_alerts"] += list(h.get("open_alerts", []))
            out["tier"] = h["tier"] if RANK.get(h.get("tier"), 0) > RANK[LOG] else LOG
            out["health"] = HEALTH[out["tier"]]
        return out
    out.update(health=h.get("health"), tier=h.get("tier"), open_alerts=list(h.get("open_alerts", [])),
               open_alerts_detail=h.get("open_alerts_detail", []), flags=h.get("flags"),
               last_successful_run=h.get("last_successful_run"), tracking=h.get("tracking"))
    if h.get("execution"):                  # execution telemetry (execution/telemetry.py)
        out["execution"] = {k: (h["execution"] or {}).get(k) for k in ("line", "line_day", "all", "pending")}
    return out


def attach_adjustments(root: Path, out: dict[str, Any]) -> None:
    """The slot's paper-adjustment summary (reports/paper_adjust/<slot>.json), if it has one."""
    try:
        adj = paper_adjust.summary(_read(paper_adjust.ledger_path(root, out["slot"])))
    except Exception:  # noqa: BLE001 - a broken ledger never costs the summary
        adj = None
    if adj:
        out["paper_adjustments"] = adj
        p = out.get("performance")
        if isinstance(p, dict) and adj.get("adjusted_return") is not None:
            # the ledger's adjustment (adjusted − raw over its own window) on top of the report's return, so the
            # window stays the report's, the one its SPY price and total returns cover
            delta = adj["adjusted_return"] - (adj.get("raw_return") or 0.0)
            p["adjusted_return"] = (p["return"] + delta) if p.get("return") is not None else adj["adjusted_return"]


def equity_series(root: Path, slot) -> pd.Series:
    """The slot's daily paper equity log (state/<slot>/<strategy>.json `equity_log`)."""
    rec = load_records(root, slot.strategy, slot.name)
    return pd.Series({pd.Timestamp(k): v for k, v in ((rec.state or {}).get("equity_log") or {}).items()},
                     dtype=float).sort_index()


def measured_equity(root: Path, slot) -> tuple[pd.Series | None, bool]:
    """(equity, adjusted?): the slot's paper-adjusted equity (monitor/paper_adjust.py ledger) when it has one, else
    (None, False). Comparisons between slots must use the same kind on both sides (`pair`)."""
    try:
        adj = paper_adjust.adjusted_series(root, slot.name)
    except Exception:  # noqa: BLE001 - fall back to the broker's own figure
        adj = None
    return (adj, True) if adj is not None and len(adj) else (None, False)


def pair(root: Path, slot, ctrl) -> tuple[pd.Series, pd.Series, bool]:
    """A slot's and the control's equity on the same basis: both adjusted if both ledgers exist, else both raw."""
    a, a_adj = measured_equity(root, slot)
    c, c_adj = measured_equity(root, ctrl)
    if a_adj and c_adj:
        return a, c, True
    return equity_series(root, slot), equity_series(root, ctrl), False


def vs_control(eq: pd.Series, ctrl: pd.Series) -> dict[str, Any]:
    """Return minus the control's return over the dates both equity logs share."""
    both = pd.concat([eq.rename("a"), ctrl.rename("c")], axis=1, sort=True).dropna()
    if len(both) < 2:
        return {"vs_control": None, "vs_control_days": max(len(both) - 1, 0)}
    a = both["a"].iloc[-1] / both["a"].iloc[0] - 1
    c = both["c"].iloc[-1] / both["c"].iloc[0] - 1
    return {"vs_control": float(a - c), "vs_control_days": len(both) - 1,
            "vs_control_since": str(both.index[0].date())}


def control_tracking(s: dict) -> dict[str, Any]:
    """The control's paper return vs SPY's price return and SPY's official total return (same sessions)."""
    p = s["performance"]
    r, px, tr = p.get("return"), p.get("spy_return"), p.get("spy_total_return")
    ar = p.get("adjusted_return")
    return {"slot": s["slot"], "start": p.get("start"), "days": p.get("days"), "paper_return": r,
            "spy_price_return": px, "spy_total_return": tr,
            "noise_vs_price": r - px if r is not None and px is not None else None,
            "gap_vs_total_return": r - tr if r is not None and tr is not None else None,
            "dividends_missed": tr - px if tr is not None and px is not None else None,
            # paper_adjust: the control with the dividends paper didn't pay and the fees it didn't charge, vs SPY's
            # total return: the like-for-like paper-execution noise (what's left is fills, collar, cash buffer)
            "adjusted_return": ar,
            "adjusted_gap_vs_total_return": ar - tr if ar is not None and tr is not None else None}


def leaderboard(slots: list[dict], virtual: dict | None) -> list[dict]:
    rows = []
    for s in slots:
        p = s["performance"]
        if p.get("return") is None:
            continue
        ex = p["return"] - p["spy_return"] if p.get("spy_return") is not None else None
        rows.append({"name": s["strategy"], "where": f"paper {s['slot']} ({s['role']})", "kind": "paper",
                     "start": p.get("start"), "days": p.get("days"), "return": p["return"],
                     "spy_return": p.get("spy_return"), "excess_vs_spy": ex, "max_drawdown": p.get("max_drawdown"),
                     "vs_control": p.get("vs_control")})
    for r in (virtual or {}).get("rows", []):
        if r.get("error") or r.get("return") is None or r.get("kind") == "benchmark":   # FWD-0 funds: not ranked
            continue
        rows.append({"name": r["name"], "where": "virtual (simulated, no account)", "kind": "virtual",
                     "start": r.get("start"), "days": r.get("days"), "return": r["return"],
                     "spy_return": r.get("spy_return"), "excess_vs_spy": r.get("excess_vs_spy"),
                     "max_drawdown": r.get("max_drawdown"), "vs_control": None})
    return sorted(rows, key=lambda x: -(x["excess_vs_spy"] if x["excess_vs_spy"] is not None else -1e9))


def budget_block(root: Path) -> dict[str, Any] | None:
    """The minute-budget summary for health.json (None before the first refresh)."""
    cache = ops_budget.load_local(root)
    s = (cache or {}).get("summary")
    if not s:
        return None
    disp = ops_budget.read_dispatched(root, s["month"])
    odds = s.get("odds") or {}
    return {"usage": f"{s['used']:,.0f} of {s['cap']:,.0f} ({100.0 * s['used'] / s['cap']:.0f}%)",
            "month": s["month"], "as_of": s["as_of"], "tier": s["tier"], "tier_reason": s.get("tier_reason"),
            "override": s.get("override"), "used": s["used"], "cap": s["cap"],
            "projected": s["projected"].get("full"), "projected_essential": s["projected"].get("essential"),
            "reserve": s.get("reserve"), "headroom": s.get("headroom"), "p_cap": odds.get("p_cap"),
            "skipped_jobs": s.get("skipped_jobs") or [], "optional_dispatched": disp,
            "warnings": s.get("warnings") or [], "words": ops_budget.plain_english(s, disp)}


def last_release_run(root: Path) -> dict[str, Any] | None:
    """The newest completed ``release.yml`` run in the minute-budget cache (ops/budget.json, refreshed by this
    same job just before): no API call of its own. None before the first refresh or when no release run is
    cached; ``conclusion`` None for runs cached before the budget recorded outcomes."""
    runs = [(rid, r) for rid, r in ((ops_budget.load_local(root) or {}).get("runs") or {}).items()
            if r.get("wf") == RELEASE_WORKFLOW]
    if not runs:
        return None
    rid, r = max(runs, key=lambda x: (str(x[1].get("c") or ""), x[0]))
    return {"run_id": rid, "created": r.get("c"), "event": r.get("ev"), "conclusion": r.get("k"),
            "failed_jobs": r.get("fj") or []}


def release_block(root: Path, now: datetime | None = None) -> dict[str, Any] | None:
    """Which verified release each trading job ran (release/used/*.json), the newest release.yml run, and the
    release alerts (LOG tier; release_failed when that run did not pass)."""
    d = root / "release" / "used"
    run = last_release_run(root)
    run_alerts = []
    if run and run["conclusion"] in ops_budget.FAILED_CONCLUSIONS:
        failed = ", ".join(run["failed_jobs"]) or run["conclusion"]
        run_alerts.append({"id": "release_failed", "tier": LOG, "jobs": [], "detail": (
            f"the latest release check (release.yml run {run['run_id']}, {run['event']}, {run['created']}) did "
            f"not pass ({failed}): nothing new was promoted, trading stays on the last verified release")})
    if not d.is_dir():
        return {"jobs": {}, "in_use": [], "latest": None, "last_run": run, "alerts": run_alerts} if run else None
    now = now or datetime.now(NY)
    jobs, alerts = {}, {}
    for p in sorted(d.glob("*.json")):
        r = _read(p)
        if not isinstance(r, dict) or not r.get("at"):
            continue
        try:
            at = datetime.fromisoformat(str(r["at"]))
        except ValueError:
            continue
        if (now - at).total_seconds() > RELEASE_FRESH_DAYS * 86400:
            continue
        rec = r.get("record") or {}
        jobs[p.stem] = {"at": r["at"], "sha": r.get("sha"), "ref": r.get("ref"), "source": r.get("source"),
                        "record": rec.get("name"), "released_at": rec.get("at"), "age_days": r.get("age_days"),
                        "alerts": [a.get("id") for a in r.get("alerts") or []]}
        for a in r.get("alerts") or []:
            alerts.setdefault(a.get("id"), {"id": a.get("id"), "tier": LOG, "detail": a.get("detail"), "jobs": []})
            alerts[a.get("id")]["jobs"].append(p.stem)
    if not jobs:
        return {"jobs": {}, "in_use": [], "latest": None, "last_run": run, "alerts": run_alerts} if run else None
    shas = sorted({j["sha"] or j["ref"] or "?" for j in jobs.values()})
    newest = max(jobs.values(), key=lambda j: j["at"])
    return {"jobs": jobs, "in_use": shas, "latest": {k: newest[k] for k in ("sha", "source", "record", "released_at",
                                                                            "age_days")},
            "last_run": run, "alerts": sorted([*alerts.values(), *run_alerts], key=lambda a: a["id"])}


def fund_watch_block(root: Path, today: date) -> dict[str, Any] | None:
    """The newest slot5 fund-closure watch record (reports/fund_watch/<day>.json) and its LOG-tier alerts."""
    d = root / FUND_WATCH_DIR
    best = None
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            day = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if 0 <= (today - day).days <= FUND_WATCH_FRESH_DAYS:
            best = (day, p)
    if best is None:
        return None
    day, p = best
    r = _read(p) or {}
    res = r.get("result") if isinstance(r.get("result"), dict) else {}
    rc = r.get("exit_code")
    hits = [h for h in res.get("hits") or [] if isinstance(h, dict)]
    errors = [str(e) for e in res.get("errors") or []]
    out: dict[str, Any] = {"day": str(day), "exit_code": rc, "hits": len(hits), "errors": errors, "alerts": []}
    if rc == 1:
        out["alerts"].append({"id": "fund_watch_hits", "tier": LOG, "detail": (
            f"slot5 fund-closure watch {day}: {len(hits)} filing(s) to READ (only a board-approved closure "
            "supplement matters): " + "; ".join(f"{h.get('fund')} {h.get('form')} {h.get('file_date')} {h.get('url')}"
                                                for h in hits[:5]))})
    elif rc != 0:
        why = "; ".join(errors[:3]) or f"exit code {rc} (timeout or crash: no result)"
        out["alerts"].append({"id": "fund_watch_failed", "tier": LOG,
                              "detail": f"slot5 fund-closure watch {day} incomplete: {why}"})
    return out


def build_health(root: Path, cfg, today: date) -> dict[str, Any]:
    slots = [slot_summary(root, s, today) for s in cfg.slots.values()]
    ctrl = next((s for s in cfg.slots.values() if s.role == CONTROL_ROLE), None)
    control = None
    for s in slots:
        attach_adjustments(root, s)
    if ctrl is not None:
        ceq = equity_series(root, ctrl)
        for s, slot in zip(slots, cfg.slots.values(), strict=True):
            if s.get("lab"):
                continue
            if slot is ctrl:
                s["performance"].update({"vs_control": 0.0 if len(ceq) >= 2 else None})
                control = control_tracking(s)
            else:
                a, c, adj = pair(root, slot, ctrl)
                s["performance"].update(vs_control(a, c), vs_control_basis="adjusted" if adj else "raw")
    tier = OK
    for s in slots:
        if RANK.get(s["tier"] or OK, 0) > RANK[tier]:
            tier = s["tier"]
    virtual = _read(root / "reports" / "virtual" / "leaderboard.json")
    detail = []
    for s in slots:
        for a in s.get("open_alerts_detail", []) or []:
            detail.append({**a, "slot": s["slot"], "strategy": s["strategy"]})
    release = release_block(root)
    rel_alerts = [f"release:{a['id']}" for a in (release or {}).get("alerts", [])]
    try:                                 # an early warning only: a bad record must never break health.json
        fund_watch = fund_watch_block(root, today)
    except Exception as e:  # noqa: BLE001
        fund_watch = {"error": f"{type(e).__name__}: {e}"[:200], "alerts": []}
    rel_alerts += [f"fund_watch:{a['id']}" for a in (fund_watch or {}).get("alerts", [])]
    return {"generated_at": datetime.now(NY).isoformat(timespec="seconds"), "day": str(today),
            "health": HEALTH[tier], "tier": tier, "layout": "slots",
            "slots": {s["slot"]: s for s in slots},
            "open_alerts": sorted(f"{s['slot']}:{a}" for s in slots for a in s["open_alerts"]) + rel_alerts,
            "open_alerts_detail": detail, "control": control,
            "virtual": {"through": (virtual or {}).get("through"), "start": (virtual or {}).get("start"),
                        "rows": (virtual or {}).get("rows", []), "skipped": (virtual or {}).get("skipped", {}),
                        "financing_gap": (virtual or {}).get("financing_gap")},
            "leaderboard": leaderboard(slots, virtual), "budget": budget_block(root), "release": release,
            "fund_watch": fund_watch}


def bands_block(root: Path, cfg, health: dict) -> dict[str, Any]:
    """Expected-range placements (never raises: a broken band file must not stop the monitor)."""
    try:
        return expected_bands.assess(root, cfg, health)
    except Exception as e:  # noqa: BLE001
        return {"available": False, "error": f"{type(e).__name__}: {e}", "slots": {}, "notes": []}


def _demote(md: str) -> str:
    """Drop the H1 and push every other heading down one level (for embedding)."""
    out = []
    for line in md.splitlines():
        if line.startswith("# "):
            continue
        out.append(("#" + line) if re.match(r"^#{2,5} ", line) else line)
    return "\n".join(out).strip()


def what_it_means(rows: list[dict]) -> list[str]:
    if not rows:
        return ["No strategy has a full trading day yet, so there is nothing to rank."]
    best = rows[0]
    days = best.get("days") or 0
    ex = best.get("excess_vs_spy")
    L = [f"**Doing best so far: `{best['name']}`** ({best['where']}): {_pct(best['return'])} since "
         f"{best['start']}, while the S&P 500 (SPY) did {_pct(best.get('spy_return'))} over the same days "
         f"({_pct(ex)} {'ahead' if (ex or 0) >= 0 else 'behind'})."]
    if days < SHORT_HISTORY_DAYS:
        L.append(f"What that means: very little yet. {days} trading days is far too short to tell skill from luck; "
                 "rankings this early mostly reflect how much each strategy happened to own stocks while markets "
                 "moved. A fair verdict needs at least 6-12 months and, above all, a market drop: these strategies "
                 "are built to fall less than the S&P 500 in bad markets, not to beat it every week.")
    else:
        L.append("What that means: after six months or more, a lead like this starts to say something, but the main "
                 "test is still how each one behaved during market drops (see 'Worst drop').")
    L.append("Nothing switches automatically: B1 keeps the main account unless a challenger beats it over a "
             "full evaluation period, and any change is documented first.")
    return L


def render_weekly(root: Path, cfg, health: dict, today: date) -> str:
    rows = health["leaderboard"]
    L = [f"# Weekly bot report {today}", "", f"**Overall health:** {HEALTH_WORDS[health['health']]}", ""]
    for s in health["slots"].values():
        word = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(s["health"], "⚪")
        L.append(f"- {word} {role_words(s['role'], s['slot'])}: `{s['strategy']}`"
                 + (f" ({s['note']})" if s.get("note") else ""))
    L += ["", "## Which strategy is doing best?", ""]
    L += what_it_means(rows)
    if rows:
        L += ["", "| # | Strategy | Where | Since | Return | S&P 500 same days | vs S&P 500 | vs control | "
                  "Worst drop |",
              "|---:|---|---|---|---:|---:|---:|---:|---:|"]
        for i, r in enumerate(rows, 1):
            L.append(f"| {i} | `{r['name']}` | {r['where']} | {r['start']} | {_pct(r['return'])} | "
                     f"{_pct(r.get('spy_return'))} | {_pct(r.get('excess_vs_spy'))} | {_pct(r.get('vs_control'))} | "
                     f"{_pct(r.get('max_drawdown'))} |")
        L += ["", "_Paper accounts use real broker fills (no dividends paid in paper; SPY is price-only there). "
                  "\"vs control\" = the account's return minus the buy-and-hold SPY control account's return over "
                  "the same days, so both carry the same paper fills and missing dividends (n/a for virtual "
                  "strategies). Virtual strategies are simulated at the next day's opening price with costs, "
                  "dividends included, SPY on the same basis._"]
    L += [""] + render_control(health.get("control"))
    L += render_adjustments(health)
    L += expected_bands.render(health.get("bands"))
    L.append("")
    for s in health["slots"].values():
        w = role_words(s["role"], s["slot"])
        L += [f"## Day-trade lab ({account_word(s['slot'])}, learning track)" if s.get("lab")
              else f"## {w[:1].upper() + w[1:]}: `{s['strategy']}`", ""]
        if s.get("lab"):
            L += [LAB_NOTE, ""]
        p = Layout(root, s["slot"]).weekly_dir / f"{today}.md"
        if p.exists():
            L += [_demote(p.read_text()), ""]
        else:
            L += ["(This account's weekly section wasn't produced today; its monitor may not have run.)", ""]
    v = health.get("virtual") or {}
    L += ["## Virtual forward tests", "",
          "Strategies we're watching on live prices without giving them an account. Started "
          f"{v.get('start') or 'n/a'}, data through {v.get('through') or 'n/a'}.", ""]
    vr = [r for r in v.get("rows", []) if r.get("kind") != "benchmark"]
    if vr:
        L += ["| Strategy | Days | Return | S&P 500 | vs S&P 500 | Worst drop |", "|---|---:|---:|---:|---:|---:|"]
        for r in vr:
            if r.get("error"):
                L.append(f"| `{r['name']}` | | error (retries next run) | | | |")
                continue
            L.append(f"| `{r['name']}` | {r.get('days') or 0} | {_pct(r.get('return'))} | "
                     f"{_pct(r.get('spy_return'))} | {_pct(r.get('excess_vs_spy'))} | {_pct(r.get('max_drawdown'))} |")
    else:
        L.append("(no virtual results yet)")
    if v.get("skipped"):
        L += ["", "Not running yet: " + "; ".join(f"`{k}` ({w})" for k, w in sorted(v["skipped"].items())) + "."]
    L += render_fwd0(v)
    L += ["", "## GitHub Actions minutes", ""]
    b = health.get("budget")
    L += (b["words"] if b else ops_budget.plain_english(None))
    L += ["", "_You don't need to do anything. Machine-readable details are in `health.json`, `health/<slot>.json` "
              "and `alerts/<slot>/` on this branch._", ""]
    return "\n".join(L)


def render_fwd0(v: dict) -> list[str]:
    """FWD-0 weekly section: real-fund buy-and-hold benchmarks and the leveraged-ETF financing gap."""
    rows = [r for r in v.get("rows", []) if r.get("kind") == "benchmark"]
    gap = v.get("financing_gap")
    if not rows and not gap:
        return []
    L = ["", "### Real funds we're watching (FWD-0, information only)", "",
         "Bought once at the next day's open (the 50/50 SSO + IEF mix is reset monthly), dividends included, "
         "same basis as the S&P 500 column. These are funds that already do ideas we can't test well yet "
         "(\"return stacking\", trend-following). No pass/fail: this builds their real after-fee record.", ""]
    if rows:
        L += ["| Fund | Since | Days | Return | S&P 500 | vs S&P 500 | Worst drop |",
              "|---|---|---:|---:|---:|---:|---:|"]
        for r in rows:
            if r.get("error"):
                L.append(f"| `{r['name']}` | {r.get('start')} | | error (retries next run) | | | |")
                continue
            L.append(f"| `{r['name']}` | {r.get('start')} | {r.get('days') or 0} | {_pct(r.get('return'))} | "
                     f"{_pct(r.get('spy_return'))} | {_pct(r.get('excess_vs_spy'))} | {_pct(r.get('max_drawdown'))} |")
    if gap and gap.get("funds"):
        L += ["", f"Leveraged-ETF cost check for the growth account (slot5), since {gap.get('start')}: each fund's "
                  "daily return minus what our simulation's formula predicts (m × its index − borrowing at the "
                  "T-bill rate − its fee). Negative = costs more than the formula; the simulation assumes an extra "
                  f"{(gap.get('assumed_spread') or 0):.2%}/yr of borrowing cost on top.", "",
              "| Fund | Days | Gap so far | Gap per year | Implied extra borrowing cost |", "|---|---:|---:|---:|---:|"]
        for sym, r in gap["funds"].items():
            L.append(f"| {sym} ({r.get('multiple')}× {r.get('underlying')}) | {r.get('days') or 0} | "
                     f"{_pct(r.get('cum_gap'))} | {_pct(r.get('gap_per_year'))} | {_pct(r.get('implied_spread'))} |")
    elif gap and gap.get("error"):
        L += ["", f"Leveraged-ETF cost check: error ({gap['error']}); retries next run."]
    return L


def render_adjustments(health: dict) -> list[str]:
    """Weekly page: what the paper broker doesn't simulate, per account, in plain English (paper_adjust)."""
    rows = [(s["slot"], s["paper_adjustments"]) for s in health.get("slots", {}).values() if s.get("paper_adjustments")]
    if not rows:
        return []
    L = ["## What the paper broker leaves out (adjusted for)", "",
         "Alpaca's paper accounts pay no dividends, charge no regulatory fees, don't apply stock splits and have no "
         "real opening or closing auction. Every account below is measured the same way, so comparisons stay fair; "
         "the broker's own numbers are never changed.", ""]
    for slot, a in rows:
        raw, adj = a.get("raw_return"), a.get("adjusted_return")
        tail = f" (paper's own figure {_pct(raw)}, adjusted {_pct(adj)})" if raw is not None and adj is not None else ""
        w = account_word(slot)
        L.append(f"- {w[:1].upper() + w[1:]}: {a.get('line')}{tail}.")
    return L + [""]


def render_control(c: dict | None) -> list[str]:
    """Plain-English paragraph on the control account (paper-execution noise)."""
    if not c:
        return []
    L = ["## How noisy are paper fills? (control account)", ""]
    if c.get("paper_return") is None or c.get("spy_price_return") is None:
        return L + [f"The control account ({c['slot']}, buy-and-hold SPY) has no full trading day yet.", ""]
    L += [f"The control account just holds the S&P 500 (SPY) through the same machinery as every other account. "
          f"Since {c['start']} ({c.get('days') or 0} trading days) it returned {_pct(c['paper_return'])}; SPY's price "
          f"moved {_pct(c['spy_price_return'])} and SPY's official total return (with dividends) was "
          f"{_pct(c.get('spy_total_return'))}.",
          "",
          f"- Paper-execution noise (control minus SPY's price move): **{_pct(c['noise_vs_price'])}**. This is what "
          "fills, the order collar and the small cash buffer cost (or gained). Every other account carries roughly "
          "the same noise, which is why the table above also shows each one 'vs control'.",
          f"- Gap to SPY's official total return: {_pct(c.get('gap_vs_total_return'))} (of which dividends paper "
          f"accounts never receive: {_pct(c.get('dividends_missed'))})."]
    if c.get("adjusted_gap_vs_total_return") is not None:
        L.append(f"- With the dividends paper didn't pay added back and a real account's fees taken off, the control "
                 f"is {_pct(c['adjusted_gap_vs_total_return'])} from SPY's total return: that is the like-for-like "
                 "cost of paper fills.")
    L.append("")
    return L


def run_combined(root: Path | str, cfg, today: date, weekly: str = "auto", write: bool = True,
                 adjust: bool = False, actions: Any = None) -> dict[str, Any]:
    root = Path(root)
    if adjust:                      # paper_adjust ledgers first (measurement only; never raises)
        paper_adjust.run_all(root, cfg, today, actions if actions is not None else paper_adjust.YahooActions(),
                             write=write)
    health = build_health(root, cfg, today)
    health["bands"] = bands_block(root, cfg, health)
    text = None
    if weekly == "force" or (weekly == "auto" and today.weekday() == 4):
        text = render_weekly(root, cfg, health, today)
        health["last_weekly"] = f"reports/weekly/{today}.md"
    if write:
        save_json(root / "health.json", health)
        if text is not None:
            p = root / "reports" / "weekly" / f"{today}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    return {"health": health, "weekly": text}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--slots-file", default=None)
    p.add_argument("--today", default=None)
    p.add_argument("--weekly", default="auto", choices=["auto", "force", "off"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--paper-adjust", action="store_true",
                   help="first refresh reports/paper_adjust/<slot>.json (free Yahoo dividend/split data)")
    a = p.parse_args(argv)
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots(a.slots_file)
    today = date.fromisoformat(a.today) if a.today else datetime.now(NY).date()
    adjust = a.paper_adjust or os.environ.get("ALPHA_BOT_PAPER_ADJUST") == "1"     # monitor.yml sets the env var
    out = run_combined(Path(a.root), cfg, today, a.weekly, write=not a.dry_run, adjust=adjust)
    h = out["health"]
    print(f"[combined] {h['day']}: health={h['health']} tier={h['tier']} open={h['open_alerts']}")
    for r in h["leaderboard"]:
        print(f"[combined]   {r['name']:20s} {r['where']:32s} {_pct(r['return'])} vs SPY {_pct(r.get('spy_return'))}"
              f" vs control {_pct(r.get('vs_control'))}")
    if a.dry_run and out["weekly"]:
        print(out["weekly"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
