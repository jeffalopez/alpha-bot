"""EAP-1: earnings-announcement premium on PREDICTED 8-K Item 2.02 dates, run ONCE (research/prereg/explore_eap_8k.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_eap_8k.py --phase build    # EDGAR dates only, no prices
  PYTHONPATH=src .venv/bin/python scripts/explore_eap_8k.py --phase study [--no-log]

"build" reads the (cached) submissions JSON of every CIK mapped to a top-500 v2 instrument, keeps 8-Ks with Item
2.02 accepted 2015-01-01 → 2022-12-31 (JSON acceptance time), sets d0 and de-duplicates. "study" predicts each
next-year session P = first session ≥ d0 + 364 days, maps it to the instrument listed 21 days before P, runs the
event-time screen, the 5-config portfolio family at 5 bps (+ base at 10/20 bps and the per-name spread model),
SPA/PBO/DSR/speed limit, the descriptive EW comparison, hit rate and the "oracle" table, then logs 9 rows.
Never touches the holdout.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest import costs as C
from alpha_bot.backtest import events as BE
from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import edgar
from alpha_bot.data import events as E
from alpha_bot.strategies.explore_eap import EapWindow, predict_sessions, rule_sessions, window_rows
from alpha_bot.strategies.explore_geo import EqualWeightUniverse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_theme_mom as TM  # noqa: E402  (TM-1 panel loader and ticker → CIK chains)

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT_EVENTS = CACHE / "explore" / "eap_8k_realized.pkl"
OUT = CACHE / "explore" / "eap_8k_results.pkl"
START_8K = pd.Timestamp("2015-01-01")
DEV_END = pd.Timestamp("2022-12-30")
COST_RT = 0.0010
MAP_LEAD = pd.Timedelta(days=21)
BASE = {"pre": 10, "post": 1}
CFG = {"EAP-base": BASE, "EAP-pre8": {"pre": 8, "post": 1}, "EAP-pre12": {"pre": 12, "post": 1},
       "EAP-post0": {"pre": 10, "post": 0}, "EAP-post2": {"pre": 10, "post": 2}}
NOTES = "EAP-1 pre-registered exploration (research/prereg/explore_eap_8k.md)"
pd.set_option("display.width", 220)


# ------------------------------------------------------------------ data
def add_spy(panels: Panels) -> Panels:
    """SPY as a tradeable column from the (dividend-patched) benchmark bars."""
    pt, _ = R._total_return_benchmark(panels, "")
    b = pt.benchmark.reindex(panels.index)
    f = {k: getattr(panels, k).assign(SPY=b[k]) for k in ("open", "high", "low", "close", "volume")}
    uni = panels.universe.assign(SPY=False) if panels.universe is not None else None
    return Panels(**f, universe=uni, benchmark=panels.benchmark, meta=dict(panels.meta))


def load():
    panels, uni, delist = TM.load()
    if "SPY" in panels.symbols:
        raise RuntimeError("universe already has SPY")
    return add_spy(panels), uni + "+SPY(fill)", delist


def instrument_spans(panels: Panels) -> dict[int, list[tuple[str, pd.Timestamp, pd.Timestamp]]]:
    syms = [s for s in panels.symbols if s not in ("CASH", "SPY")]
    chains, _ = TM.cik_chains(syms)
    v = panels.close[syms].notna()
    first, last = v.idxmax(), v[::-1].idxmax()
    by: dict[int, list] = {}
    for s, ch in chains.items():
        ks = {kk for k in ch for kk in edgar.cik_history(int(k))}
        for k in ks:
            by.setdefault(int(k), []).append((s, first[s], last[s]))
    return by


# ------------------------------------------------------------------ build (EDGAR dates only)
def build() -> pd.DataFrame:
    panels, _, _ = load()
    by = instrument_spans(panels)
    c = E.events_client()
    sess = rule_sessions()
    rows = []
    for n, k in enumerate(sorted(by)):
        subs = E.load_submissions(k, c, start=START_8K)
        s = subs[(subs["form"] == "8-K") & (subs["accepted_ts"] >= START_8K)
                 & (subs["accepted_ts"] < E.INDEX_END + pd.Timedelta(days=1))]
        s = s[s["items"].map(lambda x: E.EARNINGS_ITEM in E.parse_items(x)).astype(bool)]
        rows += [{"cik": k, "accepted_ts": t, "accession": a} for t, a in zip(s["accepted_ts"], s["accession"],
                                                                                strict=True)]
        if n % 200 == 0:
            print(f"[build] {n}/{len(by)} CIKs, {len(rows)} 8-K 2.02", flush=True)
    ev = pd.DataFrame(rows).dropna(subset=["accepted_ts"])
    ev["d0"] = E.announcement_sessions(ev["accepted_ts"], sess).to_numpy()
    ev = E.dedupe_announcements(ev.dropna(subset=["d0"]))
    if (ev["accepted_ts"] >= pd.Timestamp("2023-01-01")).any():
        raise R.HoldoutViolation("2023+ filing in the realized table")
    pd.to_pickle(ev, OUT_EVENTS)
    print(f"[build] {len(ev)} realized announcements ({ev['d0'].min().date()} → {ev['d0'].max().date()}) → "
          f"{OUT_EVENTS}")
    return ev


def map_instrument(ev: pd.DataFrame, by: dict, date_col: str, lead: pd.Timedelta) -> pd.DataFrame:
    rows = []
    for r in ev.itertuples(index=False):
        d = pd.Timestamp(getattr(r, date_col)) - lead
        for inst, a, b in by.get(int(r.cik), []):
            if a - pd.Timedelta(days=5) <= d <= b:
                rows.append({**r._asdict(), "instrument": inst})
                break
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ event-time
def event_table(win: pd.DataFrame, panels: Panels, ew_ret: pd.Series) -> pd.DataFrame:
    """Per window (instrument, entry, last): AR vs SPY and vs EW, close(entry) → close(last ≤ window end)."""
    idx = panels.index
    close = panels.close
    spy = panels.close["SPY"].to_numpy(float)
    ewl = (1 + ew_ret.reindex(idx).fillna(0.0)).cumprod().to_numpy()
    uni = panels.universe
    cpos = {c: i for i, c in enumerate(close.columns)}
    cv = close.to_numpy(float)
    out = []
    for r in win.itertuples(index=False):
        k = cpos.get(r.instrument)
        if k is None or r.entry not in idx:
            continue
        i0 = idx.get_loc(r.entry)
        if r.instrument not in uni.columns or not bool(uni.iat[i0, uni.columns.get_loc(r.instrument)]):
            continue
        i1 = min(int(idx.searchsorted(r.last, side="right")) - 1, len(idx) - 1)
        if i1 <= i0 or not np.isfinite(cv[i0, k]):
            continue
        seg = cv[i0: i1 + 1, k]
        j = np.where(np.isfinite(seg))[0][-1]           # last available close inside the window
        rs = seg[j] / seg[0] - 1
        rb = spy[i0 + j] / spy[i0] - 1
        re = ewl[i0 + j] / ewl[i0] - 1
        out.append({"instrument": r.instrument, "entry": r.entry, "P": r.P, "ar_spy": rs - rb, "ar_ew": rs - re,
                    "complete": bool(j == i1 - i0), "month": str(pd.Timestamp(r.P).to_period("M"))})
    return pd.DataFrame(out)


def screen(t: pd.DataFrame, col: str) -> dict:
    mu, tt, G = BE.clustered_t(t[col] - COST_RT, t["month"])
    yr = t.assign(net=t[col] - COST_RT, y=pd.to_datetime(t["P"]).dt.year).groupby("y")["net"].agg(["mean", "size"])
    return {"n": len(t), "mean_net": mu, "t": tt, "clusters": G, "hit": float((t[col] - COST_RT > 0).mean()),
            "by_year": yr.round(5).to_dict("index")}


def hit_rate(pred: pd.DataFrame, real: pd.DataFrame, sess: pd.DatetimeIndex) -> dict:
    pos = {d: i for i, d in enumerate(sess)}
    g = {k: np.array([pos[d] for d in v]) for k, v in real.groupby("cik")["d0"]}
    diffs = []
    for k, P in zip(pred["cik"], pred["P"], strict=True):
        a = g.get(k)
        if a is None or P not in pos:
            diffs.append(np.nan)
            continue
        dd = a - pos[P]
        dd = dd[np.abs(dd) <= 30]
        diffs.append(float(dd[np.argmin(np.abs(dd))]) if len(dd) else np.nan)
    d = pd.Series(diffs)
    return {"n": len(d), "share_with_actual_within_30_sessions": float(d.notna().mean()),
            "within_0": float((d == 0).mean()), "within_1": float((d.abs() <= 1).mean()),
            "within_3": float((d.abs() <= 3).mean()), "within_window_base": float(d.between(-10, 1).mean()),
            "median_abs": float(d.abs().median())}


# ------------------------------------------------------------------ study
def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def study(do_log: bool) -> dict:
    real = pd.read_pickle(OUT_EVENTS)
    panels, uni, delist = load()
    TM_cal = panels.index
    sess = rule_sessions()
    dev_sess = sess[(sess >= TM_cal[0]) & (sess <= TM_cal[-1])]
    assert dev_sess.equals(TM_cal), "NYSE rule calendar disagrees with the panel sessions"
    by = instrument_spans(panels)
    pred = real[["cik", "d0"]].rename(columns={"d0": "d0_prev"}).copy()
    pred["P"] = predict_sessions(pred["d0_prev"], sess).to_numpy()
    pred = pred.dropna(subset=["P"])
    pred = pred[(pred["P"] >= TM_cal[0]) & (pred["P"] <= DEV_END)].reset_index(drop=True)
    pred = map_instrument(pred, by, "P", MAP_LEAD)
    print(f"[study] realized {len(real)}; predicted in DEV and mapped {len(pred)}; universe {uni}")
    hr = hit_rate(pred, real, sess)
    print(f"[study] prediction vs actual: {hr}")
    fp = pred[["instrument", "P"]].copy()
    fp.index = pd.DatetimeIndex(fp["P"], name="date")      # dated frame so run_dev can hard-clip it to DEV
    fund = {"pred": fp}

    # EW universe daily return (descriptive comparator and AR vs EW)
    ew5 = R.run_dev(EqualWeightUniverse(), panels, start=None, slippage_bps=5.0, log=False, universe=uni)
    ew_ret = ew5.returns

    # (1) event-time screen
    win = window_rows(pred, sess, BASE["pre"], BASE["post"])
    et = event_table(win, panels, ew_ret)
    scr = {"spy": screen(et, "ar_spy"), "ew": screen(et, "ar_ew"), "complete_share": float(et["complete"].mean())}
    real_m = map_instrument(real.rename(columns={"d0": "P"})[["cik", "P"]], by, "P", MAP_LEAD)
    real_m = real_m[(real_m["P"] >= TM_cal[0]) & (real_m["P"] <= DEV_END)]
    et_or = event_table(window_rows(real_m, sess, BASE["pre"], BASE["post"]), panels, ew_ret)
    oracle = {"spy": screen(et_or, "ar_spy"), "ew": screen(et_or, "ar_ew")}
    screen_pass = bool(scr["spy"]["mean_net"] > 0 and scr["spy"]["t"] >= 2.0 and scr["spy"]["n"] >= 2000)
    print("\n== Event-time screen (predicted windows, net 10 bps RT)\n" + json.dumps(scr, indent=1, default=str))
    print("\n== Oracle (actual d0, NOT tradeable)\n" + json.dumps(oracle, indent=1, default=str))

    # (2) portfolios
    runs: dict[tuple[str, str], R.DevRun] = {}
    for k, p in CFG.items():
        runs[(k, "5")] = R.run_dev(EapWindow(**p), panels, fundamentals=fund, start="auto", slippage_bps=5.0,
                                   log=False, universe=uni)
        print(f"ran {k} @5", flush=True)
    spread = C.range_cost_bps(panels.high, panels.low, panels.close, k=0.10, window=21, floor_bps=5.0)
    spread = spread.fillna(5.0).clip(lower=5.0)
    for bps in (10.0, 20.0):
        runs[("EAP-base", f"{bps:g}")] = R.run_dev(EapWindow(**BASE), panels, fundamentals=fund, start="auto",
                                                  slippage_bps=bps, log=False, universe=uni)
    runs[("EAP-base", "spread")] = R.run_dev(EapWindow(**BASE), panels, fundamentals=fund, start="auto",
                                            slippage_bps=5.0, log=False, universe=uni, slippage_panel=spread)
    w0 = runs[("EAP-base", "5")].equity.index[0]
    ew_same = R.run_dev(EqualWeightUniverse(), panels, start=w0, slippage_bps=5.0, log=False, universe=uni)
    rows = {}
    for (k, c), r in list(runs.items()) + [(("EW-universe", "5"), ew_same)]:
        f = frame(r)
        d = f["ret"] - f["bench"]
        rows[f"{k}@{c}"] = {
            "sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr, "max_dd": r.metrics.max_drawdown,
            "spy_dd": r.bench_metrics.max_drawdown, "vol": r.metrics.volatility, "beta": r.metrics.beta,
            "turnover": r.result.annual_turnover,
            "psr_excess_spy": R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), *R.return_moments(d)),
            "ann_excess_vs_spy": float(d.mean() * 252), "te": float(d.std() * np.sqrt(252)),
            "spy_weight_avg": float(r.result.weights["SPY"].mean()) if "SPY" in r.result.weights else 0.0,
            "avg_cost_bps": float(R.average_cost_bps(r.result))}
    tbl = pd.DataFrame(rows).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    print(f"window {w0.date()} → {runs[('EAP-base', '5')].equity.index[-1].date()}")
    b = frame(runs[("EAP-base", "5")])
    e = frame(ew_same)
    vs_ew = (b["ret"] - e["ret"].reindex(b.index)).dropna()
    vs_ew_stats = {"ann": float(vs_ew.mean() * 252), "t": float(vs_ew.mean() / vs_ew.std() * np.sqrt(len(vs_ew)))}
    print(f"EAP-base − EW universe (daily, 5 bps both): {vs_ew_stats}")
    per_year = R.per_year_metrics(runs[("EAP-base", "5")].equity, runs[("EAP-base", "5")].bench_equity)
    print("\n== Per year EAP-base\n" + per_year.to_string(float_format=lambda x: f"{x:+.4f}"))

    # (3) SPA / PBO
    fam = {k: frame(runs[(k, "5")]) for k in CFG}
    common = sorted(set.intersection(*[set(v.index) for v in fam.values()]))
    fam = {k: v.loc[common] for k, v in fam.items()}
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    pbo = V.pbo(pd.DataFrame({k: v["ret"] for k, v in fam.items()}))
    print(f"\n== SPA (excess, K={len(fam)}): {spa}\n== PBO: {pbo}")

    out = {"hit_rate": hr, "screen": scr, "oracle": oracle, "screen_pass": screen_pass, "table": tbl,
           "per_year": per_year, "spa": spa, "pbo": pbo, "vs_ew": vs_ew_stats, "n_pred": len(pred),
           "n_real": len(real), "returns": {f"{k}@{c}": r.returns for (k, c), r in runs.items()}}
    if not do_log:
        pd.to_pickle(out, OUT)
        print("--no-log: nothing logged")
        return out

    # (4) log 9 rows, then verdict
    _, bench_tag = R._total_return_benchmark(R.clip_to_dev(panels)[0], "")
    notes = f"{NOTES} {bench_tag}".strip()
    R.log_trial({"strategy": "eap_8k_window_event_screen", "params": {**BASE, "cost_rt_bps": 10, "bench": "SPY"},
                 "kind": "exploration", "period_start": str(pd.to_datetime(et["P"]).min().date()),
                 "period_end": str(pd.to_datetime(et["P"]).max().date()), "n_obs": int(scr["spy"]["n"]),
                 "universe": uni,
                 "notes": (f"EAP-1 event-time screen: mean net AR vs SPY {scr['spy']['mean_net']:+.5f} clustered t "
                           f"{scr['spy']['t']:+.2f} (G {scr['spy']['clusters']}); vs EW {scr['ew']['mean_net']:+.5f} "
                           f"t {scr['ew']['t']:+.2f}; bar → {'PASS' if screen_pass else 'FAIL'}; no Sharpe")})
    logged = {}
    for (k, c), r in runs.items():
        kind = "exploration" if (k, c) == ("EAP-base", "5") else ("plateau" if c == "5" else "stress")
        bps = 5.0 if c == "5" else (float(c) if c != "spread" else round(R.average_cost_bps(r.result), 3))
        tag = f"[{k}{'' if c == '5' else ' @' + c}]"
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, bps, uni, f"{notes} {tag} [family:eap_8k]")
        logged[(k, c)] = R.log_trial(row, returns=frame(r))
    n, _ = R.trial_stats()
    r = runs[("EAP-base", "5")]
    f = frame(r)
    s5 = V.summarize(logged[("EAP-base", "5")], returns=f["ret"], bench=f["bench"],
                     turnover=r.result.annual_turnover, cost_bps=10.0)
    b20 = runs[("EAP-base", "20")]
    bars = {
        "event_screen": screen_pass,
        "psr_excess_ge_0.80": s5["psr_excess"] >= 0.80,
        "dsr_gt_0.95": s5["dsr_registry"] > 0.95,
        "spa_c_le_0.10": spa.p_spa_consistent <= 0.10,
        "speed_limit_excess": s5["speed_limit_excess"].passes,
        "bhy_excess_sharpe_gt_0": s5.get("sharpe_excess_hl_bhy", -1) > 0,
        "sharpe_xtbill_gt_spy_at_20": b20.metrics.sharpe_excess > b20.bench_metrics.sharpe_excess,
        "pbo_lt_0.5": pbo.pbo < 0.5,
        "plateau_neighbours_psr_ge_0.70": bool((tbl.loc[[f"{k}@5" for k in CFG if k != "EAP-base"],
                                                        "psr_excess_spy"] >= 0.70).all()),
    }
    bars["PASS"] = all(bool(v) for v in bars.values())
    print(f"\n== Validation (N = {n})\n" + json.dumps({k: (str(v) if not isinstance(v, (int, float, bool)) else v)
                                                      for k, v in s5.items()}, indent=1, default=str)
          + "\n== Bars\n" + json.dumps({k: bool(v) for k, v in bars.items()}, indent=1))
    out.update({"bars": bars, "summary": s5, "registry_n": n})
    pd.to_pickle(out, OUT)
    print(f"saved {OUT}; registry N {n}")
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
