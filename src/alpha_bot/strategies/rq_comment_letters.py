"""CL-1 (prereg `research/prereg/explore_comment_letters.md`): next-open exit/avoid overlay on event dates.

`event_exit_mask` marks, for each event (instrument, decision row d), rows d … d + `exit_sessions` − 1 of that
instrument. `apply_exit` zeroes those cells of a parent's daily target weights and scales the rest of each touched
row back up to the parent row's total (fully invested like the parent). Long-only: weights only shrink to 0 or
grow pro rata; nothing is shorted or levered beyond the parent's gross.

Timing: a weight row at d is decided at d's close and fills at the next open (`backtest/vector.py`). The event table
gives `decision` = the last session before the first open after the event became public, so the exit fills at that
open. Rebalance dates = the parent's ∪ every decision row ∪ every re-entry row (d + `exit_sessions`).

The events come from `fundamentals["exit_events"]`: a frame indexed by decision date (so `research.clip_to_dev`
clips it) with an `instrument` column. Built by `scripts/explore_comment_letters.py` (CL-1) from EDGAR dissemination
dates (`data/comment_letters.py`). Parents: `EqualWeightUniverse` (EW top-500) and A1 `quality_core`
(`QualityCoreDevPanel`).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.explore_geo import EqualWeightUniverse
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_ni_quarterly import QualityCoreDevPanel


def event_exit_mask(index: pd.DatetimeIndex, columns: pd.Index, events: pd.DataFrame, exit_sessions: int
                    ) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """(mask True = excluded, re-entry rows). Events off the index or columns are ignored."""
    idx = pd.DatetimeIndex(index)
    pos_col = {c: j for j, c in enumerate(columns)}
    m = np.zeros((len(idx), len(columns)), dtype=bool)
    reentry = []
    n = int(exit_sessions)
    if n < 1:
        raise ValueError("exit_sessions must be ≥ 1")
    if events is not None and len(events):
        dec = pd.DatetimeIndex(events.index)
        pos = idx.get_indexer(dec)
        for p, inst in zip(pos, events["instrument"].to_numpy(), strict=True):
            j = pos_col.get(inst)
            if p < 0 or j is None:
                continue
            m[p:p + n, j] = True
            if p + n < len(idx):
                reentry.append(idx[p + n])
    return pd.DataFrame(m, index=idx, columns=columns), pd.DatetimeIndex(sorted(set(reentry)))


def apply_exit(weights: pd.DataFrame, mask: pd.DataFrame) -> pd.DataFrame:
    """Zero masked cells; rescale each touched row to the parent row's total (0 if nothing is left)."""
    w = weights.fillna(0.0)
    mk = mask.reindex(index=w.index, columns=w.columns, fill_value=False).to_numpy()
    v = w.to_numpy(dtype=float).copy()
    tot = v.sum(axis=1)
    v[mk] = 0.0
    left = v.sum(axis=1)
    scale = np.where(left > 0, tot / np.where(left > 0, left, 1.0), 0.0)
    touched = mk.any(axis=1)
    v[touched] = v[touched] * scale[touched, None]
    return pd.DataFrame(v, index=w.index, columns=w.columns)


def drifted_weights(weights: pd.DataFrame, closes: pd.DataFrame, parent_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """The parent's weights as they drift with close prices since its last decision (row total kept).

    Used as the target on the overlay's extra (event / re-entry) rebalance rows, so those rows trade only the
    exited / re-entered name: every other name's target equals its drifted holding up to the pro-rata top-up,
    which is far below the rebalance band. Parent decision rows keep the parent's own targets."""
    w = weights.fillna(0.0)
    c = closes.reindex(index=w.index, columns=w.columns).ffill()
    dates = pd.DatetimeIndex(parent_dates).intersection(w.index)
    anchor = pd.Series(pd.NaT, index=w.index)
    anchor.loc[dates] = dates
    anchor = anchor.ffill()
    ok = anchor.notna().to_numpy()
    out = w.to_numpy(dtype=float).copy()
    if ok.any():
        ca = c.reindex(pd.DatetimeIndex(anchor[ok])).to_numpy(dtype=float)
        rel = c.to_numpy(dtype=float)[ok] / ca
        rel = np.where(np.isfinite(rel) & (rel > 0), rel, 1.0)
        v = out[ok] * rel
        tot = out[ok].sum(axis=1)
        s = v.sum(axis=1)
        out[ok] = np.where(s[:, None] > 0, v * (tot / np.where(s > 0, s, 1.0))[:, None], 0.0)
    return pd.DataFrame(out, index=w.index, columns=w.columns)


class _ExitOverlay:
    """Mixin: parent's `weights` → exit overlay. Subclasses set `name` and the parent as the next base."""
    overlay_params = {"exit_sessions": 50}

    def _events(self, fundamentals: Any | None) -> pd.DataFrame:
        if not isinstance(fundamentals, dict) or "exit_events" not in fundamentals:
            raise ValueError(f"{self.name}: pass fundamentals={{'exit_events': frame, ...}} (CL-1 event table)")
        return fundamentals["exit_events"]

    def _overlay(self, base: pd.DataFrame, data: Panels, fundamentals: Any | None,
                 parent_dates: pd.DatetimeIndex) -> pd.DataFrame:
        ev = self._events(fundamentals)
        mask, reentry = event_exit_mask(base.index, base.columns, ev, self.params["exit_sessions"])
        parent = pd.DatetimeIndex(parent_dates).intersection(base.index)
        starts = pd.DatetimeIndex(ev.index).intersection(base.index)
        self.rebalance = parent.union(starts).union(reentry).intersection(base.index)
        self.exit_mask_ = mask
        extra = self.rebalance.difference(parent)
        tgt = base.copy()
        if len(extra):
            tgt.loc[extra] = drifted_weights(base, data.close, parent).loc[extra]
        return apply_exit(tgt, mask)


class EwCommentLetterExit(_ExitOverlay, EqualWeightUniverse):
    """EW top-500 with the CL-1 exit/avoid overlay."""
    name = "ew_cl_exit"
    default_params = {**EqualWeightUniverse.default_params, **_ExitOverlay.overlay_params}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        base = EqualWeightUniverse.weights(self, data, fundamentals)
        return self._overlay(base, data, fundamentals, month_end_decisions(data))


class A1CommentLetterExit(_ExitOverlay, QualityCoreDevPanel):
    """A1 `quality_core` with the CL-1 exit/avoid overlay."""
    name = "quality_core_cl_exit"
    default_params = {**QualityCoreDevPanel.default_params, **_ExitOverlay.overlay_params}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        base = QualityCoreDevPanel.weights(self, data, fundamentals)
        return self._overlay(base, data, fundamentals, month_end_decisions(data))
