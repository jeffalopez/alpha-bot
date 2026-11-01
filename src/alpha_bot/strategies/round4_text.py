"""Round 4 (R4-1): Lazy Prices 10-K text similarity as an exclusion overlay on A1 `quality_core`.

Pre-registered in `research/prereg/round4_lazy_prices.md`; data from `data/filing_text.py`.

- `text_signal()`: wide (dates × tickers) point-in-time signal. It's `cos_tfidf_1a` where both years'
  Item 1A were natively extracted (`ok_1a`), else `cos_tfidf_full`. A filing is usable from its
  acceptance date (New York) + `lag_days`, forward-filled to the next 10-K, NaN after
  `max_stale_days`. Higher = more similar = expected better (Cohen, Malloy & Nguyen 2020).
- `bottom_quantile_mask()`: per row, names among the eligible ones with a signal whose
  percentile rank is ≤ `q`. Names without a signal are never flagged.
- `QualityCoreLazyExcl`: A1 with the composite score set to NaN for flagged names, so they can't
  enter and held ones exit at the next monthly decision (A1's buffer treats NaN as "exit").
- `quintile_spread()`: descriptive equal-weight top-minus-bottom quintile monthly return.

Text inputs come through `fundamentals`: `{"signals": <A1 panels>, "text_scores": <filing_text
scores frame>, "cik_map": {ticker: [cik, ...]}}`. Only filings available ≤ each row's date feed
that row, so the overlay is point-in-time if the score file is (IDF uses earlier filings only).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.validation import month_end_dates
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import filing_text as ft
from alpha_bot.strategies.library import QualityCore
from alpha_bot.strategies.signal import register_signal

PRIMARY = "cos_tfidf_1a"
FALLBACK = "cos_tfidf_full"


def text_signal(dates: pd.DatetimeIndex, tickers: list[str], scores: pd.DataFrame,
                cik_map: dict[str, list[int]], *, lag_days: int = 1,
                max_stale_days: int = ft.MAX_STALE_DAYS) -> pd.DataFrame:
    """Dates × tickers: `cos_tfidf_1a` if `ok_1a` else `cos_tfidf_full` (NaN where no usable score)."""
    dates = pd.DatetimeIndex(dates)
    panel = ft.lazy_prices_panel(dates, tickers, scores=scores, cik_map=cik_map, lag_days=lag_days,
                                 max_stale_days=max_stale_days)
    if panel.empty:
        return pd.DataFrame(np.nan, index=dates, columns=list(tickers))
    ok = panel["ok_1a"].eq(True) if "ok_1a" in panel else pd.Series(False, index=panel.index)
    s = panel[PRIMARY].where(ok, panel[FALLBACK]).astype(float)
    wide = s.unstack("ticker")
    return wide.reindex(index=dates, columns=list(tickers))


def bottom_quantile_mask(signal: pd.DataFrame, eligible: pd.DataFrame, q: float = 0.20) -> pd.DataFrame:
    """True where a name is eligible, has a signal, and its row percentile rank (average ties) ≤ q."""
    elig = eligible.reindex_like(signal).fillna(False).astype(bool)
    v = signal.where(elig)
    return (v.rank(axis=1, pct=True) <= q).fillna(False) & v.notna()


@register_signal
class QualityCoreLazyExcl(QualityCore):
    """R4-1: A1 `quality_core` with the bottom `exclude_quantile` of the text signal excluded."""
    name = "quality_core_lazy_excl"
    default_params = {**QualityCore.default_params, "exclude_quantile": 0.20, "lag_days": 1,
                      "max_stale_days": ft.MAX_STALE_DAYS}

    def text_panel(self, data: Panels, fundamentals: Any) -> pd.DataFrame:
        if not isinstance(fundamentals, dict) or "text_scores" not in fundamentals:
            raise KeyError(f"{self.name}: fundamentals needs 'text_scores' and 'cik_map'")
        p = self.params
        return text_signal(data.index, data.symbols, fundamentals["text_scores"], fundamentals["cik_map"],
                           lag_days=p["lag_days"], max_stale_days=p["max_stale_days"])

    def eligible(self, data: Panels) -> pd.DataFrame:
        e = data.universe if data.universe is not None else data.close.notna()
        return e.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        base = super().scores(data, fundamentals)
        excl = bottom_quantile_mask(self.text_panel(data, fundamentals), self.eligible(data),
                                    self.params["exclude_quantile"])
        return base.mask(excl)


def quintile_spread(signal: pd.DataFrame, opens: pd.DataFrame, universe: pd.DataFrame | None = None,
                    n_q: int = 5, min_names: int = 20) -> pd.DataFrame:
    """Monthly equal-weight returns of the top and bottom `n_q`-tile of `signal` at each month-end of
    `opens.index`, entered at the next open and held to the open after the next month-end (as
    `validation.cross_sectional_ic(entry="next")`). Columns: top, bottom, spread, n."""
    opens = opens.sort_index()
    idx = opens.index
    dec = month_end_dates(idx)
    pos = idx.get_indexer(dec) + 1
    px = pd.DataFrame(np.nan, index=dec, columns=opens.columns)
    valid = pos < len(idx)
    px.loc[dec[valid]] = opens.iloc[pos[valid]].to_numpy()
    fwd = px.shift(-1) / px - 1
    sc = signal.reindex(index=dec, columns=opens.columns)
    if universe is not None:
        sc = sc.where(universe.reindex(index=dec, columns=opens.columns).fillna(False).astype(bool))
    sc = sc.where(fwd.notna())
    r = sc.rank(axis=1, pct=True)
    top = fwd.where(r > 1 - 1 / n_q).mean(axis=1)
    bot = fwd.where(r <= 1 / n_q).mean(axis=1)
    n = sc.notna().sum(axis=1)
    out = pd.DataFrame({"top": top, "bottom": bot, "spread": top - bot, "n": n})
    return out[(n >= min_names) & out["spread"].notna()]
