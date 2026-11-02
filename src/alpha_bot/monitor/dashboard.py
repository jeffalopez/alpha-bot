"""Jeff's one-page dashboard: ``DASHBOARD.md`` at the root of the paper-reports branch.

    python -m alpha_bot.monitor.dashboard --root <paper-reports> [--repo-dir .] [--now ISO] [--dry-run]

Runs right after ``monitor/combined.py`` in the daily monitor job (same job, one extra step) and
writes:

- ``DASHBOARD.md``: first "Today": one plain-English line per account (what it did today, what it holds now,
  today's change vs the S&P 500 and the control account, anything unusual such as partial fills, buys trimmed to
  stay within cash and topped up later, or a lab's overnight trade, its health, a link to its daily report), then
  "What we learned today" bullets computed from the day's data (fill quality vs the official open from the
  optional ``reports/<slot>/execution.csv``, order fill counts, the control account vs the S&P 500). Sources: the
  day's ``reports/<slot>/<day>.json``, ``health/<slot>.json`` (``today_broker`` and ``metrics.holdings``, the
  monitor's after-close broker view) and ``state/<slot>/daylab.json``; anything missing is skipped.
  Then a top line ("All 9 accounts healthy ✅" or "N of 9 need attention (the bot is
  fixing it)"), a 4-column overview table, then one small two-column table per account
  (plain-English name, what it's testing, return since start, the S&P 500 over the same days, vs
  the control account (slot9), worst drop, status, a one-line comment), "What the bot learned this
  week" (the newest ``research/reviews/weekly_*.md``), GitHub Actions minutes vs the free budget,
  and what's scheduled next.
- ``dashboard/<slot>.svg``: a tiny trend line per account (blue = the account, gray = the control
  account over the same days), embedded as a plain markdown image.

Built for the GitHub app on a phone: no raw HTML (GitHub strips most of it), tables of at most
four columns with short cells, the long text in normal paragraphs (which wrap).

Reads only: ``health.json`` (or builds the same thing in memory if it is missing), the state equity
logs, ``ops/budget.json`` through ``health.json``'s ``budget``, the newest weekly review, the optional
go-live gate status (``reports/golive/status.json`` from ``scripts/go_live_status.py``, shown as "Road to real
money"; skipped if absent), and the
optional expected-range band text (``bands``/``band`` on a slot's ``health.json`` entry, a string
or a dict with ``words``/``summary``/``comment``) when monitor/bands.py provides one. Anything
missing is skipped. No broker calls, no flags, no trading decisions.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.execution.postopen import REPORT_SUFFIX as PO_SUFFIX
from alpha_bot.execution.postopen import topped_up
from alpha_bot.execution.telemetry import paper_artifact
from alpha_bot.monitor.combined import (
    CONTROL_ROLE,
    _read,
    account_word,
    budget_block,
    build_health,
    equity_series,
    vs_control,
)
from alpha_bot.monitor.records import Layout
from alpha_bot.monitor.tiers import OK

NY = ZoneInfo("America/New_York")
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REPO = "jeffalopez/alpha-bot"
DASHBOARD = "DASHBOARD.md"
SVG_DIR = "dashboard"
REVIEW_GLOB = "weekly_*.md"
MAX_LEARNED = 5
MAX_BULLET = 220
SPARK_W, SPARK_H, SPARK_PAD = 160, 32, 3
ACCOUNT_BLUE, CONTROL_GRAY = "#2a78d6", "#8a8984"

# Plain-English name (short: it sits in a phone-width table) and what each strategy is testing.
NAMES: dict[str, tuple[str, str]] = {
    "spy_voltarget": ("Main: S&P 500 + risk dial",
                      "Holds the S&P 500 but moves part of the money to cash when markets get jumpy, "
                      "aiming to fall less in a crash."),
    "stmom_top500_long": ("Recent-winner big stocks",
                          "Buys the large US stocks that rose most last month on heavy trading, "
                          "rebalanced monthly (learning test: it missed its research bar)."),
    "quality_core": ("Quality big companies",
                     "Holds the 50 most profitable, financially solid large US companies, rebalanced "
                     "monthly (learning test: it missed its research bar)."),
    "core_growth": ("Growth mix, 3x funds",
                    "The balanced fund mix below, turned up with 3x leveraged funds to aim for more "
                    "growth at a set level of risk."),
    "smallmid_composite": ("Small and mid-size firms",
                           "Holds 100 smaller US companies picked by six signals, rebalanced monthly "
                           "(learning test: it missed its research bar)."),
    "core_portfolio": ("Balanced fund mix",
                       "Spreads money across stocks, bonds, gold and commodities, each sized by how "
                       "risky it is."),
    "buy_and_hold": ("Control: plain S&P 500",
                     "The measuring stick: just holds the S&P 500 through the same machinery, so every "
                     "other account can be compared with it."),
}
STATUS = {"green": ("✅", "healthy"), "yellow": ("⚠️", "needs attention (being fixed)"),
          "red": ("🛑", "paused for safety (being fixed)")}
NOT_STARTED = ("⏳", "not started yet")
TIER_FIX = {"HALT_SAFE": "new orders are frozen (positions kept) until it clears; the bot retries on its own",
            "DEGRADE": "today's trades are skipped until it clears; the bot retries on its own",
            "LOG": "noted only; trading carries on"}


# ====================================================================== small helpers
def pct(x: Any) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:+.1%}"


def nice_day(d: date | str | None) -> str:
    if not d:
        return "—"
    d = date.fromisoformat(str(d)[:10]) if not isinstance(d, date) else d
    return f"{d:%a} {d.day} {d:%b}"


def nice_time(t: datetime) -> str:
    return t.strftime("%I:%M %p").lstrip("0").lower().replace(":00 ", " ")


def slot_number(slot: str) -> str:
    return "".join(ch for ch in slot if ch.isdigit()) or slot


def lab_equity(root: Path, slot: str) -> pd.Series:
    """A day-trade lab's equity log (state/<slot>/daylab.json: {day: {am, pm}}), end-of-day value."""
    st = _read(Layout(root, slot).state_dir / "daylab.json") or {}
    pts = {}
    for k, v in (st.get("equity_log") or {}).items():
        x = v.get("pm", v.get("am")) if isinstance(v, dict) else v
        if isinstance(x, int | float) and math.isfinite(x):
            pts[pd.Timestamp(k)] = float(x)
    return pd.Series(pts, dtype=float).sort_index()


def max_drop(eq: pd.Series) -> float | None:
    return float((eq / eq.cummax() - 1).min()) if len(eq) >= 2 else None


