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

**Could each slot trade?** (monitor/verdict.py) Every slot entry carries ``trade_verdict`` (today's session) and
``not_traded_recent`` (the last 10 sessions it could not trade: no run, only late runs, a run held by the monitor's
own flag, abort / halt / crash; for a day lab a missed morning, afternoon or close phase, read here from the lab's
state and runs.log once the session is over). ``sessions_not_traded`` lists them for all slots, and the weekly page
opens with the week's. A lab's missed session adds the LOG alert ``session_not_traded`` (yellow); never a hold.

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

**After tax** (monitor/after_tax.py, config/tax_rates.yml): each trading slot's entry carries ``after_tax`` = its
(adjusted) return minus the tax due if everything were sold at its last close (FIFO lots from its own fills, wash
sales, qualified vs ordinary dividends, assumed flat rates), SPY bought and held on the same terms, and the
difference; virtual rows carry the runner's own after-tax figures. The ranking table adds "After tax (if sold
today)" and "vs S&P 500 after tax"; a figure that can't be computed is "—" and never breaks the page.

**Through dates** (``through``): the last date each part covers (each account's own figures, ``vs_control``, the
adjustment ledgers, the virtual tests); the weekly page prints them under the ranking table and in the adjustment
section. A ledger that ends before its account's figures is ``paper_adjustments.stale`` + the LOG-tier note
``paper_adjust:ledger_stale`` (no tier change), and ``vs_control`` then uses raw equity on both sides.

**slot5 fund-closure watch** (``fund_watch``; scripts/fund_closure_watch.py, run Fridays by monitor.yml's combined
job into ``reports/fund_watch/<day>.json`` = {day, exit_code, result}): the newest record of the last
``FUND_WATCH_FRESH_DAYS`` days. Exit 1 (filings to READ) gives the LOG-tier alert ``fund_watch:fund_watch_hits``,
exit 2 or any other failure (query failed, timeout, crash) ``fund_watch:fund_watch_failed``; neither changes a tier.
A hit is a filing to read, not a closure (prospectuses carry generic "may liquidate" text).

**Retired dashboard**: ``DASHBOARD.md`` (monitor/dashboard.py) was removed on 2026-11-18 (Jeff reads only chat;
docs/history/done-2026-11.md) and its last page was left on paper-reports, where it reads like today's. A write run
puts a "RETIRED, NOT CURRENT" banner on top of it once (`retire_dashboard`); the page below is kept as it was.

It only reads and summarizes: no broker calls, no flags, no trading decisions.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.monitor import after_tax, paper_adjust
from alpha_bot.monitor import bands as expected_bands
from alpha_bot.monitor import live as live_mon
from alpha_bot.monitor import verdict as vd
from alpha_bot.monitor.digest import HEALTH_WORDS
from alpha_bot.monitor.records import Layout, load_records, sessions, week_start
from alpha_bot.monitor.tiers import CATALOG, HEALTH, LOG, OK, RANK, save_json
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
    if slot == live_mon.LIVE:
        return "the LIVE (real-money) account"
    n = "".join(ch for ch in slot if ch.isdigit())
    return f"paper account {n}" if n else slot


def role_words(role: str, slot: str) -> str:
    return ROLE_WORDS.get(role, role).format(acct=account_word(slot))


