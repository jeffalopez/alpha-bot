"""Jeff's one-page dashboard: ``DASHBOARD.md`` at the root of the paper-reports branch.

    python -m alpha_bot.monitor.dashboard --root <paper-reports> [--repo-dir .] [--now ISO] [--dry-run]

Runs right after ``monitor/combined.py`` in the daily monitor job (same job, one extra step) and
writes:

- ``DASHBOARD.md``: a top line ("All 9 accounts healthy ✅" or "N of 9 need attention (the bot is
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
            "days": days, "return": ret, "spy": perf.get("spy_return"), "vs_control": vc, "max_drop": mdd,
            "emoji": emoji, "status": word, "attention": attention,
            "comment": comment(slot, entry, ret, perf.get("spy_return"), days, not_started, today),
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
    L = [f"**{used:,.0f} of {cap:,.0f}** free minutes used this month ({used / cap:.0%}).", ""]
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
              f"| Since start{' (' + nice_day(r['start']) + ')' if r['start'] else ''} | {pct(r['return'])} |",
              f"| S&P 500, same days | {pct(r['spy'])} |",
              f"| vs control account | {'(is the control)' if r['role'] == CONTROL_ROLE else pct(r['vs_control'])} |",
              f"| Worst drop | {drop} |",
              f"| Status | {r['emoji']} {r['status']} |", "",
              f"**Note:** {r['comment']}", ""]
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