def name_of(slot) -> tuple[str, str]:
    if slot.role == "daylab":
        syms = sorted({str(s.get("symbol", "")).upper() for s in (slot.params.get("sleeves") or {}).values()
                       if isinstance(s, dict)} - {""})
        what = ("Buys " + (", ".join(syms) if syms else "index funds") + " at the close and sells at the next "
                "open, to learn what real overnight trades cost (learning track, never promoted).")
        return f"Day-trade lab {slot_number(slot.name)}", what
    return NAMES.get(slot.strategy, (slot.strategy.replace("_", " "), f"Paper strategy `{slot.strategy}`."))


def band_words(entry: dict) -> str | None:
    """Optional expected-range text from monitor/bands.py, if it put one on the slot's health entry."""
    for key in ("bands", "band"):
        b = entry.get(key) if isinstance(entry, dict) else None
        if isinstance(b, str) and b.strip():
            return b.strip()
        if isinstance(b, dict):
            for k in ("words", "summary", "comment"):
                if isinstance(b.get(k), str) and b[k].strip():
                    return b[k].strip()
    return None


# ====================================================================== sparkline
def sparkline_svg(eq: pd.Series, ctrl: pd.Series | None = None) -> str | None:
    """A 160x32 trend line (account blue, control gray, both indexed to the first shared day)."""
    eq = eq.dropna()
    if len(eq) < 2:
        return None
    a = eq / eq.iloc[0]
    c = None
    if ctrl is not None and len(ctrl.dropna()) >= 2:
        both = pd.concat([eq.rename("a"), ctrl.rename("c")], axis=1, sort=True).dropna()
        if len(both) >= 2:
            c = both["c"] / both["c"].iloc[0] * float(a.loc[both.index[0]])
    vals = list(a.values) + (list(c.values) if c is not None else [])
    lo, hi = min(vals), max(vals)
    span = hi - lo or 1e-9
    t0, t1 = a.index[0], a.index[-1]
    tspan = (t1 - t0).total_seconds() or 1.0

    def pts(s: pd.Series) -> str:
        out = []
        for t, v in s.items():
            x = SPARK_PAD + (t - t0).total_seconds() / tspan * (SPARK_W - 2 * SPARK_PAD)
            y = SPARK_PAD + (hi - v) / span * (SPARK_H - 2 * SPARK_PAD)
            out.append(f"{x:.1f},{y:.1f}")
        return " ".join(out)

    base_y = SPARK_PAD + (hi - 1.0) / span * (SPARK_H - 2 * SPARK_PAD) if lo <= 1.0 <= hi else None
    lx, ly = pts(a.iloc[[-1]]).split(",")
    L = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SPARK_W}" height="{SPARK_H}" '
         f'viewBox="0 0 {SPARK_W} {SPARK_H}" role="img"><title>Trend since start</title>']
    if base_y is not None:
        L.append(f'<line x1="0" y1="{base_y:.1f}" x2="{SPARK_W}" y2="{base_y:.1f}" stroke="{CONTROL_GRAY}" '
                 'stroke-width="0.5" stroke-dasharray="2 2"/>')
    if c is not None:
        L.append(f'<polyline points="{pts(c)}" fill="none" stroke="{CONTROL_GRAY}" stroke-width="1.5" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    L.append(f'<polyline points="{pts(a)}" fill="none" stroke="{ACCOUNT_BLUE}" stroke-width="2" '
             'stroke-linejoin="round" stroke-linecap="round"/>')
    L.append(f'<circle cx="{lx}" cy="{ly}" r="2.5" fill="{ACCOUNT_BLUE}"/></svg>')
    return "\n".join(L) + "\n"


# ====================================================================== per-slot rows
def slot_row(root: Path, slot, entry: dict, ctrl_eq: pd.Series, today: date) -> dict[str, Any]:
    name, what = name_of(slot)
    perf = entry.get("performance") or {}
    eq = lab_equity(root, slot.name) if slot.role == "daylab" else equity_series(root, slot)
    ret = perf.get("return")
    if ret is None and len(eq) >= 2:
        ret = float(eq.iloc[-1] / eq.iloc[0] - 1)
    raw_ret, spy = ret, perf.get("spy_return")
    if perf.get("days") == 0 and len(eq) < 2:
        # no completed day yet (the equity log gains the first close at the next run): "—", not a "+0.0%" that
        # contradicts the "Today -0.8%" line above it (first-day close review 2026-11-02)
        raw_ret = ret = spy = None
    adj = entry.get("paper_adjustments") or {}
    if adj.get("adjusted_return") is not None:
        # monitor/paper_adjust.py: dividends paper didn't pay added back, live fees taken off; then the fair yardstick
        # is the S&P 500 WITH dividends (total return), not its price move. The ledger's adjustment (adjusted minus
        # raw over its own window) is added to the report's return, so the window stays the report's (= SPY's)
        delta = adj["adjusted_return"] - (adj.get("raw_return") or 0.0)
        ret = (raw_ret if raw_ret is not None else adj.get("raw_return") or 0.0) + delta
        spy = perf.get("spy_total_return") if perf.get("spy_total_return") is not None else spy
    vc = perf.get("vs_control")
    if vc is None and slot.role != CONTROL_ROLE and len(eq) >= 2:
        vc = vs_control(eq, ctrl_eq).get("vs_control")
    mdd = perf.get("max_drawdown")
    if mdd is None:
        mdd = max_drop(eq)
    start = perf.get("start") or (str(eq.index[0].date()) if len(eq) else None)
    days = max(len(eq) - 1, 0)
    not_started = bool(entry.get("not_started"))
    health = entry.get("health") or "green"
    emoji, word = NOT_STARTED if not_started else STATUS.get(health, ("⚪", "unknown"))
    attention = not not_started and (entry.get("tier") or OK) != OK
    return {"slot": slot.name, "name": name, "what": what, "role": slot.role, "eq": eq, "start": start,
            "days": days, "return": ret, "spy": spy, "vs_control": vc, "max_drop": mdd,
            "emoji": emoji, "status": word, "attention": attention,
            "raw_return": raw_ret if adj.get("adjusted_return") is not None else None,
            "adjust_line": adj.get("line"),
            "comment": comment(slot, entry, ret, spy, days, not_started, today),
            "execution": ((entry.get("execution") or {}).get("line") if isinstance(entry.get("execution"), dict)
                          else None)}


