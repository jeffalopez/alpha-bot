"""RONI-1 (exploration): a rules-based version of Roni's "Investing 101" stock method.

Pre-registered in `research/prereg/explore_roni_method.md` (frozen spec; results in
`research/results/roni_method_2026-11.md`). The deck's seven items (research/topics/practitioner-lessons.md →
"Reference: Investing 101 deck") map to:

1–2. Read the 10-K / earnings calls: **omitted** (needs an LLM read, a paid API; not allowed without Jeff).
3. Balance sheet: total debt / total assets < `max_debt_to_assets` (missing debt tags with known assets = no debt).
4. Income statement: TTM revenue > 0 and growing (TTM vs prior TTM), TTM net income > 0 and growing; R&D allowed
   (no R&D screen). Rank the survivors by gross profitability (TTM gross profit / assets). Financials (SIC
   6000–6999) have no gross profitability (as in A1) and so are never held.
5. Insider buying: + `insider_boost` (percentile-rank units) when more distinct insiders bought than sold on the
   open market (Form 4 by filing date, trailing 90 days, 10b5-1 plans excluded).
6. Chart timing: only hold a stock while its close is above its 200-session simple moving average (`use_trend`).
7. Risk rules: scale in over 3 months (a new name gets 1/3 of its slot, then 2/3, then the full slot), equal
   slots of 1/`n_names` (≤ 10%, the RiskManager cap); rules-based exits; the unused weight sits in `cash_symbol`.

Selection at each month-end decision d (fill at the next open): eligible = universe member with a close that
passes every screen (and the trend rule when on); score = percentile rank of gross profitability among the
eligible + boost; a held name stays while eligible and ranked ≤ `exit_mult` × `n_names`; empty slots are filled
with the best-ranked unheld names ranked ≤ `n_names`. A name that leaves and comes back starts again at 1/3.
`begin` (a window setting, not a free parameter): decisions before it hold nothing, so every variant starts its
scale-in on the same date. All inputs are month-end panels already keyed by filing date
(`data/stock_inputs.py`); prices use data ≤ d.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal

FUND_KEYS = ("gross_profitability", "debt_to_assets", "assets", "revenue_ttm", "revenue_yoy", "net_income_ttm",
             "net_income_yoy", "insider_net")
MAX_POSITION = 0.10   # risk/manager.py RiskLimits.max_position_weight


def _asof(panel: pd.DataFrame, dates: pd.DatetimeIndex, columns: pd.Index) -> pd.DataFrame:
    """Latest month-end row ≤ each date (panels are already point-in-time)."""
    p = panel.reindex(columns=columns)
    p = p[p.index <= dates[-1]] if len(dates) else p
    return p.reindex(p.index.union(dates)).ffill().reindex(dates)


def screen_pass(f: dict[str, pd.DataFrame], max_debt_to_assets: float) -> pd.DataFrame:
    """Steps 3–4: leverage, positive and growing revenue and net income, and a gross profitability."""
    assets = f["assets"]
    dta = f["debt_to_assets"].where(f["debt_to_assets"].notna() | ~(assets > 0), 0.0)
    ok = (dta < max_debt_to_assets) & (assets > 0)
    ok &= (f["revenue_ttm"] > 0) & (f["revenue_yoy"] > 0)
    ok &= (f["net_income_ttm"] > 0) & (f["net_income_yoy"] > 0)
    ok &= f["gross_profitability"].notna()
    return ok.fillna(False).astype(bool)


def above_sma(close: pd.DataFrame, window: int = 200) -> pd.DataFrame:
    """Close > its trailing `window`-session mean (False during warm-up)."""
    sma = close.rolling(window, min_periods=window).mean()
    return (close > sma).fillna(False).astype(bool)


def scaled_selection(scores: pd.DataFrame, n_names: int, exit_rank: int, tranches: int
                     ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Buffered selection with scale-in. Returns (weights, months held) at each decision row.

    NaN score = not eligible = exit. Weight of a held name = min(months held, tranches) / tranches / n_names."""
    cols = scores.columns
    S = scores.to_numpy(dtype=float)
    held = np.zeros(len(cols), dtype=int)   # months held so far (0 = not held)
    W = np.zeros_like(S)
    M = np.zeros_like(S)
    for k in range(len(S)):
        s = S[k]
        ok = ~np.isnan(s)
        order = np.argsort(-np.where(ok, s, -np.inf), kind="stable")[: ok.sum()]
        rank = np.full(len(cols), np.inf)
        rank[order] = np.arange(1, len(order) + 1)
        keep = (held > 0) & (rank <= exit_rank)
        new = np.zeros(len(cols), dtype=bool)
        need = n_names - int(keep.sum())
        if need > 0:
            cand = [j for j in order[:n_names] if not keep[j]]
            new[cand[:need]] = True
        held = np.where(keep, held + 1, np.where(new, 1, 0))
        M[k] = held
        W[k] = np.minimum(held, tranches) / tranches / n_names
    return pd.DataFrame(W, index=scores.index, columns=cols), pd.DataFrame(M, index=scores.index, columns=cols)


