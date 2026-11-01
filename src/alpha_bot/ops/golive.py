"""Go-live gate status: every gate in docs/GO_LIVE.md Part B, per live-money candidate. Read-only.

    PYTHONPATH=src .venv/bin/python scripts/go_live_status.py [--today YYYY-MM-DD] [--paper-root DIR]

For each candidate slot (slot1 B1, slot8 R4-1 core, slot5 R7-1 growth) it checks G1-G9 from the repo
(main checkout) and the paper-reports data, read through ``git show origin/paper-reports:<path>`` (or a
plain directory for tests). Each gate gets ✅ pass / ⏳ pending / ❌ failing now, the evidence, and the
earliest date a pending gate could pass (None when it depends on work or on Jeff, not on the calendar).

**This module never changes anything.** It reads files only: no broker calls, no network, no flags, no
orders, no git writes (``git show`` / ``git ls-tree`` only). G9 only *looks for* Jeff's dated approval
line in ISSUES.md; nothing here sets ``LIVE_TRADING_APPROVED`` or enables live trading. The only file
the CLI writes is the report itself (``reports/golive/status.json``).

Contracts this module reads (written by other tools; missing = pending):

- G1 forward exam: ``scripts/forward_exam.py`` may expose ``golive_verdict(slot, *, repo_dir, today)``
  returning ``{"verdict": "PASS"|"FAIL"|"PENDING", "evidence": str, "earliest": "YYYY-MM-DD"|None}``.
  Without it, a committed verdict file ``reports/forward_exam/*.json`` with ``{"slot", "verdict"}`` is
  used; without either, the gate is pending until the session-126 verdict (prereg §8).
- G7: ``config/live.json`` (``capital_cap``) and ``reports/live/*.json`` dry-run reports with
  ``{"read_only_check": {"ok": true}, "plan_matches_paper": true}``.
- Written explanations of bad fills / missed fills (G3, G6): the order's ``client_order_id`` named in
  ISSUES.md or ``reports/golive/explanations.md``.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol

PASS, PENDING, FAIL = "pass", "pending", "fail"
ICON = {PASS: "✅", PENDING: "⏳", FAIL: "❌"}
PAPER_REF = "origin/paper-reports"
STATUS_PATH = "reports/golive/status.json"
EXPLANATIONS = "reports/golive/explanations.md"

# GO_LIVE Part B thresholds (copied, never tuned here).
G3_SESSIONS, G3_REBALANCES, G3_COLLAR_SESSIONS = 63, 3, 21
G3_TE_MAX, G3_GAP_MAX, G3_BREAK_MAX, G3_BREAK_WINDOW = 0.01, 0.005, 0.02, 5
G3_SLIP_MEAN_BPS, G3_SLIP_SINGLE_BPS = 5.0, 25.0
G4_DIGESTS = 4
G5_DRAG_BPS, G5_TE_BPS = 25.0, 30.0
G6_SESSIONS = 21
EXAM_SESSION = 126            # research/prereg/forward_exam_2026-11.md §8
RECOMMENDED_AMOUNT = 5000.0   # GO_LIVE Part A / G (Claude's recommendation; Jeff decides)

GATE_NAMES = {
    "G1": ("Holdout or forward exam pass", "Passed its paper exam"),
    "G2": ("Reliability suite", "Safety tests all pass"),
    "G3": ("Paper shadow ≥ 63 sessions", "3 months of paper trading match the model"),
    "G4": ("Monitor green ≥ 4 weekly digests", "4 clean weekly reports in a row"),
    "G5": ("Small-account sim at the approved amount", "Works at the amount you pick"),
    "G6": ("Protective orders ≥ 21 sessions", "Protective orders used for a month"),
    "G7": ("Key isolation, caps, read-only live check", "Real-money account set up and locked down"),
    "G8": ("Fresh facts (re-verify dates)", "Broker facts are up to date"),
    "G9": ("Jeff's dated approval", "Your dated \"go\""),
}


@dataclass(frozen=True)
class Candidate:
    slot: str
    label: str
    strategy: str
    name: str


CANDIDATES = (Candidate("slot1", "B1", "spy_voltarget", "Main: S&P 500 + risk dial"),
              Candidate("slot8", "R4-1 core", "core_portfolio", "Balanced fund mix"),
              Candidate("slot5", "R7-1 growth", "core_growth", "Growth mix, 3x funds"))


@dataclass
class Gate:
    id: str
    status: str
    evidence: str
    earliest: str | None = None        # ISO date a pending gate can pass at the soonest
    note: str = ""                     # what else it waits on (work, Jeff, market events)

    @property
    def name(self) -> str:
        return GATE_NAMES[self.id][0]

    @property
    def plain(self) -> str:
        return GATE_NAMES[self.id][1]


# ====================================================================== sources (read-only)
class Source(Protocol):
    def read(self, rel: str) -> str | None: ...
    def list(self, prefix: str) -> list[str]: ...


class DirSource:
    """Files under a directory (tests, or a paper-reports checkout)."""

    def __init__(self, root: Path | str):
        self.root = Path(root)

    def read(self, rel: str) -> str | None:
        p = self.root / rel
        try:
            return p.read_text() if p.is_file() else None
        except (OSError, UnicodeDecodeError):
            return None

    def list(self, prefix: str) -> list[str]:
        d = self.root / prefix
        if not d.is_dir():
            return []
        return sorted(str(p.relative_to(self.root)) for p in d.rglob("*") if p.is_file())


class GitSource:
    """Files of a git ref, via ``git ls-tree`` / ``git show`` only (never checks out or fetches)."""

    def __init__(self, repo: Path | str, ref: str = PAPER_REF, git: str = "git"):
        self.repo, self.ref, self.git = Path(repo), ref, git
        self._names: list[str] | None = None
        self.error: str | None = None

    def _run(self, *args: str) -> str | None:
        try:
            r = subprocess.run([self.git, "-C", str(self.repo), *args], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            self.error = f"{type(e).__name__}: {e}"
            return None
        return r.stdout if r.returncode == 0 else None

    def names(self) -> list[str]:
        if self._names is None:
            out = self._run("ls-tree", "-r", "--name-only", self.ref)
            if out is None:
                self.error = self.error or f"git ref {self.ref} not readable"
            self._names = sorted(out.splitlines()) if out else []
        return self._names

    def read(self, rel: str) -> str | None:
        return self._run("show", f"{self.ref}:{rel}") if rel in set(self.names()) else None

    def list(self, prefix: str) -> list[str]:
        pre = prefix.rstrip("/") + "/"
        return [n for n in self.names() if n.startswith(pre)]


def _json(src: Source, rel: str) -> dict | None:
    t = src.read(rel)
    if t is None:
        return None
    try:
        v = json.loads(t)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


# ====================================================================== calendar
def _holidays() -> set[date]:
    from alpha_bot.monitor.records import NYSE_HOLIDAYS
    return NYSE_HOLIDAYS


def is_session(d: date) -> bool:
    return d.weekday() < 5 and d not in _holidays()


def nth_session_after(d: date, n: int) -> date:
    """The n-th NYSE session strictly after d (n <= 0 returns d)."""
    while n > 0:
        d += timedelta(days=1)
        if is_session(d):
            n -= 1
    return d


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _d(s: Any) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


# ====================================================================== the evidence for one slot
@dataclass
class SlotData:
    cand: Candidate
    since: date | None
    collar_cfg: str | None
    reports: dict[str, dict] = field(default_factory=dict)   # day -> executed report
    state: dict = field(default_factory=dict)
    weekly: dict[str, str] = field(default_factory=dict)     # day -> digest text
    open_alerts: list[dict] = field(default_factory=list)
    resolved_alerts: list[dict] = field(default_factory=list)
    health: dict | None = None

    @property
    def days(self) -> list[str]:
        return sorted(self.reports)

    @property
    def day0(self) -> date | None:
        """Forward clock day 0: the first fill session (prereg §4), else the scheduled start."""
        return _d(self.days[0]) if self.days else self.since

    @property
    def sessions_done(self) -> int:
        d0 = self.day0
        return sum(1 for k in self.days if d0 and _d(k) and _d(k) > d0)


REPORT_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.(json|md)$")


def load_slot(src: Source, cand: Candidate, slots_cfg: dict) -> SlotData:
    s = (slots_cfg.get("slots") or {}).get(cand.slot) or {}
    sd = SlotData(cand, _d(s.get("since")), s.get("order_policy"))
    for rel in src.list(f"reports/{cand.slot}"):
        base = rel.rsplit("/", 1)[-1]
        if rel.count("/") == 2 and REPORT_NAME.match(base) and base.endswith(".json"):
            r = _json(src, rel)
            if r and r.get("mode") == "execute" and r.get("strategy", cand.strategy) == cand.strategy:
                sd.reports[base[:-5]] = r
    sd.state = _json(src, f"state/{cand.slot}/{cand.strategy}.json") or {}
    for rel in src.list(f"reports/weekly/{cand.slot}"):
        base = rel.rsplit("/", 1)[-1]
        if REPORT_NAME.match(base) and base.endswith(".md"):
            sd.weekly[base[:-3]] = src.read(rel) or ""
    for rel in src.list(f"alerts/{cand.slot}"):
        a = _json(src, rel) if rel.endswith(".json") else None
        if a is None:
            continue
        (sd.resolved_alerts if "/resolved/" in rel else sd.open_alerts).append(a)
    sd.health = _json(src, f"health/{cand.slot}.json")
    return sd


# ====================================================================== the gates
def g1(sd: SlotData, repo: Path, today: date, exam: Callable[..., dict | None]) -> Gate:
    rows = []
    p = repo / "research" / "holdout_log.csv"
    if p.is_file():
        rows = [r for r in csv.DictReader(io.StringIO(p.read_text())) if r.get("strategy") == sd.cand.strategy]
    passed = [r for r in rows if str(r.get("pass") or r.get("verdict") or "").strip().lower() in ("1", "true", "pass")]
    if passed:
        return Gate("G1", PASS, f"holdout look #{passed[-1].get('look_number')} passed (research/holdout_log.csv)")
    hold = (f"holdout look #{rows[-1].get('look_number')} failed (GO_LIVE G1 amendment); path = forward exam"
            if rows else "no holdout look; path = forward exam")
    exam_day = nth_session_after(sd.day0, EXAM_SESSION) if sd.day0 else None
    earliest = nth_session_after(exam_day, 1) if exam_day else None
    v = None
    try:
        v = exam(sd.cand.slot, repo_dir=repo, today=today)
    except Exception as e:  # noqa: BLE001 - a broken evaluator means "pending", never a pass
        hold += f"; forward-exam evaluator error ({type(e).__name__})"
    verdict = str((v or {}).get("verdict") or "PENDING").upper()
    ev = (v or {}).get("evidence") or ""
    if verdict == "PASS":
        return Gate("G1", PASS, f"forward exam PASS. {ev}".strip())
    if verdict == "FAIL":
        return Gate("G1", FAIL, f"forward exam FAIL (permanent for this form, prereg §9). {ev}".strip())
    e2 = _d((v or {}).get("earliest")) or earliest
    sess = f"session {sd.sessions_done} of {EXAM_SESSION}"
    return Gate("G1", PENDING, f"{hold}; forward exam not taken yet ({sess}, verdict at session {EXAM_SESSION}"
                               f"{' = ' + _iso(exam_day) if exam_day else ''}). {ev}".strip(), _iso(e2),
                "single-shot verdict after an independent audit")


def default_exam(slot: str, *, repo_dir: Path, today: date) -> dict | None:
    """The forward-exam interface: scripts/forward_exam.py's ``golive_verdict`` if it exists, else a
    committed verdict under reports/forward_exam/, else None (= pending)."""
    script = Path(repo_dir) / "scripts" / "forward_exam.py"
    if script.is_file():
        spec = importlib.util.spec_from_file_location("_forward_exam_for_golive", script)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fn = getattr(mod, "golive_verdict", None)
            if callable(fn):
                return fn(slot, repo_dir=Path(repo_dir), today=today)
    d = Path(repo_dir) / "reports" / "forward_exam"
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            v = json.loads(p.read_text())
        except ValueError:
            continue
        if isinstance(v, dict) and v.get("slot") == slot and v.get("verdict"):
            return {"verdict": v["verdict"], "evidence": f"reports/forward_exam/{p.name}"}
    return None


def g2(sd: SlotData, repo: Path) -> Gate:
    tests = repo / "tests"
    texts = {p.name: p.read_text(errors="ignore") for p in tests.glob("test_*.py")
             if p.name != "test_golive.py"} if tests.is_dir() else {}     # this checker's own tests name the words
    missing = [n for n in ("test_execution.py", "test_orders_policy.py") if n not in texts]
    if not any("small_account" in t for t in texts.values()):
        missing.append("small-account tests")
    live_drills = any("paper=False" in t and "LIVE_ENABLED" in t for t in texts.values())
    st = (sd.health or {}).get("selftest") or {}
    rc, drc = st.get("tests_rc"), st.get("dryrun_rc")
    when = (sd.health or {}).get("day") or "?"
    if rc not in (None, 0) or drc not in (None, 0):
        return Gate("G2", FAIL, f"monitor self-test on {when}: pytest rc={rc}, dry-run rc={drc}", None,
                    "the monitor's self-heal reruns it; must be green on the go-live commit")
    parts = [f"monitor self-test {when}: pytest rc={rc}, dry-run rc={drc}" if st else "no monitor self-test yet"]
    if missing:
        parts.append("missing: " + ", ".join(missing))
    if not live_drills:
        parts.append("live-path drills (GO_LIVE Part F hook 8: live key missing, cap mismatch, LIVE_ENABLED unset)"
                     " not built yet")
    if st and not missing and live_drills:
        return Gate("G2", PASS, "; ".join(parts) + "; re-run pytest + ruff on the go-live commit")
    return Gate("G2", PENDING, "; ".join(parts), None, "needs the live code path and its drills (work, not time)")


def _explained(text: str, *keys: str) -> bool:
    return any(k and k in text for k in keys)


def g3(sd: SlotData, today: date, explain: str) -> Gate:
    n, days = sd.sessions_done, sd.days
    decs = sd.state.get("decisions") or []
    rebal = sum(1 for d in decs if d.get("trade") and d.get("fill_date") in sd.reports)
    tail = _collar_tail(sd)
    bad: list[str] = []
    gaps = [((sd.reports[k].get("performance") or {}).get("tracking") or {}).get("cumulative_gap") for k in days]
    gaps = [g for g in gaps if isinstance(g, int | float)]
    tr = ((sd.reports[days[-1]].get("performance") or {}).get("tracking") or {}) if days else {}
    te, gap = tr.get("te_annualized"), tr.get("cumulative_gap")
    if isinstance(te, int | float) and te > G3_TE_MAX:
        bad.append(f"tracking error {te:.2%}/yr > 1.00%")
    if isinstance(gap, int | float) and abs(gap) > G3_GAP_MAX:
        bad.append(f"cumulative gap {gap:+.2%} outside ±0.50%")
    series = [0.0] + gaps
    jump = max((abs(series[i] - series[i - G3_BREAK_WINDOW]) for i in range(G3_BREAK_WINDOW, len(series))),
               default=0.0)
    if jump > G3_BREAK_MAX:
        bad.append(f"5-session gap break {jump:.2%} > 2.00%")
    fills = [f for f in sd.state.get("shadow_fills") or [] if isinstance(f.get("slippage_bps"), int | float)]
    tot = sum(f.get("notional") or 0 for f in fills)
    wavg = sum((f.get("notional") or 0) * f["slippage_bps"] for f in fills) / tot if tot > 0 else None
    if wavg is not None and wavg > G3_SLIP_MEAN_BPS:
        bad.append(f"mean fill slippage {wavg:+.1f} bps > 5 bps")
    worse = [f for f in fills if f["slippage_bps"] > G3_SLIP_SINGLE_BPS]
    unexplained = [f for f in worse if not _explained(explain, f.get("client_order_id") or "")]
    if unexplained:
        bad.append(f"{len(unexplained)} fill(s) worse than 25 bps not explained in writing")
    ev = (f"{n}/{G3_SESSIONS} sessions, {rebal}/{G3_REBALANCES} rebalances, collar on last {tail}/{G3_COLLAR_SESSIONS};"
          f" TE {_p(te)}, gap {_p(gap, True)}, mean slippage {_b(wavg)} ({len(fills)} fills)")
    if bad:
        return Gate("G3", FAIL, ev + "; failing now: " + "; ".join(bad), None,
                    "must be fixed and explained before any proposal")
    if n >= G3_SESSIONS and rebal >= G3_REBALANCES and tail >= G3_COLLAR_SESSIONS and te is not None:
        return Gate("G3", PASS, ev)
    base = _d(days[-1]) if days else sd.day0
    need = max(G3_SESSIONS - n, G3_COLLAR_SESSIONS - tail, 0 if te is not None else 1)
    earliest = nth_session_after(base, need) if base else None
    note = (f"also needs {G3_REBALANCES - rebal} more executed rebalance(s), which depend on the strategy's signal"
            if rebal < G3_REBALANCES else "")
    return Gate("G3", PENDING, ev, _iso(earliest), note)


def _collar_tail(sd: SlotData) -> int:
    n = 0
    for k in reversed(sd.days):
        pol = sd.reports[k].get("order_policy_used") or sd.reports[k].get("order_policy") or {}
        if pol.get("mode") != "collar":
            break
        n += 1
    return n


def _p(x: Any, signed: bool = False) -> str:
    return "n/a" if not isinstance(x, int | float) else (f"{x:+.2%}" if signed else f"{x:.2%}")


def _b(x: Any) -> str:
    return "n/a" if not isinstance(x, int | float) else f"{x:+.1f} bps"


def _green(text: str) -> bool:
    return bool(re.search(r"\*\*Health:\*\*.*\bGREEN\b", text))


def g4(sd: SlotData, today: date) -> Gate:
    ds = [k for k in sorted(sd.weekly) if not sd.since or _d(k) >= sd.since]
    run: list[str] = []
    for k in ds:                                   # trailing run of consecutive weekly green digests
        consecutive = run and 5 <= (_d(k) - _d(run[-1])).days <= 9
        run = (run + [k] if consecutive else [k]) if _green(sd.weekly[k]) else []
    blocking = [a for a in sd.open_alerts if a.get("tier") in ("HALT_SAFE", "DEGRADE")]
    window_start = (_d(run[-G4_DIGESTS]) - timedelta(days=7)) if len(run) >= G4_DIGESTS else (sd.since or today)
    recent = [a for a in sd.resolved_alerts if _d(a.get("resolved_at")) and _d(a["resolved_at"]) >= window_start]
    no_cause = [a.get("id") for a in recent if not (a.get("cause") or a.get("suggested_cause"))]
    human = [a.get("id") for a in recent if str(a.get("resolved_by") or "").lower() == "human"]
    k = min(len(run), G4_DIGESTS)
    ev = f"{k}/{G4_DIGESTS} green weekly digests in a row" + (f" (latest {ds[-1]})" if ds else " (none yet)")
    ev += f"; open HALT_SAFE/DEGRADE alerts: {len(blocking)}"
    if blocking or human:
        why = [f"open {a.get('tier')} alert `{a.get('id')}`" for a in blocking]
        why += [f"alert `{i}` needed a human" for i in human]
        return Gate("G4", FAIL, ev + "; failing now: " + "; ".join(why), None,
                    "the 4-week count restarts after it clears")
    if no_cause:
        ev += f"; resolved without a cause: {', '.join(map(str, no_cause))}"
    if k >= G4_DIGESTS and not no_cause:
        return Gate("G4", PASS, ev)
    last = _d(run[-1]) if run else max(today - timedelta(days=1), (sd.since or today) - timedelta(days=1))
    nxt = last + timedelta(days=1)
    while nxt.weekday() != 4:
        nxt += timedelta(days=1)
    earliest = nxt + timedelta(weeks=G4_DIGESTS - k - 1) if k < G4_DIGESTS else today
    note = "each LOG alert of the period needs a written cause" if no_cause else ""
    return Gate("G4", PENDING, ev, _iso(earliest), note)


def _fractional_status(sd: SlotData) -> str | None:
    """'accepted' / 'rejected' from the paper orders' fractional legs, None if none sent yet."""
    rows = [o for r in sd.reports.values() for o in (r.get("orders") or []) if o.get("leg") == "f"]
    if any(str(o.get("broker_status") or o.get("status") or "").lower() == "rejected" for o in rows):
        return "rejected"
    ok = {"accepted", "new", "filled", "partially_filled", "pending_new"}
    if any(str(o.get("broker_status") or "").lower() in ok for o in rows):
        return "accepted"
    return None


