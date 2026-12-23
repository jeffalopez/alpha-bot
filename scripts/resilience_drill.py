"""Monthly "GitHub off" rehearsal on the Mac (lesson L5, research/decisions.md; docs/GO_LIVE_PLAN.md): could the
fallback run a full trading day alone? Prints PASS / FAIL / SKIP per item. Judges: ``src/alpha_bot/ops/drill.py``.

    PYTHONPATH=src .venv/bin/python scripts/resilience_drill.py            # monthly: everything below
    PYTHONPATH=src .venv/bin/python scripts/resilience_drill.py --offline --quick   # no network, ~1 min

Read-only: it never trades, commits or pushes. The full form also runs ``python -m alpha_bot.ops.fallback status
--phase P --as-of <recent session>`` per phase (plan only; like every dispatch tick it fast-forwards the fallback's
own paper-reports clone and asks Alpaca for the calendar, read-only), ``gh auth status`` and ``git push --dry-run``
on paper-reports (nothing is sent). ``--engines`` adds ``run --phase P --dry-run --as-of`` (a throwaway copy;
engines read the paper broker, never order). ``--offline`` skips every network item (SKIP) and plans the phases
in-process with placeholder keys. Exit 1 if any item FAILs.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from alpha_bot.ops import drill
from alpha_bot.ops.drill import FAIL, PASS, SKIP, Item

REPO = Path(__file__).resolve().parents[1]
LAUNCHD_PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"     # = the plists' PATH


def sh(argv: list[str], env: dict | None = None, cwd: Path | None = None, timeout: int = 120
       ) -> tuple[int | None, str, float]:
    t0 = time.monotonic()
    try:
        r = subprocess.run(argv, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or ""), time.monotonic() - t0
    except subprocess.TimeoutExpired:
        return 124, "timeout", time.monotonic() - t0
    except OSError as e:
        return None, str(e), time.monotonic() - t0


class _AnyKey(dict):
    """Offline: every key variable reads as set (only presence matters to the planner; no value is read)."""

    def get(self, key, default=None):  # noqa: D102 - dict API
        return "set"


def child_env(home: Path, code: Path, py: Path) -> dict[str, str]:
    return {"PATH": f"{py.parent}{os.pathsep}{LAUNCHD_PATH}", "PYTHONPATH": str(code / "src"), "HOME": str(home),
            "PYTHONDONTWRITEBYTECODE": "1", "LANG": "en_US.UTF-8"}


def plan_items(fb_home: Path, code: Path, rows, now: datetime, offline: bool) -> tuple[list[Item], dict]:
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.ops import fallback as F

    cfg = load_slots(code / "config" / "paper_slots.yml")
    env = _AnyKey() if offline else F.load_env(F.Paths.default(str(fb_home)))
    recent, nxt = drill.recent_and_next(rows, now)
    out, at_recent = [], {}
    for label, sess, is_recent in (("recent session", recent, True), ("next session", nxt, False)):
        if sess is None:
            out.append(Item(f"fallback plan, {label}", FAIL, "no such session in the calendar cache"))
            continue
        s = F.Session(*sess)
        prev = max((r[0] for r in rows if r[0] < s.date), default=None)
        phases = {}
        for ph in F.PHASES:
            try:
                at = max(w[0] for w in F.windows(ph, s).values()) + timedelta(minutes=1)
                if is_recent:
                    at_recent[ph] = at
                jobs = F.plan(ph, at, s, prev, cfg, fb_home / "paper-reports", env)
                phases[ph] = [(j.name, j.kind, j.action, j.reason) for j in jobs]
            except Exception as e:  # noqa: BLE001 - a planner crash is the finding
                phases[ph] = None
                out.append(Item(f"fallback plan, {label}, {ph}", FAIL, f"{type(e).__name__}: {e}"))
        item = drill.judge_plan(f"{label} {s.date}", phases, recent=is_recent, keys_checked=not offline)
        out.append(item)
    return out, at_recent


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--home", default=str(Path.home() / "alpha-bot-fallback"), help="the fallback home")
    ap.add_argument("--launchd-dir", default=str(REPO / "ops" / "launchd"))
    ap.add_argument("--now", default=None, help="ISO time to judge from (default: now)")
    ap.add_argument("--offline", action="store_true", help="no network: network items SKIP, plans in-process only")
    ap.add_argument("--quick", action="store_true", help="time test collection instead of the whole self-test")
    ap.add_argument("--engines", action="store_true", help="also `run --dry-run --as-of` per phase (reads the broker)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    home, fb = Path.home(), Path(a.home).expanduser()
    code = fb / "code"
    now = datetime.fromisoformat(a.now).astimezone() if a.now else datetime.now().astimezone()
    items: list[Item] = []

    items.append(Item("fallback switched on", FAIL if (fb / "DISABLE").exists() else PASS,
                      f"{fb / 'DISABLE'} exists" if (fb / "DISABLE").exists() else "no DISABLE file"))

    labels = drill.plist_labels(Path(a.launchd_dir))
    rc, text, _ = sh(["launchctl", "list"])
    items.append(drill.judge_agents(sorted(labels), drill.parse_launchctl(text) if rc == 0 else {}))

    args0 = next(iter(labels.values()), ["__HOME__/alpha-bot/.venv/bin/python"])
    py = Path(args0[0].replace("__HOME__", str(home)))
    probe = ("import sys, importlib.util, alpha_bot; print(sys.version_info[0], sys.version_info[1]); "
             "print(alpha_bot.__file__); print(importlib.util.find_spec('xdist') is not None)")
    rc, text, secs = sh([str(py), "-c", probe], env=child_env(home, code, py), cwd=fb)
    lines = text.strip().splitlines() if rc == 0 else []
    ver = tuple(int(x) for x in lines[0].split()) if len(lines) >= 3 else None
    items.append(drill.judge_python(ver, lines[1] if len(lines) >= 3 else None, str(code / "src"),
                                    len(lines) >= 3 and lines[2] == "True", secs))

    cenv = child_env(home, code, py)
    if a.quick:
        rc, _, secs = sh([str(py), "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], env=cenv,
                         cwd=code, timeout=300)
    else:
        rc, _, secs = sh([str(py), "-m", "pytest", "-q", "-n", "auto", "-p", "no:cacheprovider"], env=cenv, cwd=code,
                         timeout=drill.SELFTEST_LIMIT_S)
    items.append(drill.judge_selftest(rc, secs, quick=a.quick))

    try:
        cal = json.loads((fb / "calendar.json").read_text())
    except (OSError, ValueError):
        cal = None
    items.append(drill.judge_calendar(cal, now))

    rows = drill.calendar_rows(cal) if cal else []
    at_recent: dict = {}
    if rows:
        got, at_recent = plan_items(fb, code, rows, now, a.offline)
        items += got

    if a.offline:
        for n in ("fallback status per phase", "gh auth", "paper-reports push access"):
            items.append(Item(n, SKIP, "--offline"))
    else:
        rcs = {}
        for ph, at in at_recent.items():
            rcs[ph], _, _ = sh([str(py), "-m", "alpha_bot.ops.fallback", "status", "--phase", ph, "--as-of",
                                at.isoformat()], env=cenv, cwd=fb, timeout=300)
        items.append(drill.judge_status_cmd(rcs) if rcs else Item("fallback status per phase", FAIL, "no session"))
        if a.engines:
            rcs = {}
            for ph, at in at_recent.items():
                rcs[ph], _, _ = sh([str(py), "-m", "alpha_bot.ops.fallback", "run", "--phase", ph, "--dry-run",
                                    "--as-of", at.isoformat()], env=cenv, cwd=fb, timeout=1800)
            it = drill.judge_status_cmd(rcs)
            items.append(Item("fallback dry run per phase", it.status, it.detail))
        rc, text, _ = sh(["gh", "auth", "status"])
        items.append(drill.judge_gh(rc, text))
        rc, text, _ = sh(["git", "-C", str(fb / "paper-reports"), "push", "--dry-run", "--porcelain", "origin",
                          "HEAD:refs/heads/paper-reports"], timeout=60)
        items.append(drill.judge_push(rc, text))

    header = f"GitHub-off rehearsal (lesson L5), {now:%Y-%m-%d %H:%M %Z}, fallback home {fb}"
    print(drill.to_json(items) if a.json else drill.render(items, header))
    return 1 if drill.overall(items) == FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
