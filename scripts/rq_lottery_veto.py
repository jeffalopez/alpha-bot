"""LOT-1 `lottery-veto`: run the pre-registered lottery-veto exploration ONCE on DEV
(research/prereg/lottery-veto.md; spec research/topics/behavioral-psychology.md → H2).

  PYTHONPATH=src .venv/bin/python scripts/rq_lottery_veto.py inputs [--dir D]   # market caps only, no returns
  PYTHONPATH=src .venv/bin/python scripts/rq_lottery_veto.py dry [--dir D]      # eligibility counts, no returns
  PYTHONPATH=src .venv/bin/python scripts/rq_lottery_veto.py run [--dir D]      # ONCE: computes, then logs 13 rows

Universes: (A) point-in-time top-500 v2 (Alpaca, EDGAR dead tickers, −30% delisting haircut), flat 5 bps
(stress 10); (B) ranks 501–2000 of the top-2000 v2 build, SM-1's per-name range cost (k 0.10, floor 15 bps;
stress 2×). Market caps = XBRL shares (filed ≤ d − 1) × raw close on d (`round2.build_stmom_inputs`).
Common window: first decision at the close of 2016-04-29 → 2022-12-30; SPY total return on the same dates.
Everything is computed first; registry rows are written only at the end. Never touches 2023+.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import costs as K
from alpha_bot.backtest import research as R
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import edgar
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.stock_inputs import base_ticker
from alpha_bot.data.universe import load_universe, month_end_sessions
from alpha_bot.strategies.round2 import build_stmom_inputs, share_events
from alpha_bot.strategies.rq_lottery_veto import CapWeightUniverse, LotteryVeto, veto_sets

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))        # read-only inputs (main checkout's caches)
CIK_SOURCE = CACHE / "explore" / "smallmid" / "inputs.pkl"        # resolve_ciks on the 2026-10-30 top-2000 snapshot
DEFAULT_DIR = Path(os.environ.get("LOTTERY_VETO_DIR", "/tmp/lottery_veto"))
START = pd.Timestamp("2016-04-29")
DEV_END = R.DEV[1]
BAND = 0.0001
NW_LAGS = 3
COST_K, COST_FLOOR, COST_WINDOW = 0.10, 15.0, 21
RANK_LO, RANK_HI = 501, 2000
NOTES = "LOT-1 prereg lottery-veto.md (family lottery_veto); common window from 2016-04-29; band 0.0001"


# ====================================================================== data
def _cik_maps(symbols) -> tuple[dict[str, int], set[str]]:
    meta = pd.read_pickle(CIK_SOURCE)["meta"]
    cmap = meta["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items() if i in set(symbols)}
    return cik_of, set(meta["financial"]) & set(symbols)


def _mcap(panels, raw_close: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    bulk = BulkBars(cache_dir=CACHE, log=lambda m: None)
    bases = sorted({base_ticker(s) for s in panels.symbols})
    raw = bulk.fetch(bases, ALPACA_HISTORY_START, DEV_END.date(), adjustment="raw")
    rv = {}
    for s in panels.symbols:
        b = raw.get(base_ticker(s))
        if b is None or b.empty:
            continue
        v = b["volume"].reindex(panels.index)
        rv[s] = v.where(raw_close[s].reindex(panels.index).notna()) if s in raw_close.columns else v
    raw_vol = pd.DataFrame(rv, index=panels.index)
    cik_of, financial = _cik_maps(panels.symbols)
    by_cik: dict[int, pd.DataFrame] = {}
    for k in sorted(set(cik_of.values())):
        js = [json.loads(p.read_text()) for c in edgar.cik_history(k)
              if (p := CACHE / "edgar" / "companyfacts" / f"CIK{c:010d}.json").exists()]
        ev = share_events(js)
        by_cik[k] = ev[ev["filed"] <= DEV_END]                       # DEV only: nothing filed after 2022
    events = {i: by_cik[k] for i, k in cik_of.items()}
    dates = month_end_sessions(panels.index)
    f, stats = build_stmom_inputs(panels, raw_close.reindex(panels.index), raw_vol, events, financial, dates)
    return f["mcap"], {"with_cik": len(cik_of), "shares_used": stats["used"],
                       "jump_dropped": len(stats["jump_dropped"]), "mcap_dropped": len(stats["mcap_dropped"])}


def load_a():
    ud = load_universe(500, tag="v2")
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    panels, delist = apply_delisting_haircut(panels, raw_close)
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    return panels, raw_close, uni


def load_b():
    from alpha_bot.data import delisted
    from alpha_bot.strategies.smallmid import rank_band_mask
    ud = load_universe(2000, tag="v2_2000")
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    band = rank_band_mask(ud.ranks, panels.index, RANK_LO, RANK_HI)
    panels.universe = band.reindex(columns=ud.panels.close.columns, fill_value=False) & ud.panels.universe.reindex(
        panels.index)
    raw_close = ud.raw_close.loc[: panels.index[-1]]

    def reason(inst, last):
        try:
            return delisted.end_reason(inst, last)
        except Exception:  # noqa: BLE001 - a lookup failure must not stop the run; treated as no evidence
            return None
    panels, _ = apply_delisting_haircut(panels, raw_close, end_reason=reason)
    uni = f"alpaca_top2000v2_ranks{RANK_LO}-{RANK_HI}_mdv60_px5_{ud.info.get('end', '')}+haircut30edgar"
    return panels, raw_close, uni


def phase_inputs(d: Path) -> None:
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    d.mkdir(parents=True, exist_ok=True)
    for tag, loader in (("a", load_a), ("b", load_b)):
        p = d / f"mcap_{tag}.pkl"
        if p.exists():
            print(f"{p} exists; kept")
            continue
        panels, raw_close, uni = loader()
        m, info = _mcap(panels, raw_close)
        if m.index.max() > DEV_END:
            raise RuntimeError("mcap panel reaches the holdout")
        pd.to_pickle({"mcap": m, "info": info, "universe": uni}, p)
        print(f"[inputs] {tag}: {uni} {m.shape} {info}")


def datasets(d: Path):
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    out = {}
    for tag, loader in (("a", load_a), ("b", load_b)):
        panels, _, uni = loader()
        m = pd.read_pickle(d / f"mcap_{tag}.pkl")["mcap"]
        out[tag] = (panels, {"mcap": m.loc[:DEV_END]}, uni)
    return out


# ====================================================================== configs (frozen by the prereg)
CONFIGS = {   # label: (dataset, class, params, cost)
    "i_max5_top500": ("a", LotteryVeto, {"signal": "max5"}, "flat"),
    "ii_st_top500": ("a", LotteryVeto, {"signal": "st"}, "flat"),
    "iii_max5_r501_2000": ("b", LotteryVeto, {"signal": "max5"}, "range"),
}
COMPARATORS = {"cw_top500": ("a", CapWeightUniverse, {"signal": "max5"}, "flat"),
               "cw_r501_2000": ("b", CapWeightUniverse, {"signal": "max5"}, "range")}
COMP_OF = {"i_max5_top500": "cw_top500", "ii_st_top500": "cw_top500", "iii_max5_r501_2000": "cw_r501_2000"}


def phase_dry(d: Path) -> None:
    ds = datasets(d)
    for lab, (tag, cls, params, _) in {**CONFIGS, **COMPARATORS}.items():
        panels, fund, _ = ds[tag]
        s = cls(**params)
        dec = pd.DatetimeIndex([x for x in month_end_sessions(panels.index) if x >= START])
        sc = s.raw_scores(panels).reindex(dec)
        el = s.eligible(panels, fund, dec) & sc.notna()
        uni_n = panels.universe.reindex(dec).sum(axis=1)
        print(f"{lab}: decisions {len(dec)} from {dec[0].date()}; universe members median {uni_n.median():.0f}; "
              f"eligible (mcap+score) median {el.sum(axis=1).median():.0f}, min {el.sum(axis=1).min():.0f}")
    a_max = LotteryVeto(signal="max5").raw_scores(ds["a"][0]).notna()
    a_st = LotteryVeto(signal="st").raw_scores(ds["a"][0]).notna()
    print(f"ST and MAX5 availability identical on (A): {bool((a_max == a_st).to_numpy().all())}")
    print("dry run: no return statistics computed, nothing logged")


# ====================================================================== run (ONCE)
def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def psr_of(x: pd.Series) -> float:
    x = x.dropna()
    return R.probabilistic_sharpe(R.sharpe_per_period(x), len(x), *R.return_moments(x))


def phase_run(d: Path) -> None:
    out_path = d / "results.pkl"
    if out_path.exists():
        raise RuntimeError(f"{out_path} exists: LOT-1 was already run once")
    pd.set_option("display.width", 220)
    ds = datasets(d)
    cost_panels = {}
    pb = ds["b"][0]
    cost_panels["b"] = K.range_cost_bps(pb.high, pb.low, pb.close, k=COST_K, floor_bps=COST_FLOOR, window=COST_WINDOW)

    # ---------------------------------------------------------------- (1) IC first (one per variant)
    ics = {}
    for lab, (tag, cls, params, _) in CONFIGS.items():
        panels, fund, _ = ds[tag]
        s = cls(**params)
        dec = pd.DatetimeIndex([x for x in month_end_sessions(panels.index) if x >= START])
        sc = s.scores(panels).reindex(dec).where(s.eligible(panels, fund, dec))
        ic = V.cross_sectional_ic(sc, panels.open, universe=panels.universe, lags=(1,), horizon=1)
        s1, x = ic.summary.loc[1], ic.ic[1].dropna()
        t_nw = V.newey_west_t(x, NW_LAGS)
        ics[lab] = {"mean_ic": float(s1["mean_ic"]), "t": float(s1["t_stat"]), "t_nw3": float(t_nw),
                    "months": int(s1["months"]), "hit": float(s1["hit_rate"]),
                    "pass": bool(s1["mean_ic"] > 0 and s1["t_stat"] >= 2 and t_nw >= 2),
                    "start": str(sc.index[0].date()), "end": str(sc.index[-1].date())}
        print(f"IC {lab}: {ics[lab]}", flush=True)

    # ---------------------------------------------------------------- (2) portfolios
    runs: dict[tuple[str, str], R.DevRun] = {}
    for lab, (tag, cls, params, cost) in {**CONFIGS, **COMPARATORS}.items():
        panels, fund, uni = ds[tag]
        for lvl in ("base", "stress"):
            kw = {}
            if cost == "flat":
                kw["slippage_bps"] = 5.0 if lvl == "base" else 10.0
            else:
                kw["slippage_bps"] = 5.0
                kw["slippage_panel"] = K.scaled(cost_panels[tag], 1.0 if lvl == "base" else 2.0)
            runs[(lab, lvl)] = R.run_dev(cls(**params), panels, fundamentals=fund, start=START, band=BAND,
                                         log=False, universe=uni, **kw)
            print(f"ran {lab} {lvl}", flush=True)

    rows, rets = {}, {}
    for (lab, lvl), r in runs.items():
        f = frame(r)
        rets[f"{lab}@{lvl}"] = f
        res = r.result
        rows[f"{lab}@{lvl}"] = {
            "window": f"{r.equity.index[0].date()}→{r.equity.index[-1].date()}",
            "sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr, "max_dd": r.metrics.max_drawdown,
            "spy_dd": r.bench_metrics.max_drawdown, "vol": r.metrics.volatility, "beta": r.metrics.beta,
            "turnover": res.annual_turnover, "avg_cost_bps": R.average_cost_bps(res),
            "total_return": float(r.equity.iloc[-1] / r.equity.iloc[0] - 1),
            "spy_total_return": float(r.bench_equity.iloc[-1] / r.bench_equity.iloc[0] - 1),
            "psr_excess_spy": psr_of(f["ret"] - f["bench"]),
        }
    tbl = pd.DataFrame(rows).T
    print("\n== Portfolios\n" + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))

    # veto vs its own unvetoed comparator (same dates)
    iso = {}
    for lab, comp in COMP_OF.items():
        for lvl in ("base", "stress"):
            a, b = runs[(lab, lvl)].returns, runs[(comp, lvl)].returns
            dlt = (a - b.reindex(a.index)).dropna()
            iso[f"{lab}@{lvl}"] = {"psr_veto_minus_cw": psr_of(dlt),
                                   "ann_diff": float(dlt.mean() * 252), "te": float(dlt.std() * math.sqrt(252)),
                                   "t": float(dlt.mean() / dlt.std() * math.sqrt(len(dlt))),
                                   "sharpe_gt_cw": bool(runs[(lab, lvl)].metrics.sharpe_excess
                                                        > runs[(comp, lvl)].metrics.sharpe_excess)}
    print("\n== Veto vs unvetoed cap-weighted comparator\n" + pd.DataFrame(iso).T.to_string())
    per_year = {lab: R.per_year_metrics(runs[(lab, "base")].equity, runs[(lab, "base")].bench_equity)
                for lab in {**CONFIGS, **COMPARATORS}}

    # veto set stats (count, weight share removed, churn)
    vstats = {}
    for lab, (tag, cls, params, _) in CONFIGS.items():
        panels, fund, _ = ds[tag]
        s = cls(**params)
        dec = pd.DatetimeIndex([x for x in month_end_sessions(panels.index) if x >= START])
        sc = s.raw_scores(panels).reindex(dec)
        el = s.eligible(panels, fund, dec) & sc.notna()
        v = veto_sets(sc, el, s.params["veto_frac"], s.params["keep_frac"])
        mc = fund["mcap"].reindex(index=dec, columns=panels.close.columns)
        share = (mc.where(v).sum(axis=1) / mc.where(el).sum(axis=1))
        churn = (v.astype(int).diff().abs().sum(axis=1).iloc[1:] / 2)
        vstats[lab] = {"vetoed_median": float(v.sum(axis=1).median()),
                       "cap_share_vetoed_mean": float(share.mean()), "cap_share_vetoed_max": float(share.max()),
                       "veto_entries_exits_per_month": float(churn.mean())}
    print("\n== Veto sets\n" + json.dumps(vstats, indent=1))

    # SPA over the family (3 variants, base cost, vs SPY, same dates)
    fam = {lab: rets[f"{lab}@base"] for lab in CONFIGS}
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    rf = R.resolve_rf("auto", None, runs[("i_max5_top500", "base")].equity.index)
    spa_vm = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=rf), n_boot=5000, seed=0, mode="vol_matched_rf")
    # report only: SPA of each veto vs its own comparator (family of 3)
    vs_cw = pd.concat({lab: (fam[lab]["ret"] - rets[f"{COMP_OF[lab]}@base"]["ret"]) for lab in CONFIGS},
                      axis=1).dropna()
    spa_cw = V.spa_test(vs_cw, n_boot=5000, seed=0)
    print(f"\n== SPA vs SPY (K=3): {spa}\n== SPA vol-matched rf (report): {spa_vm}")
    print(f"== SPA vs own CW (report): {spa_cw}")

    # ---------------------------------------------------------------- (3) log 13 rows, then validation
    logged = {}
    for lab, (tag, _, params, _) in CONFIGS.items():
        ic = ics[lab]
        R.log_trial({"strategy": "lottery_veto_ic", "params": {**LotteryVeto(**params).params, "score": "-lottery",
                                                               "entry": "next open"},
                     "kind": "exploration", "period_start": ic["start"], "period_end": ic["end"],
                     "n_obs": ic["months"], "universe": ds[tag][2],
                     "notes": (f"{NOTES} [{lab}] IC1 mean {ic['mean_ic']:+.4f} t {ic['t']:+.2f} t_nw3 "
                               f"{ic['t_nw3']:+.2f}; bar {'PASS' if ic['pass'] else 'FAIL'}; no Sharpe")})
    for (lab, lvl), r in runs.items():
        tag, _, _, cost = {**CONFIGS, **COMPARATORS}[lab]
        kind = "exploration" if lvl == "base" else "stress"
        bps = R.average_cost_bps(r.result) if cost == "range" else (5.0 if lvl == "base" else 10.0)
        role = "comparator (not a hypothesis)" if lab in COMPARATORS else "variant"
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, round(float(bps), 3), ds[tag][2],
                             f"{NOTES} [{lab}@{lvl}; {role}; cost {cost}]")
        logged[(lab, lvl)] = R.log_trial(row, returns=frame(r))
    n, var = R.trial_stats()

    verdicts = {}
    for lab, (_tag, _, _, cost) in CONFIGS.items():
        r5, rs = runs[(lab, "base")], runs[(lab, "stress")]
        f = frame(r5)
        sm = V.summarize(logged[(lab, "base")], returns=f["ret"], bench=f["bench"],
                         turnover=r5.result.annual_turnover, cost_bps=10.0)
        avg = R.average_cost_bps(r5.result)
        sl10 = V.speed_limit_from_returns(f["ret"], r5.result.annual_turnover, cost_bps=10.0,
                                          slippage_bps_in_returns=avg, bench=f["bench"], basis="excess")
        comp = COMP_OF[lab]
        bars = {
            "ic_lag1_t_ge_2": ics[lab]["pass"],
            "sharpe_xtbill_gt_cw": iso[f"{lab}@base"]["sharpe_gt_cw"],
            "psr_veto_minus_cw_ge_0.80": iso[f"{lab}@base"]["psr_veto_minus_cw"] >= 0.80,
            "sharpe_xtbill_gt_spy_base": r5.metrics.sharpe_excess > r5.bench_metrics.sharpe_excess,
            "sharpe_xtbill_gt_spy_stress": rs.metrics.sharpe_excess > rs.bench_metrics.sharpe_excess,
            "sharpe_xtbill_gt_cw_stress": rs.metrics.sharpe_excess > runs[(comp, "stress")].metrics.sharpe_excess,
            "psr_excess_spy_ge_0.80": sm["psr_excess"] >= 0.80,
            "dsr_gt_0.95": sm["dsr_registry"] > 0.95,
            "spa_family_le_0.10": spa.p_spa_consistent <= 0.10,
            "speed_limit_10bps_excess": sl10.passes,
            "bhy_excess_sharpe_gt_0": sm.get("sharpe_excess_hl_bhy", -1) > 0,
        }
        if cost == "range":
            slm = V.speed_limit_from_returns(f["ret"], r5.result.annual_turnover, cost_bps=avg,
                                             slippage_bps_in_returns=avg, bench=f["bench"], basis="excess")
            bars["speed_limit_modeled_excess"] = slm.passes
        bars = {k: bool(v) for k, v in bars.items()}
        verdicts[lab] = {"bars": bars, "PASS": all(bars.values()), "speed_limit_10": str(sl10),
                         "psr_excess": sm["psr_excess"], "dsr": sm["dsr_registry"],
                         "bhy": sm.get("sharpe_excess_hl_bhy"), "avg_cost_bps": avg}
    overall = "PASS" if any(v["PASS"] for v in verdicts.values()) else "FAIL"
    print(f"\n== Validation (N = {n}, SR var {var:.6f})\n" + json.dumps(verdicts, indent=1, default=str))
    print(f"\nOVERALL: {overall}")
    pd.to_pickle({"ic": ics, "table": tbl, "iso": iso, "per_year": per_year, "veto_stats": vstats, "spa": spa,
                  "spa_vm": spa_vm, "spa_cw": spa_cw, "verdicts": verdicts, "overall": overall, "registry_n": n,
                  "returns": rets, "trials": {f"{k[0]}@{k[1]}": v.get("returns_hash") for k, v in logged.items()}},
                 out_path)
    print(f"saved {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["inputs", "dry", "run"])
    ap.add_argument("--dir", default=str(DEFAULT_DIR))
    a = ap.parse_args()
    d = Path(a.dir)
    {"inputs": phase_inputs, "dry": phase_dry, "run": phase_run}[a.phase](d)


if __name__ == "__main__":
    main()