def _pct(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def _dash(x: Any) -> str:
    """A figure that may be impossible to compute (after tax): "—" then."""
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


TAX_NOTE = ("_After tax = what would be left if everything were sold today and every tax paid, at assumed top 2026 "
            "federal rates (config/tax_rates.yml: 40.8% short-term, 23.8% long-term incl. NIIT, no state; FIFO "
            "lots, wash sales deferred; a loss counts as a tax saving), with SPY bought and held on the same terms. "
            "Assumptions, not tax advice; \"—\" = not computable yet._")


def complete_through(today: date, now: datetime | None = None) -> date:
    """The last day whose trading session is over at `now`: `today` once it is past (or after 16:00 ET today),
    else the day before. A lab's afternoon and close phases can't be judged missed before the close."""
    now = (now or datetime.now(NY)).astimezone(NY)
    if today < now.date() or (today == now.date() and now.time() >= time(16, 0)):
        return today
    return today - timedelta(days=1)


def lab_verdicts(root: Path, slot, today: date, now: datetime | None = None) -> tuple[dict | None, list[dict]]:
    """(the lab's verdict for `today` if that session is over, the recent sessions it could not trade), read from
    the lab's own state and runs.log (monitor/verdict.py `lab_verdict`). (None, []) before the lab has started."""
    lay = Layout(root, slot.name)
    state = _read(lay.state_dir / "daylab.json")
    start = (state or {}).get("start")
    if not state or not start:
        return None, []
    first = max(date.fromisoformat(str(start)), slot.since or date.min)
    last = complete_through(today, now)
    log = lay.report_dir / "runs.log"
    text = log.read_text(errors="replace") if log.exists() else ""
    days, _ = sessions(today - timedelta(days=30), today)
    vs = [vd.lab_verdict(state, text, d) for d in [d for d in days if first <= d <= last][-vd.RECENT_SESSIONS:]]
    mine = next((v for v in vs if v["session"] == str(today)), None)
    return mine, [vd.brief(v) for v in vs if not v["could_trade"]]


def _with_lab_verdict(out: dict[str, Any], root: Path, slot, today: date, now: datetime | None) -> dict[str, Any]:
    """Add the lab's trade verdict; a session it could not trade is a LOG alert here (yellow), never a hold."""
    try:
        mine, bad = lab_verdicts(root, slot, today, now)
    except Exception as e:  # noqa: BLE001 - a summary line must never break health.json
        out["trade_verdict_error"] = f"{type(e).__name__}: {e}"[:200]
        return out
    out["not_traded_recent"] = bad
    if mine is None:
        return out
    out["trade_verdict"] = {k: v for k, v in mine.items() if k != "runs_log"}
    if not mine["could_trade"]:
        out["open_alerts"] = [*out.get("open_alerts", []), vd.CHECK]
        out["open_alerts_detail"] = [*(out.get("open_alerts_detail") or []), {
            "id": vd.CHECK, "tier": LOG, "title": CATALOG[vd.CHECK]["title"], "first_seen": str(today),
            "last_seen": str(today), "detail": f"session {today}: the lab could not trade: {mine['detail']}"}]
        if RANK.get(out.get("tier") or OK, 0) < RANK[LOG]:
            out.update(tier=LOG, health=HEALTH[LOG])
    return out


def lab_summary(root: Path, slot, today: date, now: datetime | None = None) -> dict[str, Any]:
    lay = Layout(root, slot.name)
    h = _read(lay.health_path)
    out = {"slot": slot.name, "role": slot.role, "strategy": slot.strategy, "account": slot.account,
           "health_file": str(lay.health_path.relative_to(root)), "performance": {}, "lab": True}
    if h is None and (slot.since is None or slot.since > today):
        return out | {"health": HEALTH[OK], "tier": OK, "open_alerts": [], "not_started": True,
                      "note": "not started: no lab monitor result yet and its `since` date is in the future"}
    if h is None or h.get("day") != str(today):
        return _with_lab_verdict(out | {
            "health": HEALTH[LOG], "tier": LOG, "monitor_missing": True, "open_alerts": ["monitor_missing"],
            "note": f"no lab monitor result for {today}" + (f" (last {h.get('day')})" if h else "")},
            root, slot, today, now)
    note = (f"not set up yet (no {account_word(slot.name)} keys)" if h.get("status") == "not_configured"
            else None)
    out |= {"health": h.get("health"), "tier": h.get("tier"), "open_alerts": list(h.get("open_alerts", [])),
            "open_alerts_detail": h.get("open_alerts_detail", []), "status": h.get("status"),
            "lab_summary": h.get("lab"), **({"note": note} if note else {})}
    return out if note else _with_lab_verdict(out, root, slot, today, now)


def slot_summary(root: Path, slot, today: date, now: datetime | None = None) -> dict[str, Any]:
    if slot.role == "daylab":
        return lab_summary(root, slot, today, now)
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
                           "max_drawdown": mdd, "as_of": rep.get("fill_date"),
                           # the close the figures end on (the report is written the next morning)
                           "through": rep.get("decision_date") or (str(eq.index[-1].date()) if len(eq) else None)}}
    if h is None and not rec.state and (slot.since is None or slot.since > today):
        # configured but not started (e.g. slot5 before its paper keys exist): nothing to monitor yet
        out.update(health=HEALTH[OK], tier=OK, not_started=True,
                   note="not started: no paper keys or no first session yet (set `since` when it starts)")
        return out
    if h is None or h.get("day") != str(today):
        out.update(health=HEALTH[LOG], tier=LOG, monitor_missing=True,
                   open_alerts=["monitor_missing"],
                   note=f"no monitor result for {today}" + (f" (last {h.get('day')})" if h else ""))
        try:        # what the engine's own files show; the last monitored day's list may stop earlier in the week
            last = complete_through(today, now)
            out["not_traded_recent"] = vd.recent(rec, sessions(today - timedelta(days=30), today)[0], last,
                                                 slot.since or rec.first_execute_day())
        except Exception:  # noqa: BLE001 - a summary line must never break health.json
            out["not_traded_recent"] = list((h or {}).get("not_traded_recent") or [])
        if h:
            out["open_alerts"] += list(h.get("open_alerts", []))
            out["tier"] = h["tier"] if RANK.get(h.get("tier"), 0) > RANK[LOG] else LOG
            out["health"] = HEALTH[out["tier"]]
        return out
    out.update(health=h.get("health"), tier=h.get("tier"), open_alerts=list(h.get("open_alerts", [])),
               open_alerts_detail=h.get("open_alerts_detail", []), flags=h.get("flags"),
               last_successful_run=h.get("last_successful_run"), tracking=h.get("tracking"),
               trade_verdict=((h.get("today") or {}).get("heartbeat") or {}).get("trade_verdict"),
               not_traded_recent=h.get("not_traded_recent") or [])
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
        if isinstance(p, dict) and adj.get("through") and p.get("through") and adj["through"] < p["through"]:
            # the ledger stopped being refreshed (2026-12-15..18: the Mac fallback's combined job never ran it):
            # its figures end earlier than the account's own, and the report must say so
            adj["stale"] = True
        if isinstance(p, dict) and adj.get("adjusted_return") is not None:
            # the ledger's adjustment (adjusted − raw over its own window) on top of the report's return, so the
            # window stays the report's, the one its SPY price and total returns cover
            delta = adj["adjusted_return"] - (adj.get("raw_return") or 0.0)
            p["adjusted_return"] = (p["return"] + delta) if p.get("return") is not None else adj["adjusted_return"]
            p["adjusted_through"] = adj.get("through")


