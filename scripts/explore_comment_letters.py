"""CL-1: SEC comment letters, event study + next-open exit/avoid overlay, run ONCE.

Spec: research/prereg/explore_comment_letters.md.

  PYTHONPATH=src .venv/bin/python scripts/explore_comment_letters.py --phase build   # EDGAR only, no prices
  PYTHONPATH=src .venv/bin/python scripts/explore_comment_letters.py --phase study [--no-log]

"build" reads EDGAR's daily (dissemination) index for 2016-01-01 → 2022-12-31 (`data/comment_letters.py`), keeps
UPLOAD/CORRESP of CIKs mapped to a top-500 v2 instrument, groups them into conversations (cik, public day) with ≥ 1
UPLOAD, classifies them (periodic review from the UPLOAD header's reference accession; revenue-recognition keyword
on the CORRESP text) and maps each to the instrument alive on the public day. "study" runs the event study (next
open after public day 22:00 ET, net CAR vs the size ETF and SPY), the EW top-500 and A1 overlays (exit 50 sessions,
plateau 38/62, stress 10/20 bps), SPA over the 6-config family, DSR / PSR / speed limit, logs the pre-registered
rows and prints the bars. Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest import events as BE
from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.data import comment_letters as CL
from alpha_bot.data import events as E
from alpha_bot.strategies.explore_geo import EqualWeightUniverse
from alpha_bot.strategies.rq_comment_letters import A1CommentLetterExit, EwCommentLetterExit
from alpha_bot.strategies.rq_ni_quarterly import QualityCoreDevPanel

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_eap_8k as EAP  # noqa: E402  (instrument ↔ CIK spans)
import explore_events as EVS  # noqa: E402  (size-ETF bars and month-end $-volume ranks)
import explore_theme_mom as TM  # noqa: E402  (top-500 v2 panel loader)

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT_EVENTS = CL.CACHE / "cl_events_dev.pkl"
OUT = CL.CACHE / "cl_results_dev.pkl"
SUBS_START = pd.Timestamp("2010-01-01")      # reviewed filings can predate the release by years
PUBLIC_TIME = pd.Timedelta(hours=22)         # EDGAR disseminates until ≈ 22:00 ET; the daily index has no time
HORIZONS = (1, 5, 20, 50)
COST_RT = 0.0010
EXITS = (50, 38, 62)
NOTES = "CL-1 pre-registered exploration (research/prereg/explore_comment_letters.md)"
FAM = "[family:comment_letters]"
pd.set_option("display.width", 220)


# ------------------------------------------------------------------ build (EDGAR only)
def build() -> pd.DataFrame:
    panels, _, _ = TM.load()
    by = EAP.instrument_spans(panels)
    c = E.events_client()
    rows = CL.load_rows(client=c, cik_filter=by.keys())
    conv = CL.conversations(rows)
    print(f"[build] {len(rows)} UPLOAD/CORRESP rows of {len(by)} mapped CIKs → {len(conv)} conversations "
          "with an UPLOAD")
    subs = {}
    for n, k in enumerate(sorted(set(conv["cik"]))):
        subs[k] = E.load_submissions(k, c, start=SUBS_START)
        if n % 200 == 0:
            print(f"[build] submissions {n}", flush=True)
    conv = CL.classify(conv, subs, c)
    conv = map_instrument(conv, by)
    if (conv["public_date"] > CL.DEV_END).any():
        raise R.HoldoutViolation("2023+ public date in the event table")
    pd.to_pickle(conv, OUT_EVENTS)
    print(f"[build] {len(conv)} mapped conversations; periodic {int(conv['periodic'].sum())}, revrec "
          f"{int(conv['revrec'].sum())}; header date = public date for "
          f"{float((pd.to_datetime(conv['hdr_date']) == conv['public_date']).mean()):.1%} → {OUT_EVENTS}")
    return conv


def map_instrument(conv: pd.DataFrame, by: dict) -> pd.DataFrame:
    inst = []
    for r in conv.itertuples(index=False):
        d = pd.Timestamp(r.public_date)
        hit = None
        for i, a, b in by.get(int(r.cik), []):
            if a - pd.Timedelta(days=5) <= d <= b:
                hit = i
                break
        inst.append(hit)
    out = conv.assign(instrument=inst)
    return out.dropna(subset=["instrument"]).reset_index(drop=True)


# ------------------------------------------------------------------ study
def timing(ev: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.DataFrame:
    ev = ev.copy()
    ev["accepted_ts"] = pd.to_datetime(ev["public_date"]) + PUBLIC_TIME
    ev["entry"] = BE.entry_sessions(ev["accepted_ts"], cal).to_numpy()
    ev = ev.dropna(subset=["entry"])
    pos = cal.get_indexer(pd.DatetimeIndex(ev["entry"]))
    ev = ev[pos > 0].copy()
    ev["decision"] = cal[pos[pos > 0] - 1]
    assert (pd.to_datetime(ev["decision"]) >= pd.to_datetime(ev["public_date"]) - pd.Timedelta(days=4)).all()
    return ev.drop_duplicates(["instrument", "public_date"]).reset_index(drop=True)


def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def ev_cars(ev, panels, bench_o, bench_c, ranks) -> pd.DataFrame:
    ev = ev.copy()
    ev["rank"] = [BE.rank_at(ranks, i.split("~")[0] if i not in ranks.columns else i, d)
                  for i, d in zip(ev["instrument"], ev["entry"], strict=True)]
    ev["bench"] = ev["rank"].map(BE.size_benchmark)
    a = BE.event_cars(ev.assign(bench="SPY"), panels.open, panels.close, bench_o, bench_c, HORIZONS)
    b = BE.event_cars(ev, panels.open, panels.close, bench_o, bench_c, HORIZONS)
    out = ev.copy()
    out["ok"] = a["ok"]
    for h in HORIZONS:
        out[f"car_{h}_spy"] = a[f"car_{h}"]
        out[f"car_{h}_size"] = b[f"car_{h}"]
    out["month"] = pd.to_datetime(out["entry"]).dt.to_period("M").astype(str)
    return out[out["ok"]]


def tables(d: pd.DataFrame) -> dict:
    out = {}
    for b in ("size", "spy"):
        x = d.rename(columns={f"car_{h}_{b}": f"car_{h}" for h in HORIZONS})
        out[b] = BE.car_table(x, HORIZONS, COST_RT)
    out["per_year"] = BE.per_year(d.rename(columns={f"car_{h}_size": f"car_{h}" for h in HORIZONS}), 50, COST_RT)
    return out


def stats_row(r: R.DevRun) -> dict:
    f = frame(r)
    d = f["ret"] - f["bench"]
    return {"sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr, "max_dd": r.metrics.max_drawdown,
            "vol": r.metrics.volatility, "turnover": r.result.annual_turnover,
            "psr_excess_spy": R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), *R.return_moments(d)),
            "start": str(r.equity.index[0].date()), "end": str(r.equity.index[-1].date())}


def diff_stats(a: R.DevRun, b: R.DevRun) -> dict:
    x = (a.returns - b.returns.reindex(a.returns.index)).dropna()
    return {"ann": float(x.mean() * 252), "t": float(x.mean() / x.std() * np.sqrt(len(x))) if x.std() > 0 else 0.0,
            "te": float(x.std() * np.sqrt(252)), "n": len(x)}


def study(do_log: bool) -> dict:
    conv = pd.read_pickle(OUT_EVENTS)
    panels, uni, _ = TM.load()
    cal = panels.index
    ev = timing(conv, cal)
    ev = ev[pd.to_datetime(ev["entry"]) <= cal[-1]]
    uni_mask = panels.universe
    ev["in_universe"] = [bool(uni_mask.at[d, i]) if i in uni_mask.columns else False
                         for i, d in zip(ev["instrument"], ev["decision"], strict=True)]
    print(f"[study] conversations {len(conv)} → timed {len(ev)}; in universe at decision {int(ev['in_universe'].sum())}"
          f"; periodic {int((ev['periodic'] & ev['in_universe']).sum())}; revrec "
          f"{int((ev['revrec'] & ev['in_universe']).sum())}")
    print(pd.crosstab(pd.to_datetime(ev["public_date"]).dt.year, [ev["in_universe"], ev["periodic"]]).to_string())
    same = float((pd.to_datetime(ev["hdr_date"]) == pd.to_datetime(ev["public_date"])).mean())
    lag = (pd.to_datetime(ev["public_date"]) - pd.to_datetime(ev["last_letter"])).dt.days
    print(f"[study] public day − last letter date (days): median {lag.median():.0f}, p10 {lag.quantile(.1):.0f}, "
          f"p90 {lag.quantile(.9):.0f}; header date = public date {same:.1%}")
    rf = [f for x in ev.loc[ev["in_universe"], "ref_forms"] for f in x]
    print(f"[study] referenced forms: {pd.Series(rf).value_counts().head(15).to_dict()}")

    # (a) event study on universe names
    meta = EVS.alpaca_meta(cal)
    etf = EVS.etf_bars(["IJH", "IWM"], cal)
    bench_o = pd.DataFrame({"SPY": panels.benchmark["open"], "IJH": etf["IJH"]["open"], "IWM": etf["IWM"]["open"]})
    bench_c = pd.DataFrame({"SPY": panels.benchmark["close"], "IJH": etf["IJH"]["close"], "IWM": etf["IWM"]["close"]})
    u = ev[ev["in_universe"]]
    cars = ev_cars(u, panels, bench_o, bench_c, meta["ranks"])
    sets = {"primary (periodic review)": cars[cars["periodic"]],
            "revenue recognition (periodic)": cars[cars["periodic"] & cars["revrec"]],
            "all with an UPLOAD": cars,
            "non-periodic (registration/merger/proxy)": cars[~cars["periodic"]]}
    et = {}
    for k, d in sets.items():
        et[k] = tables(d)
        print(f"\n=== {k}: {len(d)} events; bench {d['bench'].value_counts().to_dict()}")
        print("net CAR vs size ETF:\n" + et[k]["size"].to_string(float_format=lambda v: f"{v:+.4f}"))
        print("net CAR vs SPY:\n" + et[k]["spy"].to_string(float_format=lambda v: f"{v:+.4f}"))
        print(et[k]["per_year"].to_string(float_format=lambda v: f"{v:+.4f}"))
    p = et["primary (periodic review)"]
    t50 = p["size"].loc[50]
    yrs_neg = int((p["per_year"]["mean_car50"] < 0).sum())
    e1 = bool(t50["mean"] <= -0.01 and t50["t_cluster"] <= -2.0 and yrs_neg >= 5)
    print(f"\n[E1] CAR50 {t50['mean']:+.4f} t {t50['t_cluster']:+.2f} n {int(t50['n'])}; years negative {yrs_neg}/"
          f"{len(p['per_year'])} → {'PASS' if e1 else 'FAIL'}")

    # (b) overlays
    prim = ev[ev["periodic"]]
    fp = pd.DataFrame({"instrument": prim["instrument"].to_numpy()},
                      index=pd.DatetimeIndex(prim["decision"], name="date"))
    inputs = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")
    f_ew = {"exit_events": fp}
    f_a1 = {"signals": inputs["signals"], "exit_events": fp}
    runs: dict[tuple[str, str], R.DevRun] = {}
    runs[("EW", "5")] = R.run_dev(EqualWeightUniverse(), panels, start=None, slippage_bps=5.0, log=False, universe=uni)
    runs[("A1", "5")] = R.run_dev(QualityCoreDevPanel(), panels, fundamentals={"signals": inputs["signals"]},
                                  start="auto", slippage_bps=5.0, log=False, universe=uni)
    a1_start = runs[("A1", "5")].equity.index[0]
    for n in EXITS:
        runs[(f"EW-CL{n}", "5")] = R.run_dev(EwCommentLetterExit(exit_sessions=n), panels, fundamentals=f_ew,
                                             start=None, slippage_bps=5.0, log=False, universe=uni)
        runs[(f"A1-CL{n}", "5")] = R.run_dev(A1CommentLetterExit(exit_sessions=n), panels, fundamentals=f_a1,
                                             start=a1_start, slippage_bps=5.0, log=False, universe=uni)
        print(f"ran exit {n}", flush=True)
    for bps in (10.0, 20.0):
        runs[("EW", f"{bps:g}")] = R.run_dev(EqualWeightUniverse(), panels, start=None, slippage_bps=bps, log=False,
                                            universe=uni)
        runs[("A1", f"{bps:g}")] = R.run_dev(QualityCoreDevPanel(), panels, fundamentals={"signals": inputs["signals"]},
                                            start=a1_start, slippage_bps=bps, log=False, universe=uni)
        runs[("EW-CL50", f"{bps:g}")] = R.run_dev(EwCommentLetterExit(), panels, fundamentals=f_ew, start=None,
                                                 slippage_bps=bps, log=False, universe=uni)
        runs[("A1-CL50", f"{bps:g}")] = R.run_dev(A1CommentLetterExit(), panels, fundamentals=f_a1, start=a1_start,
                                                 slippage_bps=bps, log=False, universe=uni)
    tbl = pd.DataFrame({f"{k}@{c}": stats_row(r) for (k, c), r in runs.items()}).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}" if isinstance(v, float) else str(v)))
    diffs = {f"{k}@{c}": diff_stats(r, runs[(k.split("-")[0], c)]) for (k, c), r in runs.items() if "-CL" in k}
    print("\n== Overlay − parent (daily)\n" + pd.DataFrame(diffs).T.to_string(float_format=lambda v: f"{v:+.5f}"))
    # holdings touched
    ov = A1CommentLetterExit()
    w = ov.weights(R.clip_to_dev(panels)[0], f_a1)
    base = QualityCoreDevPanel().weights(R.clip_to_dev(panels)[0], {"signals": inputs["signals"]})
    touched_a1 = int(((base > 0) & ov.exit_mask_.reindex_like(base).fillna(False)).any(axis=0).sum())
    starts_held = sum(1 for d, i in zip(fp.index, fp["instrument"], strict=True)
                      if i in base.columns and d in base.index and base.at[d, i] > 0)
    print(f"[study] primary events starting while A1 held the name: {starts_held}; A1 names ever touched {touched_a1}")
    _ = w
    py = {k: R.per_year_metrics(runs[(k, "5")].equity, runs[(k, "5")].bench_equity)["return"]
          for k in ("EW", "EW-CL50", "A1", "A1-CL50")}
    print("\n== Per-year return\n" + pd.DataFrame(py).to_string(float_format=lambda v: f"{v:+.4f}"))

    fam_keys = [f"{p}-CL{n}" for p in ("EW", "A1") for n in EXITS]
    fam = {k: frame(runs[(k, "5")]) for k in fam_keys}
    common = sorted(set.intersection(*[set(v.index) for v in fam.values()]))
    spa = V.spa_test(V.excess_matrix({k: v.loc[common] for k, v in fam.items()}), n_boot=5000, seed=0)
    print(f"\n== SPA vs SPY (excess, K={len(fam)}, {len(common)} days): p_c {spa.p_spa_consistent:.3f}\n{spa.table}")
    out = {"events": ev, "cars": cars, "event_tables": et, "E1": e1, "table": tbl, "diffs": diffs, "per_year": py,
           "spa": spa, "starts_held_a1": starts_held, "touched_a1": touched_a1,
           "returns": {f"{k}@{c}": r.returns for (k, c), r in runs.items()}}
    if not do_log:
        pd.to_pickle(out, OUT)
        print("--no-log: nothing logged")
        return out

    # (c) log rows, then bars
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(panels)[0], "")
    notes = f"{NOTES} {bench_tag} {FAM}".strip()
    for k, kind in (("primary (periodic review)", "exploration"), ("revenue recognition (periodic)", "exploration")):
        t = et[k]["size"]
        d = sets[k]
        R.log_trial({"strategy": "cl1_event_study" + ("_revrec" if "revenue" in k else ""),
                     "params": {"set": k, "entry": "next open after public day 22:00 ET", "cost_rt_bps": 10,
                                "horizons": list(HORIZONS), "bench": "size ETF"},
                     "kind": kind, "period_start": str(pd.to_datetime(d["entry"]).min().date()),
                     "period_end": str(pd.to_datetime(d["entry"]).max().date()), "n_obs": int(t.loc[50, "n"]),
                     "slippage_bps": 5.0, "universe": uni,
                     "notes": f"{notes}; net CAR vs size ETF: " + ", ".join(
                         f"h{h} {t.loc[h, 'mean']:+.4f} (t={t.loc[h, 't_cluster']:.2f}, n={t.loc[h, 'n']})"
                         for h in HORIZONS)})
    logged = {}
    for (k, c), r in runs.items():
        if "-CL" not in k:
            kind = "rerun" if c == "5" else None
            if kind is None:
                continue
        elif c == "5":
            kind = "exploration" if k.endswith("CL50") else "plateau"
        else:
            kind = "stress"
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, float(c), uni, f"{notes} [{k}@{c}]")
        logged[(k, c)] = R.log_trial(row, returns=frame(r))
    n_reg, _ = R.trial_stats()
    a1 = runs[("A1-CL50", "5")]
    f = frame(a1)
    s5 = V.summarize(logged[("A1-CL50", "5")], returns=f["ret"], bench=f["bench"],
                     turnover=a1.result.annual_turnover, cost_bps=10.0)
    p1 = {par: bool(runs[(f"{par}-CL50", "5")].metrics.sharpe_excess > runs[(par, "5")].metrics.sharpe_excess
                    and runs[(f"{par}-CL50", "5")].metrics.cagr > runs[(par, "5")].metrics.cagr)
          for par in ("EW", "A1")}
    p2 = {f"{par}-CL{n}": bool(runs[(f"{par}-CL{n}", "5")].metrics.sharpe_excess
                               > runs[(par, "5")].metrics.sharpe_excess) for par in ("EW", "A1") for n in (38, 62)}
    a20 = runs[("A1-CL50", "20")]
    bars = {"E1_event": e1, "P1_EW": p1["EW"], "P1_A1": p1["A1"], "P2_plateau": all(p2.values()),
            "P3_psr_excess_ge_0.80": s5["psr_excess"] >= 0.80, "P3_dsr_gt_0.95": s5["dsr_registry"] > 0.95,
            "P3_spa_le_0.10": spa.p_spa_consistent <= 0.10,
            "P3_speed_limit_excess": bool(s5["speed_limit_excess"].passes),
            "P3_sharpe_xtbill_gt_spy_at_20": a20.metrics.sharpe_excess > a20.bench_metrics.sharpe_excess}
    bars = {k: bool(v) for k, v in bars.items()}
    core = bars["E1_event"] and bars["P1_EW"] and bars["P1_A1"] and bars["P2_plateau"]
    p3 = all(v for k, v in bars.items() if k.startswith("P3"))
    verdict = "PASS" if core and p3 else ("OVERLAY-PROMISING" if core else "FAIL")
    print(f"\n== Validation (registry N = {n_reg})\n" + json.dumps(
        {k: (str(v) if not isinstance(v, (int, float, bool)) else v) for k, v in s5.items()}, indent=1, default=str)
        + f"\n== P2 detail {p2}\n== Bars\n" + json.dumps(bars, indent=1) + f"\n== VERDICT {verdict}")
    out.update({"bars": bars, "p2": p2, "verdict": verdict, "summary": s5, "registry_n": n_reg})
    pd.to_pickle(out, OUT)
    print(f"saved {OUT}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("build", "study"), required=True)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    if a.phase == "build":
        build()
    else:
        study(not a.no_log)


if __name__ == "__main__":
    main()
