"""CLI: run a strategy backtest on Alpaca data and compare with SPY buy-and-hold.

Example:
  .venv/bin/python -m alpha_bot.backtest --strategy trend_sma --symbols SPY --start 2016-01-01
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime

import alpha_bot.strategies.builtin  # noqa: F401  (registers strategies)
from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.core.types import Timeframe
from alpha_bot.data.alpaca import AlpacaDataSource
from alpha_bot.reports.metrics import compute_metrics, format_report
from alpha_bot.strategies.base import get_strategy
from alpha_bot.strategies.builtin import BuyAndHold


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strategy", required=True)
    p.add_argument("--symbols", default="SPY", help="comma-separated")
    p.add_argument("--start", default="2016-01-01")
    p.add_argument("--end", default=None)
    p.add_argument("--cash", type=float, default=100_000)
    p.add_argument("--slippage-bps", type=float, default=5.0)
    p.add_argument("--benchmark", default="SPY")
    a = p.parse_args()

    symbols = [s.strip().upper() for s in a.symbols.split(",")]
    start = datetime.fromisoformat(a.start).replace(tzinfo=UTC)
    end = datetime.fromisoformat(a.end).replace(tzinfo=UTC) if a.end else datetime.now(UTC)

    strat = get_strategy(a.strategy)(symbols=symbols)
    bench = BuyAndHold([a.benchmark])
    data = AlpacaDataSource().get_bars(sorted(set(symbols + [a.benchmark])), Timeframe.DAY, start, end)
    costs = CostModel(slippage_bps=a.slippage_bps)

    res = run_backtest(strat, data, a.cash, costs)
    bres = run_backtest(bench, data, a.cash, costs)
    first, last = res.equity.index[0].date(), res.equity.index[-1].date()
    print(f"\n{a.strategy} on {','.join(symbols)}  |  {first} → {last}  |  "
          f"{len(res.trades)} trades, ${res.total_costs:,.0f} costs\n")
    print(format_report(a.strategy, compute_metrics(res.equity, bres.equity),
                        f"{a.benchmark} B&H", compute_metrics(bres.equity)))


if __name__ == "__main__":
    main()