def g5(sd: SlotData, repo: Path, amount: float | None, approved: bool = True) -> Gate:
    """At Jeff's approved amount, or (before G9) at the proposed cap in config/live.json; G7 then checks they match."""
    p = repo / "reports" / "live_readiness" / "scaling_results.json"
    try:
        rows = json.loads(p.read_text()).get("small_account") or []
    except (OSError, ValueError):
        rows = []
    frac = _fractional_status(sd)
    variant = {"accepted": "fractional", "rejected": "whole"}.get(frac or "")

    def row(v: str, cap: float) -> dict | None:
        return next((r for r in rows if r.get("strategy") == sd.cand.strategy and r.get("variant") == v
                     and float(r.get("capital") or 0) == float(cap)), None)

    def words(r: dict | None, v: str) -> tuple[bool | None, str]:
        if r is None:
            return None, f"{v}: not simulated"
        ok = r["drag_vs_research_bps"] <= G5_DRAG_BPS and r["te_vs_research_bps"] <= G5_TE_BPS
        return ok, (f"{v}: drag {r['drag_vs_research_bps']:+.1f} bps/yr, TE {r['te_vs_research_bps']:.1f} bps "
                    f"{'ok' if ok else 'too high'}")

    src = "reports/live_readiness/scaling_results.json"
    what = "" if approved else " (proposed in config/live.json; must equal Jeff's amount)"
    if amount is None:
        both = [words(row(v, RECOMMENDED_AMOUNT), v)[1] for v in ("fractional", "whole")]
        return Gate("G5", PENDING, f"no approved amount yet; at the recommended ${RECOMMENDED_AMOUNT:,.0f}: "
                                   + "; ".join(both) + f" ({src})", None, "needs Jeff's amount (G9)")
    if variant is None:
        res = [words(row(v, amount), v) for v in ("fractional", "whole")]
        return Gate("G5", PENDING, f"${amount:,.0f}{what}: " + "; ".join(w for _, w in res)
                    + "; order style unknown until paper shows fractional legs accepted or rejected", None,
                    "first paper fills decide fractional vs whole shares")
    ok, w = words(row(variant, amount), variant)
    if ok is None:
        return Gate("G5", PENDING, f"${amount:,.0f}{what} {w}: re-run scripts/scaling_playbook.py at that amount", None,
                    "needs a simulation at the approved amount")
    return Gate("G5", PASS if ok else FAIL, f"${amount:,.0f}{what} {w} ({src}; fractional legs {frac})")


