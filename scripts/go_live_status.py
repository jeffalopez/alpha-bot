"""Go-live gate status (docs/GO_LIVE.md Part B, G1-G9) per candidate slot. Read-only.

    PYTHONPATH=src .venv/bin/python scripts/go_live_status.py [--today YYYY-MM-DD] [--ref origin/paper-reports]
        [--paper-root DIR] [--out reports/golive/status.json] [--no-write] [--json]

Prints a plain-English table (✅ pass / ⏳ pending / ❌ failing now, the evidence, and the earliest date each
pending gate can pass) and writes ``reports/golive/status.json``. Paper data is read with ``git show
<ref>:<path>`` (no checkout, no fetch: run ``git fetch origin paper-reports`` yourself for fresh data) or from
``--paper-root``. It never changes anything else, never contacts a broker and never enables live trading;
G9 only looks for Jeff's dated approval line in ISSUES.md. Logic: ``src/alpha_bot/ops/golive.py``.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from alpha_bot.ops import golive

REPO = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo-dir", default=str(REPO))
    p.add_argument("--ref", default=golive.PAPER_REF, help="git ref holding the paper-reports data")
    p.add_argument("--paper-root", default=None, help="read paper data from this directory instead of git")
    p.add_argument("--today", default=None)
    p.add_argument("--out", default=None, help=f"default: <repo>/{golive.STATUS_PATH}")
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--json", action="store_true", help="print the JSON instead of the table")
    a = p.parse_args(argv)
    repo = Path(a.repo_dir)
    today = date.fromisoformat(a.today) if a.today else date.today()
    git = shutil.which("git") or "/usr/bin/git"
    src = golive.DirSource(a.paper_root) if a.paper_root else golive.GitSource(repo, a.ref, git)
    status = golive.evaluate(repo, src, today)
    print(json.dumps(status, indent=1, ensure_ascii=False) if a.json else golive.render(status))
    if not a.no_write:
        out = Path(a.out) if a.out else repo / golive.STATUS_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(status, indent=1, ensure_ascii=False) + "\n")
        if not a.json:
            print(f"[go-live status] wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
