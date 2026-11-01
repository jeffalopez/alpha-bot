"""NI-SM exploration: net-issuance long-only small/mid sleeve on 1970-2015 academic portfolio returns.

Pre-registration: `research/prereg/explore_netiss_smallmid.md` (frozen before any return was read).
Data: Ken French `25_Portfolios_ME_NI_5x5` + market/RF, OSAP 2026.10 issuance predictors. Every
statistic stops at 2015-12 (asserted): no DEV (2016-22) or holdout (2023+) month is used.

    PYTHONPATH=src .venv/bin/python scripts/explore_netiss_smallmid.py [--log] [--out results.json]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from alpha_bot.backtest import academic as A
from alpha_bot.backtest import research as R

START, END = pd.Timestamp("1970-01-31"), pd.Timestamp("2015-12-31")
FRENCH = "25_Portfolios_ME_NI_5x5"
GROUPS = ["NegNI", "ZeroNI", "LoNI", "NI2", "NI3", "NI4", "HiNI"]
BUCKETS = ["ME1", "ME2", "ME3", "ME4", "ME5"]
# Cost per side (bps) by tick era (prereg §4).
COSTS = {
    "smallmid": [("1970-01-01", 75.0), ("1997-01-01", 50.0), ("2001-01-01", 37.0)],
    "large": [("1970-01-01", 30.0), ("1997-01-01", 20.0), ("2001-01-01", 10.0)],
    "micro": [("1970-01-01", 150.0), ("1997-01-01", 100.0), ("2001-01-01", 75.0)],
}
TURNOVER = {"VW": 1.0, "EW": 1.5}
WINDOWS = {
    "full_1970_2015": ("1970-01-01", "2015-12-31"),
    "pre_1970_1993": ("1970-01-01", "1993-12-31"),
    "post_1994_2015": ("1994-01-01", "2015-12-31"),
    "post_2009_2015": ("2009-01-01", "2015-12-31"),
    "1970s": ("1970-01-01", "1979-12-31"), "1980s": ("1980-01-01", "1989-12-31"),
    "1990s": ("1990-01-01", "1999-12-31"), "2000s": ("2000-01-01", "2009-12-31"),
    "2010_2015": ("2010-01-01", "2015-12-31"),
}


def _win(s: pd.Series | pd.DataFrame):
    return s[(s.index >= START) & (s.index <= END)]


def french_tables() -> dict[str, pd.DataFrame]:
    names = {"VW": 0, "EW": 1, "NFIRMS": 2, "AVGCAP": 3}
    out = {}
    for k, t in names.items():
        df = A.load_french(FRENCH, t)
        if k in ("NFIRMS", "AVGCAP"):
            df = df * 100.0          # load_french divides by 100; these tables are counts / $M, not %
        cols = list(df.columns)
        assert len(cols) == 35, cols
        assert "Neg" in cols[0] and "Hi" in cols[6] and "Neg" in cols[28], cols
        df.columns = [f"{b} {g}" for b in BUCKETS for g in GROUPS]
        out[k] = _win(df)
    return out


def series_set() -> tuple[dict[str, dict], pd.Series, pd.Series, dict]:
    ft = french_tables()
    mkt, rf = A.market_and_rf()
    mkt, rf = _win(mkt), _win(rf)
    S: dict[str, dict] = {}

    def add(name, r, cost, wt, src, desc=False):
        S[name] = {"r": _win(r.dropna()), "cost": cost, "turnover": TURNOVER[wt], "wt": wt, "src": src,
                   "descriptive": desc}

    for wt in ("VW", "EW"):
        for b in BUCKETS:
            cost = "micro" if b == "ME1" else ("smallmid" if b in ("ME2", "ME3") else "large")
            add(f"FR_{b}_NEG_{wt}", ft[wt][f"{b} NegNI"], cost, wt, "french", desc=(b == "ME1"))
        add(f"FR_SMID_NEG_{wt}", 0.5 * (ft[wt]["ME2 NegNI"] + ft[wt]["ME3 NegNI"]), "smallmid", wt, "french")
    size_matched = {b: A.bucket_value_weighted(ft["VW"], ft["NFIRMS"], ft["AVGCAP"], [f"{b} {g}" for g in GROUPS])
                    for b in BUCKETS}
    smid_matched = 0.5 * (size_matched["ME2"] + size_matched["ME3"])

    si = ["ShareIss1Y"]
    add("OSAP_ShareIss1Y_Q5_VW", A.load_osap_port("quintiles_vw", si)["ShareIss1Y"], "large", "VW", "osap")
    add("OSAP_ShareIss1Y_Q5_EW", A.load_osap_port("quintiles_ew", si)["ShareIss1Y"], "smallmid", "EW", "osap")
    add("OSAP_ShareIss1Y_LiqME20_Q5", A.load_osap_port("liq_me_gt_nyse20", si)["ShareIss1Y"], "smallmid", "EW",
        "osap")
    add("OSAP_ShareIss1Y_FF93_SH", A.load_osap_port("ff93", si, "SH")["ShareIss1Y"], "smallmid", "VW", "osap")
    rob = ["ShareIss5Y", "CompEquIss", "NetEquityFinance"]
    legs = A.load_osap_port("liq_me_gt_nyse20", rob)
    for s in rob:
        add(f"OSAP_{s}_LiqME20_top", legs[s], "smallmid", "EW", "osap")

    # Mechanical check that FF93 'H' is the long side: LS should equal mean(SH, BH) − mean(SL, BL).
    ff = {p: A.load_osap_port("ff93", si, p)["ShareIss1Y"] for p in ("SH", "BH", "SL", "BL", "LS")}
    implied = 0.5 * (ff["SH"] + ff["BH"]) - 0.5 * (ff["SL"] + ff["BL"])
    d = _win(pd.concat({"ls": ff["LS"], "imp": implied}, axis=1).dropna())
    checks = {"ff93_ls_vs_implied_corr": float(d.corr().iloc[0, 1]),
              "ff93_ls_minus_implied_mean_abs": float((d["ls"] - d["imp"]).abs().mean())}
    checks["size_matched"] = {b: _win(v) for b, v in size_matched.items()}
    checks["smid_matched"] = _win(smid_matched)
    return S, mkt, rf, checks


def stats(r, mkt, rf, a, b):
    s = A.leg_stats(r, mkt, rf, A.months_between(a, b))
    return None if s is None else s.as_dict()


def evaluate(S, mkt, rf):
    out = {}
    for name, spec in S.items():
        r = spec["r"]
        drag = A.cost_drag(r.index, COSTS[spec["cost"]], spec["turnover"])
        res = {"cost_class": spec["cost"], "turnover": spec["turnover"], "src": spec["src"],
               "descriptive": spec["descriptive"],
               "avg_cost_bps_per_side": float((drag * 12 / (2 * spec["turnover"]) * 1e4).mean()),
               "annual_drag": float(12 * drag.mean())}
        for label, rr in (("gross", r), ("net", r - drag), ("net2x", r - 2 * drag)):
            res[label] = {w: stats(rr, mkt, rf, a, b) for w, (a, b) in WINDOWS.items()}
        for w in ("full_1970_2015", "post_1994_2015", "pre_1970_1993"):
            g = res["gross"][w]
            res.setdefault("breakeven_bps_per_side", {})[w] = (
                None if g is None else g["ann_excess"] / (2 * spec["turnover"]) * 1e4)
        out[name] = res
        for lab in ("gross", "net", "net2x"):
            for st in res[lab].values():
                assert st is None or pd.Timestamp(st["end"]) <= END
    return out


def per_year(r, drag, mkt, rf):
    df = pd.concat({"p1_net": r - drag, "mkt": mkt, "rf": rf}, axis=1).dropna()
    y = (1 + df).groupby(df.index.year).prod() - 1
    y["excess"] = y["p1_net"] - y["mkt"]
    return y


def diff_t(a: pd.Series, b: pd.Series, lo: str, hi: str) -> dict:
    d = (a - b).dropna()
    d = d[(d.index >= lo) & (d.index <= hi)]
    sd = d.std()
    return {"n": len(d), "ann": float(12 * d.mean()), "t": float(d.mean() / (sd / math.sqrt(len(d))))}


def bars(res, checks, S):
    p1 = res["FR_SMID_NEG_VW"]
    f, po = p1["net"]["full_1970_2015"], p1["net"]["post_1994_2015"]
    b4 = diff_t(S["FR_SMID_NEG_VW"]["r"], checks["smid_matched"], "1970-01-01", "2015-12-31")
    ew = res["FR_SMID_NEG_EW"]["net"]["post_1994_2015"]
    liq = res["OSAP_ShareIss1Y_LiqME20_Q5"]["net"]["post_1994_2015"]
    out = {
        "B1": f["ann_excess"] > 0 and f["t_excess"] >= 2.0 and f["sharpe"] >= f["mkt_sharpe"],
        "B2": po["ann_excess"] > 0 and po["t_excess"] >= 1.0 and po["sharpe"] >= po["mkt_sharpe"],
        "B3": p1["net2x"]["post_1994_2015"]["ann_excess"] >= 0,
        "B4": b4["ann"] > 0 and b4["t"] >= 2.0,
        "B5": ew["ann_excess"] > 0 and liq["ann_excess"] > 0,
    }
    out["B4_detail"] = b4
    out["B4_post_1994"] = diff_t(S["FR_SMID_NEG_VW"]["r"], checks["smid_matched"], "1994-01-01", "2015-12-31")
    out["VERDICT"] = "PASS" if all(out[k] for k in ("B1", "B2", "B3", "B4", "B5")) else "FAIL"
    return out


def log_rows(res, S, mkt):
    for name, spec in S.items():
        r = res[name]
        st = r["net"]["full_1970_2015"]
        drag = A.cost_drag(spec["r"].index, COSTS[spec["cost"]], spec["turnover"])
        net = spec["r"] - drag
        frame = pd.concat({"ret": net, "bench": mkt}, axis=1, sort=True).dropna()
        R.log_trial({
            "strategy": "netiss_smallmid_longonly", "kind": "exploration",
            "params": {"series": name, "weighting": spec["wt"], "cost_class": spec["cost"],
                       "turnover_oneway": spec["turnover"], "costs_bps": COSTS[spec["cost"]]},
            "period_start": st["start"], "period_end": st["end"], "n_obs": st["n"],
            "sharpe": round(st["sharpe"], 4), "cagr": round(st["cagr"], 5), "volatility": round(st["vol"], 5),
            "max_drawdown": round(st["max_dd"], 5), "alpha": round(st["ann_excess"], 5),
            "bench_sharpe": round(st["mkt_sharpe"], 4), "bench_cagr": round(st["mkt_cagr"], 5),
            "annual_turnover": spec["turnover"], "skew": round(st["skew"], 4), "kurtosis": round(st["kurt"], 4),
            "slippage_bps": round(r["avg_cost_bps_per_side"], 2),
            "universe": f"{spec['src']}:{name}{' (micro, descriptive)' if spec['descriptive'] else ''}",
            "notes": "NI-SM prereg explore_netiss_smallmid.md; MONTHLY academic returns net of era cost; "
                     "bench = French market (Mkt-RF+RF); 1970-2015 only",
        }, returns=frame)


def _jsonable(o):
    if isinstance(o, pd.Series | pd.DataFrame):
        return None
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not isinstance(v, pd.Series | pd.DataFrame)}
    if isinstance(o, list | tuple):
        return [_jsonable(v) for v in o]
    return o


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", type=Path, default=A.CACHE_DIR / "netiss_smallmid_results.json")
    args = ap.parse_args()
    S, mkt, rf, checks = series_set()
    res = evaluate(S, mkt, rf)
    b = bars(res, checks, S)
    p1 = S["FR_SMID_NEG_VW"]
    yrs = per_year(p1["r"], A.cost_drag(p1["r"].index, COSTS["smallmid"], 1.0), mkt, rf)
    # size-matched benchmark stats per bucket (gross, signal vs own size bucket)
    sm = {bk: {w: diff_t(S[f"FR_{bk}_NEG_VW"]["r"], checks["size_matched"][bk], *WINDOWS[w])
               for w in ("full_1970_2015", "pre_1970_1993", "post_1994_2015", "post_2009_2015")}
          for bk in BUCKETS}
    out = {"results": res, "bars": b, "size_matched_diff": sm, "checks": checks,
           "per_year_p1": yrs.round(5).reset_index().to_dict(orient="records")}
    args.out.write_text(json.dumps(_jsonable(out), indent=1, default=float))
    print(f"wrote {args.out}")
    if args.log:
        log_rows(res, S, mkt)
        print(f"logged {len(S)} rows")


if __name__ == "__main__":
    main()
