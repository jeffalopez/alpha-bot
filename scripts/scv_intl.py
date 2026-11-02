"""SCV-INTL: SCV-1's 75% market + 25% small value tilt on Ken French international regions, 1990-07 -> 2015-12.

Pre-registration: `research/prereg/scv_intl.md` (committed before any return was computed). Reuses the SCV-1
simulator unchanged (`scripts/explore_scv1_smallvalue_tilt.py`). Data: `academic.load_french_intl` (USD,
clipped at 2022-12). DEV 2016-22 is report-only; nothing from 2023+ is loaded (loader clip + assert here).

    PYTHONPATH=src .venv/bin/python scripts/scv_intl.py [--log] [--out results.json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path

import pandas as pd

from alpha_bot.backtest import academic as A


def _scv1():
    path = Path(__file__).resolve().parent / "explore_scv1_smallvalue_tilt.py"
    spec = importlib.util.spec_from_file_location("explore_scv1_smallvalue_tilt", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S1 = _scv1()
START, END = pd.Timestamp("1990-07-31"), pd.Timestamp("2015-12-31")
DEV0, DEV1 = pd.Timestamp("2016-01-31"), pd.Timestamp("2022-12-31")
TILT, PLATEAU = 0.25, (0.15, 0.35)
STRESS_FEE_SLEEVE = 0.0040
DISJOINT = ("europe", "japan", "asia_pacific_ex_japan", "north_america")
FRESH = ("europe", "japan", "asia_pacific_ex_japan")
AGG = "developed_ex_us"
REGIONS = (*DISJOINT, AGG)
SUBPERIODS = {"1990_2002": ("1990-07-01", "2002-12-31"), "2003_2015": ("2003-01-01", "2015-12-31")}


def load(cache_dir: Path = A.CACHE_DIR) -> tuple[dict[str, dict], pd.Series]:
    us_rf = A.market_and_rf(cache_dir)[1]
    out = {}
    for r in REGIONS:
        d = A.load_french_intl(r, cache_dir, us_rf=us_rf)
        sv, mkt = d["six"]["SMALL HiBM"], d["mkt"]
        for s in (sv, mkt):
            assert s.index.max() <= A.LAST_MONTH, r              # never 2023+
            for a, b in ((START, END), (DEV0, DEV1)):
                w = s.loc[a:b]
                assert w.notna().all() and len(w) == len(pd.date_range(a, b, freq="ME")), (r, a, b)
        out[r] = {"sv": sv, "mkt": mkt}
    return out, us_rf


def simulate(sv: pd.Series, mkt: pd.Series, a, b, tilt: float = TILT, **kw) -> pd.DataFrame:
    return S1.simulate(sv.loc[a:b], mkt.loc[a:b], tilt, **kw)


def stats(path: pd.DataFrame, rf: pd.Series, a: str | None = None, b: str | None = None) -> dict:
    p = path if a is None else path[(path.index >= a) & (path.index <= b)]
    return S1.window_stats(p, rf, str(p.index[0].date()), str(p.index[-1].date()))


def pooled(paths: dict[str, pd.DataFrame], regions) -> dict:
    d = pd.concat({r: paths[r]["ret"] - paths[r]["bench"] for r in regions}, axis=1).dropna().mean(axis=1)
    return {"regions": list(regions), "n": len(d), "mean_monthly_diff": float(d.mean()),
            "ann_diff": float(12 * d.mean()), "t": float(d.mean() / (d.std() / math.sqrt(len(d))))}


def bars(st: dict[str, dict], pool: dict) -> dict:
    ex = {r: st[r]["cagr_excess"] for r in DISJOINT}
    pos = sum(v > 0 for v in ex.values())
    out = {"B1_positive_regions": pos, "B1_ge3_of_4": pos >= 3,
           "B2_pooled_t": pool["t"], "B2_t_ge_2": pool["t"] >= 2.0,
           "B3_worst_region": min(ex.values()), "B3_none_below_minus_1pp": min(ex.values()) >= -0.01,
           "B4_dev_ex_us_excess": st[AGG]["cagr_excess"], "B4_dev_ex_us_positive": st[AGG]["cagr_excess"] > 0}
    keys = ["B1_ge3_of_4", "B2_t_ge_2", "B3_none_below_minus_1pp", "B4_dev_ex_us_positive"]
    out["VERDICT"] = "PASS" if all(out[k] for k in keys) else "FAIL"
    return out


def fresh_reading(st: dict[str, dict], pool_fresh: dict) -> dict:
    ex = [st[r]["cagr_excess"] for r in FRESH]
    return {"positive_of_3": sum(v > 0 for v in ex), "worst": min(ex), "pooled_t": pool_fresh["t"],
            "pooled_ann_diff": pool_fresh["ann_diff"]}


def log_row(region: str, path: pd.DataFrame, st: dict, params: dict, notes: str) -> None:
    from alpha_bot.backtest import research as R
    p = path[(path.index >= st["start"]) & (path.index <= st["end"])]
    R.log_trial({
        "strategy": "scv_tilt", "kind": "exploration", "params": params,
        "period_start": st["start"], "period_end": st["end"], "n_obs": st["n"],
        "sharpe": round(st["sharpe"], 4), "cagr": round(st["cagr"], 5), "volatility": round(st["vol"], 5),
        "max_drawdown": round(st["max_dd"], 5), "alpha": round(st["cagr_excess"], 5),
        "bench_sharpe": round(st["mkt_sharpe"], 4), "bench_cagr": round(st["mkt_cagr"], 5),
        "annual_turnover": round(st["turnover_per_year"], 4), "slippage_bps": params["rebalance_bps"],
        "universe": f"ken_french_intl:{region}:6_2x3 SMALL HiBM", "notes": notes,
    }, returns=pd.DataFrame({"ret": p["ret"], "bench": p["bench"]}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", type=Path, default=A.CACHE_DIR / "scv_intl_results.json")
    args = ap.parse_args()
    data, rf = load()
    prim = {r: simulate(d["sv"], d["mkt"], START, END) for r, d in data.items()}
    st = {r: stats(p, rf) for r, p in prim.items()}
    assert all(p.index.max() <= END for p in prim.values())
    pool, pool_fresh = pooled(prim, DISJOINT), pooled(prim, FRESH)
    agg = data[AGG]
    plateau = {w: simulate(agg["sv"], agg["mkt"], START, END, w) for w in PLATEAU}
    fee0 = S1.FEE_SLEEVE
    S1.FEE_SLEEVE = STRESS_FEE_SLEEVE
    try:
        stress = simulate(agg["sv"], agg["mkt"], START, END, reb_bps=S1.STRESS_REB_BPS, drag_mult=2.0)
    finally:
        S1.FEE_SLEEVE = fee0
    dev = {r: simulate(d["sv"], d["mkt"], DEV0, DEV1) for r, d in data.items()}
    alone = {r: stats(simulate(d["sv"], d["mkt"], START, END, 1.0), rf) for r, d in data.items()}
    out = {
        "bars": bars(st, pool), "pooled_disjoint": pool, "fresh_only_report": fresh_reading(st, pool_fresh),
        "pooled_fresh": pool_fresh, "primary": st,
        "subperiods": {r: {k: stats(prim[r], rf, a, b) for k, (a, b) in SUBPERIODS.items()} for r in REGIONS},
        "plateau_dev_ex_us": {str(w): stats(p, rf) for w, p in plateau.items()},
        "stress_dev_ex_us": stats(stress, rf),
        "dev_2016_2022_report_only": {r: stats(p, rf) for r, p in dev.items()},
        "pooled_dev_report_only": pooled(dev, DISJOINT),
        "sleeve_alone_net": alone,
        "per_year": {r: {str(y): float((1 + g["ret"]).prod() / (1 + g["bench"]).prod() - 1)
                         for y, g in p.groupby(p.index.year)} for r, p in prim.items()},
    }
    args.out.write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out["bars"], indent=1, default=float))
    print(f"wrote {args.out}")
    if args.log:
        base = {"fee_sleeve": S1.FEE_SLEEVE, "fee_mkt": S1.FEE_MKT, "rebalance": "annual_december",
                "internal_turnover": S1.INTERNAL_TURNOVER, "internal_costs_bps": S1.INTERNAL_COSTS,
                "sleeve": "6_2x3_SMALL_HiBM", "rebalance_bps": S1.REB_BPS}
        note = "SCV-INTL prereg scv_intl.md; MONTHLY French intl USD, net fees+costs; bench = regional mkt net 0.09%/yr"
        for r in REGIONS:
            log_row(r, prim[r], st[r], {**base, "tilt": TILT, "region": r}, note)
        for w, p in plateau.items():
            log_row(AGG, p, out["plateau_dev_ex_us"][str(w)], {**base, "tilt": w, "region": AGG}, note + "; plateau")
        log_row(AGG, stress, out["stress_dev_ex_us"],
                {**base, "tilt": TILT, "region": AGG, "fee_sleeve": STRESS_FEE_SLEEVE,
                 "rebalance_bps": S1.STRESS_REB_BPS, "internal_mult": 2.0}, note + "; stress")
        for r, p in dev.items():
            log_row(r, p, out["dev_2016_2022_report_only"][r], {**base, "tilt": TILT, "region": r, "window": "DEV"},
                    note + "; DEV 2016-2022 REPORT ONLY (no bar)")
        print(f"logged {len(REGIONS) + len(PLATEAU) + 1 + len(dev)} rows")


if __name__ == "__main__":
    main()
