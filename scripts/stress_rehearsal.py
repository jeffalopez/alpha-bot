"""Crash rehearsals on long history (1980 → 2022). See `backtest/stress.py` and RESEARCH.md → Stress rehearsals.

  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py            # B1 + SPY buy-and-hold
  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py --paths 2000 --out /tmp/stress

Writes reports/stress/<strategy>.md. Rehearsals are not trials: nothing is logged to
research/trials.csv. Data stops at 2022-12-31 (the holdout is never loaded).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from alpha_bot.backtest.stress import HoldSymbol, kill_thresholds, rehearse, write_report
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.library import SpyVolTarget


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paths", type=int, default=10_000)
    ap.add_argument("--block", type=int, default=21)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    panels = long_panels(["SPY", CASH], start="1980-01-01", end="2022-12-31", extend=True,
                         log=lambda m: print(m, flush=True))
    for strat in (SpyVolTarget(cash_symbol=CASH), HoldSymbol(symbol="SPY")):
        r = rehearse(strat, panels, n_paths=a.paths, block=a.block, seed=a.seed)
        path = write_report(r, a.out)
        print(f"{r.name}: wrote {path}")
        for h in (63, 252, 756):
            print("  kill thresholds", kill_thresholds(r.bootstrap, h))


if __name__ == "__main__":
    main()
