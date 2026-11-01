"""Fast cross-sectional backtester (dates × symbols panels).

The bar-by-bar engine (`engine.run_backtest`) is the reference implementation and the
shape of the future live loop. This one gives the same answer much faster for hundreds of
stocks over years of daily bars. It loops over dates only, with numpy over symbols.

Timing (identical to the reference engine, no look-ahead):
  `weights.loc[t]` is a target decided at the CLOSE of session t, using data ≤ t. It fills
  at the OPEN of session t+1, with slippage charged against you. The portfolio is marked
  at each close.

Rules:
- Rebalance frequency: "daily", "weekly" (last session of each week), "monthly" (last
  session of each month), or an explicit DatetimeIndex of decision dates. Targets on other
  dates are ignored, and positions drift in between.
- Rebalance band: a symbol trades only if |target − current weight| ≥ `band`, or if the
  target is 0 while a position is held (always exit). Same rule as the reference engine.
- Costs: `slippage_bps` of each fill's notional (|Δweight| × equity), plus an optional
  per-order commission. Sells execute first, then buys, scaled down if cash runs short. An order
  worth no more than its commission is not placed (exits excepted), so fees can't bleed cash negative.
- A symbol with no open price on a fill day isn't traded that day, and it's marked at its
  last close. Non-positive or infinite prices are treated as missing.
- **Delisting:** a held symbol whose bars have ended (no valid close after that date in
  the panel) is sold at its last close, with slippage, on the next session. This assumes
  holders were cashed out at the last traded price. For bankruptcies that's usually
  optimistic.
- Long-only, always (CLAUDE.md §4: no shorts). Weights are clipped at 0, capped at `max_weight`
  if given, and scaled down if gross exceeds `max_gross`. An optional `RiskManager` is applied to
  each rebalance target via `risk.apply(targets)`. `long_only=False`, a risk gate that allows
  shorts, or a gate that approves a negative target raise `ValueError`: the engine has no margin,
  borrow or buy-in model, so a short's unbounded loss could drive equity below zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

FIELDS = ("open", "high", "low", "close", "volume")
DUST = 1e-9   # orders smaller than this fraction of equity are float noise, not trades


@dataclass
class Panels:
    """Aligned dates × symbols price panels (adjusted for splits and dividends).

    `universe` is an optional bool mask of the same shape (True = eligible that day, decided
    point-in-time). `benchmark` is an optional OHLCV DataFrame for SPY on the same index.
    """
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame
    universe: pd.DataFrame | None = None
    benchmark: pd.DataFrame | None = None
    meta: dict = field(default_factory=dict)

    @property
    def index(self) -> pd.DatetimeIndex:
        return self.close.index

    @property
    def symbols(self) -> list[str]:
        return list(self.close.columns)

    def clip(self, start=None, end=None) -> Panels:
        """Slice every panel to [start, end] (inclusive). Rows outside are removed, not hidden.
        Boolean masks, not `.loc[start:end]`, so an unsorted index can't leak rows outside the range."""
        lo = pd.Timestamp(start) if start is not None else None
        hi = pd.Timestamp(end) if end is not None else None

        def c(x):
            if x is None:
                return None
            keep = np.ones(len(x), dtype=bool)
            if lo is not None:
                keep &= x.index >= lo
            if hi is not None:
                keep &= x.index <= hi
            return x[keep]
        return replace(self, open=c(self.open), high=c(self.high), low=c(self.low), close=c(self.close),
                       volume=c(self.volume), universe=c(self.universe), benchmark=c(self.benchmark),
                       meta=dict(self.meta))

    def select(self, symbols: list[str]) -> Panels:
        def s(x):
            return None if x is None else x[symbols]
        return replace(self, open=s(self.open), high=s(self.high), low=s(self.low), close=s(self.close),
                       volume=s(self.volume), universe=s(self.universe))

    @classmethod
    def from_bars(cls, bars: dict[str, pd.DataFrame], benchmark: pd.DataFrame | None = None) -> Panels:
        """Build panels from symbol → OHLCV DataFrame (the `DataSource.get_bars` shape)."""
        syms = [s for s, df in bars.items() if df is not None and not df.empty]
        fields = {f: pd.DataFrame({s: bars[s][f] for s in syms}).sort_index() for f in FIELDS}
        idx = fields["close"].index
        if benchmark is not None:
            benchmark = benchmark.reindex(idx)
        return cls(**{f: v.reindex(idx) for f, v in fields.items()}, benchmark=benchmark)