def comment(slot, entry: dict, ret, spy, days: int, not_started: bool, today: date) -> str:
    detail = entry.get("open_alerts_detail") or []
    alerts = entry.get("open_alerts") or []
    band = band_words(entry)
    if not_started:
        s = slot.since
        return (f"Starts trading {nice_day(s)}." if s and s > today
                else "Not started yet: waiting for its paper account to be set up.")
    if entry.get("monitor_missing"):
        return "Today's check didn't report in; it runs again next trading day."
    if detail:
        a = detail[0]
        more = f" (+{len(detail) - 1} more)" if len(detail) > 1 else ""
        fix = TIER_FIX.get(a.get("tier"), "the bot retries on its own")
        return f"{a.get('title') or a.get('id')}{more}: {fix}."
    if alerts:
        return f"Open issue `{alerts[0]}`: the bot retries on its own."
    if entry.get("note"):
        return str(entry["note"])[:1].upper() + str(entry["note"])[1:] + "."
    if slot.role == CONTROL_ROLE:
        base = "This is the yardstick; its gap to the S&P 500 is the cost of paper trading itself."
    elif ret is None:
        base = "No trading results yet."
    elif days < 1:
        base = "First day: nothing to judge yet."
    elif spy is None:
        base = f"{pct(ret)} over {days} trading day{'s' * (days != 1)}."
    else:
        ahead = ret - spy
        lead = "ahead of" if ahead >= 0 else "behind"
        early = " Too early to mean anything." if days < 126 else ""
        base = f"{pct(abs(ahead))[1:]} {lead} the S&P 500 after {days} trading day{'s' * (days != 1)}.{early}"
    return f"{base} {band}" if band else base


# ====================================================================== sections
def learned(repo_dir: Path | None, root: Path, repo: str, today: date) -> list[str]:
    """Bullets from the newest weekly review (research/reviews/weekly_*.md), if any."""
    files: list[Path] = []
    for base in [p for p in (repo_dir, root) if p is not None]:
        d = base / "research" / "reviews"
        if d.is_dir():
            files += sorted(d.glob(REVIEW_GLOB))
    if not files:
        wk = sorted((root / "reports" / "weekly").glob("????-??-??.md"))
        L = ["No weekly review yet. The bot writes one each weekend once the accounts have traded for a week."]
        if wk:
            L.append(f"Latest weekly report: [{nice_day(wk[-1].stem)}](reports/weekly/{wk[-1].name}).")
        return L
    f = max(files, key=lambda p: p.name)
    bullets = review_bullets(f.read_text())
    m = re.search(r"\d{4}-\d{2}-\d{2}", f.name)
    when = nice_day(m.group(0)) if m else f.stem
    L = [f"From the weekly review of {when}:", ""]
    L += [f"- {b}" for b in bullets] or ["- (the review has no summary points)"]
    if m and (today - date.fromisoformat(m.group(0))).days > 10:
        L += ["", "_That is the newest review; this week's isn't written yet._"]
    L += ["", f"[Full review](https://github.com/{repo}/blob/main/research/reviews/{f.name})"]
    return L


def review_bullets(text: str) -> list[str]:
    """Bullets under a 'learned / summary / takeaways / TL;DR' heading, else the first bullets in the file."""
    lines = text.splitlines()
    pick: list[str] = []
    for i, line in enumerate(lines):
        if re.match(r"^#{1,4} .*(learn|summary|takeaway|tl;?dr|headline|key point)", line, re.I):
            for nxt in lines[i + 1:]:
                if re.match(r"^#{1,4} ", nxt):
                    break
                pick.append(nxt)
            break
    pool = pick or lines
    out = []
    for line in pool:
        m = re.match(r"^\s{0,3}(?:[-*+]|\d+\.)\s+(.*\S)", line)
        if m:
            b = re.sub(r"<[^>]+>", "", m.group(1))
            out.append(b if len(b) <= MAX_BULLET else b[:MAX_BULLET - 1].rstrip() + "…")
        if len(out) >= MAX_LEARNED:
            break
    if not out and pick:
        para = " ".join(x.strip() for x in pick if x.strip())
        if para:
            out = [para if len(para) <= MAX_BULLET else para[:MAX_BULLET - 1].rstrip() + "…"]
    return out


def minutes(health: dict, root: Path) -> list[str]:
    b = health.get("budget") or budget_block(root)
    if not b:
        return ["No minute count yet (the first daily budget check hasn't run)."]
    word = {"surplus": "🟢 plenty to spare", "green": "🟢 fine", "amber": "🟡 tight: extra jobs run less often",
            "red": "🔴 very tight: only trading and monitoring run"}.get(str(b.get("tier")).lower(), str(b.get("tier")))
    used, cap = b.get("used") or 0, b.get("cap") or 2000
    L = [f"**{used:,.0f} of {cap:,.0f} ({used / cap:.0%})** free minutes used this month.", ""]
    proj = b.get("projected")
    if isinstance(proj, int | float):
        L.append(f"On course for about **{proj:,.0f}** by month-end. Budget: {word}.")
    else:
        L.append(f"Budget: {word}.")
    n = len(b.get("skipped_jobs") or [])
    if n:
        L += ["", f"{n} non-essential job run(s) were skipped to stay free; trading and monitoring never are."]
    return L


def release_lines(health: dict) -> list[str]:
    """Which tested version of the code the accounts traded on (health.json -> release)."""
    r = health.get("release")
    if not r:
        return ["No record yet of which code version traded (appears after the next trading run)."]
    lt = r.get("latest") or {}
    L = []
    if lt:
        sha = str(lt.get("sha") or "?")[:7]
        age = lt.get("age_days")
        when = f", tested {age:.0f} day(s) ago" if isinstance(age, int | float) else ""
        L.append(f"Trading runs code version **{sha}**{when} (only versions that passed every check trade).")
    if len(r.get("in_use") or []) > 1:
        L.append(f"{len(r['in_use'])} versions were used over the last few days (a newer tested version arrived).")
    run = r.get("last_run") or {}
    if run.get("conclusion"):
        day = str(run.get("created") or "")[:10]
        word = {"success": "passed (or had nothing new to check)", "cancelled": "was cancelled"}.get(
            run["conclusion"], "**did not pass**: nothing new went to trading, which stays on the last tested version")
        L.append(f"Latest automatic code check ({day}): {word}.")
    ids = {a.get("id") for a in r.get("alerts") or []}
    if "release_hold" in ids:
        L.append("Updates are paused after a rollback: trading stays on the rolled-back version until a fix is "
                 "checked and released on purpose.")
    for a in r.get("alerts") or []:
        L += ["", f"ℹ️ {a.get('detail')} (the bot handles this; nothing for you to do)."]
    return L


def _at(d: date, utc_h: int, utc_m: int) -> datetime:
    return datetime.combine(d, time(utc_h, utc_m), UTC).astimezone(NY)


