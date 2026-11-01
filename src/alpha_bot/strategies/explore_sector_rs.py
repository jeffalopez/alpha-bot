"""SRS-1 (exploration): relative-strength rotation across the 9 original SPDR sector ETFs.

Pre-registered in `research/prereg/explore_sector_rs_rotation.md` (Amendment A is the frozen spec).

At each month-end decision d (calendar from `data.meta["calendar"]` when present):
- R(d) = close(d) / close(`lookback` sessions earlier) − 1 on total-return closes, per sector ETF;
- if SPY close(d) < mean of SPY's last `filter_window` closes (strict), hold 100% `cash_symbol`;
- else hold the top `top_k` sectors by R(d) at 1/`top_k` each (ties: fixed ticker order).
Weights are held until the next decision. Uses data ≤ d only.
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
class SectorRSRotation(SignalStrategy):
    """SRS-1: top-K sectors by trailing return, all cash when SPY is below its long average."""
    name = "sector_rs_rotation"
    rebalance = "monthly"
    default_params = {"lookback": 126, "top_k": 3, "filter_window": 210, "sectors": SECTORS,
                      "market": "SPY", "cash_symbol": "CASH"}

    def components(self, data: Panels) -> dict[str, Any]:
        """Daily `mom` (sectors), `risk_on` (bool, NaN in warm-up) and the sector list used."""
        p = self.params
        sectors = [s for s in p["sectors"] if s in data.symbols]
        close = data.close[sectors]
        mom = close / close.shift(p["lookback"]) - 1
        spy = data.close[p["market"]] if p["market"] in data.symbols else data.benchmark["close"]
        sma = spy.rolling(p["filter_window"], min_periods=p["filter_window"]).mean()
        risk_on = (spy >= sma).astype(float).where(sma.notna() & spy.notna())
        return {"mom": mom, "risk_on": risk_on, "sectors": sectors}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        c = self.components(data)
        dec = month_end_decisions(data)
        cols = list(dict.fromkeys([*c["sectors"], p["cash_symbol"]]))
        W = pd.DataFrame(0.0, index=dec, columns=cols)
        mom = c["mom"].reindex(dec)
        on = c["risk_on"].reindex(dec)
        k = int(p["top_k"])
        for d in dec:
            if pd.isna(on.loc[d]):
                continue
            if on.loc[d] == 0.0:
                W.loc[d, p["cash_symbol"]] = 1.0
                continue
            r = mom.loc[d].dropna()
            if len(r) < k:
                continue
            order = np.argsort(-r.to_numpy(), kind="stable")[:k]
            W.loc[d, list(r.index[order])] = 1.0 / k
        return hold_between(W, data.index).reindex(columns=data.symbols, fill_value=0.0)
