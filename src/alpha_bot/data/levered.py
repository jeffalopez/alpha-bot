"""Leveraged-ETF price series for R7-1 `core_growth` (prereg `research/prereg/round7_growth.md`).

One daily-reset leveraged ETF per core leg (`FUNDS`; fixed in the pre-registration, not chosen on returns).
Each fund's series is its **actual** Yahoo total-return history (longhist adjustment: fees, swap financing
and tracking error are inside the price) from its first bar, and before that a **synthetic daily-reset**
series chain-linked onto the first actual close:

    r_fund = m·r_u − (m − 1)·r_cash − (fee + (m − 1)·spread)·days/365,  floored at −100% (+ε)

where r_u is the underlying's close-to-close total return, r_cash the T-bill index return over the same
days, `fee` the fund's gross expense ratio and `spread` the swap-financing spread over T-bills on the
borrowed (m − 1)× exposure. The synthetic open applies m × the underlying's open gap to the prior close.

The daily reset is what makes these funds path-dependent ("volatility decay"): over n days a 3× fund
returns Π(1 + 3·r_t), not (1 + R)³ − 1. The synthetic series reproduces that exactly, because it compounds
the daily-reset return. All functions are pure (no network) except `load_fund_bars`, which goes through the
longhist cache and its holdout lock (no row ≥ 2023-01-01 without `allow_holdout`).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import FIELDS, Panels

SWAP_SPREAD = 0.005          # 0.50%/yr over T-bills on the borrowed (m − 1)× exposure (prereg §4)
ACTUAL_MIN_CORR = 0.95       # actual fund prints are used only if they track m × underlying (prereg amendment)
FLOOR = -1.0 + 1e-9          # a fund can lose at most 100% in a day; tiny ε keeps prices > 0 for the engine


@dataclass(frozen=True)
class Fund:
    symbol: str
    multiple: int
    fee: float               # gross expense ratio, per year
    inception: str
    note: str = ""


# Prereg §4 table (issuer pages checked 2026-11-01; research/topics/leverage-costs-taxes.md → Leveraged ETFs). DBC has
# no fund (UCD delisted).
FUNDS: dict[str, Fund] = {
    "SPY": Fund("UPRO", 3, 0.0091, "2009-06-23", "ProShares UltraPro S&P500"),
    "EFA": Fund("EFO", 2, 0.0128, "2009-06-02", "ProShares Ultra MSCI EAFE (gross ER; net 0.95% under a waiver)"),
    "IEF": Fund("TYD", 3, 0.0108, "2009-04-16", "Direxion Daily 7-10 Year Treasury Bull 3X"),
    "TLT": Fund("TMF", 3, 0.0104, "2009-04-16", "Direxion Daily 20+ Year Treasury Bull 3X"),
    "GLD": Fund("UGL", 2, 0.0119, "2008-12-01", "ProShares Ultra Gold"),
}
# International gate: the country leg goes through a synthetic 2× fund of the country ETF (not investable
# except Japan's EZJ; labeled as an economic test).
COUNTRY_FUND_FEE = 0.0095
COUNTRY_FUND_MULTIPLE = 2


def country_fund(country: str) -> Fund:
    return Fund(f"{country}_2X", COUNTRY_FUND_MULTIPLE, COUNTRY_FUND_FEE, "synthetic", f"synthetic 2x {country}")


def fund_map(funds: Mapping[str, Fund] = FUNDS) -> dict[str, list]:
    """`{underlying: [fund symbol, multiple]}`: the strategy-param form (JSON/YAML friendly)."""
    return {u: [f.symbol, int(f.multiple)] for u, f in funds.items()}


# ===================================================================== synthetic daily-reset fund
def synthetic_fund(open_u: pd.Series, close_u: pd.Series, cash_close: pd.Series, multiple: float, fee: float,
                   spread: float = SWAP_SPREAD, extra_rate: pd.Series | None = None,
                   noise: pd.Series | None = None) -> pd.DataFrame:
    """OHLCV of a daily-reset `multiple`× fund on the underlying (`close_u`), starting at 100 on its first
    valid close. Fee and financing accrue on calendar days between closes.

    Optional (robustness study `scripts/levered_tracking_study.py`; defaults leave the R7-1 series unchanged):
    `extra_rate` is an annual rate (decimal, e.g. the TED spread) added to the T-bill on the borrowed (m − 1)×,
    accrued at the previous close's value; `noise` is a daily return added to the fund (tracking noise)."""
    full = close_u.index
    c = close_u.astype(float).dropna()          # compound over the underlying's own sessions (a calendar gap
    if c.empty:                                 # in the panel must not drop a multi-day move)
        return pd.DataFrame(np.nan, index=full, columns=list(FIELDS))
    r = c.pct_change(fill_method=None).fillna(0.0)
    cash = cash_close.astype(float).ffill()
    rc = cash.reindex(cash.index.union(c.index)).ffill().reindex(c.index).pct_change(fill_method=None).fillna(0.0)
    days = c.index.to_series().diff().dt.days.fillna(0).to_numpy()
    m = float(multiple)
    rl = m * r - (m - 1) * rc - (fee + (m - 1) * spread) * days / 365
    if extra_rate is not None:
        x = extra_rate.astype(float).reindex(extra_rate.index.union(c.index)).ffill().reindex(c.index)
        rl = rl - (m - 1) * x.shift(1).fillna(0.0).to_numpy() * days / 365
    if noise is not None:
        rl = rl + noise.reindex(c.index).fillna(0.0)
    rl = rl.clip(lower=FLOOR)
    rl.iloc[0] = 0.0
    level = 100 * (1 + rl).cumprod()
    prev = level.shift(1)
    gap = open_u.astype(float).reindex(c.index) / c.shift(1) - 1
    o = prev * (1 + m * gap).clip(lower=1 + FLOOR)
    o = o.where(o.notna(), level)
    out = pd.DataFrame({"open": o, "high": np.maximum(o, level), "low": np.minimum(o, level), "close": level,
                        "volume": 0.0})
    return out.reindex(full)


