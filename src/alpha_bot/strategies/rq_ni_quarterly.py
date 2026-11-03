"""NI-Q (research queue, prereg `research/prereg/ni-quarterly.md`): quarterly net-issuance top 50 of the top 500.

`NiQuarterly` (`ni_quarterly`) = the A1 machinery (`library._QualityComposite`) with one signal, `net_issuance`
(Pontiff-Woodgate 12-month split-adjusted log share change, from `data/stock_inputs.py`, filing date + 1 day),
`min_signals` = 1, the A1 entry/exit buffer at `exit_rank` = 2 × `top_n`, equal weight (10% cap), re-formed at
month-ends whose month m has (12·year + m) mod `hold_months` == 0 (3 → calendar quarter-ends), plus the first
month-end with any score. `QualityCoreDevPanel` is the unchanged A1 `quality_core` (the prereg's `a1` comparator).

The research runner passes no fundamentals, so when `fundamentals` is None both classes load the DEV panel
`~/alpha-bot/data/cache/stock_inputs_dev.pkl` (month-ends 2016-01 → 2022-12 only). The library cuts every panel at
the data's last row, so a truncated data set never sees a later fundamentals row (no look-ahead).
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import (
    QualityCore,
    _QualityComposite,
    buffered_selection,
    equal_weights,
    hold_between,
    month_end_decisions,
)
from alpha_bot.strategies.signal import register_signal

DEV_INPUTS = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))
HOLDOUT_START = pd.Timestamp("2023-01-01")


@lru_cache(maxsize=1)
def _load_dev_inputs(path: str) -> dict:
    d = pd.read_pickle(path)
    for k, v in d["signals"].items():
        if len(v.index) and v.index.max() >= HOLDOUT_START:
            raise ValueError(f"{path}: signal {k} reaches the holdout ({v.index.max().date()}); refusing")
    return d


def dev_inputs(fundamentals: Any | None) -> Any:
    return fundamentals if fundamentals is not None else _load_dev_inputs(str(DEV_INPUTS))


def quarterly_decisions(month_ends: pd.DatetimeIndex, hold_months: int, first: pd.Timestamp | None = None
                        ) -> pd.DatetimeIndex:
    """Month-ends with (12·year + month) % hold_months == 0, plus `first` (if it is a month-end)."""
    me = pd.DatetimeIndex(month_ends)
    keep = me[((me.year * 12 + me.month) % int(hold_months)) == 0]
    if first is not None and first in me:
        keep = keep.union(pd.DatetimeIndex([first]))
    return keep


@register_signal
class NiQuarterly(_QualityComposite):
    """NI-Q: net-issuance top `top_n`, re-formed every `hold_months` (prereg ni-quarterly.md)."""
    name = "ni_quarterly"
    SIGNALS = ("net_issuance",)
    default_params = {"top_n": 50, "hold_months": 3, "max_weight": 0.10, "min_signals": 1}

    def signal_panels(self, data: Panels, fundamentals: Any | None) -> dict[str, pd.DataFrame]:
        return super().signal_panels(data, dev_inputs(fundamentals))

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        sc = self.scores(data, fundamentals)
        me = month_end_decisions(data)
        has = sc.reindex(me).notna().any(axis=1)
        first = me[has.to_numpy()][0] if has.any() else None
        dec = quarterly_decisions(me, p["hold_months"], first)
        if first is not None:
            dec = dec[dec >= first]
        self.rebalance = dec
        hold = buffered_selection(sc, dec, int(p["top_n"]), 2 * int(p["top_n"]))
        return equal_weights(hold, p["max_weight"])

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals), data.index)


class QualityCoreDevPanel(QualityCore):
    """The unchanged A1 `quality_core` (slot3 spec) that loads the DEV panel when given no fundamentals.
    Not registered (same name as A1, so its registry rows compare with A1's)."""

    def signal_panels(self, data: Panels, fundamentals: Any | None) -> dict[str, pd.DataFrame]:
        return super().signal_panels(data, dev_inputs(fundamentals))
