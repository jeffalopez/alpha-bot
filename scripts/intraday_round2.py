"""Run the pre-registered intraday round-2 trials R2I-1 … R2I-5 (research/prereg/round2_intraday.md).

Exploration track. Base runs are logged as kind="exploration", cost-stress runs as kind="stress".
Nothing is written unless `--log` is passed: re-running with `--log` adds duplicate trials,
which then count against the DSR.

  PYTHONPATH=src python scripts/intraday_round2.py --log [--prior-trials 0] [--out results.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.intraday import AuctionPrices, MinutePanel, evaluate, run_auction, run_intraday
from alpha_bot.backtest.research import deflated_sharpe, trial_stats
from alpha_bot.data.minute import load_daily_auction_bars, load_minute_bars
from alpha_bot.strategies.intraday import (
    month_end_rebalance,
    noise_area_trades,
    overnight_after_selloff,
    overnight_hold,
    turn_of_month,
)

START = pd.Timestamp("2016-04-01")      # first session on/after this date; same window for every trial
AUCTION_COSTS = (1.0, 2.5, 5.0)         # per side: base, §6 floor (5 bp round trip), 2× floor
NOISE_COSTS = ((2.0, 1.0), (2.0, 3.0), (4.0, 4.0))   # (market entry, CLS exit) per side
FLOOR_INDEX = 1


def summary(tid: str, kind: str, symbol: str, cost: str, rep, floor: bool) -> dict:
    m, res = rep.metrics, rep.result
    t = res.trades
    yrs = rep.per_year["return"]
    return {"id": tid, "kind": kind, "symbol": symbol, "cost": cost, "floor": floor,
            "cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
            "time_in_mkt": res.time_in_market if res.time_in_market is not None else res.pct_days_traded,
            "n_trades": len(t), "avg_net_bps": float(t["net_return"].mean() * 1e4) if len(t) else 0.0,
            "avg_gross_bps": float(t["gross_return"].mean() * 1e4) if len(t) else 0.0,
            "corr_spy": rep.corr_spy, "psr": rep.psr, "sr_pp": rep.sr_per_period, "skew": rep.skew,
            "kurt": rep.kurt, "n_obs": len(res.returns), "years_pos": int((yrs > 0).sum()),
            "bench_sharpe": rep.bench_metrics.sharpe, "bench_cagr": rep.bench_metrics.cagr,
            "bench_dd": rep.bench_metrics.max_drawdown, "per_year": yrs.round(4).to_dict(),
            "bench_per_year": rep.per_year["bench_return"].round(4).to_dict(),
            "start": str(res.equity.index[1].date()), "end": str(res.equity.index[-1].date())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true", help="append every run to research/trials.csv")
    ap.add_argument("--prior-trials", type=int, default=0, help="registry rows on main not visible here")
    ap.add_argument("--out", default=None, help="write the summary JSON here")
    a = ap.parse_args()

    px = {s: AuctionPrices.from_daily(load_daily_auction_bars(s), s) for s in ("SPY", "QQQ")}
    ief = AuctionPrices.from_daily(load_daily_auction_bars("IEF"), "IEF")
    mp = {s: MinutePanel.from_grid(load_minute_bars(s)[0], s) for s in ("SPY", "QQQ")}
    for s in px:
        if not px[s].sessions.equals(mp[s].sessions):
            raise RuntimeError(f"{s}: daily and minute sessions differ")
    spy = px["SPY"]
    start = spy.sessions[spy.sessions >= START][0]
    rows = []

    def bench_for(idx):
        c = spy.close.reindex(idx)
        return 100_000.0 * c / c.iloc[0]

    def log_run(tid, name, params, res, symbol, i, cost_label):
        kind = "exploration" if i == 0 else "stress"
        params = {**params, **res.params, "trial_id": tid, "prereg": "research/prereg/round2_intraday.md"}
        rep = evaluate(name, params, res, bench_for(res.equity.index), kind=kind, log=a.log,
                       universe=f"{symbol}_auction" if "fills" in res.params else f"{symbol}_1min_sip",
                       notes=f"{tid} intraday round 2 (exploration track)")
        rows.append(summary(tid, kind, symbol, cost_label, rep, i == FLOOR_INDEX))

    auction_trials = [
        ("R2I-1", "overnight_hold", {}, {s: overnight_hold(px[s].sessions) for s in ("SPY", "QQQ")}),
        ("R2I-2", "overnight_after_selloff", {"quantile": 1 / 3, "lookback": 252, "min_periods": 60,
                                              "signal": "15:00->15:50"},
         {s: overnight_after_selloff(mp[s]) for s in ("SPY", "QQQ")}),
        ("R2I-3", "month_end_rebalance", {"bond": "IEF", "signal_from_end": 4, "entry_from_end": 3},
         {"SPY": month_end_rebalance(spy.sessions, spy.close, ief.close.reindex(spy.sessions))}),
        ("R2I-4", "turn_of_month", {"entry_from_end": 1, "exit_day": 3}, {"SPY": turn_of_month(spy.sessions)}),
    ]
    for tid, name, params, by_sym in auction_trials:
        for sym, x in by_sym.items():
            for i, c in enumerate(AUCTION_COSTS):
                res = run_auction(px[sym], x, start=start, cost_bps=c)
                log_run(tid, name, params, res, sym, i, f"{c:g}/side auction")

    for sym in ("SPY", "QQQ"):
        trades = noise_area_trades(mp[sym], long_only=True)
        for i, (ce, cx) in enumerate(NOISE_COSTS):
            res = run_intraday(mp[sym], trades, start=start, cost_bps=ce, close_auction=px[sym].close,
                               moc_cost_bps=cx)
            log_run("R2I-5", "noise_area_momentum", {"long_only": True, "lookback": 14, "every": 30},
                    res, sym, i, f"{ce:g} mkt + {cx:g} CLS")

    n_reg, var_reg = trial_stats(variance_class="intraday")   # DSR variance rule 2026-11-18
    n_total = (n_reg if a.log else n_reg + len(rows)) + a.prior_trials
    for r in rows:
        r["dsr"] = deflated_sharpe(r["sr_pp"], r["n_obs"], n_total, var_reg, r["skew"], r["kurt"])
        r["n_total"] = n_total
        r["pass"] = bool(r["floor"] and r["sharpe"] >= r["bench_sharpe"] and r["psr"] >= 0.90
                         and r["years_pos"] >= 4)
    df = pd.DataFrame(rows)
    cols = ["id", "symbol", "kind", "cost", "cagr", "sharpe", "vol", "max_dd", "time_in_mkt", "n_trades",
            "avg_net_bps", "avg_gross_bps", "corr_spy", "psr", "dsr", "years_pos", "pass"]
    with pd.option_context("display.width", 250, "display.float_format", lambda v: f"{v:.4f}"):
        print(df[cols].to_string(index=False))
        print(pd.DataFrame({f"{r['id']} {r['symbol']}": r["per_year"] for r in rows if r["kind"] == "exploration"}
                           ).T.to_string())
    print(f"\nN_total for DSR = {n_total} (registry {n_reg}{'' if a.log else ' + this run'} + prior "
          f"{a.prior_trials}); var(SR per period) = {var_reg:.3e}")
    print(f"SPY B&H same window: CAGR {rows[0]['bench_cagr']:.2%}, Sharpe {rows[0]['bench_sharpe']:.2f}, "
          f"max DD {rows[0]['bench_dd']:.1%}, per year {rows[0]['bench_per_year']}")
    if a.out:
        Path(a.out).write_text(json.dumps(rows, indent=1, default=str))


if __name__ == "__main__":
    main()
