"""Monthly "GitHub off" rehearsal (lesson L5, research/decisions.md): could the Mac fallback run a full trading day
alone? Pure judges only (standard library); `scripts/resilience_drill.py` gathers the facts read-only and prints
PASS / FAIL / SKIP per item. Nothing here trades, commits, pushes or changes a file.

Items (docs/GO_LIVE_PLAN.md, "Monthly GitHub-off rehearsal"): the DISABLE switch, every launchd agent in
ops/launchd/ loaded, launchd's interpreter (≥ 3.11, imports the code clone, xdist present), the self-test's speed
against the fallback's 15-minute limit, the calendar cache, the fallback's plan of every phase for a recent session
(its records are complete) and for the next one (every job would run), gh auth, and push access to paper-reports
(``git push --dry-run``).
"""
from __future__ import annotations

import json
import plistlib
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"
MIN_PYTHON = (3, 11)
SELFTEST_LIMIT_S = 15 * 60          # = ops/fallback.Fallback._selftest's timeout
SELFTEST_MARGIN = 0.5               # PASS only with half the limit to spare (L5: a 13-minute run in a 15-minute limit)
CAL_MAX_AGE_DAYS = 7                # = ops/fallback.CAL_CACHE_MAX_AGE_DAYS
REQUIRED_OPTIONAL_KINDS = ("archive",)   # fail-soft archives (monitor.yml) never fail the drill


@dataclass
class Item:
    name: str
    status: str
    detail: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def plist_labels(directory: Path) -> dict[str, list[str]]:
    """Label → ProgramArguments of every ops/launchd/*.plist (read only)."""
    out = {}
    for p in sorted(Path(directory).glob("*.plist")):
        d = plistlib.loads(p.read_bytes())
        out[d["Label"]] = list(d.get("ProgramArguments") or [])
    return out


_LAUNCHCTL = re.compile(r"^(\S+)\s+(\S+)\s+(\S+)\s*$")


def parse_launchctl(text: str) -> dict[str, tuple[str, str]]:
    """`launchctl list` → label → (pid or '-', last exit status)."""
    out = {}
    for line in text.splitlines()[0:]:
        m = _LAUNCHCTL.match(line.strip())
        if m and m.group(1) != "PID":
            out[m.group(3)] = (m.group(1), m.group(2))
    return out


def judge_agents(expected: list[str], loaded: dict[str, tuple[str, str]]) -> Item:
    missing = [x for x in expected if x not in loaded]
    if not expected:
        return Item("launchd agents loaded", FAIL, "no plist found in ops/launchd/")
    if missing:
        return Item("launchd agents loaded", FAIL, f"not loaded: {', '.join(missing)} (scripts/install_fallback.sh)")
    bad = [f"{x} last exit {loaded[x][1]}" for x in expected if loaded[x][1] not in ("0", "-")]
    return Item("launchd agents loaded", PASS, f"{len(expected)} of {len(expected)} loaded"
                + (f"; note: {', '.join(bad)}" if bad else ""))


def judge_python(version: tuple[int, int] | None, imported_from: str | None, code_src: str, has_xdist: bool,
                 seconds: float | None) -> Item:
    name = "launchd interpreter"
    if version is None:
        return Item(name, FAIL, "the plist's python did not start")
    if tuple(version) < MIN_PYTHON:
        return Item(name, FAIL, f"python {version[0]}.{version[1]} < {MIN_PYTHON[0]}.{MIN_PYTHON[1]} (L5)")
    if not imported_from or not imported_from.startswith(code_src):
        return Item(name, FAIL, f"alpha_bot imported from {imported_from!r}, not the code clone {code_src}")
    if not has_xdist:
        return Item(name, FAIL, "pytest-xdist missing: the self-test would run serially (~6 min)")
    return Item(name, PASS, f"python {version[0]}.{version[1]}, code clone, xdist"
                + (f"; import {seconds:.1f}s" if seconds is not None else ""))


def judge_selftest(rc: int | None, seconds: float | None, limit_s: int = SELFTEST_LIMIT_S,
                   quick: bool = False) -> Item:
    name = "self-test speed" if not quick else "self-test collection (quick)"
    if rc is None or seconds is None:
        return Item(name, FAIL, "did not run")
    if rc == 124 or seconds >= limit_s:
        return Item(name, FAIL, f"did not finish inside {limit_s // 60} min (a nightly run would be 'no result')")
    if rc != 0:
        return Item(name, FAIL, f"exit {rc} after {seconds:.0f}s")
    budget = 120 if quick else limit_s * SELFTEST_MARGIN
    if seconds > budget:
        return Item(name, FAIL, f"{seconds:.0f}s > {budget:.0f}s (needs half the {limit_s // 60}-min limit spare)")
    return Item(name, PASS, f"{seconds:.0f}s (limit {limit_s // 60} min)")


def calendar_rows(doc: dict) -> list[tuple[date, datetime, datetime]]:
    return [(date.fromisoformat(s["date"]), datetime.fromisoformat(s["open"]), datetime.fromisoformat(s["close"]))
            for s in doc.get("sessions") or []]


