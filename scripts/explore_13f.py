"""Study X13F: 13F best ideas of concentrated small managers (research/prereg/explore_13f_wiki.md).
EXPLORATION track.

  PYTHONPATH=src python scripts/explore_13f.py prepare     # 13F data sets, managers, OpenFIGI, bars (network)
  PYTHONPATH=src python scripts/explore_13f.py run [--log] [--out results.json]

Nothing is written to the registry unless `--log` is passed.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import clip_to_dev
from alpha_bot.backtest.vector import Panels
from alpha_bot.backtest.xsection import evaluate_portfolio, log_ic_row, monthly_ic
from alpha_bot.data import thirteenf as tf
from alpha_bot.data.bulk import ALPACA_HISTORY_START, VALID_SYMBOL, BulkBars, clean_bars, split_segments

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
WORK = tf.CACHE_DIR / "study"
PREREG = "research/prereg/explore_13f_wiki.md"
DEV_END = date(2022, 12, 31)
QUARTERS = tf.filing_quarters("2013q2", "2022q4")


def log(msg: str) -> None:
    print(msg, flush=True)


def load_universe():
    ud = pd.read_pickle(sorted(CACHE.glob("universe_top500_*.pkl"))[-1])
    panels, _ = clip_to_dev(ud.panels)
    return ud, panels


def raw_close_loader():
    """Raw (unadjusted) closes ≤ DEV end: shared bulk_raw cache, then this study's own cache."""
    dirs = [CACHE / "bulk_raw", WORK / "bars" / "bulk_raw"]
    memo: dict[str, pd.Series | None] = {}

    def get(sym: str) -> pd.Series | None:
        if sym in memo:
            return memo[sym]
        s = None
        for d in dirs:
            p = d / f"{sym}.pkl"
            if p.exists():
                df = clean_bars(pd.read_pickle(p))
                if not df.empty:
                    s = df["close"].loc[:pd.Timestamp(DEV_END)]
                    s.index = pd.DatetimeIndex(s.index).astype("datetime64[ns]")
                    break
        memo[sym] = s
        return s
    return get


# ---------------------------------------------------------------- prepare
def prepare(reuse: bool = False) -> None:
    """``reuse``: keep the manager stats / ideas already computed (re-run mapping only)."""
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    WORK.mkdir(parents=True, exist_ok=True)
    d = tf.load_13f(QUARTERS, max_filing_date=pd.Timestamp(DEV_END), log=log)
    orig, hold, agg = d["originals"], d["holdings"], d["aggregate"]
    log(f"[13f] {len(d['filings'])} filings, {len(orig)} original holdings reports, "
        f"{orig['cik'].nunique()} managers, {len(hold)} small-filer holding rows")
    if reuse and (WORK / "ideas_raw.pkl").exists():
        bi = pd.read_pickle(WORK / "ideas_raw.pkl")
    else:
        stats = tf.manager_stats(orig, hold, agg)
        stats.to_pickle(WORK / "stats.pkl")
        elig = tf.eligible(stats)
        log(f"[13f] eligible filings {len(elig)} from {elig['cik'].nunique()} managers")
        mw = tf.market_weights(agg)
        bi = tf.best_ideas(elig, hold, mw)
        bi.to_pickle(WORK / "ideas_raw.pkl")
    cusips = sorted(bi["cusip"].unique())
    log(f"[13f] {len(cusips)} CUSIPs held by eligible managers "
        f"({bi[bi.best]['cusip'].nunique()} best-idea CUSIPs)")
    # OpenFIGI: best-idea CUSIPs first (they matter most), then the rest
    figi = tf.OpenFigi()
    best_first = list(dict.fromkeys(list(bi[bi.best]["cusip"]) + cusips))
    res = figi.map(best_first, log=log)
    cands = {c: tf.figi_candidates(v) for c, v in res.items()}
    stype = {c: tf.figi_security_type(v) for c, v in res.items()}
    # raw bars for candidate tickers missing from the shared cache (study cache, ≤ DEV end)
    get = raw_close_loader()
    need = sorted({t for v in cands.values() for t in v[:3] if VALID_SYMBOL.match(t) and get(t) is None})
    log(f"[13f] fetching raw bars for {len(need)} candidate tickers not in the shared cache")
    bulk = BulkBars(cache_dir=WORK / "bars", log=log)
    if need:
        bulk.fetch(need, ALPACA_HISTORY_START, DEV_END, adjustment="raw")
    get = raw_close_loader()
    obs = agg[agg["cusip"].isin(cusips)][["cusip", "period", "px_median"]].dropna()
    obs = obs.merge(bi[["cusip", "period"]].drop_duplicates(), on=["cusip", "period"])
    ver = tf.verify_mappings(obs, {c: [t for t in v[:3]] for c, v in cands.items()}, get)
    ver["security_type"] = ver["cusip"].map(stype)
    ver.to_pickle(WORK / "mapping.pkl")
    log(f"[13f] verified (cusip, period) pairs {len(ver)} / {len(obs)}; CUSIPs {ver.cusip.nunique()} / "
        f"{len(cusips)}")
    # adjusted bars for every verified symbol (study cache) + GURU
    syms = sorted(set(ver["symbol"]) | {"GURU"})
    bulk.fetch(syms, ALPACA_HISTORY_START, DEV_END, adjustment="all")
    log("[13f] prepare done")


