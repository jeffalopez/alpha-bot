"""Tax-loss-harvesting study (taxable account), DEV 2016–2022, plus a labelled PRE_DEV 2001–2015 SPY check.

  PYTHONPATH=src .venv/bin/python scripts/tlh_study.py [--out reports/tax/tlh_2026-11.json]

Not a trial (tax-mechanics study, like C6 `scripts/tax_analysis.py`): no signal, parameter or selection is
tested and nothing is appended to research/trials.csv. Every run is a row in research/results/tlh_2026-11.csv.
Strategies keep their frozen specs; TLH only changes which ticker holds a sleeve. Data: Yahoo split-adjusted bars
and dividends from the longhist cache (free) and FRED DTB3 for CASH; every loader stops at 2022-12-30 (holdout
locked). Costs on: 5 bps per side on every fill, harvests included.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import DEV
from alpha_bot.backtest.tlh import (
    NO_TLH,
    Market,
    SimResult,
    Sleeve,
    TaxRates,
    TLHConfig,
    money_weighted_return,
    simulate,
)
from alpha_bot.backtest.vector import rebalance_dates, run_vector_backtest
from alpha_bot.data.longhist import CASH, _Cache, long_panels, repair_dividend_dates
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import CorePortfolio

BPS = 5.0
LAST = pd.Timestamp("2022-12-30")
WINDOWS = {"DEV": (pd.Timestamp("2016-01-04"), DEV[1]),
           "PRE_DEV_ETF": (pd.Timestamp("2001-07-02"), pd.Timestamp("2015-12-31"))}
RAW = ["SPY", "IVV", "VOO", "VTI", "ITOT", "IWB", "SCHX", "EFA", "VEA", "IEF", "VGIT", "TLT", "VGLT", "GLD", "DBC"]
CLONED = ("SPY", "EFA", "IEF", "TLT")
SP500 = {"SPY": "sp500", "IVV": "sp500", "VOO": "sp500"}      # the conservative (IRS-could-say-identical) reading
RATES = {
    "base_24_15": TaxRates(),
    "low_12_0": TaxRates(ordinary=0.12, long_term=0.0),
    "high_35_23.8": TaxRates(ordinary=0.35 + 0.038, long_term=0.20 + 0.038),
    "state_24_15_+6": TaxRates(state=0.06),
    "flat_15_15": TaxRates(ordinary=0.15, long_term=0.15),
}
ZERO = TaxRates(ordinary=0.0, long_term=0.0, collectible_cap=0.0, ordinary_offset=0.0)
FLOWS = {"lump_100k": (100_000.0, 0.0), "monthly_10k+1k": (10_000.0, 1_000.0)}


# ------------------------------------------------------------------ data (≤ 2022-12-30 only)
def raw_market(calendar: pd.DatetimeIndex, cash_close: pd.Series) -> Market:
    cache = _Cache(None, None, False, None)
    o, c, dv = {}, {}, {}
    for s in RAW:
        bars, divs = cache.yahoo(s)
        bars = bars.loc[:LAST]
        cl = bars["close"].where(bars["close"] > 0).dropna()
        o[s] = bars["open"].where(bars["open"] > 0).reindex(calendar)
        c[s] = cl.reindex(calendar)
        d = pd.Series(0.0, index=calendar)
        dv[s] = d
        if len(divs) == 0:
            continue
        divs, _ = repair_dividend_dates(cl, divs.loc[cl.index[0] + pd.Timedelta(days=1):LAST])
        pos = calendar.searchsorted(pd.DatetimeIndex(divs.index))   # ex-date not a session: the next session
        for p, a in zip(pos, divs.to_numpy(), strict=True):
            if p < len(calendar) and np.isfinite(c[s].iloc[p]):
                d.iloc[p] += a
        dv[s] = d
    o[CASH] = c[CASH] = cash_close.reindex(calendar).ffill()
    dv[CASH] = pd.Series(0.0, index=calendar)
    for s in CLONED:                     # a zero-tracking substitute: the same prices under another name. It
        o[s + "~"], c[s + "~"], dv[s + "~"] = o[s], c[s], dv[s]   # isolates the pure tax effect of harvesting.
    op, cl, dvf = pd.DataFrame(o), pd.DataFrame(c), pd.DataFrame(dv)
    assert cl.index.max() <= LAST
    return Market(op, cl, dvf)


def tracking(m: Market, a: str, b: str, start, end) -> dict:
    c, d = m.close.loc[start:end], m.div.loc[start:end]
    tr = ((c + d) / c.shift(1) - 1).iloc[1:]
    x = tr[[a, b]].dropna()
    yrs = len(x) / 252
    diff = (1 + x[b]).prod() ** (1 / yrs) - (1 + x[a]).prod() ** (1 / yrs)
    return {"td_pp_per_yr": round(100 * diff, 3), "te_pp": round(100 * (x[b] - x[a]).std() * math.sqrt(252), 3),
            "corr": round(float(x[a].corr(x[b])), 5), "start": str(x.index[0].date())}


# ------------------------------------------------------------------ specs
def spy_sleeves(pair: tuple[str, ...]) -> list[Sleeve]:
    return [Sleeve("SPY", pair)]


def strat_sleeves(tlh: bool, clone: bool = False) -> dict[str, Sleeve]:
    """Sleeves of the strategies; with `tlh`, real substitutes (different index) or zero-tracking clones."""
    if not tlh:
        p = lambda *t: t[:1]  # noqa: E731
    elif clone:
        p = lambda *t: (t[0], t[0] + "~")  # noqa: E731
    else:
        p = lambda *t: t  # noqa: E731
    return {"SPY": Sleeve("SPY", p("SPY", "VTI", "IWB")), "EFA": Sleeve("EFA", p("EFA", "VEA"), qualified=0.70),
            "IEF": Sleeve("IEF", p("IEF", "VGIT"), kind="bond", qualified=0.0),
            "TLT": Sleeve("TLT", p("TLT", "VGLT"), kind="bond", qualified=0.0),
            "GLD": Sleeve("GLD", ("GLD",), kind="collectible", qualified=0.0, harvest=False),
            "DBC": Sleeve("DBC", ("DBC",), kind="sec1256", qualified=0.0, harvest=False),
            CASH: Sleeve(CASH, (CASH,), kind="cash", qualified=0.0, harvest=False)}


def strategy_weights(name: str, panel) -> tuple[pd.DataFrame, pd.DatetimeIndex, list[str]]:
    if name == "spy_voltarget":
        strat, data = SpyVolTarget(cash_symbol=CASH), panel.select(["SPY", CASH])
    else:
        strat, data = CorePortfolio(), panel.select(list(TREND_ASSETS) + [CASH])
    w = strat.weights(data)
    reb = pd.DatetimeIndex(rebalance_dates(data.index, strat.rebalance))
    return w, reb, list(data.symbols)


def metrics(r: SimResult, initial: float, monthly: float) -> dict:
    end = r.equity.index[-1]
    yrs = (end - r.equity.index[0]).days / 365.25
    if monthly == 0:
        f = lambda w: (w / initial) ** (1 / yrs) - 1  # noqa: E731
    else:
        f = lambda w: money_weighted_return(r.contributions, w, end)  # noqa: E731
    dd = float((r.equity / r.equity.cummax() - 1).min())
    return {"years": round(yrs, 2), "contributed": float(r.contributions.sum()),
            "wealth_liq": round(r.wealth_liquidated, 2), "wealth_held": round(r.wealth_held, 2),
            "cagr_liq": round(f(r.wealth_liquidated), 5), "cagr_held": round(f(r.wealth_held), 5),
            "harvests_per_yr": round(r.harvests / yrs, 2), "harvested_loss": round(r.harvested_loss, 2),
            "disallowed": round(r.disallowed, 2), "taxes_paid": round(r.taxes_paid, 2),
            "costs": round(r.costs, 2), "turnover": round(r.turnover, 3), "carry_end": round(r.carry_end, 2),
            "unrealized_end": round(r.unrealized_end, 2), "max_dd": round(dd, 4),
            "holdings_end": {k: round(v, 0) for k, v in r.holdings_end.items()}}


def run(rows: list[dict], label: str, window: str, m: Market, sleeves, *, cfg=NO_TLH, law=None,
        rates_name="base_24_15", flow="lump_100k", weights=None, reb=None, band=0.0, initial=None) -> dict:
    s, e = WINDOWS[window]
    init, monthly = FLOWS[flow]
    if initial is not None:
        init = initial
    rates = ZERO if rates_name == "pretax" else RATES[rates_name]
    r = simulate(m, sleeves, weights=weights, rebalance=reb, band=band, cfg=cfg, law_groups=law, rates=rates,
                 initial=init, monthly=monthly, slippage_bps=BPS, start=s, end=e)
    row = {"label": label, "window": window, "rates": rates_name, "flow": flow, "initial": init,
           "monthly": monthly, "tlh": cfg.enabled, "threshold": cfg.threshold if cfg.enabled else None,
           "lot_method": cfg.lot_method, "mode": cfg.harvest_mode if cfg.enabled else None,
           "tickers": "|".join("/".join(x.tickers) for x in sleeves), "law": "sp500_identical" if law else "by_ticker",
           **metrics(r, init, monthly)}
    rows.append(row)
    print(f"{window:12s} {label:34s} {flow:15s} {rates_name:14s} liq {row['cagr_liq']:+.4f} "
          f"held {row['cagr_held']:+.4f} harv/yr {row['harvests_per_yr']:5.2f} disallowed {row['disallowed']:9.0f}",
          flush=True)
    return row


# ------------------------------------------------------------------ main
def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/tax/tlh_2026-11.json")
    ap.add_argument("--csv", default="research/results/tlh_2026-11.csv")
    args = ap.parse_args(argv)

    panel = long_panels(list(TREND_ASSETS) + [CASH], end=LAST, extend=True)
    cal = panel.index[panel.index >= WINDOWS["PRE_DEV_ETF"][0]]
    m = raw_market(cal, panel.close[CASH])
    rows: list[dict] = []
    out: dict = {"tracking": {}, "reconciliation": {}}

    for w, (s, e) in WINDOWS.items():
        out["tracking"][w] = {b: tracking(m, "SPY", b, s, e) for b in RAW[1:7]
                              if m.close[b].loc[s:e].notna().mean() > 0.99}

    hv = TLHConfig()                          # HIFO, lot mode, 5% threshold, believes each ticker distinct
    pairs = {"clone": ("SPY", "SPY~"), "VTI": ("SPY", "VTI"), "ITOT": ("SPY", "ITOT"), "IWB": ("SPY", "IWB"),
             "SCHX": ("SPY", "SCHX"),
             "IVV": ("SPY", "IVV"), "VOO": ("SPY", "VOO"), "VTI+IWB": ("SPY", "VTI", "IWB")}
    for flow in FLOWS:
        for window in WINDOWS:
            s0 = WINDOWS[window][0]
            run(rows, "SPY buy-and-hold", window, m, spy_sleeves(("SPY",)), flow=flow)
            for k, p in pairs.items():
                if any(m.close[t].loc[s0:].iloc[:5].isna().any() for t in p):
                    continue                  # substitute not yet listed in this window
                run(rows, f"SPY TLH {k}", window, m, spy_sleeves(p), cfg=hv, flow=flow)
                run(rows, f"SPY TLH {k}", window, m, spy_sleeves(p), cfg=hv, flow=flow, rates_name="pretax")
            if window == "DEV" or m.close["IVV"].loc[s0:].iloc[:5].notna().all():
                # same-index pair if the IRS called SPY/IVV substantially identical (bot harvests anyway)
                run(rows, "SPY TLH IVV (IRS: identical)", window, m, spy_sleeves(("SPY", "IVV")),
                    cfg=TLHConfig(policy_groups={}), law=SP500, flow=flow)
            # FIFO broker (Alpaca): harvest whole positions only
            run(rows, "SPY TLH VTI position/FIFO", window, m, spy_sleeves(("SPY", "VTI")),
                cfg=TLHConfig(lot_method="FIFO", harvest_mode="position"), flow=flow)
            run(rows, "SPY TLH clone position/FIFO", window, m, spy_sleeves(("SPY", "SPY~")),
                cfg=TLHConfig(lot_method="FIFO", harvest_mode="position"), flow=flow)
            for th in (0.02, 0.10, 0.20):
                run(rows, f"SPY TLH clone thr{int(th * 100)}", window, m, spy_sleeves(("SPY", "SPY~")),
                    cfg=TLHConfig(threshold=th), flow=flow)
    # rate and size sensitivity (SPY vs SPY↔VTI)
    for window in WINDOWS:
        for rn in RATES:
            if rn == "base_24_15":
                continue
            for flow in FLOWS:
                run(rows, "SPY buy-and-hold", window, m, spy_sleeves(("SPY",)), rates_name=rn, flow=flow)
                run(rows, "SPY TLH clone", window, m, spy_sleeves(("SPY", "SPY~")), cfg=hv, rates_name=rn,
                    flow=flow)
        for size in (10_000.0, 1_000_000.0):
            run(rows, "SPY buy-and-hold", window, m, spy_sleeves(("SPY",)), initial=size)
            run(rows, "SPY TLH clone", window, m, spy_sleeves(("SPY", "SPY~")), cfg=hv, initial=size)

    # strategies with frozen specs
    for name in ("spy_voltarget", "core_portfolio"):
        w, reb, syms = strategy_weights(name, panel)
        windows = ("DEV", "PRE_DEV_ETF") if name == "spy_voltarget" else ("DEV",)
        for window in windows:
            s, e = WINDOWS[window]
            data = panel.select(syms)
            s0 = data.index[data.index >= s][0]
            vr = run_vector_backtest(w, data.open, data.close, start=s0, end=e, slippage_bps=BPS, band=0.002,
                                     rebalance=reb.union(pd.DatetimeIndex([s0])), initial_cash=100_000)
            yrs = (vr.equity.index[-1] - vr.equity.index[0]).days / 365.25
            eng = float((vr.equity.iloc[-1] / vr.equity.iloc[0]) ** (1 / yrs) - 1)
            sl0 = [strat_sleeves(False)[x] for x in syms]
            sl1 = [strat_sleeves(True)[x] for x in syms]
            slc = [strat_sleeves(True, clone=True)[x] for x in syms]
            kw = {"weights": w, "reb": reb, "band": 0.002}
            pre = run(rows, f"{name} pre-tax", window, m, sl0, rates_name="pretax", **kw)
            run(rows, f"{name} HIFO+TLH", window, m, sl1, cfg=hv, rates_name="pretax", **kw)
            out["reconciliation"][f"{name}|{window}"] = {"vector_engine_cagr": round(eng, 5),
                                                         "tlh_sim_pretax_cagr": pre["cagr_liq"]}
            for flow in FLOWS:
                run(rows, f"{name} FIFO", window, m, sl0, cfg=TLHConfig(enabled=False, lot_method="FIFO"),
                    flow=flow, **kw)
                run(rows, f"{name} HIFO", window, m, sl0, cfg=TLHConfig(enabled=False), flow=flow, **kw)
                run(rows, f"{name} HIFO+TLH", window, m, sl1, cfg=hv, flow=flow, **kw)
                run(rows, f"{name} HIFO+TLH clone", window, m, slc, cfg=hv, flow=flow, **kw)
                if flow == "lump_100k":
                    for rn in ("low_12_0", "high_35_23.8", "state_24_15_+6"):
                        run(rows, f"{name} FIFO", window, m, sl0, cfg=TLHConfig(enabled=False, lot_method="FIFO"),
                            rates_name=rn, **kw)
                        run(rows, f"{name} HIFO+TLH clone", window, m, slc, cfg=hv, rates_name=rn, **kw)
    # SPY pre-tax reference through the same simulator
    for window in WINDOWS:
        for flow in FLOWS:
            run(rows, "SPY buy-and-hold", window, m, spy_sleeves(("SPY",)), rates_name="pretax", flow=flow)
        pre = run(rows, "SPY pre-tax", window, m, spy_sleeves(("SPY",)), rates_name="pretax")
        out["reconciliation"][f"SPY|{window}"] = {"tlh_sim_pretax_cagr": pre["cagr_liq"]}

    out["rows"] = rows
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1, default=str))
    cols = [k for k in rows[0] if k != "holdings_end"]
    with open(args.csv, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(json.dumps({"tracking": out["tracking"], "reconciliation": out["reconciliation"]}, indent=1))


if __name__ == "__main__":
    main()