def g6(sd: SlotData, repo: Path, explain: str) -> Gate:
    wired = all((repo / f).is_file() for f in ("src/alpha_bot/execution/orders_policy.py",
                                               "tests/test_orders_policy.py"))
    tail = _collar_tail(sd)
    missed = []
    for k in sd.days:
        for o in sd.reports[k].get("previous_orders") or []:
            if (o.get("order_type") == "limit" and o.get("status") != "filled"
                    and float(o.get("filled_qty") or 0) < float(o.get("qty") or 0)):
                missed.append(o.get("client_order_id") or k)
    unexplained = [c for c in missed if not _explained(explain, c)]
    ev = (f"collar policy configured: {sd.collar_cfg or 'no'}; engine wiring + tests: {'yes' if wired else 'no'}; "
          f"{tail}/{G6_SESSIONS} collared paper sessions; missed limit fills {len(missed)} "
          f"({len(unexplained)} unexplained)")
    if not wired or sd.collar_cfg != "collar":
        return Gate("G6", FAIL, ev, None, "collared orders must be on for this slot")
    if unexplained:
        return Gate("G6", FAIL, ev + ": " + ", ".join(unexplained[:5]), None,
                    "explain each missed fill (ISSUES.md or reports/golive/explanations.md)")
    if tail >= G6_SESSIONS:
        return Gate("G6", PASS, ev)
    base = _d(sd.days[-1]) if sd.days else sd.day0
    if not sd.days and base:
        base = base - timedelta(days=1)
        while not is_session(base):
            base -= timedelta(days=1)
    return Gate("G6", PENDING, ev, _iso(nth_session_after(base, G6_SESSIONS - tail)) if base else None)


