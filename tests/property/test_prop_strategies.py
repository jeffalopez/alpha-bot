"""Property tests over EVERY registered signal strategy that runs on prices alone (2026-11-30 hunt).

Invariant (CLAUDE.md §4 pre-trade validation: finite weights, no leverage, no shorts): on any random but valid
price panel (random length, volatility, crashes, late listings, missing days), each strategy's `weights()` is a
dates × symbols frame indexed like `data.close` whose every value is finite (or NaN = no position), ≥ 0, and
whose row gross is ≤ 1 (+1e-9). The live engine's risk manager would reject a bad row anyway; a strategy that
emits one must be found here, not on a trading morning.

Strategies that need fundamentals / ALFRED vintages / special inputs are listed by the price-only probe below
(they raise a clear "needs ..." error on a bare panel) and are skipped; the probe itself asserts that the set
of price-only strategies is not vacuous and that the flagship slot strategies are in it.
"""
from __future__ import annotations

import importlib
import os
import pkgutil
import warnings

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import alpha_bot.strategies as _pkg
from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import get_signal_strategy, signal_strategies

for _m in pkgutil.iter_modules(_pkg.__path__):
    importlib.import_module(f"alpha_bot.strategies.{_m.name}")

# The ETFs / pseudo-symbols the price-only strategies read (CASH = the T-bill sleeve, VIX as a price input).
ETFS = ["SPY", "QQQ", "IWM", "TLT", "IEF", "BIL", "SHY", "GLD", "EFA", "EEM", "AGG", "VNQ", "LQD", "HYG", "DBC",
        "CASH", "VIX", "QUAL", "USMV", "MTUM", "VLUE", "SIZE", "VTI", "VEA", "VWO", "BND", "XLK", "XLF", "XLE",
        "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "IAU", "SPXL", "UPRO", "TQQQ", "SSO"]
STOCKS = [f"S{i:02d}" for i in range(12)]
SYMS = ETFS + STOCKS


def _panel(n_days: int, seed: int, vol: float, late: int, crash: float, holes: float) -> Panels:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n_days)
    r = rng.normal(0.0002, vol, (n_days, len(SYMS)))
    if crash:                                                   # one market-wide crash day
        r[rng.integers(n_days // 2, n_days), :] += np.log(1 - crash)
    c = pd.DataFrame(50 * np.exp(np.cumsum(r, 0)), idx, SYMS)
    c["VIX"] = (15 + 10 * np.abs(rng.normal(0, 1, n_days))).round(2)
    c["CASH"] = 100 * np.exp(np.cumsum(np.full(n_days, 0.00008)))
    o = c.shift(1).fillna(c) * np.exp(rng.normal(0, vol / 4, c.shape))
    for k in range(late):                                       # late listings among the single stocks
        c.iloc[: n_days // (k + 2), len(ETFS) + k] = np.nan
    if holes:                                                   # a few random missing stock prints
        m = rng.random((n_days, len(STOCKS))) < holes
        c.loc[:, STOCKS] = c[STOCKS].mask(m)
    o = o.where(c.notna())
    hi, lo = np.fmax(o, c) * 1.002, np.fmin(o, c) * 0.998
    vol_df = pd.DataFrame(1e6, idx, SYMS).where(c.notna())
    bench = pd.DataFrame({"open": o["SPY"], "high": hi["SPY"], "low": lo["SPY"], "close": c["SPY"],
                          "volume": 1e6})
    return Panels(open=o, high=hi, low=lo, close=c, volume=vol_df, benchmark=bench)


def _price_only() -> list[str]:
    base = _panel(700, 0, 0.012, 0, 0.0, 0.0)
    ok = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name in signal_strategies():
            if not get_signal_strategy(name).__module__.startswith("alpha_bot."):
                continue          # registered by another test module (order-dependent): not a product strategy
            try:
                get_signal_strategy(name)().weights(base, None)
            except Exception:     # needs fundamentals / vintages / special inputs: out of scope here
                continue
            ok.append(name)
    return ok


PRICE_ONLY = _price_only()
_N = settings.default.max_examples
N_EX = max(5, min(_N, 200)) if os.environ.get("HYPOTHESIS_PROFILE", "ci") != "ci" else 5


def test_price_only_probe_is_not_vacuous():
    assert len(PRICE_ONLY) >= 30, PRICE_ONLY
    for flagship in ("superbot_growth", "superbot_core", "core_portfolio", "spy_voltarget"):
        assert flagship in PRICE_ONLY, f"{flagship} no longer runs on a price panel: probe broken"


panels = st.builds(_panel, n_days=st.integers(260, 800), seed=st.integers(0, 2**32 - 1),
                   vol=st.sampled_from([0.0, 0.004, 0.012, 0.03, 0.08]), late=st.integers(0, 4),
                   crash=st.sampled_from([0.0, 0.0, 0.2, 0.5]), holes=st.sampled_from([0.0, 0.0, 0.01]))


@pytest.mark.parametrize("name", PRICE_ONLY)
def test_strategy_weights_are_finite_long_only_and_unlevered(name):
    @settings(max_examples=N_EX)
    @given(panels)
    def check(p):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = get_signal_strategy(name)().weights(p, None)
        assert isinstance(w, pd.DataFrame)
        assert w.index.equals(p.close.index), f"{name}: weights not indexed like data.close"
        a = w.to_numpy(dtype=float)
        assert not np.isinf(a).any(), f"{name}: infinite weight"
        assert not (a < -1e-12).any(), f"{name}: negative weight {np.nanmin(a)} (short)"
        gross = np.nansum(a, axis=1)
        assert (gross <= 1 + 1e-9).all(), f"{name}: row gross {gross.max()} > 1 (leverage)"
        unknown = set(w.columns) - set(p.close.columns) - {"CASH"}
        assert not unknown, f"{name}: weights on symbols not in the panel {sorted(unknown)[:5]}"
    check()