def attach_after_tax(root: Path, out: dict[str, Any], slot, rates) -> None:
    """The slot's after-tax block (monitor/after_tax.py): its return if everything were sold at its last close and
    every tax paid, vs SPY bought and held over the same days. Never raises: a failure is ``{"error": ...}``."""
    try:
        if rates is None:
            raise ValueError("tax rates unavailable")
        out["after_tax"] = after_tax.attach(out.get("performance") or {},
                                            after_tax.slot_after_tax(root, slot, rates), rates)
    except Exception as e:  # noqa: BLE001 - a tax figure must never cost the summary
        out["after_tax"] = {"error": f"{type(e).__name__}: {e}"[:200]}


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
    """A slot's and the control's equity on the same basis: both adjusted if both ledgers exist AND reach the end
    of their accounts' own equity logs, else both raw. A ledger that stopped being refreshed would otherwise end
    "vs control" days before the return printed beside it (weekly 2026-12-18: adjusted through 12-14, table 12-17)."""
    a, a_adj = measured_equity(root, slot)
    c, c_adj = measured_equity(root, ctrl)
    ra, rc = equity_series(root, slot), equity_series(root, ctrl)
    if a_adj and c_adj and _covers(a, ra) and _covers(c, rc):
        return a, c, True
    return ra, rc, False


def _covers(adj: pd.Series, raw: pd.Series) -> bool:
    return not len(raw) or (len(adj) > 0 and adj.index[-1] >= raw.index[-1])


def vs_control(eq: pd.Series, ctrl: pd.Series) -> dict[str, Any]:
    """Return minus the control's return over the dates both equity logs share."""
    both = pd.concat([eq.rename("a"), ctrl.rename("c")], axis=1, sort=True).dropna()
    if len(both) < 2:
        return {"vs_control": None, "vs_control_days": max(len(both) - 1, 0)}
    a = both["a"].iloc[-1] / both["a"].iloc[0] - 1
    c = both["c"].iloc[-1] / both["c"].iloc[0] - 1
    return {"vs_control": float(a - c), "vs_control_days": len(both) - 1,
            "vs_control_since": str(both.index[0].date()), "vs_control_through": str(both.index[-1].date())}