def splice_fund(actual: pd.DataFrame | None, synthetic: pd.DataFrame) -> pd.DataFrame:
    """Synthetic rows before the actual fund's first bar, scaled so the synthetic close chains onto the first
    actual close; actual bars from then on. No actual data → the synthetic series alone."""
    if actual is None or actual.empty or actual["close"].dropna().empty:
        return synthetic[list(FIELDS)].copy()
    a = actual[list(FIELDS)].dropna(subset=["close"])
    first = a.index[0]
    pre = synthetic.loc[synthetic.index <= first].dropna(subset=["close"])
    if pre.empty or pre.index[-1] != first:
        return a.copy()                     # the synthetic doesn't reach the inception date: nothing to chain
    scale = float(a["close"].iloc[0]) / float(pre["close"].iloc[-1])
    head = pre.loc[pre.index < first, ["open", "high", "low", "close"]] * scale
    head["volume"] = 0.0
    return pd.concat([head, a]).sort_index()


def with_funds(panels: Panels, funds: Mapping[str, Fund], cash_symbol: str,
               actual: Mapping[str, pd.DataFrame] | None = None, spread: float = SWAP_SPREAD,
               min_corr: float = ACTUAL_MIN_CORR, synth_kw: Mapping[str, dict] | None = None) -> Panels:
    """`panels` plus one column per fund (actual bars where given, synthetic before), on the panel calendar.
    Funds whose underlying isn't in the panel are skipped. Data-integrity rule (prereg amendment 2026-11-01):
    an actual series is used only if its daily returns correlate ≥ `min_corr` with the synthetic twin on their
    overlap; otherwise (illiquid funds with stale or erroneous prints) the synthetic series is used throughout.
    `synth_kw` (fund symbol → `synthetic_fund` keyword overrides: fee, spread, extra_rate, noise) replaces a
    fund's synthetic assumptions (robustness study only; default: the prereg's)."""
    actual = actual or {}
    synth_kw = synth_kw or {}
    add: dict[str, pd.DataFrame] = {}
    used, rejected = {}, {}
    for u, f in funds.items():
        if u not in panels.symbols:
            continue
        kw = {"fee": f.fee, "spread": spread, **synth_kw.get(f.symbol, {})}
        syn = synthetic_fund(panels.open[u], panels.close[u], panels.close[cash_symbol], f.multiple, **kw)
        act = actual.get(f.symbol)
        act = act.reindex(panels.index).dropna(subset=["close"]) if act is not None else None
        if act is not None and not act.empty:
            q = actual_quality(act, syn)
            if q < min_corr:
                rejected[f.symbol] = q
                act = None
            else:
                used[f.symbol] = str(act.index[0].date())
        add[f.symbol] = splice_fund(act, syn).reindex(panels.index)
    fields = {k: getattr(panels, k).assign(**{s: add[s][k] for s in add}) for k in FIELDS}
    meta = {**panels.meta, "funds": {u: f.symbol for u, f in funds.items() if f.symbol in add},
            "fund_actual_start": used, "fund_actual_rejected_corr": rejected}
    return Panels(**fields, benchmark=panels.benchmark, meta=meta)


