"""Per-order cost log: real paper fills vs the cost the backtest charged (slots with ``cost_log: true``).

Why: SM-1's backtest charged a per-name cost of max(15 bps, 0.10 × 21-session median (high − low)/close)
per side (`backtest/costs.py:range_cost_bps`), and that model is uncertain at the expensive tail. A real
paper account shows what fills actually cost. At submission the engine records, per order: the sizing
price (prior close), the decision-time quote (latest IEX bid/ask, with its timestamp) and the modeled
cost as of the decision close. When the fill is known (next run's reconciliation) one row per filled
order is written to ``reports/<slot>/costs.csv`` and kept in ``state["cost_log"]``:

* ``vs_open_bps``: signed fill vs the official open (raw daily bar). **Comparable to the model**,
  which charges its cost on top of the open.
* ``vs_quote_mid_bps``: signed fill vs the decision-time quote midpoint (classic implementation
  shortfall; it includes the move from the quote's time to the open, so it is noisy).
* ``vs_prior_close_bps``: signed fill vs the prior close the order was sized at (includes the
  overnight gap: mean ≈ 0, very noisy).

Sign: positive = worse for us (paid more on a buy, received less on a sell).

Caveat (stated in every summary): Alpaca *paper* fills are simulated by Alpaca from quotes, not
executed in the real opening auction, so they show no market impact and may be better than live.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.costs import DEFAULT_FLOOR_BPS, DEFAULT_K, DEFAULT_WINDOW, range_cost_bps

COLUMNS = ["fill_date", "symbol", "side", "qty", "notional", "fill_price", "open", "prior_close", "quote_bid",
           "quote_ask", "quote_ts", "modeled_bps", "vs_open_bps", "vs_quote_mid_bps", "vs_prior_close_bps",
           "order_type", "limit_price", "client_order_id"]
MAX_STATE_ROWS = 5000
PAPER_CAVEAT = "paper fills are simulated by Alpaca (no real auction, no market impact)"


def modeled_cost_bps(bars: dict[str, pd.DataFrame], symbols: list[str], t: pd.Timestamp, *, k: float = DEFAULT_K,
                     floor_bps: float = DEFAULT_FLOOR_BPS, window: int = DEFAULT_WINDOW) -> dict[str, float]:
    """symbol → the SM-1 cost (bps per side) of a fill on the session after `t`, from bars ≤ t
    (`range_cost_bps(shift=0)` at t = the backtest's row t + 1)."""
    have = [s for s in symbols if s in bars and len(bars[s].loc[:t])]
    if not have:
        return {}
    tail = {s: bars[s].loc[:t].tail(window + 5) for s in have}

    def wide(col: str) -> pd.DataFrame:
        return pd.DataFrame({s: df[col] for s, df in tail.items()})

    est = range_cost_bps(wide("high"), wide("low"), wide("close"), k=k, floor_bps=floor_bps, window=window, shift=0)
    row = est.ffill().iloc[-1]
    return {s: float(row[s]) if pd.notna(row.get(s)) else floor_bps for s in have}


def _bps(fill: float, ref: float | None, sign: float) -> float | None:
    if ref is None or not ref or not math.isfinite(ref) or ref <= 0:
        return None
    return sign * (fill / ref - 1.0) * 1e4


def cost_rows(infos: list, intents: dict[str, dict], opens: dict[str, float], fill_date: str) -> list[dict]:
    """One row per filled order of a finished run (`infos`: broker OrderInfo; `intents`: the run's
    pending-order records, keyed by client order id). Post-open buy-leg orders (``pass == "postopen"``,
    execution/postopen.py) are left out: they fill ~09:45 ET, so "vs the open" would measure the first minutes' move,
    not the auction cost this log calibrates (the report shows them as ``shadow_slippage_postopen``)."""
    rows = []
    for o in infos:
        if o.filled_qty <= 0 or not o.filled_avg_price:
            continue
        it = intents.get(o.client_order_id, {})
        if it.get("pass") == "postopen":
            continue
        sign = 1.0 if o.side == "buy" else -1.0
        px = float(o.filled_avg_price)
        bid, ask = it.get("quote_bid"), it.get("quote_ask")
        mid = (bid + ask) / 2 if bid and ask and ask >= bid > 0 else None
        rows.append({
            "fill_date": fill_date, "symbol": o.symbol, "side": o.side, "qty": o.filled_qty,
            "notional": o.filled_qty * px, "fill_price": px, "open": opens.get(o.symbol),
            "prior_close": it.get("prior_close"), "quote_bid": bid, "quote_ask": ask, "quote_ts": it.get("quote_ts"),
            "modeled_bps": it.get("modeled_bps"), "vs_open_bps": _bps(px, opens.get(o.symbol), sign),
            "vs_quote_mid_bps": _bps(px, mid, sign), "vs_prior_close_bps": _bps(px, it.get("prior_close"), sign),
            "order_type": it.get("order_type") or o.order_type, "limit_price": it.get("limit_price"),
            "client_order_id": o.client_order_id})
    return rows


def _wmean(rows: list[dict], col: str) -> tuple[float | None, int]:
    ok = [r for r in rows if r.get(col) is not None and r.get("notional")]
    w = sum(r["notional"] for r in ok)
    return (sum(r[col] * r["notional"] for r in ok) / w if w > 0 else None), len(ok)


def cost_summary(rows: list[dict]) -> dict[str, Any]:
    """Notional-weighted means (bps per side) of the real costs and of the modeled cost on the same fills."""
    out: dict[str, Any] = {"fills": len(rows), "notional": float(sum(r.get("notional") or 0 for r in rows)),
                           "caveat": PAPER_CAVEAT}
    for col in ("modeled_bps", "vs_open_bps", "vs_quote_mid_bps", "vs_prior_close_bps"):
        out[col], out[f"n_{col}"] = _wmean(rows, col)
    paired = [r for r in rows if r.get("vs_open_bps") is not None and r.get("modeled_bps") is not None]
    real, _ = _wmean(paired, "vs_open_bps")
    mod, _ = _wmean(paired, "modeled_bps")
    out["real_over_modeled"] = real / mod if real is not None and mod else None
    return out


def append_csv(path: Path | str, rows: list[dict]) -> None:
    if not rows:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with p.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def digest_line(rows: list[dict]) -> str | None:
    """The weekly digest's "modeled vs real cost" line (None when there's nothing to compare). The modeled figure is
    always SM-1's range model (`modeled_cost_bps`), whatever the slot's own backtest charged (A1's, slot3: a flat
    5 bps), so the line names the model instead of saying "the backtest assumed"."""
    s = cost_summary(rows)
    if s["vs_open_bps"] is None or s["modeled_bps"] is None:
        return None
    q = (f"; vs the quote when the order was placed {s['vs_quote_mid_bps']:+.1f} bps"
         if s["vs_quote_mid_bps"] is not None else "")
    ratio = f" ({s['real_over_modeled']:.2f}x the model)" if s["real_over_modeled"] is not None else ""
    return (f"- Modeled vs real cost: SM-1's cost model (the small/mid backtest's: at least "
            f"{DEFAULT_FLOOR_BPS:g} bps, more for wide-ranging names) puts these orders at {s['modeled_bps']:.1f} "
            f"bps per trade; "
            f"real paper fills cost {s['vs_open_bps']:+.1f} bps vs the opening price{ratio}{q}, over {s['fills']} "
            f"fills (${s['notional']:,.0f}). Caveat: {PAPER_CAVEAT}.")
