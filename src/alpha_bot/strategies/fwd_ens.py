"""FWD-ENS (forward-only virtual ledger, prereg `research/prereg/fwd_ens_2026-12.md`, committed before this code): an
equal-weight ensemble of the three forward-exam books, `exam_ensemble`.

Components (their own classes, class defaults + `cash_symbol` only = the slots' registered specs, never re-typed):
B1 `SpyVolTarget` (slot1), R4-1 `CorePortfolio` (slot8), R7-1 `CoreGrowth` (slot5). Each runs on its own symbols.

Rule, at every close t on data ≤ t:
1. component k's targets W_k and decision dates R_k (its own `rebalance` after `weights()`);
2. its held book h_k: W_k on k's decision dates, otherwise the previous book drifted close to close (`held_book`);
3. sleeve fractions a_k drift with each sleeve's close-to-close return and are reset to `shares` (1/3 each) at the first
   live date (every component with a share has traded) and at every month-end decision; no drift band;
4. weights = Σ_k a_k · h_k by symbol (zero before the first live date);
5. decisions = first live date ∪ month-ends ∪ every component's decision dates (from the first live date on).

Weights ≥ 0 and Σ ≤ 1 (each h_k is, and the a_k sum to 1): the account never borrows. Growth's 2×/3× funds come in at
a_k of its weights. With one share = 1 the rows equal that component's on its decision dates (tests).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates
from alpha_bot.strategies.library import SpyVolTarget, month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import CASH_SYMBOL, CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth
from alpha_bot.strategies.signal import SignalStrategy, register_signal

# key → (class, slot it runs on in the forward exam). Order fixes the column order of the diagnostics.
COMPONENTS: dict[str, tuple[type[SignalStrategy], str]] = {
    "b1": (SpyVolTarget, "slot1"),
    "core": (CorePortfolio, "slot8"),
    "growth": (CoreGrowth, "slot5"),
}
EQUAL_SHARES = {k: 1.0 / len(COMPONENTS) for k in COMPONENTS}


def build_component(key: str, cash_symbol: str) -> SignalStrategy:
    """The registered exam book `key` with its class defaults and the given cash asset (BIL live, CASH research)."""
    cls, _ = COMPONENTS[key]
    return cls(cash_symbol=cash_symbol)


def component_symbols(key: str, strat: SignalStrategy, cash: str) -> list[str]:
    """The symbols component `key` trades in its slot (B1: SPY + cash; core: the six trend assets + cash; growth:
    those + its fund symbols)."""
    if key == "b1":
        return ["SPY", cash]
    if key == "core":
        return [*TREND_ASSETS, cash]
    return [*TREND_ASSETS, cash, *strat.fund_symbols()]        # type: ignore[attr-defined]


def decision_dates(strat: SignalStrategy, data: Panels, index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The component's decision dates after `weights()`, as the paper engine's SignalAdapter reads them."""
    rb = getattr(strat, "rebalance", "monthly")
    if isinstance(rb, str):
        cal = data.meta.get("calendar") if data.meta else None
        cal = pd.DatetimeIndex(cal) if cal is not None else index
        return pd.DatetimeIndex(rebalance_dates(cal.union(index), rb)).intersection(index)
    return pd.DatetimeIndex(rb).intersection(index)


def held_book(w: pd.DataFrame, close: pd.DataFrame, decisions: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.Series]:
    """(h, r): h row t = the book held after close t (w_t on a decision date, else h_{t−1} drifted by close-to-close
    returns; zero before the first decision), r_t = h_{t−1} · return_t (the sleeve's close-to-close return).
    A missing close counts as no move until the next close. Causal: row t uses closes ≤ t."""
    cols = list(w.columns)
    px = close.reindex(index=w.index, columns=cols).ffill()
    R = px.pct_change(fill_method=None).fillna(0.0).to_numpy(dtype=float)
    W = w.fillna(0.0).to_numpy(dtype=float)
    dec = w.index.isin(decisions)
    n, m = W.shape
    H = np.zeros((n, m))
    r = np.zeros(n)
    h = np.zeros(m)
    for i in range(n):
        if i > 0 and h.any():
            g = h * R[i]
            ri = float(g.sum())
            r[i] = ri
            h = (h + g) / (1.0 + ri) if 1.0 + ri > 0 else np.zeros(m)
        if dec[i]:
            h = W[i].copy()
        H[i] = h
    return pd.DataFrame(H, index=w.index, columns=cols), pd.Series(r, index=w.index)