@dataclass
class VectorResult:
    equity: pd.Series            # value at each close
    weights: pd.DataFrame        # end-of-day weights (after drift)
    turnover: pd.Series          # Σ|traded notional| / equity at that open, per session
    costs: pd.Series             # $ slippage + commission, per session
    trades: pd.Series            # number of orders, per session
    traded: pd.Series | None = None  # $ notional traded (fills + forced exits), per session

    @property
    def total_costs(self) -> float:
        return float(self.costs.sum())

    @property
    def annual_turnover(self) -> float:
        years = max(len(self.equity) / 252, 1e-9)
        return float(self.turnover.sum() / years)

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()


def rebalance_dates(index: pd.DatetimeIndex, freq: str | pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Decision dates within `index` for a frequency (last session of each week/month)."""
    if isinstance(freq, pd.DatetimeIndex | list | tuple):
        return pd.DatetimeIndex(freq).intersection(index)
    if freq == "daily":
        return index
    if freq not in ("weekly", "monthly"):
        raise ValueError(f"rebalance must be daily/weekly/monthly or dates, got {freq!r}")
    naive = index.tz_convert(None) if index.tz is not None else index
    key = naive.to_period("W-FRI" if freq == "weekly" else "M")
    s = pd.Series(np.arange(len(index)), index=index)
    last = s.groupby(key).max().values
    return index[last]


def run_vector_backtest(
    weights: pd.DataFrame,
    opens: pd.DataFrame,
    closes: pd.DataFrame,
    *,
    initial_cash: float = 100_000.0,
    slippage_bps: float = 5.0,
    commission_per_order: float = 0.0,
    rebalance: str | pd.DatetimeIndex = "daily",
    band: float = 0.01,
    start=None,
    end=None,
    max_weight: float | None = None,
    max_gross: float = 1.0,
    long_only: bool = True,
    liquidate_delisted: bool = True,
    risk=None,
    slippage_panel: pd.DataFrame | None = None,
) -> VectorResult:
    """Simulate target `weights` (dates × symbols, decided at close t) filled at open t+1.

    `opens`/`closes` are dates × symbols price panels. `weights` is aligned to them: reindexed
    to the price index, forward-filled (so a strategy can emit only rebalance-date rows), and
    NaN / ±inf is treated as 0. `start`/`end` restrict the simulated window. The first decision is at
    the close of the first session ≥ start.

    `slippage_panel` (optional, dates × symbols, bps per side) replaces the flat `slippage_bps` with
    a per-name, per-session cost: row t is charged on fills during session t (so a cost estimated
    from data ≤ the decision close must already be shifted to the fill row, see `backtest/costs.py`).
    Missing cells fall back to the last known value for that name, then to `slippage_bps`.
    """
    from alpha_bot.backtest.engine import _check_no_short_targets, _require_long_only
    if not long_only:
        raise ValueError("the backtest engines are long-only (CLAUDE.md §4: no shorts); long_only must be True")
    if risk is not None:
        _require_long_only(risk)
    closes = closes.sort_index()
    if start is not None or end is not None:
        closes = closes.loc[pd.Timestamp(start) if start is not None else None:
                            pd.Timestamp(end) if end is not None else None]
    idx = closes.index
    if len(idx) < 2:
        raise ValueError("Need at least two sessions to backtest")
    syms = list(closes.columns)
    opens = opens.reindex(index=idx, columns=syms)
    # bad prints (≤ 0, ±inf) are treated as missing data
    closes = closes.where((closes > 0) & (closes < np.inf))
    opens = opens.where((opens > 0) & (opens < np.inf))
    w = weights.reindex(columns=syms).fillna(0.0)          # NaN cell = 0; only *missing rows* carry forward
    w = w.reindex(w.index.union(idx)).ffill().reindex(idx).fillna(0.0)

    W = w.to_numpy(dtype=float)
    W = np.where(np.isfinite(W), W, 0.0)                  # ±inf is as invalid as NaN: no target
    W = np.clip(W, 0.0, None)                             # long-only (validated above)
    if max_weight is not None:
        W = np.clip(W, 0.0, max_weight)
    gross = np.abs(W).sum(axis=1, keepdims=True)
    W = np.where(gross > max_gross, W * (max_gross / np.where(gross > 0, gross, 1)), W)

    C_raw = closes.to_numpy(dtype=float)
    C = closes.ffill().to_numpy(dtype=float)              # mark price (last known close)
    OPN = opens.to_numpy(dtype=float)
    OPN = np.where(np.isnan(OPN), C_raw, OPN)                    # missing open → same-day close if it traded
    valid = ~np.isnan(C_raw)
    last_valid = np.where(valid.any(axis=0), len(idx) - 1 - np.argmax(valid[::-1], axis=0), -1)

    is_rebal = np.zeros(len(idx), dtype=bool)
    is_rebal[idx.get_indexer(rebalance_dates(idx, rebalance))] = True

    n = len(syms)
    if slippage_panel is not None:
        sp = slippage_panel.reindex(columns=syms)
        sp = sp.reindex(sp.index.union(idx)).ffill().reindex(idx)
        SLIP = np.where(np.isfinite(sp.to_numpy(dtype=float)), sp.to_numpy(dtype=float), slippage_bps) / 10_000
        SLIP = np.clip(SLIP, 0.0, None)
    else:
        SLIP = None
    slip = slippage_bps / 10_000

    def slip_cost(notional: np.ndarray, mask: np.ndarray, i: int) -> float:
        """$ slippage on fills of `notional` (the names where `mask`) during session i."""
        if SLIP is None:                       # flat rate: identical arithmetic to before per-name costs
            return float(np.sum(notional) * slip)
        return float(np.sum(notional * SLIP[i][mask]))

    shares = np.zeros(n)
    cash = float(initial_cash)
    eq = np.empty(len(idx))
    wts = np.zeros((len(idx), n))
    turn = np.zeros(len(idx))
    cost = np.zeros(len(idx))
    ntr = np.zeros(len(idx), dtype=int)
    tn = np.zeros(len(idx))
    pending: np.ndarray | None = None

    for i in range(len(idx)):
        mark_open = np.where(np.isnan(OPN[i]), C[i - 1] if i else C[i], OPN[i])
        mark_open = np.where(np.isnan(mark_open), 0.0, mark_open)

        # forced exit of names whose data has ended (delisted), at their last close
        if liquidate_delisted:
            dead = (shares != 0) & (last_valid < i)
            if dead.any():
                px = C[i][dead]
                notional = np.abs(shares[dead]) * px
                sc = slip_cost(notional, dead, i)
                cash += float(np.sum(shares[dead] * px) - sc)
                cost[i] += float(sc + commission_per_order * dead.sum())
                cash -= commission_per_order * dead.sum()
                turn_den = cash + float(np.sum(shares[~dead] * mark_open[~dead]))
                turn[i] += float(np.sum(notional) / turn_den) if turn_den > 0 else 0.0
                ntr[i] += int(dead.sum())
                tn[i] += float(np.sum(notional))
                shares[dead] = 0.0

        if pending is not None:
            # needs a fill price today, a close to mark it at, and not past its last close (delisted)
            tradable = ~np.isnan(OPN[i]) & ~np.isnan(C[i]) & (last_valid >= i)
            px = mark_open
            equity_open = cash + float(np.dot(shares, px))
            if equity_open > 0:
                cur_w = shares * px / equity_open
                diff = np.abs(pending - cur_w)
                exits = (pending == 0) & (shares != 0)
                trade = tradable & ((diff >= band) | exits)
                target_qty = np.where(px > 0, pending * equity_open / np.where(px > 0, px, 1), 0.0)
                dq = np.where(trade, target_qty - shares, 0.0)
                notional = np.abs(dq) * px
                # skip float-noise "orders", and orders worth no more than their own commission (exits excepted;
                # same rule as the reference engine)
                dq = np.where((notional > DUST * equity_open) & (exits | (notional > commission_per_order)), dq, 0.0)
                sells = dq < 0
                buys = dq > 0
                sell_notional = -dq[sells] * px[sells]
                if SLIP is None:
                    cash += float(np.sum(sell_notional) * (1 - slip)) - commission_per_order * sells.sum()
                    buy_need = float(np.sum(dq[buys] * px[buys] * (1 + slip)))
                else:
                    cash += float(np.sum(sell_notional * (1 - SLIP[i][sells]))) - commission_per_order * sells.sum()
                    buy_need = float(np.sum(dq[buys] * px[buys] * (1 + SLIP[i][buys])))
                # scale buys so notional + slippage + commissions fit in cash (never borrow)
                avail = cash - commission_per_order * buys.sum()
                scale = min(1.0, avail / buy_need) if buy_need > 0 else 1.0
                if scale <= 0:
                    dq[buys] = 0.0
                    buys = np.zeros_like(buys)
                    scale = 1.0
                dq[buys] *= scale
                dust = buys & (dq * px <= max(DUST * equity_open, commission_per_order))   # scaled to ~nothing
                dq[dust] = 0.0
                buys = buys & ~dust
                buy_notional = dq[buys] * px[buys]
                if SLIP is None:
                    cash -= float(np.sum(buy_notional) * (1 + slip)) + commission_per_order * buys.sum()
                else:
                    cash -= float(np.sum(buy_notional * (1 + SLIP[i][buys]))) + commission_per_order * buys.sum()
                shares += dq
                traded = float(np.sum(sell_notional) + np.sum(buy_notional))
                turn[i] += traded / equity_open
                slip_paid = (traded * slip if SLIP is None
                             else slip_cost(sell_notional, sells, i) + slip_cost(buy_notional, buys, i))
                cost[i] += slip_paid + commission_per_order * int(sells.sum() + buys.sum())
                ntr[i] += int(sells.sum() + buys.sum())
                tn[i] += traded
            pending = None

        mark = np.where(np.isnan(C[i]), 0.0, C[i])
        equity = cash + float(np.dot(shares, mark))
        eq[i] = equity
        if equity:
            wts[i] = shares * mark / equity

        if i + 1 < len(idx) and is_rebal[i]:
            target = W[i]
            if risk is not None:
                approved = risk.apply({s: float(x) for s, x in zip(syms, target, strict=True) if x != 0})
                _check_no_short_targets(approved, idx[i])
                target = np.array([approved.get(s, 0.0) for s in syms])
            pending = target

    return VectorResult(
        equity=pd.Series(eq, index=idx, name="equity"),
        weights=pd.DataFrame(wts, index=idx, columns=syms),
        turnover=pd.Series(turn, index=idx, name="turnover"),
        costs=pd.Series(cost, index=idx, name="costs"),
        trades=pd.Series(ntr, index=idx, name="trades"),
        traded=pd.Series(tn, index=idx, name="traded"),
    )


def with_initial_decision(index: pd.DatetimeIndex, rebalance: str | pd.DatetimeIndex, start) -> pd.DatetimeIndex:
    """Decision dates of `rebalance` on `index` plus the first session ≥ `start`.

    An evaluation window that opens between two decision dates must still hold the strategy's current
    target from its first session. Without this, a change-date schedule (B1-style `_SpyTiming`, whose
    `rebalance` lists only the days the banded exposure moved) or a month-end schedule with a mid-month
    start stays flat, with no position and no cash yield, until its next decision inside the window."""
    dates = rebalance_dates(index, rebalance)
    if start is None:
        return dates
    first = index[index >= pd.Timestamp(start)]
    return dates.union(first[:1]) if len(first) else dates


def backtest_panels(weights: pd.DataFrame, panels: Panels, **kwargs) -> VectorResult:
    """`run_vector_backtest` on a `Panels` bundle."""
    return run_vector_backtest(weights, panels.open, panels.close, **kwargs)


def benchmark_equity(panels: Panels, *, start=None, end=None, initial_cash: float = 100_000.0,
                     slippage_bps: float = 5.0) -> pd.Series:
    """Buy-and-hold of `panels.benchmark` (SPY) over the same window and cost model."""
    if panels.benchmark is None:
        raise ValueError("panels.benchmark is not set")
    b = panels.benchmark
    w = pd.DataFrame({"SPY": 1.0}, index=b.index)
    res = run_vector_backtest(w, b[["open"]].set_axis(["SPY"], axis=1), b[["close"]].set_axis(["SPY"], axis=1),
                              initial_cash=initial_cash, slippage_bps=slippage_bps, start=start, end=end,
                              rebalance="daily", band=0.01)
    return res.equity
