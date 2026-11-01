"""P7 return stacking (pre-registration `research/prereg/p7_return_stacking.md`; lead R1/R4/R5 of
`research/results/evidence_map_2026-11.md`).

100% S&P 500 exposure plus an overlay of a diversifying return stream, long-only and with no borrowing: a 2× daily-
reset SPY fund (SSO) supplies the equity beta with half the capital, and the freed capital holds the overlay.
With overlay o and a fund of multiple m: w_fund = o/(m − 1), w_SPY = 1 − o − w_fund, overlay o (weights sum to 1,
gross exposure 1 + o). At o = 0.5 and m = 2: 50% SSO + 50% overlay.

- `ReturnStack(overlay=...)`: "trend" (the frozen R3-2 `EtfTrendSleeve` weights × o), "gold" (GLD), "bonds" (IEF),
  "mix" (the three split by inverse trailing vol), "none" (the overlay sits in cash). An overlay asset without a
  price on a decision date is replaced by cash.
- `ConstantLeverageSpy(leverage=L)`: LEV-0 control, w_fund = (L − 1)/(m − 1), the rest SPY.

Monthly: decisions at month-ends (`library.month_end_decisions`), held as targets in between. Row t uses data ≤ t.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import hold_between, month_end_decisions
from alpha_bot.strategies.round3 import TRADING_DAYS, EtfTrendSleeve, _simulate
from alpha_bot.strategies.signal import SignalStrategy, register_signal

OVERLAYS = ("trend", "gold", "bonds", "mix", "none")


def equity_leg(overlay: float, multiple: float) -> tuple[float, float]:
    """(fund weight, SPY weight) giving 1.0× equity exposure with `overlay` of capital left for the overlay."""
    if multiple <= 1:
        raise ValueError("the levered fund's multiple must be > 1")
    w_fund = overlay / (multiple - 1)
    w_spy = 1.0 - overlay - w_fund
    if w_spy < -1e-12 or overlay < 0:
        raise ValueError(f"overlay {overlay} is infeasible with a {multiple}x fund and no borrowing "
                         f"(max {(multiple - 1) / multiple:.3f})")
    return w_fund, max(w_spy, 0.0)


def inverse_vol_shares(vols: pd.DataFrame) -> pd.DataFrame:
    """Row-wise 1/σ shares over the finite, positive vols (rows with none: all 0)."""
    inv = 1.0 / vols.where(vols > 0)
    tot = inv.sum(axis=1)
    return inv.div(tot.where(tot > 0), axis=0).fillna(0.0)


@register_signal
class ReturnStack(SignalStrategy):
    """P7: 1.0× SPY via `levered_symbol` + `overlay_weight` of an overlay; see the module docstring."""
    name = "return_stack"
    rebalance: Any = "monthly"
    default_params = {"overlay": "mix", "overlay_weight": 0.5, "levered_symbol": "SSO", "levered_multiple": 2,
                      "equity_symbol": "SPY", "gold_symbol": "GLD", "bond_symbol": "IEF", "cash_symbol": "CASH",
                      "mix_vol_window": 63, "sleeve_slippage_bps": 5.0}

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        if self.params["overlay"] not in OVERLAYS:
            raise ValueError(f"overlay must be one of {OVERLAYS}")
        equity_leg(float(self.params["overlay_weight"]), float(self.params["levered_multiple"]))

    def _sleeve(self) -> EtfTrendSleeve:
        return EtfTrendSleeve(cash_symbol=self.params["cash_symbol"])      # frozen R3-2 defaults

    def _asset_component(self, data: Panels, sym: str, dates: pd.DatetimeIndex) -> pd.DataFrame:
        """Unit-weight overlay in `sym` on `dates` where it has a price, else cash."""
        cash = self.params["cash_symbol"]
        out = pd.DataFrame(0.0, index=dates, columns=data.symbols)
        has = data.close[sym].reindex(dates).notna() if sym in data.symbols else pd.Series(False, index=dates)
        if sym in data.symbols:
            out[sym] = has.astype(float)
        out[cash] = 1.0 - has.astype(float)
        return out

    def overlay_components(self, data: Panels, dates: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
        p = self.params
        comps: dict[str, pd.DataFrame] = {}
        if p["overlay"] in ("trend", "mix"):
            sw = self._sleeve().decision_weights(data).reindex(columns=data.symbols, fill_value=0.0)
            comps["trend"] = sw.reindex(dates).ffill().fillna(0.0)
        if p["overlay"] in ("gold", "mix"):
            comps["gold"] = self._asset_component(data, p["gold_symbol"], dates)
        if p["overlay"] in ("bonds", "mix"):
            comps["bonds"] = self._asset_component(data, p["bond_symbol"], dates)
        cash = p["cash_symbol"]
        for c in comps.values():                    # a component row that isn't fully invested holds cash
            c[cash] = c[cash] + (1.0 - c.sum(axis=1))
        return comps

    def mix_shares(self, data: Panels, dates: pd.DatetimeIndex) -> pd.DataFrame:
        """Inverse-vol shares of trend / gold / bonds on `dates` (trailing `mix_vol_window` daily returns; the
        trend component's vol is that of the sleeve's own causal simulated returns)."""
        p = self.params
        n = int(p["mix_vol_window"])
        sl = self._sleeve()
        sw = sl.weights(data).reindex(columns=data.symbols, fill_value=0.0)
        r_t = _simulate(sw, data, sl.rebalance, p["sleeve_slippage_bps"])
        rets = {"trend": r_t}
        for k, sym in (("gold", p["gold_symbol"]), ("bonds", p["bond_symbol"])):
            rets[k] = (data.close[sym].pct_change(fill_method=None) if sym in data.symbols
                       else pd.Series(np.nan, index=data.index))
        vols = pd.DataFrame({k: r.rolling(n, min_periods=n).std() * math.sqrt(TRADING_DAYS)
                             for k, r in rets.items()})
        return inverse_vol_shares(vols.reindex(dates))

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        dates = month_end_decisions(data)
        o = float(p["overlay_weight"])
        w_fund, w_spy = equity_leg(o, float(p["levered_multiple"]))
        out = pd.DataFrame(0.0, index=dates, columns=data.symbols)
        out[p["levered_symbol"]] = w_fund
        if w_spy:
            out[p["equity_symbol"]] = out[p["equity_symbol"]] + w_spy
        cash = p["cash_symbol"]
        if p["overlay"] == "none":
            out[cash] = out[cash] + o
            return out
        comps = self.overlay_components(data, dates)
        if p["overlay"] == "mix":
            shares = self.mix_shares(data, dates)
        else:
            shares = pd.DataFrame(1.0, index=dates, columns=list(comps))
        for k, c in comps.items():
            out = out + c.mul(o * shares[k], axis=0)
        out[cash] = out[cash] + o * (1.0 - shares[list(comps)].sum(axis=1))    # no component ready → cash
        return out

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index)


@register_signal
class ConstantLeverageSpy(SignalStrategy):
    """LEV-0 control: constant `leverage`× SPY from SPY + a `levered_multiple`× fund, monthly."""
    name = "lev0_constant_spy"
    rebalance: Any = "monthly"
    default_params = {"leverage": 1.5, "levered_symbol": "SSO", "levered_multiple": 2, "equity_symbol": "SPY"}

    def decision_weights(self, data: Panels) -> pd.DataFrame:
        p = self.params
        w_fund = (float(p["leverage"]) - 1.0) / (float(p["levered_multiple"]) - 1.0)
        if not 0.0 <= w_fund <= 1.0:
            raise ValueError(f"leverage {p['leverage']} infeasible with a {p['levered_multiple']}x fund")
        dates = month_end_decisions(data)
        out = pd.DataFrame(0.0, index=dates, columns=data.symbols)
        out[p["levered_symbol"]] = w_fund
        out[p["equity_symbol"]] = 1.0 - w_fund
        return out

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dw = self.decision_weights(data)
        self.rebalance = dw.index
        return hold_between(dw, data.index)
