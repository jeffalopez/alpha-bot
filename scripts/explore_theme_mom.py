"""TM-1: run the pre-registered theme-momentum exploration ONCE (research/prereg/explore_theme_mom.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_theme_mom.py [--out PATH] [--dry]

Specs: TM-A `industry_mom_top500` (FF-49 industry momentum, point-in-time SIC) and TM-B
`mom12_1_volscaled_top500` (top-decile 12-1 momentum, vol-scaled, rest in T-bills), on the point-in-time top-500 v2
universe (−30% delisting haircut), common window from the close of 2017-01-31 → 2022-12-30, SPY on the same dates.
Order: (1) IC screens; (2) 13 family configs at 5 bps; (3) stress (10/20 bps, per-name spread model); (4) SPA, PBO,
summaries; (5) theme diagnostics; (6) PRE_DEV analogues on Ken French data clipped at 2015-12-31. Rows are logged
only at the end (24). `--dry` prints coverage/eligibility only (no return statistics, nothing logged).
Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.backtest import costs as C
from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.academic import parse_french_csv
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import deephist, geo, longhist
from alpha_bot.data import filing_text as ft
from alpha_bot.data.universe import load_universe
from alpha_bot.strategies.explore_theme_mom import (
    IndustryMomentumTop500,
    VolScaledMomentumTop500,
    industry_panel,
)
from alpha_bot.strategies.library import month_end_decisions

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = CACHE / "explore" / "theme_mom_results.pkl"
START = pd.Timestamp("2017-01-31")
PRE_END = pd.Timestamp("2015-12-31")
PRE_START = pd.Timestamp("1990-01-01")
NW_LAGS = 3
CASH = "CASH"
TECH = ("Chips", "Hardw", "Softw")

A_BASE = {"lookback": 126, "top_k": 6}
A_CFG = {"TA-base": A_BASE, "TA-L95": {**A_BASE, "lookback": 95}, "TA-L158": {**A_BASE, "lookback": 158},
         "TA-K5": {**A_BASE, "top_k": 5}, "TA-K8": {**A_BASE, "top_k": 8}}
B_BASE = {"top_n": 50, "target_vol": 0.20, "vol_window": 126}
B_CFG = {"TB-base": B_BASE, "TB-N38": {**B_BASE, "top_n": 38}, "TB-N63": {**B_BASE, "top_n": 63},
         "TB-T15": {**B_BASE, "target_vol": 0.15}, "TB-T25": {**B_BASE, "target_vol": 0.25},
         "TB-W95": {**B_BASE, "vol_window": 95}, "TB-W158": {**B_BASE, "vol_window": 158}}
REF = {"TB-unscaled": {**B_BASE, "target_vol": None}}
NOTES = "TM-1 pre-registered exploration (research/prereg/explore_theme_mom.md); common window from 2017-01-31"


# ------------------------------------------------------------------ data
def add_cash(panels: Panels) -> Panels:
    cash = longhist.load_long_history([CASH], end=R.DEV[1])[CASH]
    lvl = cash["close"].reindex(panels.index.union(cash.index)).ffill().reindex(panels.index)
    f = {}
    for k in ("open", "high", "low", "close"):
        f[k] = getattr(panels, k).assign(**{CASH: lvl})
    f["volume"] = panels.volume.assign(**{CASH: 0.0})
    uni = panels.universe.assign(**{CASH: False}) if panels.universe is not None else None
    return Panels(**f, universe=uni, benchmark=panels.benchmark, meta=dict(panels.meta))


def load():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    if CASH in panels.symbols:
        raise RuntimeError("universe already has a CASH column")
    panels = add_cash(panels)
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30+dq1+CASH(DTB3)"
    return panels, uni, delist


def cik_chains(symbols: list[str]) -> tuple[dict[str, list[int]], dict[str, int | None]]:
    """ticker → CIK chain (geo map first, then the stock-input maps) and ticker → current EDGAR SIC."""
    a = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")["meta"]
    b = pd.read_pickle(CACHE / "explore" / "smallmid" / "inputs.pkl")["meta"]
    cm = pd.concat([b["cik_map"], a["cik_map"]])
    cm = cm[~cm.index.duplicated(keep="last")]
    sic = {**b["sic"], **a["sic"]}
    gmap = geo.load_geo_cik_map()
    chains: dict[str, list[int]] = {}
    for s in symbols:
        ch = [int(k) for k in gmap.get(s, [])]
        if s in cm.index and pd.notna(cm.loc[s, "cik"]) and int(cm.loc[s, "cik"]) not in ch:
            ch.append(int(cm.loc[s, "cik"]))
        if ch:
            chains[s] = ch
    cur = {}
    for s in symbols:
        v = None
        for k in chains.get(s, []):
            if sic.get(k) is not None:
                v = sic[k]
                break
        cur[s] = v
    return chains, cur


def build_industry(panels: Panels) -> tuple[pd.DataFrame, dict]:
    syms = [s for s in panels.symbols if s != CASH]
    dec = month_end_decisions(panels)
    chains, cur = cik_chains(syms)
    hq = geo.load_hq()
    if (pd.to_datetime(hq["acceptance"]) >= pd.Timestamp("2023-01-01")).any():
        raise R.HoldoutViolation("10-K header table contains 2023+ filings")
    pit = ft.lazy_prices_panel(dec, syms, scores=hq[["cik", "accession", "filing_date", "acceptance", "sic"]],
                               cik_map=chains)
    ind, stats = industry_panel(dec, syms, pit_sic=pit, current_sic=cur)
    el = panels.universe.reindex(dec).reindex(columns=syms).fillna(False).astype(bool)
    stats["member_cells_known_share"] = float((ind.notna() & el).to_numpy().sum() / max(el.to_numpy().sum(), 1))
    return ind, stats


# ------------------------------------------------------------------ helpers
def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def psr_excess(f: pd.DataFrame) -> float:
    d = f["ret"] - f["bench"]
    return R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), *R.return_moments(d))


def ic_screen(strategy, panels: Panels, fund) -> tuple[pd.Series, float, bool, V.ICResult]:
    sc = strategy.scores(panels, fund).loc[START:]
    ic = V.cross_sectional_ic(sc, panels.open, universe=panels.universe, lags=(1,), horizon=1)
    s1 = ic.summary.loc[1]
    t_nw = V.newey_west_t(ic.ic[1].dropna(), NW_LAGS)
    return s1, t_nw, bool(s1["mean_ic"] > 0 and s1["t_stat"] >= 2 and t_nw >= 2), ic


def attribution(run: R.DevRun, panels: Panels, ind: pd.DataFrame) -> dict:
    """Arithmetic, pre-cost: Σ w_{t−1} r_t by industry group / Σ over all names (close-to-close)."""
    w = run.result.weights.drop(columns=[CASH], errors="ignore")
    r = panels.close[w.columns].pct_change(fill_method=None).reindex(w.index).fillna(0.0)
    contrib = (w.shift(1).fillna(0.0) * r)
    lab = ind.reindex(columns=w.columns).reindex(w.index.union(ind.index)).ffill().reindex(w.index)
    tot = float(contrib.to_numpy().sum())
    is_tech = lab.isin(TECH).to_numpy()
    is_chip = (lab == "Chips").to_numpy()
    wt = w.to_numpy()
    out = {"gross_sum": tot, "tech_contrib": float(contrib.to_numpy()[is_tech].sum()),
           "chips_contrib": float(contrib.to_numpy()[is_chip].sum())}
    out["tech_share"] = out["tech_contrib"] / tot if tot else math.nan
    out["chips_share"] = out["chips_contrib"] / tot if tot else math.nan
    tw = pd.Series((wt * is_tech).sum(axis=1), index=w.index)
    cw = pd.Series((wt * is_chip).sum(axis=1), index=w.index)
    out["tech_weight_by_year"] = tw.groupby(tw.index.year).mean().round(3).to_dict()
    out["chips_weight_by_year"] = cw.groupby(cw.index.year).mean().round(3).to_dict()
    out["tech_weight_avg"], out["chips_weight_avg"] = float(tw.mean()), float(cw.mean())
    return out, cw


def chip_leadership_months(panels: Panels, ind: pd.DataFrame) -> pd.DatetimeIndex:
    """Decision dates when the Chips industry ranked top 3 of FF-49 by 6-1 month score (TM-A base scoring)."""
    from alpha_bot.strategies.explore_theme_mom import industry_scores
    dec = month_end_decisions(panels)
    sc, _ = industry_scores(panels, ind, 126, 21, 3, dec)
    rk = sc.rank(axis=1, ascending=False)
    return rk.index[(rk.get("Chips", pd.Series(np.nan, index=rk.index)) <= 3).to_numpy()]


# ------------------------------------------------------------------ PRE_DEV (French, ≤ 2015)
def french(name: str) -> str:
    c = deephist._Cache(CACHE / "deephist", deephist.Downloader(), print)
    return c.get(f"french_{name}", lambda d: d.french(name))


def predev() -> dict:
    ff = parse_french_csv(french("F-F_Research_Data_Factors"), 0) / 100.0
    mkt = (ff["Mkt-RF"] + ff["RF"]).loc[:PRE_END]
    rf = ff["RF"].loc[:PRE_END]
    ind = parse_french_csv(french("49_Industry_Portfolios"), 0).loc[:PRE_END] / 100.0
    # TM-A analogue: score at end of month t = Π(1+r) over months t−5..t−1 − 1; hold top 6 in month t+1
    score = (1 + ind).shift(1).rolling(5, min_periods=5).apply(np.prod, raw=True) - 1
    hold = score.rank(axis=1, ascending=False) <= 6
    w = hold.astype(float).div(hold.sum(axis=1).where(hold.sum(axis=1) > 0), axis=0).fillna(0.0)
    gross = (w.shift(1) * ind).sum(axis=1, min_count=1)
    turn = (w - w.shift(1)).abs().sum(axis=1).shift(1)   # traded at the start of each holding month
    ta = (gross - 10e-4 * turn).loc[PRE_START:PRE_END].dropna()
    # TM-B analogue on the daily top momentum decile
    dd = deephist.parse_french_daily(french("10_Portfolios_Prior_12_2_Daily")) / 100.0
    hi = dd[dd.columns[-1]].loc[:PRE_END]
    ffd = deephist.parse_french_daily(french("F-F_Research_Data_Factors_daily")) / 100.0
    rfd = ffd["RF"].reindex(hi.index).fillna(0.0)
    vol = hi.rolling(126, min_periods=101).std() * math.sqrt(252)
    me = hi.groupby(hi.index.to_period("M")).apply(lambda s: s.index[-1])
    e_me = (0.20 / vol.reindex(me.values)).clip(upper=1.0)
    e = e_me.reindex(hi.index.union(e_me.index)).ffill().shift(1).reindex(hi.index)
    dly = e * hi + (1 - e) * rfd
    cost = (e.diff().abs().fillna(0.0) * 10e-4)
    dly = (dly - cost).loc[PRE_START:PRE_END].dropna()
    tb = (1 + dly).groupby(dly.index.to_period("M")).prod() - 1
    tb.index = tb.index.to_timestamp("M")
    tb_raw = (1 + hi.loc[PRE_START:PRE_END]).groupby(hi.loc[PRE_START:PRE_END].index.to_period("M")).prod() - 1
    tb_raw.index = tb_raw.index.to_timestamp("M")
    out = {}
    for k, s in {"TA-predev": ta, "TB-predev": tb, "TB-unscaled-predev": tb_raw}.items():
        s = s.loc[PRE_START:PRE_END]
        s.index = s.index.to_period("M").to_timestamp("M")
        m = mkt.copy()
        m.index = m.index.to_period("M").to_timestamp("M")
        x = (s - m.reindex(s.index)).dropna()
        subs = {lab: x.loc[a:b] for lab, (a, b) in {"1990-98": ("1990", "1998"), "1999-2007": ("1999", "2007"),
                                                     "2008-15": ("2008", "2015")}.items()}
        t = float(x.mean() / x.std() * math.sqrt(len(x)))
        r_ = rf.copy()
        r_.index = r_.index.to_period("M").to_timestamp("M")
        xs = s - r_.reindex(s.index)
        out[k] = {"start": str(x.index[0].date()), "end": str(x.index[-1].date()), "n_months": len(x),
                  "ann_excess_vs_mkt": float(x.mean() * 12), "t": t,
                  "sub_ann_excess": {lab: float(v.mean() * 12) for lab, v in subs.items()},
                  "sharpe_xtbill": float(xs.mean() / xs.std() * math.sqrt(12)),
                  "mkt_sharpe_xtbill": float((m.reindex(s.index) - r_.reindex(s.index)).mean()
                                             / (m.reindex(s.index) - r_.reindex(s.index)).std() * math.sqrt(12)),
                  "cagr": float((1 + s).prod() ** (12 / len(s)) - 1),
                  "mkt_cagr": float((1 + m.reindex(s.index)).prod() ** (12 / len(s)) - 1),
                  "max_dd": float(((1 + s).cumprod() / (1 + s).cumprod().cummax() - 1).min()),
                  "mkt_max_dd": float(((1 + m.reindex(s.index)).cumprod()
                                       / (1 + m.reindex(s.index)).cumprod().cummax() - 1).min())}
        out[k]["pass"] = bool(out[k]["ann_excess_vs_mkt"] > 0 and t >= 2
                              and sum(v > 0 for v in out[k]["sub_ann_excess"].values()) >= 2)
        out[k]["series"] = s
    return out


# ------------------------------------------------------------------ main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    panels, uni, delist = load()
    ind, ind_stats = build_industry(panels)
    fund = {"industry": ind}
    print(f"universe {uni}: {panels.index[0].date()} → {panels.index[-1].date()}, {len(panels.symbols)} cols; "
          f"haircut on {int((delist['reason'] != '').sum())}\nindustry coverage: {ind_stats}")
    if a.dry:
        sa = IndustryMomentumTop500(**A_BASE).scores(panels, fund).loc[START:]
        sb = VolScaledMomentumTop500(**B_BASE).scores(panels).loc[START:]
        print(f"TM-A names with an industry score at {START.date()}: {int(sa.iloc[0].notna().sum())}; "
              f"TM-B names with a score: {int(sb.loc[START].notna().sum())}")
        print("dry run: no return statistics computed, nothing logged")
        return
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(panels)[0], "")
    notes = f"{NOTES} {bench_tag}".strip()

    # (1) IC screens
    ics = {}
    for spec, strat in (("TM-A", IndustryMomentumTop500(**A_BASE)), ("TM-B", VolScaledMomentumTop500(**B_BASE))):
        s1, t_nw, ok, ic = ic_screen(strat, panels, fund)
        ics[spec] = {"strategy": strat, "s1": s1, "t_nw": t_nw, "pass": ok, "by_year": ic.by_year,
                     "first": str(ic.ic.dropna().index[0].date()), "last": str(ic.ic.dropna().index[-1].date())}
        print(f"\n== IC {spec}\n{ic.summary.to_string()}\nNW t {t_nw:+.3f} → {'PASS' if ok else 'FAIL'}")

    # (2)(3) runs
    def make(k, p):
        return IndustryMomentumTop500(**p) if k.startswith("TA") else VolScaledMomentumTop500(**p)

    family = {**A_CFG, **B_CFG, **REF}
    runs: dict[tuple[str, str], R.DevRun] = {}
    for k, p in family.items():
        runs[(k, "5")] = R.run_dev(make(k, p), panels, fundamentals=fund, start=START, slippage_bps=5.0, log=False,
                                   universe=uni)
        print(f"ran {k} @5", flush=True)
    spread = C.range_cost_bps(panels.high, panels.low, panels.close, k=0.10, window=21, floor_bps=5.0)
    spread = spread.fillna(5.0).clip(lower=5.0)
    for k in ("TA-base", "TB-base"):
        for bps in (10.0, 20.0):
            runs[(k, f"{bps:g}")] = R.run_dev(make(k, family[k]), panels, fundamentals=fund, start=START,
                                             slippage_bps=bps, log=False, universe=uni)
        runs[(k, "spread")] = R.run_dev(make(k, family[k]), panels, fundamentals=fund, start=START,
                                        slippage_bps=5.0, log=False, universe=uni, slippage_panel=spread)
    rows = {}
    for (k, c), r in runs.items():
        f = frame(r)
        rows[f"{k}@{c}"] = {
            "sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "sharpe_rf0": r.metrics.sharpe, "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr,
            "max_dd": r.metrics.max_drawdown, "spy_dd": r.bench_metrics.max_drawdown, "vol": r.metrics.volatility,
            "beta": r.metrics.beta, "turnover": r.result.annual_turnover, "psr_excess_spy": psr_excess(f),
            "ann_excess_vs_spy": float((f["ret"] - f["bench"]).mean() * 252),
            "cash_avg": float(r.result.weights[CASH].mean()) if CASH in r.result.weights else 0.0}
    tbl = pd.DataFrame(rows).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    w0 = runs[("TA-base", "5")].equity.index[0]
    print(f"window {w0.date()} → {runs[('TA-base', '5')].equity.index[-1].date()}")
    per_year = {k: R.per_year_metrics(runs[(k, "5")].equity, runs[(k, "5")].bench_equity)
                for k in ("TA-base", "TB-base", "TB-unscaled")}
    for k, v in per_year.items():
        print(f"\n== Per year {k}\n" + v.to_string(float_format=lambda x: f"{x:+.4f}"))

    # (4) SPA / PBO
    fam = {k: frame(runs[(k, "5")]) for k in family}
    rf = R.resolve_rf("auto", None, runs[("TA-base", "5")].returns.index)
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    spa_vm = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=rf), n_boot=5000, seed=0, mode="vol_matched_rf")
    pbo_a = V.pbo(pd.DataFrame({k: fam[k]["ret"] for k in A_CFG}))
    pbo_b = V.pbo(pd.DataFrame({k: fam[k]["ret"] for k in B_CFG}))
    print(f"\n== SPA (excess, K={len(fam)}): {spa}\n== SPA vol-matched (report only): {spa_vm}\n"
          f"== PBO A: {pbo_a}\n== PBO B: {pbo_b}")
    b1 = V.registry_returns(strategies=["spy_voltarget"], kinds=("dev", "rerun"))
    corr_b1 = {k: {h: float(runs[(k, "5")].returns.corr(v["ret"].reindex(runs[(k, "5")].returns.index)))
                   for h, v in b1.items()} for k in ("TA-base", "TB-base")}

    # (5) theme diagnostics
    lead = chip_leadership_months(panels, ind)
    lead_dev = lead[(lead >= START) & (lead <= R.DEV[1])]
    theme = {}
    for k in ("TA-base", "TB-base", "TB-unscaled"):
        att, cw = attribution(runs[(k, "5")], panels, ind)
        months = cw.groupby(cw.index.to_period("M")).mean()
        lead_p = pd.PeriodIndex([d.to_period("M") + 1 for d in lead_dev])   # held in the month after the decision
        att["chips_weight_in_lead_months"] = float(months.reindex(lead_p).mean())
        att["chips_weight_other_months"] = float(months.drop(lead_p, errors="ignore").mean())
        theme[k] = att
    # top-500 Chips share of the eligible universe, for scale
    el = panels.universe.drop(columns=[CASH]).reindex(ind.index).fillna(False).astype(bool)
    theme["universe_chips_name_share"] = float(((ind == "Chips") & el).to_numpy().sum() / el.to_numpy().sum())
    theme["universe_tech_name_share"] = float((ind.isin(TECH) & el).to_numpy().sum() / el.to_numpy().sum())
    theme["chip_lead_months"] = [str(d.date()) for d in lead_dev]
    print("\n== Theme diagnostics\n" + json.dumps(theme, indent=1, default=str))

    # (6) PRE_DEV
    pre = predev()
    print("\n== PRE_DEV (French)\n" + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "series"}
                                                  for k, v in pre.items()}, indent=1, default=str))

    # ---------------------------------------------------------------- log (24 rows), then verdict
    logged = {}
    for spec, d in ics.items():
        s1 = d["s1"]
        R.log_trial({"strategy": f"{d['strategy'].name}_ic", "params": {**d["strategy"].params, "entry": "next open"},
                     "kind": "exploration", "period_start": d["first"], "period_end": d["last"],
                     "n_obs": int(s1["months"]), "universe": uni,
                     "notes": (f"TM-1 pre-registered IC ({spec}); IC1 mean {s1['mean_ic']:+.4f} t {s1['t_stat']:+.2f} "
                               f"t_nw3 {d['t_nw']:+.2f}; bar → {'PASS' if d['pass'] else 'FAIL'}; no Sharpe")})
    for (k, c), r in runs.items():
        kind = "exploration" if c == "5" else "stress"
        bps = 5.0 if c == "5" else (float(c) if c != "spread" else round(R.average_cost_bps(r.result), 3))
        tag = f"[{k}{'' if c == '5' else ' @' + c}]"
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, bps, uni, f"{notes} {tag}" + (" reference: seen smoke-test spec, not evidence"
                                                                     if k == "TB-unscaled" else ""))
        logged[(k, c)] = R.log_trial(row, returns=frame(r))
    for k, v in pre.items():
        R.log_trial({"strategy": {"TA-predev": "industry_mom_ff49_french", "TB-predev": "mom_decile_volscaled_french",
                                  "TB-unscaled-predev": "mom_decile_french"}[k],
                     "params": {"window": "1990-01..2015-12", "cost_bps": 10, "source": "Ken French",
                                **({"top_k": 6, "formation": "t-5..t-1"} if k == "TA-predev" else
                                   {"target_vol": 0.20 if k == "TB-predev" else None, "vol_window": 126})},
                     "kind": "robustness_predev", "period_start": v["start"], "period_end": v["end"],
                     "n_obs": v["n_months"], "sharpe": round(v["sharpe_xtbill"], 4), "cagr": round(v["cagr"], 5),
                     "max_drawdown": round(v["max_dd"], 5), "bench_cagr": round(v["mkt_cagr"], 5),
                     "bench_sharpe": round(v["mkt_sharpe_xtbill"], 4), "slippage_bps": 10.0,
                     "universe": "Ken French portfolios (CRSP), monthly",
                     "notes": (f"TM-1 PRE_DEV report-only; sharpe cols are excess of T-bills, monthly; ann excess vs "
                               f"mkt {v['ann_excess_vs_mkt']:+.4f} t {v['t']:+.2f}; subs {v['sub_ann_excess']}; "
                               f"rule → {'PASS' if v['pass'] else 'FAIL'}")})
    n, var = R.trial_stats()
    verdict = {}
    for spec, base, cfg in (("TM-A", "TA-base", A_CFG), ("TM-B", "TB-base", B_CFG)):
        r = runs[(base, "5")]
        f = frame(r)
        s5 = V.summarize(logged[(base, "5")], returns=f["ret"], bench=f["bench"], turnover=r.result.annual_turnover,
                         cost_bps=10.0)
        b20 = runs[(base, "20")]
        pbo = pbo_a if spec == "TM-A" else pbo_b
        bars = {
            "ic_bar": ics[spec]["pass"],
            "psr_excess_ge_0.80": s5["psr_excess"] >= 0.80,
            "dsr_gt_0.95": s5["dsr_registry"] > 0.95,
            "spa_c_le_0.10": spa.p_spa_consistent <= 0.10,
            "speed_limit_excess": s5["speed_limit_excess"].passes,
            "bhy_excess_sharpe_gt_0": s5.get("sharpe_excess_hl_bhy", -1) > 0,
            "sharpe_xtbill_gt_spy_at_20": b20.metrics.sharpe_excess > b20.bench_metrics.sharpe_excess,
            "pbo_lt_0.5": pbo.pbo < 0.5,
            "plateau_neighbours_psr_ge_0.70": bool((tbl.loc[[f"{k}@5" for k in cfg if k != base],
                                                            "psr_excess_spy"] >= 0.70).all()),
            "sharpe_xtbill_ge_spy": r.metrics.sharpe_excess >= r.bench_metrics.sharpe_excess,
        }
        bars["PASS"] = all(bars.values())
        verdict[spec] = {"bars": bars, "summary": s5}
        print(f"\n== {spec} validation (N = {n})\n" + json.dumps(
            {k: (str(v) if not isinstance(v, (int, float, bool)) else v) for k, v in s5.items()}, indent=1,
            default=str) + "\n== Bars\n" + json.dumps(bars, indent=1, default=str))
    pd.to_pickle({"ics": {k: {kk: vv for kk, vv in v.items() if kk != "strategy"} for k, v in ics.items()},
                  "table": tbl, "per_year": per_year, "spa": spa, "spa_vm": spa_vm, "pbo_a": pbo_a, "pbo_b": pbo_b,
                  "verdict": verdict, "theme": theme, "predev": pre, "corr_b1": corr_b1, "registry_n": n,
                  "industry_stats": ind_stats,
                  "returns": {f"{k}@{c}": r.returns for (k, c), r in runs.items()}}, a.out)
    print(f"saved {a.out}; registry N {n}")


if __name__ == "__main__":
    main()
