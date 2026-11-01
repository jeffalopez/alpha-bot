"""R8-BEAR: the single pre-registered run (research/prereg/round8_bear_markets_oos.md, committed before this
script existed). Does "B1 / core / growth cut crash losses" hold in every distinct bear market outside DEV and
the holdout? Frozen specs, 10 bps, every panel clipped at 2015-12-31. Rows are logged only at the end (`--log`).

  PYTHONPATH=src:scripts .venv/bin/python scripts/bear_markets_oos.py [--log] [--out results.json]

Sources: B1 on the Ken French daily market 1926-07 → 2015 (cash = French daily RF chained onto DTB3 before
1954); core / growth on the 1960–1992 monthly deep-history proxy (episodes peaking before 1993-01-29) and the
daily longhist panel from 1993-01-29; B1 / core / growth on 9 country ETFs 2000-01-03 → 2015-12-31.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from robustness_gates import clean, deep_history
from round3_trials import evaluate
from round7_growth import Spec, growth_data, lever_monthly

from alpha_bot.backtest.bear_episodes import Episode, corrections, date_episodes, episode_metrics, equity_exposure
from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import _metrics_row, log_trial, trial_stats
from alpha_bot.data import deephist as dh
from alpha_bot.data.levered import FUNDS, fund_map
from alpha_bot.data.longhist import CASH, COUNTRY_ETFS, COUNTRY_SPARES, cash_index, country_panels
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.robustness import SymbolSwap, country_core
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import R3_1_FDM, CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth

END = pd.Timestamp("2015-12-31")
BPS = 10.0
US_DAILY_START = PRE_DEV[0]                     # 1993-01-29: core / growth daily panel
INTL_START = pd.Timestamp("2000-01-03")
COUNTRIES = [*COUNTRY_ETFS, *COUNTRY_SPARES]
EXCLUDED = ((pd.Timestamp("2000-01-01"), pd.Timestamp("2002-12-31")),
            (pd.Timestamp("2007-01-01"), pd.Timestamp("2009-12-31")))
BAR_RATIO, BAR_SHARE = 0.70, 0.75


def in_excluded(peak: str) -> bool:
    p = pd.Timestamp(peak)
    return any(a <= p <= b for a, b in EXCLUDED)


# ===================================================================== data
def french_market_and_cash() -> tuple[pd.Series, pd.Series]:
    """French daily market total return (decimal) and a daily cash index: French RF chained onto DTB3."""
    d = dh.load_deep_history(END)
    c = dh._Cache(None, None, None)
    fd = dh.parse_french_daily(c.get(f"french_{dh.FRENCH_DAILY}", lambda x: x.french(dh.FRENCH_DAILY))) / 100.0
    fd = fd[fd.index <= END]
    dtb3 = cash_index(c.get(f"fred_{dh.CASH_SERIES}", lambda x: x.fred(dh.CASH_SERIES)), END)["close"]
    t0 = dtb3.index[0]
    rf = (1 + fd["RF"].loc[: t0 - pd.Timedelta(days=1)].fillna(0)).cumprod()
    rf = rf * float(dtb3.iloc[0]) / float(rf.iloc[-1])         # chain: last pre-DTB3 level = DTB3's first level
    cash = pd.concat([rf, dtb3]).rename(CASH)
    return d["daily_equity"].loc[:END], cash[~cash.index.duplicated(keep="last")]


def level(r: pd.Series) -> pd.Series:
    return (1 + r.fillna(0)).cumprod()


def monthly_curve(r: pd.Series) -> pd.Series:
    """Month-end equity curve from monthly returns, with a 1.0 at the month-end before the first return."""
    r = r.dropna()
    eq = (1 + r).cumprod()
    first = (r.index[0] - pd.offsets.MonthEnd(1))
    return pd.concat([pd.Series([1.0], index=[first]), eq])


def to_monthly(ep: Episode, idx: pd.DatetimeIndex) -> Episode | None:
    p = idx[idx <= ep.peak]
    t = idx[idx >= ep.trough]
    if not len(p) or not len(t):
        return None
    return Episode(p[-1], t[0], ep.depth, ep.open)


# ===================================================================== per-book episode tables
def measure(eq, mkt, eps, *, horizon, exposure=None, source="") -> list[dict]:
    rows = []
    for e in eps:
        if e.peak < eq.dropna().index[0] or e.peak < mkt.dropna().index[0]:
            continue
        m = episode_metrics(eq, mkt, e, horizon=horizon, exposure=exposure, cap=END)
        rows.append({"source": source, **m})
    return rows


def run_us(log_runs: list) -> dict:
    ret, cash = french_market_and_cash()
    mkt_level = level(ret)
    us_bears, us_corr = date_episodes(mkt_level, 0.20), corrections(mkt_level)
    # ---- B1 on the French daily market, all US episodes
    panels = dh.equity_panels(ret, cash, end=END)
    panels.meta = {**panels.meta, "calendar": panels.index}
    b1 = evaluate(SpyVolTarget(cash_symbol=CASH), panels, panels.index[0], END, BPS)
    log_runs.append((b1, "robustness", "R8-BEAR B1 on Ken French daily market 1926-2015 (cash: French RF→DTB3)",
                     "ken_french_daily+french_rf/fred_dtb3"))
    expo_b1 = equity_exposure(b1["res"].weights, {"SPY": 1.0})
    out = {"episodes_us": [e.__dict__ | {"label": e.label} for e in us_bears],
           "corrections_us": [e.__dict__ | {"label": e.label} for e in us_corr]}
    books: dict[str, dict] = {"B1": {}, "core": {}, "growth": {}}
    books["B1"]["us_bears"] = measure(b1["eq"], b1["beq"], us_bears, horizon=252, exposure=expo_b1,
                                      source="french_daily")
    books["B1"]["us_corr"] = measure(b1["eq"], b1["beq"], us_corr, horizon=252, exposure=expo_b1,
                                     source="french_daily")
    # ---- core / growth monthly proxy (episodes peaking before 1993-01-29)
    dhres = deep_history(R3_1_FDM)
    M = dh.load_deep_history("1992-12-31")["monthly"]
    core_m = dhres["_series"]["Core proxy (B1 + R3-1 daily, trend monthly, allocator)"].dropna()
    growth_m, _ = lever_monthly(core_m, M["CASH"])
    mkt_m = monthly_curve(M["EQUITY"].loc[core_m.index[0]:"1992-12-31"])
    curves_m = {"core": monthly_curve(core_m), "growth": monthly_curve(growth_m.dropna())}
    early_b = [x for e in us_bears if e.peak < US_DAILY_START and (x := to_monthly(e, mkt_m.index))]
    early_c = [x for e in us_corr if e.peak < US_DAILY_START and (x := to_monthly(e, mkt_m.index))]
    for k, eq in curves_m.items():
        books[k]["us_bears"] = measure(eq, mkt_m, early_b, horizon=12, source="monthly_proxy")
        books[k]["us_corr"] = measure(eq, mkt_m, early_c, horizon=12, source="monthly_proxy")
        r = eq.pct_change().dropna()
        rb = mkt_m.pct_change().reindex(r.index)
        log_runs.append(({"monthly": True, "name": f"bear_oos|{k}_monthly_proxy", "ret": r, "bench": rb},
                         "robustness", f"R8-BEAR {k} monthly deep-history proxy {r.index[0].date()}-1992 (report)",
                         "deephist core proxy (french+dgs10+gold+dtb3), monthly"))
    # ---- core / growth daily 1993-01-29 → 2015
    data, _ = growth_data(END)
    g = Spec(CoreGrowth(), data, END).run(US_DAILY_START, BPS)
    c = Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), END).run(US_DAILY_START, BPS)
    log_runs.append((g, "rerun", "R8-BEAR growth US daily 1993-2015 @10 bps (identical to R7-1 PRE_DEV center)",
                     "longhist_yahoo_extend+CASH(DTB3)+levered ETFs (actual from inception, synthetic before)"))
    log_runs.append((c, "rerun", "R8-BEAR core US daily 1993-2015 @10 bps (identical to R7-1 core comparator)",
                     "longhist_yahoo_extend+CASH(DTB3)+levered ETFs (actual from inception, synthetic before)"))
    mult = {"SPY": 1.0, "EFA": 1.0, **{f.symbol: float(f.multiple) for u, f in FUNDS.items() if u in ("SPY", "EFA")}}
    late_b = [e for e in us_bears if e.peak >= US_DAILY_START]
    late_c = [e for e in us_corr if e.peak >= US_DAILY_START]
    for k, run in (("core", c), ("growth", g)):
        ex = equity_exposure(run["res"].weights, mult)
        books[k]["us_bears"] += measure(run["eq"], run["beq"], late_b, horizon=252, exposure=ex, source="daily_1993")
        books[k]["us_corr"] += measure(run["eq"], run["beq"], late_c, horizon=252, exposure=ex, source="daily_1993")
    out["books"] = books
    return out


def run_intl(log_runs: list) -> dict:
    books: dict[str, dict] = {"B1": {"intl_bears": [], "intl_corr": []}, "core": {"intl_bears": [], "intl_corr": []},
                              "growth": {"intl_bears": [], "intl_corr": []}}
    eps_all = {}
    for cc in COUNTRIES:
        uni = f"longhist_yahoo_{cc}+trend_assets+CASH(DTB3)"
        p = country_panels(cc, list(TREND_ASSETS) + [CASH], end=END, extend=True)
        p.meta = {**p.meta, "calendar": p.index}
        core = evaluate(country_core(R3_1_FDM, cc), p, INTL_START, END, BPS)
        b1 = evaluate(SymbolSwap(SpyVolTarget(cash_symbol=CASH), cc), p.select([cc, CASH]), INTL_START, END, BPS)
        data, funds = growth_data(END, country=cc)
        gr = Spec(CoreGrowth(core=country_core(R3_1_FDM, cc), funds=fund_map(funds)), data, END).run(INTL_START, BPS)
        mkt = core["beq"]
        bears, corr = date_episodes(mkt, 0.20), corrections(mkt)
        eps_all[cc] = {"bears": [e.label + (" (open)" if e.open else "") for e in bears],
                       "corrections": [e.label for e in corr]}
        mult = {cc: 1.0, "SPY": 1.0, "EFA": 1.0, f"{cc}_2X": 2.0,
                **{f.symbol: float(f.multiple) for u, f in FUNDS.items() if u in ("SPY", "EFA")}}
        for k, run in (("B1", b1), ("core", core), ("growth", gr)):
            ex = equity_exposure(run["res"].weights, mult)
            for e_list, key in ((bears, "intl_bears"), (corr, "intl_corr")):
                for row in measure(run["eq"], run["beq"], e_list, horizon=252, exposure=ex, source=cc):
                    books[k][key].append(row)
            log_runs.append((run, "robustness", f"R8-BEAR {k} international {cc} 2000-2015 @10 bps; bench = {cc} B&H",
                             uni if k != "growth" else uni + "+levered ETFs"))
    return {"books": books, "episodes_intl": eps_all}


# ===================================================================== bars
def share(rows, bar=BAR_RATIO) -> tuple[float, int, int]:
    r = [x["dd_ratio"] for x in rows if x["dd_ratio"] is not None and math.isfinite(x["dd_ratio"])]
    k = sum(v <= bar for v in r)
    return (k / len(r) if r else float("nan")), k, len(r)


def q(vals, p):
    v = [x for x in vals if x is not None and math.isfinite(x)]
    return float(np.quantile(v, p)) if v else None


def judge(book: str, b: dict) -> dict:
    us, intl = b["us_bears"], b["intl_bears"]
    us_x = [x for x in us if not in_excluded(x["peak"])]
    intl_x = [x for x in intl if not in_excluded(x["peak"])]
    res = {}
    for name, rows in (("P1", us), ("P2", us_x), ("P3", intl), ("P4", intl_x)):
        s, k, n = share(rows)
        ok = None if (name == "P4" and n < 3) else bool(n > 0 and s >= BAR_SHARE)
        res[name] = {"share": s, "hits": k, "n": n, "pass": ok}
    if book == "growth":
        for name, rows in (("G_us", us), ("G_intl", intl)):
            s, k, n = share(rows, 1.0)
            res[name] = {"share": s, "hits": k, "n": n, "pass": bool(n > 0 and s >= BAR_SHARE)}
    p = {k: v["pass"] for k, v in res.items()}
    if p["P1"] and p["P2"] and p["P3"] and p["P4"] in (True, None):
        verdict = "A (stands out of sample)"
    elif p["P1"] and p["P3"]:
        verdict = "B (cuts losses mainly in slow bears)"
    else:
        verdict = "C (crash claim fails)"
    allb = us + intl
    corr = b["us_corr"] + b["intl_corr"]
    fa = [x for x in corr if x["lag"] is not None]
    lags = [x["lag"] for x in allb if x["lag"] is not None]
    res["verdict"] = verdict
    res["report"] = {
        "n_bears": len(allb), "n_worse_than_market": sum(1 for x in allb if x["dd_ratio"] > 1.0),
        "dd_ratio_median": q([x["dd_ratio"] for x in allb], 0.5), "dd_ratio_p75": q([x["dd_ratio"] for x in allb], .75),
        "dd_ratio_p90": q([x["dd_ratio"] for x in allb], 0.9),
        "dd_ratio_median_us": q([x["dd_ratio"] for x in us], 0.5),
        "dd_ratio_median_us_ex_2000_2008": q([x["dd_ratio"] for x in us_x], 0.5),
        "dd_ratio_median_intl": q([x["dd_ratio"] for x in intl], 0.5),
        "dd_ratio_median_intl_ex": q([x["dd_ratio"] for x in intl_x], 0.5),
        "lag_median": q(lags, 0.5), "lag_p90": q(lags, 0.9),
        "n_daily_bears": sum(1 for x in allb if x["source"] != "monthly_proxy"),
        "n_never_derisked": sum(1 for x in allb if x["source"] != "monthly_proxy" and x["lag"] is None),
        "recovery_participation_median": q([x["recovery_participation"] for x in allb], 0.5),
        "n_corrections": len(corr), "n_false_alarms": len(fa),
        "false_alarm_rel_return_median": q([x["rel_return_peak_to_recovery"] for x in fa], 0.5),
        "corrections_rel_return_median": q([x["rel_return_peak_to_recovery"] for x in corr], 0.5),
        "corrections_dd_ratio_median": q([x["dd_ratio"] for x in corr], 0.5)}
    return res


# ===================================================================== logging
def log_all(log_runs: list) -> int:
    n = 0
    for run, kind, note, uni in log_runs:
        if isinstance(run, dict) and run.get("monthly"):
            r, rb = run["ret"], run["bench"]
            eq, beq = (1 + r).cumprod(), (1 + rb.fillna(0)).cumprod()
            dd = float((eq / eq.cummax() - 1).min())
            sd = r.std()
            log_trial({"strategy": run["name"], "params": {"bps": BPS, "fdm": R3_1_FDM}, "kind": kind,
                       "period_start": str(r.index[0].date()), "period_end": str(r.index[-1].date()),
                       "n_obs": len(r), "sharpe": round(float(r.mean() / sd * math.sqrt(12)), 4),
                       "cagr": round(float(eq.iloc[-1] ** (12 / len(r)) - 1), 5),
                       "total_return": round(float(eq.iloc[-1] - 1), 5),
                       "volatility": round(float(sd * math.sqrt(12)), 5),
                       "max_drawdown": round(dd, 5),
                       "bench_sharpe": round(float(rb.mean() / rb.std() * math.sqrt(12)), 4),
                       "bench_cagr": round(float(beq.iloc[-1] ** (12 / len(rb)) - 1), 5),
                       "slippage_bps": BPS, "universe": uni, "notes": note},
                      returns=pd.DataFrame({"ret": r, "bench": rb}))
        else:
            st = run["strategy"]
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   BPS, uni, note),
                      returns=pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna())
        n += 1
    return n


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default="reports/robustness/bear_markets_oos.json")
    a = ap.parse_args(argv)
    log_runs: list = []
    us = run_us(log_runs)
    intl = run_intl(log_runs)
    books = {k: {**us["books"][k], **intl["books"][k]} for k in ("B1", "core", "growth")}
    verdicts = {k: judge(k, v) for k, v in books.items()}
    out = {"prereg": "research/prereg/round8_bear_markets_oos.md", "bps": BPS, "end": str(END.date()),
           "episodes_us": us["episodes_us"], "corrections_us": us["corrections_us"],
           "episodes_intl": intl["episodes_intl"], "verdicts": verdicts, "books": books}
    for k, v in verdicts.items():
        print(k, v["verdict"], json.dumps(clean({kk: vv for kk, vv in v.items() if kk != "verdict"}), default=str))
    if a.log:
        print("logged", log_all(log_runs), "rows")
    print("registry trial_stats():", trial_stats())
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(clean(out), indent=1, default=str))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
