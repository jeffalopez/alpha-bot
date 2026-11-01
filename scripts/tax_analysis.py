"""C6 after-tax analysis of the frozen live candidates (taxable account), PRE_DEV and DEV only.

  PYTHONPATH=src .venv/bin/python scripts/tax_analysis.py [--out reports/tax] [--capital 250000]

Candidates, with frozen parameters and unchanged pre-tax runs: B1 `spy_voltarget`, R4-1 `core_portfolio`, R7-1
`core_growth`, plus SPY buy-and-hold. Each runs on the R7 growth panel (longhist extend=True + leveraged funds,
actual from inception, synthetic before) at 5 bps. Windows: PRE_DEV 1993-01-29 → 2015-12-31 and DEV
2016-01-04 → 2022-12-30. The fills are re-priced through `backtest/tax.py` for several households under 2026
federal law and CA 2025 schedules.

Not a trial. No strategy, parameter or selection changes, and nothing is logged to research/trials.csv. Lot
methods and wash-sale scenarios are accounting choices on identical pre-tax fills. Every loader refuses data
≥ 2023-01-01.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import DEV
from alpha_bot.backtest.tax import (
    DEFAULT_SECURITIES,
    ExternalBuy,
    TaxProfile,
    after_tax,
    gain_stats,
    run_ledger,
    trades_from_result,
)
from alpha_bot.backtest.vector import rebalance_dates, run_vector_backtest
from alpha_bot.data.levered import FUNDS, load_fund_bars, with_funds
from alpha_bot.data.longhist import CASH, PROXIES, _Cache, long_panels, repair_dividend_dates
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth

BPS = 5.0
WINDOWS = {"PRE_DEV": (PRE_DEV[0], PRE_DEV[1]), "DEV": (pd.Timestamp("2016-01-04"), DEV[1])}
FUND_SYMS = [f.symbol for f in FUNDS.values()]
PROFILES = [
    TaxProfile("mfj", 150_000, "CA", "MFJ $150k wages, CA"),
    TaxProfile("single", 100_000, "CA", "Single $100k wages, CA"),
    TaxProfile("mfj", 300_000, "CA", "MFJ $300k wages, CA"),
    TaxProfile("mfj", 150_000, "none", "MFJ $150k wages, no state tax"),
]
METHODS = ("FIFO", "HIFO", "MINTAX")
GRADUAL_YEARS = 10      # the end liquidation taxed as 10 equal yearly slices (`tax.after_tax(liquidation_years=)`)
SP500_GROUP = {"SPY": "sp500", "IVV": "sp500", "VOO": "sp500", "SP500_FUND": "sp500"}


# ------------------------------------------------------------------ data
def growth_panel(end):
    p = long_panels(list(TREND_ASSETS) + [CASH], end=end, extend=True)
    actual = load_fund_bars(FUND_SYMS, end=end)
    d = with_funds(p, FUNDS, CASH, actual=actual)
    d.meta = {**d.meta, "calendar": d.index}
    return d


def _raw_yields(sym: str, end: pd.Timestamp, cache: _Cache) -> pd.Series:
    """Ex-date distribution / prior raw close, after the same date repair and sanity filter as longhist."""
    bars, divs = cache.yahoo(sym)
    c = bars["close"].loc[:end]
    c = c[c > 0]
    if len(divs) == 0 or c.empty:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    divs, _ = repair_dividend_dates(c, divs.loc[c.index[0] + pd.Timedelta(days=1):c.index[-1]])
    out = {}
    for ex, amt in divs.items():
        prior = c.loc[:ex - pd.Timedelta(days=1)]
        if prior.empty or amt <= 0:
            continue
        y = amt / float(prior.iloc[-1])
        if 0.0 < y < 0.5:
            out[ex] = y
    return pd.Series(out, dtype=float, index=pd.DatetimeIndex(sorted(out)))


def distribution_yields(d, end: pd.Timestamp) -> tuple[pd.DataFrame, dict]:
    """dates × symbols: cash distributed on each ex-date per $ of value at the prior close. ETFs use their own
    Yahoo dividends from their first bar and their proxy's before. CASH: the whole daily T-bill accrual. Funds:
    actual dividends from the actual-series start, and `synthetic_yield` (once a year) before it."""
    cache = _Cache(None, None, False, None)
    idx = d.index
    out = pd.DataFrame(0.0, index=idx, columns=d.symbols)
    notes = {}
    for s in d.symbols:
        if s == CASH:
            out[s] = d.close[s].pct_change().fillna(0.0)
            continue
        own = _raw_yields(s, end, cache)
        start = cache.yahoo(s)[0]["close"].dropna().index[0]
        if s in FUND_SYMS:
            act = d.meta.get("fund_actual_start", {}).get(s)
            start = pd.Timestamp(act) if act else idx[-1] + pd.Timedelta(days=1)
            own = own[own.index >= start]
            sy = DEFAULT_SECURITIES[s].synthetic_yield
            pre = idx[idx < start]
            if len(pre):
                yr = pd.Series(pre.year, index=pre)
                ye = pre[yr.ne(yr.shift(-1)).to_numpy()]
                out.loc[ye, s] += sy
            notes[s] = {"actual_from": str(start.date()) if act else None, "synthetic_yield": sy}
        elif s in PROXIES:
            prox = _raw_yields(PROXIES[s].ticker, end, cache)
            own = pd.concat([prox[prox.index < start], own[own.index >= start]])
            notes[s] = {"proxy": PROXIES[s].ticker, "etf_from": str(start.date())}
        if own.empty:
            continue
        own = own.groupby(level=0).sum()
        pos = idx.searchsorted(own.index)                 # ex-date not a panel session: next session
        ok = pos < len(idx)
        for p, y in zip(pos[ok], own.to_numpy()[ok], strict=True):
            out.iloc[p, out.columns.get_loc(s)] += y
    return out, notes


# ------------------------------------------------------------------ runs
def run_strategy(name: str, d, start: pd.Timestamp, capital: float):
    if name == "SPY":
        data = d.select(["SPY"])
        w = pd.DataFrame({"SPY": 1.0}, index=data.index)
        reb: pd.DatetimeIndex | str = "daily"
        band = 0.01
    else:
        strat = {"spy_voltarget": lambda: SpyVolTarget(cash_symbol=CASH), "core_portfolio": CorePortfolio,
                 "core_growth": CoreGrowth}[name]()
        data = {"spy_voltarget": d.select(["SPY", CASH]),
                "core_portfolio": d.select(list(TREND_ASSETS) + [CASH]), "core_growth": d}[name]
        w = strat.weights(data)
        reb = pd.DatetimeIndex(rebalance_dates(data.index, strat.rebalance))
        band = 0.002
    s0 = data.index[data.index >= start][0]
    if isinstance(reb, pd.DatetimeIndex):
        reb = reb.union(pd.DatetimeIndex([s0]))
    res = run_vector_backtest(w, data.open, data.close, start=s0, slippage_bps=BPS, band=band, rebalance=reb,
                              initial_cash=capital)
    return res, data


def ext_buys_401k(start, end, per_paycheck: float) -> list[ExternalBuy]:
    """Biweekly 401(k)/IRA purchases of an S&P 500 index fund (a common real-world wash-sale trap)."""
    days = pd.date_range(start, end, freq="14D")
    return [ExternalBuy(x, "SP500_FUND", per_paycheck, retirement=True) for x in days]


def cagr(eq: pd.Series) -> float:
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1)


def analyse(name, res, data, dy, capital, end_date) -> dict:
    closes = data.close.loc[res.equity.index]
    syms = [s for s in closes.columns if s in DEFAULT_SECURITIES]
    closes = closes[syms]
    trades = trades_from_result(res, data.open.loc[res.equity.index, syms], closes, BPS)
    y = dy.reindex(index=closes.index, columns=syms).fillna(0.0)
    y.iloc[0] = 0.0
    pre = res.equity
    out = {"pre_tax_cagr": cagr(pre), "n_trades": len(trades), "years": (pre.index[-1] - pre.index[0]).days / 365.25,
           "turnover": res.annual_turnover, "methods": {}}
    led_cache = {}
    secs = dict(DEFAULT_SECURITIES)
    secs["SP500_FUND"] = DEFAULT_SECURITIES["SPY"]
    cl_ext = closes.assign(SP500_FUND=closes["SPY"]) if "SPY" in closes else closes
    for m in METHODS:
        led = run_ledger(trades, closes=cl_ext, distribution_yields=y, securities=secs, method=m,
                         liquidate_at=closes.index[-1])
        led_cache[m] = led
        st = gain_stats(led)
        prof = {}
        for p in PROFILES:
            at = after_tax(pre, led, p, secs)
            at_g = after_tax(pre, led, p, secs, liquidation_years=GRADUAL_YEARS)
            tx = at.taxes
            prof[p.label] = {"after_tax_cagr_liquidated": at.cagr(True), "after_tax_cagr_held": at.cagr(False),
                             "after_tax_cagr_gradual": at_g.cagr(True),
                             "tax_paid_mean_pct_equity": float((tx["total"] / tx["pre_tax_equity_scaled"]).mean()),
                             "liquidation_tax": at.final_liquidation_tax, "carry_end": [at.carry_end.st,
                                                                                         at.carry_end.lt],
                             "state_share": float(tx["state"].sum() / tx["total"].sum()) if tx["total"].sum() else 0.0,
                             "worst_year_tax_pct": float((tx["total"] / tx["pre_tax_equity_scaled"]).max())}
        out["methods"][m] = {"gain_stats": st, "profiles": prof}
    # wash-sale trap: $1,000 every two weeks into an S&P 500 fund in a 401(k), treated as substantially identical
    if "SPY" in syms:
        ext = ext_buys_401k(pre.index[0], pre.index[-1], 1_000.0)
        led = run_ledger(trades, closes=cl_ext, distribution_yields=y, securities=secs, method="FIFO",
                         wash_groups=SP500_GROUP, external_buys=ext, liquidate_at=closes.index[-1])
        p = PROFILES[0]
        at = after_tax(pre, led, p, secs, liquidation_years=GRADUAL_YEARS)
        out["wash_401k"] = {"gain_stats": gain_stats(led), "after_tax_cagr_gradual": at.cagr(True)}
    # reconciliation: ledger units = engine shares, realized + unrealized + income = engine P&L
    led = run_ledger(trades, closes=cl_ext, distribution_yields=y, securities=secs, method="FIFO")
    last = closes.iloc[-1]
    shares = res.weights.iloc[-1].reindex(syms).fillna(0.0) * res.equity.iloc[-1] / last
    h = led.holdings()
    out["recon_max_share_err"] = float(max(abs(h.get(s, 0.0) - shares[s]) * last[s] for s in syms) / pre.iloc[-1])
    unreal = sum(q * last[s] - led.basis()[s] for s, q in h.items())
    realized = sum(r["gain"] for r in led.realized)
    lost = sum(r["lost"] for r in led.realized)
    income = sum(r["amount"] for r in led.income)          # reinvested: it sits in basis, so add it back
    out["recon_pnl_err"] = float((realized + unreal + income - lost - (pre.iloc[-1] - capital)) / pre.iloc[-1])
    # per-year detail for the main profile, FIFO
    at = after_tax(pre, led_cache["FIFO"], PROFILES[0], secs)
    r_pre, r_at = pre.pct_change().dropna(), at.equity.pct_change().dropna()
    out["pre_tax_vol"] = float(r_pre.std() * math.sqrt(252))
    out["pre_tax_maxdd"] = float((pre / pre.cummax() - 1).min())
    out["sharpe0_pre"] = float(r_pre.mean() / r_pre.std() * math.sqrt(252))
    out["sharpe0_after_main"] = float(r_at.mean() / r_at.std() * math.sqrt(252))   # rf = 0, tax-day jumps included
    out["years_main"] = {int(k): {"tax": float(v["total"]), "tax_pct": float(v["total"] / v["pre_tax_equity_scaled"])}
                         for k, v in at.taxes.iterrows()}
    rr = pd.DataFrame(led_cache["FIFO"].realized)
    if len(rr):
        rr = rr[~rr["liquidation"]]
        out["realized_by_term"] = rr.groupby("term")["gain"].sum().to_dict()
        out["realized_by_symbol"] = rr.groupby("symbol")["gain"].sum().to_dict()
    inc = pd.DataFrame(led_cache["FIFO"].income)
    if len(inc):
        out["income_by_symbol"] = inc.groupby("symbol")["amount"].sum().to_dict()
    out["end_value_pre"] = float(pre.iloc[-1])
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("reports/tax"))
    ap.add_argument("--capital", type=float, default=250_000.0)
    ap.add_argument("--names", default="SPY,spy_voltarget,core_portfolio,core_growth")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    results: dict = {"capital": a.capital, "bps": BPS, "profiles": [p.label for p in PROFILES], "windows": {}}
    for wname, (start, end) in WINDOWS.items():
        d = growth_panel(end)
        dy, notes = distribution_yields(d, end)
        results.setdefault("distribution_sources", {})[wname] = notes
        for name in a.names.split(","):
            res, data = run_strategy(name, d, start, a.capital)
            r = analyse(name, res, data, dy, a.capital, end)
            results["windows"].setdefault(wname, {})[name] = r
            m = r["methods"]["FIFO"]["profiles"][PROFILES[0].label]
            print(f"{wname} {name:15s} pre {r['pre_tax_cagr']:+.2%} gradual {m['after_tax_cagr_gradual']:+.2%} "
                  f"recon {r['recon_max_share_err']:.1e}/{r['recon_pnl_err']:.1e} "
                  f"lump {m['after_tax_cagr_liquidated']:+.2%} "
                  f"held {m['after_tax_cagr_held']:+.2%} "
                  f"ST share {r['methods']['FIFO']['gain_stats']['gross_gain_st_share']:.0%}"
                  f" trades {r['n_trades']}", flush=True)
    path = a.out / f"after_tax_{int(a.capital)}.json"
    path.write_text(json.dumps(results, indent=1, default=_json))
    print(f"wrote {path}")


def _json(x):
    if isinstance(x, float | np.floating) and not math.isfinite(x):
        return None
    if isinstance(x, np.floating | np.integer):
        return x.item()
    return str(x)


if __name__ == "__main__":
    main()
