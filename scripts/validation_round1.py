"""Run the validation toolkit (backtest/validation.py) on the round-1 registry.

  PYTHONPATH=src .venv/bin/python scripts/validation_round1.py --rerun   # once: re-run A1–A3, B1, B2, C1 on DEV
                                                                         # with daily returns saved (kind="rerun")
  PYTHONPATH=src .venv/bin/python scripts/validation_round1.py           # SPA, PBO, haircuts, speed limits, IC

`--rerun` repeats the pre-registered DEV specs exactly (same code path as
scripts/run_strategy_library.py) so their return series exist for SPA / PBO. Identical specs are not
new trials: the rows are logged with kind="rerun", which `trial_stats()` excludes from N, and each
re-run's Sharpe is checked against the original row. Never touches the holdout.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_strategy_library import A_TRIALS, B_TRIALS, load_data  # noqa: E402

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.strategies.library import BestAVolTarget  # noqa: E402

LABELS = {"A1": "quality_core", "A2": "quality_plus", "A3": "quality_plus_mom", "B1": "spy_voltarget",
          "B2": "spy_trend_vol", "C1": "best_A_voltarget"}


def rerun(stocks, stock_cash, spy_panels, fund, uni) -> None:
    t = R.load_trials()
    for lab, name in LABELS.items():
        if lab in A_TRIALS:
            strat, panels, f, mw, u = A_TRIALS[lab](), stocks, fund, 0.10, uni
        elif lab in B_TRIALS:
            strat, panels, f, mw, u = B_TRIALS[lab](), spy_panels, None, None, "SPY+BIL"
        else:
            strat, panels, f, mw, u = BestAVolTarget(base="quality_plus_mom"), stock_cash, fund, None, uni
        run = R.run_dev(strat, panels, fundamentals=f, slippage_bps=5.0, max_weight=mw, kind="rerun", universe=u,
                        notes=f"rerun of pre-registered trial {lab} (identical spec) to save daily returns for "
                              "SPA/PBO; not a new trial")
        orig = t[(t["strategy"] == name) & (t["kind"] == "dev")]["sharpe"].iloc[-1]
        print(f"{lab} {name}: rerun Sharpe {run.metrics.sharpe:.4f} vs logged {orig:.4f}")
        if abs(run.metrics.sharpe - orig) > 1e-3:
            raise SystemExit(f"{lab}: rerun does not reproduce the logged trial")


def ic_report(stocks, fund) -> None:
    for lab in ("A1", "A2", "A3"):
        s = A_TRIALS[lab]()
        res = V.strategy_ic(s, stocks, {"signals": fund["signals"]} if isinstance(fund, dict) else fund)
        print(f"\n== IC {lab} {s.name} composite\n{res}")
    s = A_TRIALS["A3"]()
    uni = stocks.universe
    for name, panel in s.signal_panels(stocks, fund).items():
        res = V.cross_sectional_ic(panel, stocks.open, universe=uni)
        print(f"\n== IC signal {name}\n" + res.summary.to_string(float_format=lambda v: f"{v:+.4f}"))
        print(res.by_year.to_string(float_format=lambda v: f"{v:+.4f}"))


def dsr_r1(ret: pd.Series, n: int) -> float:
    """Context only: DSR with N = the registry rule's N but the Sharpe variance of the 6 round-1 DEV
    trials alone (the intraday rows' large negative Sharpes dominate the registry variance)."""
    t = R.load_trials()
    sr = t[(t["kind"] == "dev") & t["strategy"].isin(LABELS.values())].drop_duplicates("strategy")["sharpe"]
    var = float((sr / math.sqrt(R.TRADING_DAYS)).var())
    sk, ku = R.return_moments(ret)
    return R.deflated_sharpe(R.sharpe_per_period(ret), len(ret), n, var, sk, ku)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun", action="store_true")
    ap.add_argument("--no-ic", action="store_true")
    a = ap.parse_args()
    if a.rerun or not a.no_ic:
        stocks, stock_cash, spy_panels, inputs, _delist, uni = load_data()
        fund = {"signals": inputs["signals"]}
    if a.rerun:
        rerun(stocks, stock_cash, spy_panels, fund, uni)

    n, var = R.trial_stats()
    print(f"\nRegistry: N = {n} trials, var(per-period SR) = {var:.3e}")
    for fam in ("B", "round1"):
        for mode in ("excess", "vol_matched_rf", "vol_matched"):   # vol_matched (rf = 0) kept as legacy
            print(f"\n== SPA {fam} vs SPY, {mode}\n{V.spa_registry(fam, mode=mode, n_boot=5000)}")
    for mode in ("raw", "excess"):
        print(f"\n== PBO round1 ({mode})\n{V.pbo_registry('round1', mode=mode)}")

    t = R.load_trials()
    rows = []
    for lab, name in LABELS.items():
        row = t[(t["strategy"] == name) & (t["kind"] == "dev")].iloc[-1]
        df = V.registry_returns(None, [name])[name]
        s = V.summarize(row, returns=df["ret"], bench=df["bench"], turnover=float(row["annual_turnover"]),
                        cost_bps=10.0)
        rows.append({"trial": lab, "sharpe": s["sharpe"], "carver_0.75": s["sharpe_haircut"],
                     "hl_bonferroni": s["sharpe_hl_bonferroni"], "hl_holm": s["sharpe_hl_holm"],
                     "hl_bhy": s["sharpe_hl_bhy"], "dsr": s["dsr_registry"], "dsr_r1var": dsr_r1(df["ret"], n),
                     "sr_excess": s["sharpe_excess"], "ex_hl_bonf": s["sharpe_excess_hl_bonferroni"],
                     "psr_excess": s["psr_excess"],
                     "speed_cost@10": s["speed_limit"].cost_sharpe, "speed_limit": s["speed_limit"].limit,
                     "speed_pass": s["speed_limit"].passes,
                     "speed_ex_cost@10": s["speed_limit_excess"].cost_sharpe,
                     "speed_ex_limit": s["speed_limit_excess"].limit, "speed_ex_pass": s["speed_limit_excess"].passes})
    print(f"\n== Haircuts / speed limits (N = {n})\n"
          + pd.DataFrame(rows).set_index("trial").to_string(float_format=lambda v: f"{v:.3f}"))
    if not a.no_ic:
        ic_report(stocks, fund)


if __name__ == "__main__":
    main()