def _next_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def upcoming(now: datetime) -> list[str]:
    """What runs next (weekday schedule; the bot itself skips market holidays)."""
    now = now.astimezone(NY)
    today = now.date()

    def next_et(h: int, m: int, weekday_only: bool = True) -> datetime:
        d = today
        while True:
            if not weekday_only or d.weekday() < 5:
                t = datetime.combine(d, time(h, m), NY)
                if t > now:
                    return t
            d += timedelta(days=1)

    def next_utc(h: int, m: int, dow: set[int]) -> datetime:
        d = today - timedelta(days=1)
        while True:
            t = _at(d, h, m)
            if t.weekday() in dow and t > now:
                return t
            d += timedelta(days=1)

    orders = next_et(8, 50)
    lab = next_et(15, 20)
    check = next_utc(21, 30, {0, 1, 2, 3, 4})
    friday = next_utc(21, 30, {4})
    scout = next_utc(15, 0, {6})
    first = _next_weekday(date(today.year + (today.month == 12), today.month % 12 + 1, 1))
    this_first = _next_weekday(today.replace(day=1))
    if this_first > today or (this_first == today and now < datetime.combine(today, time(9, 30), NY)):
        first = this_first

    def when(t: datetime) -> str:
        return f"{nice_day(t.date())}, {nice_time(t)} ET"

    return [f"- **{when(orders)}**: trading accounts send their orders for the market open.",
            f"- **{when(lab)}**: day-trade labs decide their overnight buys.",
            f"- **{when(check)}**: daily health check (refreshes this page).",
            f"- **{nice_day(friday.date())}**: weekly report.",
            f"- **{nice_day(scout.date())}**: weekly research check.",
            f"- **{nice_day(first)}**: monthly rebalance for the stock-picking accounts.",
            "", "_Market holidays are skipped automatically._"]


GOLIVE_STATUS = "reports/golive/status.json"
GOLIVE_ICON = {"pass": "✅", "pending": "⏳", "fail": "❌"}
GOLIVE_SHORT = {"slot1": "B1", "slot8": "Core", "slot5": "Growth"}


def road_to_real_money(repo_dir: Path | None, root: Path) -> list[str]:
    """Go-live gates in plain English, from scripts/go_live_status.py's status file; [] if there is none."""
    st: dict = {}
    for base in [p for p in (repo_dir, root) if p is not None]:
        st = _read(base / GOLIVE_STATUS) or {}
        if st.get("candidates"):
            break
    cands = (st.get("candidates") or [])[:3]
    if not cands:
        return []
    L = ["No real money moves until every check below passes **and** you give a dated \"go\". "
         f"Last checked {nice_day(st.get('generated_for'))}.", "",
         "| Check | " + " | ".join(GOLIVE_SHORT.get(c.get("slot"), str(c.get("slot"))) for c in cands) + " |",
         "|:--|" + ":-:|" * len(cands)]
    for g in cands[0].get("gates") or []:
        cells = []
        for c in cands:
            mine = next((x for x in c.get("gates") or [] if x.get("id") == g.get("id")), {})
            cells.append(GOLIVE_ICON.get(mine.get("status"), "—"))
        L.append(f"| {g.get('plain') or g.get('id')} | " + " | ".join(cells) + " |")
    L.append("")
    for c in cands:
        when = c.get("earliest_calendar_date")
        tail = ("; ready for a proposal (still your call)" if c.get("ready")
                else f"; earliest possible {nice_day(when)} {str(when)[:4]}" if when else "")
        L.append(f"- **{c.get('name') or c.get('slot')}:** {c.get('passed', 0)} of {c.get('total', 9)} done{tail}.")
    L += ["", "_✅ done · ⏳ waiting (on time, on work, or on your decision) · ❌ failing now (the bot is on it)._"]
    return L


# ====================================================================== today (top of the page)
EXECUTION_CSV = "execution.csv"       # optional per-slot fill telemetry (reports/<slot>/execution.csv)
SYMBOL_WORDS = {"BIL": "T-bills", "SGOV": "T-bills", "SHV": "T-bills", "BILS": "T-bills", "TLT": "long Treasuries",
                "IEF": "Treasuries", "GLD": "gold", "GLDM": "gold", "IAU": "gold", "DBC": "commodities",
                "PDBC": "commodities"}
SENT = ("submitted", "already submitted")
RUN_WORDS = {"held": "Held off trading today while a check clears (it retries next trading day)",
             "aborted": "Didn't trade today: a safety check stopped it (it retries next trading day)",
             "halted": "Didn't trade today: a safety check stopped it (it retries next trading day)",
             "error": "Its trading run hit an error, so nothing traded (it retries next trading day)",
             "noop": "No new trades today"}
EXEC_DATE = ("fill_date", "date", "session", "day", "trade_date")
EXEC_BPS = ("vs_open_bps", "slippage_vs_open_bps", "open_slippage_bps", "fill_vs_open_bps", "slippage_bps")
EXEC_NOTIONAL = ("notional", "fill_notional", "filled_notional")


def _fin(x: Any) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x) else None


def sym_word(s: str, with_ticker: bool = False) -> str:
    w = SYMBOL_WORDS.get(str(s).upper())
    return (f"{w} ({s})" if with_ticker else w) if w else str(s)


def shares(q: float) -> str:
    return f"{q:,.0f}" if abs(q - round(q)) < 1e-6 else f"{q:,.2f}"


def share_pct(w: float) -> str:
    return "under 1%" if 0 < w < 0.005 else f"{w:.0%}"


def trade_words(legs: dict[str, tuple[float, float]], verb: str) -> str:
    """'bought 126 shares of SPY and some T-bills' from {symbol: (qty, notional)}, biggest first."""
    items = sorted(((s, q, n) for s, (q, n) in legs.items() if q > 1e-9), key=lambda x: -x[2])
    if not items:
        return ""
    s0, q0, _ = items[0]
    first = f"{shares(q0)} share{'s' * (abs(q0 - 1) > 1e-9)} of {sym_word(s0, True)}"
    if len(items) > 3:
        return f"{verb} {len(items)} different holdings (biggest: {first})"
    parts = [first] + [f"some {sym_word(s)}" for s, _, _ in items[1:]]
    return f"{verb} " + (parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1])


def holdings_words(weights: dict[str, float], cash_w: float | None, lead: str = "Holds") -> str:
    pos = sorted(((s, float(w)) for s, w in weights.items() if (_fin(w) or 0.0) > 0.0005), key=lambda x: -x[1])
    if not pos:
        return "Holds only cash."
    top = ", ".join(f"{sym_word(s)} {share_pct(w)}" for s, w in pos[:3])
    head = f"{lead} {top}" if len(pos) <= 3 else f"{lead} {len(pos)} positions; biggest {top}"
    c = _fin(cash_w)
    return head + (f", cash {share_pct(c)}." if c is not None and c >= 0.005 else ".")


def _report_md(root: Path, slot: str, stem: str) -> str | None:
    lay = Layout(root, slot)
    return f"{lay.report_rel}/{stem}.md" if (lay.report_dir / f"{stem}.md").exists() else None


def _prev_report(root: Path, slot: str, d: date) -> dict | None:
    rd = Layout(root, slot).report_dir
    names = sorted(p.name for p in rd.glob("????-??-??.json") if p.stem < str(d)) if rd.is_dir() else []
    return _read(rd / names[-1]) if names else None


def _blank_day(report: str | None) -> dict[str, Any]:
    return {"report": report, "unusual": [], "sent": 0, "full": 0, "partial": 0, "zero": 0, "zero_paper": 0,
            "po_sent": 0, "po_full": 0, "po_short": 0, "clipped": False,
            "bootstrap": False, "change": None, "spy_day": None, "holds": None, "lab": False}


