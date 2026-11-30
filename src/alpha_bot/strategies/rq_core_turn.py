"""FWD-TURN (forward-only virtual twin, prereg `research/prereg/fwd_turn_2026-11.md`): the frozen R4-1 core with
its ETF trend sleeve's on/off rule replaced by a long-only image of Goulding-Harvey-Mazzoleni's dynamic trend speed
(research/topics/beat-spy-levers-2026-11.md → §2.2, formula check 2026-11-30).

- `turn_states`: per asset and row t, excess returns over cash x_S (252 sessions) and x_F (42 sessions), built like
  `round3.trend_on`; state Bull (x_S ≥ 0, x_F ≥ 0), Correction (x_S ≥ 0 > x_F), Bear (both < 0),
  Rebound (x_S < 0 ≤ x_F); NaN if a signal is missing.
- `turn_positions`: Bull 1, Bear 0, Correction clip(1 − 2·a_Co, 0, 1), Rebound clip(2·a_Re − 1, 0, 1), the positive
  part of GHM's (1 − a)·w_SLOW + a·w_FAST with w ∈ {−1, +1}.
- `estimate_turn_alphas`: GHM working paper Prop. 5 eqs. 22–23 (= FAJ 2023 App. C eqs. 8–10, with FAJ eq. 9's sign
  misprint corrected) from (state at month-end m, excess return m → m+1) pairs; < 12 pairs in any state or C ≤ 0 →
  a_Co = a_Re = 0.5. Run ONCE on ≤ 2022 data by `scripts/fwd_turn_alpha.py`; the result is frozen in
  `FWD_TURN_ALPHAS` (and `research/prereg/fwd_turn_alpha.json`, `config/paper_slots.yml`), never re-estimated.
- `DynamicTrendSleeve`: `round3.EtfTrendSleeve` with only `trend_position` swapped (inverse-vol base, assets,
  month-end decisions and cash remainder unchanged). `CoreTurn` (`core_turn`): `round4.CorePortfolio` with that
  sleeve. The frozen sleeve and every running ledger are untouched (tests/replay/test_etf_ledger_golden.py).

Causal: row t uses closes ≤ t; the alphas are constants estimated on data ending 2022-12-31.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.portfolio.allocator import PortfolioStrategy
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import TREND_ASSETS, EtfTrendSleeve, SpyCarver
from alpha_bot.strategies.round4 import CASH_SYMBOL, CORE_ALLOCATOR, R3_1_FDM
from alpha_bot.strategies.signal import SignalStrategy, register_signal

SLOW, FAST = 252, 42                    # GHM FAJ 2023: 12- and 2-month lookbacks, in sessions
BU, CO, BE, RE = 0.0, 1.0, 2.0, 3.0
STATE_NAMES = {BU: "Bu", CO: "Co", BE: "Be", RE: "Re"}
MIN_MONTHS = 12                         # GHM: ≥ 12 months of history in each phase
NO_INFO = 0.5

# Frozen by scripts/fwd_turn_alpha.py on 2026-11-30 from ≤ 2022-12-31 data (research/prereg/fwd_turn_alpha.json).
# asset → (a_Co, a_Re). Never re-estimate (prereg §4).
FWD_TURN_ALPHAS: dict[str, tuple[float, float]] = {
    "SPY": (0.0, 0.0),
    "EFA": (0.55457, 0.523927),
    "IEF": (0.061276, 0.332705),
    "TLT": (0.147444, 1.0),
    "GLD": (0.0, 1.0),
    "DBC": (0.653021, 1.0),
}


def _excess(close: pd.DataFrame, cash: pd.Series, h: int) -> pd.DataFrame:
    return close / close.shift(h) - 1 - (cash / cash.shift(h) - 1).to_numpy()[:, None]


def turn_states(close: pd.DataFrame, cash: pd.Series, slow: int = SLOW, fast: int = FAST) -> pd.DataFrame:
    """State code (BU/CO/BE/RE) per row and asset; NaN where either signal is missing. Row t uses data ≤ t."""
    xs = _excess(close, cash, slow).to_numpy(dtype=float)
    xf = _excess(close, cash, fast).to_numpy(dtype=float)
    s_up, f_up = xs >= 0, xf >= 0
    st = np.where(s_up & f_up, BU, np.where(s_up, CO, np.where(f_up, RE, BE)))
    st = np.where(np.isnan(xs) | np.isnan(xf), np.nan, st)
    return pd.DataFrame(st, index=close.index, columns=close.columns)


def turn_positions(states: pd.DataFrame, alphas: dict[str, Any]) -> pd.DataFrame:
    """Long-only position in [0, 1] per state; NaN stays NaN. `alphas[asset] = (a_Co, a_Re)` for every column."""
    out = pd.DataFrame(np.nan, index=states.index, columns=states.columns)
    for a in states.columns:
        if a not in alphas:
            raise KeyError(f"no frozen (a_Co, a_Re) for {a!r}")
        a_co, a_re = (float(x) for x in alphas[a])
        if not (0.0 <= a_co <= 1.0 and 0.0 <= a_re <= 1.0):
            raise ValueError(f"mixing weights for {a!r} outside [0, 1]: {(a_co, a_re)}")
        pos = {BU: 1.0, BE: 0.0, CO: min(max(1.0 - 2.0 * a_co, 0.0), 1.0), RE: min(max(2.0 * a_re - 1.0, 0.0), 1.0)}
        s = states[a]
        out[a] = s.map(pos).where(s.notna())
    return out


def turn_pairs(close: pd.DataFrame, cash: pd.Series, decisions: pd.DatetimeIndex, end: Any,
               slow: int = SLOW, fast: int = FAST) -> pd.DataFrame:
    """(asset, month_end, state, r): state at month-end m and the asset's excess return from the close at m to the
    close at the next month-end m+1, for every m with both closes, both cash closes and both signals defined and
    m+1 ≤ `end`."""
    end = pd.Timestamp(end)
    dec = pd.DatetimeIndex(decisions)
    dec = dec[dec <= end]
    st = turn_states(close, cash, slow, fast).reindex(dec)
    px, cx = close.reindex(dec), cash.reindex(dec)
    rows = []
    for a in close.columns:
        r = (px[a].shift(-1) / px[a] - 1) - (cx.shift(-1) / cx - 1)
        df = pd.DataFrame({"asset": a, "month_end": dec, "state": st[a].to_numpy(), "r": r.to_numpy()})
        rows.append(df.dropna(subset=["state", "r"]))
    out = pd.concat(rows, ignore_index=True)
    out["state"] = out["state"].map(STATE_NAMES)
    return out


def ghm_alphas(pairs: pd.DataFrame, min_months: int = MIN_MONTHS) -> dict[str, dict[str, Any]]:
    """Per asset: GHM Prop. 5 (WP eqs. 22–23; FAJ App. C eqs. 8–10 with eq. 9's sign fixed):
    C = F_Bu/F_BuBe · AVG[r|Bu]/AVG[r²|BuBe] − F_Be/F_BuBe · AVG[r|Be]/AVG[r²|BuBe],
    a_Co = ½(1 − AVG[r|Co] / (C·AVG[r²|Co])), a_Re = ½(1 + AVG[r|Re] / (C·AVG[r²|Re])), clipped to [0, 1].
    Any state with < `min_months` pairs, or C ≤ 0 → both 0.5 (no information)."""
    out: dict[str, dict[str, Any]] = {}
    for a, g in pairs.groupby("asset", sort=True):
        n = {s: int((g["state"] == s).sum()) for s in ("Bu", "Co", "Be", "Re")}
        r = g["r"].astype(float)
        by = {s: r[g["state"] == s] for s in n}
        bube = r[g["state"].isin(["Bu", "Be"])]
        rec: dict[str, Any] = {"n": n, "first_month_end": str(pd.Timestamp(g["month_end"].min()).date()),
                               "last_month_end": str(pd.Timestamp(g["month_end"].max()).date())}
        if min(n.values()) < min_months:
            rec.update(C=None, a_co=NO_INFO, a_re=NO_INFO, a_co_raw=None, a_re_raw=None,
                       fallback=f"fewer than {min_months} months in a state")
            out[a] = rec
            continue
        f_bube = n["Bu"] + n["Be"]
        m2_bube = float((bube ** 2).mean())
        c = ((n["Bu"] / f_bube) * float(by["Bu"].mean()) / m2_bube
             - (n["Be"] / f_bube) * float(by["Be"].mean()) / m2_bube)
        rec["C"] = c
        if not c > 0:
            rec.update(a_co=NO_INFO, a_re=NO_INFO, a_co_raw=None, a_re_raw=None, fallback="C <= 0")
            out[a] = rec
            continue
        co_raw = 0.5 * (1 - float(by["Co"].mean()) / (c * float((by["Co"] ** 2).mean())))
        re_raw = 0.5 * (1 + float(by["Re"].mean()) / (c * float((by["Re"] ** 2).mean())))
        rec.update(a_co_raw=co_raw, a_re_raw=re_raw, a_co=min(max(co_raw, 0.0), 1.0),
                   a_re=min(max(re_raw, 0.0), 1.0), fallback=None)
        out[a] = rec
    return out


class DynamicTrendSleeve(EtfTrendSleeve):
    """R3-2 sleeve with the GHM long-only dynamic rule as its on/off rule (not registered: a core component)."""
    name = "etf_trend_sleeve_dynamic"
    default_params = {**EtfTrendSleeve.default_params, "turn_alphas": None, "slow": SLOW, "fast": FAST}

    def trend_position(self, close: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
        p = self.params
        alphas = p["turn_alphas"] if p["turn_alphas"] is not None else FWD_TURN_ALPHAS
        return turn_positions(turn_states(close, cash, p["slow"], p["fast"]), alphas)


@register_signal
class CoreTurn(SignalStrategy):
    """R4-1 core with the dynamic-speed trend sleeve (prereg fwd_turn_2026-11.md). `turn_alphas` defaults to the
    frozen `FWD_TURN_ALPHAS`; the virtual entry states them explicitly (a test checks they agree)."""
    name = "core_turn"
    rebalance: Any = "daily"
    default_params = {"cash_symbol": CASH_SYMBOL, "fdm": R3_1_FDM, "slippage_bps": 5.0, "turn_alphas": None}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        p = self.params
        cash = p["cash_symbol"]
        alphas = p["turn_alphas"] if p["turn_alphas"] is not None else FWD_TURN_ALPHAS
        missing = [a for a in TREND_ASSETS if a not in alphas]
        if missing:
            raise ValueError(f"core_turn: no frozen mixing weights for {missing}")
        sleeves: dict[str, SignalStrategy] = {
            "b1": SpyVolTarget(cash_symbol=cash),
            "carver": SpyCarver(fdm=p["fdm"], cash_symbol=cash),
            "trend": DynamicTrendSleeve(cash_symbol=cash, turn_alphas=alphas),
        }
        self.portfolio = PortfolioStrategy(sleeves, replace(CORE_ALLOCATOR, cash_symbol=cash),
                                           slippage_bps=p["slippage_bps"], name=self.name)
        self.last: dict[str, Any] = {}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w = self.portfolio.weights(data, fundamentals)
        self.rebalance = self.portfolio.rebalance
        self.last = self.portfolio.last
        return w
