"""Paper shadow test: paper fills and equity vs. what the backtest simulator assumes (CLAUDE.md §4).

- `fill_slippage`: each actual fill vs. the official **open** of its fill day (raw bars). The
  backtest assumes a fill at that open plus `slippage_bps` (5) against us. Slippage here is signed
  so that positive = worse than the open (buys above it, sells below it).
- `simulate_equity`: replays the engine's own decision log through the backtest's rules. It starts
  from the paper account at the start session, fills each logged target at the next open with
  5 bps slippage, fractional shares, the same band, min notional, and cash buffer, then marks to
  the close. Split-adjusted (not dividend-adjusted) prices are used, because Alpaca paper doesn't
  pay dividends. The paper-minus-simulator gap is the tracking error.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from alpha_bot.core.types import Side
from alpha_bot.execution.base import OrderInfo
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance


def fill_slippage(orders: list[OrderInfo], opens: dict[str, float], fill_date: str) -> list[dict]:
    rows = []
    for o in orders:
        if o.filled_qty <= 0 or not o.filled_avg_price:
            continue
        op = opens.get(o.symbol)
        sign = 1.0 if o.side == "buy" else -1.0
        bps = sign * (o.filled_avg_price / op - 1) * 1e4 if op and op > 0 else None
        rows.append({"fill_date": fill_date, "symbol": o.symbol, "side": o.side, "qty": o.filled_qty,
                     "fill_price": o.filled_avg_price, "open": op, "slippage_bps": bps,
                     "notional": o.filled_qty * o.filled_avg_price, "tif": o.time_in_force,
                     "client_order_id": o.client_order_id})
    return rows


def slippage_summary(rows: list[dict]) -> dict:
    ok = [r for r in rows if r.get("slippage_bps") is not None]
    if not ok:
        return {"n": 0, "weighted_bps": None, "mean_bps": None}
    n = np.array([r["notional"] for r in ok])
    b = np.array([r["slippage_bps"] for r in ok])
    return {"n": len(ok), "weighted_bps": float((n * b).sum() / n.sum()) if n.sum() > 0 else None,
            "mean_bps": float(b.mean()), "max_abs_bps": float(np.abs(b).max())}


def simulate_equity(start: dict, decisions: list[dict], bars: dict[str, pd.DataFrame], sessions: pd.DatetimeIndex,
                    rcfg: RebalanceConfig, slippage_bps: float = 5.0) -> pd.Series:
    """Simulated equity at each close in `sessions` (start session first).

    start = {"session", "cash", "positions_value": {sym: $}}; decisions = [{"fill_date", "weights",
    "trade": bool}]; bars = split-adjusted OHLC by symbol (session-date index).
    """
    sessions = pd.DatetimeIndex(sessions).sort_values()
    t0 = pd.Timestamp(start["session"])
    sessions = sessions[sessions >= t0]
    if len(sessions) == 0:
        return pd.Series(dtype=float)
    syms = sorted(set(start.get("positions_value", {})) | {s for d in decisions for s in d.get("weights", {})})
    close = pd.DataFrame({s: bars[s]["close"] for s in syms if s in bars}).reindex(sessions).ffill()
    opn = pd.DataFrame({s: bars[s]["open"] for s in syms if s in bars}).reindex(sessions)
    shares: dict[str, float] = {}
    for s, v in start.get("positions_value", {}).items():
        px = close[s].iloc[0] if s in close and not math.isnan(close[s].iloc[0]) else float("nan")
        shares[s] = v / px if px and not math.isnan(px) else 0.0
    cash = float(start["cash"])
    by_date = {pd.Timestamp(d["fill_date"]): d for d in decisions if d.get("trade")}
    slip = slippage_bps / 1e4
    sim_cfg = RebalanceConfig(min_notional=rcfg.min_notional, band=rcfg.band, cash_buffer=rcfg.cash_buffer,
                              order_style="day")
    eq = []
    for i, d in enumerate(sessions):
        if i > 0 and d in by_date:
            px = {s: (opn.at[d, s] if not math.isnan(opn.at[d, s]) else close[s].iloc[i - 1]) for s in close}
            px = {s: p for s, p in px.items() if p and not math.isnan(p)}
            equity_open = cash + sum(q * px.get(s, 0.0) for s, q in shares.items())
            if equity_open > 0:
                plan = plan_rebalance(by_date[d]["weights"], shares, px, equity_open, cash,
                                      fractionable={s: True for s in px}, cfg=sim_cfg)
                for o in plan.orders:
                    if o.side is Side.SELL:
                        cash += o.qty * o.est_price * (1 - slip)
                    else:
                        cash -= o.qty * o.est_price * (1 + slip)
                    shares[o.symbol] = shares.get(o.symbol, 0.0) + o.signed_qty
        mark = sum(q * (close.at[d, s] if s in close and not math.isnan(close.at[d, s]) else 0.0)
                   for s, q in shares.items())
        eq.append(cash + mark)
    return pd.Series(eq, index=sessions, name="sim_equity")


def tracking(paper: pd.Series, sim: pd.Series) -> dict:
    """Cumulative return gap and annualized daily tracking error (paper − sim) on common dates."""
    both = pd.concat([paper.rename("paper"), sim.rename("sim")], axis=1).dropna()
    if len(both) < 2:
        return {"days": max(len(both) - 1, 0), "paper_return": None, "sim_return": None, "cumulative_gap": None,
                "te_annualized": None}
    pr = both["paper"].iloc[-1] / both["paper"].iloc[0] - 1
    sr = both["sim"].iloc[-1] / both["sim"].iloc[0] - 1
    diff = both["paper"].pct_change() - both["sim"].pct_change()
    diff = diff.dropna()
    te = float(diff.std(ddof=1) * math.sqrt(252)) if len(diff) > 1 else None
    return {"days": len(both) - 1, "paper_return": float(pr), "sim_return": float(sr),
            "cumulative_gap": float(pr - sr), "te_annualized": te,
            "last_day_gap": float(diff.iloc[-1]) if len(diff) else None}