def control_tracking(s: dict) -> dict[str, Any]:
    """The control's paper return vs SPY's price return and SPY's official total return (same sessions)."""
    p = s["performance"]
    r, px, tr = p.get("return"), p.get("spy_return"), p.get("spy_total_return")
    ar = p.get("adjusted_return")
    return {"slot": s["slot"], "start": p.get("start"), "through": p.get("through"), "days": p.get("days"),
            "adjusted_through": p.get("adjusted_through"), "paper_return": r,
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
        # the virtual rows are total return vs SPY's total return: rank the accounts on the same basis (dividends added
        # back, live fees off) when their ledger is current, else on paper's own price-only figures
        adj = p.get("adjusted_return") if not (s.get("paper_adjustments") or {}).get("stale") else None
        total = adj is not None and p.get("spy_total_return") is not None
        ret, spy = (adj, p["spy_total_return"]) if total else (p["return"], p.get("spy_return"))
        ex = ret - spy if spy is not None else None
        tax = s.get("after_tax") or {}
        rows.append({"name": s["strategy"], "where": f"paper {s['slot']} ({s['role']})", "kind": "paper",
                     "start": p.get("start"), "through": p.get("through"), "days": p.get("days"),
                     "vs_control_through": p.get("vs_control_through"), "return": ret,
                     "basis": "total return" if total else "price only", "raw_return": p["return"],
                     "spy_return": spy, "excess_vs_spy": ex, "max_drawdown": p.get("max_drawdown"),
                     "vs_control": p.get("vs_control"), "after_tax_return": tax.get("return"),
                     "after_tax_vs_spy": tax.get("vs_spy")})
    for r in (virtual or {}).get("rows", []):
        if r.get("error") or r.get("return") is None or r.get("kind") in ("benchmark", "tax_test"):
            continue                    # FWD-0 funds and the FWD-TLH tax test: not strategies, not ranked
        rows.append({"name": r["name"], "where": "virtual (simulated, no account)", "kind": "virtual",
                     "start": r.get("start"), "through": (virtual or {}).get("through"), "days": r.get("days"),
                     "return": r["return"],
                     "spy_return": r.get("spy_return"), "excess_vs_spy": r.get("excess_vs_spy"),
                     "max_drawdown": r.get("max_drawdown"), "vs_control": None,
                     "after_tax_return": r.get("after_tax_return"), "after_tax_vs_spy": r.get("after_tax_vs_spy")})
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


def build_health(root: Path, cfg, today: date, now: datetime | None = None, live_root: Path | None = None,
                 repo: Path | None = None) -> dict[str, Any]:
    slots = [slot_summary(root, s, today, now) for s in cfg.slots.values()]
    try:            # the LIVE account (monitor/live.py): "not configured" while config/live.json is absent
        live = live_mon.combined_block(repo or Path.cwd(), live_root or root, today)
    except Exception as e:  # noqa: BLE001 - never break the paper page; a broken live block is itself an alert
        live = {"configured": True, "label": live_mon.LABEL, "tier": LOG, "health": HEALTH[LOG],
                "open_alerts": ["live_block_error"], "note": f"{type(e).__name__}: {e}"[:200]}
    ctrl = next((s for s in cfg.slots.values() if s.role == CONTROL_ROLE), None)
    control = None
    try:
        rates = after_tax.load_rates()
    except Exception:  # noqa: BLE001 - a bad rates file shows "—" in the after-tax columns, never breaks the page
        rates = None
    for s, slot in zip(slots, cfg.slots.values(), strict=True):
        attach_adjustments(root, s)
        if not s.get("lab") and not s.get("not_started"):
            attach_after_tax(root, s, slot, rates)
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
    if live.get("configured") and RANK.get(live.get("tier") or OK, 0) > RANK[tier]:
        tier = live["tier"]
    virtual = _read(root / "reports" / "virtual" / "leaderboard.json")
    detail = []
    for a in live.get("open_alerts_detail", []) or []:
        detail.append({**a, "slot": "live", "strategy": live.get("strategy")})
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
    through = through_block(slots, virtual)
    if through["paper_adjust_stale"]:       # LOG-tier note (changes no tier): the adjusted figures are older
        rel_alerts.append("paper_adjust:ledger_stale")
    health = HEALTH[tier]
    if live.get("health") == "red":         # the live circuit breaker holds (LOG tier, red by design)
        health = "red"
    return {"generated_at": datetime.now(NY).isoformat(timespec="seconds"), "day": str(today),
            "health": health, "tier": tier, "layout": "slots",
            "slots": {s["slot"]: s for s in slots}, "live": live,
            "open_alerts": sorted(f"{s['slot']}:{a}" for s in slots for a in s["open_alerts"])
            + sorted(f"LIVE:{a}" for a in live.get("open_alerts", []) or []) + rel_alerts,
            "open_alerts_detail": detail, "control": control,
            # the one verdict per slot and session (monitor/verdict.py): every recent session a slot could not trade
            "sessions_not_traded": sorted([*({"slot": s["slot"], **b} for s in slots
                                             for b in s.get("not_traded_recent") or []),
                                           *({"slot": "live", **b} for b in live.get("not_traded_recent") or [])],
                                          key=lambda b: (b["session"], b["slot"]), reverse=True),
            "virtual": {"through": (virtual or {}).get("through"), "start": (virtual or {}).get("start"),
                        "rows": (virtual or {}).get("rows", []), "skipped": (virtual or {}).get("skipped", {}),
                        "financing_gap": (virtual or {}).get("financing_gap")},
            "leaderboard": leaderboard(slots, virtual), "budget": budget_block(root), "release": release,
            "fund_watch": fund_watch, "through": through}


def through_block(slots: list[dict], virtual: dict | None) -> dict[str, Any]:
    """The last date each part of health.json / the weekly page covers, so sections that end on different days
    say so: every account's own figures, 'vs control', the paper-adjustment ledgers, the virtual tests."""
    paper = {s["slot"]: (s.get("performance") or {}).get("through") for s in slots if not s.get("lab")}
    adj = {s["slot"]: s["paper_adjustments"].get("through") for s in slots if s.get("paper_adjustments")}
    vsc = {s["slot"]: s["performance"].get("vs_control_through") for s in slots
           if (s.get("performance") or {}).get("vs_control_through")}
    return {"paper": paper, "vs_control": vsc, "paper_adjust": adj, "virtual": (virtual or {}).get("through"),
            "paper_adjust_stale": sorted(s["slot"] for s in slots if (s.get("paper_adjustments") or {}).get("stale"))}


def _span(dates: Any) -> str:
    ds = sorted({str(d) for d in dates if d})
    return "n/a" if not ds else ds[0] if len(ds) == 1 else f"{ds[0]} to {ds[-1]} (they differ)"


def through_line(health: dict) -> str:
    """One line under the ranking table: the date each kind of figure ends on."""
    t = health.get("through") or {}
    return (f"_Figures end on: paper accounts {_span((t.get('paper') or {}).values())}; \"vs control\" "
            f"{_span((t.get('vs_control') or {}).values())}; virtual strategies {t.get('virtual') or 'n/a'}._")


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


def render_weekly(root: Path, cfg, health: dict, today: date, live_root: Path | None = None) -> str:
    rows = health["leaderboard"]
    L = [f"# Weekly bot report {today}", "", f"**Overall health:** {HEALTH_WORDS[health['health']]}", ""]
    live = health.get("live") or {}
    if live.get("configured"):
        word = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(live.get("health"), "⚪")
        L.append(f"- {word} **{live_mon.LABEL}**: `{live.get('strategy')}`" + (
            f" ({live['note']})" if live.get("note") else ""))
    for s in health["slots"].values():
        word = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(s["health"], "⚪")
        L.append(f"- {word} {role_words(s['role'], s['slot'])}: `{s['strategy']}`"
                 + (f" ({s['note']})" if s.get("note") else ""))
    L += [""] + live_mon.weekly_block(live_root or root, today, live)
    L += ["## Could every account trade every day?", ""]
    ws = week_start(today)
    missed = [b for b in health.get("sessions_not_traded") or [] if str(ws) <= b["session"] <= str(today)]
    unseen = [account_word(s["slot"]) for s in health["slots"].values() if s.get("monitor_missing")]
    if not missed and unseen:
        L.append(f"Not known for every account: {', '.join(unseen)} had no monitor result today. Nothing recorded this "
                 f"week ({ws} → {today}) shows an account kept from trading.")
    elif not missed:
        L.append(f"Yes: no account was kept from trading on any trading day this week ({ws} → {today}).")
    else:
        L.append(f"No. This week ({ws} → {today}) these accounts ran on a trading day without being able to place "
                 "an order (or did not run at all). A missed day never pauses the next one:")
        L.append("")
        for b in sorted(missed, key=lambda b: (b["session"], b["slot"])):
            d = date.fromisoformat(b["session"])
            L.append(f"- **{d:%a %b %d}**, {account_word(b['slot'])}: {vd.plain(b)}.")
    L += ["", "## Which strategy is doing best?", ""]
    L += what_it_means(rows)
    if rows:
        L += ["", "| # | Strategy | Where | Since | Return | After tax (if sold today) | S&P 500 same days | "
                  "vs S&P 500 | vs S&P 500 after tax | vs control | Worst drop |",
              "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for i, r in enumerate(rows, 1):
            L.append(f"| {i} | `{r['name']}` | {r['where']} | {r['start']} | {_pct(r['return'])} | "
                     f"{_dash(r.get('after_tax_return'))} | {_pct(r.get('spy_return'))} | "
                     f"{_pct(r.get('excess_vs_spy'))} | {_dash(r.get('after_tax_vs_spy'))} | "
                     f"{_pct(r.get('vs_control'))} | {_pct(r.get('max_drawdown'))} |")
        px_only = [r["where"] for r in rows if r.get("basis") == "price only"]
        L += ["", "_Paper accounts use real broker fills, with the dividends paper leaves out added back and SPY's "
                  "dividends included, like the virtual rows"
                  + (f" (except {', '.join(px_only)}: no dividends on either side)" if px_only else "") + ". "
                  "\"vs control\" = the account's return minus the buy-and-hold SPY control account's return over "
                  "the same days, so both carry the same paper fills (n/a for virtual "
                  "strategies). Virtual strategies are simulated at the next day's opening price with costs, "
                  "dividends included, SPY on the same basis._", "", TAX_NOTE, "", through_line(health)]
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
        L += ["| Strategy | Days | Return | S&P 500 | vs S&P 500 | vs S&P 500 after tax | Worst drop |",
              "|---|---:|---:|---:|---:|---:|---:|"]
        for r in vr:
            if r.get("error"):
                L.append(f"| `{r['name']}` | | error (retries next run) | | | | |")
                continue
            L.append(f"| `{r['name']}` | {r.get('days') or 0} | {_pct(r.get('return'))} | "
                     f"{_pct(r.get('spy_return'))} | {_pct(r.get('excess_vs_spy'))} | "
                     f"{_dash(r.get('after_tax_vs_spy'))} | {_pct(r.get('max_drawdown'))} |")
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
         "Alpaca's paper accounts leave out nearly all dividends, don't apply stock splits and have no real opening or "
         "closing auction. (Its docs say it charges no regulatory fees either; our cash records show it does, so the "
         "small fee figures below are taken off twice.) Every account below is measured the same way, so comparisons "
         "stay fair; the broker's own numbers are never changed.", ""]
    t = health.get("through") or {}
    for slot, a in rows:
        raw, adj = a.get("raw_return"), a.get("adjusted_return")
        tail = f" (paper's own figure {_pct(raw)}, adjusted {_pct(adj)})" if raw is not None and adj is not None else ""
        w = account_word(slot)
        L.append(f"- {w[:1].upper() + w[1:]}: {a.get('line')}{tail}.")
        if a.get("check_line"):
            L.append(f"  - Our second check: {a['check_line']}.")
    ends = _span(a.get("through") for _, a in rows)
    L += ["", f"_These adjustments are counted through {ends}._"]
    if t.get("paper_adjust_stale"):
        L += ["", f"⚠️ The adjustment record is behind: it ends {ends}, while the accounts' own figures above run "
                  f"through {_span((t.get('paper') or {}).values())}. Dividends and fees after that date are not "
                  "counted yet, and \"vs control\" falls back to the broker's own (unadjusted) figures until the "
                  "record catches up."]
    return L + [""]


def render_control(c: dict | None) -> list[str]:
    """Plain-English paragraph on the control account (paper-execution noise)."""
    if not c:
        return []
    L = ["## How noisy are paper fills? (control account)", ""]
    if c.get("paper_return") is None or c.get("spy_price_return") is None:
        return L + [f"The control account ({c['slot']}, buy-and-hold SPY) has no full trading day yet.", ""]
    L += [f"The control account just holds the S&P 500 (SPY) through the same machinery as every other account. "
          f"Since {c['start']} ({c.get('days') or 0} trading days, through {c.get('through') or 'n/a'}) it "
          f"returned {_pct(c['paper_return'])}; SPY's price "
          f"moved {_pct(c['spy_price_return'])} and SPY's official total return (with dividends) was "
          f"{_pct(c.get('spy_total_return'))}.",
          "",
          f"- Paper-execution noise (control minus SPY's price move): **{_pct(c['noise_vs_price'])}**. This is what "
          "fills, the order collar and the small cash buffer cost (or gained). Every other account carries roughly "
          "the same noise, which is why the table above also shows each one 'vs control'.",
          f"- Gap to SPY's official total return: {_pct(c.get('gap_vs_total_return'))} (of which dividends paper "
          f"accounts never receive: {_pct(c.get('dividends_missed'))})."]
    if c.get("adjusted_gap_vs_total_return") is not None:
        L.append(f"- With the dividends paper didn't pay added back and a real account's fees taken off (counted "
                 f"through {c.get('adjusted_through') or 'n/a'}), the control "
                 f"is {_pct(c['adjusted_gap_vs_total_return'])} from SPY's total return: that is the like-for-like "
                 "cost of paper fills.")
    L.append("")
    return L


DASHBOARD_NAME = "DASHBOARD.md"
DASHBOARD_BANNER = (
    "> ⛔ **RETIRED, NOT CURRENT.** This page is no longer updated: the dashboard was removed on 2026-11-18 "
    "(the owner reads only chat). Everything below is a frozen snapshot from the date in its \"Updated\" line. "
    "For the current state read `health.json`, `health/<slot>.json` and `reports/weekly/`.\n\n")


def retire_dashboard(root: Path) -> bool:
    """Put the "retired" banner on top of a left-over DASHBOARD.md (once; its content is kept). True if added."""
    p = Path(root) / DASHBOARD_NAME
    try:
        text = p.read_text()
        if text.startswith(DASHBOARD_BANNER):
            return False
        tmp = p.with_suffix(".md.tmp")
        tmp.write_text(DASHBOARD_BANNER + text)
        tmp.replace(p)
        return True
    except (OSError, ValueError):          # no such file (the normal case on a fresh branch), or unreadable
        return False


def run_combined(root: Path | str, cfg, today: date, weekly: str = "auto", write: bool = True,
                 adjust: bool = False, actions: Any = None, now: datetime | None = None,
                 live_root: Path | str | None = None, repo: Path | str | None = None) -> dict[str, Any]:
    root = Path(root)
    live_root = Path(live_root) if live_root else None
    repo = Path(repo) if repo else None
    if adjust:                      # paper_adjust ledgers first (measurement only; never raises)
        paper_adjust.run_all(root, cfg, today, actions if actions is not None else paper_adjust.YahooActions(),
                             write=write)
    health = build_health(root, cfg, today, now, live_root=live_root, repo=repo)
    health["bands"] = bands_block(root, cfg, health)
    text = None
    if weekly == "force" or (weekly == "auto" and today.weekday() == 4):
        text = render_weekly(root, cfg, health, today, live_root=live_root)
        health["last_weekly"] = f"reports/weekly/{today}.md"
    if write:
        retire_dashboard(root)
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
    p.add_argument("--live-root", default=None, help="checkout of live-reports (the LIVE account's health/weekly); "
                                                     "default --root. Ignored while config/live.json is absent")
    p.add_argument("--paper-adjust", action="store_true",
                   help="first refresh reports/paper_adjust/<slot>.json (free Yahoo dividend/split data)")
    a = p.parse_args(argv)
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots(a.slots_file)
    today = date.fromisoformat(a.today) if a.today else datetime.now(NY).date()
    adjust = a.paper_adjust or os.environ.get("ALPHA_BOT_PAPER_ADJUST") == "1"     # monitor.yml sets the env var
    out = run_combined(Path(a.root), cfg, today, a.weekly, write=not a.dry_run, adjust=adjust,
                       live_root=a.live_root)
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