# ---------------------------------------------------------------- run
COMMON = {"Common Stock", "REIT"}          # OpenFIGI securityType of a US common stock


def build_panels(ud, panels: Panels, symbols: list[str]) -> tuple[Panels, dict[str, pd.DataFrame]]:
    """Universe instruments + extra instruments (adjusted bars, split into segments) for the
    13F symbols outside the universe."""
    bulk_dir = WORK / "bars" / "bulk_all"
    uni_bases = {s.split("~")[0] for s in panels.symbols}
    extra: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        if sym in uni_bases:
            continue
        p = bulk_dir / f"{sym}.pkl"
        if not p.exists():
            continue
        df = pd.read_pickle(p)
        if df.empty:
            continue
        df.index = pd.DatetimeIndex(df.index).astype(panels.index.dtype)
        for name, part in split_segments(sym, df.loc[:pd.Timestamp(DEV_END)]).items():
            extra[name] = part
    idx = panels.index
    fields = {}
    for f in ("open", "high", "low", "close", "volume"):
        add = pd.DataFrame({k: v[f] for k, v in extra.items()}).reindex(idx)
        fields[f] = pd.concat([getattr(panels, f), add], axis=1)
    uni = panels.universe.reindex(columns=fields["close"].columns).fillna(False).astype(bool)
    return Panels(**fields, universe=uni, benchmark=panels.benchmark), extra


def instrument_for(sym: str, when: pd.Timestamp, spans: dict[str, list[tuple[str, pd.Timestamp, pd.Timestamp]]]
                   ) -> str | None:
    for name, a, b in spans.get(sym, []):
        if a - pd.Timedelta(days=7) <= when <= b:
            return name
    return None