def paper_day(root: Path, slot, d: date) -> dict[str, Any]:
    """What a trading account did on day `d`: its morning report (reports/<slot>/<d>.json) plus the monitor's
    after-close broker view (health/<slot>.json `today_broker` and `metrics.holdings`), when present."""
    lay = Layout(root, slot.name)
    rep = _read(lay.report_dir / f"{d}.json")
    hb = _read(lay.health_path) or {}
    hb = hb if hb.get("day") == str(d) else {}
    tb = hb.get("today_broker") or {}
    out = _blank_day(_report_md(root, slot.name, str(d)))
    eq, last = _fin(tb.get("equity")), _fin(tb.get("last_equity"))
    if eq is not None and last:
        out["change"] = eq / last - 1
    out["spy_day"] = _fin((tb.get("day_returns") or {}).get("SPY"))
    if rep is None:
        out["did"] = "No trading report for today"
        return out | _holdings(hb, None, {})
    sent = [o for o in rep.get("orders") or [] if str(o.get("status", "")).startswith(SENT)]
    fills_known = isinstance(tb.get("orders"), list) and bool(tb["orders"])
    by_cid = {o.get("client_order_id"): o for o in tb.get("orders") or []}
    buys: dict[str, tuple[float, float]] = {}
    sells: dict[str, tuple[float, float]] = {}
    filled: dict[str, float] = {}
    # the post-open pass (~09:45 ET day limits completing the legs the opening auction left: execution/postopen.py)
    po_rep = _read(lay.report_dir / f"{d}{PO_SUFFIX}.json") or {}
    po_sent = [o for o in po_rep.get("orders") or [] if str(o.get("status", "")).startswith(SENT)] \
        if po_rep.get("mode", "execute") == "execute" else []
    for o in [*sent, *po_sent]:
        post = o in po_sent
        q, px = _fin(o.get("qty")) or 0.0, _fin(o.get("est_price")) or 0.0
        fq = q
        if fills_known:
            info = by_cid.get(o.get("client_order_id")) or {}
            fq = _fin(info.get("filled_qty")) or 0.0
            px = _fin(info.get("filled_avg_price")) or px
            k = "full" if fq >= q - 1e-9 else "partial" if fq > 1e-9 else "zero"
            if post:
                out["po_full" if k == "full" else "po_short"] += 1
            else:
                out[k] += 1
                if k == "zero" and paper_artifact(o.get("tif"), info.get("status"), q, fq):
                    out["zero_paper"] += 1           # Alpaca paper expired an auction order: no real auction
        buy = str(o.get("side", "")).lower() == "buy"
        book = buys if buy else sells
        q0, n0 = book.get(o["symbol"], (0.0, 0.0))
        book[o["symbol"]] = (q0 + fq, n0 + fq * px)
        filled[o["symbol"]] = filled.get(o["symbol"], 0.0) + (fq if buy else -fq)
    out["sent"], out["po_sent"] = len(sent), len(po_sent)
    reason = rep.get("trade_reason")
    out["bootstrap"] = reason == "bootstrap"
    verbs = ("bought", "sold") if fills_known else ("sent orders to buy", "sent orders to sell")
    parts = [x for x in (trade_words(buys, verbs[0]), trade_words(sells, verbs[1])) if x]
    if (sent or po_sent) and parts:
        did = "; ".join(parts)
        did = f"First day: {did}" if out["bootstrap"] else did[:1].upper() + did[1:]
        if not fills_known:
            did += "; fill results arrive with the next check"
        elif out["full"] == len(sent) and not po_sent:
            did += f"; {'the order' if len(sent) == 1 else 'all orders'} filled"
        else:
            did += f"; {out['full']} of {len(sent)} {'opening ' * bool(po_sent)}orders filled in full"
            if po_sent:
                did += f"; {out['po_full']} of {len(po_sent)} filled in full after the open"
    elif sent:
        did = "Sent orders, but none filled"
    elif rep.get("status") in RUN_WORDS:
        did = RUN_WORDS[rep["status"]]
    else:
        did = "No trades needed today"
    out["did"] = did
    u = out["unusual"]
    if out["partial"]:
        u.append(f"{out['partial']} order{'s' * (out['partial'] != 1)} only partly filled (the paper broker fills "
                 "part of some opening orders); "
                 + ("the post-open pass placed the rest again after the open." if po_sent
                    else "the rest is retried next trading day."))
    if out["zero_paper"]:
        n = out["zero_paper"]
        u.append(f"{n} opening order{'s' * (n != 1)} expired unfilled (the paper broker has no real opening "
                 "auction); " + (f"the post-open pass placed {'it' if n == 1 else 'them'} again after the open."
                                 if po_sent else "retried next trading day."))
    if out["zero"] - out["zero_paper"]:
        n = out["zero"] - out["zero_paper"]
        u.append(f"{n} order{'s' * (n != 1)} didn't fill because the price was outside the allowed range; "
                 "retried next trading day.")
    if out["po_short"]:
        n = out["po_short"]
        u.append(f"{n} post-open order{'s' * (n != 1)} didn't fill in full; retried next trading day.")
    if rep.get("bp_clipped") or any("buying-power clip" in str(x.get("reason", "")) for x in rep.get("skipped") or []):
        if topped_up(Layout(root, slot.name).report_dir, str(d)):     # B2 (rehearsal 2026-11-02)
            u.append("Some buys were trimmed to stay within its cash before the open; the rest was bought after "
                     "the open, still within cash.")
        else:
            out["clipped"] = True
            u.append("Some buys were trimmed to stay within its cash; the rest is bought next trading day.")
    if reason == "repair":
        prev = _prev_report(root, slot.name, d) or {}
        when = nice_day(prev["fill_date"]) if prev.get("fill_date") else "the last trade"
        u.append(f"Topped up the buys trimmed on {when} to stay within cash." if prev.get("bp_clipped")
                 else f"Finished the trade from {when} (retried what hadn't filled).")
    if reason == "raise_cash":
        u.append("Sold a little to bring cash back above zero (fills came in slightly over budget).")
    if rep.get("kill_switch"):
        u.append(f"Safety switch is set to \"{rep['kill_switch']}\".")
    return out | _holdings(hb, rep, filled)


def _holdings(hb: dict, rep: dict | None, filled: dict[str, float]) -> dict[str, Any]:
    """Weights after today's trades: the monitor's broker view if it has one, else the report plus today's fills."""
    h = (hb.get("metrics") or {}).get("holdings") or {}
    if h.get("source") == "broker" and isinstance(h.get("weights"), dict):
        return {"holds": holdings_words(h["weights"], h.get("cash_weight"))}
    eq = _fin((rep or {}).get("account", {}).get("equity")) if rep else None
    if not eq:
        return {"holds": None}
    px = {s: _fin(p.get("price")) for s, p in (rep.get("positions") or {}).items()}
    qty = {s: _fin(p.get("qty")) or 0.0 for s, p in (rep.get("positions") or {}).items()}
    for o in rep.get("orders") or []:
        if px.get(o["symbol"]) is None:
            px[o["symbol"]] = _fin(o.get("est_price"))
    for s, q in filled.items():
        qty[s] = qty.get(s, 0.0) + q
    w = {s: q * (px.get(s) or 0.0) / eq for s, q in qty.items() if q > 1e-9}
    return {"holds": holdings_words(w, 1 - sum(w.values()))}


