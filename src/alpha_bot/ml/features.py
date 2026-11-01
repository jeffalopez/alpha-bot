"""Point-in-time feature panel for the E1 cross-sectional model (research/prereg/explore_e1_lgbm.md).

Builds 25 month-end features (era × instrument) from:

* the five `stock_inputs` signal panels (already point-in-time, filing date + 1 day);
* the EDGAR `fundamentals_panel` frame indexed (date, cik) (also filing date + 1 day), mapped to
  instruments with a `cik_of` dict, plus the unadjusted close for market cap;
* adjusted daily price panels (`Panels`), using trailing windows only.

Every value at era d uses rows dated ≤ d. Fundamentals are read from the latest panel row
≤ d; 12-month lags come from the panel row 12 month-ends earlier (as known then). The only
forward-looking quantity is `forward_returns()`, the training/IC *label*, which the ranker only
uses for eras whose label window has closed before the training cutoff (see `ranker.py`).

Inputs travel in one dict (the `fundamentals` argument of the strategy wrapper):
``{"signals": {name: month-end panel}, "fund": fundamentals_panel frame, "cik_of": {inst: cik},
"raw_close": unadjusted close panel}``. `truncate_inputs(inputs, d)` cuts all of them at d.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import high_52w_proximity, vol_scaled_momentum, winsorized_pct_rank

TRADING_DAYS = 252

SIGNAL_FEATURES = ("gross_profitability", "accruals", "net_issuance", "sue", "insider")
FUND_FEATURES = ("roa", "cfo_assets", "leverage", "asset_growth", "revenue_growth", "book_to_market",
                 "earnings_yield", "sales_to_price", "cfo_yield", "rnd_to_mcap", "log_mcap")
PRICE_FEATURES = ("mom_12_1_vs", "mom_6_1", "high_52w", "ret_1m", "vol_60d", "beta_252d", "ivol_60d",
                  "max_21d", "log_dollar_volume")
FEATURES = SIGNAL_FEATURES + FUND_FEATURES + PRICE_FEATURES

# Composite direction per feature, fixed in the pre-registration (literature priors).
NEGATIVE = {"leverage", "asset_growth", "revenue_growth", "ret_1m", "vol_60d", "beta_252d", "ivol_60d",
            "max_21d", "log_mcap", "log_dollar_volume"}
COMPOSITE_SIGNS = {f: (-1.0 if f in NEGATIVE else 1.0) for f in FEATURES}


# ------------------------------------------------------------------ helpers
def truncate_inputs(inputs: dict | None, d: pd.Timestamp) -> dict | None:
    """Cut every input at date d (rows dated > d removed). Used by look-ahead checks."""
    if inputs is None:
        return None
    d = pd.Timestamp(d)
    out = dict(inputs)
    if "signals" in inputs:
        out["signals"] = {k: v[v.index <= d] for k, v in inputs["signals"].items()}
    if "fund" in inputs and inputs["fund"] is not None and len(inputs["fund"]):
        f = inputs["fund"]
        out["fund"] = f[f.index.get_level_values("date") <= d]
    if "raw_close" in inputs and inputs["raw_close"] is not None:
        out["raw_close"] = inputs["raw_close"].loc[:d]
    return out


def asof_rows(panel: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Row at the latest index ≤ each date (NaN if none). Never reads rows after a date."""
    panel = panel.sort_index()
    panel = panel[panel.index <= dates.max()] if len(dates) else panel
    return panel.reindex(panel.index.union(dates)).ffill().reindex(dates)


def _wide(fund: pd.DataFrame, col: str, cik_of: dict[str, int], symbols: list[str]) -> pd.DataFrame:
    """fund[col] as (fund dates × instruments)."""
    dates = pd.DatetimeIndex(sorted(fund.index.get_level_values("date").unique())) if len(fund) else \
        pd.DatetimeIndex([])
    if not len(fund) or col not in fund.columns:
        return pd.DataFrame(np.nan, index=dates, columns=symbols)
    w = fund[col].astype(float).unstack("ticker").reindex(dates)
    data = {s: (w[cik_of[s]] if s in cik_of and cik_of[s] in w.columns else pd.Series(np.nan, index=dates))
            for s in symbols}
    return pd.DataFrame(data, index=dates)


# ------------------------------------------------------------------ fundamentals
def fundamental_features(fund: pd.DataFrame | None, cik_of: dict[str, int], raw_close: pd.DataFrame | None,
                         eras: pd.DatetimeIndex, symbols: list[str]) -> dict[str, pd.DataFrame]:
    """The 11 fundamentals-panel features at each era (era × symbols)."""
    nan = pd.DataFrame(np.nan, index=eras, columns=symbols)
    if fund is None or not len(fund):
        return {k: nan.copy() for k in FUND_FEATURES}
    fund = fund[fund.index.get_level_values("date") <= eras.max()]

    def w(col):
        return _wide(fund, col, cik_of, symbols)

    assets, equity = w("assets"), w("equity")
    raw = {
        "assets": assets, "equity": equity, "ni": w("net_income_ttm"), "cfo": w("operating_cash_flow_ttm"),
        "rev": w("revenue_ttm"), "rnd": w("rnd_ttm"), "lev": w("debt_to_assets"), "rev_yoy": w("revenue_yoy"),
        "shares": w("shares_out"),
        # 12 month-end rows earlier = as known 12 months ago (the panel rows are consecutive month-ends)
        "assets_lag12": assets.shift(12),
    }
    r = {k: asof_rows(v, eras) for k, v in raw.items()}
    a = r["assets"].where(r["assets"] > 0)
    px = raw_close.reindex(columns=symbols) if raw_close is not None else nan
    px = asof_rows(px[px.index <= eras.max()], eras) if len(px) else nan
    mcap = (r["shares"] * px).where(lambda x: x > 0)
    out = {
        "roa": r["ni"] / a,
        "cfo_assets": r["cfo"] / a,
        "leverage": r["lev"],
        "asset_growth": (a / r["assets_lag12"].where(r["assets_lag12"] > 0)) - 1,
        "revenue_growth": r["rev_yoy"],
        "book_to_market": r["equity"].where(r["equity"] > 0) / mcap,
        "earnings_yield": r["ni"] / mcap,
        "sales_to_price": r["rev"] / mcap,
        "cfo_yield": r["cfo"] / mcap,
        "rnd_to_mcap": r["rnd"] / mcap,
        "log_mcap": np.log(mcap),
    }
    return {k: v.replace([np.inf, -np.inf], np.nan) for k, v in out.items()}