def g7(repo: Path, amount: float | None) -> Gate:
    cfg = None
    p = repo / "config" / "live.json"
    if p.is_file():
        try:
            cfg = json.loads(p.read_text())
        except ValueError:
            return Gate("G7", FAIL, "config/live.json is not valid JSON")
    dry = []
    d = repo / "reports" / "live"
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            r = json.loads(f.read_text())
        except ValueError:
            continue
        if isinstance(r, dict) and (r.get("read_only_check") or {}).get("ok") and r.get("plan_matches_paper"):
            dry.append(f.name)
    if cfg is None and not dry:
        return Gate("G7", PENDING, "not set up: no config/live.json, no read-only live check under reports/live/",
                    None, "needs Jeff to set up the live account and key isolation (GO_LIVE Part C; GitHub Pro)")
    cap = (cfg or {}).get("capital_cap")
    parts = [f"config/live.json capital_cap={cap}" if cfg else "no config/live.json",
             f"read-only dry run(s): {', '.join(dry)}" if dry else "no successful read-only dry run"]
    if cfg and amount is not None and cap is not None and float(cap) != float(amount):
        return Gate("G7", FAIL, "; ".join(parts) + f"; cap ≠ approved ${amount:,.0f}")
    if cfg and dry and amount is not None and cap is not None:
        return Gate("G7", PASS, "; ".join(parts) + "; cap matches the approval")
    if cfg and dry and cap is not None:
        return Gate("G7", PASS, "; ".join(parts), None, "the cap is re-checked against Jeff's amount once G9 exists")
    return Gate("G7", PENDING, "; ".join(parts), None, "needs the full Part C setup and Jeff's amount")


