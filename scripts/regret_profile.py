"""Regret profile (gap analysis G1, 2026-11-15): how often and by how much each live book trailed SPY over rolling
3/5/10-year windows, from the saved research return series (10 bps, through 2022-12-31; holdout untouched).

Descriptive, not a trial. Writes research/results/regret_profile_2026-11.json and prints a summary.
"""
from __future__ import annotations

import json
import pickle

import numpy as np
import pandas as pd

from alpha_bot.data.deephist import parse_french_daily

CACHE = "data/cache/research_returns/"
FRENCH = "data/cache/deephist/french_F-F_Research_Data_Factors_daily.pkl"
OUT = "research/results/regret_profile_2026-11.json"
END = "2022-12-31"
# returns_hash of each segment (registry rows, all at 10 bps); later segments win on overlap
SEGMENTS = {
    "B1 (spy_voltarget)": ["deeb797dc73e9659", "9b66510a6d36d36e"],
    "Core (core_portfolio)": ["1e5cfc352cfb3555", "18af8e35772140a2", "51025d89a7ed0a0b"],
    "Growth (core_growth)": ["6816b8aa294645c6", "018be83942fda3e5", "1ead0112dd211c7d"],
}


def monthly(d: pd.DataFrame | pd.Series):
    return (1 + d).resample("ME").prod() - 1


def load(h: str) -> pd.DataFrame:
    d = pd.read_parquet(CACHE + h + ".parquet")
    d.index = pd.to_datetime(d.index)
    return monthly(d.loc[:END])


def max_dd(x: pd.Series) -> float:
    c = (1 + x).cumprod()
    return float((c / c.cummax() - 1).min())


def ann_rolling(x: pd.Series, years: int) -> pd.Series:
    return x.add(1).rolling(12 * years).apply(np.prod, raw=True) ** (1 / years) - 1


def cagr(x: pd.Series) -> float:
    return float((1 + x).prod() ** (12 / len(x)) - 1)


def profile(m: pd.DataFrame, rf: pd.Series) -> dict:
    ret, ben = m["ret"], m["bench"]
    w = ret.std() / ben.std()                       # vol-matched SPY/T-bill mix, fixed weight
    mix = w * ben + (1 - w) * rf.reindex(m.index).fillna(0)
    res = {"start": str(m.index[0].date()), "end": str(m.index[-1].date()), "months": len(m),
           "cagr": cagr(ret), "bench_cagr": cagr(ben), "mix_weight": float(w), "mix_cagr": cagr(mix),
           "maxdd": max_dd(ret), "bench_maxdd": max_dd(ben)}
    for yrs in (3, 5, 10):
        g = (ann_rolling(ret, yrs) - ann_rolling(ben, yrs)).dropna()
        gm = (ann_rolling(ret, yrs) - ann_rolling(mix, yrs)).dropna()
        res[f"{yrs}y"] = {
            "windows": len(g), "pct_trail_spy": float((g < 0).mean()), "median_gap": float(g.median()),
            "p10_gap": float(g.quantile(0.1)), "worst_gap": float(g.min()), "worst_end": str(g.idxmin().date()),
            "best_gap": float(g.max()), "pct_trail_volmatched_mix": float((gm < 0).mean()),
            "median_gap_vs_mix": float(gm.median())}
    return res


def main() -> None:
    fr = parse_french_daily(pickle.load(open(FRENCH, "rb"))["data"])
    k = 1.0 if fr["Mkt-RF"].abs().max() < 1 else 100.0
    rf = monthly(fr["RF"] / k).loc[:END]
    out = {}
    for name, hashes in SEGMENTS.items():
        m = pd.concat([load(h) for h in hashes])
        m = m[~m.index.duplicated(keep="last")].sort_index().dropna()
        out[name] = profile(m, rf)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    for name, r in out.items():
        print(f"\n{name}: {r['start']}..{r['end']} CAGR {r['cagr']:.1%} vs SPY {r['bench_cagr']:.1%}, "
              f"max DD {r['maxdd']:.0%} vs {r['bench_maxdd']:.0%}")
        for y in (3, 5, 10):
            x = r[f"{y}y"]
            print(f"  {y}y: trails SPY in {x['pct_trail_spy']:.0%} of windows, median {x['median_gap'] * 100:+.1f} "
                  f"pp/yr, worst {x['worst_gap'] * 100:+.1f}; "
                  f"vs vol-matched mix trails {x['pct_trail_volmatched_mix']:.0%}")


if __name__ == "__main__":
    main()