@register_signal
class RoniMethod(SignalStrategy):
    """RONI-1: screened gross-profitability stocks, insider boost, 200-day trend gate, 3-month scale-in."""
    name = "roni_method"
    rebalance = "monthly"
    default_params = {"max_debt_to_assets": 0.5, "n_names": 25, "insider_boost": 0.10,
                      "use_insider": True, "use_trend": True, "sma_days": 200, "exit_mult": 2,
                      "tranches": 3, "cash_symbol": "BIL", "begin": None}

    def inputs(self, data: Panels, fundamentals: Any, dates: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
        f = fundamentals.get("signals", fundamentals) if isinstance(fundamentals, dict) else {}
        missing = [k for k in FUND_KEYS if k not in f]
        if missing:
            raise KeyError(f"{self.name}: fundamentals inputs missing {missing}")
        return {k: _asof(f[k], dates, data.close.columns) for k in FUND_KEYS}

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Score at each month-end decision (NaN = not eligible)."""
        p = self.params
        dates = month_end_decisions(data)
        f = self.inputs(data, fundamentals, dates)
        uni = data.universe if data.universe is not None else data.close.notna()
        elig = uni.reindex(index=dates, columns=data.close.columns).fillna(False).astype(bool)
        elig &= data.close.reindex(dates).notna()
        if p["cash_symbol"] in elig.columns:
            elig[p["cash_symbol"]] = False
        elig &= screen_pass(f, p["max_debt_to_assets"])
        if p["use_trend"]:
            elig &= above_sma(data.close, p["sma_days"]).reindex(dates).fillna(False).astype(bool)
        gp = f["gross_profitability"].where(elig)
        score = gp.rank(axis=1, pct=True)
        if p["use_insider"]:
            score = score + p["insider_boost"] * (f["insider_net"] > 0).astype(float)
        return score.where(elig)

    def decision_weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        sc = self.scores(data, fundamentals)
        live = sc.index if p["begin"] is None else sc.index[sc.index >= pd.Timestamp(p["begin"])]
        w, _ = scaled_selection(sc.loc[live], p["n_names"], int(p["exit_mult"] * p["n_names"]), p["tranches"])
        w = w.clip(upper=MAX_POSITION).reindex(sc.index).fillna(0.0)
        if p["cash_symbol"] in w.columns:
            stocks = w.drop(columns=p["cash_symbol"]).sum(axis=1)
            started = (stocks > 0).cummax()   # no cash leg before the first stock is bought
            w[p["cash_symbol"]] = (1.0 - stocks).clip(lower=0.0).where(started, 0.0)
        return w

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return hold_between(self.decision_weights(data, fundamentals), data.index)