def actual_quality(actual: pd.DataFrame, synthetic: pd.DataFrame) -> float:
    """Daily-return correlation of the actual fund with its synthetic twin on their overlap (NaN → 0)."""
    a = actual["close"].pct_change(fill_method=None)
    s = synthetic["close"].reindex(actual.index).pct_change(fill_method=None)
    j = pd.concat([a, s], axis=1).dropna()
    if len(j) < 60:
        return 0.0
    c = float(j.corr().iloc[0, 1])
    return c if np.isfinite(c) else 0.0


def load_fund_bars(symbols: Iterable[str], end: Any = None, **kw) -> dict[str, pd.DataFrame]:
    """Actual fund bars (total return) through the longhist cache; same holdout lock (end ≤ 2022-12-31)."""
    from alpha_bot.data.longhist import load_long_history
    return load_long_history(list(symbols), end=end, extend=False, **kw)


def tracking_check(actual: pd.DataFrame, synthetic: pd.DataFrame, start: Any = None, end: Any = None) -> dict:
    """Data check: actual vs synthetic close-to-close returns on their overlap (annualized return gap,
    tracking error, correlation). Not a strategy result."""
    a = actual["close"].pct_change(fill_method=None)
    s = synthetic["close"].reindex(actual.index).pct_change(fill_method=None)
    j = pd.concat([a, s], axis=1, keys=["actual", "synthetic"]).loc[start:end].dropna()
    if len(j) < 20:
        return {"n": len(j)}
    yrs = len(j) / 252
    ga = float((1 + j["actual"]).prod() ** (1 / yrs) - 1)
    gs = float((1 + j["synthetic"]).prod() ** (1 / yrs) - 1)
    return {"n": len(j), "start": str(j.index[0].date()), "end": str(j.index[-1].date()),
            "actual_cagr": ga, "synthetic_cagr": gs, "gap_per_year": ga - gs,
            "tracking_error": float((j["actual"] - j["synthetic"]).std() * np.sqrt(252)),
            "corr": float(j.corr().iloc[0, 1])}


# ===================================================================== tracking measurement (data checks)
def _lagged_accrual(rate: pd.Series, index: pd.DatetimeIndex, days: np.ndarray) -> np.ndarray:
    """Annual `rate` (decimal) at each previous close × calendar days / 365, on `index`."""
    x = rate.astype(float).reindex(rate.index.union(index)).ffill().reindex(index)
    return x.shift(1).to_numpy() * days / 365


