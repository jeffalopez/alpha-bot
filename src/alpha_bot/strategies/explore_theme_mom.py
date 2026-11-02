"""TM-1 (exploration): systematic "theme riding" on the point-in-time top-500 universe.

Pre-registered in `research/prereg/explore_theme_mom.md` (frozen before any run). Two specs:

- `IndustryMomentumTop500` (`industry_mom_top500`, spec TM-A; Moskowitz & Grinblatt, JF 1999): at each
  month-end decision d, every eligible member with a Fama-French-49 industry (`data/ff49.py`, point-in-time
  SIC, "Other" excluded) gets its formation return close[d − skip] / close[d − lookback] − 1 (rows = sessions).
  An industry's score is the equal-weight mean over its members that have one; industries with fewer than
  `min_members` such members are skipped. Hold the `top_k` best industries, 1/`top_k` each, split equally
  among the members that were counted. Fully invested, held to the next decision.
- `VolScaledMomentumTop500` (`mom12_1_volscaled_top500`, spec TM-B; Jegadeesh & Titman, JF 1993; risk
  management after Barroso & Santa-Clara, JFE 2015): hold the `top_n` eligible members with the best
  close[d − 21] / close[d − 252] − 1, equal weight, scaled by e = min(1, `target_vol` / σ̂), where σ̂ is the
  annualized std of the equal-weight basket of *today's* `top_n` names over the last `vol_window` daily returns
  ending at d (an ex-ante estimate; needs ≥ 80% of the window). 1 − e goes to the `cash_symbol` column (a
  T-bill index) if present. `target_vol=None` switches the scaling off (exposure 1).

Industry labels come in through `fundamentals["industry"]`: a frame indexed by decision dates × symbols
holding FF-49 short names (or None), built point-in-time by `industry_panel()`. Every row d uses data ≤ d only.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.ff49 import ff49_industry
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

TRADING_DAYS = 252
EXCLUDED_INDUSTRIES = ("Other",)


def formation_return(close: pd.DataFrame, lookback: int, skip: int) -> pd.DataFrame:
    """close[t − skip] / close[t − lookback] − 1 (session rows); NaN where either price is missing."""
    return close.shift(skip) / close.shift(lookback) - 1


def _eligible(data: Panels) -> pd.DataFrame:
    e = data.universe if data.universe is not None else data.close.notna()
    return e.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()


def industry_panel(dates: Iterable, symbols: Sequence[str], *, pit_sic: pd.DataFrame | None,
                   current_sic: Mapping[str, int | None]) -> tuple[pd.DataFrame, dict[str, float]]:
    """FF-49 industry per (date, symbol): the point-in-time SIC from `pit_sic` (index (date, ticker), column
    `sic`: the latest 10-K header available on that date) where present, else the symbol's current EDGAR SIC.
    Returns (frame dates × symbols of industry names or None, coverage stats)."""
    dates = pd.DatetimeIndex(sorted({pd.Timestamp(d).normalize() for d in dates}))
    cur = pd.Series({s: current_sic.get(s) for s in symbols}, dtype=object)
    sic = pd.DataFrame(np.tile(cur.to_numpy(dtype=object), (len(dates), 1)), index=dates, columns=list(symbols),
                       dtype=object)
    used_pit = pd.DataFrame(False, index=dates, columns=list(symbols))
    if pit_sic is not None and len(pit_sic):
        p = pit_sic["sic"].dropna()
        p = p[~p.astype(str).str.strip().isin(["", "0", "0000"])]
        w = p.unstack("ticker").reindex(index=dates, columns=list(symbols))
        m = w.notna()
        sic = sic.where(~m, w)
        used_pit = m
    ind = sic.map(lambda v: ff49_industry(v) if v is not None and not (isinstance(v, float) and math.isnan(v))
                  else None)
    known = ind.notna().to_numpy().sum()
    stats = {"cells": float(ind.size), "known": float(known),
             "pit_share_of_known": float(used_pit.to_numpy().sum() / known) if known else math.nan}
    if pit_sic is not None and len(pit_sic):
        cur_ind = pd.DataFrame(np.tile(cur.map(lambda v: ff49_industry(v) if v is not None else None)
                                       .to_numpy(dtype=object), (len(dates), 1)), index=dates, columns=list(symbols))
        both = used_pit & cur_ind.notna()
        diff = (ind != cur_ind) & both
        stats["pit_differs_from_current_share"] = float(diff.to_numpy().sum() / max(both.to_numpy().sum(), 1))
    return ind, stats


def _industries(fundamentals: Any) -> pd.DataFrame:
    if not isinstance(fundamentals, dict) or "industry" not in fundamentals:
        raise ValueError("industry_mom_top500 needs fundamentals={'industry': <dates × symbols FF-49 names>}")
    return fundamentals["industry"]


def industry_scores(data: Panels, industry: pd.DataFrame, lookback: int, skip: int, min_members: int,
                    decisions: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(per-decision industry scores: decisions × industries, per-decision member returns used: decisions ×
    symbols). Members: eligible on d, with a known, non-excluded industry and a formation return."""
    fr = formation_return(data.close, lookback, skip).reindex(decisions)
    el = _eligible(data).reindex(decisions).fillna(False).astype(bool)
    lab = industry.reindex(index=decisions, columns=data.close.columns)
    ok = el & fr.notna() & lab.notna() & ~lab.isin(EXCLUDED_INDUSTRIES)
    used = fr.where(ok)
    rows = {}
    for d in decisions:
        r = used.loc[d].dropna()
        if r.empty:
            rows[d] = pd.Series(dtype=float)
            continue
        g = r.groupby(lab.loc[d, r.index].astype(str))
        s = g.mean()
        rows[d] = s[g.size() >= min_members]
    scores = pd.DataFrame(rows).T.reindex(decisions)
    return scores, used


