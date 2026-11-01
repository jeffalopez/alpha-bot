"""THE ONLY code path allowed to evaluate the HOLDOUT period (2023-01-01 → today).

CLAUDE.md §6: the holdout is touched once, on the final candidate. Never tune anything
after seeing these numbers. If the candidate fails, go back to DEV with a *new*
hypothesis. The next holdout run is then reported as look #2, #3, and so on, and every
look is logged to `research/holdout_log.csv`. Record the result in
research/topics/results-audit-holdouts.md and its one-line conclusion in RESEARCH.md too.

  python -m alpha_bot.backtest.holdout --strategy X --params '{...}' --i-understand-this-is-the-final-test

Without the flag, it prints how many holdout looks have already happened and exits
without running anything.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.research import (
    HOLDOUT,
    MIN_SLIPPAGE_BPS,
    _metrics_row,
    append_row,
    deflated_sharpe,
    git_sha,
    load_research_panels,
    load_strategy_modules,
    per_year_metrics,
    probabilistic_sharpe,
    research_dir,
    resolve_rf,
    return_moments,
    sharpe_per_period,
    trial_stats,
)
from alpha_bot.backtest.vector import Panels, backtest_panels, benchmark_equity, with_initial_decision
from alpha_bot.reports.metrics import compute_metrics, format_report
from alpha_bot.strategies.signal import SignalStrategy, get_signal_strategy

CONFIRM_FLAG = "--i-understand-this-is-the-final-test"
HOLDOUT_FIELDS = ["timestamp", "git_sha", "look_number", "strategy", "params", "period_start", "period_end",
                  "n_obs", "sharpe", "cagr", "total_return", "volatility", "max_drawdown", "alpha", "beta",
                  "bench_sharpe", "bench_cagr", "annual_turnover", "total_costs", "psr", "dsr_dev_trials",
                  "dev_trials", "slippage_bps", "universe", "notes", "sharpe_excess", "bench_sharpe_excess"]
# sharpe_excess / bench_sharpe_excess (added 2026-11-01): Sharpe in excess of T-bills (FRED DTB3, BIL
# total return as fallback) for the strategy and SPY. Gate amendment (ISSUES.md): from look #2 on,
# the holdout rule must pass on both the rf = 0 and the excess-of-T-bill Sharpe.


class HoldoutNotConfirmed(PermissionError):
    pass


def holdout_log_path() -> Path:
    return research_dir() / "holdout_log.csv"


def prior_looks(path: Path | None = None) -> int:
    p = path or holdout_log_path()
    if not p.exists() or p.stat().st_size == 0:
        return 0
    return len(pd.read_csv(p))


def run_holdout(strategy: SignalStrategy, panels: Panels, *, confirm: bool, fundamentals: Any | None = None,
                slippage_bps: float = 5.0, band: float = 0.002, initial_cash: float = 100_000.0,
                log_path: Path | None = None, trials_registry: Path | None = None, universe: str = "",
                notes: str = "", benchmark_total_return: bool = True, rf="auto") -> dict:
    """Evaluate `strategy` on HOLDOUT (warm-up data before 2023 may be used by the signal).
    Requires confirm=True. Always logs the look before returning.

    benchmark_total_return: patch distributions Alpaca's adjusted SPY misses (same rule as
    `research.run_dev`; dividend calendar from longhist's Yahoo cache, so refresh that cache
    first if the holdout runs well after it was downloaded).

    rf: T-bill returns for the excess-of-T-bill Sharpe (`research.resolve_rf`: FRED DTB3 via the
    recent-rates path, the panel's BIL closes as the fallback). Logged as `sharpe_excess` and
    `bench_sharpe_excess`."""
    if not confirm:
        raise HoldoutNotConfirmed(f"Holdout evaluation needs explicit confirmation ({CONFIRM_FLAG}).")
    if slippage_bps < MIN_SLIPPAGE_BPS:
        raise ValueError(f"slippage_bps must be ≥ {MIN_SLIPPAGE_BPS}")
    look = prior_looks(log_path) + 1
    data = panels.clip(end=HOLDOUT[1])
    if benchmark_total_return:
        from alpha_bot.data.benchmark import TR_PATCHED, with_total_return_benchmark
        data = with_total_return_benchmark(data, allow_holdout=True, log=None)
        if data.meta.get("benchmark_adjustment") == TR_PATCHED:
            notes = f"{notes} [bench:spy_tr_patched]".strip()
    w = strategy.weights(data, fundamentals)
    res = backtest_panels(w, data, start=HOLDOUT[0], slippage_bps=slippage_bps, band=band,
                          initial_cash=initial_cash,
                          rebalance=with_initial_decision(data.index, strategy.rebalance, HOLDOUT[0]))
    beq = benchmark_equity(data, start=HOLDOUT[0], initial_cash=initial_cash, slippage_bps=slippage_bps)
    rfs = resolve_rf(rf, data, res.equity.index)
    m, bm = compute_metrics(res.equity, beq, rf=rfs), compute_metrics(beq, rf=rfs)
    sr = sharpe_per_period(res.returns)
    sk, ku = return_moments(res.returns)
    n_dev, var_dev = trial_stats(trials_registry)
    row = _metrics_row(strategy.name, strategy.params, "holdout", res.equity, beq, m, bm, res, slippage_bps,
                       universe, notes)
    row.update({
        "timestamp": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "git_sha": git_sha(),
        "look_number": look, "params": json.dumps(strategy.params, sort_keys=True, default=str),
        "psr": round(probabilistic_sharpe(sr, len(res.returns), sk, ku), 4),
        "dsr_dev_trials": round(deflated_sharpe(sr, len(res.returns), n_dev, var_dev, sk, ku), 4),
        "dev_trials": n_dev,
        "bench_sharpe_excess": None if bm.sharpe_excess is None else round(bm.sharpe_excess, 4),
    })
    append_row(log_path or holdout_log_path(), HOLDOUT_FIELDS, row)
    return {"row": row, "result": res, "equity": res.equity, "bench_equity": beq, "metrics": m,
            "bench_metrics": bm}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strategy", required=True)
    p.add_argument("--params", default="{}")
    p.add_argument("--universe-size", type=int, default=500)
    p.add_argument("--slippage-bps", type=float, default=5.0)
    p.add_argument("--band", type=float, default=0.002)
    p.add_argument("--notes", default="")
    p.add_argument(CONFIRM_FLAG, dest="confirm", action="store_true")
    a = p.parse_args(argv)

    n = prior_looks()
    print(f"Prior holdout looks logged: {n}" + ("" if n == 0 else
          f"  ⚠️ this would be look #{n + 1}; results are contaminated by earlier looks"))
    if not a.confirm:
        print(f"Refusing to evaluate the holdout without {CONFIRM_FLAG}.")
        sys.exit(2)
    load_strategy_modules()
    strat = get_signal_strategy(a.strategy)(**json.loads(a.params))
    panels, uni = load_research_panels(a.universe_size)
    out = run_holdout(strat, panels, confirm=True, slippage_bps=a.slippage_bps, band=a.band, universe=uni,
                      notes=a.notes)
    r = out["row"]
    print(f"\nHOLDOUT look #{r['look_number']}: {strat}  {r['period_start']} → {r['period_end']}\n")
    print(format_report(strat.name, out["metrics"], "SPY B&H", out["bench_metrics"]))
    print(per_year_metrics(out["equity"], out["bench_equity"]).to_string(float_format=lambda x: f"{x:+.3f}"))
    print(f"\nPSR {r['psr']}  |  DSR vs {r['dev_trials']} dev trials {r['dsr_dev_trials']}")
    print(f"Sharpe after T-bills (return per unit of risk, after counting the interest cash earns): "
          f"{r.get('sharpe_excess')} vs SPY {r.get('bench_sharpe_excess')}")
    print(f"Logged to {holdout_log_path()}. Record it in research/topics/results-audit-holdouts.md. Do not tune on it.")


if __name__ == "__main__":
    main()
