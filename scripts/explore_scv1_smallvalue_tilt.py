"""SCV-1 exploration: 75% market + 25% small-cap value (Ken French 2x3 SMALL HiBM), annual rebalance, 1926-2015.

Pre-registration: `research/prereg/explore_scv1_smallvalue_tilt.md` (committed before any result).
Data: Ken French `6_Portfolios_2x3`, `25_Portfolios_5x5`, `F-F_Research_Data_Factors` (monthly) and the French
daily market (crash dating). Primary statistics stop at 2015-12 (asserted); DEV 2016-22 is report-only; nothing
from 2023+ is loaded (`academic.LAST_MONTH`).

    PYTHONPATH=src .venv/bin/python scripts/explore_scv1_smallvalue_tilt.py [--log] [--out results.json]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from alpha_bot.backtest import academic as A
from alpha_bot.backtest import research as R
from alpha_bot.backtest.bear_episodes import Episode, date_episodes, episode_metrics

START, END = pd.Timestamp("1926-07-31"), pd.Timestamp("2015-12-31")
DEV0, DEV1 = pd.Timestamp("2016-01-31"), pd.Timestamp("2022-12-31")
TILT, PLATEAU = 0.25, (0.15, 0.35)
FEE_SLEEVE, FEE_MKT = 0.0025, 0.0009
REB_BPS, STRESS_REB_BPS = 10.0, 20.0
INTERNAL_TURNOVER = 0.30
INTERNAL_COSTS = [("1926-01-01", 100.0), ("1970-01-01", 75.0), ("1997-01-01", 50.0), ("2001-01-01", 37.0)]
TAX_RATE = 0.15
DECADES = [("1926-07-01", "1935-12-31"), ("1936-01-01", "1945-12-31"), ("1946-01-01", "1955-12-31"),
           ("1956-01-01", "1965-12-31"), ("1966-01-01", "1975-12-31"), ("1976-01-01", "1985-12-31"),
           ("1986-01-01", "1995-12-31"), ("1996-01-01", "2005-12-31"), ("2006-01-01", "2015-12-31")]
POST_PUB = ("1994-01-01", "2015-12-31")
SPLITS = {"pre_1963": ("1926-07-01", "1963-06-30"), "1963_2015": ("1963-07-01", "2015-12-31"),
          "post_pub_1994_2015": POST_PUB, "full": ("1926-07-01", "2015-12-31")}


# ===================================================================== data
def load() -> dict[str, pd.Series]:
    six = A.load_french("6_Portfolios_2x3", 0)
    t25 = A.load_french("25_Portfolios_5x5", 0)
    assert list(six.columns) == ["SMALL LoBM", "ME1 BM2", "SMALL HiBM", "BIG LoBM", "ME2 BM2", "BIG HiBM"]
    assert t25.columns[4] == "SMALL HiBM" and t25.columns[9] == "ME2 BM5", list(t25.columns)
    mkt, rf = A.market_and_rf()
    out = {"sv6": six["SMALL HiBM"], "me1bm5": t25.iloc[:, 4], "me2bm5": t25["ME2 BM5"], "mkt": mkt, "rf": rf}
    for k, s in out.items():
        assert s.index.max() <= A.LAST_MONTH, k            # never 2023+
    return out


# ===================================================================== simulation
def simulate(sleeve: pd.Series, mkt: pd.Series, tilt: float, *, reb_bps: float = REB_BPS,
             drag_mult: float = 1.0) -> pd.DataFrame:
    """Monthly path of the drifting tilt blend, reset to target each December (cost on traded fraction).
    Returns columns ret (net), bench (market net of its fee), tax (tax realized at the December rebalance
    as a share of portfolio value, report-only, not deducted), turnover."""
    df = pd.concat({"s": sleeve, "m": mkt}, axis=1).dropna()
    drag = A.cost_drag(df.index, INTERNAL_COSTS, INTERNAL_TURNOVER, factor=drag_mult)
    vs, vm = tilt, 1.0 - tilt
    bs, bm = vs, vm                                         # cost basis per leg
    rows = []
    for t, (rs, rm) in df.iterrows():
        v0 = vs + vm
        vs *= 1.0 + rs - FEE_SLEEVE / 12.0 - drag[t]
        vm *= 1.0 + rm - FEE_MKT / 12.0
        tax = traded = 0.0
        if t.month == 12:
            v = vs + vm
            ts, tm = tilt * v, (1.0 - tilt) * v
            traded = (abs(vs - ts) + abs(vm - tm)) / v
            gain = 0.0
            for leg in ("s", "m"):
                cur, tgt = (vs, ts) if leg == "s" else (vm, tm)
                basis = bs if leg == "s" else bm
                if cur > tgt:                                # sell down: realize gain on the sold fraction
                    frac = (cur - tgt) / cur
                    gain += (cur - tgt) * (1.0 - basis / cur)
                    basis *= 1.0 - frac
                else:
                    basis += tgt - cur
                if leg == "s":
                    bs = basis
                else:
                    bm = basis
            tax = max(gain, 0.0) * TAX_RATE / v
            cost = traded * v * reb_bps / 1e4
            v -= cost
            scale = v / (ts + tm)
            vs, vm = ts * scale, tm * scale
            bs, bm = bs * scale, bm * scale
        rows.append((t, (vs + vm) / v0 - 1.0, rm - FEE_MKT / 12.0, tax, traded))
    return pd.DataFrame(rows, columns=["date", "ret", "bench", "tax", "turnover"]).set_index("date")


# ===================================================================== stats
def _cagr(r: pd.Series) -> float:
    return float((1 + r).prod() ** (12 / len(r)) - 1) if len(r) else float("nan")


def _sharpe(r: pd.Series, rf: pd.Series) -> float:
    ex = (r - rf.reindex(r.index)).dropna()
    return float(math.sqrt(12) * ex.mean() / ex.std())


def window_stats(path: pd.DataFrame, rf: pd.Series, a: str, b: str) -> dict:
    p = path[(path.index >= a) & (path.index <= b)]
    d = p["ret"] - p["bench"]
    return {"start": str(p.index[0].date()), "end": str(p.index[-1].date()), "n": len(p),
            "cagr": _cagr(p["ret"]), "mkt_cagr": _cagr(p["bench"]),
            "cagr_excess": _cagr(p["ret"]) - _cagr(p["bench"]),
            "sharpe": _sharpe(p["ret"], rf), "mkt_sharpe": _sharpe(p["bench"], rf),
            "max_dd": A.max_drawdown_monthly(p["ret"]), "mkt_max_dd": A.max_drawdown_monthly(p["bench"]),
            "vol": float(p["ret"].std() * math.sqrt(12)), "mkt_vol": float(p["bench"].std() * math.sqrt(12)),
            "t_diff": float(d.mean() / (d.std() / math.sqrt(len(d)))),
            "tax_drag": float(p["tax"].groupby(p.index.year).sum().mean()),
            "turnover_per_year": float(p["turnover"].groupby(p.index.year).sum().mean())}


def full_report(path: pd.DataFrame, rf: pd.Series) -> dict:
    assert path.index.max() <= END
    out = {k: window_stats(path, rf, a, b) for k, (a, b) in SPLITS.items()}
    out["decades"] = {f"{a[:4]}-{b[:4]}": window_stats(path, rf, a, b) for a, b in DECADES}
    return out


def bars(rep: dict, plateau: dict[float, dict]) -> dict:
    f, pp = rep["full"], rep["post_pub_1994_2015"]
    pos = sum(d["cagr_excess"] > 0 for d in rep["decades"].values())
    out = {"B1_sharpe": f["sharpe"] >= f["mkt_sharpe"],
           "B2_cagr_plus_50bp": f["cagr_excess"] >= 0.005,
           "B3_decades": pos >= 6, "B3_positive_decades": pos,
           "B4_post_pub_nonneg": pp["cagr_excess"] >= 0,
           "B5_dd_within_5pp": f["max_dd"] >= f["mkt_max_dd"] - 0.05}
    pl = {}
    for w, r in plateau.items():
        ff, pq = r["full"], r["post_pub_1994_2015"]
        pl[str(w)] = {"B1": ff["sharpe"] >= ff["mkt_sharpe"], "B2_scaled": ff["cagr_excess"] >= 0.005 * w / TILT,
                      "B4": pq["cagr_excess"] >= 0}
    out["B6_plateau"] = all(all(v.values()) for v in pl.values())
    out["B6_detail"] = pl
    keys = ["B1_sharpe", "B2_cagr_plus_50bp", "B3_decades", "B4_post_pub_nonneg", "B5_dd_within_5pp", "B6_plateau"]
    out["VERDICT"] = "PASS" if all(out[k] for k in keys) else "FAIL"
    return out


# ===================================================================== crash episodes (R8 method)
def curve(r: pd.Series) -> pd.Series:
    r = r.dropna()
    first = r.index[0] - pd.offsets.MonthEnd(1)
    return pd.concat([pd.Series([1.0], index=[first]), (1 + r).cumprod()])


def to_monthly(ep: Episode, idx: pd.DatetimeIndex) -> Episode | None:
    p, t = idx[idx <= ep.peak], idx[idx >= ep.trough]
    return Episode(p[-1], t[0], ep.depth, ep.open) if len(p) and len(t) else None


def crash_table(path: pd.DataFrame) -> list[dict]:
    from alpha_bot.data import deephist as dh
    daily = dh.load_deep_history(str(END.date()))["daily_equity"].loc[:END]
    bears = date_episodes((1 + daily.fillna(0)).cumprod(), 0.20)
    eq, mk = curve(path["ret"]), curve(path["bench"])
    rows = []
    for e in bears:
        m = to_monthly(e, mk.index)
        if m is None or m.trough <= m.peak:
            continue
        x = episode_metrics(eq, mk, m, horizon=12, cap=END)
        rows.append({"daily_peak": str(e.peak.date()), "daily_trough": str(e.trough.date()),
                     "daily_depth": e.depth, **{k: x[k] for k in ("peak", "trough", "mkt_dd", "book_dd", "dd_ratio",
                                                                  "mkt_recovery", "book_recovery")}})
    return rows


# ===================================================================== logging
def log_row(name: str, path: pd.DataFrame, st: dict, rf: pd.Series, params: dict, notes: str) -> None:
    p = path[(path.index >= st["start"]) & (path.index <= st["end"])]
    frame = pd.DataFrame({"ret": p["ret"], "bench": p["bench"]})
    R.log_trial({
        "strategy": "scv_tilt", "kind": "exploration", "params": params,
        "period_start": st["start"], "period_end": st["end"], "n_obs": st["n"],
        "sharpe": round(st["sharpe"], 4), "cagr": round(st["cagr"], 5), "volatility": round(st["vol"], 5),
        "max_drawdown": round(st["max_dd"], 5), "alpha": round(st["cagr_excess"], 5),
        "bench_sharpe": round(st["mkt_sharpe"], 4), "bench_cagr": round(st["mkt_cagr"], 5),
        "annual_turnover": round(st["turnover_per_year"], 4), "slippage_bps": params["rebalance_bps"],
        "universe": f"ken_french:{name}", "notes": notes,
    }, returns=frame)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", type=Path, default=A.CACHE_DIR / "scv1_results.json")
    args = ap.parse_args()
    d = load()
    rf = d["rf"]
    win = slice(START, END)
    sv, mkt = d["sv6"].loc[win], d["mkt"].loc[win]
    runs = {w: simulate(sv, mkt, w) for w in (TILT, *PLATEAU)}
    reps = {w: full_report(p, rf) for w, p in runs.items()}
    stress = simulate(sv, mkt, TILT, reb_bps=STRESS_REB_BPS, drag_mult=2.0)
    sens = {k: simulate(d[k].loc[win], mkt, TILT) for k in ("me1bm5", "me2bm5")}
    dev = simulate(d["sv6"].loc[DEV0:DEV1], d["mkt"].loc[DEV0:DEV1], TILT)
    sleeve_alone = simulate(sv, mkt, 1.0)                    # report: 100% sleeve, no rebalance trades
    out = {
        "bars": bars(reps[TILT], {w: reps[w] for w in PLATEAU}),
        "tilt_0.25": reps[TILT], "plateau": {str(w): reps[w] for w in PLATEAU},
        "stress_20bps_2x_internal": full_report(stress, rf),
        "sensitivity": {k: full_report(v, rf) for k, v in sens.items()},
        "sleeve_alone_net": full_report(sleeve_alone, rf),
        "dev_2016_2022_report_only": window_stats(dev, rf, "2016-01-01", "2022-12-31"),
        "crash_episodes": crash_table(runs[TILT]),
        "per_year": {str(y): {"blend": float((1 + g["ret"]).prod() - 1), "mkt": float((1 + g["bench"]).prod() - 1)}
                     for y, g in runs[TILT].groupby(runs[TILT].index.year)},
    }
    args.out.write_text(json.dumps(out, indent=1, default=float))
    print(f"wrote {args.out}")
    if args.log:
        base = {"fee_sleeve": FEE_SLEEVE, "fee_mkt": FEE_MKT, "rebalance": "annual_december",
                "internal_turnover": INTERNAL_TURNOVER, "internal_costs_bps": INTERNAL_COSTS}
        note = ("SCV-1 prereg explore_scv1_smallvalue_tilt.md; MONTHLY French returns, net fees+costs; "
                "bench = French mkt net 0.09%/yr")
        for w in (TILT, *PLATEAU):
            log_row("6_2x3 SMALL HiBM", runs[w], reps[w]["full"], rf,
                    {**base, "tilt": w, "sleeve": "6_2x3_SMALL_HiBM", "rebalance_bps": REB_BPS}, note)
        log_row("6_2x3 SMALL HiBM", stress, out["stress_20bps_2x_internal"]["full"], rf,
                {**base, "tilt": TILT, "sleeve": "6_2x3_SMALL_HiBM", "rebalance_bps": STRESS_REB_BPS,
                 "internal_mult": 2.0}, note + "; stress")
        for k, v in sens.items():
            log_row(f"25_5x5 {k}", v, out["sensitivity"][k]["full"], rf,
                    {**base, "tilt": TILT, "sleeve": f"25_5x5_{k}", "rebalance_bps": REB_BPS}, note + "; sensitivity")
        log_row("6_2x3 SMALL HiBM", dev, out["dev_2016_2022_report_only"], rf,
                {**base, "tilt": TILT, "sleeve": "6_2x3_SMALL_HiBM", "rebalance_bps": REB_BPS, "window": "DEV"},
                note + "; DEV 2016-2022 REPORT ONLY (no bar)")
        print("logged 7 rows")


if __name__ == "__main__":
    main()
