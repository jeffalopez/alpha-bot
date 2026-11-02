"""Cheap no-op pre-checks ("gates") for the trading workflows. Standard library only (runs before any install).

    python3 -m alpha_bot.ops.precheck paper   --trigger retry|postopen --slots "slot1 slot2 ..." [--ref R | --root D]
    python3 -m alpha_bot.ops.precheck daylab  --trigger "<cron>" --slots "slot4 slot7" [--ref R | --root D]
    python3 -m alpha_bot.ops.precheck monitor --sha SHA --release-used FILE [--weekly W] [--ref R | --root D]
    python3 -m alpha_bot.ops.precheck record-selftest --root D --sha SHA --rc N [--failed IDS]

Why: GitHub bills every job rounded UP to a whole minute (budget.py). A retry trigger whose work is already done
still billed one minute per matrix job (7 paper slots, 2 labs) for a full checkout + install + engine no-op. A
gate job (keyless, contents: read, ~20 s) reads the ``paper-reports`` branch and decides for the whole trigger;
the jobs it gates are skipped at the job level (0 minutes) when there is provably nothing to do.

Fail-open rule (the whole point; tests/test_precheck.py drills it): a gate may only say "skip" from positive
evidence. Missing or unreadable files, an unknown slot, any exception, a missing gate output (the gate job failed
or never ran) all mean RUN: the gated jobs test ``needs.<gate>.outputs.<x> != 'false'``, and the engines still
decide everything themselves (clock, calendar, idempotent client ids). A gate never sees a broker key.

Evidence used (written by the engines on paper-reports):

- paper ``retry`` (the 13:50 UTC entry: 08:50 EST retry / 09:50 EDT no-op): skip when the ET time is past the
  engine's OPG window (09:25, the engine would no-op) and no post-open pass is due, or when EVERY trading slot has
  an engine state with ``last_completed`` = today (the engine's own "already completed" no-op, execution/live.py).
- paper ``postopen`` (a 14:45 UTC post-open buy-leg trigger, pending branch): run only if some slot's state has a
  pass due (``execution/postopen.blocker``); without that module (older release) it always runs.
- daylab (per lab, every trigger except 12:50 UTC, which always runs): by the ET time of the gate --
  pre-open retries skip when today's morning run already ran OK (runs.log) and no order intent of today is
  unsent; the first post-open run (repair of Alpaca's partial OPG fills, multi-night CLS sells) always runs, a
  second one skips; between 11:30 and 14:50 (EST 19:20/19:36 UTC) and from 15:48 (EDT 20:20/20:36 UTC, after the
  CLS cutoff) nothing can be decided (``entry_status``): skip, as on an early-close day (an earlier run logged
  ``entry=early_close``); in the entry window the primary :20 run always
  runs and the :36 retry skips once today's decision is recorded and every entry order of today was sent.
  15:48-15:57 (the :52 triggers, 20:52 UTC EST / 19:52 UTC EDT): runs only for a paper lab whose decision says
  ``close_style: day_limit_late`` with a sized sleeve still unsent, or with no decision yet; a CLS lab's decision,
  or every late entry sent, skips. A :52 trigger before 15:00 ET (the other DST regime) skips.
- monitor (the self-test job): ``session=false`` (skip the slot / lab / combined jobs) only when today's paper
  runs logged "not a trading day" and nothing else, and it isn't a Friday (weekly digest); ``reuse=true`` (skip
  pytest, pass rc 0) when the code under test is the verified release (resolver source ``last-green``) whose
  green record is < 72 h old (promote runs only after release.yml's ruff + full pytest passed on that sha), or a
  pass of the same sha was recorded earlier today (``ops/selftest.json``) -- never while a self-test DEGRADE hold
  is open (MR-1: only a real run may clear it).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
PAPER_WINDOW_END = time(9, 25)            # execution/live.py LiveConfig.window_end
OPEN, CLOSE = time(9, 30), time(16, 0)    # regular session (early closes: the engines no-op on their own)
LAB_OPG_CUTOFF = time(9, 27)              # daylab: OPG sells until open - 3
LAB_POSTOPEN_FROM = time(9, 31)
LAB_REPAIR_UNTIL = time(11, 30)           # open + repair_window_min (120)
LAB_ENTRY_FROM = time(14, 50)             # window 15:00 (close - 60); 14:50-15:00 = engine no-op, run anyway
LAB_ENTRY_CUTOFF = time(15, 48)           # close - 12: CLS orders no longer possible
LAB_LATE_UNTIL = time(15, 57)             # close - 3: paper day-limit entries (paper_close_style day_limit_late)
LAB_LATE_TRIGGERS = ("52 19 * * 1-5", "52 20 * * 1-5")   # 15:52 EDT / 15:52 EST: the late day-limit entry run
LAB_PRIMARY = ("50 12 * * 1-5",)          # always runs (never gated)
RELEASE_SUITE_MAX_AGE = timedelta(hours=72)
SELFTEST_PATH = "ops/selftest.json"


# ====================================================================== sources
class DirSource:
    """paper-reports as a directory (tests, a checkout)."""

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def read(self, path: str) -> str | None:
        try:
            return (self.root / path).read_text(errors="replace")
        except OSError:
            return None

    def files(self, d: str) -> list[str]:
        p = self.root / d
        return sorted(x.name for x in p.iterdir() if x.is_file()) if p.is_dir() else []


class GitSource:
    """paper-reports as a fetched ref (``git fetch --depth=1``): no checkout, no worktree."""

    def __init__(self, ref: str, cwd: str | Path | None = None):
        self.ref, self.cwd = ref, cwd

    def _git(self, *args: str) -> str | None:
        try:
            r = subprocess.run(["git", *args], cwd=self.cwd, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 else None

    def read(self, path: str) -> str | None:
        return self._git("show", f"{self.ref}:{path}")

    def files(self, d: str) -> list[str]:
        out = self._git("ls-tree", "--name-only", f"{self.ref}:{d.rstrip('/')}")
        return sorted(x for x in (out or "").splitlines() if x)


def _json(src, path: str) -> dict | None:
    t = src.read(path)
    if t is None:
        return None
    try:
        v = json.loads(t)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _lines_today(src, path: str, day: date) -> list[str]:
    return [x for x in (src.read(path) or "").splitlines() if x.startswith(str(day))]


# ====================================================================== paper-trade
def engine_states(src, slot: str) -> list[tuple[str, dict | None]]:
    """(file name, parsed state or None) of every engine state of a slot (never dry-run copies)."""
    d = f"state/{slot}"
    return [(n, _json(src, f"{d}/{n}")) for n in src.files(d)
            if n.endswith(".json") and not n.endswith(".dry-run.json") and n not in ("monitor.json", "daylab.json")]


def paper_slot_done(src, slot: str, day: date) -> str | None:
    """Why `slot` needs no retry on `day` (its engine state completed today), or None (= run)."""
    for name, st in engine_states(src, slot):
        if st and st.get("last_completed") == str(day):
            return f"{name}: last_completed={day}"
    return None


def _postopen():
    try:
        from alpha_bot.execution import postopen  # stdlib-only module, present from the post-open release on
    except ImportError:
        return None
    return postopen


def postopen_due(src, slots: list[str], day: date) -> list[str] | None:
    """Slots with a post-open pass due today; None if this release has no post-open leg."""
    po = _postopen()
    if po is None:
        return None
    return [s for s in slots if any(st is not None and po.blocker(st, str(day)) is None
                                    for _n, st in engine_states(src, s))]


def paper_gate(src, slots: list[str], trigger: str, now: datetime) -> tuple[bool, list[str]]:
    et = now.astimezone(NY)
    day, t = et.date(), et.time()
    if not slots:
        return True, ["no slot list: run (fail open)"]
    if trigger == "postopen":
        due = postopen_due(src, slots, day)
        if due is None:
            return True, ["this release has no post-open leg module: run (the engine decides)"]
        return bool(due), [f"post-open pass due: {', '.join(due) or 'none'}"]
    if trigger != "retry":
        return True, [f"unknown trigger {trigger!r}: run"]
    if t >= PAPER_WINDOW_END:
        due = postopen_due(src, slots, day) if t >= OPEN else []
        if due:
            return True, [f"{et:%H:%M} ET is past the OPG window but a post-open pass is due: {', '.join(due)}"]
        return False, [f"{et:%H:%M} ET is past the {PAPER_WINDOW_END:%H:%M} OPG window: the engine would no-op"]
    why, todo = [], []
    for s in slots:
        r = paper_slot_done(src, s, day)
        (why.append(f"{s}: done ({r})") if r else todo.append(s))
    if todo:
        return True, [f"retry needed for {', '.join(todo)} (no engine state completed {day})"] + why
    return False, [f"every slot already completed {day}: the retry would be a no-op"] + why


# ====================================================================== day-trade labs
def _lab_lines(src, slot: str, day: date) -> list[dict]:
    """Today's execute lines of reports/<slot>/runs.log as dicts (time, status, session, entry, exit)."""
    out = []
    for line in _lines_today(src, f"reports/{slot}/runs.log", day):
        parts = line.split()
        if len(parts) < 3 or parts[1] != "execute":
            continue
        kv = dict(p.split("=", 1) for p in parts[2:] if "=" in p)
        try:
            ts = datetime.fromisoformat(parts[0]).astimezone(NY)
        except ValueError:
            continue
        out.append({"t": ts.time(), **kv})
    return out


