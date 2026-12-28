"""Small-account fidelity check for a paper slot's book at $500 / $750 / $1,000 (backtest/small_account_fidelity.py).

    PYTHONPATH=src .venv/bin/python scripts/small_account_fidelity.py [--slot slot8] [--capital 500,750,1000]
        [--ref origin/paper-reports | --reports-dir DIR] [--no-write]

Reads the slot's daily engine reports read-only (``git show <ref>:reports/<slot>/YYYY-MM-DD.json``; run ``git fetch
origin paper-reports`` first for fresh data) and Alpaca's per-asset ``fractionable`` flags from the liquidity probe's
record, and the slot's order policy (the live config copies it). The planner settings are the live engine's own
(`live_mode.live_rebalance_config`). No broker, no network. Writes
``reports/live_readiness/small_account_fidelity.json`` (rows read by scripts/go_live_status.py for GO_LIVE_PLAN row
T4g) and ``.md`` (the table).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from alpha_bot.backtest import small_account_fidelity as F  # noqa: E402

DAY_JSON = re.compile(r"(\d{4}-\d{2}-\d{2})\.json$")


def reports_from_git(repo: Path, ref: str, slot: str) -> list[dict]:
    git = shutil.which("git") or "/usr/bin/git"
    names = subprocess.run([git, "-C", str(repo), "ls-tree", "--name-only", ref, f"reports/{slot}/"],
                           capture_output=True, text=True, check=True).stdout.split()
    out = []
    for n in sorted(x for x in names if DAY_JSON.search(x)):
        txt = subprocess.run([git, "-C", str(repo), "show", f"{ref}:{n}"], capture_output=True, text=True,
                             check=True).stdout
        out.append(json.loads(txt))
    return out


def reports_from_dir(d: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(d.iterdir()) if DAY_JSON.search(p.name)]


def fractionable_flags(repo: Path) -> dict[str, bool]:
    probe = json.loads((repo / "reports" / "live_readiness" / "liquidity_probe.json").read_text())
    return {s: bool(a.get("fractionable")) for s, a in (probe.get("assets") or {}).items()}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--slot", default="slot8")
    p.add_argument("--capital", default="500,750,1000")
    p.add_argument("--ref", default="origin/paper-reports")
    p.add_argument("--reports-dir", default=None)
    p.add_argument("--repo-dir", default=str(REPO))
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--min-notional", type=float, default=None,
                   help="WHAT-IF only: a different engine minimum trade (never written to the verdict file)")
    a = p.parse_args(argv)
    repo = Path(a.repo_dir)
    reps = reports_from_dir(Path(a.reports_dir)) if a.reports_dir else reports_from_git(repo, a.ref, a.slot)
    strategy = next((r.get("strategy") for r in reversed(reps) if r.get("strategy")), "?")
    snaps = F.snapshots_from_reports(reps)
    frac = fractionable_flags(repo)
    if a.min_notional is not None:
        a.no_write = True
        print(f"WHAT-IF: engine minimum trade ${a.min_notional:,.2f} instead of the default (not written)")
    from alpha_bot.execution.slots import load_slots

    policy = load_slots(repo / "config" / "paper_slots.yml").slot(a.slot).policy()   # the live config copies it
    results = [F.run_fidelity(strategy, snaps, float(c), frac, v, a.min_notional, policy)
               for c in a.capital.split(",") for v in ("fractional", "whole")]
    table = F.render(results)
    span = f"{snaps[0].day} .. {snaps[-1].day}" if snaps else "-"
    print(f"{strategy} ({a.slot}), record {span}, {sum(s.trades for s in snaps)} trading sessions\n{table}")
    if not a.no_write:
        out = repo / F.RESULTS_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = [{**r.as_dict(), "slot": a.slot} for r in results]
        out.write_text(json.dumps({"generated": str(date.today()), "slot": a.slot, "record": span,
                                   "rows": rows}, indent=1) + "\n")
        md = out.with_suffix(".md")
        md.write_text(f"# Small-account fidelity: {strategy} ({a.slot})\n\nGenerated {date.today()} by "
                      f"`scripts/small_account_fidelity.py` from the slot's paper record {span}. Method and the "
                      f"pre-set PASS bar: `src/alpha_bot/backtest/small_account_fidelity.py`.\n\n{table}\n")
        print(f"wrote {out} and {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