def tracking_residuals(fund_close: pd.Series, under_close: pd.Series, cash_close: pd.Series,
                       multiple: float) -> pd.DataFrame:
    """Daily residual of an actual fund vs the cost-free daily-reset model, on sessions where all three closes
    exist: resid = r_fund − (m·r_u − (m − 1)·r_cash). Its time-average is the fund's total drag (fee + financing
    spread − m × the underlying ETF's own fee + tracking error); price noise (stale or erroneous prints, a
    premium/discount) shows up as negatively autocorrelated residuals that cancel over time."""
    j = pd.concat([fund_close, under_close, cash_close], axis=1, keys=["f", "u", "c"]).astype(float).dropna()
    r = j.pct_change(fill_method=None)
    days = j.index.to_series().diff().dt.days.to_numpy()
    m = float(multiple)
    out = pd.DataFrame({"r_f": r["f"], "r_u": r["u"], "r_c": r["c"], "days": days}, index=j.index)
    out["model"] = m * out["r_u"] - (m - 1) * out["r_c"]
    out["resid"] = out["r_f"] - out["model"]
    return out.iloc[1:]


def drag_by_period(res: pd.DataFrame, multiple: float, fee: float, etf_fee: float = 0.0,
                   basis: Mapping[str, pd.Series] | None = None, freq: str = "YE") -> pd.DataFrame:
    """Per period: annualized drag D = −Σ resid / (Σ calendar days / 365) and the implied financing spread
    over T-bills s = (D − fee + m·etf_fee) / (m − 1) (the fund tracks the index, the model uses the ETF, which
    already charges `etf_fee`). `basis` (name → annual rate series, e.g. Fed funds − T-bill) adds the spread
    over that reference: s_name = s − mean(basis) over the period."""
    m = float(multiple)
    g = res.groupby(pd.Grouper(freq=freq)) if freq else [("all", res)]
    rows = {}
    for k, x in g:
        if len(x) < 20:
            continue
        yrs = float(x["days"].sum()) / 365
        d = float(-x["resid"].sum() / yrs)
        row = {"n": len(x), "drag": d, "spread_tbill": (d - fee + m * etf_fee) / (m - 1) if m > 1 else np.nan}
        for name, b in (basis or {}).items():
            acc = _lagged_accrual(b, x.index, x["days"].to_numpy())
            row[f"spread_{name}"] = row["spread_tbill"] - float(np.nansum(acc) / yrs)
        rows[k.year if hasattr(k, "year") else k] = row
    return pd.DataFrame(rows).T


def noise_stats(res: pd.DataFrame) -> dict:
    """Daily / weekly tracking error of the residual, lag-1 autocorrelation and the implied price-noise sd
    (√(−cov₁), the Roll-type size of transient premium/discount moves; 0 if cov₁ ≥ 0)."""
    e = res["resid"].dropna()
    wk = e.groupby(np.arange(len(e)) // 5).sum()
    cov1 = float(e.cov(e.shift(1)))
    return {"te_daily_ann": float(e.std() * np.sqrt(252)), "te_weekly_ann": float(wk.std() * np.sqrt(52)),
            "ac1": float(e.autocorr(1)), "price_noise_sd": float(np.sqrt(max(0.0, -cov1))),
            "corr_daily": float(res["r_f"].corr(res["model"])),
            "corr_weekly": float(res["r_f"].groupby(np.arange(len(res)) // 5).sum().corr(
                res["model"].groupby(np.arange(len(res)) // 5).sum()))}


def abdi_ranaldo_spread(bars: pd.DataFrame, freq: str = "ME") -> pd.Series:
    """Abdi-Ranaldo (2017, RFS) close-high-low effective-spread estimate per period:
    s² = 4·E[(c_t − η_t)(c_t − η_{t+1})], η = mid-range in logs; negative estimates set to 0."""
    c = np.log(bars["close"].astype(float))
    eta = (np.log(bars["high"].astype(float)) + np.log(bars["low"].astype(float))) / 2
    prod = (c - eta) * (c - eta.shift(-1))
    s2 = (4 * prod).groupby(pd.Grouper(freq=freq)).mean()
    return np.sqrt(s2.clip(lower=0.0))
