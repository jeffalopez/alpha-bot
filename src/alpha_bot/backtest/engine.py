"""Bar-by-bar backtester.

Timing (no look-ahead):
  At the close of bar t, the strategy sees bars up to and including t and returns target
  weights. Orders fill at the OPEN of bar t+1, with slippage, then the portfolio is marked
  at each close.

Costs: slippage in basis points of the fill price (default 5 bps) plus an optional
per-order commission. Fractional shares are allowed, as on Alpaca.

Long-only (CLAUDE.md §4: no shorts, no leverage). A short is a liability with unbounded loss, and
this engine has no margin, borrow cost or forced buy-in, so simulating one would be wrong, not
merely unrealistic. `run_backtest` therefore refuses a `RiskManager` that allows shorts, and fails
loudly if the risk gate ever approves a negative target (a bug in a custom gate).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from alpha_bot.core.types import TargetWeights
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.base import Strategy

DUST = 1e-9   # orders smaller than this fraction of equity are float noise, not trades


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


def _require_long_only(risk) -> None:
    """Refuse a risk gate configured to allow shorts: the research engines are long-only (§4)."""
    if getattr(getattr(risk, "limits", None), "allow_short", False):
        raise ValueError("the backtest engines are long-only (CLAUDE.md §4: no shorts); "
                         "RiskLimits.allow_short must be False")


def _check_no_short_targets(targets: TargetWeights, when) -> None:
    """A negative weight after the risk gate is a bug in the gate, not a strategy choice: fail loudly."""
    bad = {s: w for s, w in targets.items() if w < 0}
    if bad:
        raise ValueError(f"risk gate approved short targets at {when}: {bad} (the engines are long-only)")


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
    _require_long_only(risk)
    symbols = [s for s in strategy.symbols if s in bars and not bars[s].empty]
    if not symbols:
        raise ValueError("No bars for any strategy symbol")

    opens = pd.DataFrame({s: bars[s]["open"] for s in symbols}).sort_index()
    raw_closes = pd.DataFrame({s: bars[s]["close"] for s in symbols}).sort_index()
    # bad prints (≤ 0, ±inf) are treated as missing data
    opens = opens.where((opens > 0) & (opens < float("inf")))
    raw_closes = raw_closes.where((raw_closes > 0) & (raw_closes < float("inf")))
    closes = raw_closes.ffill()
    times = closes.index

    cash = initial_cash
    shares: dict[str, float] = {s: 0.0 for s in symbols}
    pending: TargetWeights | None = None   # targets decided at prior close, filled at this open
    trades: list[Trade] = []
    equity_rows, weight_rows = [], []
    slip = costs.slippage_bps / 10_000

    def mark(prices: pd.Series) -> float:
        return cash + sum(q * prices[s] for s, q in shares.items() if q and pd.notna(prices[s]))

    for i, t in enumerate(times):
        open_px = opens.loc[t]
        close_px = closes.loc[t]

        # 1) fill orders decided at the previous close, at today's open
        if pending is not None:
            fill_px = open_px.fillna(raw_closes.loc[t])   # a symbol trades only on a day it has a bar
            px = fill_px.fillna(close_px)                 # held names without a bar are marked at last close
            equity_at_open = mark(px)
            deltas = {}
            for s in symbols:
                if pd.isna(fill_px[s]) or pd.isna(close_px[s]):   # no bar today / no close to mark at yet
                    continue
                target_qty = pending.get(s, 0.0) * equity_at_open / px[s]
                cur_w = shares[s] * px[s] / equity_at_open if equity_at_open else 0.0
                exit_ = pending.get(s, 0.0) == 0 and bool(shares[s])
                if abs(pending.get(s, 0.0) - cur_w) >= rebalance_threshold or exit_:
                    dq = target_qty - shares[s]
                    notional = abs(dq) * px[s]
                    # skip float-noise "orders", and orders worth no more than their own commission (exits
                    # excepted): paying $1 to trade $0.50 every day bleeds fees and drives cash negative
                    if notional > DUST * equity_at_open and (exit_ or notional > costs.commission_per_order):
                        deltas[s] = dq
            # sells first to free cash, then buys (scaled down if cash is short)
            for s, dq in sorted(deltas.items(), key=lambda kv: kv[1]):
                if dq < 0:
                    fill = px[s] * (1 - slip)
                    cash += -dq * fill - costs.commission_per_order
                    shares[s] += dq
                    trades.append(Trade(t, s, dq, fill, -dq * px[s] * slip + costs.commission_per_order))
            buys = {s: dq for s, dq in deltas.items() if dq > 0}
            need = sum(dq * px[s] * (1 + slip) for s, dq in buys.items())
            # scale buys so notional + slippage + commissions fit in cash (never borrow)
            avail = cash - costs.commission_per_order * len(buys)
            scale = min(1.0, avail / need) if need > 0 else 1.0
            if scale <= 0:
                buys, scale = {}, 1.0
            for s, dq in buys.items():
                dq *= scale
                if dq * px[s] <= max(DUST * equity_at_open, costs.commission_per_order):   # scaled to ~nothing
                    continue
                fill = px[s] * (1 + slip)
                cash -= dq * fill + costs.commission_per_order
                shares[s] += dq
                trades.append(Trade(t, s, dq, fill, dq * px[s] * slip + costs.commission_per_order))
            pending = None

        # 2) mark to market at the close
        equity = mark(close_px)
        equity_rows.append(equity)
        cur_weights = {s: shares[s] * close_px[s] / equity for s in symbols if shares[s] and equity}
        weight_rows.append(cur_weights)

        # 3) strategy decides at the close using ONLY data up to t
        if i + 1 < len(times):
            history = {s: bars[s].loc[:t].tail(strategy.lookback_bars) for s in symbols}
            raw = strategy.target_weights(history, t.to_pydatetime())
            pending = risk.apply(raw)
            _check_no_short_targets(pending, t)

    return BacktestResult(
        equity=pd.Series(equity_rows, index=times, name="equity"),
        weights=pd.DataFrame(weight_rows, index=times).fillna(0.0),
        trades=trades,
    )