def lab_day(root: Path, slot, d: date) -> dict[str, Any]:
    """What a day-trade lab did on day `d` (state/<slot>/daylab.json): sold the last buys at the open, bought at
    the close."""
    st = _read(Layout(root, slot.name).state_dir / "daylab.json") or {}
    orders = [o for o in st.get("orders") or [] if isinstance(o, dict) and o.get("symbol")]
    out = _blank_day(_report_md(root, slot.name, f"{d}-pm") or _report_md(root, slot.name, f"{d}-am"))
    out |= {"lab": True, "lab_costs": [], "trips": [],
            "unusual": ["Day-trade lab: it buys at the close and sells the next morning, to learn what overnight "
                        "trades really cost."]}
    today = [o for o in orders if o.get("session") == str(d) and o.get("submitted")]
    exits = [o for o in today if o.get("kind") == "exit"]
    entries = [o for o in today if o.get("kind") == "entry"]

    def legs(rows: list[dict]) -> dict[str, tuple[float, float]]:
        b: dict[str, tuple[float, float]] = {}
        for o in rows:
            q = _fin(o.get("filled_qty")) or 0.0
            q0, n0 = b.get(o["symbol"], (0.0, 0.0))
            b[o["symbol"]] = (q0 + q, n0 + q * (_fin(o.get("fill_px")) or 0.0))
        return b

    for o in today:
        q, fq = _fin(o.get("qty")) or 0.0, _fin(o.get("filled_qty")) or 0.0
        out["sent"] += 1
        out["full" if fq >= q - 1e-9 else "partial" if fq > 1e-9 else "zero"] += 1
        c = _fin(o.get("cost_bps"))
        if c is not None and fq > 0 and not o.get("late"):
            out["lab_costs"].append((c, fq * (_fin(o.get("fill_px")) or 0.0)))
    if orders:
        try:
            from alpha_bot.execution.daylab import trips
            out["trips"] = [t for t in trips(st) if t.get("exit_session") == str(d)]
        except Exception:  # noqa: BLE001 - presentation only: a malformed state just loses the P&L words
            out["trips"] = []
    parts = []
    sw = trade_words(legs(exits), "sold")
    if sw:
        pnl = sum(_fin(t.get("paper_pnl")) or 0.0 for t in out["trips"])
        hold = f" ({'+' if pnl >= 0 else '-'}${abs(pnl):,.0f} on the overnight hold)" if out["trips"] else ""
        parts.append(f"{sw} at this morning's open{hold}")
    if entries:
        later = sorted({o["exit_session"] for o in entries if o.get("exit_session")})
        tail = f"to sell on {nice_day(later[0])}" if later else "to sell at the next open"
        bw = trade_words(legs(entries), "bought")
        parts.append(f"{bw} at the close, {tail}" if bw else f"placed orders to buy at the close, {tail}")
    did = ("; ".join(parts) if parts else "No overnight trade today (its signals said stay in cash)" if st
           else "No lab record for today")
    if today and out["full"] == out["sent"]:
        did += "; all orders filled"
    out["did"] = did[:1].upper() + did[1:]
    if out["partial"]:
        out["unusual"].append(f"{out['partial']} order{'s' * (out['partial'] != 1)} only partly filled; the lab "
                              "sells whatever it got at the next open.")
    if out["zero"]:
        out["unusual"].append(f"{out['zero']} order{'s' * (out['zero'] != 1)} didn't fill (or hasn't yet).")
    if any(o.get("late") for o in exits):
        out["unusual"].append("Sold later than planned this morning (kept out of the cost study).")
    pts = []
    for k, v in sorted((st.get("equity_log") or {}).items()):
        x = _fin(v.get("pm", v.get("am")) if isinstance(v, dict) else v)
        if x is not None:
            pts.append((k, x))
    now_eq = next((x for k, x in pts if k == str(d)), None)
    prev_eq = next((x for k, x in reversed(pts) if k < str(d)), None)
    if now_eq is not None and prev_eq:
        out["change"] = now_eq / prev_eq - 1
    held: dict[str, float] = {}
    for o in orders:
        fq = _fin(o.get("filled_qty"))
        if o.get("kind") == "entry" and fq:
            left = fq - sum(_fin(x.get("filled_qty")) or 0.0 for x in orders
                            if x.get("kind") == "exit" and x.get("lot") == o.get("cid"))
            if left > 1e-9:
                held[o["symbol"]] = held.get(o["symbol"], 0.0) + left * (_fin(o.get("fill_px")) or 0.0)
    eq = now_eq or (pts[-1][1] if pts else None)
    if eq:
        w = {s: v / eq for s, v in held.items()}
        out["holds"] = holdings_words(w, 1 - sum(w.values()), "Holds overnight:")
    return out


def health_words(r: dict, entry: dict) -> str:
    if entry.get("monitor_missing"):
        return "Health: today's check didn't report in; it runs again next trading day."
    if r["attention"]:
        detail = entry.get("open_alerts_detail") or []
        what = (detail[0].get("title") or detail[0].get("id")) if detail else \
            (entry.get("open_alerts") or ["a check"])[0]
        return f"Health: ⚠️ {what}; the bot is fixing it."
    return "Health: all good."


def execution_rows(root: Path, slot: str, d: date) -> list[tuple[float, float]]:
    """(bp worse than the official open, notional) per fill of day `d` from the optional execution telemetry
    reports/<slot>/execution.csv. Column names are matched loosely; a missing or unreadable file gives []."""
    p = Layout(root, slot).report_dir / EXECUTION_CSV
    if not p.exists():
        return []
    try:
        df = pd.read_csv(p)
        cols = {str(c).lower(): c for c in df.columns}
        dc = next((cols[c] for c in EXEC_DATE if c in cols), None)
        if dc is None:
            return []
        df = df[df[dc].astype(str).str[:10] == str(d)]
        bc = next((cols[c] for c in EXEC_BPS if c in cols), None)
        if bc is not None:
            bps = pd.to_numeric(df[bc], errors="coerce")
        else:
            fc = next((cols[c] for c in ("fill_price", "filled_avg_price", "fill_px") if c in cols), None)
            oc = next((cols[c] for c in ("official_open", "open", "open_price") if c in cols), None)
            if fc is None or oc is None or "side" not in cols:
                return []
            sign = df[cols["side"]].astype(str).str.lower().map({"buy": 1.0, "sell": -1.0})
            bps = (pd.to_numeric(df[fc], errors="coerce") / pd.to_numeric(df[oc], errors="coerce") - 1) * 1e4 * sign
        nc = next((cols[c] for c in EXEC_NOTIONAL if c in cols), None)
        notional = pd.to_numeric(df[nc], errors="coerce") if nc is not None else pd.Series(1.0, index=df.index)
        return [(float(b), abs(float(n)) if math.isfinite(n) else 0.0)
                for b, n in zip(bps, notional, strict=True) if math.isfinite(b)]
    except Exception:  # noqa: BLE001 - optional telemetry: unreadable means skipped
        return []