def _unsent_today(state: dict | None, day: date, kind: str | None = None) -> bool:
    for o in (state or {}).get("orders") or []:
        if o.get("session") == str(day) and (kind is None or o.get("kind") == kind) and not o.get("submitted"):
            return True
    return False


def _late_pending(state: dict | None, day: date) -> bool:
    """A sleeve sized in today's decision has no SUBMITTED entry order yet (the late day-limit isn't out)."""
    sess = ((state or {}).get("sessions") or {}).get(str(day)) or {}
    qty = ((sess.get("sizing") or {}).get("qty")) or {}
    sent = {o.get("sleeve") for o in (state or {}).get("orders") or []
            if o.get("kind") == "entry" and o.get("session") == str(day) and o.get("submitted")}
    return any(q and n not in sent for n, q in qty.items()) or _unsent_today(state, day, "entry")


def daylab_gate(src, slot: str, trigger: str, now: datetime) -> tuple[bool, str]:
    et = now.astimezone(NY)
    day, t = et.date(), et.time()
    if trigger in LAB_PRIMARY or not trigger:
        return True, "primary run (never gated)"
    raw = src.read(f"state/{slot}/daylab.json")
    try:
        state = json.loads(raw) if raw is not None else None
    except ValueError:
        return True, "state unreadable: run (the engine sells what the broker holds)"
    lines = _lab_lines(src, slot, day)
    ok = [x for x in lines if x.get("status") == "ok"]
    if any(x.get("session") == "None" for x in ok):
        return False, "an earlier run today found no market session (holiday): nothing to do"
    if t < LAB_OPG_CUTOFF:
        morning = [x for x in ok if x["t"] < time(12, 0) and x.get("exit", "-") == "-"]
        if morning and not _unsent_today(state, day):
            return False, f"morning run already ran OK at {morning[-1]['t']:%H:%M} ET and every order was sent"
        return True, "pre-open: no successful morning run recorded yet"
    if t < LAB_POSTOPEN_FROM:
        return True, "around the open: run"
    if t < LAB_REPAIR_UNTIL:
        post = [x for x in ok if LAB_POSTOPEN_FROM <= x["t"] < LAB_REPAIR_UNTIL]
        if post and not _unsent_today(state, day):
            return False, f"the post-open run already ran OK at {post[-1]['t']:%H:%M} ET"
        return True, "first post-open run of the day (repair of partial OPG fills, multi-night CLS sells)"
    if any(x.get("entry") == "early_close" for x in ok):
        # the engine itself said so (calendar close < 16:00, entries off): from 11:30 ET there is nothing left
        # to do -- a multi-night CLS sell of a 13:00 close is the post-open run's, any later sell is after it
        return False, "early close today (an earlier run logged entry=early_close): no entries, market closed"
    if t < LAB_ENTRY_FROM or (trigger in LAB_LATE_TRIGGERS and t < time(15, 0)):
        return False, f"{et:%H:%M} ET: before the entry window; exits are covered by the post-open and 15:20 runs"
    sess = ((state or {}).get("sessions") or {}).get(str(day)) or {}
    if t >= LAB_ENTRY_CUTOFF:
        # past the CLS cutoff only a paper lab with paper_close_style day_limit_late (the engine records the style
        # with its decision) still has work: its late day-limit entries until close - 3
        if t >= LAB_LATE_UNTIL:
            return False, f"{et:%H:%M} ET: past the late day-limit window (close - 3): nothing can be submitted"
        if sess.get("decision") and sess.get("close_style", "cls") != "day_limit_late":
            return False, f"{et:%H:%M} ET: past the CLS cutoff (close - 12) and today's entries are CLS orders"
        if sess.get("decision") and not _late_pending(state, day) and ok:
            return False, "today's late day-limit entries were all sent (or there was nothing to buy)"
        if not sess.get("decision") and any(x.get("entry") == "after_cutoff" for x in ok):
            return False, f"{et:%H:%M} ET: an earlier run logged entry=after_cutoff (a CLS lab): nothing to submit"
        return True, "late day-limit window (15:50-15:57): a decided entry is unsent, or no decision yet"
    if trigger.startswith("20 "):
        return True, "entry window: primary afternoon run"
    if sess.get("decision") and not _unsent_today(state, day, "entry") and ok:
        return False, "today's entry decision is recorded and every entry order was sent"
    return True, "entry window: no decision recorded yet (or an order was not sent)"


