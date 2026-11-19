"""Crash rehearsals on long history (1980 → 2022). See `backtest/stress.py` and
research/topics/results-audit-holdouts.md → Stress rehearsals.

  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py                  # B1 + SPY buy-and-hold
  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py --set round4     # core portfolio, R3-1, R3-2 blend
  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py --set round5     # R5-1 broad sleeve + its B1 blend
  PYTHONPATH=src .venv/bin/python scripts/stress_rehearsal.py --paths 2000 --out /tmp/stress

Writes reports/stress/<strategy>.md. Rehearsals are not trials: nothing is logged to
research/trials.csv. Data stops at 2022-12-31 (the holdout is never loaded).

`--set round4`: multi-asset panels (SPY, EFA, IEF, TLT, GLD, DBC + CASH, longhist extend=True). Each
trend asset enters when its (proxy) history starts, so before ~1996 the trend sleeve holds only the
assets that exist (SPY from 1980, TLT 1986, IEF 1991, EFA 1996, GLD 2004, DBC 2006). Synthetic
shocks hit the equity ETFs (SPY, EFA) only, so an equity crash isn't also a bond and gold crash.

`--set round5`: the 33-ETF R5-1 universe + CASH, longhist extend=True (existing `PROXIES` only: SPY and
IWM reach 1980 via VFINX/NAESX, QQQ 1985 via ^NDX, TLT 1986, IEF/SHY 1991, EEM 1994, EFA/VNQ 1996; the
rest start at their own inception, see research/prereg/round5_broad_trend.md). Shocks hit the
equity-like groups (US equity, international, emerging, sectors, real estate) only.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from alpha_bot.backtest.stress import HoldSymbol, kill_thresholds, rehearse, write_report
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import FDM_END, TREND_ASSETS, B1TrendBlend, SpyCarver, estimate_fdm
from alpha_bot.strategies.round4 import core_portfolio
from alpha_bot.strategies.round5 import BROAD_ASSETS, EQUITY_GROUPS, TREND_GROUPS, B1BroadBlend, BroadTrendSleeve

EQUITY_SHOCK_SYMBOLS = ["SPY", "EFA"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--set", choices=["b1", "round4", "round5"], default="b1")
    ap.add_argument("--paths", type=int, default=10_000)
    ap.add_argument("--block", type=int, default=63)   # G9b rule 2026-11-18 (was 21)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    log = lambda m: print(m, flush=True)  # noqa: E731
    kw = dict(n_paths=a.paths, block=a.block, seed=a.seed)
    if a.set == "b1":
        panels = long_panels(["SPY", CASH], start="1980-01-01", end="2022-12-31", extend=True, log=log)
        jobs = [(SpyVolTarget(cash_symbol=CASH), panels, None), (HoldSymbol(symbol="SPY"), panels, None)]
    elif a.set == "round5":
        broad = long_panels(list(BROAD_ASSETS) + [CASH], start="1980-01-01", end="2022-12-31", extend=True, log=log)
        broad.meta = {**broad.meta, "calendar": broad.index}
        eq_syms = [s for g in EQUITY_GROUPS for s in TREND_GROUPS[g]]
        jobs = [(BroadTrendSleeve(), broad, eq_syms), (B1BroadBlend(), broad, eq_syms)]
    else:
        multi = long_panels(list(TREND_ASSETS) + [CASH], start="1980-01-01", end="2022-12-31", extend=True, log=log)
        multi.meta = {**multi.meta, "calendar": multi.index}
        spy = multi.select(["SPY", CASH])
        fdm = estimate_fdm(spy.close["SPY"], 0.5, FDM_END)
        print(f"R3-1 FDM (VFINX < {FDM_END}): {fdm:.4f}")
        jobs = [(core_portfolio(fdm=fdm), multi, EQUITY_SHOCK_SYMBOLS),
                (SpyCarver(fdm=fdm), spy, None),
                (B1TrendBlend(), multi, EQUITY_SHOCK_SYMBOLS)]
    for strat, panels, shock_syms in jobs:
        r = rehearse(strat, panels, shock_symbols=shock_syms, **kw)
        path = write_report(r, a.out)
        print(f"{r.name}: wrote {path}")
        print(r.summary.to_string(float_format=lambda x: f"{x:+.3f}"))
        for h in (63, 252, 756):
            print("  kill thresholds", kill_thresholds(r.bootstrap, h))


if __name__ == "__main__":
    main()
