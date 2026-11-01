"""R7-1 `core_growth`: the R4-1 core scaled to a 20% vol target through daily-reset leveraged ETFs
(pre-registration `research/prereg/round7_growth.md`, committed before any run).

No borrowing: every weight is ≥ 0 and they sum to ≤ 1 (cash residual), so the account never holds a loan
and can't get a margin call; the leverage sits inside the funds (UPRO, EFO, TYD, TMF, UGL, see
`data/levered.FUNDS`). The most the account can lose is its capital.

Rule (frozen):
1. Core weights x (`CorePortfolio`, R4-1, unchanged) on the underlying panel [SPY, EFA, IEF, TLT, GLD, DBC, cash].
2. σ̂_t = std of the core's own causal simulated daily returns over the trailing `vol_window` sessions
   (min `min_obs`) × √252.
3. raw L_t = `sigma_target` / σ̂_t; the held L changes only when |raw − held| > `band` × held, evaluated
   every session (L = 1 before the first valid σ̂).
4. Exposure e_i = L·x_i, scaled down so Σe ≤ `gross_cap`.
5. Fund split (`growth_weights`): if Σe ≤ 1, 1× ETFs + cash. Otherwise a uniform fraction f of every
   fund-capable leg's exposure goes through its m× fund (weight f·e_i/m_i, 1× weight (1 − f)·e_i) with f set so
   capital = 1; if f would exceed 1 the exposures are scaled down until they fit (feasibility cap).

Guardrails are the vol target (it de-levers as vol rises) and the gross cap. There are **no loss-based
pauses** (CLAUDE.md §4). Every row uses data ≤ t (tests call `check_no_lookahead`).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data.levered import fund_map
from alpha_bot.strategies.round3 import _simulate
from alpha_bot.strategies.round4 import CASH_SYMBOL, R3_1_FDM, CorePortfolio
from alpha_bot.strategies.signal import SignalStrategy, register_signal

TRADING_DAYS = 252
SIGMA_TARGET = 0.20
GROSS_CAP = 2.5
VOL_WINDOW = 63


def held_leverage(sigma_hat: pd.Series, sigma_target: float, band: float) -> tuple[pd.Series, pd.DatetimeIndex]:
    """Held L_t from the annualized vol estimate: raw = target/σ̂, changed only if |raw − held| > band·held.
    L = 1 until σ̂ is first valid (and > 0). Returns (L, change dates)."""
    raw = (sigma_target / sigma_hat.where(sigma_hat > 0)).to_numpy(dtype=float)
    out = np.empty(len(raw))
    held, changes = 1.0, []
    for i, x in enumerate(raw):
        if np.isfinite(x) and abs(x - held) > band * held:
            held = float(x)
            changes.append(sigma_hat.index[i])
        out[i] = held
    return pd.Series(out, index=sigma_hat.index, name="leverage"), pd.DatetimeIndex(changes)


def growth_weights(x: pd.DataFrame, leverage: pd.Series, funds: dict[str, tuple[str, float]], gross_cap: float,
                   available: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Capital weights (1× legs + funds, cash = residual) for exposures e = L·x with Σe ≤ `gross_cap`.

    `x`: risky core weights (≥ 0, no cash column). `funds`: underlying → (fund symbol, multiple). `available`
    (dates × fund symbols, bool) marks where a fund can be traded; missing = always. Returns (weights,
    diagnostics with columns gross, f, capital)."""
    legs = list(x.columns)
    X = x.fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)
    Lv = leverage.reindex(x.index).ffill().fillna(1.0).to_numpy(dtype=float)
    E = X * Lv[:, None]
    g = E.sum(axis=1)
    E = np.where((g > gross_cap)[:, None], E * (gross_cap / np.where(g > 0, g, 1))[:, None], E)
    fsyms = [funds[u][0] if u in funds else None for u in legs]
    mult = np.array([float(funds[u][1]) if u in funds else 1.0 for u in legs])
    if available is None:
        A = np.ones_like(E, dtype=bool)
    else:
        A = np.column_stack([available[s].reindex(x.index).fillna(False).to_numpy(dtype=bool) if s in available
                             else np.ones(len(x), dtype=bool) for s in fsyms])
    A &= (mult > 1)[None, :]
    n = len(x)
    W1 = np.zeros_like(E)
    WF = np.zeros_like(E)
    fr = np.zeros(n)
    for t in range(n):
        e, a = E[t], A[t]
        tot = e.sum()
        if tot <= 1.0 + 1e-12:
            W1[t] = e
            continue
        save = float((e * (1 - 1 / mult) * a).sum())       # capital freed by moving all of a leg into its fund
        need = tot - 1.0
        if save <= 0:                                       # nothing can be levered: fit the 1× book in capital
            W1[t] = e / tot
            continue
        f = need / save
        if f > 1.0:                                         # feasibility cap: all-in funds still too big
            cap_used = float((e * np.where(a, 1 / mult, 1.0)).sum())
            e = e / cap_used
            f = 1.0
        fr[t] = f
        WF[t] = np.where(a, f * e / mult, 0.0)
        W1[t] = np.where(a, (1 - f) * e, e)
    out = pd.DataFrame(W1, index=x.index, columns=legs)
    for j, s in enumerate(fsyms):
        if s is not None:
            out[s] = WF[:, j]
    out = out.clip(lower=0.0)
    expo = W1 + WF * mult[None, :]
    diag = pd.DataFrame({"gross": expo.sum(axis=1), "f": fr, "capital": out.sum(axis=1).to_numpy()}, index=x.index)
    return out, diag