def proposed_cap(repo: Path) -> float | None:
    try:
        cap = json.loads((repo / "config" / "live.json").read_text()).get("capital_cap")
        return float(cap) if cap is not None else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


REVERIFY = re.compile(r"Re-verify by:?\**\s*([0-9]{4}-[0-9]{2}-[0-9]{2})(?:[^\n;]*?;\s*([0-9]{4}-[0-9]{2}-[0-9]{2}))?")


def g8(repo: Path, today: date) -> Gate:
    p = repo / "research" / "topics" / "broker-alpaca-live.md"
    if not p.is_file():
        return Gate("G8", FAIL, "research/topics/broker-alpaca-live.md missing")
    dates = [_d(x) for m in REVERIFY.finditer(p.read_text()) for x in m.groups() if x]
    rp = repo / "RESEARCH.md"
    for line in (rp.read_text().splitlines() if rp.is_file() else []):
        if "broker-alpaca-live" in line and line.lstrip().startswith("|"):
            dates += [_d(x) for x in re.findall(r"\d{4}-\d{2}-\d{2}", line.rsplit("|", 2)[-2])]
    dates = [x for x in dates if x]
    if not dates:
        return Gate("G8", FAIL, "no re-verify dates found")
    first = min(dates)
    ev = f"{len(dates)} re-verify dates, the soonest {first} (broker-alpaca-live.md + RESEARCH.md index)"
    if first < today:
        return Gate("G8", FAIL, ev + ": stale, re-verify those facts", None, "a research refresh, not time")
    return Gate("G8", PASS, ev, None, f"goes stale after {first}: re-verify before any go-live after that")