# ====================================================================== monitor
def non_session(src, slots: list[str], day: date) -> str | None:
    """Evidence that `day` is not a market session (today's execute paper runs all said so), or None."""
    hits, other = 0, 0
    for s in slots:
        for line in _lines_today(src, f"reports/{s}/runs.log", day):
            if " execute " not in line:
                continue
            if "is not a trading day" in line:
                hits += 1
            else:
                other += 1
    return f"{hits} paper run(s) today logged 'not a trading day'" if hits and not other else None


def degrade_holds(src, slots: list[str]) -> list[str]:
    """Slots whose DEGRADE flag lists a selftest_* alert (or is unreadable: it still holds, monitor/flags.py)."""
    out = []
    for s in slots:
        raw = src.read(f"state/{s}/DEGRADE")
        if raw is None:
            continue
        try:
            alerts = json.loads(raw).get("alerts", [])
        except (ValueError, AttributeError):
            out.append(s)
            continue
        if any(str(a).startswith("selftest_") for a in alerts):
            out.append(s)
    return out


def selftest_reuse(src, slots: list[str], sha: str, used: dict | None, now: datetime) -> tuple[bool, str]:
    """Can the monitor skip pytest for `sha`? (reuse, reason)"""
    if not sha:
        return False, "unknown sha: run the self-test"
    holds = degrade_holds(src, slots)
    if holds:
        return False, f"self-test hold open on {', '.join(holds)}: only a real run may clear it"
    rec = (used or {}).get("record") or {}
    if (used or {}).get("source") == "last-green" and rec.get("sha") == sha and rec.get("at"):
        try:
            age = now - datetime.fromisoformat(rec["at"])
        except ValueError:
            age = None
        if age is not None and timedelta(0) <= age <= RELEASE_SUITE_MAX_AGE:
            return True, (f"{sha[:12]} is last-green, promoted {age.total_seconds() / 3600:.1f} h ago by release run "
                          f"{rec.get('run_id')} after ruff + the full pytest suite passed on it ({rec.get('name')})")
    st = _json(src, SELFTEST_PATH) or {}
    if st.get("sha") == sha and st.get("day") == str(now.astimezone(NY).date()) and st.get("rc") == 0:
        return True, f"the self-test already passed on {sha[:12]} today (run {st.get('run_id')})"
    return False, "no fresh verified result for this commit: run the self-test"