@register_signal
class CoreGrowth(SignalStrategy):
    """R7-1 `core_growth` (prereg round7_growth.md): R4-1 core × L = σ*/σ̂ through leveraged ETFs, no borrowing.
    The panel must hold the underlyings, the cash asset and the fund symbols in `funds`. `core` (optional, not
    a param) replaces the R4-1 core object, for the international gate's country-swapped core."""
    name = "core_growth"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "sigma_target": SIGMA_TARGET,
                      "gross_cap": GROSS_CAP, "vol_window": VOL_WINDOW, "min_obs": 42, "band": 0.10,
                      "slippage_bps": 5.0, "funds": fund_map()}

    def __init__(self, core: Any | None = None, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        self.core = core if core is not None else CorePortfolio(cash_symbol=p["cash_symbol"], fdm=p["fdm"],
                                                                slippage_bps=p["slippage_bps"])
        self.last: dict[str, Any] = {}

    def fund_symbols(self) -> list[str]:
        return [v[0] for v in self.params["funds"].values()]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        cash = p["cash_symbol"]
        fsyms = set(self.fund_symbols())
        under = [s for s in data.symbols if s not in fsyms]
        d_u = data.select(under)
        w = self.core.weights(d_u)
        reb = pd.DatetimeIndex(self.core.rebalance)
        r = _simulate(w, d_u, reb, p["slippage_bps"])
        sig = r.rolling(int(p["vol_window"]), min_periods=int(p["min_obs"])).std() * math.sqrt(TRADING_DAYS)
        L, changes = held_leverage(sig, float(p["sigma_target"]), float(p["band"]))
        x = w.drop(columns=[cash], errors="ignore")
        funds = {u: (str(v[0]), float(v[1])) for u, v in p["funds"].items() if str(v[0]) in data.symbols}
        avail = pd.DataFrame({s: data.close[s].notna() for s, _ in funds.values()}, index=data.index)
        out, diag = growth_weights(x, L, funds, float(p["gross_cap"]), available=avail)
        out[cash] = (1.0 - out.sum(axis=1)).clip(lower=0.0)
        self.rebalance = reb.union(changes)
        self.last = {"core_weights": w, "core_returns": r, "sigma_hat": sig, "leverage": L, "L_changes": changes,
                     "diag": diag, "core_rebalance": reb}
        return out.reindex(columns=data.symbols, fill_value=0.0)
