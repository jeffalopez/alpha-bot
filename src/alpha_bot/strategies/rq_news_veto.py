"""NS-2 (prereg `research/prereg/ns2-news-veto.md`): 8-K-dated bad-news veto on A1 `quality_core`.

An **event** is (instrument i, session s) with SPY-adjusted close-to-close return ≤ −5%, i in the point-in-time
universe on s, and ≥ 1 8-K (of the trial's item set) whose *known session* is s: accepted at or after the prior
session's 16:00 ET and before s's 16:00 ET (`backtest/events.known_sessions`; after-close acceptances map to the next
session). Everything is known at s's close, so the veto's first weight row is s itself (decided at the close, filled at
the next open). The overlay (`rq_comment_letters._ExitOverlay`) zeroes i on rows s … s + 59 and redistributes the
excluded weight pro rata. Research: `research/topics/news-shocks.md` → Testable hypotheses → NS-2.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest import events as BE
from alpha_bot.backtest.vector import Panels
from alpha_bot.data.events import parse_items
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.rq_comment_letters import _ExitOverlay
from alpha_bot.strategies.rq_ni_quarterly import QualityCoreDevPanel

THRESHOLD = -0.05
VETO_SESSIONS = 60
ITEM_SETS: dict[str, frozenset[str] | None] = {"any": None, "items": frozenset({"5.02", "4.02", "8.01", "1.05"})}


def filter_items(filings: pd.DataFrame, items: Iterable[str] | None) -> pd.DataFrame:
    """8-Ks whose `items` contain at least one of ``items`` (None = every 8-K)."""
    if items is None:
        return filings
    want = frozenset(items)
    keep = filings["items"].map(lambda x: bool(parse_items(x) & want)).astype(bool)
    return filings[keep]


def filing_matrix(filings: pd.DataFrame, index: pd.DatetimeIndex, columns: pd.Index) -> pd.DataFrame:
    """True where instrument (column) has ≥ 1 8-K known at that session's close (`known_sessions`)."""
    m = pd.DataFrame(False, index=pd.DatetimeIndex(index), columns=columns)
    if filings is None or not len(filings):
        return m
    known = BE.known_sessions(filings["accepted_ts"].reset_index(drop=True), m.index)
    pos = m.index.get_indexer(pd.DatetimeIndex(known))
    col = {c: j for j, c in enumerate(columns)}
    v = m.to_numpy().copy()
    for p, inst in zip(pos, filings["instrument"].to_numpy(), strict=True):
        j = col.get(inst)
        if p >= 0 and j is not None:
            v[p, j] = True
    return pd.DataFrame(v, index=m.index, columns=columns)


def adjusted_returns(close: pd.DataFrame, bench_close: pd.Series) -> pd.DataFrame:
    """Close-to-close return minus SPY's on the same session (NaN if either close is missing)."""
    r = close.pct_change(fill_method=None)
    b = pd.Series(bench_close).reindex(close.index).pct_change(fill_method=None)
    return r.sub(b, axis=0)


def shock_events(close: pd.DataFrame, bench_close: pd.Series, universe: pd.DataFrame | None,
                 filings: pd.DataFrame, threshold: float = THRESHOLD) -> pd.DataFrame:
    """Events indexed by session s (the veto's first decision row), columns instrument and adj_ret."""
    adj = adjusted_returns(close, bench_close)
    has = filing_matrix(filings, close.index, close.columns)
    hit = (adj <= threshold).fillna(False) & has
    if universe is not None:
        hit &= universe.reindex(index=close.index, columns=close.columns).fillna(False).astype(bool)
    rows, cols = np.nonzero(hit.to_numpy())
    out = pd.DataFrame({"instrument": close.columns[cols].to_numpy(),
                        "adj_ret": adj.to_numpy()[rows, cols]},
                       index=pd.DatetimeIndex(close.index[rows], name="date"))
    return out.sort_index(kind="stable")


class A1NewsShockVeto(_ExitOverlay, QualityCoreDevPanel):
    """A1 `quality_core` with the NS-2 60-session news-shock veto. `item_set` picks the trial's event table from
    ``fundamentals["shock_events"][item_set]`` (so the registry label and the data cannot disagree)."""
    name = "quality_core_ns2_veto"
    default_params = {**QualityCoreDevPanel.default_params, "exit_sessions": VETO_SESSIONS, "item_set": "any"}

    def _events(self, fundamentals: Any | None) -> pd.DataFrame:
        key = self.params["item_set"]
        if key not in ITEM_SETS:
            raise ValueError(f"{self.name}: item_set must be one of {sorted(ITEM_SETS)}")
        if not isinstance(fundamentals, dict) or key not in fundamentals.get("shock_events", {}):
            raise ValueError(f"{self.name}: pass fundamentals={{'shock_events': {{'{key}': frame}}, ...}}")
        return fundamentals["shock_events"][key]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        base = QualityCoreDevPanel.weights(self, data, fundamentals)
        return self._overlay(base, data, fundamentals, month_end_decisions(data))