def _wavg(rows: list[tuple[float, float]]) -> float:
    tot = sum(n for _, n in rows)
    return sum(b * n for b, n in rows) / tot if tot > 0 else sum(b for b, _ in rows) / len(rows)


def bps_words(b: float) -> str:
    return f"{abs(b):.1f} basis points ({abs(b) / 100:.2f}%) {'worse' if b > 0 else 'better'} than"


def today_lines(root: Path, cfg, rows: list[dict], entries: dict, d: date) -> list[str]:
    """'Today': one plain-English line per account, then what the day's data taught us."""
    facts: dict[str, dict] = {}
    for r in rows:
        slot = cfg.slots[r["slot"]]
        if r["emoji"] != NOT_STARTED[0]:
            facts[r["slot"]] = (lab_day if slot.role == "daylab" else paper_day)(root, slot, d)
    spy = next((f["spy_day"] for f in facts.values() if f.get("spy_day") is not None), None)
    ctrl = next((r["slot"] for r in rows if r["role"] == CONTROL_ROLE), None)
    ctrl_day = (facts.get(ctrl) or {}).get("change")
    L = [f"## Today ({nice_day(d)})", "",
         "_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._", ""]
    for r in rows:
        f = facts.get(r["slot"])
        if f is None:
            s = cfg.slots[r["slot"]].since
            L.append(f"- {r['emoji']} **{r['name']}**: not trading yet" + (f"; starts {nice_day(s)}." if s and s > d
                                                                            else "."))
            continue
        bits = [f["did"] + "."] + ([f["holds"]] if f.get("holds") else [])
        if f.get("change") is not None:
            ref = ([f"S&P 500 {pct(spy)}"] if spy is not None else []) + \
                  ([f"control {pct(ctrl_day)}"] if r["slot"] != ctrl and ctrl_day is not None else [])
            bits.append(f"Today {pct(f['change'])}" + (f" ({', '.join(ref)})." if ref else "."))
        bits += f["unusual"] + [health_words(r, entries.get(r["slot"]) or {})]
        if f.get("report"):
            bits.append(f"[Today's report]({f['report']})")
        L.append(f"- {r['emoji']} **{r['name']}**: " + " ".join(bits))
    L += ["", "### What we learned today", ""] + [f"- {b}" for b in learned_today(root, rows, facts, spy, ctrl, d)]
    return L


def learned_today(root: Path, rows: list[dict], facts: dict[str, dict], spy, ctrl, d: date) -> list[str]:
    """Short bullets computed from the day's data (fills, orders, the control account); never opinions."""
    names = {r["slot"]: r["name"] for r in rows}
    out: list[str] = []
    paper = {s: f for s, f in facts.items() if not f["lab"]}
    traded = [f for f in paper.values() if f["sent"]]
    if traded and all(f["bootstrap"] for f in traded):
        out.append("First trading day: the accounts bought their starting positions, so today's change is mostly "
                   "the market plus the cost of getting in. The daily numbers mean more from here on.")
    ex = {s: v for s in paper if (v := execution_rows(root, s, d))}
    if ex:
        allr = [x for v in ex.values() for x in v]
        line = (f"Fill quality: today's {len(allr)} fill{'s' * (len(allr) != 1)} came in on average "
                f"{bps_words(_wavg(allr))} the official opening price.")
        if len(ex) > 1:
            worst = max(ex, key=lambda s: _wavg(ex[s]))
            line += f" Least good: {names[worst]} ({_wavg(ex[worst]):+.1f} bp)."
        out.append(line + " The research assumes about 5 bp of cost per trade.")
    lab_c = [x for f in facts.values() for x in f.get("lab_costs", [])]
    if lab_c:
        out.append(f"Day-trade labs: their {len(lab_c)} fill{'s' * (len(lab_c) != 1)} came in on average "
                   f"{bps_words(_wavg(lab_c))} the official auction price.")
    trips_ = [t for f in facts.values() for t in f.get("trips", [])]
    gaps = [g for t in trips_ if (g := _fin(t.get("realism_gap_bps"))) is not None]
    if gaps:
        g = sum(gaps) / len(gaps)
        out.append(f"Overnight round trips closed today: {len(trips_)}. Paper results were {abs(g):.1f} bp "
                   f"{'below' if g < 0 else 'above'} what the official auction prices alone would give "
                   "(this gap is what the labs measure).")
    n = sum(f["sent"] for f in paper.values())
    if n:
        full, part, zero, zp, pos, pof = (sum(f.get(k, 0) for f in paper.values())
                                          for k in ("full", "partial", "zero", "zero_paper", "po_sent", "po_full"))
        clip = sum(f["clipped"] for f in paper.values())
        if full + part + zero:
            why = "" if not zp else ": paper has no real opening auction" if zp == zero else \
                f": {zp} because paper has no real opening auction"
            extra = ([f"{part} partly"] if part else []) + ([f"{zero} not at all{why}"] if zero else [])
            line = f"Orders: {full} of {n} filled in full{' at the open' * bool(pos)} across the trading accounts"
            if extra:
                line += f" ({', '.join(extra)}{'' if pos else '; retried next trading day'})"
            line += f"; the post-open pass then filled {pof} of {pos} in full." if pos else "."
        else:
            line = f"Orders: {n} sent across the trading accounts; fill results arrive with the next check."
        if clip:
            line += f" {clip} account{'s' * (clip != 1)} had buys trimmed to stay within cash (topped up next day)."
        out.append(line)
    cd = (facts.get(ctrl) or {}).get("change")
    if cd is not None and spy is not None:
        out.append(f"Cost of paper trading itself: the control account (plain S&P 500 through the same machinery) "
                   f"moved {pct(cd)} vs the S&P 500's {pct(spy)}, "
                   + ("practically no gap." if abs(cd - spy) < 5e-5 else f"a gap of {cd - spy:+.2%}."))
    if cd is not None:
        vs = {s: f["change"] - cd for s, f in paper.items() if s != ctrl and f.get("change") is not None}
        if len(vs) >= 2:
            best, worst = max(vs, key=vs.get), min(vs, key=vs.get)
            out.append(f"Best day vs the control: {names[best]} ({vs[best]:+.2%}); weakest: {names[worst]} "
                       f"({vs[worst]:+.2%}). One day is noise; the weekly review looks at trends.")
    return out or ["Nothing new yet: no trades or fills were recorded today."]


