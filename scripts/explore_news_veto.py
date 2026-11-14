"""NS-2: 8-K-dated bad-news veto on A1 `quality_core`, run ONCE (research/prereg/ns2-news-veto.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_news_veto.py --phase build   # EDGAR only, no prices
  PYTHONPATH=src .venv/bin/python scripts/explore_news_veto.py --phase study   # the one logged run

"build" reads the (cached) submissions JSON of every CIK mapped to a top-500 v2 instrument and keeps every form-8-K
accepted 2015-12-01 → 2022-12-30 16:00 ET (JSON acceptance time, Eastern), mapped to each instrument of the CIK alive on
the acceptance date. "study" builds the shock events (SPY-adjusted close-to-close ≤ −5% on an 8-K's known session,
in the top-500 universe), the descriptive CAR(1..60) of vetoed names vs SPY, the A1 parent and the two veto trials at
5 bps (+10 bps), SPA over the family, PSR / DSR / speed limit; it saves everything to a pickle BEFORE logging (so a
logging failure never needs a second look), then logs the pre-registered rows and prints the bars. Never touches the
holdout.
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
from alpha_bot.data import events as E
from alpha_bot.strategies.rq_news_veto import ITEM_SETS, THRESHOLD, A1NewsShockVeto, filter_items, shock_events
from alpha_bot.strategies.rq_ni_quarterly import QualityCoreDevPanel

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_eap_8k as EAP  # noqa: E402  (instrument ↔ CIK spans)
import explore_theme_mom as TM  # noqa: E402  (top-500 v2 panel loader)

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT_DIR = CACHE / "explore" / "ns2_news_veto"
OUT_8K = OUT_DIR / "ns2_8k_dev.pkl"
OUT = OUT_DIR / "ns2_results_dev.pkl"
START_8K = pd.Timestamp("2015-12-01")
CUTOFF = pd.Timestamp("2022-12-30 16:00")    # last DEV session's close
HORIZONS = (1, 5, 20, 60)
COSTS = (5.0, 10.0)
NOTES = "NS-2 pre-registered exploration (research/prereg/ns2-news-veto.md)"
FAM = "[family:news_shock_veto]"
pd.set_option("display.width", 220)


# ------------------------------------------------------------------ build (EDGAR only)
def build() -> pd.DataFrame:
    panels, _, _ = TM.load()
    by = EAP.instrument_spans(panels)
    c = E.events_client()
    rows, n_8k, n_nots = [], 0, 0
    for n, k in enumerate(sorted(by)):
        subs = E.load_submissions(k, c, start=START_8K)
        s = subs[subs["form"] == "8-K"]
        n_8k += len(s)
        n_nots += int(s["accepted_ts"].isna().sum())
        s = s[s["accepted_ts"].notna() & (s["accepted_ts"] >= START_8K) & (s["accepted_ts"] < CUTOFF)]
        for t, a, it in zip(s["accepted_ts"], s["accession"], s["items"], strict=True):
            d = pd.Timestamp(t).normalize()
            for inst, lo, hi in by.get(int(k), []):
                if lo - pd.Timedelta(days=5) <= d <= hi:
                    rows.append({"cik": int(k), "accession": a, "accepted_ts": t, "items": it or "",
                                 "instrument": inst})
        if n % 200 == 0:
            print(f"[build] {n}/{len(by)} CIKs, {len(rows)} 8-K × instrument rows", flush=True)
    f = pd.DataFrame(rows)
    if (f["accepted_ts"] >= CUTOFF).any():
        raise R.HoldoutViolation("8-K accepted after the last DEV close")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(f, OUT_8K)
    print(f"[build] {n_8k} form-8-K rows ({n_nots} without acceptance time) → {len(f)} mapped rows, "
          f"{f['accession'].nunique()} filings, {f['instrument'].nunique()} instruments → {OUT_8K}")
    return f


# ------------------------------------------------------------------ study helpers
def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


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


def check_dating(ev: pd.DataFrame, filings: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.Series:
    """Every event must have an 8-K accepted in [prior session 16:00, s 16:00). Returns the timing mix."""
    prev = pd.Series(cal[:-1], index=cal[1:])
    by = {i: np.sort(pd.to_datetime(g).to_numpy()) for i, g in filings.groupby("instrument")["accepted_ts"]}
    mix = []
    for s, inst in zip(ev.index, ev["instrument"], strict=True):
        lo = np.datetime64(prev.get(s, s - pd.Timedelta(days=3)) + BE.CLOSE_TIME)
        hi = np.datetime64(s + BE.CLOSE_TIME)
        ts = by.get(inst, np.array([], dtype="datetime64[ns]"))
        t = ts[(ts >= lo) & (ts < hi)]
        assert len(t), f"event {inst} {s.date()} has no 8-K in its window (dating bug)"
        t0 = pd.Timestamp(t.min())
        mix.append("prior after-close/overnight" if t0 < s else "pre-open" if t0 < s + BE.OPEN_TIME else "intraday")
    return pd.Series(mix).value_counts()


def descriptive_cars(ev: pd.DataFrame, panels, cal: pd.DatetimeIndex, held: pd.Series) -> dict:
    pos = cal.get_indexer(ev.index)
    ok = (pos >= 0) & (pos + 1 < len(cal))
    d = ev[ok].copy()
    d["shock"] = d.index
    d["entry"] = cal[pos[ok] + 1]
    d["bench"] = "SPY"
    d["held_a1"] = held[ok].to_numpy()
    d = d.reset_index(drop=True)
    bo = pd.DataFrame({"SPY": panels.benchmark["open"]})
    bc = pd.DataFrame({"SPY": panels.benchmark["close"]})
    c = BE.event_cars(d, panels.open, panels.close, bo, bc, HORIZONS)
    c = c[c["ok"]].copy()
    c["month"] = pd.to_datetime(c["entry"]).dt.to_period("M").astype(str)
    return {"all": BE.car_table(c, HORIZONS, 0.0), "held_a1": BE.car_table(c[c["held_a1"]], HORIZONS, 0.0),
            "per_year": BE.per_year(c, 60, 0.0), "cars": c}


# ------------------------------------------------------------------ study (the one run)
def study() -> dict:
    filings = pd.read_pickle(OUT_8K)
    panels, uni, _ = TM.load()
    cal = panels.index
    pt, _ = R._total_return_benchmark(panels, "")
    close = panels.close.drop(columns=["CASH"])
    events = {k: shock_events(close, pt.benchmark["close"], panels.universe, filter_items(filings, v), THRESHOLD)
              for k, v in ITEM_SETS.items()}
    if any(len(e) and e.index.max() > R.DEV[1] for e in events.values()):
        raise R.HoldoutViolation("event after DEV")
    timing = {k: check_dating(e, filter_items(filings, ITEM_SETS[k]), cal) for k, e in events.items()}
    inputs = pd.read_pickle(CACHE / "stock_inputs_dev.pkl")
    f_a1 = {"signals": inputs["signals"]}
    fund = {"signals": inputs["signals"], "shock_events": events}
    base_w = QualityCoreDevPanel().weights(R.clip_to_dev(panels)[0], f_a1)

    def held(e: pd.DataFrame) -> pd.Series:
        return pd.Series([bool(i in base_w.columns and d in base_w.index and base_w.at[d, i] > 0)
                          for d, i in zip(e.index, e["instrument"], strict=True)])

    cars = {k: descriptive_cars(e, panels, cal, held(e)) for k, e in events.items()}
    runs: dict[tuple[str, float], R.DevRun] = {}
    runs[("A1", 5.0)] = R.run_dev(QualityCoreDevPanel(), panels, fundamentals=f_a1, start="auto", slippage_bps=5.0,
                                  log=False, universe=uni)
    a1_start = runs[("A1", 5.0)].equity.index[0]
    runs[("A1", 10.0)] = R.run_dev(QualityCoreDevPanel(), panels, fundamentals=f_a1, start=a1_start,
                                   slippage_bps=10.0, log=False, universe=uni)
    masks = {}
    for k in ITEM_SETS:
        for bps in COSTS:
            s = A1NewsShockVeto(item_set=k)
            runs[(f"veto-{k}", bps)] = R.run_dev(s, panels, fundamentals=fund, start=a1_start, slippage_bps=bps,
                                                 log=False, universe=uni)
        s = A1NewsShockVeto(item_set=k)
        s.weights(R.clip_to_dev(panels)[0], fund)
        masks[k] = s.exit_mask_
    touched = {k: int(((base_w > 0) & m.reindex_like(base_w).fillna(False)).any(axis=0).sum())
               for k, m in masks.items()}
    held_days = {k: int(((base_w > 0) & m.reindex_like(base_w).fillna(False)).to_numpy().sum())
                 for k, m in masks.items()}
    tbl = pd.DataFrame({f"{k}@{c:g}": stats_row(r) for (k, c), r in runs.items()}).T
    diffs = {f"{k}@{c:g}": diff_stats(r, runs[("A1", c)]) for (k, c), r in runs.items() if k != "A1"}
    py = {k: R.per_year_metrics(runs[(k, 5.0)].equity, runs[(k, 5.0)].bench_equity)["return"]
          for k in ("A1", "veto-any", "veto-items")}
    fam = {k: frame(runs[(f"veto-{k}", 5.0)]) for k in ITEM_SETS}
    common = sorted(set.intersection(*[set(v.index) for v in fam.values()]))
    spa = V.spa_test(V.excess_matrix({k: v.loc[common] for k, v in fam.items()}), n_boot=5000, seed=0)
    out = {"events": events, "timing": timing, "cars": cars, "table": tbl, "diffs": diffs, "per_year": py,
           "spa": spa, "touched_a1": touched, "held_days_a1": held_days,
           "events_per_year": {k: e.index.year.value_counts().sort_index() for k, e in events.items()},
           "held_at_event": {k: int(cars[k]["cars"]["held_a1"].sum()) for k in events},
           "returns": {f"{k}@{c:g}": r.returns for (k, c), r in runs.items()}}
    pd.to_pickle(out, OUT)     # saved BEFORE logging: a logging failure never needs a second run

    # log the pre-registered rows
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(panels)[0], "")
    notes = f"{NOTES} {bench_tag} {FAM}".strip()
    logged = {}
    for (k, c), r in runs.items():
        kind = "rerun" if k == "A1" else ("exploration" if c == 5.0 else "stress")
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, float(c), uni, f"{notes} [{k}@{c:g}]")
        logged[(k, c)] = R.log_trial(row, returns=frame(r))
    n_reg, _ = R.trial_stats()
    a1_5, a1_10 = runs[("A1", 5.0)], runs[("A1", 10.0)]
    bars, summ = {}, {}
    for k in ITEM_SETS:
        r5, r10 = runs[(f"veto-{k}", 5.0)], runs[(f"veto-{k}", 10.0)]
        f = frame(r5)
        s5 = V.summarize(logged[(f"veto-{k}", 5.0)], returns=f["ret"], bench=f["bench"],
                         turnover=r5.result.annual_turnover, cost_bps=10.0)
        summ[k] = s5
        b = {"V1_sharpe_and_cagr_gt_A1_at_5": r5.metrics.sharpe_excess > a1_5.metrics.sharpe_excess
             and r5.metrics.cagr > a1_5.metrics.cagr,
             "V2_sharpe_gt_A1_at_10": r10.metrics.sharpe_excess > a1_10.metrics.sharpe_excess,
             "G1_spa_le_0.10": spa.p_spa_consistent <= 0.10,
             "G2_speed_limit_excess_at_10": bool(s5["speed_limit_excess"].passes),
             "G3_psr_excess_ge_0.80": s5["psr_excess"] >= 0.80, "G3_dsr_gt_0.95": s5["dsr_registry"] > 0.95,
             "G4_sharpe_gt_spy_at_10": r10.metrics.sharpe_excess > r10.bench_metrics.sharpe_excess}
        b = {kk: bool(v) for kk, v in b.items()}
        v_ok = b["V1_sharpe_and_cagr_gt_A1_at_5"] and b["V2_sharpe_gt_A1_at_10"]
        g_ok = all(v for kk, v in b.items() if kk.startswith("G"))
        b["verdict"] = "PASS" if v_ok and g_ok else ("VETO-PROMISING" if v_ok else "FAIL")
        bars[k] = b
    verdict = ("PASS" if any(b["verdict"] == "PASS" for b in bars.values()) else
               "VETO-PROMISING" if any(b["verdict"] == "VETO-PROMISING" for b in bars.values()) else "FAIL")
    out.update({"bars": bars, "summary": summ, "verdict": verdict, "registry_n": n_reg})
    pd.to_pickle(out, OUT)
    report(out)
    return out


def report(out: dict) -> None:
    for k, e in out["events"].items():
        print(f"\n=== item set {k}: {len(e)} events, {e['instrument'].nunique()} names; held by A1 at the shock "
              f"{out['held_at_event'][k]}; A1 names touched {out['touched_a1'][k]}, held-days masked "
              f"{out['held_days_a1'][k]}; timing {out['timing'][k].to_dict()}")
        print("per year " + out["events_per_year"][k].to_dict().__repr__())
        c = out["cars"][k]
        fmt = lambda v: f"{v:+.4f}"  # noqa: E731
        print("CAR vs SPY from s+1 open (gross), all events:\n" + c["all"].to_string(float_format=fmt))
        print("held by A1 at s:\n" + c["held_a1"].to_string(float_format=lambda v: f"{v:+.4f}"))
        print(c["per_year"].to_string(float_format=lambda v: f"{v:+.4f}"))
    print("\n== Portfolios\n" + out["table"].to_string(
        float_format=lambda v: f"{v:+.4f}" if isinstance(v, float) else str(v)))
    print("\n== Veto − A1 (daily)\n" + pd.DataFrame(out["diffs"]).T.to_string(float_format=lambda v: f"{v:+.5f}"))
    print("\n== Per-year return\n" + pd.DataFrame(out["per_year"]).to_string(float_format=lambda v: f"{v:+.4f}"))
    print(f"\n== SPA vs SPY (excess, K=2): p_c {out['spa'].p_spa_consistent:.3f}\n{out['spa'].table}")
    if "bars" in out:
        for k, s in out["summary"].items():
            print(f"\n== Validation {k} (registry N = {out['registry_n']})\n" + json.dumps(
                {kk: (str(v) if not isinstance(v, (int, float, bool)) else v) for kk, v in s.items()}, indent=1,
                default=str))
        print("\n== Bars\n" + json.dumps(out["bars"], indent=1) + f"\n== VERDICT {out['verdict']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("build", "study", "report"), required=True)
    a = ap.parse_args()
    if a.phase == "build":
        build()
    elif a.phase == "study":
        study()
    else:
        report(pd.read_pickle(OUT))


if __name__ == "__main__":
    main()