# ------------------------------------------------------------------ prices
def price_features(data: Panels, eras: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """The 9 price features at each era, from trailing windows of daily bars (data ≤ era)."""
    c = data.close
    r = c.pct_change(fill_method=None)
    if data.benchmark is not None:
        m = data.benchmark["close"].reindex(c.index).pct_change(fill_method=None)
    elif "SPY" in c.columns:
        m = r["SPY"]
    else:
        m = r.mean(axis=1)
    M = r.notna().astype(float).where(r.notna()).mul(m, axis=0)        # market return where r exists
    win, minp = 252, 126
    mean_r = r.rolling(win, min_periods=minp).mean()
    mean_m = M.rolling(win, min_periods=minp).mean()
    cov = (r * M).rolling(win, min_periods=minp).mean() - mean_r * mean_m
    var = (M * M).rolling(win, min_periods=minp).mean() - mean_m ** 2
    daily = {
        "mom_12_1_vs": vol_scaled_momentum(data),
        "mom_6_1": c.shift(21) / c.shift(126) - 1,
        "high_52w": high_52w_proximity(data),
        "ret_1m": c / c.shift(21) - 1,
        "vol_60d": r.rolling(60, min_periods=40).std() * math.sqrt(TRADING_DAYS),
        "beta_252d": cov / var.where(var > 0),
        "ivol_60d": r.sub(m, axis=0).rolling(60, min_periods=40).std() * math.sqrt(TRADING_DAYS),
        "max_21d": r.rolling(21, min_periods=15).max(),
        "log_dollar_volume": np.log((c * data.volume).where(lambda x: x > 0).rolling(60, min_periods=40).median()),
    }
    return {k: v.replace([np.inf, -np.inf], np.nan).reindex(eras) for k, v in daily.items()}


# ------------------------------------------------------------------ panel
def eligible_mask(data: Panels, eras: pd.DatetimeIndex) -> pd.DataFrame:
    """In the universe (if given) and has a close, at each era."""
    elig = data.universe if data.universe is not None else data.close.notna()
    elig = elig.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()
    return elig.reindex(eras).fillna(False).astype(bool)


def build_feature_panels(data: Panels, inputs: dict[str, Any] | None, eras: pd.DatetimeIndex
                         ) -> dict[str, pd.DataFrame]:
    """All 25 raw features, each an (era × symbol) frame. Point-in-time."""
    eras = pd.DatetimeIndex(eras)
    syms = data.symbols
    inputs = inputs or {}
    sig = inputs.get("signals", {})
    out: dict[str, pd.DataFrame] = {}
    for name in SIGNAL_FEATURES:
        if name in sig:
            out[name] = asof_rows(sig[name].reindex(columns=syms), eras)
        else:
            out[name] = pd.DataFrame(np.nan, index=eras, columns=syms)
    out.update(fundamental_features(inputs.get("fund"), inputs.get("cik_of", {}), inputs.get("raw_close"),
                                    eras, syms))
    out.update(price_features(data, eras))
    return {k: out[k].astype(float) for k in FEATURES}


def rank_features(raw: dict[str, pd.DataFrame], eligible: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Per-era winsorized (1/99) percentile ranks among eligible names; NaN stays NaN."""
    return {k: winsorized_pct_rank(v.reindex_like(eligible), eligible) for k, v in raw.items()}


def to_long(panels: dict[str, pd.DataFrame], eligible: pd.DataFrame) -> pd.DataFrame:
    """Stack (era × symbol) panels into rows (era, symbol) for eligible names, one column per feature."""
    mask = eligible.stack()
    mask = mask[mask]
    cols = {k: v.reindex_like(eligible).stack(future_stack=True).reindex(mask.index) for k, v in panels.items()}
    df = pd.DataFrame(cols, index=mask.index)
    df.index.names = ["era", "symbol"]
    return df


def forward_returns(data: Panels, eras: pd.DatetimeIndex, ffill_limit: int = 25) -> pd.DataFrame:
    """LABEL ONLY (looks forward): close at the next era / close at this era − 1. The next-era price
    is the last close within (era, next era] (so a name that stops trading mid-month, including a
    delisting-haircut bar, gets its exit return). The last era has no label."""
    c = data.close.ffill(limit=ffill_limit)
    p = c.reindex(eras)
    now = data.close.reindex(eras)
    return p.shift(-1) / now - 1
