"""SM-1 small/mid-cap composite (EXPLORATION). Pre-registered in `research/prereg/explore_smallmid.md`.

Universe: point-in-time dollar-volume ranks 501–2000 of the survivorship-improved top-2000 build
(`rank_band_mask` over `UniverseData.ranks`). Composite = equal-weight mean of winsorized percentile
ranks of six signals (≥ 3 present), the A-library machinery (`library._QualityComposite`):

1. `gross_profitability`, 2. `accruals` (higher = lower accruals), 3. `net_issuance` (higher = less
   issuance): `data/stock_inputs.py` month-end panels (filing date + 1 day).
4. `insider_opp`: distinct opportunistic open-market buyers (Form 4 code P, not 10b5-1, not routine)
   filed in the trailing 90 days, lag 1 day (`stock_inputs.insider_panel` on
   `freakonomics.opportunistic_trades`).
5. `activist_13d`: 1 if an activist initial SC 13D on the issuer was accepted in the 60 days before
   16:00 ET on the decision date (`activist_flag_panel`), else 0.
6. `momentum_12_1`: close(t − 21) / close(t − 252) − 1 (computed here from prices ≤ t).

Portfolio: top 100 equal weight with a buffer (enter in the top 100, exit outside 250), monthly at
the month-end close, filled at the next open. Costs are not the strategy's business: the runner
passes a per-name cost panel (`backtest/costs.py`) to the engine.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.universe import membership_mask
from alpha_bot.strategies.library import _QualityComposite, gross_signal_inputs
from alpha_bot.strategies.signal import register_signal

ACTIVIST_WINDOW_DAYS = 60
KNOWN_BY_HOUR = 16          # a filing accepted before 16:00 ET on day d is known at d's close


def rank_band_mask(ranks: pd.DataFrame, index: pd.DatetimeIndex, lo: int = 501, hi: int = 2000) -> pd.DataFrame:
    """Daily bool mask: on each session, the name's rank at the latest month-end ≤ that session is in
    [lo, hi]. Ranks come from `universe.dollar_volume_ranks` (month-end × instrument, NaN = unranked)."""
    band = (ranks >= lo) & (ranks <= hi)
    return membership_mask(band, index)


def momentum_12_1(close: pd.DataFrame, lookback: int = 252, skip: int = 21) -> pd.DataFrame:
    """Raw 12-1 momentum: close(t − skip) / close(t − lookback) − 1, by session rows (data ≤ t)."""
    return close.shift(skip) / close.shift(lookback) - 1


def activist_flag_panel(events: pd.DataFrame, cik_hist: dict[str, list[int]], dates: pd.DatetimeIndex,
                        window_days: int = ACTIVIST_WINDOW_DAYS, known_by_hour: int = KNOWN_BY_HOUR
                        ) -> pd.DataFrame:
    """Dates × instruments: 1.0 if an `activist_13d` event on any CIK in the instrument's chain was
    accepted in [cut − window_days, cut), cut = date + `known_by_hour` hours (New York, tz-naive);
    0.0 otherwise. Instruments not in `cik_hist` are left out (the caller treats them as unmapped)."""
    ev = events[events["event_type"] == "activist_13d"]
    ts_by_cik = {int(k): np.sort(g["accepted_ts"].to_numpy(dtype="datetime64[ns]"))
                 for k, g in ev.groupby("cik")}
    cuts = (pd.DatetimeIndex(dates) + pd.Timedelta(hours=known_by_hour)).to_numpy(dtype="datetime64[ns]")
    lows = cuts - np.timedelta64(window_days, "D")
    out = np.zeros((len(dates), len(cik_hist)))
    for j, chain in enumerate(cik_hist.values()):
        ts = [ts_by_cik[int(k)] for k in chain if int(k) in ts_by_cik]
        if not ts:
            continue
        t = np.sort(np.concatenate(ts))
        n_before_cut = np.searchsorted(t, cuts, side="left")       # accepted strictly before the cut
        n_before_low = np.searchsorted(t, lows, side="left")
        out[:, j] = (n_before_cut > n_before_low).astype(float)
    return pd.DataFrame(out, index=pd.DatetimeIndex(dates), columns=list(cik_hist))


@register_signal
class SmallMidComposite(_QualityComposite):
    """SM-1: six-signal rank composite, top 100 / exit 250, ranks 501–2000 (via the panels' universe)."""
    name = "smallmid_composite"
    SIGNALS = ("gross_profitability", "accruals", "net_issuance", "insider_opp", "activist_13d", "momentum_12_1")
    default_params = {"top_n": 100, "exit_rank": 250, "max_weight": 0.02, "min_signals": 3}

    def signal_panels(self, data: Panels, fundamentals: Any | None) -> dict[str, pd.DataFrame]:
        """Month-end input panels forward-filled to daily rows (rows after the data's end dropped),
        plus momentum from prices."""
        f = gross_signal_inputs(fundamentals)
        idx = data.index
        out: dict[str, pd.DataFrame] = {}
        for name in self.SIGNALS:
            if name == "momentum_12_1":
                out[name] = momentum_12_1(data.close)
                continue
            if name not in f:
                raise KeyError(f"{self.name}: fundamentals input {name!r} missing")
            m = f[name].reindex(columns=data.symbols)
            m = m[m.index <= idx[-1]]
            out[name] = m.reindex(idx.union(m.index)).ffill().reindex(idx)
        return out