def run(log_rows: bool, out: str | None) -> None:
    ud, panels = load_universe()
    stats = pd.read_pickle(WORK / "stats.pkl")
    bi = pd.read_pickle(WORK / "ideas_raw.pkl")
    ver = pd.read_pickle(WORK / "mapping.pkl")
    allp, _extra = build_panels(ud, panels, sorted(ver["symbol"].unique()))
    close = allp.close
    spans: dict[str, list] = {}
    for c in close.columns:
        s = close[c].dropna()
        if len(s):
            spans.setdefault(c.split("~")[0], []).append((c, s.index[0], s.index[-1]))
    raw_get = raw_close_loader()

    # map each holding to an instrument (verified for that period) and check the $5 raw price
    v = ver.set_index(["cusip", "period"])["symbol"]
    bi = bi.assign(symbol=v.reindex(pd.MultiIndex.from_arrays([bi["cusip"], bi["period"]])).to_numpy())
    bi["security_type"] = bi["cusip"].map(ver.drop_duplicates("cusip").set_index("cusip")["security_type"])
    pe_session = {}
    inst = []
    px_ok = []
    for sym, per in zip(bi["symbol"], bi["period"], strict=True):
        if not isinstance(sym, str):
            inst.append(None)
            px_ok.append(False)
            continue
        key = (sym, per)
        if key not in pe_session:
            name = instrument_for(sym, per, spans)
            rc = raw_get(sym)
            px = np.nan
            if rc is not None:
                s = rc.loc[:per]
                px = float(s.iloc[-1]) if len(s) else np.nan
            pe_session[key] = (name, px)
        name, px = pe_session[key]
        inst.append(name)
        px_ok.append(bool(name is not None and px >= 5.0))
    bi["instrument"] = inst
    bi["investable"] = np.array(px_ok) & bi["security_type"].isin(COMMON).to_numpy()
    best = bi[bi["best"]]
    ok_filings = set(best.loc[best["investable"], "accession"])
    n_elig = best["accession"].nunique()
    coverage = {
        "eligible_filings": int(n_elig), "eligible_managers": int(best["cik"].nunique()),
        "filings_with_investable_best_idea": len(ok_filings),
        "managers_with_investable_best_idea": int(best[best.accession.isin(ok_filings)]["cik"].nunique()),
        "cusips_held_by_eligible": int(bi["cusip"].nunique()),
        "cusips_mapped_verified": int(ver["cusip"].nunique()),
        "holding_rows_mapped_pct": float(bi["symbol"].notna().mean()),
        "best_idea_rows_mapped_pct": float(best["symbol"].notna().mean()),
        "best_idea_investable_pct": float(best["investable"].mean()),
        "best_idea_security_types": best["security_type"].fillna("unmapped").value_counts().head(8).to_dict(),
        "eligible_filings_per_year": best.groupby(best["filing_date"].dt.year)["accession"].nunique().to_dict(),
        "all_managers_small_filer_reports": int(stats["cik"].nunique()),
    }
    log(json.dumps(coverage, indent=1, default=str))

    sessions = allp.index
    ev_best = best[best["accession"].isin(ok_filings)][["cik", "filing_date", "instrument"]].rename(
        columns={"instrument": "symbol"})
    nb = bi[(~bi["best"]) & bi["accession"].isin(ok_filings) & bi["investable"]]
    ev_non = nb[["cik", "filing_date", "instrument"]].rename(columns={"instrument": "symbol"})
    counts_best = tf.active_counts(ev_best, sessions)
    counts_non = tf.active_counts(ev_non, sessions)

    def to_w(cnt: pd.DataFrame) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
        w = cnt.div(cnt.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
        changed = cnt.diff().abs().sum(axis=1) > 0
        changed.iloc[0] = cnt.iloc[0].sum() > 0
        return w, sessions[changed.to_numpy()]

    gb = pd.read_pickle(WORK / "bars" / "bulk_all" / "GURU.pkl") if (WORK / "bars" / "bulk_all" / "GURU.pkl").exists() \
        else pd.DataFrame()
    extra_bench = {}
    if not gb.empty:
        g = clean_bars(gb)["close"].loc[:pd.Timestamp(DEV_END)]
        g.index = pd.DatetimeIndex(g.index).astype(sessions.dtype)
        extra_bench["GURU"] = g.reindex(sessions).ffill()

    start = sessions[0]
    results = {"coverage": coverage, "trials": []}
    # X13F-2 spreads ~1,800 names at ~0.05% each: a 0.002 band would block almost every entry
    # (dry run: 255 of 1,762 target names held, 66% gross), so it runs with band 0 (prereg amendment)
    for tid, name, cnt, p in (("X13F-1", "thirteenf_best_ideas", counts_best, {"leg": "best idea per manager",
                                                                               "band": 0.002}),
                              ("X13F-2", "thirteenf_non_best", counts_non, {"leg": "non-best holdings", "band": 0.0})):
        w, rb = to_w(cnt)
        for bps, kind in ((5.0, "exploration"), (10.0, "stress")):
            r = evaluate_portfolio(name, {**p, "trial_id": tid, "prereg": PREREG, "aum_max": 2e9, "min_streak": 8,
                                          "min_top10": 0.5, "max_turnover": 0.25, "stale_days": 135},
                                   w, allp, rebalance=rb, slippage_bps=bps, band=p["band"], kind=kind, log=log_rows,
                                   start=start,
                                   universe="13f_small_concentrated_alpaca", extra_bench=extra_bench,
                                   notes=f"{tid} 13F best ideas (exploration track)")
            results["trials"].append({"id": tid, "kind": kind, "bps": bps,
                                      **{k: x for k, x in r.items() if k not in ("equity", "bench_equity")}})
            log(f"{tid} {kind} {bps}: " + json.dumps({k: r[k] for k in ("sharpe", "cagr", "max_dd", "psr_excess",
                                                                         "bench_sharpe", "bench_cagr", "turnover",
                                                                         "avg_names", "avg_gross", "avg_target_names",
                                                                         "years_excess_pos")},
                                                      default=str))
            if "GURU_sharpe" in r:
                log(f"  GURU (from {r['GURU_start']}): sharpe {r['GURU_sharpe']:.3f} cagr {r['GURU_cagr']:.3%} "
                    f"maxdd {r['GURU_max_dd']:.1%}")
            if bps == 5.0:
                log("  per year: " + json.dumps(r["per_year"]))

    # IC: best-idea count within the top-500 universe
    members = panels.universe.fillna(False).astype(bool)
    score = counts_best.reindex(columns=panels.symbols).fillna(0.0).reindex(panels.index).fillna(0.0)
    ic = monthly_ic(score.where(members), panels.close, members)
    me_scores = score.where(members).resample("ME").last()
    results["ic"] = ic["summary"]
    results["ic_per_year"] = ic["per_year"]
    results["ic_nonzero_names_per_month"] = float((me_scores > 0).sum(axis=1).mean())
    log(f"IC {ic['summary']} per-year {ic['per_year']} avg names with count>0: "
        f"{results['ic_nonzero_names_per_month']:.1f}")
    log_ic_row("thirteenf_best_idea_count_ic", {"trial_id": "X13F-IC", "prereg": PREREG}, ic, log=log_rows,
               universe="alpaca_top500", extra=f"avg names with count>0 = {results['ic_nonzero_names_per_month']:.1f}")
    if out:
        Path(out).write_text(json.dumps(results, indent=1, default=str))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prepare", "run"])
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--reuse", action="store_true", help="prepare: keep computed managers/ideas, redo mapping")
    a = ap.parse_args()
    prepare(a.reuse) if a.step == "prepare" else run(a.log, a.out)


if __name__ == "__main__":
    main()
