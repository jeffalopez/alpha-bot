"""Keyless pre-flight of the ``live-trade`` workflow (docs/GO_LIVE.md Part C, "switch-on checklist").

    python -m alpha_bot.execution.live_gate [--github-output]

The workflow's ``gate`` job runs this BEFORE any job that could hold the live keys. It evaluates every lock of
`execution/live_locks.check_locks` that does not need a key: L1 ``LIVE_ENABLED``, L2 ``config/live.json``, L2b Jeff's
approval line, L3 the live workflow on ``main``, the cap agreement (``LIVE_CAPITAL_CAP`` = ``capital_cap``, the CLI
cap being the same variable in the workflow) and "not research". L4 (the two live key secrets) is left to the
engine step itself, the only step that ever receives them: this process never sees a key (it drops any
``ALPACA_LIVE_*`` it was given and checks the rest with inert placeholders that are never used for anything).

Fail closed, quietly: any failed lock or any error = ``ok=false`` with a GitHub ``::notice::`` naming it, and exit
code 0, so an inactive repository (no ``config/live.json``) shows a green, skipped run instead of a daily failure.
It only reads files and the environment; it builds no broker and opens no network connection.
"""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from alpha_bot.config import LIVE_KEY_ENV, LIVE_SECRET_ENV

NY = ZoneInfo("America/New_York")
KEY_LOCKS = {"L4 live keys"}            # checked by the engine step, which alone holds the keys
_PLACEHOLDER = "gate-placeholder-not-a-key"


def gate(env: dict[str, str], repo: Path | str, today: date) -> tuple[bool, list[str]]:
    """(ok, lines). ok only when config/live.json exists and every keyless lock passes."""
    from alpha_bot.execution.live_locks import CONFIG_PATH, check_locks

    repo = Path(repo)
    if not (repo / CONFIG_PATH).is_file():
        return False, ["live-trade inactive: config/live.json does not exist (nothing runs, nothing trades)"]
    e = {k: v for k, v in env.items() if not k.startswith("ALPACA_LIVE_")}
    e[LIVE_KEY_ENV] = e[LIVE_SECRET_ENV] = _PLACEHOLDER
    raw = (env.get("LIVE_CAPITAL_CAP") or "").strip()
    try:
        cli_cap: float | None = float(raw)
    except ValueError:
        cli_cap = None
    rep = check_locks(e, repo, today, cli_cap)
    failed = [c for c in rep.checks if not c.ok and c.name not in KEY_LOCKS]
    lines = [f"{'ok ' if c.ok else 'NO '} {c.name}: {c.detail}" for c in rep.checks if c.name not in KEY_LOCKS]
    lines.append("--  L4 live keys: checked by the engine step (the only step holding them)")
    ok = not failed and rep.authorization is not None
    return ok, lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=".")
    p.add_argument("--today", default=None, help="YYYY-MM-DD (tests); default today in New York")
    p.add_argument("--github-output", action="store_true", help="write ok=true|false to $GITHUB_OUTPUT")
    a = p.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else datetime.now(NY).date()
    try:
        ok, lines = gate(dict(os.environ), a.repo, today)
    except Exception as e:  # noqa: BLE001 - fail closed
        ok, lines = False, [f"gate error (fail closed): {type(e).__name__}: {e}"]
    for line in lines:
        print(f"[live-gate] {line}")
    if not ok:
        print("::notice::live-trade not armed: " + "; ".join(x for x in lines if not x.startswith(("ok ", "--"))))
    print(f"[live-gate] ok={'true' if ok else 'false'}")
    out = os.environ.get("GITHUB_OUTPUT")
    if a.github_output and out:
        with open(out, "a") as fh:
            fh.write(f"ok={'true' if ok else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