def judge_calendar(doc: dict | None, now: datetime) -> Item:
    """The cache answers when Alpaca can't: fresh (≤ 7 days) and covering today plus the next session."""
    name = "calendar cache"
    if not doc:
        return Item(name, FAIL, "calendar.json missing or unreadable")
    try:
        age = now - datetime.fromisoformat(doc["fetched_at"])
        end = date.fromisoformat(doc["end"])
        rows = calendar_rows(doc)
    except (KeyError, ValueError, TypeError) as e:
        return Item(name, FAIL, f"unreadable ({type(e).__name__})")
    if age > timedelta(days=CAL_MAX_AGE_DAYS) or age < timedelta(0):
        return Item(name, FAIL, f"fetched {age.days} days ago (the fallback trusts ≤ {CAL_MAX_AGE_DAYS})")
    nxt = next((d for d, _, _ in rows if d > now.date()), None)
    if nxt is None or end < nxt:
        return Item(name, FAIL, f"covers up to {end}, no next session after {now.date()}")
    return Item(name, PASS, f"fetched {age.total_seconds() / 3600:.0f} h ago, covers to {end}; next session {nxt}")


def recent_and_next(rows: list[tuple[date, datetime, datetime]], now: datetime) -> tuple[tuple | None, tuple | None]:
    """The last session that closed before `now`, and the first one that opens after it."""
    past = [r for r in rows if r[2] <= now]
    fut = [r for r in rows if r[1] > now]
    return (past[-1] if past else None), (fut[0] if fut else None)


def judge_plan(label: str, phase_jobs: dict[str, list[tuple[str, str, str, str]]], *, recent: bool,
               keys_checked: bool) -> Item:
    """phase → [(job name, kind, action, reason)]. Recent session: every required job has its record ('present' or
    a legitimate skip). Next session: every phase plans, nothing is skipped for missing keys (when checked)."""
    name = f"fallback plan, {label}"
    if not phase_jobs or any(v is None for v in phase_jobs.values()):
        return Item(name, FAIL, "a phase could not be planned")
    nokeys = [j[0] for jobs in phase_jobs.values() for j in jobs if j[3].startswith("keys not set")]
    if keys_checked and nokeys:
        return Item(name, FAIL, f"keys not set for: {', '.join(nokeys)}")
    counts = {ph: {a: sum(1 for j in jobs if j[2] == a) for a in ("run", "present", "skip")}
              for ph, jobs in phase_jobs.items()}
    summary = "; ".join(f"{ph} {c['run']}r/{c['present']}p/{c['skip']}s" for ph, c in counts.items())
    if recent:
        missing = [j[0] for jobs in phase_jobs.values() for j in jobs
                   if j[2] == "run" and j[1] not in REQUIRED_OPTIONAL_KINDS]
        late = [j[0] for jobs in phase_jobs.values() for j in jobs if "too late" in j[3]
                and j[1] not in REQUIRED_OPTIONAL_KINDS]
        if missing or late:
            return Item(name, FAIL, f"no record for: {', '.join(missing + late)} ({summary})")
        return Item(name, PASS, f"every required job has its record ({summary})")
    if not any(j[2] == "run" for j in phase_jobs.get("morning", [])):
        return Item(name, FAIL, f"the morning would run nothing ({summary})")
    return Item(name, PASS, f"every phase plans ({summary})")


def judge_status_cmd(rcs: dict[str, int | None]) -> Item:
    bad = {ph: rc for ph, rc in rcs.items() if rc != 0}
    if bad:
        return Item("fallback status per phase", FAIL, f"exit codes {bad}")
    return Item("fallback status per phase", PASS, f"{len(rcs)} phases exit 0")


def judge_gh(rc: int | None, text: str) -> Item:
    if rc == 0 and "Logged in" in text:
        return Item("gh auth", PASS, "logged in")
    return Item("gh auth", FAIL, (text.strip().splitlines() or ["no output"])[0][:160])


_AUTH_FAIL = ("authentication failed", "permission denied", "403", "could not read username", "access denied",
              "repository not found", "invalid username or password")


def judge_push(rc: int | None, text: str) -> Item:
    """`git push --dry-run` reached the push negotiation (which GitHub serves only to writers). A non-fast-forward
    rejection still proves write access; an auth error doesn't."""
    low = (text or "").lower()
    if any(x in low for x in _AUTH_FAIL):
        return Item("paper-reports push access", FAIL, "auth refused: " + low.strip().splitlines()[0][:160])
    if rc == 0 or "rejected" in low or "non-fast-forward" in low or "fetch first" in low:
        return Item("paper-reports push access", PASS, "push negotiation OK (dry run, nothing sent)")
    return Item("paper-reports push access", FAIL, f"exit {rc}: {low.strip()[:160]}")


def overall(items: list[Item]) -> str:
    return FAIL if any(i.status == FAIL for i in items) else PASS


def render(items: list[Item], header: str) -> str:
    w = max(len(i.name) for i in items) if items else 10
    lines = [header, ""] + [f"  {i.status:<4}  {i.name:<{w}}  {i.detail}" for i in items]
    lines += ["", f"OVERALL: {overall(items)} ({sum(i.status == FAIL for i in items)} fail, "
                  f"{sum(i.status == SKIP for i in items)} skipped). Read-only: nothing traded, written or pushed."]
    return "\n".join(lines)


def to_json(items: list[Item]) -> str:
    return json.dumps({"overall": overall(items), "items": [i.as_dict() for i in items]}, indent=1)