# ---------------------------------------------------------------------- G9 (read-only)
APPROVAL = re.compile(r"^\s*-\s*(\d{4}-\d{2}-\d{2})\b.*(?:go[- ]live approv|approv\w* (?:go[- ]live|going live))", re.I)
AMOUNT = re.compile(r"\$\s?([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k\b)?", re.I)
ACCOUNT = re.compile(r"\b(taxable|roth ira|traditional ira|roth|ira)\b", re.I)


def find_approvals(issues_text: str) -> list[dict]:
    """Go-live approval lines in ISSUES.md → Decisions. Never writes anything.

    Expected shape (Jeff's words, dated): ``- 2027-05-10: **Go-live approval (Jeff):** B1 (slot1), $5,000,
    taxable, cash-only, co-owner consent: none needed. Jeff: "go".``
    """
    sec, out = False, []
    for line in issues_text.splitlines():
        if line.startswith("## "):
            sec = "decisions" in line.lower()
            continue
        m = APPROVAL.match(line) if sec else None
        if not m:
            continue
        a = AMOUNT.search(line)
        amt = float(a.group(1).replace(",", "")) * (1000 if a and a.group(2) else 1) if a else None
        acct = ACCOUNT.search(line)
        missing = [w for w, ok in (("amount", amt is not None), ("account type", acct is not None),
                                   ("cash-only", re.search(r"cash[- ]only", line, re.I)),
                                   ("co-owner consent", re.search(r"co-?owner", line, re.I)),
                                   ("Jeff's explicit \"go\"", re.search(r"jeff", line, re.I)
                                    and re.search(r"[\"“'*]go[\"”'*!.]", line, re.I)))
                   if not ok]
        out.append({"date": m.group(1), "amount": amt, "account": acct.group(1) if acct else None,
                    "missing": missing, "line": line.strip()[:300]})
    return out