@register_signal
class IndustryMomentumTop500(SignalStrategy):
    """TM-A: hold the members of the `top_k` FF-49 industries by 6-1 month return, monthly."""
    name = "industry_mom_top500"
    rebalance = "monthly"
    default_params = {"lookback": 126, "top_k": 6, "skip": 21, "min_members": 3}

    def industry_weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        dec = month_end_decisions(data)
        lab = _industries(fundamentals)
        sc, used = industry_scores(data, lab, p["lookback"], p["skip"], p["min_members"], dec)
        lab = lab.reindex(index=dec, columns=data.close.columns)
        w = pd.DataFrame(0.0, index=dec, columns=data.close.columns)
        for d in dec:
            s = sc.loc[d].dropna()
            if s.empty:
                continue
            top = s.sort_values(ascending=False, kind="stable").index[: p["top_k"]]
            members = used.loc[d].dropna().index
            lab_d = lab.loc[d, members].astype(str)
            for ind_name in top:
                names = members[(lab_d == ind_name).to_numpy()]
                w.loc[d, names] = 1.0 / len(top) / len(names)
        return w

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Each eligible member's industry score (for the cross-sectional IC screen)."""
        p = self.params
        dec = month_end_decisions(data)
        lab = _industries(fundamentals)
        sc, used = industry_scores(data, lab, p["lookback"], p["skip"], p["min_members"], dec)
        lab = lab.reindex(index=dec, columns=data.close.columns)
        out = pd.DataFrame(np.nan, index=dec, columns=data.close.columns)
        for d in dec:
            m = used.loc[d].notna()
            out.loc[d, m] = lab.loc[d, m].map(sc.loc[d]).to_numpy(dtype=float)
        return out

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.industry_weights(data, fundamentals), data.index)


@register_signal
class VolScaledMomentumTop500(SignalStrategy):
    """TM-B: top-`top_n` 12-1 month momentum, equal weight, exposure min(1, target_vol / σ̂), rest in T-bills."""
    name = "mom12_1_volscaled_top500"
    rebalance = "monthly"
    default_params = {"top_n": 50, "target_vol": 0.20, "vol_window": 126, "lookback": 252, "skip": 21,
                      "cash_symbol": "CASH"}

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        cols = [c for c in data.close.columns if c != p["cash_symbol"]]
        fr = formation_return(data.close[cols], p["lookback"], p["skip"])
        return fr.where(_eligible(data)[cols]).reindex(columns=data.close.columns)

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> tuple[pd.DataFrame, pd.Series]:
        p = self.params
        dec = month_end_decisions(data)
        sc = self.scores(data).reindex(dec)
        rets = data.close.pct_change(fill_method=None)
        pos = {d: i for i, d in enumerate(data.index)}
        win, need = int(p["vol_window"]), int(math.ceil(0.8 * int(p["vol_window"])))
        w = pd.DataFrame(0.0, index=dec, columns=data.close.columns)
        expo = pd.Series(np.nan, index=dec)
        for d in dec:
            s = sc.loc[d].dropna()
            if s.empty:
                continue
            names = s.sort_values(ascending=False, kind="stable").index[: p["top_n"]]
            e = 1.0
            if p["target_vol"] is not None:
                i = pos[d]
                basket = rets[names].iloc[max(0, i - win + 1): i + 1].mean(axis=1, skipna=True).dropna()
                if len(basket) < need:
                    continue   # not enough history for the risk estimate: stay out (warm-up)
                vol = float(basket.std() * math.sqrt(TRADING_DAYS))
                e = min(1.0, float(p["target_vol"]) / vol) if vol > 0 else 1.0
            w.loc[d, names] = e / len(names)
            if p["cash_symbol"] in w.columns:
                w.loc[d, p["cash_symbol"]] = 1.0 - e
            expo[d] = e
        return w, expo

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals)[0], data.index)
