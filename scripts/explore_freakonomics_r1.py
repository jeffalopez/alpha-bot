"""Freakonomics exploration round 1: build inputs, then run X1/X2/X3 ONCE on DEV.

Pre-registration: research/prereg/explore_freakonomics_r1.md (committed before any return was seen).

  PYTHONPATH=src .venv/bin/python scripts/explore_freakonomics_r1.py build        # inputs only, no returns
  PYTHONPATH=src .venv/bin/python scripts/explore_freakonomics_r1.py x1|x2|x3 [--dry]

`build` needs the 10-K text cache at TEXT_VERSION 6 (`python -m alpha_bot.data.filing_text fetch`
re-extracts Item 1 locally) and the 2012-2022 insider quarters. `--dry` checks the wiring on 2016
only, prints no statistics and logs nothing. The holdout is never touched: panels are clipped to DEV,
text/insider/XBRL inputs are ≤ 2022 by guard.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import replace
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import edgar
from alpha_bot.data import filing_text as ft
from alpha_bot.data import hype_text as ht
from alpha_bot.data import text_peers as tp
from alpha_bot.data.benchmark import with_total_return_benchmark
from alpha_bot.data.stock_inputs import insider_panel, shared_client
from alpha_bot.data.universe import load_universe
from alpha_bot.strategies.freakonomics import (
    OppInsiderCluster,
    QualityCoreHypeVeto,
    TextPeerLeadLag,
    active_filing,
    group_spread,
    hype_flags,
    opportunistic_trades,
)
from alpha_bot.strategies.library import QualityCore, month_end_decisions

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = CACHE / "explore" / "freak_r1"
INPUTS = CACHE / "stock_inputs_dev.pkl"
NW_LAGS = 3
HOLDOUT = pd.Timestamp("2023-01-01")


# ====================================================================== build (no returns)
def build(part: str = "all") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if part in ("all", "x1"):
        build_x1()
    if part in ("all", "x2"):
        build_x2()
    if part in ("all", "x3"):
        build_x3()


def build_x1() -> None:
    idx = pd.read_pickle(ft._out(ft.SHARED_EDGAR_CACHE, "filing_index.pkl"))
    meta = pd.read_pickle(INPUTS)["meta"]
    docs, tfs = tp.load_item1_docs(idx)
    X, vocab = tp.build_matrix(tfs)
    print(f"[x1] {len(docs)} Item 1 docs, vocab {len(vocab)}, nnz {X.nnz}")
    peers = tp.compute_peers(docs, X, meta["sic"])
    peers = peers.merge(idx[["accession", "filing_date", "acceptance"]], on="accession", how="left")
    pd.to_pickle(peers, OUT / tp.OUT_NAME)
    print(f"[x1] {peers['accession'].nunique()} focal docs with peers, {len(peers)} rows, mean cos "
          f"{peers['weight'].mean():.3f}")


def build_x2() -> None:
    idx = pd.read_pickle(ft._out(ft.SHARED_EDGAR_CACHE, "filing_index.pkl"))
    scores = ft.load_scores()
    hype = ht.build_hype_frame(idx, scores)
    pd.to_pickle(hype, OUT / ht.OUT_NAME)
    both = (hype["buzz_delta"].notna() & hype["inv_growth"].notna()).sum()
    print(f"[x2] {len(hype)} filings: buzz_delta {hype['buzz_delta'].notna().sum()}, "
          f"inv_growth {hype['inv_growth'].notna().sum()}, both {both}")


def build_x3() -> None:
    # X3 trades (2012+ so the 3-year routine look-back exists for every DEV-window trade)
    trades = edgar.load_insider_trades(start_year=2012, end_year=2022, client=shared_client())
    if (trades["filing_date"] >= HOLDOUT).any():
        raise ft.HoldoutViolation("insider trades contain 2023+ filings")
    p = trades[(trades["code"] == "P") & ~trades["plan_10b5_1"].astype(bool)]
    pd.to_pickle(p, OUT / "insider_p_2012_2022.pkl")
    print(f"[x3] {len(p)} non-plan P trades 2012-2022, routine {p['routine'].mean():.3%}")


# ====================================================================== shared
def load_panels(dry: bool):
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels, end=pd.Timestamp("2016-12-31") if dry else None)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    return panels, uni


def ic_stats(ic: V.ICResult) -> dict:
    x = ic.ic[1].dropna()
    s = ic.summary.loc[1]
    return {"mean_ic": float(s["mean_ic"]), "t": float(s["t_stat"]), "t_nw3": V.newey_west_t(x, NW_LAGS),
            "hit": float(s["hit_rate"]), "months": int(s["months"]),
            "by_year": {int(k): round(float(v), 4) for k, v in ic.by_year["mean_ic"].items()}}


def fmt_ic(name: str, s: dict) -> str:
    return (f"{name}: mean IC {s['mean_ic']:+.4f}, t {s['t']:+.2f}, t_NW(3) {s['t_nw3']:+.2f}, hit {s['hit']:.1%}, "
            f"months {s['months']}, by year {s['by_year']}")


def diff_psr(a: pd.Series, b: pd.Series) -> tuple[float, float]:
    d = (a - b.reindex(a.index)).dropna()
    sk, ku = R.return_moments(d)
    sr = R.sharpe_per_period(d)
    return R.probabilistic_sharpe(sr, len(d), sk, ku), sr * math.sqrt(R.TRADING_DAYS)


def run_costs(strat_factory, panels, fund, uni, label: str, note: str, base_kind: str = "exploration",
              stress_kind: str = "stress", tag: str = ""):
    runs = {}
    for slip in (5.0, 10.0, 20.0):
        kind = base_kind if slip == 5.0 else stress_kind
        r = R.run_dev(strat_factory(), panels, fundamentals=fund, slippage_bps=slip, max_weight=0.10, kind=kind,
                      universe=uni, notes=f"{note} {tag}".strip())
        runs[slip] = r
        print(f"{label} @{slip:g}bps: Sharpe {r.metrics.sharpe:.4f} CAGR {r.metrics.cagr:.3%} DD "
              f"{r.metrics.max_drawdown:.1%} turnover {r.result.annual_turnover:.2f} SPY Sharpe "
              f"{r.bench_metrics.sharpe:.3f} SPY CAGR {r.bench_metrics.cagr:.3%} "
              f"({r.equity.index[0].date()}→{r.equity.index[-1].date()})")
    return runs


def report_runs(runs: dict, strategy: str) -> dict:
    out = {}
    for slip, r in runs.items():
        bench = r.bench_equity.pct_change().reindex(r.returns.index)
        s = V.summarize(r.trial, returns=r.returns, bench=bench, turnover=r.result.annual_turnover, cost_bps=10.0)
        out[slip] = {"sharpe": r.metrics.sharpe, "cagr": r.metrics.cagr, "max_dd": r.metrics.max_drawdown,
                     "vol": r.metrics.volatility, "turnover": r.result.annual_turnover,
                     "spy_sharpe": r.bench_metrics.sharpe, "spy_cagr": r.bench_metrics.cagr,
                     "psr_excess": s.get("psr_excess"), "sharpe_excess": s.get("sharpe_excess"),
                     "dsr": s.get("dsr_registry"), "hl_bhy": s.get("sharpe_excess_hl_bhy"),
                     "speed_excess": s.get("speed_limit_excess"), "speed_abs": s.get("speed_limit")}
    r5 = runs[5.0]
    print(V.format_summary(r5.trial, returns=r5.returns, bench=r5.bench_equity.pct_change().reindex(r5.returns.index),
                           turnover=r5.result.annual_turnover, cost_bps=10.0))
    py = R.per_year_metrics(r5.equity, r5.bench_equity)
    print("Per year @5bps:\n" + py[["return", "bench_return", "excess"]].to_string(float_format=lambda v: f"{v:+.3f}"))
    out["per_year"] = py
    try:
        out["spa"] = V.spa_registry([strategy], kinds=("exploration",), mode="excess", n_boot=5000)
        print(f"SPA vs SPY over [{strategy}] (exploration rows @5bps):\n{out['spa']}")
    except ValueError as e:
        print(f"SPA: {e}")
    return out


def log_stat_row(strategy: str, params: dict, panels, uni: str, n_obs: int, notes: str) -> None:
    R.log_trial({"strategy": strategy, "params": params, "kind": "exploration",
                 "period_start": str(panels.index[0].date()), "period_end": str(panels.index[-1].date()),
                 "n_obs": n_obs, "universe": uni, "notes": notes})


def save(name: str, obj: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(obj, OUT / f"{name}_results.pkl")
    print(f"saved {OUT / f'{name}_results.pkl'}")


def common_fund():
    return {"cik_map": ft.load_cik_map(), "filings": pd.read_pickle(ft._out(ft.SHARED_EDGAR_CACHE, "filing_index.pkl"))}


# ====================================================================== X1
def run_x1(dry: bool) -> None:
    panels, uni = load_panels(dry)
    fund = {**common_fund(), "peers": pd.read_pickle(OUT / tp.OUT_NAME)}
    strat = TextPeerLeadLag()
    comp = strat.components(panels, fund)
    mem = panels.universe
    dec = comp["signal"].index
    cov = (comp["signal"].notna() & mem.reindex(dec)).sum(axis=1) / mem.reindex(dec).sum(axis=1)
    print(f"X1 coverage of month-end members: mean {cov.mean():.3f} (min {cov.iloc[1:].min():.3f})")
    if dry:
        print("dry run: wiring OK; no statistics, nothing logged")
        return
    ic = V.cross_sectional_ic(comp["signal"], panels.open, universe=mem, lags=(1,))
    ic_peer = V.cross_sectional_ic(comp["peer"], panels.open, universe=mem.reindex(dec) & comp["signal"].notna(),
                                   lags=(1,))
    ic_own = V.cross_sectional_ic(-comp["own"], panels.open, universe=mem.reindex(dec) & comp["signal"].notna(),
                                  lags=(1,))
    s, sp, so = ic_stats(ic), ic_stats(ic_peer), ic_stats(ic_own)
    for n, x in (("X1 signal", s), ("X1 peer term", sp), ("X1 -own return", so)):
        print(fmt_ic(n, x))
    pass_ic = bool(s["mean_ic"] > 0 and s["t_nw3"] >= 2.0)
    params = dict(strat.params)
    log_stat_row("text_peer_leadlag_ic", params, panels, uni, s["months"],
                 f"FR1-X1(a) prereg IC 1m: mean {s['mean_ic']:+.4f} t {s['t']:+.2f} t_nw3 {s['t_nw3']:+.2f} "
                 f"months {s['months']}; bar t_nw3>=2 → {'PASS' if pass_ic else 'FAIL'}; no Sharpe")
    log_stat_row("text_peer_leadlag_components_ic", params, panels, uni, sp["months"],
                 f"FR1-X1 descriptive: peer-term IC {sp['mean_ic']:+.4f} (t_nw3 {sp['t_nw3']:+.2f}); "
                 f"-own-return IC {so['mean_ic']:+.4f} (t_nw3 {so['t_nw3']:+.2f}); not a bar; no Sharpe")
    runs = run_costs(TextPeerLeadLag, panels, fund, uni, "X1", "FR1-X1(b) prereg: top-quintile text-peer lead-lag")
    rep = report_runs(runs, "text_peer_leadlag")
    r5, r10 = rep[5.0], rep[10.0]
    pass_port = bool((r5["psr_excess"] or 0) >= 0.80)
    pass_speed = bool(r10["speed_excess"] is not None and r10["speed_excess"].passes)
    verdict = {"pass_ic": pass_ic, "pass_psr": pass_port, "pass_speed": pass_speed,
               "pass_all": pass_ic and pass_port and pass_speed, "registry_n": R.trial_stats()[0]}
    print("X1 verdict " + json.dumps(verdict))
    save("x1", {"ic": s, "ic_peer": sp, "ic_own": so, "ic_series": ic.ic[1], "runs": rep, "verdict": verdict,
                "coverage": cov, "returns": {k: v.returns for k, v in runs.items()}})


# ====================================================================== X2
def run_x2(dry: bool) -> None:
    panels, uni = load_panels(dry)
    inputs = pd.read_pickle(INPUTS)
    hype = pd.read_pickle(OUT / ht.OUT_NAME)
    if (hype["acceptance"] >= HOLDOUT).any() or (hype["filing_date"] >= HOLDOUT).any():
        raise ft.HoldoutViolation("hype frame contains 2023+ filings")
    fund = {"signals": inputs["signals"], "hype": hype, "cik_map": ft.load_cik_map()}
    strat = QualityCoreHypeVeto()
    dec = month_end_decisions(panels)
    from alpha_bot.strategies.freakonomics import eligible_mask
    elig = eligible_mask(panels)
    flags = hype_flags(dec, panels.symbols, hype, fund["cik_map"], elig)
    act = active_filing(dec, panels.symbols, hype, fund["cik_map"], max_stale_days=365,
                        columns=("accession", "buzz_delta", "inv_growth"))
    base = act["buzz_delta"].astype(float).notna() & elig.reindex(dec)
    print(f"X2 flagged per month: mean {flags.sum(axis=1).mean():.1f} (min {flags.sum(axis=1).min()}, max "
          f"{flags.sum(axis=1).max()}); base (members with Δ) mean {base.sum(axis=1).mean():.0f}")
    if dry:
        print("dry run: wiring OK; no statistics, nothing logged")
        return
    gs = group_spread(flags, base, panels.open)
    sp = gs["spread"]
    st = {"mean_m": float(sp.mean()), "t": float(sp.mean() / sp.std(ddof=1) * math.sqrt(len(sp))),
          "t_nw3": V.newey_west_t(sp, NW_LAGS), "months": len(sp), "car12": float(sp.mean() * 12),
          "flagged_mean_m": float(gs["flagged"].mean()), "other_mean_m": float(gs["other"].mean()),
          "n_flagged_mean": float(gs["n_flagged"].mean()),
          "by_year": {int(k): round(float(v), 4) for k, v in sp.groupby(sp.index.year).mean().items()}}
    print("X2(a) calendar-time flagged − other: " + json.dumps({k: (round(v, 5) if isinstance(v, float) else v)
                                                                  for k, v in st.items()}))
    # descriptive event-level 12-month market-adjusted CAR
    ev = event_car(act["accession"], flags, base, panels)
    n_fl, n_ot = int(ev["flagged"].sum()), int((~ev["flagged"]).sum())
    print(f"X2 event-level 12m CAR (descriptive): flagged {ev['flagged_car'].mean():+.4f} (n {n_fl})"
          f" vs other {ev.loc[~ev['flagged'], 'car'].mean():+.4f} (n {n_ot})")
    pass_a = bool(st["mean_m"] < 0 and st["t_nw3"] <= -2.0)
    log_stat_row("hype_veto_car", dict(strat.params), panels, uni, st["months"],
                 f"FR1-X2(a) prereg calendar-time flagged-other monthly mean {st['mean_m']:+.4%} t {st['t']:+.2f} "
                 f"t_nw3 {st['t_nw3']:+.2f} (12m CAR {st['car12']:+.2%}); bar t_nw3<=-2 → "
                 f"{'PASS' if pass_a else 'FAIL'}; no Sharpe")
    runs_v = run_costs(QualityCoreHypeVeto, panels, fund, uni, "X2 veto", "FR1-X2(b) prereg: A1 minus hype flags")
    runs_a = run_costs(QualityCore, panels, fund, uni, "A1v2",
                       "FR1-X2(b) comparator: plain A1 on v2 (identical to R4-1)", base_kind="rerun",
                       stress_kind="rerun")
    res_b = {}
    for slip in (5.0, 10.0, 20.0):
        o, b = runs_v[slip], runs_a[slip]
        psr_d, sr_d = diff_psr(o.returns, b.returns)
        res_b[slip] = {"sharpe_veto": o.metrics.sharpe, "sharpe_a1": b.metrics.sharpe,
                       "d_sharpe": o.metrics.sharpe - b.metrics.sharpe, "psr_diff": psr_d, "sr_diff_ann": sr_d,
                       "cagr_veto": o.metrics.cagr, "cagr_a1": b.metrics.cagr, "dd_veto": o.metrics.max_drawdown,
                       "dd_a1": b.metrics.max_drawdown, "turn_veto": o.result.annual_turnover,
                       "turn_a1": b.result.annual_turnover, "spy_sharpe": o.bench_metrics.sharpe,
                       "corr": float(o.returns.corr(b.returns.reindex(o.returns.index)))}
    print("X2(b) veto vs A1\n" + pd.DataFrame(res_b).T.to_string(float_format=lambda v: f"{v:.4f}"))
    a1_held = QualityCore().decision_weights(panels, fund).gt(0)
    held = {"a1_names_flagged_per_month": float((a1_held & flags.reindex(a1_held.index).fillna(False)).sum(axis=1)
                                                .mean())}
    rep = report_runs(runs_v, "quality_core_hype_veto")
    py_a = R.per_year_metrics(runs_a[10.0].equity, runs_a[10.0].bench_equity)
    py_v = R.per_year_metrics(runs_v[10.0].equity, runs_v[10.0].bench_equity)
    print("Per year @10bps veto / A1 / SPY\n" + pd.DataFrame({"veto": py_v["return"], "A1": py_a["return"],
                                                             "SPY": py_v["bench_return"]}).to_string(
        float_format=lambda v: f"{v:+.3f}"))
    r10 = res_b[10.0]
    pass_b = bool(r10["d_sharpe"] >= 0.05 and r10["psr_diff"] >= 0.80)
    verdict = {"pass_a_car": pass_a, "pass_b_veto": pass_b, "pass_both": pass_a and pass_b,
               "registry_n": R.trial_stats()[0], "held_names": held}
    print("X2 verdict " + json.dumps(verdict, default=float))
    save("x2", {"car": st, "spread": gs, "events": ev, "veto": res_b, "runs": rep, "verdict": verdict,
                "per_year": {"veto": py_v, "A1": py_a}, "flags_per_month": flags.sum(axis=1),
                "returns": {**{f"veto@{k:g}": v.returns for k, v in runs_v.items()},
                            **{f"A1@{k:g}": v.returns for k, v in runs_a.items()}}})


def event_car(acc: pd.DataFrame, flags: pd.DataFrame, base: pd.DataFrame, panels) -> pd.DataFrame:
    """One row per (ticker, new 10-K) at its first decision with a Δ: 12-month market-adjusted
    buy-and-hold return from the next open, only when the window ends inside the panel (DEV)."""
    opens = panels.open
    idx = opens.index
    dec = acc.index
    pos = idx.get_indexer(dec) + 1
    spy = panels.benchmark["open"]
    rows = []
    new = acc.ne(acc.shift(1)) & acc.notna()
    for k in range(len(dec) - 12):
        if pos[k + 12] >= len(idx):
            break
        i0, i1 = idx[pos[k]], idx[pos[k + 12]]
        for t in acc.columns[(new.iloc[k] & base.iloc[k]).to_numpy()]:
            p0, p1 = opens.at[i0, t], opens.at[i1, t]
            if not (p0 > 0 and p1 > 0):
                continue
            car = p1 / p0 - spy.at[i1] / spy.at[i0]
            rows.append({"date": dec[k], "ticker": t, "flagged": bool(flags.iat[k, flags.columns.get_loc(t)]),
                         "car": car})
    ev = pd.DataFrame(rows)
    ev["flagged_car"] = ev["car"].where(ev["flagged"])
    return ev


# ====================================================================== X3
def with_spy_column(p):
    b = p.benchmark

    def add(df, col):
        out = df.copy()
        out["SPY"] = b[col].reindex(df.index)
        return out
    uni = p.universe.copy()
    uni["SPY"] = False
    return replace(p, open=add(p.open, "open"), high=add(p.high, "high"), low=add(p.low, "low"),
                   close=add(p.close, "close"), volume=add(p.volume, "volume"), universe=uni)


def run_x3(dry: bool) -> None:
    panels, uni = load_panels(dry)
    panels = with_spy_column(with_total_return_benchmark(panels, log=None))
    trades = pd.read_pickle(OUT / "insider_p_2012_2022.pkl")
    if (trades["filing_date"] >= HOLDOUT).any():
        raise ft.HoldoutViolation("insider trades contain 2023+ filings")
    cm = pd.read_pickle(INPUTS)["meta"]["cik_map"]
    hist = {i: edgar.cik_history(int(r["cik"])) for i, r in cm.iterrows() if pd.notna(r["cik"])}
    opp = opportunistic_trades(trades)
    fund = {"opp_trades": opp, "cik_hist": hist}
    strat = OppInsiderCluster()
    dec = month_end_decisions(panels)
    mem = panels.universe
    hold = strat.holdings(panels, fund)
    print(f"X3: {len(trades)} non-plan P trades, {len(opp)} opportunistic ({1 - len(opp) / len(trades):.2%} routine); "
          f"names held per month mean {hold.sum(axis=1).mean():.1f} (max {hold.sum(axis=1).max()}, months with 0: "
          f"{int((hold.sum(axis=1) == 0).sum())}/{len(hold)})")
    if dry:
        print("dry run: wiring OK; no statistics, nothing logged")
        return
    s_opp = strat.scores(panels, fund)
    s_all = insider_panel(trades, {i: k for i, k in hist.items() if i in set(panels.symbols)}, dec,
                          window_days=90).reindex(columns=panels.symbols).fillna(0.0)
    ic_o = V.cross_sectional_ic(s_opp, panels.open, universe=mem, lags=(1,))
    ic_a = V.cross_sectional_ic(s_all, panels.open, universe=mem, lags=(1,))
    so, sa = ic_stats(ic_o), ic_stats(ic_a)
    d = (ic_o.ic[1] - ic_a.ic[1]).dropna()
    sd = {"mean": float(d.mean()), "t_nw3": V.newey_west_t(d, NW_LAGS), "months": len(d)}
    print(fmt_ic("X3 opportunistic", so))
    print(fmt_ic("X3 all-trades", sa))
    print(f"X3 IC difference opp − all: {sd['mean']:+.5f} t_nw3 {sd['t_nw3']:+.2f}")
    pass_ic = bool(so["mean_ic"] > 0 and so["t_nw3"] >= 2.0 and so["mean_ic"] > sa["mean_ic"])
    log_stat_row("opp_insider_ic", dict(strat.params), panels, uni, so["months"],
                 f"FR1-X3(a) prereg opportunistic insider IC 1m mean {so['mean_ic']:+.4f} t_nw3 {so['t_nw3']:+.2f}; "
                 f"minus all-trades {sd['mean']:+.4f} (t_nw3 {sd['t_nw3']:+.2f}); bar → "
                 f"{'PASS' if pass_ic else 'FAIL'}; no Sharpe")
    log_stat_row("all_insider_ic", {"window_days": 90, "lag_days": 1, "trades": "non-plan P, routine kept"}, panels,
                 uni, sa["months"], f"FR1-X3(a) comparator all-trades insider IC 1m mean {sa['mean_ic']:+.4f} "
                 f"t_nw3 {sa['t_nw3']:+.2f}; no Sharpe")
    runs = run_costs(OppInsiderCluster, panels, fund, uni, "X3",
                     "FR1-X3(b) prereg: opportunistic cluster buys held 3m, rest SPY", tag="[bench:spy_tr_patched]")
    rep = report_runs(runs, "opp_insider_cluster")
    r5, r10 = rep[5.0], rep[10.0]
    pass_port = bool((r5["psr_excess"] or 0) >= 0.80)
    pass_speed = bool(r10["speed_excess"] is not None and r10["speed_excess"].passes)
    w = strat.weights(panels, fund).loc[dec]
    verdict = {"pass_ic": pass_ic, "pass_psr": pass_port, "pass_speed": pass_speed,
               "pass_all": pass_ic and pass_port and pass_speed, "registry_n": R.trial_stats()[0],
               "avg_spy_weight": float(w["SPY"].mean()), "avg_names": float(hold.sum(axis=1).mean())}
    print("X3 verdict " + json.dumps(verdict))
    save("x3", {"ic_opp": so, "ic_all": sa, "ic_diff": sd, "runs": rep, "verdict": verdict,
                "names_per_month": hold.sum(axis=1), "returns": {k: v.returns for k, v in runs.items()}})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["build", "x1", "x2", "x3"])
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--part", default="all", choices=["all", "x1", "x2", "x3"], help="build: which inputs")
    a = ap.parse_args()
    np.seterr(all="ignore")
    {"build": lambda: build(a.part), "x1": lambda: run_x1(a.dry), "x2": lambda: run_x2(a.dry),
     "x3": lambda: run_x3(a.dry)}[a.what]()


if __name__ == "__main__":
    main()