# ====================================================================== page
def render(root: Path, cfg, health: dict, now: datetime, repo_dir: Path | None = None,
           repo: str = DEFAULT_REPO) -> tuple[str, dict[str, str]]:
    """The dashboard markdown and its sparkline files ({relative path: svg})."""
    today = date.fromisoformat(health.get("day") or str(now.astimezone(NY).date()))
    ctrl = next((s for s in cfg.slots.values() if s.role == CONTROL_ROLE), None)
    ctrl_eq = equity_series(root, ctrl) if ctrl is not None else pd.Series(dtype=float)
    entries = health.get("slots") or {}
    rows = [slot_row(root, s, entries.get(s.name) or {}, ctrl_eq, today) for s in cfg.slots.values()]
    n, bad = len(rows), sum(r["attention"] for r in rows)
    waiting = sum(r["emoji"] == NOT_STARTED[0] for r in rows)
    svgs: dict[str, str] = {}
    for r in rows:
        svg = sparkline_svg(r["eq"], None if r["role"] == CONTROL_ROLE else ctrl_eq)
        if svg:
            svgs[f"{SVG_DIR}/{r['slot']}.svg"] = svg

    stamp = now.astimezone(NY)
    L = ["# alpha-bot dashboard", "",
         f"_Updated {nice_day(stamp.date())}, {nice_time(stamp)} ET. Paper money only: no real money is "
         "at risk._", ""]
    try:
        L += today_lines(root, cfg, rows, entries, today) + [""]
    except Exception as e:  # noqa: BLE001 - presentation only: an odd file must never cost Jeff the whole page
        L += [f"## Today ({nice_day(today)})", "", f"Today's summary couldn't be built ({type(e).__name__}); "
              "the rest of this page is current and the bot will look into it.", ""]
    L += ([f"## All {n} accounts healthy ✅"] if bad == 0
          else [f"## {bad} of {n} need{'s' * (bad == 1)} attention ⚠️ (the bot is fixing it)"])
    L.append("")
    if bad == 0:
        L.append("Nothing for you to do." + (f" {waiting} account{'s' * (waiting != 1)} haven't started trading "
                                               "yet." if waiting else ""))
    else:
        L.append("Nothing for you to do: each problem below already has an automatic fix running.")
    L += ["", "| | Account | Since start | vs S&P 500 |", "|:-:|:--|--:|--:|"]
    for r in rows:
        ex = r["return"] - r["spy"] if r["return"] is not None and r["spy"] is not None else None
        L.append(f"| {r['emoji']} | {r['name']} | {pct(r['return'])} | {pct(ex)} |")
    L += ["", "_\"vs S&P 500\" is the account's return minus the S&P 500's over the same days. "
              "Blue line = the account, gray = the control account._", "", "## The accounts", ""]
    for r in rows:
        drop = "none yet" if r["max_drop"] is not None and r["max_drop"] > -0.0005 else pct(r["max_drop"])
        L += [f"### {r['emoji']} {r['name']} ({account_word(r['slot'])})", ""]
        img = f"{SVG_DIR}/{r['slot']}.svg"
        L += ([f"![Trend for {r['name']}]({img})", ""] if img in svgs else [])
        L += [f"**Testing:** {r['what']}", "",
              "| Measure | Value |", "|:--|--:|",
              f"| Since start{' (' + nice_day(r['start']) + ')' if r['start'] else ''} | {pct(r['return'])} |"]
        if r.get("raw_return") is not None:
            L.append(f"| Paper broker's own figure | {pct(r['raw_return'])} |")
        L += [f"| S&P 500, same days{' (with dividends)' if r.get('raw_return') is not None else ''} | "
              f"{pct(r['spy'])} |",
              f"| vs control account | {'(is the control)' if r['role'] == CONTROL_ROLE else pct(r['vs_control'])} |",
              f"| Worst drop | {drop} |",
              f"| Status | {r['emoji']} {r['status']} |", "",
              f"**Note:** {r['comment']}", ""]
        if r.get("adjust_line"):            # monitor/paper_adjust.py: what paper leaves out, one line per slot
            a = r["adjust_line"]
            L += [f"**Paper vs a real account:** {a[:1].upper() + a[1:]}.", ""]
        if r.get("execution"):              # execution telemetry: 1 bp = 1 cent per $100 traded
            L += [f"**Order fills:** {r['execution'][:1].upper() + r['execution'][1:]}.", ""]
    road = road_to_real_money(repo_dir, root)
    if road:
        L += ["## Road to real money", ""] + road + [""]
    L += ["## What the bot learned this week", ""] + learned(repo_dir, root, repo, today) + [""]
    L += ["## GitHub Actions minutes", ""] + minutes(health, root) + [""]
    L += ["## Code version", ""] + release_lines(health) + [""]
    L += ["## Coming up", ""] + upcoming(now) + [""]
    wk = sorted((root / "reports" / "weekly").glob("????-??-??.md"))
    L += ["## More detail", ""]
    if wk:
        L.append(f"- [Latest weekly report]({'reports/weekly/' + wk[-1].name}) ({nice_day(wk[-1].stem)})")
    L += ["- [health.json](health.json): the machine-readable version of this page", ""]
    return "\n".join(L), svgs


def run_dashboard(root: Path | str, cfg, now: datetime | None = None, repo_dir: Path | None = REPO_ROOT,
                  repo: str | None = None, write: bool = True) -> dict[str, Any]:
    root = Path(root)
    now = now or datetime.now(NY)
    health = _read(root / "health.json")
    if not health:
        health = build_health(root, cfg, now.astimezone(NY).date())
    text, svgs = render(root, cfg, health, now, repo_dir, repo or os.environ.get("GITHUB_REPOSITORY")
                        or DEFAULT_REPO)
    if write:
        (root / SVG_DIR).mkdir(parents=True, exist_ok=True)
        for rel, svg in svgs.items():
            (root / rel).write_text(svg)
        (root / DASHBOARD).write_text(text)
    return {"text": text, "svgs": svgs}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--slots-file", default=None)
    p.add_argument("--repo-dir", default=str(REPO_ROOT), help="checkout holding research/reviews/")
    p.add_argument("--now", default=None, help="ISO timestamp (tests / replays)")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    from alpha_bot.execution.slots import load_slots

    now = datetime.fromisoformat(a.now) if a.now else datetime.now(NY)
    if now.tzinfo is None:
        now = now.replace(tzinfo=NY)
    out = run_dashboard(Path(a.root), load_slots(a.slots_file), now, Path(a.repo_dir), write=not a.dry_run)
    print(out["text"] if a.dry_run else f"[dashboard] wrote {DASHBOARD} + {len(out['svgs'])} sparkline(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
