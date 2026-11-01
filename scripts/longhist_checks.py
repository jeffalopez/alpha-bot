"""Long-history (pre-2016) data checks and PRE_DEV sanity runs. See research/topics/long-history-data.md → Long price
history.

  PYTHONPATH=src .venv/bin/python scripts/longhist_checks.py crossval   # Yahoo vs Alpaca, 2016–2022
  PYTHONPATH=src .venv/bin/python scripts/longhist_checks.py crossval --symbols XLK,EWJ --fetch
      # other ETFs; --fetch downloads missing Alpaca DEV bars into the bulk cache (needs .env keys)
  PYTHONPATH=src .venv/bin/python scripts/longhist_checks.py proxies    # proxy vs ETF tracking on overlap
  PYTHONPATH=src .venv/bin/python scripts/longhist_checks.py sanity [--log]   # PRE_DEV runs on SPY

`--log` writes the sanity runs to research/trials.csv as kind="robustness_predev". Each was run
once (2026-10-31); re-running with --log adds trials, so don't.
"""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.periods import PRE_DEV, PREDEV_KIND, run_predev
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial
from alpha_bot.backtest.vector import Panels, benchmark_equity
from alpha_bot.data.longhist import PROXIES, load_long_history, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.builtin import TrendSMA
from alpha_bot.strategies.signal import SignalStrategy

ETFS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "AGG", "GLD", "DBC", "VNQ", "BIL", "SHY"]
ALPACA_BULK = Path(os.path.expanduser("~/alpha-bot/data/cache/bulk_all"))


def cagr(r: pd.Series) -> float:
    return float((1 + r).prod() ** (252 / len(r)) - 1)


def alpaca_dev_closes(symbols: list[str], fetch: bool = False) -> dict[str, pd.Series]:
    """Alpaca adjustment=all DEV closes. Cached bulk pickles are read as stored; with `fetch`, symbols
    missing from the cache are downloaded through `BulkBars` (split-repaired, zero-volume bars dropped)."""
    out, missing = {}, []
    for s in symbols:
        p = ALPACA_BULK / f"{s}.pkl"
        if p.exists():
            out[s] = pd.read_pickle(p).loc[DEV[0]:DEV[1], "close"]
        else:
            missing.append(s)
    if missing and fetch:
        from alpha_bot.data.bulk import BulkBars, clean_bars
        bb = BulkBars(cache_dir=ALPACA_BULK.parent)
        got = bb.fetch(missing, DEV[0].date(), DEV[1].date(), adjustment="all")
        for s in missing:
            if len(got.get(s, [])):
                out[s] = clean_bars(got[s]).loc[DEV[0]:DEV[1], "close"]
    if [s for s in symbols if s not in out]:
        raise FileNotFoundError(f"no Alpaca bars for {[s for s in symbols if s not in out]} (try --fetch)")
    return out


def crossval(symbols: list[str] | None = None, fetch: bool = False) -> pd.DataFrame:
    """Daily close-to-close total returns, Yahoo (our adjustment) vs Alpaca adjustment=all, on DEV."""
    symbols = symbols or ETFS
    yh = load_long_history(symbols, DEV[0], DEV[1])
    al = alpaca_dev_closes(symbols, fetch)
    rows = []
    for s in symbols:
        a = al[s]
        y = yh[s]["close"]
        j = pd.concat([y.rename("y"), a.rename("a")], axis=1, join="inner").dropna()
        ry, ra = j["y"].pct_change().dropna(), j["a"].pct_change().dropna()
        d = (ry - ra).abs()
        rows.append({"symbol": s, "days": len(ry), "missing_y": len(a.index.difference(y.index)),
                     "missing_a": len(y.index.difference(a.index)),
                     "max_abs_diff_bp": d.max() * 1e4, "date_max": d.idxmax().date(),
                     "n_diff_gt_10bp": int((d > 0.001).sum()), "corr": ry.corr(ra),
                     "cagr_yahoo": cagr(ry), "cagr_alpaca": cagr(ra), "cagr_diff_bp": (cagr(ry) - cagr(ra)) * 1e4})
    return pd.DataFrame(rows).set_index("symbol")


def proxies() -> pd.DataFrame:
    """How well each proxy tracks its ETF where both exist (ETF inception → 2022)."""
    rows = []
    for etf, p in PROXIES.items():
        h = load_long_history([etf, p.ticker], end=DEV[1])
        j = pd.concat([h[etf]["close"].rename("e"), h[p.ticker]["close"].rename("p")], axis=1, join="inner").dropna()
        re_, rp = j["e"].pct_change().dropna(), j["p"].pct_change().dropna()
        me = j.resample("ME").last().pct_change().dropna()
        rows.append({"etf": etf, "proxy": p.ticker, "overlap": f"{j.index[0].date()}→{j.index[-1].date()}",
                     "daily_corr": re_.corr(rp), "monthly_corr": me["e"].corr(me["p"]),
                     "te_monthly_ann": float((me["e"] - me["p"]).std() * math.sqrt(12)),
                     "cagr_etf": cagr(re_), "cagr_proxy": cagr(rp), "cagr_diff_bp": (cagr(rp) - cagr(re_)) * 1e4})
    return pd.DataFrame(rows).set_index("etf")


