"""EFR-1 (exploration): ETF creation/redemption flow reversal on the 9 original Select Sector SPDRs, as a long-only
tilt overlay on SPY. Pre-registered in `research/prereg/etf-flow-reversal.md`.

Mechanism (Brown-Davies-Ringgenberg, RF 2021; 2017 draft read 2026-11-18): month-t share growth of an ETF (net
creations − redemptions by authorized participants) proxies non-fundamental demand; prices overshoot with it and
reverse over the next 1-3 months, so low-flow (outflow) ETFs beat high-flow ETFs next month.

At each month-end decision d (calendar from `data.meta["calendar"]` when present):
- S(x) = the latest State Street shares-outstanding row dated <= session x, forward-filled onto the trading calendar
  for at most `max_stale` (7) calendar days; the decision uses S lagged `lag` sessions (row dated <= d−lag: a row
  dated t is published before the open of t+1, never on t; `data/ssga_shares.py` → Publication timing);
- flow_i(d) = ln S_i(d−lag) − ln S_i(d−lag−lookback) for each sector i;
- hold (1 − sleeve) in `market` (SPY) + sleeve / top_k in each of the `top_k` sectors with the LOWEST flow (largest
  relative outflows; ties: fixed ticker order). Fewer than top_k finite flows → 100% market.
`mode="ew_control"` ignores flows: (1 − sleeve) market + sleeve / 9 in every sector (isolates the flow signal from a
plain equal-weight-sector tilt). Weights are held to the next decision; the engine fills at the next open. Long-only,
weights sum to 1, no leverage. Causal: row d uses prices and share rows dated <= d − lag only.

Shares are injected (`shares=` DataFrame, dates × tickers) so tests need no network; they are not a logged param.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

SECTORS: tuple[str, ...] = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")


@register_signal
class FlowReversalTilt(SignalStrategy):
    """SPY + a sleeve in the top_k sectors with the largest 1-month relative share outflows."""
    name = "etf_flow_reversal"
    rebalance: Any = "monthly"
    default_params = {"sectors": SECTORS, "market": "SPY", "lookback": 21, "top_k": 3, "sleeve": 0.5, "lag": 1,
                      "max_stale": 7, "mode": "low_flow"}

    def __init__(self, shares: pd.DataFrame | None = None, **params: Any) -> None:
        super().__init__(**params)
        self.shares = shares
        p = self.params
        if not 0.0 <= float(p["sleeve"]) <= 1.0:
            raise ValueError("sleeve must be in [0, 1]")
        if int(p["lag"]) < 0 or int(p["lookback"]) < 1 or int(p["top_k"]) < 1:
            raise ValueError("lag >= 0, lookback >= 1 and top_k >= 1 required")
        if p["mode"] not in ("low_flow", "ew_control"):
            raise ValueError(f"unknown mode {p['mode']!r}")

    def aligned_shares(self, data: Panels) -> pd.DataFrame:
        """Shares on the trading calendar: the latest issuer row dated <= each session, NaN when that row is more
        than `max_stale` calendar days old (a gap in the issuer file is never bridged for long)."""
        p = self.params
        if self.shares is None:
            raise ValueError("FlowReversalTilt needs shares= (dates × tickers shares outstanding)")
        cal = data.index
        sec = [s for s in p["sectors"] if s in data.symbols]
        sh = self.shares.reindex(columns=sec).sort_index()
        sh = sh[sh.index <= cal.max()]                       # nothing dated after the panel's last session
        u = sh.index.union(cal)
        out = sh.reindex(u).ffill().reindex(cal)
        last = pd.DataFrame({c: pd.Series(sh.index.where(sh[c].notna()), index=sh.index) for c in sec})
        last = last.reindex(u).ffill().reindex(cal)
        age = last.apply(lambda col: (cal - pd.DatetimeIndex(col)).days)
        age.index = cal
        return out.where(age <= int(p["max_stale"]))

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """−flow (higher = larger outflow = more attractive), row d uses share rows dated <= d − lag."""
        p = self.params
        s = np.log(self.aligned_shares(data).where(lambda x: x > 0)).shift(int(p["lag"]))
        return -(s - s.shift(int(p["lookback"])))

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        k, sleeve, mkt = int(p["top_k"]), float(p["sleeve"]), p["market"]
        sec = [s for s in p["sectors"] if s in data.symbols]
        dec = month_end_decisions(data)
        sc = self.scores(data) if p["mode"] == "low_flow" else None
        rows = {}
        for d in dec:
            row = pd.Series(0.0, index=data.symbols)
            if p["mode"] == "ew_control":
                row[mkt] = 1.0 - sleeve
                for s in sec:
                    row[s] += sleeve / len(sec)
            else:
                v = sc.loc[d, sec].astype(float)
                v = v[np.isfinite(v)]
                if len(v) < k:
                    row[mkt] = 1.0
                else:
                    order = sorted(range(len(v)), key=lambda i: -v.iloc[i])   # stable: earlier ticker wins ties
                    row[mkt] = 1.0 - sleeve
                    for i in order[:k]:
                        row[v.index[i]] += sleeve / k
            rows[d] = row
        if not rows:
            return pd.DataFrame(0.0, index=pd.DatetimeIndex([]), columns=data.symbols)
        return pd.DataFrame(rows).T

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = pd.DatetimeIndex(dw.index)
        return hold_between(dw, data.index)