def _applies(appr: dict, cand: Candidate) -> bool:
    line = appr["line"].lower()
    return any(t.lower() in line for t in (cand.slot, cand.strategy, cand.label.split()[0]))


def g9(cand: Candidate, approvals: list[dict]) -> tuple[Gate, float | None]:
    mine = [a for a in approvals if _applies(a, cand)]
    full = [a for a in mine if not a["missing"]]
    if full:
        a = max(full, key=lambda x: x["date"])
        ev = (f"ISSUES.md {a['date']}: ${a['amount']:,.0f}, {a['account']}, cash-only, co-owner consent, \"go\" "
              "(LIVE_TRADING_APPROVED is still set by hand, never here)")
        return Gate("G9", PASS, ev), a["amount"]
    if mine:
        a = max(mine, key=lambda x: x["date"])
        return Gate("G9", PENDING, f"approval line {a['date']} is missing: {', '.join(a['missing'])}", None,
                    "Jeff's decision"), None
    other = [a for a in approvals if not any(_applies(a, c) for c in CANDIDATES)]
    ev = "no dated go-live approval in ISSUES.md → Decisions"
    if other:
        ev += f" (an approval line on {other[-1]['date']} names no strategy/slot)"
    extra = " (plus his yes on leveraged ETFs for real money)" if cand.strategy == "core_growth" else ""
    return Gate("G9", PENDING, ev, None, f"Jeff's decision, asked only after G1-G8 pass{extra}"), None