def monitor_gate(src, slots: list[str], sha: str, used: dict | None, now: datetime,
                 weekly: str = "auto") -> dict:
    et = now.astimezone(NY)
    day = et.date()
    ns = non_session(src, slots, day)
    session, why_s = True, "session (or unknown): run"
    if ns and et.weekday() != 4 and weekly != "force":
        session, why_s = False, f"not a market session: {ns}"
    elif ns:
        why_s = f"{ns}, but the weekly digest is due: run"
    reuse, why_r = selftest_reuse(src, slots, sha, used, now)
    return {"session": session, "session_reason": why_s, "reuse": reuse, "reuse_reason": why_r}


def record_selftest(root: str | Path, sha: str, rc: int, failed: str, now: datetime, run_id: str | None) -> Path:
    p = Path(root) / SELFTEST_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"sha": sha, "day": str(now.astimezone(NY).date()), "rc": rc,
                             "failed": failed.split(), "run_id": run_id,
                             "at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=1) + "\n")
    return p


# ====================================================================== CLI
def _out(pairs: dict[str, str]) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            for k, v in pairs.items():
                f.write(f"{k}={v}\n")


def _summary(lines: list[str]) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("paper", "daylab", "monitor", "record-selftest"):
        sp = sub.add_parser(name)
        sp.add_argument("--ref", default=None, help="paper-reports as a git ref (e.g. origin/paper-reports)")
        sp.add_argument("--root", default=None, help="paper-reports as a directory")
        sp.add_argument("--now", default=None, help="ISO time (tests)")
        sp.add_argument("--slots", default="")
        if name in ("paper", "daylab"):
            sp.add_argument("--trigger", default="")
        if name in ("monitor", "record-selftest"):
            sp.add_argument("--sha", default="")
        if name == "monitor":
            sp.add_argument("--release-used", default=None, help="the resolver's --record JSON")
            sp.add_argument("--weekly", default="auto")
        if name == "record-selftest":
            sp.add_argument("--rc", default="")
            sp.add_argument("--failed", default="")
    a = p.parse_args(argv)
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    slots = a.slots.split()
    if a.cmd == "record-selftest":
        if not a.root or not a.sha or not a.rc.strip().lstrip("-").isdigit():
            print("[precheck] no self-test result to record (pytest did not run)")
            return 0
        path = record_selftest(a.root, a.sha, int(a.rc), a.failed, now, os.environ.get("GITHUB_RUN_ID"))
        print(f"[precheck] recorded the self-test result in {path}")
        return 0
    src = DirSource(a.root) if a.root else GitSource(a.ref or "origin/paper-reports")
    if a.cmd == "paper":
        run, why = paper_gate(src, slots, a.trigger, now)
        lines = [f"[precheck] paper {a.trigger}: run={str(run).lower()}"] + [f"[precheck]   {w}" for w in why]
        print("\n".join(lines))
        if not run:
            print(f"::notice title=Pre-check::paper {a.trigger}: skipping the slot jobs: {why[0]}")
        _out({"run": str(run).lower()})
        _summary(lines)
        return 0
    if a.cmd == "daylab":
        res = {s: daylab_gate(src, s, a.trigger, now) for s in slots}
        lines = [f"[precheck] daylab {s} ({a.trigger}): run={str(r).lower()}: {w}" for s, (r, w) in res.items()]
        print("\n".join(lines))
        for s, (r, w) in res.items():
            if not r:
                print(f"::notice title=Pre-check::{s}: skipping this run: {w}")
        _out({s: str(r).lower() for s, (r, _w) in res.items()})
        _summary(lines)
        return 0
    used = None
    if a.release_used:
        try:
            used = json.loads(Path(a.release_used).read_text())
        except (OSError, ValueError):
            used = None
    g = monitor_gate(src, slots, a.sha, used, now, a.weekly)
    lines = [f"[precheck] monitor session={str(g['session']).lower()}: {g['session_reason']}",
             f"[precheck] self-test reuse={str(g['reuse']).lower()}: {g['reuse_reason']}"]
    print("\n".join(lines))
    if not g["session"]:
        print(f"::notice title=Pre-check::skipping the monitor jobs: {g['session_reason']}")
    if g["reuse"]:
        print(f"::notice title=Self-test reused::{g['reuse_reason']}")
    out = {"session": str(g["session"]).lower(), "reuse": str(g["reuse"]).lower()}
    if g["reuse"]:
        out["tests_rc"] = "0"
    _out(out)
    _summary(lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())