class FaberSMA(SignalStrategy):
    """Faber (2007) timing: at each month-end, hold the asset if its month-end close is above the
    average of the last `months` month-end closes (this one included), else hold `cash_symbol`.
    Not registered (a sanity check, not a candidate).

    The signal is computed every day as if today were the month-end (today's close plus the
    previous `months − 1` *completed* month-end closes), so each row uses data ≤ t only; the
    engine acts on it at month-ends (`rebalance = "monthly"`)."""

    name = "faber_sma_10m"
    rebalance = "monthly"
    default_params = {"symbol": "SPY", "months": 10, "cash_symbol": "CASH"}

    def weights(self, data: Panels, fundamentals=None) -> pd.DataFrame:
        p = self.params
        c = data.close[p["symbol"]]
        month = c.index.to_period("M")
        me = c.groupby(month).last()                         # completed month-end closes
        prior = me.shift(1).rolling(p["months"] - 1, min_periods=p["months"] - 1).sum()
        sma = (c + prior.reindex(month).to_numpy()) / p["months"]
        on = (c > sma).astype(float).where(sma.notna() & c.notna())
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w[p["symbol"]] = on.fillna(0.0)
        w[p["cash_symbol"]] = (1 - on).where(on.notna(), 0.0)
        return w


class BuyHoldSignal(SignalStrategy):
    name = "buy_and_hold"
    rebalance = "monthly"
    default_params = {"symbol": "SPY"}

    def weights(self, data: Panels, fundamentals=None) -> pd.DataFrame:
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w[self.params["symbol"]] = 1.0
        return w


def window_dd(eq: pd.Series, a: str, b: str) -> float:
    e = eq.loc[a:b]
    return float((e / e.cummax() - 1).min())


def year_ret(eq: pd.Series, y: int) -> float:
    prev = eq.loc[:f"{y - 1}-12-31"]
    base = prev.iloc[-1] if len(prev) else eq.loc[str(y)].iloc[0]
    return float(eq.loc[str(y)].iloc[-1] / base - 1)


def sanity(log: bool) -> pd.DataFrame:
    panels = long_panels(["SPY", "CASH"], end=PRE_DEV[1])
    universe = "longhist_yahoo_SPY+CASH(DTB3)"
    notes = "PRE_DEV sanity run (data check), not a candidate"

    # Builtin trend_sma (bar-by-bar reference engine; out = uninvested cash at 0%).
    bars = load_long_history(["SPY"], PRE_DEV[0], PRE_DEV[1])
    trend = run_backtest(TrendSMA(["SPY"], 200), bars, costs=CostModel(slippage_bps=5.0))
    first_in = trend.weights.index[(trend.weights.sum(axis=1) > 0).to_numpy()][0]
    faber = FaberSMA()
    fw = faber.weights(panels.clip(*PRE_DEV))
    first_faber = fw.index[(fw.sum(axis=1) > 0).to_numpy()][0]
    start = max(first_in, first_faber)          # common window: after both warm-ups
    start = panels.index[panels.index.get_indexer([start])[0] - 1]

    runs = {}
    bh = run_predev(BuyHoldSignal(), panels, start=start, log=log, notes=notes, universe=universe)
    runs["SPY buy & hold"] = (bh.equity, bh.metrics)
    fb = run_predev(faber, panels, start=start, log=log, notes=notes + "; out-of-market = 3m T-bill",
                    universe=universe)
    runs["Faber 10-month SMA (SPY/T-bill)"] = (fb.equity, fb.metrics)
    teq = trend.equity.loc[start:]
    teq = teq / teq.iloc[0] * 100_000
    beq = benchmark_equity(panels.clip(*PRE_DEV), start=start)
    tm, bm = compute_metrics(teq, beq), compute_metrics(beq)
    runs["trend_sma 200d (SPY/0% cash)"] = (teq, tm)
    if log:
        log_trial(_metrics_row("trend_sma", {"symbols": ["SPY"], "window": 200}, PREDEV_KIND, teq, beq, tm, bm,
                               None, 5.0, universe, notes + "; reference engine; out-of-market = 0% cash"))
    full = compute_metrics(benchmark_equity(panels.clip(*PRE_DEV)))

    rows = []
    for name, (eq, m) in runs.items():
        rows.append({"strategy": name, "window": f"{eq.index[0].date()}→{eq.index[-1].date()}",
                     "CAGR": m.cagr, "Sharpe": m.sharpe, "MaxDD": m.max_drawdown, "vol": m.volatility,
                     "DD_2000_02": window_dd(eq, "2000-01-01", "2002-12-31"),
                     "DD_2007_09": window_dd(eq, "2007-07-01", "2009-12-31"),
                     "ret_2000": year_ret(eq, 2000), "ret_2001": year_ret(eq, 2001), "ret_2002": year_ret(eq, 2002),
                     "ret_2008": year_ret(eq, 2008)})
    df = pd.DataFrame(rows).set_index("strategy")
    df.attrs["spy_full"] = full
    return df


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["crossval", "proxies", "sanity"])
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--symbols", default=None, help="comma-separated ETFs for crossval (default: ETFS)")
    ap.add_argument("--fetch", action="store_true", help="crossval: download missing Alpaca DEV bars")
    a = ap.parse_args(argv)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    if a.what == "crossval":
        syms = a.symbols.split(",") if a.symbols else None
        print(crossval(syms, a.fetch).to_string(float_format=lambda x: f"{x:.4f}"))
    elif a.what == "proxies":
        print(proxies().to_string(float_format=lambda x: f"{x:.4f}"))
    else:
        df = sanity(a.log)
        print(df.to_string(float_format=lambda x: f"{x:+.3f}"))
        f = df.attrs["spy_full"]
        print(f"\nSPY B&H full PRE_DEV (1993-01-29→2015-12-31): CAGR {f.cagr:+.3%} Sharpe {f.sharpe:.2f} "
              f"MaxDD {f.max_drawdown:+.1%}")


if __name__ == "__main__":
    main()