# ====================================================================== put together
def evaluate(repo: Path | str, src: Source, today: date,
             exam: Callable[..., dict | None] = default_exam,
             candidates: tuple[Candidate, ...] = CANDIDATES) -> dict[str, Any]:
    import yaml

    repo = Path(repo)
    slots_cfg = yaml.safe_load((repo / "config" / "paper_slots.yml").read_text()) or {}
    issues = (repo / "ISSUES.md").read_text() if (repo / "ISSUES.md").is_file() else ""
    extra = repo / EXPLANATIONS
    explain = issues + ("\n" + extra.read_text() if extra.is_file() else "")
    approvals = find_approvals(issues)
    where = getattr(src, "ref", None) or str(getattr(src, "root", ""))
    out = {"generated_for": today.isoformat(), "paper_source": where,
           "paper_source_error": getattr(src, "error", None), "live_trading_enabled": False,
           "read_only": True, "candidates": []}
    for c in candidates:
        sd = load_slot(src, c, slots_cfg)
        gate9, amount = g9(c, approvals)
        size = amount if amount is not None else proposed_cap(repo)
        gates = [g1(sd, repo, today, exam), g2(sd, repo), g3(sd, today, explain), g4(sd, today),
                 g5(sd, repo, size, approved=amount is not None), g6(sd, repo, explain), g7(repo, amount),
                 g8(repo, today), gate9]
        n_pass = sum(g.status == PASS for g in gates)
        dated = [g.earliest for g in gates if g.status == PENDING and g.earliest]
        undated = [g.id for g in gates if g.status == PENDING and not g.earliest]
        failing = [g.id for g in gates if g.status == FAIL]
        out["candidates"].append({
            "slot": c.slot, "label": c.label, "strategy": c.strategy, "name": c.name,
            "day0": _iso(sd.day0), "sessions": sd.sessions_done, "passed": n_pass, "total": len(gates),
            "ready": n_pass == len(gates), "failing": failing, "waiting_on_work_or_jeff": undated,
            "earliest_calendar_date": max(dated) if dated else None,
            "gates": [{**asdict(g), "name": g.name, "plain": g.plain, "icon": ICON[g.status]} for g in gates]})
    return out


def render(status: dict) -> str:
    """Plain-English table for the terminal."""
    L = [f"Road to real money: go-live gates (docs/GO_LIVE.md Part B), as of {status['generated_for']}",
         "Read-only check. Nothing was changed and live trading stays OFF.", ""]
    if status.get("paper_source_error"):
        L += [f"Note: paper data unreadable ({status['paper_source_error']}); paper-based gates show as pending.", ""]
    for c in status["candidates"]:
        L.append(f"== {c['label']} ({c['slot']}, `{c['strategy']}`: {c['name']}): {c['passed']} of {c['total']} "
                 f"gates pass; paper session {c['sessions']} since day 0 {c['day0'] or 'n/a'}")
        for g in c["gates"]:
            when = f" | earliest {g['earliest']}" if g["earliest"] else ""
            note = f" ({g['note']})" if g["note"] else ""
            L.append(f"  {g['icon']} {g['id']} {g['plain']}: {g['evidence']}{when}{note}")
        if c["ready"]:
            L.append("  -> every gate passes: Claude may write the go-live proposal (still Jeff's call).")
        else:
            bits = []
            if c["earliest_calendar_date"]:
                bits.append(f"no sooner than {c['earliest_calendar_date']} on the calendar")
            if c["waiting_on_work_or_jeff"]:
                bits.append("also waiting on work or Jeff: " + ", ".join(c["waiting_on_work_or_jeff"]))
            if c["failing"]:
                bits.append("failing now: " + ", ".join(c["failing"]))
            L.append("  -> not ready: " + "; ".join(bits) + ".")
        L.append("")
    return "\n".join(L)