def drifting_fractions(r: pd.DataFrame, shares: pd.Series, live_from: pd.Timestamp,
                       resets: pd.DatetimeIndex) -> pd.DataFrame:
    """Sleeve capital fractions (dates × components): 0 before `live_from`, `shares` on it and on every date in
    `resets` after it, otherwise last fractions × (1 + sleeve return), renormalized. Causal."""
    R = r.fillna(0.0).to_numpy(dtype=float)
    s = shares.reindex(r.columns).to_numpy(dtype=float)
    reset = r.index.isin(resets)
    out = np.zeros_like(R)
    a: np.ndarray | None = None
    for i, d in enumerate(r.index):
        if d < live_from:
            continue
        if a is None or reset[i]:
            a = s.copy()
        else:
            g = a * (1.0 + R[i])
            tot = g.sum()
            a = g / tot if tot > 0 else s.copy()
        out[i] = a
    return pd.DataFrame(out, index=r.index, columns=r.columns)


@register_signal
class ExamEnsemble(SignalStrategy):
    """FWD-ENS `exam_ensemble`: 1/3 of capital in each forward-exam book (B1, R4-1 core, R7-1 growth), held as those
    books hold, summed by symbol, reset to the shares at month-ends (prereg fwd_ens_2026-12.md)."""
    name = "exam_ensemble"
    rebalance: Any = "monthly"
    default_params = {"cash_symbol": CASH_SYMBOL, "shares": EQUAL_SHARES}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        sh = self.params["shares"]
        if not isinstance(sh, dict) or set(sh) != set(COMPONENTS):
            raise ValueError(f"{self.name}: shares must map exactly {sorted(COMPONENTS)} to a fraction")
        v = {k: float(sh[k]) for k in COMPONENTS}
        if any(not np.isfinite(x) or x < 0 for x in v.values()) or abs(sum(v.values()) - 1.0) > 1e-9:
            raise ValueError(f"{self.name}: shares must be ≥ 0 and sum to 1 (no leverage at the ensemble level)")
        self.shares = pd.Series(v)
        cash = self.params["cash_symbol"]
        self.components = {k: build_component(k, cash) for k in COMPONENTS if self.shares[k] > 0}
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        cash = self.params["cash_symbol"]
        idx = data.index
        targets, held, rets, decs, starts = {}, {}, {}, {}, {}
        for k, strat in self.components.items():
            syms = [s for s in component_symbols(k, strat, cash) if s in data.symbols]
            d_k = data.select(syms)
            w = strat.weights(d_k).reindex(index=idx, columns=syms).fillna(0.0)
            dec = decision_dates(strat, d_k, idx)
            active = dec[(w.loc[dec].abs().sum(axis=1) > 0).to_numpy()] if len(dec) else dec
            targets[k], decs[k] = w, dec
            held[k], rets[k] = held_book(w, data.close, dec)
            starts[k] = active[0] if len(active) else None
        out = pd.DataFrame(0.0, index=idx, columns=data.symbols)
        if not self.components or any(s is None for s in starts.values()):
            self.rebalance = pd.DatetimeIndex([])
            self.last = {"live_from": None, "component_weights": targets, "component_rebalance": decs}
            return out
        live_from = max(starts.values())
        month_ends = month_end_decisions(data)
        resets = month_ends[month_ends > live_from]
        frac = drifting_fractions(pd.DataFrame(rets), self.shares[list(self.components)], live_from, resets)
        for k in self.components:
            out = out.add(held[k].mul(frac[k], axis=0).reindex(columns=data.symbols, fill_value=0.0), fill_value=0.0)
        out = out.clip(lower=0.0)
        tot = out.sum(axis=1)
        out = out.div(tot.where(tot > 1.0, 1.0), axis=0)          # float noise only: each h_k sums to ≤ 1
        reb = pd.DatetimeIndex([live_from]).union(resets)
        for dec in decs.values():
            reb = reb.union(dec[dec >= live_from])
        self.rebalance = reb
        self.last = {"live_from": live_from, "fractions": frac, "resets": resets, "component_weights": targets,
                     "component_rebalance": decs, "held": held, "sleeve_returns": pd.DataFrame(rets),
                     "gross": self.gross(out)}
        return out

    def gross(self, w: pd.DataFrame) -> pd.Series:
        """Underlying exposure per row: fund weight × its multiple, 1× legs at weight, cash excluded."""
        funds = CoreGrowth(cash_symbol=self.params["cash_symbol"]).params["funds"]
        mult = {str(v[0]): float(v[1]) for v in funds.values()}
        cols = [c for c in w.columns if c != self.params["cash_symbol"]]
        return sum((w[c] * mult.get(c, 1.0) for c in cols), pd.Series(0.0, index=w.index))
