"""Bar-by-bar backtester.

Timing (no look-ahead):
  At the close of bar t, the strategy sees bars up to and including t and returns target
  weights. Orders fill at the OPEN of bar t+1, with slippage, then the portfolio is marked
  at each close.

Costs: slippage in basis points of the fill price (default 5 bps) plus an optional
per-order commission. Fractional shares are allowed, as on Alpaca.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from alpha_bot.core.types import TargetWeights
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.base import Strategy


@dataclass(frozen=True)
class CostModel:
    slippage_bps: float = 5.0        # applied against you on every fill
    commission_per_order: float = 0.0


@dataclass
class Trade:
    time: pd.Timestamp
    symbol: str
    qty: float          # + buy, - sell
    price: float        # fill price incl. slippage
    cost: float         # commission + slippage cost in $


@dataclass
class BacktestResult:
    equity: pd.Series                      # portfolio value at each close
    weights: pd.DataFrame                  # end-of-bar weights per symbol
    trades: list[Trade] = field(default_factory=list)

    @property
    def total_costs(self) -> float:
        return sum(t.cost for t in self.trades)


def run_backtest(
    strategy: Strategy,
    bars: dict[str, pd.DataFrame],
    initial_cash: float = 100_000.0,
    costs: CostModel | None = None,
    risk: RiskManager | None = None,
    rebalance_threshold: float = 0.01,
) -> BacktestResult:
    """Simulate `strategy` over `bars` (symbol -> OHLCV DataFrame indexed by timestamp)."""
    costs = costs or CostModel()
    risk = risk or RiskManager(RiskLimits(max_position_weight=1.0))
    symbols = [s for s in strategy.symbols if s in bars and not bars[s].empty]
    if not symbols:
        raise ValueError("No bars for any strategy symbol")

    opens = pd.DataFrame({s: bars[s]["open"] for s in symbols}).sort_index()
    closes = pd.DataFrame({s: bars[s]["close"] for s in symbols}).sort_index()
    closes = closes.ffill()
    times = closes.index

    cash = initial_cash
    shares: dict[str, float] = {s: 0.0 for s in symbols}
    pending: TargetWeights | None = None   # targets decided at prior close, filled at this open
    trades: list[Trade] = []
    equity_rows, weight_rows = [], []
    current_day = None
    day_open_equity = initial_cash
    slip = costs.slippage_bps / 10_000

    def mark(prices: pd.Series) -> float:
        return cash + sum(q * prices[s] for s, q in shares.items() if q and pd.notna(prices[s]))

    for i, t in enumerate(times):
        open_px = opens.loc[t]
        close_px = closes.loc[t]

        if current_day != t.date():
            current_day = t.date()
            risk.new_day()
            prev_close = closes.iloc[i - 1] if i > 0 else close_px
            day_open_equity = mark(prev_close)

        # 1) fill orders decided at the previous close, at today's open
        if pending is not None:
            px = open_px.fillna(close_px)
            equity_at_open = mark(px)
            deltas = {}
            for s in symbols:
                if pd.isna(px[s]):
                    continue
                target_qty = pending.get(s, 0.0) * equity_at_open / px[s]
                cur_w = shares[s] * px[s] / equity_at_open if equity_at_open else 0.0
                if abs(pending.get(s, 0.0) - cur_w) >= rebalance_threshold or (pending.get(s, 0.0) == 0 and shares[s]):
                    deltas[s] = target_qty - shares[s]
            # sells first to free cash, then buys (scaled down if cash is short)
            for s, dq in sorted(deltas.items(), key=lambda kv: kv[1]):
                if dq < 0:
                    fill = px[s] * (1 - slip)
                    cash += -dq * fill - costs.commission_per_order
                    shares[s] += dq
                    trades.append(Trade(t, s, dq, fill, -dq * px[s] * slip + costs.commission_per_order))
            buys = {s: dq for s, dq in deltas.items() if dq > 0}
            need = sum(dq * px[s] * (1 + slip) + costs.commission_per_order for s, dq in buys.items())
            scale = min(1.0, cash / need) if need > 0 else 1.0
            for s, dq in buys.items():
                dq *= scale
                fill = px[s] * (1 + slip)
                cash -= dq * fill + costs.commission_per_order
                shares[s] += dq
                trades.append(Trade(t, s, dq, fill, dq * px[s] * slip + costs.commission_per_order))
            pending = None

        # 2) mark to market at the close; risk check
        equity = mark(close_px)
        equity_rows.append(equity)
        cur_weights = {s: shares[s] * close_px[s] / equity for s in symbols if shares[s] and equity}
        weight_rows.append(cur_weights)
        risk.check_daily_loss(day_open_equity, equity)

        # 3) strategy decides at the close using ONLY data up to t
        if i + 1 < len(times):
            history = {s: bars[s].loc[:t].tail(strategy.lookback_bars) for s in symbols}
            raw = strategy.target_weights(history, t.to_pydatetime())
            pending = risk.apply(raw, cur_weights)

    return BacktestResult(
        equity=pd.Series(equity_rows, index=times, name="equity"),
        weights=pd.DataFrame(weight_rows, index=times).fillna(0.0),
        trades=trades,
    )
