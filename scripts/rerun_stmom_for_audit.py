"""Identical-spec rerun of R2-1 `stmom_top500_long` (DEV, 5 bps, same inputs as scripts/run_round2.py) to save
its daily returns for the slot audit (ISSUES.md "Slot audit", amendment 2). Logged as kind="rerun" (not a trial).

    PYTHONPATH=src .venv/bin/python scripts/rerun_stmom_for_audit.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest.validation import load_returns  # noqa: E402
from alpha_bot.strategies.round2 import StmomTop500Long  # noqa: E402

AUDIT = {"slot1 spy_voltarget": "657c24e99767c9f8", "slot3 quality_core": "3a5e85652d53d8f5",
         "slot5 core_growth": "1ead0112dd211c7d", "slot6 smallmid_composite": "cf356d43c2cf3ec0",
         "(virtual) b1_trend_blend": "ffc4281fefd2bd62"}


def main() -> None:
    import run_round2 as rr
    stocks, finp, _, uni, _ = rr.stock_data()
    r = R.run_dev(StmomTop500Long(), stocks, fundamentals=finp, slippage_bps=5.0, max_weight=0.05, kind="rerun",
                  universe=uni, notes="rerun of pre-registered trial R2-1 (identical spec, DEV @5 bps) to save daily "
                                      "returns for the slot audit (ISSUES.md amendment 2); not a trial")
    print(f"R2-1 rerun: Sharpe {r.metrics.sharpe:.3f} (registered 0.520)")
    ret = r.returns
    df = pd.DataFrame({"stmom_top500_long": ret, **{k: load_returns(h)["ret"] for k, h in AUDIT.items()}}).dropna()
    print(f"DEV {df.index[0].date()}..{df.index[-1].date()} n={len(df)}")
    print(df.corr()["stmom_top500_long"].round(3).to_string())


if __name__ == "__main__":
    main()
