"""E-PEAD8K: post-earnings-announcement drift keyed to the 8-K Item 2.02 (DEV 2016–2022 only).

  PYTHONPATH=src .venv/bin/python scripts/explore_pead_8k.py --phase build   # EDGAR only, no returns
  PYTHONPATH=src .venv/bin/python scripts/explore_pead_8k.py --phase study [--no-log]

Spec (frozen before the run): research/prereg/explore_pead_8k.md. "build" reads the cached submissions JSON
of every top-500 issuer (CIK map + predecessors), keeps 8-Ks with Item 2.02 whose issuer instrument is in
the universe within ±7 days (membership only, no returns), and fetches each one's SEC header for
ACCEPTANCE-DATETIME. "study" sets d0, de-duplicates, computes EAR and SUE (dated at the 8-K), the
event-time CAR[d0+2, d0+61] tables by quintile and year, the calendar-time top-quintile portfolios
(5/10 bps vs SPY and the EW universe) and the monthly IC, and logs the registry rows.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest import events as BE
from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import edgar
from alpha_bot.data import events as E
from alpha_bot.strategies.explore_geo import EqualWeightUniverse
from alpha_bot.strategies.explore_pead import (
    HOLD,
    PeadTopQuintile,
    drift_cars,
    ear_table,
    prior_quarter_breakpoints,
    quarter_quintiles,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_events as X  # noqa: E402  (shared universe / price helpers of the event harness)
import explore_friday_8k as F  # noqa: E402  (calendar check, CIK → instrument mapping)

EV = E.EVENTS_CACHE
OUT_EVENTS = EV / "pead_8k_events.pkl"
OUT_RESULTS = EV / "pead_8k_results.pkl"
COST = 0.0010           # 10 bps round trip on CARs
PRE_DAYS = 7
pd.set_option("display.width", 220)


# ------------------------------------------------------------------ build (EDGAR + membership only)
def build() -> pd.DataFrame:
    ud, panels = X.load_universe_dev()
    um, inputs = X.universe_sources(ud, panels)
    uni = panels.universe
    by_cik: dict[int, list[str]] = {}
    for inst, r in um.iterrows():
        for k in edgar.cik_history(int(r["cik"])):
            by_cik.setdefault(k, []).append(inst)
    member_days = {i: uni.index[uni[i].fillna(False).to_numpy(bool)] for i in {x for v in by_cik.values() for x in v}
                   if i in uni.columns}
    pad = pd.Timedelta(days=PRE_DAYS)

    def keep_for(k: int):
        insts = [i for i in by_cik.get(k, []) if i in member_days]

        def keep(ts: pd.Timestamp) -> bool:
            d = ts.normalize()
            for i in insts:
                m = member_days[i]
                j = m.searchsorted(d - pad)
                if j < len(m) and m[j] <= d + pad:
                    return True
            return False
        return keep

    ciks = sorted(by_cik)
    c = E.events_client()
    rows: list[dict] = []
    for n, k in enumerate(ciks):
        subs = E.load_submissions(k, c)
        rows += E.earnings_8k_events_for_cik(k, subs, accept_fn=lambda kk, a: E.fetch_acceptance(c, kk, a),
                                             keep_fn=keep_for(k))
        if n % 50 == 0:
            print(f"[build] {n}/{len(ciks)} issuers, {len(rows)} earnings 8-Ks", flush=True)
    ev = E.clip_events(pd.DataFrame(rows, columns=E.EVENT_COLUMNS))
    pd.to_pickle(ev, OUT_EVENTS)
    print(f"[build] {len(ev)} events → {OUT_EVENTS}")
    return ev


# ------------------------------------------------------------------ study helpers
def quintile_table(d: pd.DataFrame, qcol: str) -> pd.DataFrame:
    rows = []
    for q in range(1, 6):
        x = d.loc[d[qcol] == q]
        mu, t, G = BE.clustered_t(x["car"] - COST, x["month"])
        rows.append({"quintile": q, "n": len(x), "mean_net": mu, "t": t, "median": float((x["car"] - COST).median()),
                     "hit": float((x["car"] - COST > 0).mean()),
                     "mean_signal": float(x[qcol.replace("_q", "")].mean())})
    tb = d[d[qcol].isin([1, 5])]
    diff, t, G = BE.clustered_diff_t(tb["car"], tb[qcol].eq(5), tb["month"])
    rows.append({"quintile": "5-1", "n": len(tb), "mean_net": diff, "t": t})
    return pd.DataFrame(rows).set_index("quintile")


def year_table(d: pd.DataFrame, qcol: str) -> pd.DataFrame:
    return (d.assign(net=d["car"] - COST).groupby(["year", qcol])["net"].mean().unstack(qcol)
            .assign(n=d.groupby("year").size()))


def monthly_excess(r: pd.Series, b: pd.Series) -> dict:
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    mb = (1 + b).groupby(b.index.to_period("M")).prod() - 1
    x = (m - mb).dropna()
    return {"mean_m": float(x.mean()), "t": float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), "months": len(x),
            "ann": float((1 + x.mean()) ** 12 - 1)}


def fmt(t: pd.DataFrame) -> str:
    return t.to_string(float_format=lambda x: f"{x:+.4f}")


# ------------------------------------------------------------------ study
def study(do_log: bool) -> dict:
    ev = pd.read_pickle(OUT_EVENTS)
    ud, panels = X.load_universe_dev()
    cal = panels.index
    F.check_calendar(cal)
    um, _ = X.universe_sources(ud, panels)
    ev["ts_source"] = ev["fields"].map(lambda f: f["ts_source"])
    n_built = len(ev)
    mism = int(sum(abs((f["json_ts"] - t).total_seconds()) > 1 for f, t in
                   zip(ev["fields"], ev["accepted_ts"], strict=True) if f["ts_source"] == "header"))
    print(f"[study] {n_built} earnings 8-Ks; ts source {ev['ts_source'].value_counts().to_dict()}; "
          f"header vs JSON differ > 1s: {mism}")
    fi = F.to_instruments(ev, um)
    fi["d0"] = E.announcement_sessions(fi["accepted_ts"], cal).to_numpy()
    fi = fi.dropna(subset=["d0"])
    uni = panels.universe
    fi["in_universe"] = [bool(uni.at[d, i]) if i in uni.columns and d in uni.index else False
                         for i, d in zip(fi["instrument"], fi["d0"], strict=True)]
    n_mapped, n_in = len(fi), int(fi["in_universe"].sum())
    fi = fi[fi["in_universe"]]
    tod = fi["accepted_ts"] - fi["accepted_ts"].dt.normalize()
    timing = pd.Series(np.select([tod < pd.Timedelta(hours=9, minutes=30), tod < pd.Timedelta(hours=16)],
                                 ["pre_open", "market_hours"], "after_close"), index=fi.index).value_counts()
    n_pre_dedupe = len(fi.drop_duplicates(["cik", "d0"]))
    fi = E.dedupe_announcements(fi)
    n_dedup = len(fi)
    print(f"[study] mapped {n_mapped}; in universe on d0 {n_in}; unique (issuer, d0) {n_pre_dedupe}; "
          f"after 30-day gap rule {len(fi)}; timing {timing.to_dict()}")

    # EAR, SUE, CAR
    fi = fi.join(ear_table(fi, panels.close, panels.benchmark["close"]))
    memo: dict[int, pd.DataFrame] = {}
    sue = []
    for k, t in zip(fi["cik"], fi["accepted_ts"], strict=True):
        if k not in memo:
            memo[k] = E.load_eps_facts(int(k))
        sue.append(E.sue_at_announcement(memo[k], t))
    fi["sue"] = [s["sue"] if s else np.nan for s in sue]
    fi["sue_form"] = [s["form"] if s else None for s in sue]
    bo = pd.DataFrame({"SPY": panels.benchmark["open"]})
    bc = pd.DataFrame({"SPY": panels.benchmark["close"]})
    raw_close = ud.raw_close.loc[: X.DEV_END]
    dc = drift_cars(fi.assign(bench="SPY"), panels.open, panels.close, bo, bc, HOLD, raw_close=raw_close)
    fi = fi.join(dc)
    fi["quarter"] = pd.to_datetime(fi["d0"]).dt.to_period("Q")
    fi["month"] = pd.to_datetime(fi["d0"]).dt.to_period("M").astype(str)
    fi["year"] = pd.to_datetime(fi["d0"]).dt.year
    fi = fi[fi["ear"].notna()].copy()
    fi["ear_q"] = quarter_quintiles(fi["ear"], fi["quarter"])
    fi["sue_q"] = quarter_quintiles(fi["sue"], fi["quarter"])
    fi["ear_bp_prior"] = prior_quarter_breakpoints(fi["ear"], pd.to_datetime(fi["d0"]))
    d = fi[fi["ok"] & fi["car"].notna()].copy()
    print(f"[study] events with EAR {len(fi)} (SUE {int(fi['sue'].notna().sum())}); with CAR {len(d)}; "
          f"CAR drops {fi.loc[~fi['ok'], 'reason'].value_counts().to_dict()}; "
          f"no CAR (past DEV end) {int((fi['ok'] & fi['car'].isna()).sum())}")
    by_year = d.groupby("year").agg(n=("car", "size"), with_sue=("sue", "count"))
    print("events with CAR by year:\n" + by_year.to_string())
    out: dict = {"events": fi, "n_built": n_built, "ts_mismatch": mism,
                 "ts_source": ev["ts_source"].value_counts().to_dict(), "timing": timing.to_dict(),
                 "counts": {"mapped": n_mapped, "in_universe": n_in, "unique": n_pre_dedupe, "deduped": n_dedup,
                            "with_ear": len(fi), "with_car": len(d)}}

    tabs = {}
    tabs["ear"] = quintile_table(d, "ear_q")
    tabs["sue"] = quintile_table(d[d["sue_q"].notna()], "sue_q")
    ds = d[d["sue"].notna()].copy()
    ds["ear_q"] = quarter_quintiles(ds["ear"], ds["quarter"])
    tabs["ear_on_sue_events"] = quintile_table(ds, "ear_q")
    dp = d.assign(ear_qp=np.where(d["ear"] >= d["ear_bp_prior"], 5, np.where(d["ear_bp_prior"].notna(), 0, np.nan)))
    tp = dp[dp["ear_qp"] == 5]
    tabs["ear_top_prior_bp"] = BE.clustered_t(tp["car"] - COST, tp["month"]) + (len(tp),)
    for k in ("ear", "sue", "ear_on_sue_events"):
        print(f"\n=== CAR[d0+2,d0+61] vs SPY, net 10 bps, by {k} quintile (clustered by month):\n" + fmt(tabs[k]))
    print(f"\nEAR top quintile by prior-quarter breakpoint (portfolio rule): mean {tabs['ear_top_prior_bp'][0]:+.4f} "
          f"t={tabs['ear_top_prior_bp'][1]:.2f} n={tabs['ear_top_prior_bp'][3]}")
    yt = {"ear": year_table(d, "ear_q"), "sue": year_table(d[d["sue_q"].notna()], "sue_q")}
    for k, v in yt.items():
        print(f"\nper-year mean net CAR by {k} quintile:\n" + fmt(v))
    out.update(tables=tabs, year_tables=yt)

    verdicts = {}
    for k in ("ear", "sue"):
        top = tabs[k].loc[5]
        if top["n"] < 500:
            verdicts[k] = "inconclusive"
        else:
            verdicts[k] = "pass" if (top["mean_net"] > 0 and top["t"] >= 2.0) else "fail"
    out["bars"] = verdicts
    print(f"\n[bars] event-time top quintile: {verdicts}")

    # ---------------------------------------------------------- calendar-time portfolios + IC
    p = panels
    p.meta = {**p.meta, "calendar": p.index}
    p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
    events = fi[["instrument", "d0", "sue", "accepted_ts"]].rename(columns={"accepted_ts": "accepted"})
    fund = {"events": events}
    port = {}
    for sig in ("ear", "sue"):
        s = PeadTopQuintile(signal=sig)
        for bps in (5.0, 10.0):
            run = R.run_dev(s, p, fundamentals=fund, slippage_bps=bps, log=False)
            start = run.equity.index[0]
            ew = R.run_dev(EqualWeightUniverse(), p, slippage_bps=bps, start=start, log=False)
            r, b, e = run.returns, run.bench_equity.pct_change().dropna(), ew.returns
            r_, e_ = r.align(e, join="inner")
            x = (r - b.reindex(r.index)).dropna()
            sk, ku = R.return_moments(x)
            port[(sig, bps)] = {
                "run": run, "start": start, "sharpe": run.metrics.sharpe, "cagr": run.metrics.cagr,
                "max_dd": run.metrics.max_drawdown, "alpha": run.metrics.alpha, "beta": run.metrics.beta,
                "spy_sharpe": run.bench_metrics.sharpe, "spy_cagr": run.bench_metrics.cagr,
                "ew_sharpe": ew.metrics.sharpe, "ew_cagr": ew.metrics.cagr,
                "turnover": run.result.annual_turnover, "mean_daily_excess": float(x.mean()),
                "psr_excess": R.probabilistic_sharpe(R.sharpe_per_period(x), len(x), sk, ku),
                "vs_spy_m": monthly_excess(r, b), "vs_ew_m": monthly_excess(r_, e_),
                "per_year": R.per_year_metrics(run.equity, run.bench_equity).assign(
                    ew_return=lambda t, e=ew: [float((1 + e.returns[e.returns.index.year == y]).prod() - 1)
                                               for y in t["year"]]),
                "avg_names": float((run.result.weights > 0).sum(axis=1).mean()),
            }
            q = port[(sig, bps)]
            print(f"\n=== portfolio {sig} top quintile @ {bps:.0f} bps from {start.date()}: Sharpe {q['sharpe']:.3f} "
                  f"(SPY {q['spy_sharpe']:.3f}, EW {q['ew_sharpe']:.3f}); CAGR {q['cagr']:+.4f} "
                  f"(SPY {q['spy_cagr']:+.4f}, EW {q['ew_cagr']:+.4f}); "
                  f"maxDD {q['max_dd']:.3f}; alpha {q['alpha']}, beta {q['beta']}; "
                  f"turnover {q['turnover']:.2f}/yr; avg names {q['avg_names']:.0f}; PSR excess {q['psr_excess']:.3f}")
            print(f"  monthly excess vs SPY {q['vs_spy_m']}; vs EW {q['vs_ew_m']}")
            print(fmt(q["per_year"]))
    out["portfolio"] = {k: {kk: vv for kk, vv in v.items() if kk != "run"} for k, v in port.items()}
    ics = {}
    for sig in ("ear", "sue"):
        res = V.strategy_ic(PeadTopQuintile(signal=sig), p, fund, lags=(1, 2, 3))
        ics[sig] = res
        print(f"\n=== IC {sig}:\n{res}")
    out["ic"] = {k: (v.summary, v.by_year) for k, v in ics.items()}

    pe = port[("ear", 10.0)]
    if verdicts["ear"] == "pass" and pe["mean_daily_excess"] > 0:
        verdict = "PROMISING (earns a confirmation pre-registration only)"
    elif verdicts["ear"] == "pass":
        verdict = "PARTIAL (event-time bar only)"
    elif verdicts["ear"] == "inconclusive":
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NOT PROMISING"
    out["verdict"] = verdict
    print(f"\nVERDICT: {verdict}")

    if do_log:
        te, ts_ = tabs["ear"], tabs["sue"]
        ic1 = {k: (v.summary.loc[1, "mean_ic"], v.summary.loc[1, "t_stat"]) for k, v in ics.items()}
        ev_note = (f"prereg research/prereg/explore_pead_8k.md; verdict {verdict}; event-time CAR[d0+2,d0+61] vs SPY "
                   f"net 10bps: EAR Q5 {te.loc[5, 'mean_net']:+.4f} t={te.loc[5, 't']:.2f} n={int(te.loc[5, 'n'])}, "
                   f"Q1 {te.loc[1, 'mean_net']:+.4f} t={te.loc[1, 't']:.2f}, 5-1 {te.loc['5-1', 'mean_net']:+.4f} "
                   f"t={te.loc['5-1', 't']:.2f}; SUE Q5 {ts_.loc[5, 'mean_net']:+.4f} t={ts_.loc[5, 't']:.2f} "
                   f"n={int(ts_.loc[5, 'n'])}, 5-1 {ts_.loc['5-1', 'mean_net']:+.4f} t={ts_.loc['5-1', 't']:.2f}; "
                   f"IC lag1 EAR {ic1['ear'][0]:+.4f} (t={ic1['ear'][1]:.2f}), SUE {ic1['sue'][0]:+.4f} "
                   f"(t={ic1['sue'][1]:.2f})")
        for (sig, bps), q in port.items():
            run = q["run"]
            notes = (f"{ev_note}; portfolio {sig} @ {bps:.0f}bps: monthly excess vs SPY {q['vs_spy_m']['mean_m']:+.4f} "
                     f"(t={q['vs_spy_m']['t']:.2f}), vs EW {q['vs_ew_m']['mean_m']:+.4f} (t={q['vs_ew_m']['t']:.2f}), "
                     f"PSR excess {q['psr_excess']:.3f}")
            R.log_trial(R._metrics_row(f"EPEAD8K_{sig}_top_q", dict(run.params), "exploration" if bps == 5.0
                                       else "stress", run.equity, run.bench_equity, run.metrics, run.bench_metrics,
                                       run.result, bps, "alpaca_top500", notes),
                        returns=pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna())
        print("[log] 4 registry rows written")
    pd.to_pickle(out, OUT_RESULTS)
    print(f"saved {OUT_RESULTS}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["build", "study"], required=True)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    build() if a.phase == "build" else study(not a.no_log)


if __name__ == "__main__":
    main()
