"""Run the pre-registered intraday trials (I1, I1b, I2, I2b, I3, I3b) on DEV SPY minute bars.

Each spec, each cost-stress run (4 and 6 bps/side) and the QQQ robustness run of the best
DEV trial is a row in `research/trials.csv`. Nothing is written unless `--log` is passed:
re-running with `--log` adds duplicate trials, which then count against the DSR.

  PYTHONPATH=src python scripts/intraday_trials.py --log [--prior-trials 9]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.intraday import MinutePanel, bench_equity, evaluate, run_intraday
from alpha_bot.backtest.research import deflated_sharpe, trial_stats
from alpha_bot.data.minute import load_minute_bars
from alpha_bot.strategies.intraday import gao_trades, noise_area_trades

WARMUP_SESSIONS = 21   # 20-day median of |r1| and 14-day noise bands are defined from here on

TRIALS = [   # (id, registry name, trade generator kwargs)
    ("I1", "intraday_momentum_gao", gao_trades, {"long_only": False}),
    ("I1b", "intraday_momentum_gao", gao_trades, {"long_only": True}),
    ("I2", "intraday_momentum_gao_filtered", gao_trades, {"filtered": True, "long_only": False}),
    ("I2b", "intraday_momentum_gao_filtered", gao_trades, {"filtered": True, "long_only": True}),
    ("I3", "noise_area_momentum", noise_area_trades, {"long_only": False}),
    ("I3b", "noise_area_momentum", noise_area_trades, {"long_only": True}),
]


def panel_for(symbol: str) -> MinutePanel:
    grid, _ = load_minute_bars(symbol)
    return MinutePanel.from_grid(grid, symbol)


def summary(tid: str, kind: str, symbol: str, rep) -> dict:
    m, res = rep.metrics, rep.result
    return {"id": tid, "kind": kind, "symbol": symbol, "cost_bps": res.params["cost_bps"],
            "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
            "pct_days": res.pct_days_traded, "n_trades": len(res.trades), "avg_trade_bps": res.avg_trade_return * 1e4,
            "avg_gross_bps": float(res.trades["gross_return"].mean() * 1e4) if len(res.trades) else 0.0,
            "corr_spy": rep.corr_spy, "psr": rep.psr, "sr_pp": rep.sr_per_period, "skew": rep.skew,
            "kurt": rep.kurt, "n_obs": len(res.returns), "bench_sharpe": rep.bench_metrics.sharpe,
            "bench_cagr": rep.bench_metrics.cagr, "bench_dd": rep.bench_metrics.max_drawdown,
            "per_year": rep.per_year["return"].round(4).to_dict(),
            "bench_per_year": rep.per_year["bench_return"].round(4).to_dict(),
            "start": str(res.equity.index[0].date()), "end": str(res.equity.index[-1].date())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true", help="append every run to research/trials.csv")
    ap.add_argument("--prior-trials", type=int, default=9, help="registry rows on main not visible here")
    ap.add_argument("--out", default=None, help="write the summary JSON here")
    a = ap.parse_args()

    spy = panel_for("SPY")
    start = spy.sessions[WARMUP_SESSIONS]
    rows, by_id = [], {}

    def run(tid, name, fn, kw, panel, kind, cost):
        res = run_intraday(panel, fn(panel, **kw), start=start, cost_bps=cost)
        bench = bench_equity(spy, res.equity.index)
        params = {**kw, "cost_bps": cost, "moc_extra_bps": 1.0, "trial_id": tid}
        rep = evaluate(name, params, res, bench, kind=kind, log=a.log, universe=f"{panel.symbol}_1min_sip",
                       notes=f"{tid} pre-registered intraday trial")
        rows.append(summary(tid, kind, panel.symbol, rep))
        return rep

    for tid, name, fn, kw in TRIALS:
        by_id[tid] = run(tid, name, fn, kw, spy, "dev", 2.0)
    for tid, name, fn, kw in TRIALS:
        for cost in (4.0, 6.0):
            run(tid, name, fn, kw, spy, "stress", cost)
    best = max(by_id, key=lambda t: by_id[t].metrics.sharpe)
    tid, name, fn, kw = next(t for t in TRIALS if t[0] == best)
    run(best, name, fn, kw, panel_for("QQQ"), "robustness", 2.0)

    n_reg, var_reg = trial_stats(variance_class="intraday")   # DSR variance rule 2026-11-18
    n_total = n_reg + a.prior_trials if a.log else len(rows) + 3 + a.prior_trials
    for r in rows:
        r["dsr"] = deflated_sharpe(r["sr_pp"], r["n_obs"], n_total, var_reg, r["skew"], r["kurt"])
        r["n_total"] = n_total
    df = pd.DataFrame(rows)
    cols = ["id", "kind", "symbol", "cost_bps", "cagr", "sharpe", "vol", "max_dd", "pct_days", "n_trades",
            "avg_trade_bps", "avg_gross_bps", "corr_spy", "psr", "dsr"]
    with pd.option_context("display.width", 200, "display.float_format", lambda x: f"{x:.4f}"):
        print(df[cols].to_string(index=False))
    print(f"\nbest DEV trial: {best}; N_total for DSR = {n_total} (registry {n_reg} + prior {a.prior_trials}); "
          f"var(SR per period) = {var_reg:.3e}")
    print(f"SPY B&H same window: CAGR {rows[0]['bench_cagr']:.2%}, Sharpe {rows[0]['bench_sharpe']:.2f}, "
          f"max DD {rows[0]['bench_dd']:.1%}")
    if a.out:
        Path(a.out).write_text(json.dumps(rows, indent=1, default=str))


if __name__ == "__main__":
    main()
